import socket
import hashlib
#added for offline metrics viewing

class ClientConnection:
    def __init__(self, host="localhost", port=8080):
        self.host = host
        self.port = port
        self.sock = None

    def connect(self):
        """Connect to the server."""
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.connect((self.host, self.port))

        msg = self.recv()
        return msg  # example: AUTH_REQUIRED

    def send(self, msg: str):
        """Send a string message to server."""
        if self.sock:
            self.sock.send(msg.encode("utf-8"))
            print("sent:", msg)

    def recv(self):
        """Receive a response from server."""
        return self.sock.recv(1024).decode("utf-8")

    def login(self, username, password):
        """Perform authentication handshake."""
        # Send username
        self.send(username)
        msg = self.recv()   # USERNAME_OK?


        if msg != "USERNAME_OK":
            return "AUTH_FAIL"   # stop immediately, do NOT send the password
        
        # Hash password
        password_hash = hashlib.sha256(password.encode()).hexdigest()
        self.send(password_hash)

        # AUTH SUCCESS?
        msg = self.recv()
        return msg  # returns AUTH_SUCCESS or AUTH_FAIL

    #This handles sending specific commands (the main difference this has from just using send and recieve is it has a special clause for the QUIT command)
    def send_command(self, cmd):
        """Send any command and return server response."""
        self.send(cmd)

        return self.recv()