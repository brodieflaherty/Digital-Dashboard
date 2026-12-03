import socket
import json
import time

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
sock.bind(("0.0.0.0", 5005))

print("Listening on UDP port 5005...\n")

while True:
    data, addr = sock.recvfrom(4096)
    payload = json.loads(data.decode())

    print("From:", addr)
    for k, v in payload.items():
        print(f"  {k:>14}: {v}")
    print("-" * 30)
    time.sleep(5.0)

