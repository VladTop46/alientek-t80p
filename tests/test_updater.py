import sys,unittest
from pathlib import Path
from updater import *
class Tests(unittest.TestCase):
    def test_packet(self):
        p=encode(16,0); self.assertEqual(len(p),65); self.assertEqual(decode(p[1:],16,0),b'')
        corrupt=bytearray(p[1:]); corrupt[4]^=1
        with self.assertRaises(ValueError): decode(corrupt,16,0)
        with self.assertRaises(ValueError): decode(p[1:],17,0)
    def test_flash(self):
        stock=load_stock(REFERENCE); calls=[]; progress=[]
        def exchange(c,s,p):
            calls.append((c,s,p))
            if c==16: return DEVICE.pack(b'ATK-PTT80P',4,1,1,187,b'123456789012',2026,10,16)
            return b'\1'
        flash(exchange,stock,lambda n,t: progress.append((n,t)))
        self.assertEqual([x[0] for x in calls[:3]],[16,17,18]); self.assertEqual(calls[-1],(20,0,b''))
        chunks=calls[3:-1]; self.assertEqual(len(chunks),878); self.assertEqual(b''.join(p for c,s,p in chunks),stock[1]); self.assertTrue(all(c==19 and s==i%256 for i,(c,s,p) in enumerate(chunks)))
        self.assertEqual(progress[-1],(50920,50920))
        def reject(c,s,p):
            if c==16: return exchange(c,s,p)
            if c==17: return b'\0'
            self.fail('Should stop after rejection')
        with self.assertRaises(RuntimeError): flash(reject,stock)
if __name__=='__main__':
    REFERENCE=sys.argv.pop(1); unittest.main()
