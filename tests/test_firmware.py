import unittest, tempfile
from pathlib import Path
from firmware import inspect_file, crc16_modbus
import sys
class Tests(unittest.TestCase):
    def test_crc(self):
        self.assertEqual(crc16_modbus(b'123456789'),0x4b37)
    def test_reference(self):
        data=Path(REFERENCE).read_bytes()
        a=inspect_file(REFERENCE)
        self.assertTrue(a['valid']); self.assertTrue(a['reference_match'])
        self.assertEqual(a['header_crc'],'0x9AC7'); self.assertEqual(a['diagnostic_crc'],'0x14B4')
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'test.atk'; p.write_bytes(data[:-1]); self.assertFalse(inspect_file(p)['valid'])
            p.write_bytes(data[:-1]+bytes([data[-1]^1])); self.assertFalse(inspect_file(p)['reference_match'])
            p.write_bytes(data[:12]); self.assertRaises(ValueError,inspect_file,p)
if __name__=='__main__':
    REFERENCE=sys.argv.pop(1)
    unittest.main()
