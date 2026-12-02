"""把分镜中的台词锚点换算成画面切换时码。"""
import json


def cue_time(captions, phrase):
    passage = "".join(c["text"] for c in captions)
    start = passage.find(phrase)
    if start < 0:
        raise ValueError(f"字幕中找不到分镜锚点 {phrase!r}")
    index = 0
    for cap in captions:
        length = len(cap["text"])
        if start < index + length:
            fraction = (start - index) / length
            return cap["start"] + fraction * (cap["end"] - cap["start"])
        index += length


def read_edits(folder, timing, scenes):
    boards = json.loads((folder/"storyboard.json").read_text(encoding="utf8"))
    cuts = {}
    for scene, slot in zip(scenes, timing["scenes"], strict=True):
        if scene.key in {"split","distance"}:
            continue
        shots = boards[scene.key]
        assert len(shots)>=3 and not shots[0]["anchor"]
        caps = [c for c in timing["captions"] if slot["start"] <= c["start"] < slot["end"]]
        times = [0.]
        duration = slot["end"] - slot["start"]
        hold = min(1.40, duration / (len(shots)+.4))
        for i,shot in enumerate(shots[1:], 1):
            onset = cue_time(caps,shot["anchor"]) - slot["start"]
            edit = min(duration - (len(shots)-i)*hold, max(times[-1]+hold, onset))
            times.append(round(edit*timing["fps"])/timing["fps"])
        cuts[scene.key] = [(t, scene.art if sh["image"]=="original" else sh["image"], sh["description"])
                           for t,sh in zip(times,shots)]
    return cuts
