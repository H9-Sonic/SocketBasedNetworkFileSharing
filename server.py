import socket
import threading
import os
import json
import hashlib
import time
from datetime import datetime
#for network analytics app vvv
from network_metrics import NetworkMetrics

class FileServer:
    def __init__(self, host='0.0.0.0', port=5555, storage_path='server_storage'):
        self.host = host
        self.port = port
        self.storage_path = storage_path
        self.server_socket = None
        self.active_files = set()  # Track files being processed
        self.file_locks = {}  # Locks for each file
        self.users_file = 'users.json'
        self.metrics = NetworkMetrics(json_path='server_metrics.json', csv_path='server_metrics.csv') #changed to use network_metrics 
        self.metrics_lock = threading.Lock()
        
        # Create storage directory if it doesn't exist
        if not os.path.exists(self.storage_path):
            os.makedirs(self.storage_path)
        
        # Load or create users file
        self.load_users()
    
    def load_users(self):
        """Load user credentials from file or create default"""
        start_time = time.time()

        if os.path.exists(self.users_file):
            with open(self.users_file, 'r') as f:
                self.users = json.load(f)
            status = "loaded"
        else:
            self.users = {
                'admin': hashlib.sha256('admin123'.encode()).hexdigest()
            }
            self.save_users()
            status = "default_created"

        end_time = time.time()
        transfer_time = end_time - start_time
        self.metrics.log({
            'operation': 'load_users',
            'status': status,
            'user_count': len(self.users),
            'transfer_time': transfer_time,
            'data_rate_mbps': None
        })
    
    def save_users(self):
        """Save users to file"""
        start_time = time.time()

        with open(self.users_file, 'w') as f:
            json.dump(self.users, f, indent=4)

        end_time = time.time()
        transfer_time = end_time - start_time
        self.metrics.log({
            'operation': 'save_users',
            'user_count': len(self.users),
            'transfer_time': transfer_time,
            'data_rate_mbps': None
        })
    
    def start(self):
        """Start the server and listen for connections"""
        self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.server_socket.bind((self.host, self.port))
        self.server_socket.listen(5)
        
        print(f"[SERVER] Started on {self.host}:{self.port}")
        print(f"[SERVER] Storage path: {os.path.abspath(self.storage_path)}")
        print(f"[SERVER] Waiting for connections...")
        print("\nAvailable commands:")
        print("  shutdown                  - Shuts down server")
        print("  save_metrics               - Saves server metrics")
        print("  help                      - Show this help menu")

        #allow server to shut down and save metrics
        def admin_console():
            while True:
                cmd = input("server-admin> ").strip().lower()
                if cmd == "shutdown":
                    print("[ADMIN] Shutting down server...")
                    self.metrics.save()
                    os._exit(0)
                elif cmd == "save_metrics":
                    self.metrics.save()
                    print("[ADMIN] Metrics saved.")
                elif cmd == "help":
                    print("\nAvailable commands:")
                    print("  shutdown                  - Shuts down server")
                    print("  save_metrics               - Saves server metrics")
                    print("  help                      - Show this help menu")
                else:
                    print("[ADMIN] Unknown command")

        threading.Thread(target=admin_console, daemon=True).start()

        try:
            while True:
                client_socket, address = self.server_socket.accept()
                print(f"[CONNECTION] New connection from {address}")
                
                # Create new thread for each client
                client_thread = threading.Thread(
                    target=self.handle_client,
                    args=(client_socket, address)
                )
                client_thread.daemon = True
                client_thread.start()
        except KeyboardInterrupt:
            print("\n[SERVER] Shutting down...")
            self.metrics.save()
        finally:
            self.server_socket.close()
    
    def handle_client(self, client_socket, address):
        """Handle individual client connection"""
        authenticated = False
        username = None
        
        try:
            # Authentication phase
            client_socket.send("AUTH_REQUIRED".encode())
            
            # Receive username
            username = client_socket.recv(1024).decode().strip()
            client_socket.send("USERNAME_OK".encode())
            
            # Receive hashed password
            password_hash = client_socket.recv(1024).decode().strip()
            
            # Verify credentials
            if username in self.users and self.users[username] == password_hash:
                client_socket.send("AUTH_SUCCESS".encode())
                authenticated = True
                print(f"[AUTH] User '{username}' authenticated from {address}")
            else:
                client_socket.send("AUTH_FAILED".encode())
                print(f"[AUTH] Failed authentication attempt from {address}")
                return
            
            # Main command loop
            while authenticated:
                # Receive command
                try:
                    command = client_socket.recv(1024).decode().strip()
                except:
                    break
                
                if not command:
                    break
                
                print(f"[COMMAND] {username}@{address}: {command}")
                
                # Parse and execute command
                try:
                    self.execute_command(client_socket, command, username)
                except Exception as e:
                    error_msg = f"ERROR: {str(e)}"
                    try:
                        client_socket.send(error_msg.encode())
                    except:
                        pass
                    print(f"[ERROR] Command execution failed: {e}")
        
        except Exception as e:
            print(f"[ERROR] Client {address}: {e}")
        finally:
            client_socket.close()
            print(f"[DISCONNECT] {address} disconnected")
    
    def execute_command(self, client_socket, command, username):
        """Execute client commands"""
        parts = command.split(maxsplit=1)
        cmd = parts[0].upper()
        
        if cmd == "UPLOAD":
            self.handle_upload(client_socket, username)
        elif cmd == "DOWNLOAD":
            filename = parts[1] if len(parts) > 1 else ""
            self.handle_download(client_socket, filename, username)
        elif cmd == "DELETE":
            filename = parts[1] if len(parts) > 1 else ""
            self.handle_delete(client_socket, filename, username)
        elif cmd == "DIR":
            self.handle_dir(client_socket, username)
        elif cmd == "SUBFOLDER":
            if len(parts) > 1:
                self.handle_subfolder(client_socket, parts[1], username)
            else:
                client_socket.send("ERROR: Invalid subfolder command".encode())
        elif cmd == "QUIT":
            client_socket.send("GOODBYE".encode())
        else:
            client_socket.send(f"ERROR: Unknown command '{cmd}'".encode())
    
    def handle_upload(self, client_socket, username):
        """Handle file upload from client"""
        start_time = time.time()
        filename = ""
        
        try:
            print(f"[DEBUG] Starting upload handler for {username}")
            # Send ready signal
            client_socket.send("READY".encode())
            print(f"[DEBUG] Sent READY signal")
            
            # Receive filename
            filename = client_socket.recv(1024).decode().strip()
            filepath = os.path.join(self.storage_path, filename)
            
            # Check if file exists
            if os.path.exists(filepath):
                client_socket.send("FILE_EXISTS".encode())
                # Wait for client decision
                response = client_socket.recv(1024).decode().strip()
                if response != "OVERWRITE":
                    client_socket.send("UPLOAD_CANCELLED".encode())
                    return
            
            # Send SEND_SIZE regardless of whether file existed
            client_socket.send("SEND_SIZE".encode())            
            # Receive file size
            filesize = int(client_socket.recv(1024).decode().strip())
            client_socket.send("READY_RECEIVE".encode())
            
            # Mark file as active
            self.active_files.add(filename)
            
            # Receive file data
            bytes_received = 0
            with open(filepath, 'wb') as f:
                while bytes_received < filesize:
                    chunk_size = min(4096, filesize - bytes_received)
                    chunk = client_socket.recv(chunk_size)
                    if not chunk:
                        break
                    f.write(chunk)
                    bytes_received += len(chunk)
            
            end_time = time.time()
            transfer_time = end_time - start_time
            file_size_mb = filesize / (1024 * 1024)
            data_rate = file_size_mb / transfer_time if transfer_time > 0 else 0
            
            # Remove from active files
            self.active_files.discard(filename)
            
            # Log metrics
            # changed to use network_metrics import
            self.metrics.log({
                'operation': 'upload',
                'username': username,
                'filename': filename,
                'size_mb': file_size_mb,
                'transfer_time': transfer_time,
                'data_rate_mbps': data_rate
                
            })
            
            success_msg = f"SUCCESS: Uploaded {filename} ({file_size_mb:.2f} MB in {transfer_time:.2f}s, {data_rate:.2f} MB/s)"
            client_socket.send(success_msg.encode())
            print(f"[UPLOAD] {success_msg}")
        
        except Exception as e:
            if filename:
                self.active_files.discard(filename)
            error_msg = f"ERROR: Upload failed - {str(e)}"
            try:
                client_socket.send(error_msg.encode())
            except:
                pass
            raise e
    
    def handle_download(self, client_socket, filename, username):
        """Handle file download to client""" 
        try:
            filepath = os.path.join(self.storage_path, filename)
            
            # Check if file exists
            if not os.path.exists(filepath):
                client_socket.send("ERROR: File not found".encode())
                return
            
            # Get file size
            filesize = os.path.getsize(filepath)
            
            # Send file info
            client_socket.send(f"FILE_READY:{filesize}".encode())
            
            # Wait for acknowledgment
            ack = client_socket.recv(1024).decode().strip()
            if ack != "READY":
                return
            
            # Mark file as active
            self.active_files.add(filename)

            start_time = time.time()
            
            # Send file data
            with open(filepath, 'rb') as f:
                while True:
                    chunk = f.read(4096)
                    if not chunk:
                        break
                    client_socket.sendall(chunk)
            
            end_time = time.time()
            
            # Remove from active files
            self.active_files.discard(filename)
            
            # Log metrics
            #changed to use networkmetrics import
            transfer_time = end_time - start_time
            file_size_mb = filesize / (1024 * 1024)
            data_rate = file_size_mb / transfer_time if transfer_time > 0 else 0
            self.metrics.log({
                'operation': 'download',
                'username': username,
                'filename': filename,
                'size_mb': file_size_mb,
                'transfer_time': transfer_time,
                'data_rate_mbps': data_rate
                
            })
             
            print(f"[DOWNLOAD] Sent {filename} ({file_size_mb:.2f} MB in {transfer_time:.2f}s, {data_rate:.2f} MB/s)")
        
        except Exception as e:
            self.active_files.discard(filename)
            raise e
    
    def handle_delete(self, client_socket, filename, username):
        """Handle file deletion"""
        try:
            start_time = time.time()
            filepath = os.path.join(self.storage_path, filename)
            
            # Check if file exists
            if not os.path.exists(filepath):
                end_time = time.time()
                client_socket.send("ERROR: File not found".encode())
                return
            
            # Check if file is being processed
            if filename in self.active_files:
                end_time = time.time()
                client_socket.send("ERROR: File is currently being processed".encode())
                return
            
            # Delete file
            os.remove(filepath)
            end_time = time.time()
            transfer_time = end_time - start_time
            #metric logging for operation
            self.metrics.log({
                'operation': 'delete',
                'username': username,
                'transfer_time': transfer_time,
                'data_rate_mbps': None
            })

            success_msg = f"SUCCESS: Deleted {filename}"
            client_socket.send(success_msg.encode())
            print(f"[DELETE] {username} deleted {filename}")
        
        except Exception as e:
            raise e
    
    def handle_dir(self, client_socket, username):
        """Handle directory listing"""
        try:
            start_time = time.time()
            listing = []
            
            for root, dirs, files in os.walk(self.storage_path):
                # Get relative path
                rel_path = os.path.relpath(root, self.storage_path)
                if rel_path == '.':
                    rel_path = ''
                
                # Add directories
                for d in dirs:
                    full_path = os.path.join(rel_path, d) if rel_path else d
                    listing.append(f"[DIR]  {full_path}/")
                
                # Add files with sizes
                for f in files:
                    full_path = os.path.join(rel_path, f) if rel_path else f
                    file_path = os.path.join(root, f)
                    size = os.path.getsize(file_path)
                    size_mb = size / (1024 * 1024)
                    listing.append(f"[FILE] {full_path} ({size_mb:.2f} MB)")
            
            if not listing:
                response = "Directory is empty"
            else:
                response = "\n".join(listing)
            end_time = time.time()
            client_socket.send(response.encode())
            transfer_time = end_time - start_time
            #metric logging for operation
            self.metrics.log({
                'operation': 'dir_listing',
                'username': username,
                'transfer_time': transfer_time,
                'data_rate_mbps': None
            })
        
        except Exception as e:
            raise e
    
    def handle_subfolder(self, client_socket, args, username):
        """Handle subfolder creation/deletion"""
        try:
            start_time = time.time()
            parts = args.split(maxsplit=1)
            if len(parts) < 2:
                end_time = time.time()
                client_socket.send("ERROR: Invalid subfolder command format".encode())
                return
            
            action = parts[0].lower()
            folder_path = parts[1]
            full_path = os.path.join(self.storage_path, folder_path)
            
            if action == "create":
                end_time = time.time()
                os.makedirs(full_path, exist_ok=True)
                client_socket.send(f"SUCCESS: Created folder {folder_path}".encode())
                print(f"[SUBFOLDER] Created {folder_path}")
            
            elif action == "delete":
                end_time = time.time()
                if os.path.exists(full_path):
                    os.rmdir(full_path)  # Only removes empty directories
                    client_socket.send(f"SUCCESS: Deleted folder {folder_path}".encode())
                    print(f"[SUBFOLDER] Deleted {folder_path}")
                    
                else:
                    end_time = time.time()
                    client_socket.send("ERROR: Folder not found".encode())
            
            else:
                end_time = time.time()
                client_socket.send(f"ERROR: Unknown action '{action}'".encode())

            #metric logging for operation
            transfer_time = end_time - start_time
            self.metrics.log({
                'operation': 'subfolder',
                'username': username,
                'transfer_time': transfer_time,
                'data_rate_mbps': None
            })
        
        except OSError as e:
            if "not empty" in str(e):
                client_socket.send("ERROR: Folder is not empty".encode())
            else:
                raise e

if __name__ == "__main__":
    server = FileServer(host='0.0.0.0', port=8080)
    server.start()
