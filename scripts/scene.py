"""Render one editable cutout scene. Coordinates use a 360 x 640 design grid."""
import argparse
import json
import math
import subprocess
import tempfile
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from studio import FF, RATE, dialogue, font, stamp


def track(keys, t):
    for a,b in zip(keys,keys[1:]):
        if t < b[0]:
            q = min(1,max(0,(t-a[0])/(b[0]-a[0])))
            q = q*q*(3-2*q)
            return [x+(y-x)*q for x,y in zip(a[1:],b[1:])]
    return keys[-1][1:]


def sound(scene,cache):
    n = round(scene["duration"]*RATE)
    mix = np.zeros(n)
    lines = []
    for line in scene["lines"]:
        voice = dialogue(cache,{"voice":scene["cast"][line["who"]]},line["text"]).astype(float)
        active = np.flatnonzero(np.abs(voice)>140)
        voice = voice[active[0]:active[-1]+1]
        pos = round(line["at"]*RATE)
        if pos+len(voice)>n:
            raise ValueError("Dialogue extends beyond scene")
        mix[pos:pos+len(voice)] += voice/32768*line["gain"]
        cues = []
        for i in range(0,len(voice),2000):
            chunk = voice[i:i+2000]
            rms = np.mean(np.abs(chunk))
            crossings = np.mean(np.diff(np.signbit(chunk))) if len(chunk)>1 else 0
            cues.append("rest" if rms<175 else "wide" if crossings>.13 else "round" if rms<1000 else "open")
        lines.append(dict(line,end=(pos+len(voice))/RATE,cues=cues))
    for event in scene["sfx"]:
        start = round(event["at"]*RATE)
        t = np.arange(min(n-start,int(2.8*RATE)))/RATE
        if event["kind"]=="bell":
            a = sum(g*np.sin(2*np.pi*f*t)*np.exp(-k*t) for f,g,k in [(690,1,2),(1728,.28,3.2),(2781,.12,5)])
        else:
            a = np.sin(2*np.pi*(185*t+580*t*t))*np.exp(-20*t)
        mix[start:start+len(t)] += event["gain"]*a*np.minimum(1,t/.009)
    mix *= min(1,.91/max(.001,np.max(np.abs(mix))))
    return np.round(mix*32767).astype("<i2"), lines


class Stage:
    def __init__(self,im,scale,shot):
        self.d = ImageDraw.Draw(im)
        self.s = scale*shot[1]
        self.dx,self.dy = shot[2]*scale,shot[3]*scale

    def pts(self,p):
        return [(round(x*self.s+self.dx), round(y*self.s+self.dy)) for x,y in p]

    def poly(self,p,c):
        self.d.polygon(self.pts(p),fill=c)

    def oval(self,x,y,w,h,c):
        self.d.ellipse(self.pts([(x-w,y-h),(x+w,y+h)]),fill=c)

    def rect(self,x,y,X,Y,r,c):
        self.d.rounded_rectangle(self.pts([(x,y),(X,Y)]),radius=round(self.s*r),fill=c)

    def line(self,p,c,width):
        self.d.line(self.pts(p),fill=c,width=max(1,round(width*self.s)),joint="curve")


def scenery(g,t):
    # Painted sunrise, distant ridgelines, terraced roofs and foreground timber.
    warm = track([[0,0],[7,0],[9.4,1]],t)[0]
    for i in range(80):
        q=i/80
        c=tuple(round(a+(b-a)*q+w*warm) for a,b,w in [(51,212,18),(61,139,17),(88,130,-6)])
        g.rect(-100,i*8,460,i*8+9,0,c)
    g.oval(235,274-32*warm,53,53,"#ffda89")
    for y,c in [(294,"#99818c"),(322,"#716e82"),(357,"#485971")]:
        g.poly([(-80,420),(-80,y+30),(30,y-16),(76,y+9),(134,y-33),(188,y+2),(248,y-19),(307,y+4),(410,y-36),(440,475)],c)
    for x,y in [(12,402),(50,395),(108,416),(272,395),(315,408)]:
        g.rect(x,y,x+32,y+52,0,"#465565")
        g.poly([(x-4,y+1),(x+13,y-15),(x+36,y+1)],"#384557")
        g.rect(x+10,y+8,x+15,y+19,1,"#e8b77c")
    g.rect(-100,474,450,700,0,"#313e4b")
    for y in [487,507,536,580,631]:
        g.line([(-40,y),(440,y+4)],"#46515a",2)
    g.rect(326,55,346,488,2,"#51434a")
    g.poly([(325,113),(325,138),(275,97),(284,88)],"#6e5351")
    g.rect(170,77,349,94,3,"#78574e")
    g.line([(174,80),(341,80)],"#b38665",2)


def actor(g,who,x,t,pose,shape):
    dx,dy,lift=pose
    x+=dx
    y=347+dy
    tara=who=="tara"
    outline="#473c50" if tara else "#2b4955"
    cloth="#dc795d" if tara else "#559c98"
    skin="#ffd19b" if tara else "#b6e6d0"
    for k in [-1,1]:
        g.line([(x+k*19,y+73),(x+k*22,469)],outline,13)
        g.rect(x+k*22-10,463,x+k*22+11,477,5,"#273746")
    g.rect(x-37,y+20,x+37,y+90,16,outline)
    g.rect(x-34,y+22,x+34,y+86,15,cloth)
    g.oval(x,y+52,9,9,"#ffd17e")
    # Two articulated arms. Tara points across frame. Bolt reaches for the cord.
    for k in [-1,1]:
        action = lift if k==1 else .12
        shoulder=(x+k*28,y+35)
        elbow=(x+k*(41+9*action),y+55-34*action)
        hand=(x+k*(38+18*action),y+71-104*action)
        g.line([shoulder,elbow,hand],outline,16)
        g.line([shoulder,elbow,hand],cloth,11)
        g.oval(*hand,7,7,skin)
        if tara and k==1:
            g.line([hand,(hand[0]+8*action,hand[1]-7*action)],skin,5)
    g.rect(x-48,y-59,x+48,y+28,18 if tara else 11,outline)
    g.rect(x-45,y-56,x+45,y+24,16 if tara else 10,skin)
    if tara:
        g.oval(x-4,y-54,44,16,outline)
        g.oval(x-28,y-65,14,14,outline)
        g.poly([(x-44,y-52),(x-18,y-54),(x-42,y-25)],outline)
    else:
        g.line([(x,y-59),(x+8,y-77)],outline,4)
        g.oval(x+8,y-80,6,6,"#ffcb65")
    gaze=3 if tara or 5<t<8 else -3
    blink=min(abs(t-u) for u in ([2.92,7.30,10.72] if tara else [1.75,5.25,7.18,10.5]))<.09
    for k in [-1,1]:
        ex=x+k*18
        g.line([(ex-7,y-31-4*lift),(ex+7,y-32-6*lift)],outline,3)
        g.oval(ex+gaze,y-17,5,1 if blink else 6,outline)
        if not blink:
            g.oval(ex+gaze+1,y-19,1.3,1.3,"#ffffff")
    mw,mh={"rest":(6,1.1),"wide":(10,3),"round":(4,6),"open":(8,7)}[shape]
    g.oval(x+1,y+6,mw,mh,"#573c46")
    if shape=="open":
        g.oval(x+2,y+10,4,2,"#dd8d87")


def frame(im,scene,t,lines,faces):
    s=im.width/360
    shot=next(k for k in reversed(scene["shots"]) if k[0]<=t)
    g=Stage(im,s,shot)
    scenery(g,t)
    angle=math.radians(track(scene["bell"],t)[0])
    def bellpoint(x,y):
        return (216+x*math.cos(angle)-y*math.sin(angle),114+x*math.sin(angle)+y*math.cos(angle))
    g.line([(216,92),(216,115)],"#423d49",4)
    g.poly([bellpoint(x,y) for x,y in [(-4,0),(-15,9),(-18,30),(-23,36),(23,36),(17,29),(15,10),(4,0)]],"#f3bc64")
    g.line([bellpoint(-21,34),bellpoint(21,34)],"#9c624c",3)
    bx,by=bellpoint(0,40)
    pull=track([[0,0],[6.65,0],[7,1],[7.42,0]],t)[0]
    g.line([(bx,by),(282,219),(286,304+55*pull)],"#ffe1a0",2)
    g.oval(286,306+55*pull,4,6,"#d8a95f")
    caption=None
    for who,x in [("tara",98),("bolt",236)]:
        shape="rest"
        for line in lines:
            if line["at"]<=t<line["end"] and line["who"]==who:
                shape=line["cues"][min(len(line["cues"])-1,int((t-line["at"])*12))]
                caption=line
        for a,b,v in scene["mouthOverrides"][who]:
            if a<=t<b:
                shape=v
        actor(g,who,x,t,track(scene["poses"][who],t),shape)
    if caption:
        d=ImageDraw.Draw(im)
        txt=caption["text"]
        bounds=d.textbbox((0,0),txt,font=faces)
        half=(bounds[2]-bounds[0])/2
        d.rounded_rectangle((180*s-half-10*s,535*s,180*s+half+10*s,565*s),radius=int(10*s),fill="#273342")
        d.text((180*s,549*s),txt,font=faces,anchor="mm",fill="#fff3db")


def main():
    p=argparse.ArgumentParser()
    p.add_argument("scene",type=Path)
    p.add_argument("mode",choices=["preview","final"])
    p.add_argument("--out",type=Path,default=Path("renders"))
    args=p.parse_args()
    scene=json.loads(args.scene.read_text(encoding="utf-8-sig"))
    out=args.out.resolve()/scene["id"]
    out.mkdir(parents=True,exist_ok=True)
    cache=out/"voices"
    cache.mkdir(exist_ok=True)
    pcm,lines=sound(scene,cache)
    w=360 if args.mode=="preview" else 2160
    h=w*16//9
    count=round(scene["duration"]*12)
    face=font(round(15*w/360))
    with tempfile.TemporaryDirectory(dir=out) as td:
        tmp=Path(td)
        wav=tmp/"mix.wav"
        with wave.open(str(wav),"wb") as f:
            f.setparams((1,2,RATE,0,"NONE","not compressed"))
            f.writeframes(pcm.tobytes())
        cmd=[FF,"-loglevel","error","-f","rawvideo","-pixel_format","rgb24","-video_size",f"{w}x{h}","-framerate","12","-i","pipe:0","-i",str(wav),"-filter_threads","1","-vf","fps=24,format=yuv420p","-c:v","libx264","-threads","2","-preset","ultrafast","-tune","zerolatency","-crf","18","-c:a","aac","-b:a","96k","-movflags","+faststart",str(tmp/"scene.mp4")]
        proc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
        try:
            im=Image.new("RGB",(w,h))
            for i in range(count):
                frame(im,scene,i/12,lines,face)
                proc.stdin.write(im.tobytes())
            proc.stdin.close()
            if proc.wait():
                raise RuntimeError("Encoder failed")
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
        (tmp/"scene.mp4").replace(out/(args.mode+".mp4"))
    (out/"dialogue.srt").write_text("\n".join(f"{i}\n{stamp(round(l['at']*RATE))} --> {stamp(round(l['end']*RATE))}\n{l['text']}\n" for i,l in enumerate(lines,1)),encoding="utf-8")
    print(out/(args.mode+".mp4"))


if __name__=="__main__":
    main()
