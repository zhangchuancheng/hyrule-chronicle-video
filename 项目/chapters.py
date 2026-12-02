"""把每个剧情段落写入 MP4 章节表，不重新编码已经完成的画面和声音。"""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import imageio_ffmpeg

from story import SCENES


def chapter_title(scene):
    labels={"origin":"共同起源","child":"少年线","adult":"成年线","fall":"败北线","wild":"旷野时代"}
    special={"opening":"序章","split":"三线分岔","distance":"时代衔接","war":"旷野远古 · 外传",
             "calamity":"大灾厄 · 外传","elsewhere":"独立外传","ending":"两线回望"}
    title=scene.title.replace("\n","")
    if scene.key in ("seasons","ages"):
        title += " · "+scene.subtitle.split("/")[0].strip()
    if scene.key=="original":
        title += "（初代）"
    return f"{special.get(scene.key) or labels[scene.route]}｜{title}"


def add_chapters(source, dest, folder):
    timing=json.loads((folder/"timing.json").read_text(encoding="utf8"))
    meta=[";FFMETADATA1"]
    for s,t in zip(SCENES,timing["scenes"],strict=True):
        meta.extend(["[CHAPTER]","TIMEBASE=1/1000",f"START={round(1000*t['start'])}",
                     f"END={round(1000*t['end'])}","title="+chapter_title(s)])
    with TemporaryDirectory() as temp:
        f=Path(temp)/"chapter.ffmeta"
        f.write_text("\n".join(meta)+"\n",encoding="utf8")
        subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),"-v","error","-nostdin","-y",
                        "-i",str(source),"-f","ffmetadata","-i",str(f),"-map","0:v:0",
                        "-map","0:a:0?","-map_metadata","0","-map_chapters","1","-c","copy",
                        "-movflags","+faststart",str(dest)],check=True)


if __name__=="__main__":
    add_chapters(Path(sys.argv[1]),Path(sys.argv[2]),Path(__file__).resolve().parent)
