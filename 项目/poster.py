"""生成可单独放大阅读的 21 作总览。"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image
import skia

from render import BG, PAPER, MUTE, GOLD, ROUTES, SAMPLE, color, paint, line, circle, diamond, text, crest


ROOT=Path(__file__).resolve().parent
W,H=1080,1920
SCALE=4/3


def photo(c, key, box):
    im=skia.Image.open(str(ROOT/(key[0]+".png")))
    n=int(key[1]); x=n%2; y=n//2
    left,right=x*im.width()/2+3,(x+1)*im.width()/2-3
    top,bottom=y*im.height()/3+3,(y+1)*im.height()/3-3
    a,b,d,e=box; aspect=(d-a)/(e-b)
    sw=min(right-left,(bottom-top)*aspect); sh=sw/aspect
    cx=(left+right)/2;cy=(top+bottom)/2
    c.drawImageRect(im,skia.Rect.MakeLTRB(cx-sw/2,cy-sh/2,cx+sw/2,cy+sh/2),skia.Rect.MakeLTRB(*box),SAMPLE)


def branch(c,x,co,title,note,entries):
    text(c,title,x,716,39,co,"serif")
    text(c,note,x,762,21,MUTE)
    yy=832
    last=yy+69*(len(entries)-1)
    line(c,x+7,yy-13,x+7,last-10,co,108,2)
    for j,name in enumerate(entries):
        y=yy+j*69
        diamond(c,x+7,y-10,5.4,co)
        text(c,name,x+25,y,25,PAPER,"sans",max_w=273)


def build(out):
    surf=skia.Surface(round(W*SCALE),round(H*SCALE))
    c=surf.getCanvas(); c.scale(SCALE,SCALE);c.clear(color(BG))
    photo(c,"A1",(539,0,1080,323))
    shader=skia.GradientShader.MakeLinear([(535,0),(870,0)],[color(BG),color(BG,0)])
    p=skia.Paint();p.setShader(shader);c.drawRect(skia.Rect.MakeLTRB(535,0,872,323),p)
    shader=skia.GradientShader.MakeLinear([(0,255),(0,325)],[color(BG,0),color(BG)])
    p=skia.Paint();p.setShader(shader);c.drawRect(skia.Rect.MakeLTRB(500,255,1080,325),p)
    crest(c,74,83,23);text(c,"塞尔达传说",110,94,30,PAPER,"bold")
    text(c,"海拉鲁故事时间线",56,209,77,PAPER,"serif")
    text(c,"21 部正篇  ·  按故事发生顺序阅读",62,269,29,GOLD)
    line(c,60,331,1020,331,GOLD,119)
    text(c,"共同起源",62,400,39,GOLD,"serif")
    xs=[109,385,665,940]
    line(c,xs[0],467,xs[-1],467,GOLD,180,2.2)
    for x,(t,desc) in zip(xs,[("御天之剑","大师之剑诞生"),("缩小帽","四支剑诞生"),("四支剑","一人分身为四"),("时之笛","穿越七年的决战")]):
        diamond(c,x,467,8,GOLD);text(c,t,x,512,28,PAPER,"bold","middle")
        text(c,desc,x,550,20,MUTE,"sans","middle")
    child,adult,fall=[ROUTES[k][1] for k in ("child","adult","fall")]
    line(c,940,565,940,583,GOLD,170,2)
    line(c,373,583,940,583,GOLD,150,2)
    line(c,877,583,877,646,fall,181,2)
    line(c,373,583,373,615,GOLD,180,2)
    line(c,205,615,544,615,GOLD,167,2)
    line(c,205,615,205,646,child,178,2);line(c,544,615,544,646,adult,178,2)
    text(c,"落败",898,637,20,fall);text(c,"获胜",395,608,20,GOLD)
    branch(c,62,child,"少年线","跟着回到童年的林克",["姆吉拉的假面","黄昏公主","四支剑＋"])
    branch(c,400,adult,"成年线","勇者离开后的海拉鲁",["风之杖","幻影沙漏","大地的汽笛"])
    branch(c,735,fall,"败北线","加侬取得完整的三角力量",["众神的三角力量","织梦岛","不可思议的果实 · 双章","众神的三角力量２","三角力量三剑客","智慧的再现","塞尔达传说（初代）","林克的冒险"])
    for x,k,caption in [(62,"A2","月亮坠落前的三天"),(400,"A3","海面之下的旧王国")]:
        photo(c,k,(x,1040,x+280,1250))
        text(c,caption,x,1288,21,MUTE)
    text(c,"双章为《大地之章》和《时空之章》，两作均可先玩。",62,1405,23,MUTE)
    line(c,62,1453,1019,1453,GOLD,130,1)
    text(c,"遥远的旷野时代",62,1534,48,ROUTES["wild"][1],"serif")
    text(c,"四十周年编年史在三条路线末尾都列出这段历史，过渡细节仍有留白。",62,1582,24,MUTE,max_w=960)
    xpts=[85,535,846];co=ROUTES["wild"][1]
    line(c,xpts[0],1644,xpts[-1],1644,co,163,2)
    for x,st in zip(xpts,["左纳乌建国与封印战争","旷野之息","王国之泪"]):
        diamond(c,x,1644,8,co);text(c,st,x-14,1701,30,PAPER,"bold")
    text(c,"《封印战记》展开远古的封印战争。",62,1780,26,MUTE)
    text(c,"《灾厄启示录》由小守护者的时间旅行写出另一种大灾厄结局。",62,1825,26,MUTE)
    line(c,62,1862,1019,1862,GOLD,84)
    text(c,"依据　任天堂《海拉鲁编年史》40 周年版",62,1902,19,MUTE)
    a=surf.makeImageSnapshot().toarray(colorType=skia.ColorType.kRGBA_8888_ColorType)
    Image.fromarray(np.array(a[:,:,:3])).save(out,optimize=True)


if __name__=="__main__":
    build(Path(sys.argv[1]))
