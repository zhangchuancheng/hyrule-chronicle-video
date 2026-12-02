"""把分镜与实际时码逐帧绘成竖屏影片。默认输出 1080×1920、24 帧。"""
import argparse
import bisect
import functools
import json
import math
import os
from pathlib import Path
import subprocess
import zlib

import imageio_ffmpeg
import numpy as np
from PIL import Image
import skia

from story import SCENES, GROUPS, ROUTES
from storyboard import read_edits
from boxart import BoxArt, titles_for


ROOT = Path(__file__).resolve().parent
W, H = 720, 1280
BG, INK, PAPER, MUTE, GOLD = "102526", "08191B", "F7EED8", "ACC1B3", "E4C584"
SHORT = {"sky":"御天之剑","minish":"缩小帽","four":"四支剑","ocarina":"时之笛",
         "majora":"姆吉拉的假面","twilight":"黄昏公主","fourplus":"四支剑＋",
         "wind":"风之杖","hourglass":"幻影沙漏","tracks":"大地的汽笛",
         "past":"众神的三角力量","dream":"织梦岛","seasons":"大地之章","ages":"时空之章",
         "worlds":"众神的三角力量２","trio":"三角力量三剑客","echoes":"智慧的再现",
         "original":"初代","link2":"林克的冒险","war":"远古封印","breath":"旷野之息","tears":"王国之泪"}


def clamp(x, low=0., high=1.):
    return min(high, max(low, x))


def ease(x):
    x = clamp(x)
    return x * x * (3 - 2*x)


@functools.lru_cache(maxsize=4096)
def color(code, alpha=255):
    return skia.ColorSetARGB(int(alpha), int(code[0:2], 16), int(code[2:4], 16), int(code[4:6], 16))


@functools.lru_cache(maxsize=4096)
def paint(code, alpha=255, weight=0):
    p = skia.Paint(Color=color(code, alpha), AntiAlias=True)
    if weight:
        p.setStyle(skia.Paint.kStroke_Style)
        p.setStrokeWidth(weight)
        p.setStrokeCap(skia.Paint.kRound_Cap)
        p.setStrokeJoin(skia.Paint.kRound_Join)
    return p


def path(points, close=False):
    p = skia.Path()
    p.moveTo(*points[0])
    for point in points[1:]:
        p.lineTo(*point)
    if close:
        p.close()
    return p


def line(c, x1, y1, x2, y2, code, alpha=255, weight=1):
    c.drawLine(x1, y1, x2, y2, paint(code, int(alpha), weight))


def circle(c, x, y, r, code, alpha=255, weight=0):
    c.drawCircle(x, y, r, paint(code, int(alpha), weight))


def diamond(c, x, y, r, code, alpha=255):
    c.drawPath(path([(x,y-r),(x+r,y),(x,y+r),(x-r,y)], True), paint(code,int(alpha)))


def rect(c, x1, y1, x2, y2, code, alpha=255):
    c.drawRect(skia.Rect.MakeLTRB(x1,y1,x2,y2), paint(code,int(alpha)))


@functools.lru_cache(maxsize=64)
def gradient(y0, y1, stops, shades):
    return skia.GradientShader.MakeLinear([(0,y0),(0,y1)], [color(k,a) for k,a in shades], stops)


def shade(c, y0, y1, stops, shades):
    p=skia.Paint()
    p.setShader(gradient(y0, y1, tuple(stops), tuple(shades)))
    c.drawRect(skia.Rect.MakeLTRB(0,y0,W,y1),p)


def typeface(envkey, choices):
    candidates = [os.environ.get(envkey, "")] + [str(Path(os.environ.get("WINDIR","C:/Windows")) / "Fonts" / k) for k in choices]
    for f in candidates:
        if f and Path(f).is_file():
            return skia.Typeface.MakeFromFile(f)
    raise FileNotFoundError(f"请通过 {envkey} 设置支持中文的字体文件路径")


TYPE = {
    "serif":typeface("ZELDA_SERIF", ["NotoSerifSC-VF.ttf","simsun.ttc"]),
    "sans":typeface("ZELDA_SANS", ["msyh.ttc","Deng.ttf"]),
    "bold":typeface("ZELDA_BOLD", ["msyhbd.ttc","Dengb.ttf","msyh.ttc"]),
    "latin":typeface("ZELDA_LATIN", ["georgia.ttf","cambria.ttc","msyh.ttc"]),
}


@functools.lru_cache(maxsize=300)
def font(kind, size):
    f = skia.Font(TYPE[kind], float(size))
    f.setSubpixel(True)
    f.setEdging(skia.Font.Edging.kAntiAlias)
    return f


@functools.lru_cache(maxsize=4096)
def width(s, size, kind):
    return font(kind,size).measureText(s)


def text(c, s, x, baseline, size, code=PAPER, kind="sans", align="left", alpha=255, max_w=None):
    if not s or alpha <= 0:
        return
    while max_w and width(s,size,kind) > max_w and size > 11:
        size -= 1
    dx = width(s,size,kind) * {"left":0,"middle":.5,"right":1}[align]
    c.drawString(s, x-dx, baseline, font(kind,size), paint(code,int(alpha)))


def crest(c, x,y, s=14, code=GOLD):
    for dx,dy in [(0,-.57),(-.5,.35),(.5,.35)]:
        a,b=x+dx*s,y+dy*s
        c.drawPath(path([(a,b-s*.48),(a-s*.48,b+s*.36),(a+s*.48,b+s*.36)], True), paint(code,230))


BRANCH_NAMES={"child":"少年线","adult":"成年线","fall":"败北线"}
BRANCH_ORDER=("child","adult","fall")
BRANCH_CAUSE={"child":"勇者获胜，林克回到童年","adult":"勇者获胜，公主留在获救的王国","fall":"勇者落败，加侬夺得三角力量"}
TURN_NAMES={"child":"跟随林克","adult":"切换分支","fall":"切换分支"}


def location(s,t,ending_adult=False):
    key=s.key
    if key=="ending" and ending_adult:
        return ("adult","尾声回望","成年线","勇者离开后的海拉鲁")
    if key in {"opening","ending"}:
        return ("child","开场" if key=="opening" else "尾声","时之笛的庭院","林克回到童年的那一刻")
    if key=="split":
        return ("split","分岔点","时之笛的决战","勇者的命运分成三条路")
    if key=="distance":
        return ("gap","时间线衔接","通往旷野的留白","三条旧线如何接续，仍未揭晓")
    if key=="war":
        return ("wild","旷野时代 · 外传","远古的封印战争","《王国之泪》回忆中的往事")
    if key=="calamity":
        return ("side","旷野时代 · 外传","大灾厄的另一条路","小守护者穿越时间后")
    if key=="elsewhere":
        return ("side","主线年表之外","独立外传","每部作品有自己的舞台")
    if s.route=="wild":
        return ("wild","三条旧线之后","旷野时代","与旧时代的衔接仍有留白")
    if s.route=="origin":
        return ("origin","当前位置","共同起源","三条时间线分岔之前")
    first=s.key==GROUPS[s.route][0]
    top=TURN_NAMES[s.route]+" · 回到分岔点" if first and t<3.2 else "当前位置"
    return (s.route,top,BRANCH_NAMES[s.route],BRANCH_CAUSE[s.route])


def branch_paths(c, root, fork, ends, current):
    """Both maps share the same topology, the same lane order and the same colours."""
    (rx,ry),(fx,fy)=root,fork
    ex=ends[0][0]
    junction=rx+(fx-rx)*.35
    def curve(start, bend1, bend2, end, code, alpha, weight):
        p=skia.Path()
        p.moveTo(*start); p.cubicTo(*bend1,*bend2,*end)
        c.drawPath(p,paint(code,alpha,weight))
    all_routes=current=="split"
    win=all_routes or current in ("child","adult")
    base_alpha=151
    faint="6C807A"
    line(c,rx,ry,junction,ry,GOLD if (win or current=="fall") else faint,
         255 if (win or current=="fall") else base_alpha,2.6)
    curve((junction,ry),(junction+(fx-junction)*.50,ry),(fx-(fx-junction)*.30,fy),(fx,fy),
          GOLD if win else faint,240 if win else base_alpha,2.4)
    for route,(x,y) in zip(BRANCH_ORDER,ends):
        active=all_routes or current==route
        start=(junction,ry) if route=="fall" else (fx,fy)
        sx,sy=start
        curve(start,(sx+(ex-sx)*.46,sy),(ex-(ex-sx)*.42,y),(x,y),
              ROUTES[route][1] if active else faint,255 if active else base_alpha,3.0 if active else 1.9)


def header(c,s,t,dur,ending_adult=False):
    route,kicker,title,note=location(s,t,ending_adult)
    hue=ROUTES.get(route,ROUTES["map"])[1]
    # This illustrated masthead sits above the plate, so its labels never cover the art.
    rect(c,0,0,W,157,BG)
    x0,rootx,endx=49,144,220
    center=84
    rootcol=GOLD if route in {"origin","split","child","adult","fall"} else "8D9990"
    text(c,"共同起源",x0,68,21,rootcol,"bold")
    line(c,x0,center,rootx,center,rootcol,214,2.0)
    diamond(c,x0,center,4.2,rootcol)
    ends=[(endx,47),(endx,84),(endx,121)]
    branch_paths(c,(rootx,center),(181,66),ends,route)
    diamond(c,rootx,center,6.5,GOLD if route in {"origin","split"} else MUTE)
    if route in {"origin","split"}:
        at=rootx
        if s.key in GROUPS["origin"]:
            at=x0+(rootx-x0)*GROUPS["origin"].index(s.key)/(len(GROUPS["origin"])-1)
        circle(c,at,center,9,GOLD,230,1.7)
        circle(c,at,center,3.5,PAPER)
    text(c,"时之笛",rootx-1,122,18,MUTE,"sans","middle")
    for k,(x,y) in zip(BRANCH_ORDER,ends):
        active=route in {k,"split"}
        co=ROUTES[k][1] if active else "A1B2A8"
        if active:
            circle(c,x,y,7.5,co,245,1.4)
            circle(c,x,y,3,PAPER)
        else:
            circle(c,x,y,3.5,co,210)
        text(c,BRANCH_NAMES[k],x+14,y+7,22,co,"bold" if active else "sans")
    line(c,330,34,330,135,MUTE,74,1.0)
    diamond(c,356,45,3.8,hue)
    text(c,kicker,372,51,18,MUTE,"sans")
    text(c,title,352,97,36,hue,"bold",max_w=318)
    text(c,note,354,133,21,PAPER,"sans",max_w=320)
    line(c,46,156,674,156,MUTE,74,1.1)


def contours():
    curves=skia.Path()
    for j in range(15):
        R=48+22*j
        points=[]
        for i in range(111):
            a=i*2*math.pi/110
            r=R*(1+.14*math.sin(3*a+.15*j)+.055*math.sin(7*a+.08*j))
            points.append((720+r*math.cos(a),1188+.68*r*math.sin(a)))
        curves.addPath(path(points, True))
    return curves


CONTOURS=contours()
SAMPLE=skia.SamplingOptions(skia.FilterMode.kLinear,skia.MipmapMode.kNone)


class Frames:
    def __init__(self, data_dir, px_width):
        self.timing=json.loads((data_dir/"timing.json").read_text(encoding="utf-8"))
        self.shots=self.timing["scenes"]
        self.ends=[q["end"] for q in self.shots]
        self.caps=self.timing["captions"]
        self.cap_starts=[q["start"] for q in self.caps]
        assert [s.key for s in SCENES] == [s["key"] for s in self.shots]
        split=next(s for s in self.shots if s["key"]=="split")
        split_caps=[q for q in self.caps if split["start"]<=q["start"]<split["end"]]
        span=split["end"]-split["start"]
        self.fork_cues={}
        for cue,token,default in [("fall","败北",.03),("win","打赢",.25),("child","少年线",.45),("adult","成年线",.66)]:
            self.fork_cues[cue]=next((q["start"]-split["start"] for q in split_caps if token in q["text"]),span*default)
        ending=next(s for s in self.shots if s["key"]=="ending")
        self.ending_switch=next((q["start"]-ending["start"] for q in self.caps
                                if q["start"]>=ending["start"] and "成年线" in q["text"]),float("inf"))
        self.width=px_width
        self.pixels=np.zeros((round(px_width*16/9),px_width,4),dtype=np.uint8)
        info=skia.ImageInfo.Make(self.pixels.shape[1],self.pixels.shape[0],
                                 skia.ColorType.kBGRA_8888_ColorType,skia.AlphaType.kOpaque_AlphaType)
        self.surface=skia.Surface.MakeRasterDirect(info,self.pixels,self.pixels.strides[0])
        self.canvas=self.surface.getCanvas()
        self.canvas.scale(px_width/W, self.pixels.shape[0]/H)
        self.images={}
        for group in "ABCD":
            img=skia.Image.open(str(data_dir/(group+".png")))
            for i in range(6):
                col,row=i%2,i//2
                # Each frame samples only its own illustration, including its zoom margin.
                r=skia.IRect.MakeLTRB(round(col*img.width()/2)+3,round(row*img.height()/3)+3,
                                      round((col+1)*img.width()/2)-3,round((row+1)*img.height()/3)-3)
                self.images[group+str(i)]=img.makeSubset(r)

        self.cuts=read_edits(data_dir,self.timing,SCENES)
        self.data_dir=data_dir
        self.boxes=BoxArt(data_dir/"covers")
        self.seeds={}

    def shot(self,s,t):
        shots=self.cuts[s.key]
        return max(i for i,entry in enumerate(shots) if entry[0]<=t)

    def plate(self,c,key,phase,y0,y1,alpha=255):
        if key not in self.images:
            image=skia.Image.open(str(self.data_dir/key))
            if image is None:
                raise FileNotFoundError(self.data_dir/key)
            self.images[key]=image
        im=self.images[key]
        w,h=im.width(),im.height()
        aspect=W/(y1-y0)
        if key not in self.seeds:
            self.seeds[key]=zlib.crc32(key.encode("utf8")) % 257
        seed=self.seeds[key]
        progress=ease(phase)
        zoom=1.008+.035*(progress if seed%2 else 1-progress)
        srcw=min(w, h*aspect)/zoom
        srch=srcw/aspect
        fx=.5 + .13*math.sin(seed+progress)
        fy=.46 + .10*math.sin(seed*2+progress)
        x=fx*(w-srcw); y=fy*(h-srch)
        c.drawImageRect(im,skia.Rect.MakeXYWH(x,y,srcw,srch),skia.Rect.MakeLTRB(0,y0,W,y1),SAMPLE,
                        paint("FFFFFF",alpha))

    def art(self,c,s,t,dur,y0=157,y1=809):
        shots=self.cuts[s.key]
        index=self.shot(s,t)
        start,key,_=shots[index]
        end=shots[index+1][0] if index+1<len(shots) else dur
        pos=clamp((t-start)/(end-start))
        dissolve=.30 if s.key in {"opening","ending","dream","breath","wind","tears"} else 0
        if index and dissolve and t-start<dissolve:
            self.plate(c,shots[index-1][1],1,y0,y1)
            self.plate(c,key,pos,y0,y1,round(255*ease((t-start)/dissolve)))
        else:
            self.plate(c,key,pos,y0,y1)
        shade(c,y0,y0+32,(0,.55,1),((BG,112),(BG,26),(BG,0)))
        shade(c,y1-194,y1,(0,.32,.69,1),((BG,0),(BG,42),(BG,175),(BG,255)))

    def regular(self,c,s,t,dur,index):
        hue=ROUTES[s.route][1]
        self.art(c,s,t,dur)
        rise=13*(1-ease(t/.7))
        line(c,48,649+rise,85,649+rise,hue,234,3)
        text(c,s.title,46,728+rise,64,PAPER,"serif",max_w=623)
        kind="sans" if any("\u3400" <= x <= "\u9fff" for x in s.subtitle) else "latin"
        text(c,s.subtitle,50,777+rise,24,hue,kind,max_w=618)
        if s.key=="calamity":
            y=871
            line(c,68,y,630,y,MUTE,133,1.6)
            self.curve(c,[(163,y),(222,y),(212,y-38),(287,y-38)],hue,1,False)
            line(c,287,y-38,601,y-38,hue,234,2.5)
            circle(c,163,y,5,MUTE); circle(c,601,y-38,8.5,hue,245,1.7); circle(c,601,y-38,3.6,PAPER)
            text(c,"大灾厄",64,909,22,MUTE)
            text(c,"小守护者改变的历史",600,819,22,hue,"bold","right")
            text(c,"旷野之息的历史",633,909,21,MUTE,"sans","right")
        else:
            self.local_rail(c,s,t)

    def local_rail(self,c,s,t):
        group=GROUPS[s.route]
        entries=[(e if isinstance(e,tuple) else (e,)) for e in group]
        j=next(i for i,e in enumerate(entries) if s.key in e)
        x0,x1=59,634
        xx=[x0+(x1-x0)*i/max(1,len(entries)-1) for i in range(len(entries))]
        y=864
        hue=ROUTES[s.route][1]
        section="旷野篇" if s.route=="wild" else "本线"
        text(c,f"{section}第 {j+1} / {len(entries)} 站",51,829,23,hue,"bold")
        if len(entries[j])==2:
            text(c,"两章顺序可互换",642,829,21,MUTE,"sans","right")
        elif s.route=="wild":
            text(c,"按故事发生顺序",642,829,20,MUTE,"sans","right")
        line(c,x0,y,x1,y,MUTE,69,1.25)
        tip=xx[j]
        line(c,x0,y,tip,y,hue,232,2.7)
        for i,(x,grp) in enumerate(zip(xx,entries)):
            col=hue if i<=j else MUTE
            if len(grp)==2:
                for off in (-8,8):
                    line(c,x-12,y,x,y+off,col,173,1.2)
                    line(c,x,y+off,x+12,y,col,173,1.2)
                    circle(c,x,y+off,3.4,col,240)
            else:
                diamond(c,x,y,5 if i==j else 3.4,col,220 if i<=j else 130)
        yo= -8 if s.key=="seasons" else (8 if s.key=="ages" else 0)
        halo=9+(math.sin(2.4*t)+1)*2.2
        circle(c,tip,y+yo,halo,hue,107,1.0)
        circle(c,tip,y+yo,3.9,PAPER,255)
        def entry_name(entry):
            return "不可思议的果实" if len(entry)>1 else SHORT[entry[0]]
        if j:
            previous=("上一站",entry_name(entries[j-1]))
        elif s.route in BRANCH_ORDER:
            previous=("分岔点","时之笛")
        elif s.route=="wild":
            previous=("时代","海拉鲁远古")
        else:
            previous=("起点","云海之上")
        next_place=("下一站",entry_name(entries[j+1])) if j+1<len(entries) else None
        if s.key=="ocarina":
            next_place=("接下来","三条分支")
        for x,item in ((51,previous),(354,next_place)):
            if item:
                label,name=item
                text(c,label,x,911,19,MUTE)
                text(c,name,x+68,911,23,PAPER,"sans",max_w=230)

    def cover(self,c,s,t,dur):
        self.art(c,s,t,dur,157,857)
        shade(c,408,870,(0,.54,1),((BG,0),(BG,120),(BG,255)))
        if s.key=="opening":
            text(c,"海拉鲁的",48,682+12*(1-ease(t/.8)),80,PAPER,"serif")
            text(c,"三种命运",44,804+15*(1-ease((t-.15)/.85)),110,"F4DC98","serif")
            line(c,52,858,150,858,GOLD,245,2)
            text(c,"塞尔达传说 · 21 部正篇的故事时间线",172,866,22,MUTE,max_w=473)
        else:
            text(c,"回到那个庭院",47,755,76,PAPER,"serif",max_w=620)
            line(c,52,819,127,819,GOLD,230,2)
            moment="成年线 · 人们仍记得时之勇者" if t>=self.ending_switch else "时之笛 · 回到童年的林克"
            text(c,moment,145,827,21,MUTE)
            text(c,"编年依据　任天堂《海拉鲁编年史》40 周年版",51,1235,17,MUTE)

    def curve(self,c,pts,col,p,background=True):
        curve=skia.Path()
        curve.moveTo(*pts[0])
        curve.cubicTo(*pts[1],*pts[2],*pts[3])
        if background:
            c.drawPath(curve,paint(col,72,1.5))
        length=skia.PathMeasure(curve,False)
        d=length.getLength()*clamp(p)
        if d>.1:
            sub=skia.Path()
            length.getSegment(0,d,sub,True)
            c.drawPath(sub,paint(col,46,7))
            c.drawPath(sub,paint(col,237,2.5))
        if 0.01<p<1:
            point,_=length.getPosTan(d)
            circle(c,point.x(),point.y(),4.6,PAPER)

    def fork(self,c,t,dur):
        text(c,"同一场决战",46,284,71,PAPER,"serif")
        text(c,"《时之笛》的结局，分出了三条历史。",48,337,25,MUTE)
        root=(88,612); fork=(246,533)
        ends=[(370,443),(370,613),(370,785)]
        branch_paths(c,root,fork,ends,None)
        jx=root[0]+(fork[0]-root[0])*.35
        origin=(jx,root[1])
        progress={k:ease((t-onset)/1.10) for k,onset in self.fork_cues.items()}
        line(c,*root,*origin,GOLD,242,3)
        self.curve(c,[origin,(jx+(246-jx)*.50,612),(246-(246-jx)*.30,533),fork],GOLD,progress["win"],False)
        notes={"child":"跟着回到童年的林克","adult":"留在林克救下的海拉鲁","fall":"加侬夺得完整的三角力量"}
        for key,end in zip(BRANCH_ORDER,ends):
            x,y=end
            start=origin if key=="fall" else fork
            sx,sy=start
            p=progress[key]; hue=ROUTES[key][1]
            self.curve(c,[start,(sx+(x-sx)*.46,sy),(x-(x-sx)*.42,y),end],hue,p,False)
            circle(c,x,y,9,hue,110+int(140*p),1.6)
            if p:
                circle(c,x,y,4.0,PAPER,int(255*p))
            text(c,BRANCH_NAMES[key],x+28,y+5,36,hue,"bold",alpha=135+int(120*p))
            text(c,notes[key],x+29,y+46,22,PAPER,"sans",alpha=130+int(125*p),max_w=283)
        circle(c,*root,23,GOLD,230,1.6)
        crest(c,*root,18)
        text(c,"时之笛",root[0],root[1]+61,25,PAPER,"bold","middle")
        circle(c,*fork,4,GOLD,120+int(135*progress["win"]))
        text(c,"勇者获胜",213,498,23,GOLD,"bold","middle",alpha=130+int(125*progress["win"]))
        text(c,"勇者败北",215,781,23,ROUTES["fall"][1],"bold","middle",alpha=130+int(125*progress["fall"]))

    def distance(self,c,t,dur):
        text(c,"走到旷野之前",46,270,68,PAPER,"serif")
        text(c,"40 周年编年史怎样排列这两作？",50,324,25,MUTE)
        for i,(k,lb) in enumerate([("child","少年线"),("adult","成年线"),("fall","败北线")]):
            x=[135,355,575][i];co=ROUTES[k][1]
            text(c,lb,x,398,32,co,"bold","middle")
            diamond(c,x,434,8,co)
            for j in range(8):
                a=int((208-j*19)*(.5+.5*ease(t-j*.11)))
                line(c,x,452+j*12,x,456+j*12,co,a,2)
        text(c,"其间的历史仍有留白",355,607,32,PAPER,"serif","middle")
        line(c,72,648,648,648,GOLD,66,1)
        p=ease((t-2.4)/2)
        co=ROUTES["wild"][1]
        text(c,"三条路线末尾收录的作品",355,715,21,MUTE,"sans","middle")
        line(c,166,770,544,770,co,65,1.5)
        line(c,166,770,166+378*p,770,co,229,3)
        for x,na in [(166,"旷野之息"),(544,"王国之泪")]:
            diamond(c,x,770,8,co)
            text(c,na,x,833,32,co,"serif","middle")

    def others(self,c,s,t,dur):
        self.art(c,s,t,dur)
        titles=[("塞尔达无双","不同时代的勇者并肩作战"),
                ("海拉鲁的节奏","踏着节拍穿过海拉鲁"),
                ("汀格尔外传","乘气球远行的地图师")]
        title,note=titles[self.shot(s,t)]
        text(c,title,48,728,64,PAPER,"serif",max_w=625)
        text(c,"地图之外的冒险",50,776,24,ROUTES["side"][1])
        line(c,51,834,91,834,ROUTES["side"][1],195,2)
        text(c,note,51,887,28,PAPER,"sans")

    def caption(self,c,time,shot_start):
        k=bisect.bisect_right(self.cap_starts,time)-1
        if k<0: return
        cap=self.caps[k]
        if cap["start"]<shot_start-.01 or time>cap["end"]+.32: return
        lines=wrap(cap["text"])
        for j,s in enumerate(lines):
            text(c,s,265,1080+(j-(len(lines)-1)/2)*49,33,PAPER,"bold")

    def frame(self,i,show_captions=True):
        time=i/self.timing["fps"]
        index=min(bisect.bisect_right(self.ends,time),len(SCENES)-1)
        s,meta=SCENES[index],self.shots[index]
        t=time-meta["start"]; dur=meta["end"]-meta["start"]; c=self.canvas
        c.clear(color(BG))
        c.drawPath(CONTOURS,paint("97C9AD",23,.75))
        if s.key in {"opening","ending"}: self.cover(c,s,t,dur)
        elif s.key=="split": self.fork(c,t,dur)
        elif s.key=="distance": self.distance(c,t,dur)
        elif s.key=="elsewhere": self.others(c,s,t,dur)
        else: self.regular(c,s,t,dur,index)
        keys=titles_for(s.key,self.shot(s,t) if s.key=="elsewhere" else 0)
        note="GBA 合辑收录《四支剑》" if s.key=="four" else ""
        self.boxes.draw(c,keys,note,text,paint,rect)
        if show_captions:
            self.caption(c,time,meta["start"])
        # A short dip links the plate changes, while the top chapter bar stays legible.
        if index and t<.23:
            rect(c,0,157,W,1180,BG,int(141*(1-ease(t/.23))))
        if index<len(SCENES)-1 and dur-t<.16:
            rect(c,0,157,W,1180,BG,int(112*(1-ease((dur-t)/.16))))
        header(c,s,t,dur,s.key=="ending" and t>=self.ending_switch)
        return self.pixels


@functools.lru_cache(maxsize=512)
def wrap(s):
    size, limit = 33, 394
    closing = "，。？！、：；）》”"
    terms = ("塞尔达", "林克", "海拉鲁", "加侬多夫", "三角力量", "时之笛", "时间线", "大师之剑", "小守护者", "四英杰", "海拉鲁城堡", "王国之泪", "旷野之息", "塔尔米纳")
    protected = set()
    for term in terms:
        start = s.find(term)
        while start >= 0:
            protected.update(range(start+1,start+len(term)))
            start = s.find(term,start+1)
    # Choose the fewest lines and balance their widths; keep names and punctuation together.
    best = {len(s): (0, 0, ())}
    for i in reversed(range(len(s))):
        candidates=[]
        for end in range(i+1,len(s)+1):
            phrase=s[i:end]
            pixels=width(phrase,size,"bold")
            if pixels>limit: break
            if end not in best or (end<len(s) and (s[end] in closing or s[end-1] in "《（“")): continue
            count,penalty,rest=best[end]
            cost=(limit-pixels)**2 + (45000 if end in protected else 0)
            if phrase[-1] in "，。！？；": cost-=3100
            candidates.append((count+1,penalty+cost,(phrase,)+rest))
        if candidates: best[i]=min(candidates)
    return best[0][2]


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--data",type=Path,default=ROOT)
    ap.add_argument("--width",type=int,default=1080)
    ap.add_argument("--output",type=Path,required=True)
    ap.add_argument("--audio",type=Path)
    ap.add_argument("--still",type=float)
    ap.add_argument("--encoder",choices=["x264","nvenc"],default="x264")
    ap.add_argument("--no-captions",action="store_true",help="导出无硬字幕画面，供重新配音与剪辑")
    ap.add_argument("--frames",nargs=2,type=int,metavar=("START","STOP"),help="导出指定帧区间，含起始帧")
    args=ap.parse_args()
    f=Frames(args.data,args.width)
    if args.still is not None:
        a=f.frame(round(args.still*f.timing["fps"]),not args.no_captions)
        Image.fromarray(a[:,:,[2,1,0]]).save(args.output)
        return
    rate=f.timing["fps"]; limit=f.timing["frames"]
    start,stop=args.frames or (0,limit)
    if not 0<=start<stop<=limit or (args.frames and args.audio):
        ap.error("局部导出需指定有效的纯画面帧区间")
    enc=["-c:v","h264_nvenc","-preset","p4","-rc","vbr","-cq","19","-b:v","0","-maxrate","14M","-bufsize","28M"] if args.encoder=="nvenc" else ["-c:v","libx264","-preset","veryfast","-crf","20","-threads","6"]
    cmd=[imageio_ffmpeg.get_ffmpeg_exe(),"-hide_banner","-loglevel","warning","-y","-f","rawvideo","-pixel_format","bgra",
         "-video_size",f"{f.pixels.shape[1]}x{f.pixels.shape[0]}","-framerate",str(rate),"-i","pipe:0"]
    if args.audio:
        cmd += ["-i",str(args.audio),"-map","0:v:0","-map","1:a:0"]
    cmd += ["-vf","scale=out_color_matrix=bt709,format=yuv420p"]+enc+["-colorspace","bt709","-color_primaries","bt709","-color_trc","bt709"]
    if args.audio:
        cmd += ["-c:a","aac","-b:a","160k"]
    cmd += ["-movflags","+faststart","-metadata","title=海拉鲁的三种命运",str(args.output)]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE,bufsize=0) as proc:
        try:
            for i in range(start,stop):
                proc.stdin.write(memoryview(f.frame(i,not args.no_captions)).cast("B"))
                if i%(rate*20)==0:
                    print(f"{i/rate:.0f} / {limit/rate:.0f} 秒",flush=True)
        finally:
            proc.stdin.close()
        if proc.wait(): raise RuntimeError("视频编码失败")


if __name__=="__main__":
    main()
