"""Opt-in updates from the configured private AirLink GitHub repository."""
import os
import sys
import json
import re
import hashlib
import shutil
import subprocess
import tempfile
import webbrowser
from pathlib import Path
from PySide6.QtCore import QThread, Signal

VERSION="3.0.0"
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
    if not shutil.which("gh"):
        return {"available":False,"message":"Private release checks need GitHub CLI (gh auth login). See the releases page."}
    release=json.loads(run(["gh","api","repos/"+REPO+"/releases/latest"]))
    tag=release["tag_name"]
    if version_tuple(tag)<=version_tuple(VERSION):
        return {"available":False,"message":"AirLink is up to date."}
    asset=next((a for a in release["assets"] if a["name"]=="AirLink-Setup.exe"),None)
    if not asset or not re.fullmatch(r"sha256:[0-9a-f]{64}",asset.get("digest") or ""):
        return {"available":False,"message":"No verified installer is available for "+tag}
    return {"available":True,"kind":"release","tag":tag,"digest":asset["digest"][7:],"message":"AirLink "+tag+" is available."}

class UpdateCheck(QThread):
    result=Signal(dict)
    def __init__(self,manual=False):
        super().__init__();self.manual=manual
    def run(self):
        try:info=inspect()
        except Exception:
            info={"available":False,"message":"Update check unavailable. Connect to the internet and sign in to GitHub if required."}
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
    # Private release assets require GitHub CLI authentication. Use the GitHub
    # release page for the interactive installer rather than blocking the GUI
    # while a potentially large download runs.
    webbrowser.open("https://github.com/"+REPO+"/releases/tag/"+info["tag"])
    return False
