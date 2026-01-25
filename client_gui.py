import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog
from client_network import ClientConnection
import threading
import os
#added for metrics dating and length of uploads/downloads
import time
#added for offline metrics viewing
from network_metrics import NetworkMetrics

class CustomDialog(tk.Toplevel):
    def __init__(self, parent, title, message, options):
        super().__init__(parent)
        self.title(title)
        self.transient(parent)  # Makes the dialog appear on top of the parent
        self.grab_set()        # Captures all events until the dialog is closed
        self.protocol("WM_DELETE_WINDOW", self.on_cancel) # Handle window close button


        self.result = None  # To store the selected option

        # Add a message label
        tk.Label(self, text=message, padx=20, pady=10).pack()

        # Add custom buttons
        button_frame = tk.Frame(self)
        button_frame.pack(pady=10)

        for option in options:
            tk.Button(button_frame, text=option, command=lambda o=option: self.on_select(o)).pack(side=tk.LEFT, padx=5)

        self.parent = parent
        self.wait_window(self) # Wait until the dialog is closed
    
    def on_select(self, choice):
        self.result = choice
        self.destroy() # Close the dialog

    def on_cancel(self):
        self.result = None # Or a specific "cancel" value
        self.destroy()

    def open_custom_dialog(parent, title, message, options):
        dialog = CustomDialog(parent, title, message, options)
        if dialog.result:
            return dialog.result

class FileClientGUI:
    def __init__(self, root):
        self.client = ClientConnection("localhost", 8080) #initiates the parts in client_network (change to local host or type ip address of server when needed)
        self.root = root
        self.root.title("File Client")
        self.metrics = NetworkMetrics(json_path='client_metrics.json', csv_path='client_metrics.csv')

        #Allows the menus to scale
        self.container = tk.Frame(root)
        self.container.pack(fill="both", expand=True, side="bottom")

        # Login UI
        self.login_frame = tk.Frame(self.container)
        self.login_frame.pack(pady=20)

        # Creates the input boxes for the username and password
        tk.Label(self.login_frame, text="Username:").grid(row=0, column=0)
        self.username_entry = tk.Entry(self.login_frame)
        self.username_entry.grid(row=0, column=1)

        tk.Label(self.login_frame, text="Password:").grid(row=1, column=0)
        self.password_entry = tk.Entry(self.login_frame, show="*")
        self.password_entry.grid(row=1, column=1)

        #creates a label to clarify it is connecting
        self.status_label = tk.Label(root, text="Connecting to server...")
        self.status_label.pack()

        #Handles the button to confirm your username and password
        self.login_button = tk.Button(
            self.login_frame, text="Login", command=self.try_login
        )
        self.login_button.grid(row=2, column=0, columnspan=2, pady=10)

        # Main UI (hidden until login success) 
        self.main_frame = tk.Frame(self.container)

        #creates the action buttons
        self.upload_btn = tk.Button(self.main_frame, text="Upload File", command=self.upload_file)
        self.upload_btn.pack(pady=5)

        self.download_btn = tk.Button(self.main_frame, text="Download File", command=self.download_file)
        self.download_btn.pack(pady=5)

        self.delete_btn = tk.Button(self.main_frame, text="Delete File", command=self.delete_file)
        self.delete_btn.pack(pady=5)

        self.subdir_btn = tk.Button(self.main_frame, text="Manage Subdirectories", command=self.manage_subdirectories)
        self.subdir_btn.pack(pady=5)

        self.crmetrics_btn = tk.Button(self.main_frame, text="Create Network Metrics", command=self.create_metrics)
        self.crmetrics_btn.pack(pady=5)

        self.output_box = tk.Text(root, height=12, width=60)
        self.output_box.pack(pady=10)

        # Connect automatically
        threading.Thread(target=self.auto_connect, daemon=True).start()

    # Auto Connect
    def auto_connect(self):
        try:
            msg = self.client.connect()
            self.status_label.config(text=f"Server: {msg}")
        except Exception as e:
            self.status_label.config(text=f"Connection failed: {e}")

    #  Login
    def try_login(self):
        #Checks the values put into the username and password sections
        username = self.username_entry.get()
        password = self.password_entry.get()

        #Attempts to use the information given to log in and if successful sends you to the main screen
        def login_thread():
            response = self.client.login(username, password)
            if response == "AUTH_SUCCESS":
                self.status_label.config(text="Login successful!")
                self.login_frame.pack_forget()
                self.main_frame.pack(pady=20)

                #Updates the directory UI
                self.update_directory()
            else:
                messagebox.showerror("Login Failed", "Invalid username or password")
                self.auto_connect()
                

        threading.Thread(target=login_thread, daemon=True).start()



    #Updates the visible directory every time an action is done
    def update_directory(self):
        def cmd_thread():
            response = self.client.send_command("DIR")
            self.output_box.delete("1.0", tk.END)
            self.output_box.insert(tk.END, response)

        threading.Thread(target=cmd_thread, daemon=True).start()
    

    #  Upload
    def upload_file(self):
        #Allows you to choose the file you wish to open
        filepath = filedialog.askopenfilename()
        if not filepath:
            return

        def upload_thread():
            #Gets the name of the file alone
            filename = os.path.basename(filepath)

            # Step 1: Tell server we want to upload
            self.client.send("UPLOAD")
            server_response = self.client.recv()

            if server_response != "READY":
                messagebox.showerror("Error", "Server not ready for upload.")
                return
            else:
                print("Ready!")

            # Step 2: Send filename
            self.client.send(filename)

            # Step 3: See if file exists on server
            exists = self.client.recv()
            if exists == "FILE_EXISTS":
                print("file is not unique")
                overwrite = messagebox.askyesno("Overwrite?", f"{filename} exists. Overwrite?")
                if overwrite:
                    self.client.send("OVERWRITE")
                    ask_size = self.client.recv()
                else:
                    self.client.send("CANCEL")
                    server_response = self.client.recv()  # This will be "UPLOAD_CANCELLED"
                    messagebox.showinfo("Upload Cancelled", "The upload was cancelled")
                    return
            else:
                #server_response = exists  # Could be "SEND_SIZE"
                print("file is unique:", exists)
            
            # Step 4: Server asks for size
            if exists == "SEND_SIZE":
                ask_size = exists
            elif ask_size != "SEND_SIZE":
                ask_size = self.client.recv()
            
            if ask_size != "SEND_SIZE":
                messagebox.showerror("Error", "Server did not ask for file size.")
                return

            #Delivers the exact file size
            filesize = os.path.getsize(filepath)
            self.client.send(str(filesize))

            #Checks to make sure the server is ready to recieve
            ready = self.client.recv()
            if ready != "READY_RECEIVE":
                messagebox.showerror("Error", "Server not ready to receive file.")
                return

            # Step 5: Send file data
            start_time = time.time() #time added for metrics
            with open(filepath, "rb") as f:
                while True:
                    chunk = f.read(4096)
                    if not chunk:
                        break
                    self.client.sock.sendall(chunk)

            # Step 6: Receive final response
            final_msg = self.client.recv()
            #added endtime for metrics
            end_time = time.time() #time added for metrics
            messagebox.showinfo("Upload Complete", final_msg)
            self.update_directory()

            #Step 7 (added): log for metrics
            transfer_time = end_time - start_time
            data_rate = (filesize / (1024*1024)) / transfer_time if transfer_time > 0 else 0
            self.metrics.log({
                'operation': 'upload',
                'filename': filename,
                'size_mb': filesize / (1024*1024),
                'transfer_time': transfer_time,
                'data_rate_mbps': data_rate
            })
        
        threading.Thread(target=upload_thread, daemon=True).start()
        
        

    # Download
    def download_file(self):
        # Ask the user which file to download
        filename = simpledialog.askstring("Download", "Enter the filename to download:")
        if not filename:
            return  # user canceled

        # Run the network operation in a separate thread
        def do_download():
            
            try:
                # Step 1: Ask server to download file
                self.client.send(f"DOWNLOAD {filename}")
                header = self.client.recv()

                if header.startswith("ERROR"):
                    messagebox.showerror("Error", header)
                    return

                # Step 2: Parse size
                if not header.startswith("FILE_READY:"):
                    messagebox.showerror("Error", "Invalid server response.")
                    return

                filesize = int(header.split(":")[1])

                # Step 3: Tell server we are ready
                self.client.send("READY")

                # Step 4: Receive file bytes
                received = 0
                data = b""
                start_time = time.time() #time added for metrics

                while received < filesize:
                    chunk = self.client.sock.recv(min(4096, filesize - received))
                    if not chunk:
                        break
                    data += chunk
                    received += len(chunk)

                end_time = time.time() #time added for metrics

                # Step 5: Save to disk
                save_path = filedialog.asksaveasfilename(
                    initialfile=filename,
                    title="Save File As"
                )
                if not save_path:
                    return
                
                
                with open(save_path, "wb") as f:
                    f.write(data)


                
                messagebox.showinfo("Download Complete",
                                f"Downloaded {filename} ({filesize} bytes).")

                #Step 7 (added): log for metrics      
                transfer_time = end_time - start_time
                data_rate = (filesize / (1024*1024)) / transfer_time if transfer_time > 0 else 0
                self.metrics.log({
                    'operation': 'download',
                    'filename': filename,
                    'size_mb': filesize / (1024*1024),
                    'transfer_time': transfer_time,
                    'data_rate_mbps': data_rate
                })
                
            except Exception as e:
                messagebox.showerror("Error", str(e))

        threading.Thread(target=do_download, daemon=True).start()

    # Delete
    def delete_file(self):
        # Ask the user which file to delete
        filename = simpledialog.askstring("Delete", "Enter the filename to delete:")
        if not filename:
            return  # user canceled

        # Run the network operation in a separate thread
        def do_delete():
            try:
                start_time = time.time() #time added for metrics
                response = self.client.send_command(f"DELETE {filename}")
                if response.startswith("ERROR"):
                    end_time = time.time() #time added for metrics
                    messagebox.showerror("Delete Failed", response)
                    transfer_time = end_time - start_time
                    self.metrics.log({
                        'operation': 'deleting ERROR',
                        'transfer_time': transfer_time,
                        'data_rate_mbps': None
                    })

                else:
                    end_time = time.time() #time added for metrics
                    messagebox.showinfo("Delete", response)
                    self.update_directory()
                    transfer_time = end_time - start_time
                    self.metrics.log({
                        'operation': 'deleting',
                        'transfer_time': transfer_time,
                        'data_rate_mbps': None
                    })

            except Exception as e:
                messagebox.showerror("Error", str(e))

        threading.Thread(target=do_delete, daemon=True).start()
        
    # Subdirectories manager
    def manage_subdirectories(self):
        option = CustomDialog.open_custom_dialog(root, "Subdirectory Options", "Would you like to create or delete a subdirectory", ["Create", "Delete"]).lower()
        if not option:
            return
        print("[Debug] option selected:", option)

        filename = simpledialog.askstring("Subdirectory Name", "Enter the name of the subdirectory you wish to " + option + ":", parent=root)

        if not filename:
            return

        #actually tells the server to create or delete a subfolder
        def do_subfolder():
            try: 
                start_time = time.time()
                response = self.client.send_command(f"SUBFOLDER {option} {filename}")

                if response.startswith("ERROR"):
                    end_time = time.time()
                    messagebox.showerror("Subdirectory " + option + " Failed", response)
                    transfer_time = end_time - start_time
                    self.metrics.log({
                        'operation': 'Subfolder ERROR',
                        'transfer_time': transfer_time,
                        'data_rate_mbps': None
                    })
                else:
                    end_time = time.time()
                    messagebox.showinfo("Subdirectory " + option + "d", response)
                    self.update_directory()
                    transfer_time = end_time - start_time
                    self.metrics.log({
                        'operation': 'Subfolder',
                        'transfer_time': transfer_time,
                        'data_rate_mbps': None
                    })
            except Exception as e:
                messagebox.showerror("Error", str(e))
        threading.Thread(target=do_subfolder, daemon=True).start()    


    def create_metrics(self):

        def metrics():
            try:
                self.metrics.save()
                messagebox.showinfo("Network Metrics", "Network Metrics Created")

            except Exception as e:
                messagebox.showerror("Error", str(e))

        threading.Thread(target=metrics, daemon=True).start()


    







#  App Start
root = tk.Tk()
app = FileClientGUI(root)
root.mainloop()