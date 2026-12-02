"""用本地 MeloTTS 模型录制普通话旁白并生成实际字幕时码。"""
import argparse
import hashlib
import json
import re
import wave
from pathlib import Path

import numpy as np
import sherpa_onnx

from story import SCENES


ROOT = Path(__file__).resolve().parent
FPS = 24


def wav_write(path, signal, rate):
    signal = np.asarray(signal)
    channels = 1 if signal.ndim == 1 else signal.shape[1]
    with wave.open(str(path), "wb") as f:
        f.setparams((channels, 2, rate, 0, "NONE", "not compressed"))
        f.writeframes((np.clip(signal, -0.995, 0.995) * 32767).astype("<i2").tobytes())


def clock_srt(seconds):
    n = round(seconds * 1000)
    return f"{n // 3600000:02}:{n // 60000 % 60:02}:{n // 1000 % 60:02},{n % 1000:03}"


def caption_units(sentence, limit=25):
    if sentence == "成年线留在他救下的海拉鲁，看勇者离开后，王国又发生了什么。":
        return ["成年线留在他救下的海拉鲁，", "看勇者离开后，王国又发生了什么。"]
    pieces = re.findall(r"[^，。！？、：；]+[，。！？、：；]?", sentence)
    out, active = [], ""
    for piece in pieces:
        if active and len(active + piece) > limit:
            out.append(active)
            active = ""
        active += piece
    if active:
        out.append(active)
    return out


def spoken(text):
    # 音频采用语音词典中的常用字，字幕始终保留作品的写法。
    return text.replace("塞尔达", "赛尔达")


def take(tts, text, cache):
    digest = hashlib.sha256(("zelda-v2|1.04|" + spoken(text)).encode()).hexdigest()[:20]
    f = cache / (digest + ".npy")
    if f.is_file():
        return np.load(f)
    aud = tts.generate(spoken(text), sid=0, speed=1.04)
    x = np.asarray(aud.samples, dtype="float32")
    rate = aud.sample_rate
    audible = np.flatnonzero(np.abs(x) > 0.007)
    if not len(audible) or len(x) < rate * .2:
        raise RuntimeError("旁白合成没有产生有效人声：" + text)
    x = x[max(0, audible[0] - int(.042 * rate)):min(len(x), audible[-1] + int(.095 * rate))]
    n = min(len(x) // 3, int(.012 * rate))
    x[:n] *= np.linspace(0, 1, n)
    x[-n:] *= np.linspace(1, 0, n)
    loud = np.abs(x) > 0.018
    level = np.sqrt(np.mean(x[loud] ** 2)) if np.any(loud) else .1
    x *= min(.19 / max(level, .01), .80 / max(np.max(np.abs(x)), .01))
    np.save(f, x)
    return x


def record(model_dir, out):
    out.mkdir(parents=True, exist_ok=True)
    cache = out / "takes"
    cache.mkdir(exist_ok=True)
    vits = sherpa_onnx.OfflineTtsVitsModelConfig(
        model=str(model_dir / "model.onnx"), lexicon=str(model_dir / "lexicon.txt"),
        tokens=str(model_dir / "tokens.txt"), dict_dir=str(model_dir / "dict"),
        noise_scale=.51, noise_scale_w=.64)
    conf = sherpa_onnx.OfflineTtsConfig()
    conf.model.vits = vits
    conf.model.num_threads = 4
    conf.model.provider = "cpu"
    conf.rule_fsts = ",".join(str(model_dir / n) for n in ("date.fst", "number.fst", "new_heteronym.fst"))
    if not conf.validate():
        raise RuntimeError("语音模型的文件配置未通过检查")
    tts = sherpa_onnx.OfflineTts(conf)
    rate = tts.sample_rate
    timeline = {"fps": FPS, "sample_rate": rate, "scenes": [], "captions": []}
    tracks = []
    frame = 0
    for s in SCENES:
        start = frame / FPS
        cursor = start + (.52 if s.key in {"opening", "split", "distance", "ending"} else .29)
        for line in s.lines:
            sentences = re.findall(r"[^。！？]+[。！？]?", line)
            for sentence in sentences:
                audio = take(tts, sentence, cache)
                dur = len(audio) / rate
                tracks.append((round(cursor * rate), audio))
                units = caption_units(sentence)
                weights = [len(q.strip("。！？")) + 0.85 * q.count("，") for q in units]
                total = sum(weights)
                acc = 0
                for q, w in zip(units, weights):
                    t0 = cursor + dur * acc / total
                    acc += w
                    t1 = cursor + dur * acc / total
                    timeline["captions"].append({"start": round(t0, 4), "end": round(t1, 4), "text": q})
                cursor += dur + .16
            cursor += .10
        hold = 1.55 if s.key == "ending" else (.66 if s.key in {"split", "distance", "opening"} else .38)
        frame = int(np.ceil((cursor + hold) * FPS))
        timeline["scenes"].append({"key": s.key, "start": start, "end": frame / FPS})
        print(f"{s.key:12} {start:6.1f} – {frame/FPS:6.1f}", flush=True)
    timeline["frames"] = frame
    timeline["duration"] = frame / FPS
    voice = np.zeros(round(frame / FPS * rate), dtype="float32")
    for idx, a in tracks:
        voice[idx:idx + len(a)] = a
    wav_write(out / "voice.wav", voice, rate)
    (out / "timing.json").write_text(json.dumps(timeline, ensure_ascii=False, indent=2), encoding="utf-8")
    srt = [f"{i}\n{clock_srt(v['start'])} --> {clock_srt(v['end'])}\n{v['text']}\n"
           for i, v in enumerate(timeline["captions"], 1)]
    (out / "captions.srt").write_text("\n".join(srt), encoding="utf-8-sig")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("model", type=Path)
    p.add_argument("--out", type=Path, default=ROOT)
    args = p.parse_args()
    record(args.model.resolve(), args.out.resolve())
