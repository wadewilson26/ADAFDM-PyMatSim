import socket
import time

PHONE_IP = "10.68.48.137"
UDP_PORT = 5005

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

print(f"💻 Sending test commands to phone at {PHONE_IP}...")
for mode in [0, 1, 0, 1]:
    msg = f"MODE:{mode}".encode()
    sock.sendto(msg, (PHONE_IP, UDP_PORT))
    print(f"Sent: MODE:{mode}")
    time.sleep(1)