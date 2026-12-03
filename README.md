# E24 Digital Dash

**A Raspberry Pi digital instrument cluster for a 1980s BMW 6 Series, reading live engine data
over CAN bus from an aftermarket ECU.**

![E24 cluster on simulated data](e24_screenshot.png)

## About this project

The goal of this project is to modernize my brother's 1980s BMW E24 6 Series while keeping
its classic look. The car is getting a new engine run by a FuelTech FT450/FT550 ECU, but its
original analog gauges were built long before cars had data networks and can't show what the
new ECU knows.

So I'm replacing the gauge cluster with a screen that looks like the original E24 dash. Behind
it, a Raspberry Pi reads live engine data from the ECU over CAN bus, along with signals from
the car's own wiring, and drives the gauges in real time.

**What I built**

- **A dashboard UI:** `display.py`, a Tkinter dashboard with animated needles, a rolling
  odometer and trip meter, turn signals and warning lights, fed by UDP JSON.
- **CAN protocol code:** `ftcan.py` implements FuelTech's FTCAN 2.0 format, building and
  parsing 29-bit extended CAN IDs and 8-byte payloads.
- **A full simulation of the data path:** an engine model driven by on-screen gas and brake
  pedals feeds a simulated ECU, which sends FTCAN frames onto a virtual CAN bus. A decoder reads
  them back and forwards the values over UDP to the dashboard, so everything can be tested
  without a car.
- **The system design:** splitting data sources (ECU over CAN, car wiring through an ADC and
  optocouplers) from the display with a simple UDP interface, so each side can be built and
  tested on its own.

**Skills shown:** Python, CAN bus and binary protocol decoding (python-can), Raspberry Pi,
GUI programming (Tkinter, pygame), UDP networking, automotive electrical integration and
hardware planning.

**Status:** in progress. The display runs on simulated data and the FTCAN code works on a
virtual bus. Next is connecting to the real ECU on the bench and building the interface board
for fuel level and warning lamps. See the [roadmap](#roadmap).

---

## How it works

```
FuelTech FT450/FT550 ──CAN (FTCAN 2.0, 1 Mbit/s)──► CAN HAT ─┐
                                                              ├─► Raspberry Pi ──► decoder ──UDP JSON :5005──► cluster on screen
Car wiring (fuel sender, lamps, turn signals) ──► ADC / optocouplers ─┘
```

1. **Engine data** (RPM, coolant temp, oil pressure and temp, gear, speed) comes from the
   FuelTech ECU's CAN broadcast. The E24 has no factory CAN bus, so the ECU is the only CAN source.
2. **Everything else** (fuel level, turn signals, high beam, warning lamps) is read from the
   car's own wiring through an ADS1115 ADC and optocoupler board.
3. A **decoder** turns that into small JSON packets and sends them over UDP to port 5005.
4. The **cluster** listens on port 5005 and draws the gauges. Because the display only sees UDP
   JSON, it can be developed and tested on a laptop with no car attached.

The Pi only ever **listens** on the ECU's CAN network. It never transmits, so it cannot upset the engine.

## What's in the repo

| File | What it is |
| --- | --- |
| `e24_cluster.py` | E24-style cluster: the original cluster artwork with live needles for speed, RPM, fuel economy, coolant and fuel, plus turn signals. Runs on simulated data or live UDP data |
| `e24_face.png` | The E24 cluster artwork the needles are drawn on |
| `e24_screenshot.png` | Screenshot of the cluster running |
| `display.py` | Tkinter dashboard with animated needles, rolling odometer, trip meter and warning lights. Listens on UDP port 5005 |
| `main.py` | Runs the full simulation: engine model, pedal controls, simulated ECU, CAN decoder and UDP sender |
| `ftcan.py` | FTCAN 2.0 helpers: build and parse 29-bit CAN IDs and payloads |
| `can_bus.py` | Opens the CAN bus (a virtual bus for now, the real `can0` later) |
| `ecu.py` | Simulated FuelTech ECU that sends FTCAN frames onto the bus |
| `decoder.py` | Reads CAN frames and decodes them into gauge values |
| `engine.py` | Engine model that turns gas and brake input into speed, RPM, oil temp and fuel use |
| `pedals.py` | On-screen gas and brake pedals for driving the simulation |
| `telemetry.py` | Sends decoded values to the dashboard as UDP JSON |
| `vehicle_controls.py` | Standalone control panel that sends data straight to the dashboard, with buttons for warning lights and trip reset |
| `udp_sniffer.py` | Prints incoming UDP packets, for debugging |
| `*.png` | Dashboard background, fuel tank and warning light icons, pedal images |
| `requirements.txt` | Python dependencies |

## Quick start (laptop or Pi)

Needs Python 3.10 or newer.

```bash
git clone https://github.com/brodieflaherty/Digital-Dashboard.git
cd Digital-Dashboard
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt pygame
```

Run the full simulation: the dashboard in one terminal, the engine, ECU and CAN decoder in another.
Hold the gas pedal to drive.

```bash
python display.py     # terminal 1: dashboard, listening on UDP 5005
python main.py        # terminal 2: pedals -> engine -> ECU -> CAN -> decoder -> UDP
```

Or run the E24-style cluster on its own simulated data:

```bash
python e24_cluster.py                 # windowed
python e24_cluster.py --fullscreen    # on the Pi's dash screen
python e24_cluster.py --source udp    # wait for live data on UDP port 5005
```

Keys: `Esc` or `Q` quits, `F` toggles fullscreen.

### Send a test packet

With the cluster running in `--source udp` mode, this sends one reading from another terminal:

```bash
python3 -c "import socket,json; socket.socket(socket.AF_INET,socket.SOCK_DGRAM).sendto(json.dumps({'speed':60,'rpm':3000}).encode(),('127.0.0.1',5005))"
```

## Data format (UDP port 5005)

Anything that sends JSON like this to UDP port 5005 can drive the cluster. Every key is optional.

```json
{
  "speed": 62.5,
  "rpm": 2400,
  "coolant_temp": 195,
  "fuel_pct": 70,
  "gear": 4,
  "economy": 9.5,
  "left_turn": false,
  "right_turn": false
}
```

| Key | Unit |
| --- | --- |
| `speed` | mph |
| `rpm` | rev/min |
| `coolant_temp` | °F |
| `fuel_pct` | 0 to 100 |
| `economy` | L/100 km (E24 cluster only) |
| `left_turn`, `right_turn` | true / false |

`display.py` uses the same port with slightly different keys (`oil_temp`, `fuel_level`, plus
warning lamps such as `brake`, `oil`, `battery`, `high_beams` and `trip_reset`).

## Hardware

| Part | Example |
| --- | --- |
| Raspberry Pi | Pi 5, 4 GB (Pi 4 also fine) |
| CAN interface (must do 1 Mbit/s) | Waveshare 2-CH CAN HAT (MCP2515), PiCAN3, or CANable 2.0 USB |
| ADC for fuel level and spare sensors | ADS1115 4-channel I2C board |
| Optocoupler board for lamps and pulses | 4 to 8 channel 12 V isolation board |
| Power | 5 V 5 A automotive buck converter with ignition-sensed delayed shutdown, on a fused 3 A feed |
| Storage | 32 GB high-endurance microSD |
| Screen | The E24 artwork fits 1024x600 or 1280x800 best |

## Setting up CAN on the Pi

FTCAN 2.0 runs at **1 Mbit/s with 29-bit extended IDs**, not the 500k used on most cars.
Bring the interface up in listen-only mode:

```bash
sudo ip link set can0 type can bitrate 1000000 listen-only on
sudo ip link set can0 up
candump can0          # from can-utils, to check frames are arriving
```

The FuelTech's "simplified broadcast" sends the useful channels at 100 Hz:

| Message ID | Channels |
| --- | --- |
| 0x600 | TPS, MAP, air temp, engine temp |
| 0x601 | Oil pressure, fuel pressure, water pressure, gear |
| 0x602 | Exhaust O2, RPM, oil temp |
| 0x603 | Wheel speeds |
| 0x608 | Oil temp, transmission temp, fuel consumption, brake pressure |

Reference: [FuelTech FTCAN 2.0 protocol (PDF)](https://files.fueltech.net/manual/Ingles/Protocol_FTCAN20.pdf).

## Wiring and safety

- Join the CAN network at the FuelTech's CAN connector with twisted pair, keeping any stub under 30 cm.
- Check termination with everything off: about 60 Ω between CAN-H and CAN-L means it is
  already terminated, so leave the HAT's resistor off. About 120 Ω means the Pi should add the second one.
- **Never connect 12 V car wires to the Pi directly.** Every car signal goes through an
  optocoupler or a voltage divider, with the Pi's 3.3 V inputs as the limit.
- Ground at one solid point shared with the ECU ground.
- Before driving on the road, make sure every legally required warning (charge, brake, oil
  pressure, turn signals, high beam, speed) shows on the new display.

## Roadmap

- [x] E24-style cluster with live needles, running on simulated data
- [x] UDP JSON interface between data source and display
- [x] FTCAN 2.0 encode/decode on a virtual CAN bus
- [ ] Enable CAN output in FTManager and log real frames with `candump -l can0`
- [ ] Confirm the FT450/FT550 product ID (`ftcan.py` currently assumes the FT500's `0x280`)
- [ ] Decode the simplified broadcast (0x600 to 0x608) into the cluster's JSON
- [ ] Switch `can_bus.py` from the virtual bus to the real `can0` at 1 Mbit/s
- [ ] Build the ADC and optocoupler board for fuel level, lamps and turn signals
- [ ] Auto-start the cluster on boot and shut down cleanly with the ignition
- [ ] Mount the screen in the original cluster housing

## Configuration

Units and ranges are constants at the top of `e24_cluster.py`. The defaults are mph, °F and
an RPM redline of 6500. Change them there to match the engine. The E24 needle positions were
measured from the artwork's ticks (the GEOMETRY section of `e24_cluster.py`), so re-measure
them if the artwork changes.
