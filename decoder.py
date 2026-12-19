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
        """Decode every frame that has arrived since the last call."""
        while True:
            msg = self.listener.get_message(0.0)
            if not msg:
                return
            try:
                snapshot = ftcan.parse_snapshot(msg.data)
            except Exception:
                continue
            self.on_snapshot(snapshot)

    def stop(self):
        self.notifier.stop()
