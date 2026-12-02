"""Opt-in updates from the configured public AirLink GitHub repository."""
import os
import sys
import json
import re
import hashlib
import shutil
import subprocess
import tempfile
import urllib.request
import urllib.error
from pathlib import Path
from PySide6.QtCore import QThread, Signal

VERSION="3.1.0"
REPO="Sa3d-99/AES_LoRa"
ROOT=Path(__file__).resolve().parents[1]
def run(args, cwd=None, timeout=30):
    env=dict(os.environ,GIT_TERMINAL_PROMPT="0",GCM_INTERACTIVE="never",GH_PROMPT_DISABLED="1")
    return subprocess.check_output(args,cwd=cwd,env=env,stderr=subprocess.STDOUT,timeout=timeout,text=True).strip()

def version_tuple(tag):
    if not re.fullmatch(r"v?\d+\.\d+\.\d+",tag):raise ValueError("Unsupported release version")
    return tuple(map(int,tag.lstrip("v").split(".")))

def inspect():
    if not getattr(sys,"frozen",False) and (ROOT/".git").exists():
        remote=run(["git","remote","get-url","origin"],ROOT)
        if remote.rstrip("/").removesuffix(".git") not in ("https://github.com/"+REPO,"git@github.com:"+REPO,"ssh://git@github.com/"+REPO):
            raise ValueError("Unexpected origin; refusing update")
        if run(["git","branch","--show-current"],ROOT)!="main":
            return {"available":False,"message":"Automatic updates require the main branch."}
        run(["git","fetch","origin","main"],ROOT)
        local=run(["git","rev-parse","HEAD"],ROOT)
        remote_sha=run(["git","rev-parse","origin/main"],ROOT)
        if local==remote_sha:return {"available":False,"message":"AirLink is up to date."}
        if run(["git","status","--porcelain","--untracked-files=no"],ROOT):
            return {"available":False,"message":"Local source changes exist; commit or stash them before updating."}
        run(["git","merge-base","--is-ancestor","HEAD","origin/main"],ROOT)
        return {"available":True,"kind":"git","sha":remote_sha,"message":"A new AirLink source update is available."}
    if sys.platform!="win32":
        return {"available":False,"message":"Use a Git clone of AirLink for automatic source updates."}
    request=urllib.request.Request("https://api.github.com/repos/"+REPO+"/releases/latest",headers={"User-Agent":"AirLink/"+VERSION,"Accept":"application/vnd.github+json"})
    try:
        with urllib.request.urlopen(request,timeout=10) as response:release=json.load(response)
    except urllib.error.HTTPError as e:
        if e.code==404:return {"available":False,"message":"No published release yet."}
        raise
    tag=release["tag_name"]
    if version_tuple(tag)<=version_tuple(VERSION):
        return {"available":False,"message":"AirLink is up to date."}
    asset=next((a for a in release["assets"] if a["name"]=="AirLink-Setup.exe"),None)
    if not asset or not re.fullmatch(r"sha256:[0-9a-f]{64}",asset.get("digest") or ""):
        return {"available":False,"message":"No verified installer is available for "+tag}
    url="https://github.com/"+REPO+"/releases/download/"+tag+"/AirLink-Setup.exe"
    if asset.get("browser_download_url")!=url:raise ValueError("Unexpected asset URL")
    return {"available":True,"kind":"release","tag":tag,"url":url,"digest":asset["digest"][7:],"size":asset["size"],"message":"AirLink "+tag+" is available."}

class UpdateCheck(QThread):
    result=Signal(dict)
    def __init__(self,manual=False):
        super().__init__();self.manual=manual
    def run(self):
        try:info=inspect()
        except Exception:
            info={"available":False,"message":"Update check unavailable. Connect to the internet and try again."}
        info["manual"]=self.manual
        self.result.emit(info)

def install_update(info):
    if info["kind"]=="git":
        if run(["git","status","--porcelain","--untracked-files=no"],ROOT):
            raise RuntimeError("Local changes prevent automatic update.")
        run(["git","merge","--ff-only",info["sha"]],ROOT)
        if os.name=="nt":
            subprocess.Popen(["cmd","/c",str(ROOT/"AirLink.bat")],cwd=ROOT)
        else:
            subprocess.Popen(["bash",str(ROOT/"AirLink.sh")],cwd=ROOT,start_new_session=True)
        return True
    raise ValueError("Installer downloads must run in the update worker.")

class InstallerDownload(QThread):
    progress=Signal(int)
    result=Signal(dict)
    def __init__(self,info):
        super().__init__();self.info=info
    def run(self):
        folder=None
        try:
            info=self.info
            size=int(info["size"])
            if not 0<size<=300*1024*1024:raise ValueError("Invalid installer size")
            folder=Path(tempfile.mkdtemp(prefix="AirLink-update-"))
            path=folder/"AirLink-Setup.exe"
            sha=hashlib.sha256();total=0
            req=urllib.request.Request(info["url"],headers={"User-Agent":"AirLink/"+VERSION})
            with urllib.request.urlopen(req,timeout=30) as response,path.open("xb") as out:
                while True:
                    if self.isInterruptionRequested():raise InterruptedError("Update cancelled")
                    chunk=response.read(65536)
                    if not chunk:break
                    total+=len(chunk)
                    if total>size:raise ValueError("Installer exceeds expected size")
                    sha.update(chunk);out.write(chunk);self.progress.emit(total*100//size)
            if total!=size or sha.hexdigest()!=info["digest"]:raise ValueError("Installer integrity check failed")
            self.result.emit({"path":str(path)})
        except Exception as e:
            if folder:shutil.rmtree(folder,ignore_errors=True)
            self.result.emit({"error":str(e)})

def launch_installer(path):
    # Wait until the current process exits before replacing its executable.
    # Use a small PowerShell helper with literal path arguments, not shell interpolation.
    target=Path(path)
    helper=target.parent/"install.ps1"
    helper.write_text("param([int]$ParentId,[string]$Installer)\nWait-Process -Id $ParentId -ErrorAction SilentlyContinue\ntry { Start-Process -FilePath $Installer -ArgumentList '/SILENT','/NORESTART','/CLOSEAPPLICATIONS' -Wait } finally { Remove-Item -LiteralPath $Installer -Force -ErrorAction SilentlyContinue; Remove-Item -LiteralPath $PSCommandPath -Force -ErrorAction SilentlyContinue; Remove-Item -LiteralPath (Split-Path -Parent $Installer) -ErrorAction SilentlyContinue }\n",encoding="utf-8")
    subprocess.Popen(["powershell.exe","-NoProfile","-ExecutionPolicy","Bypass","-File",str(helper),str(os.getpid()),str(target)],creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
