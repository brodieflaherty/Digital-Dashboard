

import can

_bus = None

def get_bus() -> can.Bus:
    """
    Return the singleton CAN bus instance.
    Creates it on first access.
    """
    global _bus

    if _bus is None:
        _bus = can.Bus(
            interface="virtual",
            channel="ftcan",
            bitrate=500000,
            receive_own_messages=True
        )

    return _bus


def shutdown_bus():
    """
    Cleanly shut down the CAN bus.
    Must be called AFTER all Notifiers are stopped.
    """
    global _bus

    if _bus is not None:
        _bus.shutdown()
        _bus = None
