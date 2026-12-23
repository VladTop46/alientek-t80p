<div align="center">

# ALIENTEK T80P

**Russian firmware 4.0.5 · Native Linux updater · Reverse engineering**

[Русский README](README.md) · [Firmware](firmware/) · [Technical notes](docs/architecture.md)

<img src="assets/t80p-russian.webp" width="510" alt="Actual T80P showing the Russian no-tip warning">

*Russian Cyrillic running on the original device.*

</div>

## Overview

An unofficial collection of tools for the ALIENTEK T80P V4.0: a native PySide6
Linux HID updater, a Russian localization of the factory 4.0.5 firmware,
a reproducible patch builder, an ATK decoder and reverse-engineering notes.

Russian menus and warnings, embedded 8×16 Cyrillic glyphs, English language
preserved, and the original full-screen startup logo. No Windows, Wine,
external programmer or replacement operating system required.

## Hardware and safety

Target: **T80P V4.0 (CH32X035), factory firmware 4.0.5**.
USB upgrade mode is HID 413d:2107; the reported model must be ATK-PTT80P
and run_area must be 187. Do not use these images on T80 or other T80P revisions.
Russian firmware installation and rollback to stock have been successfully tested on one T80P V4.0.
This is not a comprehensive functional or thermal safety certification.

Remove the cold tip before updating. Confirm the hardware revision manually,
keep a factory image and recovery plan, and never disconnect during transfer.
CRC does not authenticate firmware or prove safe heating behavior.

## Install

Arch Linux:

```bash
sudo pacman -S --needed python python-hidapi pyside6
python updater/main.py
```

Other Linux systems (where compatible dependencies are available):

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python updater/main.py
```

The GUI defaults to Russian; choose English in the language selector.
For local systemd-logind sessions, install the provided targeted udev rule:

```bash
sudo install -m 0644 udev/70-alientek-t80p.rules /etc/udev/rules.d/
sudo udevadm control --reload-rules
```

Reconnect the device. Do not run the whole GUI as root.

## Flashing

With the device powered off and the cold tip removed, hold button B and connect
a direct USB data cable. Release B when the upgrade screen appears (see the
[manufacturer user manual](https://manuals.plus/m/d1959cee99c6c549293d0ff993ecd8e9d37e10c667c71fd41da74762ba58ff60)).
Read device information, select [the Russian ATK](firmware/T80P_v405_ru.atk),
check the decoded CRC, accept the non-reference image warning only if this is
the correct hardware, and wait for the final ACK. Check the version after restart.
Select Russian in the device language menu if needed.

To roll back, repeat with [the stock ATK](firmware/t80p_v405_en.atk).
See [SHA256SUMS](firmware/SHA256SUMS). The factory firmware belongs to ALIENTEK;
the Russian firmware is a modification of the original. All rights to upstream materials remain with their respective rights holders. See [NOTICE](NOTICE.md).

## Build and test

```bash
python localization/build_ru.py tools/t80p_atk_decode.py firmware/t80p_v405_en.atk build
cmp build/T80P_v405_ru.atk firmware/T80P_v405_ru.atk
python tests/run_tests.py
```

The builder uses a fixed reference SHA-256, frozen glyph bytes and precompiled
RISC-V hooks. The builder reproduces the Russian release byte-for-byte; offline tests use mocked USB.

- [Architecture and ATK notes](docs/architecture.md)
- [Detailed reverse engineering (Russian)](docs/reverse-engineering.ru.md)
- [Font provenance and regeneration](docs/font.md)
- [Credits and licensing notes](NOTICE.md)

Independent project, not affiliated with ALIENTEK.
