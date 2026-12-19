"""
The control panel in its own window, for driving a display somewhere else:
the Pi's cluster over the network, or a second window on this computer.

    python vehicle_controls.py                  # send to this computer
    python vehicle_controls.py 192.168.1.183    # send to the Pi

The pedals drive the engine model, whose data goes through the simulated
ECU and CAN bus (drive.py). The decoded values, turn signals and warning
lamps are sent as UDP JSON to port 5005, where e24_cluster.py --source udp
or display.py picks them up.

For everything in one window, run main.py instead.
"""

import argparse
import json
import socket

import pygame

from controls import PANEL_H, ControlPanel
from drive import DrivePipeline, display_packet, panel_readout

SEND_HZ = 50


def main():
    parser = argparse.ArgumentParser(description="Vehicle controls, sending to a display over UDP")
    parser.add_argument("ip", nargs="?", default="127.0.0.1",
                        help="display's IP address (default this computer)")
    parser.add_argument("--port", type=int, default=5005)
    args = parser.parse_args()

    print(f"Sending to display at {args.ip}:{args.port}")
    pygame.init()
    pygame.display.set_caption(f"Vehicle Controls -> {args.ip}:{args.port}")
    screen = pygame.display.set_mode((1100, PANEL_H))
    panel = ControlPanel()
    pipeline = DrivePipeline()
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    address = (args.ip, args.port)
    clock = pygame.time.Clock()

    running = True
    try:
        while running:
            dt = clock.tick(SEND_HZ) / 1000.0
            for event in pygame.event.get():
                if panel.handle_event(event):
                    continue
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN and event.key in (pygame.K_ESCAPE, pygame.K_q):
                    running = False

            pipeline.step(dt, panel.throttle, panel.brake)
            packet = display_packet(pipeline.decoded, panel)
            if panel.consume_trip_reset():
                packet["trip_reset"] = True
            panel.readout = panel_readout(packet)
            try:
                sock.sendto(json.dumps(packet).encode(), address)
            except OSError as e:
                print(f"Error sending data: {e}")

            panel.draw(screen, screen.get_rect(), dt)
            pygame.display.flip()
    finally:
        pipeline.close()
        pygame.quit()


if __name__ == "__main__":
    main()
