"""《重返庭院》室内乐编曲。由实际章节时码生成可编辑 MIDI，再与干声混音。"""
import argparse
from dataclasses import dataclass
from functools import lru_cache
import json
from pathlib import Path
import random
import re
import shutil
import subprocess
import wave

import imageio_ffmpeg
import mido
import numpy as np


ROOT = Path(__file__).resolve().parent
TPQ = 480


@lru_cache(maxsize=128)
def pitch(name):
    letter, accidental, octave = re.fullmatch(r"([A-G])([#b]?)(\d)", name).groups()
    shift = {"": 0, "#": 1, "b": -1}[accidental]
    return (int(octave) + 1) * 12 + {"C":0, "D":2, "E":4, "F":5, "G":7, "A":9, "B":11}[letter] + shift


# Each chord lists a bass and three voiced upper parts, in sounding pitch.
CHORDS = {
    "D":("D3","A3","D4","F#4"), "D6":("D3","A3","B3","F#4"),
    "D/F#":("F#2","A3","D4","F#4"), "D/A":("A2","A3","D4","F#4"),
    "Dmaj9":("D3","A3","C#4","F#4"), "Dsus":("D3","A3","D4","G4"),
    "G":("G2","B3","D4","G4"), "G6":("G2","B3","E4","G4"),
    "Gmaj7":("G2","B3","D4","F#4"), "G/B":("B2","G3","D4","G4"),
    "A":("A2","A3","C#4","E4"), "A7":("A2","G3","C#4","E4"),
    "Asus":("A2","A3","D4","E4"), "A/C#":("C#3","A3","C#4","E4"),
    "Bm":("B2","F#3","D4","F#4"), "Bm7":("B2","A3","D4","F#4"),
    "Bm/A":("A2","F#3","D4","F#4"), "F#m":("F#2","A3","C#4","F#4"),
    "F#7":("F#2","A#3","C#4","E4"), "Em":("E3","G3","B3","E4"),
    "Em7":("E3","B3","D4","G4"), "C":("C3","G3","C4","E4"),
    "Cmaj7":("C3","G3","B3","E4"), "Am7":("A2","G3","C4","E4"),
    "B7":("B2","A3","D#4","F#4"),
}


@dataclass(frozen=True)
class Cue:
    key: str
    label: str
    meter: tuple
    palette: str
    chords: tuple
    phrases: tuple


def cue(key, label, meter, palette, chords, phrase):
    return Cue(key, label, meter, palette, tuple(chords.split()), tuple(q.strip() for q in phrase.split("|")))


# Durations after each note are in eighths. A dash is a written rest.
# The concert flute opens alone. The interval from A to E returns in the coda.
CUES = [
    cue("opening","庭院 · 独奏",(3,4),"solo","D6 Dmaj9 Gmaj7 Asus",
        "A4:2 E5:3 -:1 | D5:2 B4:2 F#4:1 -:1 | -:1 G4:1 B4:2 D5:2 | C#5:2 A4:2 -:2"),
    cue("sky","云上 · 木管二重奏",(4,4),"air","D6 Gmaj7 Bm7 A D/F# Em7 Asus D",
        "-:2 A4:2 D5:3 E5:1 | F#5:3 E5:1 B4:3 -:1 | D5:2 A4:2 F#4:2 -:2 | -:3 C#5:2 B4:1 A4:2 | "
        "F#4:2 A4:1 D5:3 E5:1 -:1 | G5:2 F#5:2 E5:3 -:1 | -:2 B4:2 C#5:3 A4:1 | D5:5 -:3"),
    cue("ocarina","时之门 · 英国管",(3,4),"threshold","Bm D/A Gmaj7 Asus",
        "-:1 F#4:2 B4:3 | A4:3 F#4:1 D4:2 | E4:2 G4:2 A4:2 | E4:3 -:3"),
    cue("split","三岔口 · 弦乐进入",(4,4),"fan","Bm7 D/A Gmaj7 A",
        "F#4:3 -:1 D5:3 -:1 | A4:4 F#4:2 -:2 | B4:2 D5:3 E5:1 G5:2 | E5:5 C#5:1 -:2"),
    cue("majora","少年时代 · 暮色",(3,4),"child","Bm Bm/A Gmaj7 F#7 Bm D/A Em F#7 Gmaj7 Em7 F#7 Bm",
        "B4:2 -:1 D5:1 C#5:2 | A4:3 F#4:1 -:2 | -:2 B4:1 D5:1 A4:2 | A#4:2 F#4:2 -:2 | "
        "D5:3 B4:2 F#4:1 | A4:3 -:3 | G4:2 B4:1 E5:2 -:1 | C#5:2 A#4:2 -:2 | "
        "B4:4 D5:1 -:1 | G4:2 E4:3 -:1 | A#4:3 C#5:1 F#4:2 | B4:4 -:2"),
    cue("wind","成年时代 · 海风",(6,8),"sea","G D/F# Em7 C G/B Am7 D G Em7 C D G",
        "-:1 B4:1 D5:1 G5:2 F#5:1 | E5:2 D5:1 A4:2 -:1 | B4:3 G4:1 A4:1 B4:1 | E5:4 -:2 | "
        "-:2 D5:1 B4:2 G4:1 | C5:2 E5:1 G5:2 -:1 | F#5:1 E5:1 D5:1 A4:2 -:1 | G4:4 -:2 | "
        "B4:2 E5:1 G5:2 F#5:1 | E5:3 C5:2 -:1 | A4:2 D5:1 F#5:2 E5:1 | D5:2 G4:2 -:2"),
    cue("past","败北 · 雨夜",(4,4),"dusk","Bm7 Gmaj7 Em F#7",
        "-:2 F#4:3 D4:2 -:1 | B3:2 D4:2 F#4:3 -:1 | G4:3 E4:2 B3:3 | C#4:2 A#3:3 -:3"),
    cue("dream","梦境与两枚果实",(4,4),"dream","Em7 Cmaj7 G D Em7 Am7 G/B Cmaj7 B7 Em",
        "B4:3 -:1 G4:1 A4:1 B4:2 | E5:4 D5:2 -:2 | B4:2 D5:1 A4:3 G4:2 | -:3 F#4:2 A4:2 -:1 | "
        "G4:2 B4:2 E5:3 D5:1 | C5:3 A4:1 E4:2 -:2 | -:2 D5:2 G4:3 -:1 | "
        "E5:3 D5:1 B4:2 G4:2 | F#4:2 A4:2 D#5:3 -:1 | E5:4 B4:2 -:2"),
    cue("worlds","壁画与裂缝",(4,4),"road","G6 D/F# Em7 A G/B Em7 Asus D",
        "-:2 D5:1 E5:1 B4:3 -:1 | A4:2 D5:3 F#5:1 E5:2 | G5:2 E5:2 B4:3 -:1 | -:2 C#5:2 A4:3 -:1 | "
        "B4:2 D5:1 G5:3 F#5:2 | E5:3 B4:2 G4:2 -:1 | A4:2 D5:2 C#5:2 A4:2 | D5:4 -:4"),
    cue("original","旧王国 · 两代公主",(3,4),"vigil","Bm Gmaj7 D/F# Em7 Asus D",
        "F#4:3 D4:1 B3:2 | G4:2 F#4:2 D4:1 -:1 | A4:4 -:2 | G4:2 E4:2 B3:2 | "
        "D4:2 E4:1 A4:2 -:1 | F#4:2 D4:2 -:2"),
    cue("distance","史书中的留白",(4,4),"mist","Dmaj9 Bm7 Gmaj7 Asus",
        "A4:4 -:4 | -:2 E5:3 D5:1 B4:2 | F#4:3 B4:2 -:3 | E5:4 -:4"),
    cue("war","远古的封印",(4,4),"war","Bm7 G D/A F#7",
        "B3:2 F#4:3 D4:2 -:1 | G4:3 D4:1 B3:2 -:2 | F#4:4 A4:2 -:2 | C#4:2 F#4:3 -:3"),
    cue("calamity","穿越时间",(3,4),"child","Bm Em7 Asus",
        "D5:2 B4:2 F#4:1 -:1 | G4:2 B4:2 E5:2 | D5:3 A4:1 -:2"),
    cue("breath","旷野 · 天光",(3,4),"open","D6 Gmaj7 Bm7 A",
        "-:1 A4:2 E5:3 | F#5:3 D5:1 B4:2 | A4:1 B4:2 F#4:2 -:1 | C#5:2 E5:2 -:2"),
    cue("tears","白龙",(4,4),"soar","D Gmaj7 Em7 D/A",
        "F#5:3 A5:2 E5:2 -:1 | D5:2 B4:2 G5:3 F#5:1 | E5:4 B4:2 G4:2 | A4:2 D5:4 -:2"),
    cue("elsewhere","远行的人",(3,4),"dance","G D/F# Em7 C Asus D",
        "G4:2 B4:1 E5:2 D5:1 | F#4:2 A4:2 -:2 | B4:2 G4:1 E4:3 | -:2 G4:1 C5:2 B4:1 | A4:3 E5:2 -:1 | D5:3 -:3"),
    cue("ending","重返庭院",(3,4),"coda","D6 Dmaj9 Gmaj7 D",
        "A4:2 E5:3 -:1 | D5:2 B4:2 F#4:1 -:1 | -:1 G4:1 B4:2 E5:2 | D5:3 -:3"),
]


@dataclass(frozen=True)
class Instrument:
    name: str
    program: int
    volume: int
    pan: int
    room: int


ENSEMBLE = {
    "flute":Instrument("Flute",73,100,59,47), "cor":Instrument("English horn",69,96,67,45),
    "clarinet":Instrument("Clarinet",71,87,72,43), "bassoon":Instrument("Bassoon",70,75,56,39),
    "strings":Instrument("Upper strings",49,83,43,51), "viola":Instrument("Viola",41,79,57,45),
    "cello":Instrument("Cello",42,84,74,46), "horn":Instrument("French horn",60,83,49,56),
    "pizz":Instrument("Pizzicato strings",45,67,66,41)
}
LEAD = {"threshold":"cor","child":"cor","dusk":"cor","vigil":"cor","war":"horn","dance":"clarinet"}
SPAN = {"fan":(53,57), "child":(41,40), "sea":(39,45), "dusk":(48,49), "dream":(35,38),
        "road":(45,43),"vigil":(39,43),"mist":(34,38),"war":(54,55),"open":(35,37),"soar":(50,54),"dance":(35,36)}


class Orchestra:
    def __init__(self):
        self.random = random.Random(2287)
        self.mid = mido.MidiFile(type=1,ticks_per_beat=TPQ)
        self.tracks = {"tempo":[]}
        self.channels = {}
        for channel,(k,instr) in enumerate(ENSEMBLE.items()):
            self.channels[k] = channel
            self.tracks[k] = []
            self.event(k,0,0,mido.MetaMessage("track_name",name=instr.name))
            self.event(k,0,1,mido.Message("program_change",channel=channel,program=instr.program))
            for cc,val in ((7,instr.volume),(10,instr.pan),(91,instr.room),(93,0),(11,100)):
                self.control(k,0,cc,val)

    def event(self, track, quarter, order, message):
        self.tracks[track].append((max(0,round(quarter*TPQ)),order,message))

    def control(self, k, at, control, value):
        self.event(k,at,3,mido.Message("control_change",channel=self.channels[k],
                                     control=control,value=max(0,min(127,round(value)))))

    def note(self, k, at, length, name, velocity, shaped=False):
        if not isinstance(name,int):
            name=pitch(name)
        at += self.random.uniform(0.002,0.015)
        vel=max(26,min(100,round(velocity+self.random.uniform(-2,2))))
        ch=self.channels[k]
        self.event(k,at,5,mido.Message("note_on",channel=ch,note=name,velocity=vel))
        self.event(k,at+length,2,mido.Message("note_off",channel=ch,note=name,velocity=35))
        if shaped:
            for pos,val in ((0,85),(.30,103),(.65,100),(.93,85)):
                self.control(k,at+length*pos,11,val)

    def bed(self,k,at,length,note,v):
        self.note(k,at,length,note,v)
        for pos,val in ((0,71),(.34,98),(.70,101),(.96,83)):
            self.control(k,at+length*pos,11,val)

    def accompaniment(self, style, j, total, q, beats, chord):
        root,tenor,mid,top=CHORDS[chord]
        tail=beats-.13
        if style=="solo":
            return
        if style=="coda":
            if j in (0,1):
                self.bed("cello",q+.11,tail*.90,root,34)
            elif j==2:
                self.bed("viola",q+.2,tail*.84,mid,33)
            elif j==total-1:
                self.bed("cello",q+.05,1.50,root,32)
            return
        if style in ("air","threshold"):
            if j%4!=3:
                self.bed("bassoon",q+.08,tail*.76,pitch(root)+12,42 if style=="air" else 39)
            if j%2==1:
                self.note("clarinet",q+beats*.50,beats*.36,mid,46,True)
            return
        high,low=SPAN[style]
        self.bed("cello",q+.04,tail,root,low)
        if style=="fan":
            if j>=1: self.bed("viola",q+.16,tail-.15,mid,high)
            if j>=2: self.bed("strings",q+.42,tail-.44,top,high+3)
        else:
            if style not in ("open","mist") or j%2==1:
                self.bed("viola",q+.10,tail-.10,tenor,high-2)
            if style not in ("child","dance","dusk") or j%2==0:
                self.bed("strings",q+.18,tail-.18,top,high)
        if style in ("sea","dance","road") and j%4!=3:
            # The open sea rocks in two dotted quarters; the court dance answers on light beats.
            points=(.03,1.53) if style=="sea" else (.52,2.03)
            for n,at in enumerate(points):
                self.note("pizz",q+at,.29,(tenor,mid)[n],48 if style=="sea" else 43)
        if style in ("child","dusk") and j%4 in (0,2):
            self.note("bassoon",q+beats*.60,beats*.26,pitch(root)+12,39,True)
        if style in ("soar","fan","sea","road") and j%4 in (1,3):
            self.note("horn",q+beats*.38,beats*.48,mid,43 if style!="soar" else 50,True)
        if style=="war" and j in (1,3):
            self.bed("bassoon",q+.08,tail*.78,pitch(root)+12,45)
        if style in ("dream","vigil","mist") and j%4==1:
            self.note("clarinet",q+beats*.52,beats*.34,mid,42,True)

    def cue(self,c,begin,seconds):
        num,den=c.meter
        beats=num*4/den
        quarters=beats*len(c.chords)
        self.event("tempo",begin,0,mido.MetaMessage("time_signature",numerator=num,denominator=den))
        self.event("tempo",begin,1,mido.MetaMessage("set_tempo",tempo=round(seconds/quarters*1e6)))
        # ASCII track labels keep the MIDI portable to older editors.
        self.event("tempo",begin,2,mido.MetaMessage("marker",text=c.key))
        if len(c.chords)!=len(c.phrases): raise ValueError("小节数不匹配："+c.key)
        for j,(chord,melody) in enumerate(zip(c.chords,c.phrases)):
            q=begin+j*beats
            self.accompaniment(c.palette,j,len(c.chords),q,beats,chord)
            pos=0
            for token in melody.split():
                name,n=token.split(":")
                count=int(n)/2
                if name!="-":
                    ins=LEAD.get(c.palette,"flute")
                    v=68 if c.palette in ("solo","open","sea") else 64
                    if c.palette in ("coda","mist"): v=58
                    if c.palette=="soar": v=73
                    offset=.12 if c.key=="opening" and j==0 and pos==0 else 0
                    length=count*(.90 if count>=1 else .85)-offset
                    self.note(ins,q+pos+offset,max(.15,length),name,v+(3 if pos==0 else 0),True)
                pos+=count
            if abs(pos-beats)>1e-8: raise ValueError(f"{c.key} 第 {j+1} 小节长度为 {pos}，期望 {beats}")
        return begin+quarters

    def save(self,path,end):
        for events in self.tracks.values():
            track=mido.MidiTrack()
            last=0
            for tick,_,msg in sorted(events,key=lambda x:(x[0],x[1])):
                track.append(msg.copy(time=tick-last)); last=tick
            track.append(mido.MetaMessage("end_of_track",time=max(0,round(end*TPQ)-last)))
            self.mid.tracks.append(track)
        self.mid.save(path)


def write_score(timing, dst):
    starts={s["key"]:s["start"] for s in timing["scenes"]}
    events=Orchestra()
    q=0
    for i,c in enumerate(CUES):
        stop=starts[CUES[i+1].key] if i+1<len(CUES) else timing["duration"]
        q=events.cue(c,q,stop-starts[c.key])
    events.save(dst,q)
    if abs(mido.MidiFile(dst).length-timing["duration"])>.006:
        raise RuntimeError("乐谱时长与视频章节不符")


def ffmpeg(*args):
    return subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),"-hide_banner","-nostdin","-y",*map(str,args)],
                          capture_output=True,text=True,encoding="utf8",errors="replace",check=True)


def measure(wav):
    result=ffmpeg("-i",wav,"-af","loudnorm=I=-18:TP=-1.5:LRA=10:print_format=json","-f","null","-")
    info=json.loads(result.stderr[result.stderr.rfind("{"):result.stderr.rfind("}")+1])
    return float(info["input_i"]),float(info["input_tp"])


def read_pcm(path):
    with wave.open(str(path),"rb") as src:
        if src.getsampwidth()!=2: raise ValueError("输入音频应为 16 位 PCM")
        frames=src.readframes(src.getnframes())
        pcm=np.frombuffer(frames,"<i2").reshape(-1,src.getnchannels()).astype(np.float32)/32768
        return src.getframerate(),pcm


def write_pcm(path,sr,array):
    with wave.open(str(path),"wb") as out:
        out.setparams((array.shape[1],2,sr,0,"NONE","not compressed"))
        for off in range(0,len(array),sr*4):
            block=array[off:off+sr*4]
            out.writeframes(np.rint(np.clip(block,-.999,.999)*32767).astype("<i2").tobytes())


def master(wav,level,peak_cap,sr,music):
    write_pcm(wav,sr,music)
    current,truepeak=measure(wav)
    gain=min(level-current,peak_cap-truepeak)
    music*=10**(gain/20)
    write_pcm(wav,sr,music)
    return music


def mix(voice_file,rendered,dest,seconds):
    if voice_file.suffix.lower()!=".wav":
        decoded=dest/"voice-for-mix.wav"
        ffmpeg("-v","error","-i",voice_file,"-t",f"{seconds:.9f}","-ar","44100","-ac","1",
               "-c:a","pcm_s16le",decoded)
        voice_file=decoded
    sr,voice=read_pcm(voice_file)
    if voice.shape[1]!=1: raise ValueError("旁白应使用单声道干声")
    if abs(len(voice)/sr-seconds)>.05: raise ValueError("干声和章节时长不一致")
    shaped=dest/"orchestra-eq.wav"
    ffmpeg("-loglevel","error","-i",rendered,"-t",f"{seconds:.9f}","-af",
           "highpass=f=42,equalizer=f=2200:t=q:w=1.15:g=-1.5,lowpass=f=14800",
           "-ar",str(sr),"-ac","2","-c:a","pcm_s16le",shaped)
    _,music=read_pcm(shaped)
    if abs(len(music)-len(voice))>sr*.05: raise ValueError("合成乐谱长度不足")
    music=np.pad(music,((0,max(0,len(voice)-len(music))),(0,0)))[:len(voice)]
    n=round(sr*.7)
    music[-n:]*=np.linspace(1,0,n,dtype=np.float32)[:,None]
    master(dest/"music.wav",-18,-1.8,sr,music)

    # Smooth gain across syllables. Short consonants keep their space without pumping the strings.
    hop=round(.025*sr)
    mono=voice[:,0]
    blocks=np.pad(mono,(0,(-len(mono))%hop)).reshape(-1,hop)
    rms=np.sqrt(np.mean(blocks*blocks,axis=1))
    wanted=np.clip((20*np.log10(np.maximum(rms,1e-7))+51)/21,0,1)
    ahead=np.maximum(wanted,np.r_[wanted[1:],0])
    state=0
    for i,val in enumerate(ahead):
        smooth=.36 if val>state else .093
        state+=smooth*(val-state)
        wanted[i]=state
    duck=np.interp(np.arange(len(voice)),np.arange(len(wanted))*hop,wanted).astype(np.float32)
    # Mids are already balanced in the score. This brings the ensemble forward between sentences.
    db=-3.3-7.8*duck
    mix=voice*1.13 + music*np.power(10.,db/20)[:,None]
    # Protect headroom before measuring true peak; preserve the relative instrumental dynamics.
    mix*=min(1.,.94/float(np.max(np.abs(mix))))
    master(dest/"mix.wav",-15.2,-1.1,sr,mix)
    print("Standalone score and film mix (LUFS, dBTP):",measure(dest/"music.wav"),measure(dest/"mix.wav"))


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--timing",type=Path,default=ROOT/"timing.json")
    p.add_argument("--voice",type=Path,default=ROOT/"voice.wav")
    p.add_argument("--out",type=Path,default=ROOT)
    p.add_argument("--synth",default=shutil.which("fluidsynth") or "fluidsynth")
    p.add_argument("--soundfont",type=Path,default=ROOT/"GeneralUser-GS.sf2")
    a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    timing=json.loads(a.timing.read_text(encoding="utf8"))
    midi=a.out/"courtyard.mid"
    write_score(timing,midi)
    raw=a.out/"orchestra.wav"
    subprocess.run([str(a.synth),"-ni","-q","-r","44100","-g","0.64","-C","0","-R","1",
                    "-o","synth.reverb.room-size=0.55","-o","synth.reverb.level=0.55",
                    "-o","synth.reverb.damp=0.48","-F",str(raw),"-T","wav","-O","s16",
                    str(a.soundfont),str(midi)],check=True)
    mix(a.voice,raw,a.out,timing["duration"])


if __name__=="__main__":
    main()
