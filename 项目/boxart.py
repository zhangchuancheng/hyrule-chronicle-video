"""作品段落与游戏盒封的映射。盒封随作品切换，始终显示完整正面。"""
from functools import lru_cache
import skia


def titles_for(scene, shot=0):
    if scene in {"opening","split","ending"}:
        return ("ocarina",)
    if scene=="distance":
        return ("breath","tears")
    if scene=="elsewhere":
        return (("warriors","cadence","tingle")[shot],)
    return (scene,)


class BoxArt:
    def __init__(self, folder):
        self.folder=folder
        self.sampling=skia.SamplingOptions(skia.FilterMode.kLinear,skia.MipmapMode.kLinear)

    @lru_cache(maxsize=64)
    def picture(self, key):
        path=self.folder/(key+".jpg")
        if not path.is_file():
            raise FileNotFoundError(path)
        im=skia.Image.open(str(path)).makeRasterImage()
        return im.withDefaultMipmaps()

    def draw(self, canvas, keys, note, text, paint, rect):
        x0,x1=46,244
        top,bottom=942,(1160 if note else 1196)
        gap=9
        available=(x1-x0-gap*(len(keys)-1))/len(keys)
        for i,key in enumerate(keys):
            im=self.picture(key)
            scale=min(available/im.width(),(bottom-top)/im.height())
            w,h=im.width()*scale,im.height()*scale
            x=x0+i*(available+gap)+(available-w)/2
            y=top+(bottom-top-h)/2
            rect(canvas,x+2,y+4,x+w+3,y+h+5,"071516",160)
            canvas.drawImageRect(im,skia.Rect.MakeXYWH(x,y,w,h),self.sampling)
            canvas.drawRect(skia.Rect.MakeXYWH(x,y,w,h),paint("DFDCC3",124,1.0))
        if note:
            text(canvas,note,(x0+x1)/2,1183,18,"CCD2C0","sans","middle",max_w=208)
