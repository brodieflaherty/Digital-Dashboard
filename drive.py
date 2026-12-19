"""
The simulated data path, driven by the control panel:

    pedals -> engine model -> simulated FuelTech ECU -> virtual CAN bus
           -> decoder -> gauge values

Engine data takes the CAN route, like it will in the car. Turn signals and
warning lamps come straight from the panel, because in the car they come from
the car's own wiring (through the ADC / optocoupler board), not from the ECU.
"""

from can_bus import shutdown_bus
from decoder import Decoder
from ecu import ECU
from engine import Engine

TANK_UNITS = 200.0   # engine.py's full tank


class DrivePipeline:
    def __init__(self):
        self.engine = Engine()
        self.ecu = ECU()
        self.decoded = {}
        self.decoder = Decoder(on_snapshot=self.decoded.update)

    def step(self, dt, throttle, brake):
        self.engine.set_inputs(throttle, brake)
        self.engine.step(dt)
        self.ecu.send_snapshot(self.engine.snapshot())
        self.decoder.poll()

    def close(self):
        self.decoder.stop()
        shutdown_bus()


def display_packet(decoded, panel):
    """Everything the displays need, from the decoded CAN values plus the
    panel's lamps. Carries the keys for both e24_cluster.py and display.py."""
    oil_temp = decoded.get("oil_temp", 235)
    fuel_level = decoded.get("fuel_level", TANK_UNITS)
    packet = {
        "speed": decoded.get("speed", 0.0),
        "rpm": decoded.get("rpm", 0),
        # display.py keys
        "oil_temp": oil_temp,
        "fuel_level": fuel_level,
        # e24_cluster.py keys. The engine model has one temperature, which
        # settles at 260 (mid gauge); map it onto the coolant gauge so mid
        # gauge lands on 195 F.
        "coolant_temp": 195 + (oil_temp - 260) * 3,
        "fuel_pct": fuel_level / TANK_UNITS * 100,
    }
    packet.update(panel.turn_signals())
    packet.update(panel.warnings)
    return packet


def panel_readout(packet):
    return {
        "SPEED": f"{packet['speed']:.0f} mph",
        "RPM": f"{packet['rpm']:.0f}",
        "FUEL": f"{packet['fuel_pct']:.0f} %",
    }
