import unittest, sys, os
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"desktop"))
from app import seal, unpack, packets, Assembly
class ProtocolTests(unittest.TestCase):
    def test_roundtrip(self):
        for data in (b"",b"hello",os.urandom(4096)):
            key=os.urandom(32);a=Assembly();result=None
            for p in packets(seal(key,"test.pdf",data)):
                self.assertEqual(len(p),32);result=a.feed(p)
            self.assertEqual(unpack(key,result),("test.pdf",data))
    def test_wrong_key_and_tamper(self):
        k=os.urandom(32);b=seal(k,"x",b"data")
        with self.assertRaises(Exception):unpack(os.urandom(32),b)
        with self.assertRaises(Exception):unpack(k,b[:-1]+bytes([b[-1]^1]))
    def test_missing_packet(self):
        p=list(packets(seal(os.urandom(32),"x",b"x"*200)))
        a=Assembly();a.feed(p[0])
        with self.assertRaises(ValueError):a.feed(p[2])
if __name__=="__main__":unittest.main()
