"""Offline Hindi character presets, using eSpeak NG synchronous audio output."""
import ctypes as c
import os
from pathlib import Path
import sys
from threading import Lock

import numpy as np

# Stable project ID, display name, group, timbre variant, speed, pitch.
PRESETS = {
    "hi:veer": ("वीर · गंभीर", "पुरुष", "m3", 140, 34),
    "hi:aman": ("अमन · शांत", "पुरुष", "m1", 148, 43),
    "hi:kabir": ("कबीर · फुर्तीला", "पुरुष", "m4", 165, 49),
    "hi:meera": ("मीरा · शांत", "महिला", "f2", 143, 43),
    "hi:asha": ("आशा · कथावाचक", "महिला", "f3", 151, 47),
    "hi:diya": ("दिया · चुस्त", "महिला", "f4", 165, 48),
    "hi:golu": ("गोलू · जिज्ञासु", "बच्चों के किरदार", "m4", 167, 72),
    "hi:pihu": ("पीहू · चंचल", "बच्चों के किरदार", "f4", 180, 67),
    "hi:chiku": ("चीकू · धीमा", "बच्चों के किरदार", "m1", 150, 75),
}
SAMPLE = "पहाड़ के पीछे सूरज छिप गया। तभी तारा ने धीरे से पूछा, वहाँ कौन है?"
_LOCK = Lock()
_ENGINE = None
_CALLBACK = c.CFUNCTYPE(c.c_int,c.POINTER(c.c_short),c.c_int,c.c_void_p)


def engine():
    global _ENGINE
    if _ENGINE is None:
        local = Path(__file__).resolve().parents[1]/".voice-runtime"
        if local.is_dir():
            sys.path.insert(0,str(local))
        try:
            import espeakng_loader as loader
        except ImportError as exc:
            raise RuntimeError("Install espeakng-loader==0.2.4 in the project environment for Hindi presets") from exc
        lib = c.CDLL(loader.get_library_path())
        rate = lib.espeak_Initialize(2,0,os.fsencode(Path(loader.get_data_path()).parent),0)
        if rate <= 0:
            raise RuntimeError("Hindi voice engine initialization failed")
        lib.espeak_Synth.argtypes = [c.c_char_p,c.c_size_t,c.c_uint,c.c_int,c.c_uint,c.c_uint,c.c_void_p,c.c_void_p]
        lib.espeak_SetSynthCallback.argtypes = [_CALLBACK]
        _ENGINE = lib,rate
    return _ENGINE


def samples(voice,text):
    _,_,variant,speed,pitch = PRESETS[voice]
    chunks = []
    @_CALLBACK
    def collect(ptr,count,events):
        if ptr and count:
            chunks.append(c.string_at(ptr,count*2))
        return 0
    with _LOCK:
        lib,rate = engine()
        lib.espeak_SetSynthCallback(collect)
        if lib.espeak_SetVoiceByName(("hi+"+variant).encode()):
            raise RuntimeError("Missing Hindi voice data for "+variant)
        for param,value in [(1,speed),(2,88),(3,pitch)]:
            if lib.espeak_SetParameter(param,value,0):
                raise RuntimeError("Voice configuration failed")
        data = text.encode("utf-8")+b"\0"
        if lib.espeak_Synth(data,len(data),0,1,0,1,None,None):
            raise RuntimeError("Hindi synthesis failed")
    pcm=np.frombuffer(b"".join(chunks),dtype="<i2")
    if not pcm.size or not pcm.any():
        raise ValueError("Hindi synthesis returned no speech")
    positions=np.arange(round(len(pcm)*24000/rate))*rate/24000
    return np.interp(positions,np.arange(len(pcm)),pcm).round().astype("<i2")
