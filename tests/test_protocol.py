import unittest, sys, os
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"desktop"))
from app import seal, unpack, packets, Assembly, PAYLOAD, BATCH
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
class PairingTests(unittest.TestCase):
    def test_automatic_key_and_pin(self):
        from pairing import Identity, session_key, fingerprint, proof
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as folder:
            a,b=Identity(folder,"A"),Identity(folder,"B")
            hello=b"H"+a.public+os.urandom(16)
            reply=b"R"+b.public+os.urandom(16)
            ka=session_key(a.private,b.public,hello,reply)
            kb=session_key(b.private,a.public,hello,reply)
            self.assertEqual(ka,kb)
            self.assertEqual(fingerprint(a.public,b.public),fingerprint(b.public,a.public))
            self.assertEqual(unpack(kb,seal(ka,"test.txt",b"hello")),("test.txt",b"hello"))
            self.assertNotEqual(ka,session_key(a.private,b.public,hello,b"R"+b.public+os.urandom(16)))
            self.assertEqual(proof(ka,b"ready"),proof(kb,b"ready"))
            a.trust(b.public)
            a=Identity(folder,"A")
            self.assertFalse(a.needs_approval(b.public))
            with self.assertRaises(ValueError):a.needs_approval(os.urandom(32))
class BatchTests(unittest.TestCase):
    def test_batch_wire(self):
        from app import Wire
        from collections import deque
        class Serial:
            def __init__(self):self.frames=[]
            def write(self,p):self.frames.append(p)
            def readline(self):return b"OK\r\n"
        class Worker:
            def isInterruptionRequested(self):return False
        s=Serial();w=Wire(s,Worker());blob=os.urandom(1024)
        w.send(blob)
        a=Assembly();out=None
        for frame in s.frames:
            self.assertEqual(frame[:1],b"B")
            self.assertTrue(1<=frame[1]<=BATCH)
            self.assertEqual(len(frame),2+32*frame[1])
            for i in range(frame[1]):
                out=a.feed(frame[2+i*32:34+i*32])
        self.assertEqual(out,blob)
        self.assertLess(len(s.frames),(len(blob)+PAYLOAD-1)//PAYLOAD)
class RetryTests(unittest.TestCase):
    def test_duplicate_packets(self):
        blob=os.urandom(1024);a=Assembly();out=None
        for p in packets(blob):
            result=a.feed(p)
            if result is not None:out=result
            self.assertIsNone(a.feed(p))
        self.assertEqual(out,blob)
class CompressionTests(unittest.TestCase):
    def test_compressible_and_random_files(self):
        key=os.urandom(32)
        for data in (b"A"*100000,os.urandom(100000),b""):
            blob=seal(key,"file.bin",data)
            self.assertEqual(unpack(key,blob),("file.bin",data))
            if len(data) and data[:100]==b"A"*100:self.assertLess(len(blob),1000)
            a=Assembly();out=None
            for p in packets(blob):
                self.assertEqual(len(p),32)
                out=a.feed(p)
            self.assertEqual(out,blob)
if __name__=="__main__":unittest.main()
