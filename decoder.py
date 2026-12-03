import can
from can_bus import get_bus
import ftcan

class Decoder:
    def __init__(self, on_snapshot):
        self.bus = get_bus()
        self.listener = can.BufferedReader()
        self.notifier = can.Notifier(self.bus, [self.listener])
        self.on_snapshot = on_snapshot

    def poll(self):
        msg = self.listener.get_message(0.0)
        if not msg:
            return

        try:
            snapshot = ftcan.parse_snapshot(msg.data)
            self.on_snapshot(snapshot)
        except Exception:
            pass




        





