import hashlib, hmac, json, os, secrets, struct, sys, time, threading, zlib
from collections import deque
from itertools import islice
from updater import UpdateCheck, InstallerDownload, launch_installer, install_update, VERSION
from pairing import Identity, fingerprint, session_key, proof
from pathlib import Path
import serial
from serial.tools import list_ports
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from PySide6.QtCore import QThread, Signal, QTimer
from PySide6.QtWidgets import (QApplication, QWidget, QLabel, QVBoxLayout, QHBoxLayout,
 QComboBox, QLineEdit, QPushButton, QTextEdit, QFileDialog, QProgressBar, QMessageBox)

LIMIT = 10*1024*1024
AAD = b"AirLink-v3.1"
PAYLOAD=27
BATCH=12
def seal(key, name, data):
    compressed=zlib.compress(data,level=3)
    use_compressed=len(compressed)<len(data)
    meta = json.dumps({"name":name,"size":len(data),"sha256":hashlib.sha256(data).hexdigest(),"compressed":use_compressed},separators=(",",":")).encode()
    nonce = os.urandom(12)
    return nonce+AESGCM(key).encrypt(nonce,struct.pack("<I",len(meta))+meta+(compressed if use_compressed else data),AAD)

def unpack(key, blob):
    p=AESGCM(key).decrypt(blob[:12],blob[12:],AAD)
    n=struct.unpack("<I",p[:4])[0]
    m=json.loads(p[4:4+n]); data=p[4+n:]
    size=m["size"]
    if not isinstance(size,int) or not 0<=size<=LIMIT:raise ValueError("Invalid file size")
    if m.get("compressed"):
        dec=zlib.decompressobj();data=dec.decompress(data,size+1)
        if len(data)>size or not dec.eof or dec.unused_data or dec.unconsumed_tail:raise ValueError("Invalid compressed data")
    name=m["name"]
    if not name or name in (".","..") or "/" in name or "\\" in name or "\0" in name:
        raise ValueError("Invalid filename")
    if m["size"]!=len(data) or hashlib.sha256(data).hexdigest()!=m["sha256"]:
        raise ValueError("Integrity check failed")
    return name,data

def packets(blob):
    if not blob:raise ValueError("Empty transport frame")
    ident=os.urandom(1)[0]
    for i,off in enumerate(range(0,len(blob),PAYLOAD)):
        chunk=blob[off:off+PAYLOAD]
        if i>=1<<24:raise ValueError("Transfer too large")
        flags=len(chunk)|(0x80 if off+PAYLOAD>=len(blob) else 0)
        yield bytes([ident])+i.to_bytes(3,"little")+bytes([flags])+chunk.ljust(PAYLOAD,b"\x00")

class Assembly:
    def __init__(self):
        self.last_packet=None;self.reset()
    def reset(self):
        self.ident=None;self.index=0;self.data=bytearray()
    def feed(self,p):
        if len(p)!=32:raise ValueError("Invalid packet length")
        if p==self.last_packet:return None
        ident=p[0];i=int.from_bytes(p[1:4],"little");flags=p[4]
        n=flags&31;end=bool(flags&128)
        if flags&96 or not 1<=n<=PAYLOAD or (not end and n!=PAYLOAD):
            self.reset();raise ValueError("Malformed packet")
        if i==0:self.reset();self.ident=ident
        if ident!=self.ident or i!=self.index:
            self.reset();raise ValueError("Missing or reordered packet")
        self.data.extend(p[5:5+n]);self.index+=1;self.last_packet=p
        if len(self.data)>LIMIT+65536:
            self.reset();raise ValueError("Transfer too large")
        if end:
            blob=bytes(self.data);self.reset();return blob

class Wire:
    def __init__(self,s,worker):
        self.s=s; self.worker=worker; self.assembly=Assembly(); self.inbox=deque()
    def check(self):
        if self.worker.isInterruptionRequested():raise InterruptedError("Stopped")
    def read(self):
        self.check()
        line=self.s.readline().strip()
        if line==b"DATA":
            p=self.s.read(32)
            if len(p)!=32:self.assembly.reset();raise ValueError("Short serial frame")
            blob=self.assembly.feed(p)
            if blob is not None:self.inbox.append(blob)
            return b""
        if line.startswith(b"ERROR"):raise RuntimeError(line.decode(errors="replace"))
        return line
    def send(self,blob,progress=False):
        count=(len(blob)+PAYLOAD-1)//PAYLOAD
        source=iter(packets(blob));done=0;start=time.monotonic();last=0
        while True:
            batch=list(islice(source,BATCH))
            if not batch:break
            self.check();self.s.write(b"B"+bytes([len(batch)])+b"".join(batch))
            deadline=time.monotonic()+5
            while time.monotonic()<deadline:
                if self.read()==b"OK":break
            else:raise TimeoutError("Radio batch acknowledgement timed out")
            done+=len(batch)
            elapsed=max(time.monotonic()-start,0.001)
            if progress and (elapsed-last>=0.25 or done==count):
                sent=min(done*PAYLOAD,len(blob));speed=sent/elapsed
                self.worker.progress.emit(done*100//count)
                self.worker.speed.emit(f"{speed/1024:.1f} KiB/s • ETA {(len(blob)-sent)/max(speed,1):.0f}s")
                last=elapsed
    def receive(self,timeout=None,inactivity=False):
        deadline=None if timeout is None else time.monotonic()+timeout
        while not self.inbox:
            self.check()
            if deadline is not None and time.monotonic()>=deadline:raise TimeoutError("Peer response timed out")
            before=(self.assembly.ident,self.assembly.index)
            self.read()
            if inactivity and timeout is not None and before!=(self.assembly.ident,self.assembly.index):deadline=time.monotonic()+timeout
        return self.inbox.popleft()

class Worker(QThread):
    log=Signal(str); progress=Signal(int); pairing=Signal(str); speed=Signal(str)
    def __init__(self,port,folder,job=None):
        super().__init__();self.port=port;self.folder=Path(folder);self.job=job
        self.answer=threading.Event(); self.approved=False
    def approve(self,yes):
        self.approved=yes;self.answer.set()
    def confirm(self,identity,peer):
        code=fingerprint(identity.public,peer)
        self.log.emit("Peer verification code: "+code)
        if not identity.needs_approval(peer):return
        self.answer.clear();self.approved=False
        self.pairing.emit(code)
        deadline=time.monotonic()+120
        while not self.answer.wait(0.2):
            if self.isInterruptionRequested():raise InterruptedError("Stopped")
            if time.monotonic()>deadline:raise TimeoutError("Pairing approval timed out")
        if not self.approved:raise ValueError("Pairing declined")
    def send_job(self,w,identity):
        name,data=self.job
        hello=b"H"+identity.public+os.urandom(16)
        w.send(hello);reply=w.receive(20)
        if len(reply)!=49 or reply[:1]!=b"R":raise ValueError("Invalid peer handshake")
        peer=reply[1:33];key=session_key(identity.private,peer,hello,reply)
        self.confirm(identity,peer)
        ready=w.receive(150)
        if not hmac.compare_digest(ready,b"C"+proof(key,b"ready")):raise ValueError("Peer authentication failed")
        self.log.emit("Secure session established — AES-256-GCM")
        blob=seal(key,name,data)
        self.log.emit(f"Original: {len(data):,} bytes • encrypted transport: {len(blob):,} bytes")
        w.send(b"D"+blob,True)
        ack=w.receive(30)
        if not hmac.compare_digest(ack,b"A"+proof(key,b"saved",hashlib.sha256(blob).digest())):
            raise ValueError("Receiver did not authenticate delivery")
        if identity.peer is None:identity.trust(peer)
        self.log.emit("Delivered: receiver authenticated and saved "+name)
    def receive_job(self,w,identity,hello):
        if len(hello)!=49 or hello[:1]!=b"H":raise ValueError("Expected peer handshake")
        peer=hello[1:33]
        identity.needs_approval(peer)
        reply=b"R"+identity.public+os.urandom(16)
        key=session_key(identity.private,peer,hello,reply)
        time.sleep(0.12);w.send(reply)
        self.confirm(identity,peer)
        time.sleep(0.12);w.send(b"C"+proof(key,b"ready"))
        self.log.emit("Secure session established — awaiting encrypted file")
        # Radio is intentionally slow; a complete 10 MiB transfer can take hours.
        message=w.receive(30, inactivity=True)
        if message[:1]==b"H":
            w.inbox.appendleft(message)
            self.log.emit("Previous transfer interrupted; restarting handshake")
            return
        if message[:1]!=b"D":raise ValueError("Expected encrypted data")
        blob=message[1:]
        name,data=unpack(key,blob)
        self.folder.mkdir(parents=True,exist_ok=True)
        target=self.folder/(secrets.token_hex(6)+"_"+name)
        with target.open("xb") as out:out.write(data)
        if identity.peer is None:identity.trust(peer)
        self.progress.emit(100);self.log.emit("Authenticated and saved: "+str(target))
        if name=="message.txt":self.log.emit(data.decode("utf-8",errors="replace"))
        time.sleep(0.12);w.send(b"A"+proof(key,b"saved",hashlib.sha256(blob).digest()))
    def run(self):
        try:
            identity=Identity(Path.cwd()/".airlink-pairings",self.port)
            with serial.Serial(self.port,500000,timeout=0.25,write_timeout=3) as s:
                time.sleep(2.5);s.reset_input_buffer();s.write(b"?")
                deadline=time.monotonic()+3
                while time.monotonic()<deadline:
                    if s.readline().strip()==b"READY32":break
                else:raise RuntimeError("Board not ready; flash AirLink v3.1 firmware on BOTH boards")
                self.log.emit("Radio ready — automatic encryption enabled")
                w=Wire(s,self)
                if self.job is not None:self.send_job(w,identity)
                else:
                    while not self.isInterruptionRequested():
                        try:self.receive_job(w,identity,w.receive())
                        except InterruptedError:break
                        except Exception as e:
                            self.log.emit("Rejected: "+(str(e) or type(e).__name__))
                            w.assembly.reset();w.assembly.last_packet=None;w.inbox.clear()
        except InterruptedError:self.log.emit("Stopped")
        except Exception as e:self.log.emit("Error: "+(str(e) or type(e).__name__))

class Window(QWidget):
    def __init__(self):
        super().__init__(); self.worker=None;self.folder=Path.cwd()/"received"
        self.setWindowTitle("AirLink "+VERSION+" — Secure wireless transfer");self.resize(760,650)
        layout=QVBoxLayout(self);layout.setContentsMargins(28,24,28,24);layout.setSpacing(12)
        title=QLabel("AirLink");title.setObjectName("title");layout.addWidget(title)
        layout.addWidget(QLabel("AES-256-GCM  /  NRF24L01+  /  Offline wireless"))
        row=QHBoxLayout();self.port=QComboBox();row.addWidget(self.port,1)
        refresh=QPushButton("Refresh ports");refresh.clicked.connect(self.refresh);row.addWidget(refresh);layout.addLayout(row)
        layout.addWidget(QLabel("Automatic encryption • First connection: compare pairing codes"))
        self.message=QTextEdit();self.message.setPlaceholderText("Write a message…");self.message.setMaximumHeight(110);layout.addWidget(self.message)
        row=QHBoxLayout();self.send=QPushButton("Send message");self.file=QPushButton("Send file");self.listen=QPushButton("Start receiver")
        self.send.clicked.connect(self.send_message);self.file.clicked.connect(self.send_file);self.listen.clicked.connect(lambda:self.start(None))
        for b in (self.send,self.file,self.listen):row.addWidget(b)
        layout.addLayout(row)
        row=QHBoxLayout();folder=QPushButton("Choose output folder");folder.clicked.connect(self.choose_folder);row.addWidget(folder)
        self.stop=QPushButton("Stop");self.stop.setEnabled(False);self.stop.clicked.connect(self.stop_worker);row.addWidget(self.stop);layout.addLayout(row)
        self.bar=QProgressBar();layout.addWidget(self.bar)
        self.speed=QLabel("Transfer speed —");layout.addWidget(self.speed)
        self.update_button=QPushButton("Check for updates");self.update_button.clicked.connect(lambda:self.check_update(True));layout.addWidget(self.update_button)
        self.log=QTextEdit();self.log.setReadOnly(True);layout.addWidget(self.log,1)
        self.setStyleSheet("QWidget{background:#101722;color:#e9eef7;font-size:14px} QLabel#title{font-size:36px;font-weight:700;color:#8ecbff} QLineEdit,QComboBox,QTextEdit{background:#1a2535;border:1px solid #35445a;border-radius:10px;padding:9px} QPushButton{background:#263e58;border:1px solid #45617e;border-radius:10px;padding:11px} QPushButton:hover{background:#365b80} QPushButton:disabled{color:#78889a} QProgressBar{border:1px solid #35445a;border-radius:8px;text-align:center} QProgressBar::chunk{background:#3b82f6;border-radius:7px}")
        self.refresh()
        self.update_check=None;self.update_info=None;self.downloader=None
        QTimer.singleShot(1000,lambda:self.check_update(False))
    def check_update(self,manual=False):
        if self.downloader and self.downloader.isRunning():return
        if self.update_check and self.update_check.isRunning():return
        self.update_check=UpdateCheck(manual)
        self.update_check.result.connect(self.update_result)
        self.update_check.start()
    def update_result(self,info):
        if not info.get("available"):
            if info.get("manual"):QMessageBox.information(self,"AirLink updates",info["message"])
            else:self.log.append(info["message"])
            return
        if self.worker and self.worker.isRunning():
            self.log.append("Update available; stop transfer and check again.");return
        answer=QMessageBox.question(self,"Update available",info["message"]+"\n\nUpdate now?",QMessageBox.Yes|QMessageBox.No,QMessageBox.No)
        if answer==QMessageBox.Yes:
            try:
                if info['kind']=='release':
                    self.downloader=InstallerDownload(info)
                    self.downloader.progress.connect(self.bar.setValue)
                    self.downloader.result.connect(self.download_result)
                    self.update_button.setEnabled(False)
                    for b in (self.send,self.file,self.listen):b.setEnabled(False)
                    self.downloader.start()
                elif install_update(info):self.close()
            except Exception as e:QMessageBox.warning(self,"Update",str(e))
    def download_result(self,info):
        self.update_button.setEnabled(True)
        for b in (self.send,self.file,self.listen):b.setEnabled(True)
        if 'error' in info:
            QMessageBox.warning(self,'Update',info['error']);return
        try:
            launch_installer(info['path']);self.close()
        except Exception as e:QMessageBox.warning(self,'Update',str(e))
    def refresh(self):
        self.port.clear()
        for p in list_ports.comports():self.port.addItem(p.device)
    def confirm_pairing(self,code):
        answer=QMessageBox.question(self,"Verify peer","Compare this code on BOTH laptops:\n\n"+code+"\n\nDo they match exactly?",QMessageBox.Yes|QMessageBox.No,QMessageBox.No)
        if self.worker:self.worker.approve(answer==QMessageBox.Yes)
    def choose_folder(self):
        p=QFileDialog.getExistingDirectory(self,"Output folder",str(self.folder))
        if p:self.folder=Path(p);self.log.append("Output: "+p)
    def send_message(self):
        self.start(("message.txt",self.message.toPlainText().encode()))
    def send_file(self):
        p,_=QFileDialog.getOpenFileName(self,"Choose file")
        if p:
            try:
                path=Path(p)
                if path.stat().st_size>LIMIT:raise ValueError("File limit is 10 MiB")
                self.start((path.name,path.read_bytes()))
            except Exception as e: QMessageBox.warning(self,"AirLink",str(e))
    def start(self,job):
        if self.worker and self.worker.isRunning():return
        try:
            if not self.port.currentText():raise ValueError("Select a serial port")
            if job and len(job[1])>LIMIT:raise ValueError("File limit is 10 MiB")
        except ValueError as e:QMessageBox.warning(self,"AirLink",str(e));return
        self.bar.setValue(0)
        self.worker=Worker(self.port.currentText(),self.folder,job)
        self.worker.log.connect(self.log.append);self.worker.progress.connect(self.bar.setValue);self.worker.speed.connect(self.speed.setText)
        self.worker.pairing.connect(self.confirm_pairing)
        self.worker.finished.connect(self.idle)
        for b in (self.send,self.file,self.listen):b.setEnabled(False)
        self.stop.setEnabled(True);self.worker.start()
    def stop_worker(self):
        if self.worker:self.worker.requestInterruption()
    def idle(self):
        for b in (self.send,self.file,self.listen):b.setEnabled(True)
        self.stop.setEnabled(False)
    def closeEvent(self,event):
        if self.downloader and self.downloader.isRunning():
            if not self.downloader.wait(1000):event.ignore();QTimer.singleShot(250,self.close);return
        if self.worker and self.worker.isRunning():
            self.worker.requestInterruption()
            if not self.worker.wait(5000):event.ignore();return
        if self.update_check and self.update_check.isRunning():
            if not self.update_check.wait(1000):event.ignore();return
        event.accept()

if __name__=="__main__":
    app=QApplication(sys.argv);w=Window();w.show();sys.exit(app.exec())
