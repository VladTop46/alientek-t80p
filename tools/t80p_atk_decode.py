#!/usr/bin/env python3
"""Read-only ATK decoder, verified with T80P V4.0 firmware 4.0.5."""
import argparse
import hashlib
import struct
from pathlib import Path

HEADER = struct.Struct("<16sBBHHHIHBB")
MENU_TABLES = {"zh-CN": 0xB728, "en": 0xB764, "zh-TW": 0xB7A0, "ja": 0xB7DC}
REFERENCE_SHA256 = "c6572c35e4fcb87fd03bf788c285e290ba522f659034ef6f5ff57e8f86d03f8a"

def crc16(data):
    crc = 0xFFFF
    for value in data:
        crc ^= value
        for _ in range(8):
            crc = (crc >> 1) ^ (0xA001 if crc & 1 else 0)
    return crc

def transform_block(block, pos, inverse=True):
    if not 0 <= pos < len(block):
        raise ValueError("Key position outside block")
    a = block[pos]
    j = a
    while j >= len(block):
        j >>= 1
    k = block[j]
    return bytes(
        x if i in (pos, j) else ((x ^ k) - a) & 255 if inverse
        else ((x + a) & 255) ^ k
        for i, x in enumerate(block)
    )

def decode(raw):
    if len(raw) < HEADER.size:
        raise ValueError("Incomplete header")
    model, chunk, pos, app_addr, app_ver, expected, size, year, month, day = HEADER.unpack_from(raw)
    if not model.startswith(b"ATK-") or not 1 <= chunk <= 58 or pos >= chunk:
        raise ValueError("Unsupported ATK header")
    payload = raw[HEADER.size:]
    if not size or len(payload) != size:
        raise ValueError("Payload size mismatch")
    plain = b"".join(transform_block(payload[i:i+chunk], pos)
                     for i in range(0, size, chunk))
    actual = crc16(plain)
    if actual != expected:
        raise ValueError(f"Decoded CRC mismatch: expected {expected:04X}, got {actual:04X}")
    roundtrip = b"".join(transform_block(plain[i:i+chunk], pos, False)
                         for i in range(0, size, chunk))
    if roundtrip != payload:
        raise ValueError("Round-trip mismatch")
    return plain, (model.rstrip(b"\0"), chunk, pos, expected)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("-o", "--output", type=Path)
    parser.add_argument("--menu", action="store_true", help="Print all four menu tables (4.0.5 reference only)")
    args = parser.parse_args()
    raw = args.input.read_bytes()
    plain, (model, chunk, pos, expected) = decode(raw)
    print(f"Model: {model.decode('ascii')}; block={chunk}; key position={pos}")
    print(f"CRC16/MODBUS: 0x{expected:04X} OK; round-trip: OK")
    print(f"Decoded size: {len(plain)}; SHA-256: {hashlib.sha256(plain).hexdigest()}")
    if args.menu:
        if hashlib.sha256(raw).hexdigest() != REFERENCE_SHA256:
            parser.error("--menu offsets are validated only for the reference 4.0.5")
        for lang, table in MENU_TABLES.items():
            print(f"\n{lang} (table 0x{table:X}, MCU address 0x{table+0x2800:X})")
            for n in range(15):
                address, = struct.unpack_from("<I", plain, table+n*4)
                off = address - 0x2800
                print(f"  {off:04X}: {plain[off:plain.index(0, off)].decode('gb18030')}")
    dest = args.output or args.input.with_suffix(".bin")
    # Never overwrite existing files, including the input.
    with dest.open("xb") as f:
        f.write(plain)
    print(f"Wrote {dest} (analysis only, not an ATK update file)")

if __name__ == "__main__":
    main()
