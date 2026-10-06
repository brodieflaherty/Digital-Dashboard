# Gauge cluster prototype

A pygame digital cluster showing speed, RPM, fuel and coolant temp, plus gear and turn signals.
It runs on simulated data out of the box and scales to any screen (designed at 1280x480, the
common bar-display size for dash swaps; also tested at 1920x720).

![screenshot](screenshot.png)

## Run it (Mac or Pi)

```
source venv/bin/activate        # your existing venv
pip install pygame
python cluster.py               # simulated drive, windowed
python cluster.py --fullscreen  # on the Pi's dash screen
```

Keys: `Esc`/`Q` quit, `F` toggles fullscreen. `--size 1920x720` picks another window size.

## Real data later

`python cluster.py --source udp` listens on UDP port 5005 (the same port your `display.py` uses)
for JSON like:

```
{"speed": 62.5, "rpm": 2400, "fuel_pct": 70, "coolant_temp": 195, "gear": 4,
 "left_turn": false, "right_turn": false}
```

`send_fake_data.py` sends that format from the simulator so you can test the path end to end.
A CAN/FTCAN decoder only needs to send the same JSON to drive the cluster.

## Pi notes

- On Raspberry Pi OS with a desktop this runs as-is. On Pi OS Lite (no desktop), run it from
  the console and SDL will draw straight to the screen via KMS/DRM.
- Units are mph and degrees F, with RPM redline at 6500. Change the constants at the top of
  `cluster.py` to match the car.

## E24 version (your artwork)

`e24_cluster.py` uses your dashboard artwork (`e24_face.png`, with the black marker strokes
cleaned off the coolant and fuel gauges) and draws live needles on top: speed, RPM, fuel
economy, coolant and fuel. Turn signals light up in the empty middle box.

```
python e24_cluster.py                  # simulated data
python e24_cluster.py --fullscreen     # on the Pi
python e24_cluster.py --source udp     # real data, same JSON as above (+ optional "economy" in L/100km)
```

The needle angles were measured from the ticks on the artwork, so they line up with the printed
scales. The artwork's shape suits 1024x600 or 1280x800 screens best; on wide bar screens
(1280x480, 1920x720) it trims the empty space above and below the gauges.

![E24 screenshot](e24_screenshot.png)
