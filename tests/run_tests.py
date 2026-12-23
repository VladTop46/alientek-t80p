#!/usr/bin/env python3
"""Offline regression and release reproducibility tests; no HID access."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
env = dict(os.environ)
env["PYTHONPATH"] = str(ROOT / "updater")
sys.path.insert(0, str(ROOT / "updater"))
sys.path.insert(0, str(ROOT / "tools"))
from firmware import inspect_file, validated_image
from updater import flash, DEVICE
from t80p_atk_decode import decode

stock = ROOT / "firmware/t80p_v405_en.atk"
release = ROOT / "firmware/T80P_v405_ru.atk"
for name in ("test_firmware.py", "test_updater.py", "test_custom.py"):
    subprocess.run([sys.executable, str(ROOT / "tests" / name), str(stock)],
                   env=env, check=True)

raw = release.read_bytes()
assert hashlib.sha256(raw).hexdigest() == "72ea9aa07d910863278ba414f913109372a6b78e4398356986116bcdaebf3787"
info = inspect_file(release)
assert info["flash_allowed"] and info["crc_ok"] and not info["reference_match"]
assert info["decoded_crc"] == "0xFBF7" and info["payload"] == 52200
plain, _ = decode(raw)
assert len(plain) + 0x2800 == 0xF3E8
assert plain[0xEFA0-0x2800:0xEFA0-0x2800+1056] == (ROOT/"localization/font-8x16.bin").read_bytes()
calls = []
def exchange(cmd, seq, data):
    calls.append((cmd, seq, data))
    if cmd == 16:
        return DEVICE.pack(b"ATK-PTT80P", 4, 1, 1, 187, b"123456789012", 2026, 10, 16)
    return b"\x01"
flash(exchange, validated_image(raw))
assert calls[1][2] == raw[:32]
assert len([c for c in calls if c[0] == 19]) == 900
assert b"".join(p for c,s,p in calls if c == 19) == raw[32:]
assert calls[-1] == (20, 0, b"")
print("Final release: CRC, SHA256, glyphs and 900 mocked HID blocks OK")
with tempfile.TemporaryDirectory() as d:
    subprocess.run([sys.executable, str(ROOT/"localization/build_ru.py"),
                    str(ROOT/"tools/t80p_atk_decode.py"), str(stock), d], check=True)
    assert (Path(d)/release.name).read_bytes() == raw
print("Rebuilt final ATK matches supplied binary byte-for-byte")
