"""Local audio-first cutout renderer. Coordinates are fractions of the canvas."""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from itertools import groupby
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
import imageio_ffmpeg

FF = shutil.which("ffmpeg") or imageio_ffmpeg.get_ffmpeg_exe()
SPEECH = ["powershell.exe", "-NoProfile", "-File", str(Path(__file__).with_name("speech.ps1"))]
RATE = 24000
FPS = 24


def encode(args, **kwargs):
    subprocess.run([FF, "-hide_banner", "-loglevel", "error", "-y", *args], check=True, **kwargs)


def dialogue(folder, actor, text):
    job = {"voice": actor["voice"], "text": text}
    if actor["voice"].startswith("hi:"):
        from hindi_voices import PRESETS
        job["preset"] = PRESETS[actor["voice"]]
        job["engine"] = "espeakng-loader-0.2.4-v1"
    elif actor["voice"].startswith("piper:"):
        from neural_voices import MODELS, REVISION
        job["model"] = MODELS[actor["voice"]][2]
        job["engine"] = "piper-1.8.0-" + REVISION
    key = hashlib.sha256(json.dumps(job).encode()).hexdigest()[:24]
    wav = folder / (key + ".wav")
    if not wav.exists():
        with tempfile.TemporaryDirectory(dir=folder) as tmp:
            path = Path(tmp) / "job.json"
            dest = path.with_suffix(".wav")
            path.write_text(json.dumps(dict(job, wav=str(dest))), encoding="utf-8")
            if "preset" in job or "model" in job:
                if "model" in job:
                    from neural_voices import synthesize as speak
                else:
                    from hindi_voices import samples as speak
                pcm = speak(job["voice"],text)
                with wave.open(str(dest),"wb") as f:
                    f.setparams((1,2,RATE,0,"NONE","not compressed"))
                    f.writeframes(pcm.tobytes())
            else:
                subprocess.run([*SPEECH, str(path)], check=True)
            dest.replace(wav)
    with wave.open(str(wav)) as reader:
        if reader.getparams()[:3] != (1, 2, RATE):
            raise ValueError("Expected mono PCM16 at 24 kHz")
        return np.frombuffer(reader.readframes(reader.getnframes()), dtype="<i2")


def font(size):
    return ImageFont.truetype(str(Path(os.environ["WINDIR"]) / "Fonts" / "segoeuib.ttf"), size)


def plate(width, scene, actor, root, state, pose):
    height = width * 16 // 9
    im = Image.new("RGB", (width, height), scene["sky"])
    d = ImageDraw.Draw(im)
    def box(coords):
        return tuple(round(v * width) for v in coords)
    d.ellipse(box((.58,.19,.90,.51)), fill="#FFCC78")
    for y, color in [(.76,"#547981"),(.99,"#345961"),(1.19,"#193943")]:
        d.polygon(box((0,y+.12,.26,y-.08,.51,y+.12,.78,y-.03,1,y+.07,1,1.78,0,1.78)),fill=color)
    with Image.open(root / actor["sprite"]) as original:
        sprite = original.convert("RGBA")
        sprite.thumbnail((int(.82*width),int(.95*width)), Image.Resampling.LANCZOS)
        if original.width < width*.78:
            scale = min(width*.78/sprite.width,width*.95/sprite.height)
            sprite = sprite.resize((round(sprite.width*scale),round(sprite.height*scale)),Image.Resampling.LANCZOS)
    sw, sh = sprite.size
    x, y = (width-sw)//2, int(width*(.49+pose*.009))
    im.paste(sprite,(x,y),sprite)
    mx,my = actor["mouth"]
    cx,cy=x+sw*mx,y+sh*my
    d.ellipse((cx-sw*.045,cy-sh*(.008+state*.022),cx+sw*.045,cy+sh*(.008+state*.022)),fill="#382B37")
    d.text(box((.07,.11)),scene["title"],font=font(round(width*.055)),fill="white")
    return im


def stamp(samples):
    ms = round(samples*1000/RATE)
    return f"{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02},{ms%1000:03}"


def render(project, out, preview):
    data = json.loads(project.read_text(encoding="utf-8-sig"))
    root = project.parent
    out.mkdir(parents=True,exist_ok=True)
    cache = out / "cache"
    cache.mkdir(exist_ok=True)
    width = 360 if preview else 2160
    name = "preview" if preview else "final"
    if shutil.disk_usage(out).free < 256*1024**2:
        raise ValueError("Free at least 256 MiB for the demo")
    clips, subs, offset = [], [], 0
    with tempfile.TemporaryDirectory(dir=out) as scratch:
        tmp = Path(scratch)
        for i, scene in enumerate(data["scenes"]):
            actor = data["characters"][scene["speaker"]]
            puppet = data["characters"][scene.get("puppet",scene["speaker"])]
            samples = dialogue(cache,actor,scene["text"])
            frames = round(scene["seconds"]*FPS)
            count = frames*RATE//FPS
            lead = RATE//2
            if len(samples)+lead > count:
                raise ValueError(f"Speech exceeds scene {i+1}. Extend seconds or shorten dialogue.")
            active = np.flatnonzero(np.abs(samples.astype(np.int32))>120)
            if not len(active):
                raise ValueError("Silent dialogue")
            start,end = lead+int(active[0]),lead+int(active[-1])+1
            subs.append(f"{i+1}\n{stamp(offset+start)} --> {stamp(offset+end)}\n{scene['text']}\n")
            offset += count
            pcm = np.zeros(count,dtype="<i2")
            pcm[lead:lead+len(samples)] = samples
            keys = []
            for frame in range(frames):
                a,b = frame*1000,(frame+1)*1000
                energy = np.mean(np.abs(pcm[a:b].astype(np.int32)))
                mouth = (int(energy>140)+int(energy>950)) if actor is puppet else 0
                keys.append((mouth,(frame//9)%2,a<end and b>start))
            # Cache a bounded set of full-size artwork states on disk. Use
            # block-held poses with exact frame durations on the concat timebase.
            listing = []
            for key, group in groupby(keys):
                length = sum(1 for _ in group)
                pic = tmp / ("s%d-%d-%d-%d.png"%((i,)+key))
                if not pic.exists():
                    im = plate(width,scene,puppet,root,key[0],key[1])
                    if key[2]:
                        draw = ImageDraw.Draw(im)
                        face = font(round(width*.047))
                        lines = [""]
                        for word in scene["text"].split():
                            trial = (lines[-1]+" "+word).strip()
                            if lines[-1] and draw.textlength(trial,font=face)>width*.85:
                                lines.append(word)
                            else:
                                lines[-1]=trial
                        draw.multiline_text((width/2,width*1.50),"\n".join(lines),font=face,anchor="mm",align="center",fill="white",stroke_width=max(1,width//400),stroke_fill="#193943")
                    im.save(pic,compress_level=1)
                listing.extend([f"file '{pic.name}'","option framerate 24",f"duration {length/FPS:.9f}"])
            listing.extend([f"file '{pic.name}'","option framerate 24"])
            (tmp/"frames.txt").write_text("\n".join(listing),encoding="ascii")
            clip = tmp / f"scene{i}.mp4"
            encode(["-threads","1","-f","concat","-safe","0","-i","frames.txt","-filter_threads","1","-vf","fps=24,format=yuv420p","-t",str(frames/FPS),"-c:v","libx264","-threads","2","-preset","ultrafast","-tune","zerolatency","-crf","19","-an",clip.name],cwd=tmp)
            clips.append(clip.name)
            print(f"{name} scene {i+1} complete",flush=True)
        # Join video packets, but rebuild continuous audio from original PCM
        # to avoid AAC priming gaps at scene boundaries.
        audio = tmp/"full.wav"
        with wave.open(str(audio),"wb") as writer:
            writer.setparams((1,2,RATE,0,"NONE","not compressed"))
            for scene in data["scenes"]:
                pcm = dialogue(cache,data["characters"][scene["speaker"]],scene["text"])
                writer.writeframes(bytes(RATE)+pcm.tobytes()+bytes(2*(round(scene["seconds"]*FPS)*1000-RATE//2-len(pcm))))
        # Use explicit scene durations to disregard container AAC padding.
        (tmp/"clips.txt").write_text("\n".join(f"file '{p}'\nduration {round(s['seconds']*FPS)/FPS:.9f}" for p,s in zip(clips,data["scenes"])),encoding="ascii")
        encode(["-f","concat","-safe","0","-i","clips.txt","-i","full.wav","-map","0:v","-map","1:a","-c:v","copy","-c:a","aac","-movflags","+faststart","movie.mp4"],cwd=tmp)
        (tmp/"movie.mp4").replace(out/(name+".mp4"))
        (out/(name+".srt")).write_text("\n".join(subs),encoding="utf-8")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("mode",choices=["voices","preview","final"])
    p.add_argument("project",nargs="?",type=Path)
    p.add_argument("--out",type=Path,default=Path("renders"))
    args=p.parse_args()
    if args.mode=="voices":
        import sys
        sys.stdout.reconfigure(encoding="utf-8")
        from hindi_voices import PRESETS
        from neural_voices import MODELS
        for key,(label,group,*_) in (MODELS | PRESETS).items():
            print(f"{group} | {label} | {key}")
        subprocess.run(SPEECH,check=True)
    elif args.project:
        render(args.project.resolve(),args.out.resolve(),args.mode=="preview")
    else:
        p.error("Supply a project JSON file")
