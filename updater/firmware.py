"""ATK inspection and validation for the tested T80P V4.0 layout."""
import datetime
import hashlib
import re
import struct
from pathlib import Path

HEADER = struct.Struct('<16sBBHHHIHBB')
REFERENCE_SHA256 = "c6572c35e4fcb87fd03bf788c285e290ba522f659034ef6f5ff57e8f86d03f8a"
TARGET_MODEL = b'ATK-PTT80P'
MAX_TESTED_SIZE = 52200

def crc16_modbus(data):
    crc = 0xffff
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ (0xa001 if crc & 1 else 0)
    return crc

def decode_block(block, pos):
    if not 0 <= pos < len(block):
        raise ValueError('ATK key position outside block')
    a = block[pos]
    j = a
    while j >= len(block):
        j >>= 1
    k = block[j]
    return bytes(x if i in (pos, j) else ((x ^ k) - a) & 255
                 for i, x in enumerate(block))

def decode_payload(payload, chunk, pos):
    if not 1 <= chunk <= 58 or not 0 <= pos < chunk:
        raise ValueError('Unsupported ATK block/key layout')
    return b''.join(decode_block(payload[i:i+chunk], pos)
                    for i in range(0, len(payload), chunk))

def inspect_bytes(data, filename=''):
    if len(data) < HEADER.size:
        raise ValueError('Incomplete ATK header')
    model_raw, chunk, pos, addr, app_ver, crc, size, year, month, day = HEADER.unpack_from(data)
    model = model_raw.rstrip(b'\0').decode('ascii')
    if not re.fullmatch(r'ATK-[A-Za-z0-9_-]+', model):
        raise ValueError('Invalid model identifier')
    date = datetime.date(year, month, day)
    m = re.search(r'_v(\d)(\d)(\d)(?:_|\.)', filename, re.I)
    digest = hashlib.sha256(data).hexdigest()
    payload = data[HEADER.size:]
    valid = size > 0 and size == len(payload)
    decoded_crc = None
    decode_error = None
    if valid and size <= MAX_TESTED_SIZE:
        try:
            decoded_crc = crc16_modbus(decode_payload(payload, chunk, pos))
        except ValueError as exc:
            decode_error = str(exc)
    if not valid:
        flash_error = 'Declared payload size mismatch'
    elif model_raw.rstrip(b'\0') != TARGET_MODEL:
        flash_error = 'Expected ATK-PTT80P model'
    elif (chunk, pos, addr, app_ver) != (58, 30, 1, 1):
        flash_error = 'Header layout differs from tested T80P V4.0 (58/30/1/1)'
    elif size > MAX_TESTED_SIZE:
        flash_error = f'Payload exceeds tested {MAX_TESTED_SIZE}-byte image size'
    elif decode_error:
        flash_error = decode_error
    elif decoded_crc != crc:
        flash_error = 'Decoded firmware CRC16 mismatch'
    else:
        flash_error = None
    return dict(header_crc=f"0x{crc:04X}",
                diagnostic_crc=f"0x{crc16_modbus(payload):04X}",
                decoded_crc=f"0x{decoded_crc:04X}" if decoded_crc is not None else '—',
                crc_ok=decoded_crc is not None and decoded_crc == crc,
                flash_error=flash_error, flash_allowed=flash_error is None,
                app_ver=app_ver, chunk=chunk, key_pos=pos, app_addr=addr,
                reference_match=digest==REFERENCE_SHA256, model=model,
                version='.'.join(m.groups()) if m else '—', total=len(data),
                payload=len(payload), declared=size, date=str(date), sha=digest, valid=valid)

def inspect_file(path):
    p = Path(path)
    return inspect_bytes(p.read_bytes(), p.name)

def validated_image(raw):
    info = inspect_bytes(raw)
    if info['flash_error']:
        raise ValueError(info['flash_error'])
    return raw[:HEADER.size], raw[HEADER.size:], info['chunk']
