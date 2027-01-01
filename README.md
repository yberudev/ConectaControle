# Conecta Controle

**English** · [Português](README.pt-BR.md)

Connects a PlayStation controller to Linux over Bluetooth **the right way**, with a single button.
(The app itself is in Brazilian Portuguese.)

<p align="center">
  <img src="docs/conectando.png" width="300" alt="Window asking you to hold SHARE + PS">
  <img src="docs/conectado.png" width="300" alt="Window showing the controller connected">
</p>

## The problem

After you use the controller on a PS4, or plug it in with a cable, it can come back to your PC
only half paired. It looks connected, but no button works: Linux never stored its key
(`Bonded: no`), so BlueZ refuses the connection:

```
Rejected connection from !bonded device
```

This app removes that incomplete record and pairs the controller again from scratch. Bluetooth's
protection stays on, and no system file is changed.

## Install

```bash
git clone https://github.com/yberudev/ConectaControle.git
cd ConectaControle
./instala.sh
```

No password needed. Then look for **Conecta Controle** in your menu. To remove it:
`./instala.sh --remove`.

It needs `python3-gi`, `gir1.2-gtk-3.0` and `bluez`, which Linux Mint already includes.

## Use

1. Turn the PS4 off (unplug it if it wakes up by itself) and unplug the controller's cable.
2. Open the app and click **Conectar** (Connect).
3. Hold **SHARE + PS** (**Create + PS** on a PS5 controller) for about 5 seconds, until the light
   blinks quickly in pairs.
4. Wait for **Controle conectado** (Controller connected).

From then on, pressing **PS** is enough to reconnect. The controller remembers one device at a
time, so repeat these steps after using it on a console. To go back to the PS4, plug it in there
with the cable once.

From a terminal:

```bash
conecta-controle --terminal   # do everything in the terminal
conecta-controle --estado     # only show the controller's state
```

## What it does

1. Turns Bluetooth on if it is off.
2. Leaves the controller alone if it is already properly connected.
3. Asks you to unplug the cable, and drops the broken connection.
4. Waits for the controller to enter pairing mode. Only then does it remove the old pairing, and
   only that controller's.
5. Pairs, trusts and connects it, then checks that the buttons showed up and the connection holds.

Tested on Linux Mint 22.3 with a DualShock 4 (PS4) and a DualSense (PS5).

## Tests

```bash
python3 testes/testa.py
```

They use a fake Bluetooth and never touch your real one.

## License

[GPL-3.0](LICENSE). Independent project, not affiliated with Sony.
