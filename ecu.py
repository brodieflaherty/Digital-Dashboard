import can
from can_bus import get_bus
import ftcan

class ECU:
    def __init__(self):
        self.bus = get_bus()

    def send_snapshot(self, snapshot: dict):
        payload = ftcan.build_snapshot(snapshot)

        msg = can.Message(
            arbitration_id=ftcan.build_can_id("default"),
            data=payload,
            is_extended_id=True
        )

        self.bus.send(msg)
