import time
import threading
from engine import Engine
from pedals import PedalGUI
from ecu import ECU
from decoder import Decoder
from telemetry import TelemetrySender

DT = 0.02  # 50 Hz

def main():
    engine = Engine()
    ecu = ECU()
    telemetry = TelemetrySender("localhost", 5005) # RASPBERRY PI IP 192.168.1.183

    decoder = Decoder(on_snapshot=telemetry.send)

    def loop():
        last = time.time()
        while True:
            now = time.time()
            dt = now - last
            last = now

            engine.step(dt)
            ecu.send_snapshot(engine.snapshot())
            decoder.poll()

            time.sleep(DT)

    threading.Thread(target=loop, daemon=True).start()

    gui = PedalGUI(engine)
    gui.run()

if __name__ == "__main__":
    main()
