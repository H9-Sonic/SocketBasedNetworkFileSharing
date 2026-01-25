# SocketBasedNetworkFileSharing
Project that explores the foundational principles of networked file systems by designing and implementing a socket-based file sharing server using a client-server architecture.
This project was completed by Adeline Melendrez, Nathan Jones, and Daniel Vargas
Project contains several .py files, client_gui.py, client_network.py, network_metrics.py and server.py

# File Descriptions

client_gui.py:
  This handles the actual visual communication for the client along with acceptinginputs. The first section of it accepts inputs for the username and password before
checking to see if these are valid. If the username and password are valid it
transfers you to the main frame of the website which gives you options for
uploading, downloading, deleting, managing subfolders, and checking Network
Analysis all via their respective buttons. Most of these buttons accept extra inputs
from the user to fill in the other aspects needed for the server’s commands.


client_network.py:
  This file handles the basic control options for communication between the
client and the server, this contains functions for communicating to the server,
receiving communications from the server, the general login process.


network_metrics.py:
  This file is not run but is instead implemented within the server and client and
called upon by them. Within the network_metrics.py includes imports from
threading, json, pandas, and datetime. The NetworkMetrics class __init__ def first
creates a metrics logger as both .json and .csv by setting up an empty list to store
metrics, then using thread lock to prevent corruption of data, then storing the file
paths for the .json and .csv files. The log def adds a new metric to the list, it does
this by appending the metric entry to self.metrics and uses datetime to add a
timestamp to the entry, both functions are contained within self.lock. The save def
saves the collected metrics to both .json and .csv files, to create the .json file the
function dumps self.metrics list onto the .json file. For the .csv file, it converts the
self.metrics list into a pandas dataframe first then converting to .csv.

server.py:
  The server's start() method creates a TCP socket with SO_REUSEADDR
enabled to prevent "address already in use" errors during restarts. After binding and
entering listen mode, the server runs an infinite loop that accepts incoming
connections. For each new client, the main thread immediately spawns a daemon
thread executing handle_client(), allowing the main thread to return to accepting
new connections without blocking. This design enables simultaneous handling of
multiple clients, with each operating independently in its dedicated thread.
The authentication handshake begins when handle_client() sends an
"AUTH_REQUIRED" signal. The server then receives the username,
acknowledges with "USERNAME_OK", and awaits the SHA-256 hashed
password. Credential verification compares the received hash against the stored
hash in the users dictionary. Failed authentication immediately terminates the
connection, while successful authentication enters the command processing loop.
Upload operations implement a multi-stage protocol: the server sends
"READY", receives the filename, checks for conflicts, sends "FILE_EXISTS" if
applicable and waits for client overwrite decision, then sends "SEND_SIZE" to
request file size, receives the size integer, sends "READY_RECEIVE", and finally
receives data in 4KB chunks written directly to disk. The chunking approach
ensures the final chunk doesn't exceed remaining bytes. Download operations
follow a similar pattern but reverse the data flow, with the server sending
"FILE_READY:filesize" and waiting for client acknowledgment before streaming
chunks. Exception handling wraps each operation with try-except blocks. Upload
and download failures ensure files are removed from active_files using discard()
before re-raising exceptions. The handle_client() method catches socket errors
during command reception and cleanly closes connections. Directory operations
catch OSError specifically to detect and report "folder not empty" conditions
separately from other filesystem errors. All error messages follow the "ERROR:
description" format for consistent client-side parsing.

# How to run

Localhost:
  Make sure the server and client are on the same device, run server.py first, then run client_gui.py. From there enter the username and password (admin and admin123 respectively).

Non-LocalHost:
  Make sure both the server and client are on the same network, go into client_network.py and on line 6 change "localhost" to the servers IP address, (can be retrieves if server types ipconfig into terminal). Then run server.py first, then run client_gui.py. From there enter the username and password (admin and admin123 respectively).

