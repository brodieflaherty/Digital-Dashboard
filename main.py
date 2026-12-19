"""
Runs the whole simulation in one window: the E24 cluster on top, the vehicle
controls underneath.

    pedals -> engine -> simulated ECU -> virtual CAN bus -> decoder -> cluster

    python main.py                 # windowed
    python main.py --fullscreen

Takes the same options as e24_cluster.py (this is e24_cluster.py's default
"drive" mode).
"""

import e24_cluster

if __name__ == "__main__":
    e24_cluster.main()
