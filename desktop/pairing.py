"""AirLink v2: pinned X25519 peer identities, fresh AES keys per transfer."""
import hashlib, hmac, json, os, tempfile
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey, X25519PublicKey
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

def public(private):
    return private.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)

def fingerprint(a,b):
    digest=hashlib.sha256(b"AirLink pairing v2"+b"".join(sorted((a,b)))).hexdigest()[:20].upper()
    return "-".join(digest[i:i+4] for i in range(0,len(digest),4))

def session_key(private,peer,hello,reply):
    if len(hello)!=49 or hello[:1]!=b"H" or len(reply)!=49 or reply[:1]!=b"R":
        raise ValueError("Invalid handshake")
    shared=private.exchange(X25519PublicKey.from_public_bytes(peer))
    return HKDF(algorithm=hashes.SHA256(),length=32,
        salt=hashlib.sha256(hello+reply).digest(),info=b"AirLink v2 AES-256-GCM").derive(shared)

def proof(key,label,payload=b""):
    return hmac.digest(key,b"AirLink v2 "+label+payload,"sha256")

class Identity:
    def __init__(self,folder,port):
        self.folder=Path(folder)
        self.folder.mkdir(mode=0o700,parents=True,exist_ok=True)
        self.path=self.folder/(hashlib.sha256(port.encode()).hexdigest()+".json")
        if self.path.exists():
            obj=json.loads(self.path.read_text(encoding="utf-8"))
            self.private=X25519PrivateKey.from_private_bytes(bytes.fromhex(obj["private"]))
            self.peer=bytes.fromhex(obj["peer"]) if obj.get("peer") else None
        else:
            self.private=X25519PrivateKey.generate(); self.peer=None; self.save()
        self.public=public(self.private)
    def save(self):
        raw=self.private.private_bytes(serialization.Encoding.Raw,serialization.PrivateFormat.Raw,serialization.NoEncryption())
        fd,p=tempfile.mkstemp(dir=self.folder)
        try:
            with os.fdopen(fd,"w",encoding="utf-8") as f:
                json.dump({"private":raw.hex(),"peer":self.peer.hex() if self.peer else None},f)
            os.replace(p,self.path)
        finally:
            if os.path.exists(p):os.unlink(p)
    def needs_approval(self,peer):
        if peer==self.public:raise ValueError("Peer has the same identity")
        if self.peer is not None and self.peer!=peer:
            raise ValueError("Peer changed. Reset pairing on both devices only if expected.")
        return self.peer is None
    def trust(self,peer):
        self.peer=peer;self.save()
