"""Local Thai speech worker invoked by voice.py in the verified OmniVoice interpreter."""
from __future__ import annotations

import json
import math
import os
from pathlib import Path
import subprocess as sp
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import omni_runtime as rt
from voice import require, load_plan, recipe, CLEAR

os.environ.update(rt.OFFLINE)
import numpy as np
from scipy import signal
import soundfile as sf

RATE = 48000
MS = RATE//1000
BLOCK = 10*MS
OUTPUTS = ("narration.wav", "narration.srt", "timeline.json")


def clear_filter():
    """One dry five-band treatment for a private Sea-Clear-B take. No pitch shifting."""
    def bell(hz, db, q):
        w, gain = 2*np.pi*hz/RATE, 10**(db/40)
        a, c = np.sin(w)/(2*q), -2*np.cos(w)
        return np.array([1+a*gain,c,1-a*gain,1+a/gain,c,1-a/gain])/(1+a/gain)
    def shelf(hz, db):
        w, gain = 2*np.pi*hz/RATE, 10**(db/40)
        c, u, v, z = np.cos(w), gain+1, gain-1, (2*gain)**.5*np.sin(w)
        return np.array([gain*(u+v*c+z), -2*gain*(v+u*c), gain*(u+v*c-z),
                         u-v*c+z, 2*(v-u*c), u-v*c-z])/(u-v*c+z)
    return np.array([*signal.butter(2,75,"highpass",fs=RATE,output="sos"),
                     bell(229,-3.6,.97),bell(490,-1.4,.88),bell(3100,.35,1),shelf(5600,1.9)])


def speech(samples, sr, mode="normal", clear=False):
    """Keep a protective edge around speech. Leave pauses inside sentences intact."""
    a=np.asarray(samples,dtype="float64").reshape(-1)
    require(8000<=sr<=192000 and sr*.15<=len(a)<=sr*60 and np.isfinite(a).all(),
            "Invalid audio. Use 0.15–60 seconds for a scene.")
    if sr!=RATE:
        a=signal.resample_poly(a,RATE,sr)
    filters=clear_filter() if clear else signal.butter(2,73,"highpass",fs=RATE,output="sos")
    a=signal.sosfilt(filters,a)
    frames=np.pad(a,(0, (-len(a))%BLOCK)).reshape(-1,BLOCK)
    rms=np.sqrt(np.mean(frames**2,axis=1))
    active=np.flatnonzero(rms>=max(.00031,float(rms.max())*.009))
    require(len(active)>=5, "Silent or unusable take. Check the recording or choose another take.")
    first,last=active[0]*BLOCK, min(len(a),(active[-1]+1)*BLOCK)
    lo,hi=max(0,first-50*MS),min(len(a),last+50*MS)
    a=a[lo:hi]
    if not clear:
        # Match different Workshop 1 speakers while preserving quieter delivery.
        target={"whisper":.103,"sad":.110,"urgent":.148,"fear":.136,"calm":.121}.get(mode,.125)
        audible=rms[rms>=rms.max()*.1]
        a*=target/np.sqrt(np.mean(audible**2))
        a=.92*np.tanh(a*1.09)
    fade=np.linspace(0,1,6*MS)
    a[:len(fade)]*=fade
    a[-len(fade):]*=fade[::-1]
    return a,int(first-lo),int(last-lo)


class Takes:
    def __init__(self, cfg, steps):
        self.cfg=cfg
        self.steps=steps
        self.model=None
        self.prompts={}

    def source(self, row):
        if "file" in row:
            return row["file"]
        src, text, args, seed, key=recipe(row,self.steps)
        cache=rt.home()/"takes"
        cache.mkdir(mode=0o700,parents=True,exist_ok=True)
        wav, check=cache/(key+".wav"),cache/(key+".sha256")
        if wav.is_file() and check.is_file() and rt.digest(wav)==rt.read(check).strip():
            print(row["id"],row["voice"],"· ใช้เสียงเดิม",flush=True)
            return wav
        import torch
        from omnivoice import OmniVoice
        if self.model is None:
            folder=Path(self.cfg["model"])
            require(rt.valid_model(folder), "OmniVoice weights differ. Run install.py --check.")
            torch.set_num_threads(min(4,os.cpu_count() or 1))
            torch.set_num_interop_threads(1)
            self.model=OmniVoice.from_pretrained(str(folder),local_files_only=True,device_map="cpu",
                                                  dtype=torch.float32,use_safetensors=True,load_asr=False)
        with torch.inference_mode():
            if src not in self.prompts:
                ref,sr=sf.read(src,dtype="float32")
                self.prompts[src]=self.model.create_voice_clone_prompt(
                    ref_audio=(torch.from_numpy(ref),sr),ref_text=text)
            torch.manual_seed(seed)
            np.random.seed(seed)
            print(row["id"],row["voice"],"· OmniVoice ·",row["take"],flush=True)
            generated,=self.model.generate(voice_clone_prompt=self.prompts[src],**args)
        rate=self.model.sampling_rate
        require(np.isfinite(generated).all(),"Invalid sample. Try another take.")
        with tempfile.TemporaryDirectory(dir=cache) as tmp:
            draft=Path(tmp)/"take.wav"
            stamp=Path(tmp)/"take.sha256"
            sf.write(draft,generated,rate,subtype="PCM_24")
            stamp.write_text(rt.digest(draft),encoding="ascii")
            draft.replace(wav)
            stamp.replace(check)
        return wav


def srt_time(seconds):
    ms=round(seconds*1000)
    return f"{ms//3600000:02d}:{ms//60000%60:02d}:{ms//1000%60:02d},{ms%1000:03d}"


def master(ffmpeg, src, dest):
    """Measure EBU loudness. A single linear gain leaves dynamics and sample timing intact."""
    command=[ffmpeg,"-hide_banner","-nostdin","-n","-i",str(src)]
    probe=sp.run([*command,"-af","loudnorm=I=-16:TP=-1.8:LRA=11:print_format=json","-f","null","-"],
                 capture_output=True,check=True)
    report=probe.stderr.decode("utf8",errors="replace")
    metrics=json.loads(report[report.rindex("{"):report.rindex("}")+1])
    loudness, peak=float(metrics["input_i"]),float(metrics["input_tp"])
    require(math.isfinite(peak),"Cannot measure narration peak")
    # Single very short previews may be below the minimum EBU integration length.
    gain=min(-16-loudness,-1.8-peak) if math.isfinite(loudness) else -3.-peak
    sp.run([*command,"-loglevel","error","-af",f"volume={gain:.5f}dB","-c:a","pcm_s24le",str(dest)],
           check=True)
    return round(gain,4)


def assemble(plan, takes, folder, ffmpeg):
    raw=folder/"speech.wav"
    final=folder/"narration.wav"
    clock=previous_end=0
    scenes=[]
    captions=[]
    with sf.SoundFile(raw,mode="w",samplerate=RATE,channels=1,subtype="FLOAT") as track:
        for i,row in enumerate(plan["scenes"]):
            ident=row["id"]
            source=takes.source(row)
            try:
                with sf.SoundFile(source) as f:
                    require(f.channels==1 and .15<=f.frames/f.samplerate<=60,
                            "Expected mono WAV/FLAC of 0.15–60 seconds")
                    data,first,last=speech(f.read(),f.samplerate,row.get("mood","normal"),row.get("voice")==CLEAR)
            except (ValueError,RuntimeError) as exc:
                raise ValueError(f"{ident}: {exc}") from exc
            slot=row.get("slotSeconds")
            start=clock
            relative_to=start if slot is not None else previous_end
            gap=max(0,row["pauseBeforeMs"]*MS-(clock-relative_to)-first)
            padding=0
            if slot is not None:
                # Time starts at the exact video cut. Never carry the previous slot's silent tail forward.
                padding=round(slot*RATE)-gap-len(data)
                reserve=plan.get("tailMs",0)*MS if i+1==len(plan["scenes"]) else 0
                extra=max(-padding, reserve-(padding+len(data)-last))
                require(extra<=0, f"{ident}: voice exceeds {slot:g}s slot by {math.ceil(extra/MS)} ms. "
                                  "Shorten the text or adjust duration/pauseBeforeMs. No words were cut.")
            require(clock+gap+len(data)+padding<=3600*RATE,"Split the plan into clips shorter than 1 hour")
            track.write(np.zeros(gap))
            track.write(data)
            clock+=gap
            cap=dict(start=(clock+first)/RATE,end=(clock+last)/RATE,text=row["caption"])
            captions.append(f"{i+1}\n{srt_time(cap['start'])} --> {srt_time(cap['end'])}\n{cap['text']}")
            effective=round((clock+first-relative_to)/MS,3)
            previous_end=clock+last
            clock+=len(data)
            while padding:
                n=min(10*RATE,padding)
                track.write(np.zeros(n))
                clock+=n
                padding-=n
            scenes.append(dict(id=ident,start=start/RATE,end=clock/RATE,voiceStart=cap["start"],captions=[cap],
                               voice=row.get("voice","recording"),take=row.get("take","file"),
                               effectivePauseMs=effective))
            if slot is not None:
                scenes[-1]["slotSeconds"]=slot
        required=clock if slot is not None else clock+max(0,plan.get("tailMs",330)*MS-(clock-previous_end))
        target=round(plan["seconds"]*RATE) if "seconds" in plan else required
        if slot is not None:
            require(target==clock, f"Final slot ends at {clock/RATE:.5f}s. Match seconds or change slotSeconds.")
        require(target>=required, f"Speech and pauses need {required/RATE:.3f}s. Shorten the script. No audio cut.")
        require(target<=3600*RATE,"Split the plan into clips shorter than 1 hour")
        while clock<target:
            n=min(RATE*10,target-clock)
            track.write(np.zeros(n))
            clock+=n
        scenes[-1]["end"]=clock/RATE
    gain=master(ffmpeg,raw,final)
    with sf.SoundFile(final) as f:
        require(f.frames==clock and f.channels==1 and f.samplerate==RATE, "Unexpected final WAV format")
    timeline=dict(duration=clock/RATE,voice_sha256=rt.digest(final),scenes=scenes,gainDb=gain)
    (folder/"timeline.json").write_text(json.dumps(timeline,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
    (folder/"narration.srt").write_text("\n\n".join(captions)+"\n",encoding="utf-8-sig")
    return timeline["duration"]


def render(path, output):
    rt.verify_bank()
    plan=load_plan(path)
    cfg=rt.read_config()
    require(not output.is_relative_to(rt.SKILL), "Choose a project outside the installed skill")
    require(not output.exists(),"Choose a new --out directory. Previous narration is preserved.")
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        staging=Path(tmp)
        result=staging/"result"
        result.mkdir()
        seconds=assemble(plan,Takes(cfg,plan.get("steps",18)),staging,cfg["ffmpeg"])
        for name in OUTPUTS:
            (staging/name).rename(result/name)
        result.rename(output)
    print(f"เสียงบรรยาย {seconds:.3f} วินาที ·",(output/"narration.wav").as_uri())


if __name__=="__main__":
    try:
        render(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
    except (OSError, ValueError, KeyError, RuntimeError, sp.SubprocessError) as exc:
        sys.exit(f"Workshop 2 narration: {exc}")
