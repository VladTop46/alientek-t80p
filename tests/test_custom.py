"""Offline regression tests: altered ATK is never sent to real hardware."""
import sys
import tempfile
import unittest
from pathlib import Path
from firmware import HEADER, decode_payload, crc16_modbus, inspect_bytes, validated_image
from updater import load_firmware, flash, DEVICE

def fixture_modified(raw):
    fields=list(HEADER.unpack_from(raw))
    size=fields[6]
    chunk=fields[1]
    pos=fields[2]
    plain=bytearray(decode_payload(raw[HEADER.size:],chunk,pos))
    off=plain.index(b'14.Ver Info')
    plain[off:off+11]=b'14.TestInfo'  # fixture only, no executable code modified
    fields[5]=crc16_modbus(plain)
    encoded=bytearray()
    for start in range(0,size,chunk):
        block=plain[start:start+chunk]
        a=block[pos]
        j=a
        while j>=len(block): j>>=1
        k=block[j]
        encoded.extend(x if i in (pos,j) else ((x+a)&255)^k for i,x in enumerate(block))
    return HEADER.pack(*fields)+encoded

class CustomTests(unittest.TestCase):
    def setUp(self):
        self.raw=Path(REFERENCE).read_bytes()
        self.modified=fixture_modified(self.raw)

    def test_reference(self):
        a=inspect_bytes(self.raw)
        self.assertTrue(a['flash_allowed'])
        self.assertEqual(a['decoded_crc'],'0x9AC7')
        self.assertTrue(a['reference_match'])

    def test_custom_accepted_and_transmitted_unchanged(self):
        a=inspect_bytes(self.modified)
        self.assertTrue(a['flash_allowed'])
        self.assertTrue(a['crc_ok'])
        self.assertFalse(a['reference_match'])
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'modified.atk'
            p.write_bytes(self.modified)
            image=load_firmware(p)
        calls=[]
        def exchange(c,s,p):
            calls.append((c,s,p))
            if c==16:
                return DEVICE.pack(b'ATK-PTT80P',4,1,1,187,b'123456789012',2026,10,16)
            return b'\1'
        flash(exchange,image)
        self.assertEqual(calls[1][2], self.modified[:HEADER.size])
        self.assertEqual(b''.join(p for c,s,p in calls if c==19),self.modified[HEADER.size:])
        self.assertEqual(calls[-1],(20,0,b''))

    def test_corruption_rejected(self):
        corrupt=bytearray(self.modified)
        corrupt[HEADER.size+100]^=1
        self.assertFalse(inspect_bytes(corrupt)['crc_ok'])
        with self.assertRaises(ValueError): validated_image(corrupt)
        with self.assertRaises(ValueError): validated_image(self.modified[:-1])

    def test_wrong_model_rejected(self):
        wrong=bytearray(self.modified)
        wrong[:16]=b'ATK-PTT80'.ljust(16,b'\0')
        with self.assertRaises(ValueError): validated_image(wrong)

    def test_wrong_layout_rejected(self):
        wrong=bytearray(self.modified)
        wrong[18]=2
        with self.assertRaises(ValueError): validated_image(wrong)

    def test_flash_fails_before_usb_if_invalid(self):
        header,payload,chunk=validated_image(self.modified)
        corrupted=payload[:-1]+bytes([payload[-1]^1])
        def exchange(*args): self.fail('Invalid image reached USB')
        with self.assertRaises(ValueError): flash(exchange,(header,corrupted,chunk))

    def test_wrong_device_or_mode_refused(self):
        for model, area in [(b'ATK-PTT80',187),(b'ATK-PTT80P',1)]:
            def exchange(c,s,p):
                self.assertEqual(c,16)
                return DEVICE.pack(model,4,1,1,area,b'123456789012',2026,10,16)
            with self.assertRaises(ValueError): flash(exchange,validated_image(self.modified))

if __name__=='__main__':
    REFERENCE=sys.argv.pop(1)
    unittest.main()
