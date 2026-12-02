import hashlib, json, os, secrets, struct, sys, time, tempfile
from pathlib import Path
import serial
from serial.tools import list_ports
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import (QApplication, QWidget, QLabel, QVBoxLayout, QHBoxLayout,
 QComboBox, QLineEdit, QPushButton, QTextEdit, QFileDialog, QProgressBar, QMessageBox)

LIMIT = 10*1024*1024
AAD = b"AirLink-v1"
def seal(key, name, data):
    meta = json.dumps({"name":name,"size":len(data),"sha256":hashlib.sha256(data).hexdigest()}).encode()
    nonce = os.urandom(12)
    return nonce+AESGCM(key).encrypt(nonce,struct.pack("<I",len(meta))+meta+data,AAD)

def unpack(key, blob):
    p=AESGCM(key).decrypt(blob[:12],blob[12:],AAD)
    n=struct.unpack("<I",p[:4])[0]
    m=json.loads(p[4:4+n]); data=p[4+n:]
    name=m["name"]
    if not name or name in (".","..") or "/" in name or "\\" in name or "\0" in name:
        raise ValueError("Invalid filename")
    if m["size"]!=len(data) or hashlib.sha256(data).hexdigest()!=m["sha256"]:
        raise ValueError("Integrity check failed")
    return name,data

def packets(blob):
    ident=os.urandom(4)
    for i,off in enumerate(range(0,len(blob),22)):
        chunk=blob[off:off+22]
        yield struct.pack("<4sIBB",ident,i,len(chunk),int(off+22>=len(blob)))+chunk.ljust(22,b"\0")

class Assembly:
    def __init__(self):
        self.reset()
    def reset(self):
        self.ident=None; self.index=0; self.data=bytearray()
    def feed(self,p):
        ident,i,n,end=struct.unpack("<4sIBB",p[:10])
        if n<1 or n>22 or end not in (0,1) or (not end and n!=22):
            self.reset(); raise ValueError("Malformed packet")
        if i==0: self.reset(); self.ident=ident
        if ident!=self.ident or i!=self.index:
            self.reset(); raise ValueError("Missing or reordered packet")
        self.data.extend(p[10:10+n]);self.index+=1
        if len(self.data)>LIMIT+65536:
            self.reset();raise ValueError("Transfer too large")
        if end:
            blob=bytes(self.data);self.reset();return blob

class Worker(QThread):
    log=Signal(str); progress=Signal(int); completed=Signal()
    def __init__(self,port,key,folder,job=None):
        super().__init__();self.port=port;self.key=key;self.folder=Path(folder);self.job=job
    def run(self):
        try:
            with serial.Serial(self.port,115200,timeout=0.25,write_timeout=3) as s:
                time.sleep(2.5);s.reset_input_buffer();s.write(b"?")
                if s.readline().strip()!=b"READY":raise RuntimeError("Board not ready; check firmware and radio")
                self.log.emit("Radio ready")
                if self.job is not None:
                    name,data=self.job;blob=seal(self.key,name,data)
                    count=(len(blob)+21)//22
                    start=time.monotonic()
                    for i,p in enumerate(packets(blob)):
                        if self.isInterruptionRequested():return
                        s.write(b"S"+p); deadline=time.monotonic()+3
                        while time.monotonic()<deadline:
                            line=s.readline().strip()
                            if line==b"OK":break
                            if line==b"DATA":s.read(32)
                            elif line.startswith(b"ERROR"):raise RuntimeError(line.decode())
                        else:raise TimeoutError("Radio acknowledgement timed out")
                        self.progress.emit((i+1)*100//count)
                    self.log.emit(f"Radio ACKs complete in {time.monotonic()-start:.1f}s. Confirm verification on receiver.")
                else:
                    a=Assembly();seen=set()
                    while not self.isInterruptionRequested():
                        line=s.readline().strip()
                        if line==b"DATA":
                            p=s.read(32)
                            if len(p)!=32: a.reset();self.log.emit("Short serial frame");continue
                            try:
                                blob=a.feed(p)
                                if blob is None:continue
                                digest=hashlib.sha256(blob).digest()
                                if digest in seen:raise ValueError("Replay rejected in current session")
                                name,data=unpack(self.key,blob)
                                self.folder.mkdir(parents=True,exist_ok=True)
                                target=self.folder/(secrets.token_hex(6)+"_"+name)
                                with target.open("xb") as f:f.write(data)
                                seen.add(digest)
                                self.progress.emit(100);self.log.emit("Authenticated and saved: "+str(target))
                                if name=="message.txt":self.log.emit(data.decode("utf-8",errors="replace"))
                            except Exception as e:self.log.emit("Rejected: "+(str(e) or type(e).__name__))
                        elif line.startswith(b"ERROR"):self.log.emit(line.decode())
        except Exception as e:self.log.emit("Error: "+str(e))
        finally:self.completed.emit()

class Window(QWidget):
    def __init__(self):
        super().__init__(); self.worker=None;self.folder=Path.cwd()/"received"
        self.setWindowTitle("AirLink — Secure wireless transfer");self.resize(760,650)
        layout=QVBoxLayout(self);layout.setContentsMargins(28,24,28,24);layout.setSpacing(12)
        title=QLabel("AirLink");title.setObjectName("title");layout.addWidget(title)
        layout.addWidget(QLabel("AES-256-GCM  /  NRF24L01+  /  Offline wireless"))
        row=QHBoxLayout();self.port=QComboBox();row.addWidget(self.port,1)
        refresh=QPushButton("Refresh ports");refresh.clicked.connect(self.refresh);row.addWidget(refresh);layout.addLayout(row)
        self.key=QLineEdit();self.key.setPlaceholderText("Shared key — 64 hexadecimal characters");self.key.setEchoMode(QLineEdit.Password)
        row=QHBoxLayout();row.addWidget(self.key,1)
        generate=QPushButton("Generate key");generate.clicked.connect(self.generate);row.addWidget(generate)
        show=QPushButton("Show / hide");show.clicked.connect(lambda:self.key.setEchoMode(QLineEdit.Normal if self.key.echoMode()==QLineEdit.Password else QLineEdit.Password));row.addWidget(show);layout.addLayout(row)
        self.message=QTextEdit();self.message.setPlaceholderText("Write a message…");self.message.setMaximumHeight(110);layout.addWidget(self.message)
        row=QHBoxLayout();self.send=QPushButton("Send message");self.file=QPushButton("Send file");self.listen=QPushButton("Start receiver")
        self.send.clicked.connect(self.send_message);self.file.clicked.connect(self.send_file);self.listen.clicked.connect(lambda:self.start(None))
        for b in (self.send,self.file,self.listen):row.addWidget(b)
        layout.addLayout(row)
        row=QHBoxLayout();folder=QPushButton("Choose output folder");folder.clicked.connect(self.choose_folder);row.addWidget(folder)
        self.stop=QPushButton("Stop");self.stop.setEnabled(False);self.stop.clicked.connect(self.stop_worker);row.addWidget(self.stop);layout.addLayout(row)
        self.bar=QProgressBar();layout.addWidget(self.bar)
        self.log=QTextEdit();self.log.setReadOnly(True);layout.addWidget(self.log,1)
        self.setStyleSheet("QWidget{background:#101722;color:#e9eef7;font-size:14px} QLabel#title{font-size:36px;font-weight:700;color:#8ecbff} QLineEdit,QComboBox,QTextEdit{background:#1a2535;border:1px solid #35445a;border-radius:10px;padding:9px} QPushButton{background:#263e58;border:1px solid #45617e;border-radius:10px;padding:11px} QPushButton:hover{background:#365b80} QPushButton:disabled{color:#78889a} QProgressBar{border:1px solid #35445a;border-radius:8px;text-align:center} QProgressBar::chunk{background:#3b82f6;border-radius:7px}")
        self.refresh()
    def refresh(self):
        self.port.clear()
        for p in list_ports.comports():self.port.addItem(p.device)
    def generate(self):
        self.key.setText(secrets.token_hex(32));self.log.append("Key generated. Copy securely to the other app before use.")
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
            key=bytes.fromhex(self.key.text())
            if len(key)!=32:raise ValueError("Enter a 32-byte key (64 hex characters)")
            if not self.port.currentText():raise ValueError("Select a serial port")
            if job and len(job[1])>LIMIT:raise ValueError("File limit is 10 MiB")
        except ValueError as e:QMessageBox.warning(self,"AirLink",str(e));return
        self.bar.setValue(0)
        self.worker=Worker(self.port.currentText(),key,self.folder,job)
        self.worker.log.connect(self.log.append);self.worker.progress.connect(self.bar.setValue)
        self.worker.finished.connect(self.idle)
        for b in (self.send,self.file,self.listen):b.setEnabled(False)
        self.stop.setEnabled(True);self.worker.start()
    def stop_worker(self):
        if self.worker:self.worker.requestInterruption()
    def idle(self):
        for b in (self.send,self.file,self.listen):b.setEnabled(True)
        self.stop.setEnabled(False)
    def closeEvent(self,event):
        if self.worker and self.worker.isRunning():
            self.worker.requestInterruption()
            if not self.worker.wait(5000):event.ignore();return
        event.accept()

if __name__=="__main__":
    app=QApplication(sys.argv);w=Window();w.show();sys.exit(app.exec())
