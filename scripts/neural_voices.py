"""Pinned Hindi Piper models. Installation is an explicit, offline-render-independent step."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import NamedTemporaryFile, TemporaryDirectory
from urllib.request import urlopen
import wave

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
REVISION = "670c4b326e8dfbdbbe6c14a9c5f56d4bb93dcd05"
MODELS = {
    "piper:rohan": ("रोहन", "पुरुष", "e82106e40596a508ee0fabea75cdcd0386cb2a7df87a26e81aef9b08d79eb592"),
    "piper:pratham": ("प्रथम", "पुरुष", "169964b0871667f6793416d4b35e97357a68ba1ad01df8580c28048989ee7693"),
    "piper:priyamvada": ("प्रियम्वदा", "महिला", "aa63bcf2cd493b55a450f280e23cf77f03afc9af7015e6e5acd43b652f166c88"),
}


def model_path(key):
    name = key.split(":")[1]
    return ROOT / ".voice-runtime" / "models" / name / f"hi_IN-{name}-medium.onnx"


def install(key):
    model = model_path(key)
    model.parent.mkdir(parents=True,exist_ok=True)
    name = key.split(":")[1]
    base = f"https://huggingface.co/rhasspy/piper-voices/resolve/{REVISION}/hi/hi_IN/{name}/medium/"
    for filename in ["MODEL_CARD", model.name+".json", model.name]:
        target = model.parent / filename
        if target == model and target.exists():
            with target.open("rb") as existing:
                if hashlib.file_digest(existing,"sha256").hexdigest()==MODELS[key][2]:
                    continue
        with NamedTemporaryFile(dir=model.parent,delete=False) as tmp:
            scratch=Path(tmp.name)
        try:
            with urlopen(base+filename,timeout=90) as source, scratch.open("wb") as out:
                shutil.copyfileobj(source,out)
            if target==model:
                with scratch.open("rb") as f:
                    if hashlib.file_digest(f,"sha256").hexdigest()!=MODELS[key][2]:
                        raise RuntimeError("Model checksum mismatch")
            elif filename.endswith(".json"):
                json.loads(scratch.read_text(encoding="utf-8"))
            scratch.replace(target)
        finally:
            scratch.unlink(missing_ok=True)
    print(f"Verified {name}",flush=True)


def synthesize(key,text):
    model=model_path(key)
    if not model.is_file():
        raise RuntimeError(f"Install {key} with neural_voices.py install {key} before use")
    python=ROOT/".voice-runtime/piper-env/Scripts/python.exe"
    with TemporaryDirectory() as tmp:
        wav=Path(tmp)/"speech.wav"
        run=subprocess.run([str(python) if python.exists() else sys.executable,"-m","piper","-m",str(model),"-f",str(wav)],input=text.encode("utf-8"),capture_output=True,env={**os.environ,"PYTHONUTF8":"1","OMP_NUM_THREADS":"2"})
        if run.returncode:
            raise RuntimeError(run.stderr.decode(errors="replace")[-1000:])
        with wave.open(str(wav)) as f:
            if f.getsampwidth()!=2 or f.getnchannels()!=1:
                raise ValueError("Unexpected Piper audio format")
            rate=f.getframerate()
            pcm=np.frombuffer(f.readframes(f.getnframes()),dtype="<i2")
        if not len(pcm) or not pcm.any():
            raise ValueError("Empty neural dialogue")
        return np.interp(np.arange(round(len(pcm)*24000/rate))*rate/24000,np.arange(len(pcm)),pcm).round().astype("<i2")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("action",choices=["install"])
    parser.add_argument("voices",nargs="+",choices=MODELS)
    for key in parser.parse_args().voices:
        install(key)
