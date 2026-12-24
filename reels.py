"""Render reviewed four-beat Hinglish storyboards as vertical motion graphics."""
import math
import subprocess
from functools import lru_cache
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from studio import ACCOUNTS, QUEUE, read_json

@lru_cache(None)
def font(n):
    return ImageFont.truetype("DejaVuSans-Bold.ttf", n)

def frame(q, t):
    body = q["account"] == "body"
    idx = int(t/4)
    title, copy = q["scenes"][idx]
    accent = "#59E4D3" if body else "#D4FA58"
    ink, muted = "#F1F5F9", "#93A9BB"
    im = Image.new("RGB",(720,1280),"#081621" if body else "#11151A")
    d = ImageDraw.Draw(im)
    def label(x,y,s,n,c=ink):
        d.text((x,y),s,font=font(n),fill=c,anchor="lm")
    def dot(x,y,r,c):
        d.ellipse((x-r,y-r,x+r,y+r),fill=c)
    label(56,105,"@"+ACCOUNTS[q["account"]]["username"],27,accent)
    label(532,105,f"0{idx+1} / 04",23,muted)
    for i in range(4):
        x=56+i*148
        d.rounded_rectangle((x,150,x+138,156),3,"#354450")
        p=min(1,max(0,t/4-i))
        if p: d.rounded_rectangle((x,150,x+138*p,156),3,accent)
    label(54,266-int(14*min(1,(t%4)*4)),title,84 if len(title)<11 else 60)
    d.rounded_rectangle((48,354,642,803),38,"#182932" if body else "#21272D")
    for x in range(80,630,30):
        for y in range(385,790,30): dot(x,y,1,"#42505A")
    wave=(1-math.cos(t*math.pi))*.5
    if body:
        # Schematic nephron: two paths distinguish flow and reabsorption.
        def pipe(points,color,phase):
            d.line(points,color,14,joint="curve")
            for a,b in zip(points,points[1:]):
                for j in range(3):
                    u=((t*.65+phase+j)/3)%1
                    dot(*[v+(w-v)*u for v,w in zip(a,b)],5,ink)
        pipe([(98,480),(242,480),(535,480)],"#FF777F",0)
        pipe([(248,495),(248,655),(447,655),(447,739)],"#F4BE63",0)
        pipe([(376,644),(376,492)],accent,0)
        dot(248,480,54+3*wave,ink)
        dot(248,480,46+3*wave,"#D75066")
        for k in range(7):
            a=k*math.pi*2/7+t*.3
            dot(248+25*math.cos(a),480+25*math.sin(a),10,"#FFA6AD")
        label(389,436,"BLOOD",22,"#FF929D")
        label(392,566,"RETURN",20,accent)
        label(95,575,"FILTER",22,ink)
        label(469,739,"URINE",22,"#F4BE63")
    else:
        d.line((85,715,600,715),muted,4)
        y=516+110*wave
        x=120+math.sqrt(365**2-(699-y)**2)
        hip=(120+.53*(x-120),699+.53*(y-699))
        shoulder=(x,y)
        hand=(447,698)
        dx,dy=447-x,698-y
        length=math.hypot(dx,dy)
        bend=math.sqrt(max(0,102**2-length**2/4))
        elbow=(x+dx/2-dy*bend/length,y+dy/2+dx*bend/length)
        d.line([(106,701),hip],muted,34)
        d.line([hip,shoulder],accent if idx==3 else ink,61)
        d.line([shoulder,(x+53,y-20)],ink,26)
        dot(x+72,y-22,33,ink)
        dot(x-30,y+11,31,accent if idx==1 else muted)
        d.line([shoulder,elbow],accent if idx==2 else muted,29)
        d.line([elbow,hand,(478,698)],ink,25)
        for pt in (shoulder,elbow,hand): dot(*pt,14,accent)
        label(84,408,["01 REP","CHEST","TRICEPS","CORE"][idx],22,accent)
    lines=[""]
    for word in copy.split():
        s=(lines[-1]+" "+word).strip()
        if font(39).getlength(s)>565: lines.append(word)
        else: lines[-1]=s
    if len(lines)>4 or any(font(39).getlength(l)>565 for l in lines):
        raise ValueError("Shorten the scene text")
    for j,line in enumerate(lines): label(55,868+52*j,line,39)
    label(56,1110,"DECODEVERSE    /    "+("BODY SCIENCE" if body else "GYM SCIENCE"),20,accent)
    return im

def render(q,out):
    if len(q["scenes"])!=4: raise ValueError("Expected four scenes")
    with subprocess.Popen(["ffmpeg","-loglevel","error","-y","-f","rawvideo",
        "-pix_fmt","rgb24","-s","720x1280","-r","30","-i","-","-an",
        "-c:v","libx264","-threads","3","-preset","veryfast","-crf","18",
        "-pix_fmt","yuv420p","-movflags","+faststart",str(out)],stdin=subprocess.PIPE) as proc:
        for n in range(480): proc.stdin.write(frame(q,n/30).tobytes())
        proc.stdin.close()
        if proc.wait(): raise RuntimeError("Video encoding failed")

if __name__=="__main__":
    import sys
    folder=Path(sys.argv[1] if len(sys.argv)>1 else "previews")
    folder.mkdir(exist_ok=True)
    for row in read_json(QUEUE):
        if row.get("scenes") and not row["approved"]:
            render(row,folder/(row["id"]+".mp4"))
