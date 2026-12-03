import socket
import json

class TelemetrySender:
    def __init__(self, ip, port):
        self.addr = (ip, port)
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    def send(self, snapshot: dict):
        self.sock.sendto(json.dumps(snapshot).encode(), self.addr)



