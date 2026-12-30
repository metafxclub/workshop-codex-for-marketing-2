"""Choose a Workshop 1 reference or a private WAV, then create a Thai voice timeline in Workshop 2."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess as sp
import sys
import tempfile

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import omni_runtime as rt

BANK = rt.read_json(rt.BANK/"voices.json")
VARIANTS = rt.read_json(rt.BANK/"variants.json")
MOODS = {"normal":1., "calm":.94, "whisper":.93, "fear":1.045,
         "urgent":1.085, "sad":.92, "laugh":1.025, "horror":.94}
CLEAR = "sea-clear-b"
DEFAULT_SEED = 6701


def require(condition, message):
    if not condition:
        raise ValueError(message)


def token(value):
    return isinstance(value, str) and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,62}", value)


def validate_text(value, label):
    require(isinstance(value, str) and value.strip() and len(value) <= 1000, f"Missing or invalid {label}")
    return value.strip()


def number(value, label, lo, hi, integer=False):
    require(type(value) in ((int,) if integer else (int,float)) and math.isfinite(value) and lo<=value<=hi,
            f"{label} must be in [{lo}, {hi}]")
    return value


def private_dir(key):
    require(token(key) and key.lower()==key and key not in BANK and
            not re.fullmatch("con|prn|aux|nul|com[1-9]|lpt[1-9]",key),
            "Use a distinct lower-case ID for the private recording")
    folder = rt.home()/"private-voices"/key
    require(folder.resolve().is_relative_to(rt.home()) and not folder.is_symlink(), "Unsafe private voice folder")
    return folder


def discover():
    """Look only in known local archive folders. Never copy on install."""
    roots = [Path.home(), Path.cwd(), Path.cwd().parent]
    if (rt.home()/"runtime.json").is_file():
        source = rt.read_config().get("source")
        if source:
            roots.insert(0, Path(source).parent)
    for parent in roots:
        folder = parent/"deep-sea-series"/"voice-reference"/"OmniVoice-EP43-B"/"clarity-test"
        wav, settings = folder/"reference-lossless.wav", folder/"B.json"
        if not (wav.is_file() and settings.is_file()):
            continue
        data = rt.read_json(settings)
        require(data["referenceSha256"] == rt.digest(wav), "B.json differs from reference-lossless.wav")
        return wav, data["referenceTranscript"]
    raise ValueError("Local reference not found. Provide --wav and --text or --text-file")


def save_private(key, wav, transcript):
    folder = private_dir(key)
    transcript = validate_text(transcript, "reference transcript")
    require(wav and wav.suffix.lower() == ".wav" and wav.is_file() and 44 < wav.stat().st_size <= 24*1024**2,
            "Choose a WAV recording up to 24 MB")
    with wav.open("rb") as f:
        magic = f.read(12)
    require(magic[:4]==b"RIFF" and magic[8:]==b"WAVE", "Expected a PCM WAV recording")
    cfg = rt.read_config()
    check = ("import sys,numpy as np,soundfile as sf;"
             "a,sr=sf.read(sys.argv[1],dtype='float32',stop=60*192000);"
             "assert a.ndim==1 and 8000<=sr<=96000 and 2<=len(a)/sr<=30;"
             "assert np.isfinite(a).all() and np.max(np.abs(a))>.001")
    result = sp.run([cfg["voice_python"], "-I", "-B", "-c", check, str(wav.resolve())],
                    env={**os.environ, **rt.OFFLINE}, capture_output=True)
    require(not result.returncode, "Use one clear mono speaker, 2–30 seconds at 8–96 kHz")
    meta = dict(text=transcript, sha256=rt.digest(wav))
    if folder.exists():
        require(rt.read_json(folder/"voice.json")==meta and rt.digest(folder/"reference.wav")==meta["sha256"],
                "This ID is already in use. Choose another ID to keep the previous recording.")
        return
    folder.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder.parent) as tmp:
        staged = Path(tmp)/key
        staged.mkdir(mode=0o700)
        shutil.copyfile(wav, staged/"reference.wav")
        require(rt.digest(staged/"reference.wav")==meta["sha256"], "Reference changed during import")
        (staged/"voice.json").write_text(json.dumps(meta,ensure_ascii=False)+"\n", encoding="utf8")
        staged.rename(folder)


def select(key, mood="normal", variant=None):
    require(token(key), "Choose a voice ID. Try voice.py list")
    require(isinstance(mood,str) and mood in MOODS, "Choose a mood from "+", ".join(MOODS))
    if key not in BANK:
        folder = private_dir(key)
        src = folder/"reference.wav"
        require(src.is_file(), f"Voice {key} is not installed. Import the authorized WAV or choose another ID.")
        meta = rt.read_json(folder/"voice.json")
        require(not variant and rt.digest(src) == meta["sha256"], "Private reference missing or changed")
        return src, meta["text"], "", 1.
    spec = BANK[key]
    ref = spec["tracks"].get(mood, spec["tracks"]["normal"])
    if variant is not None:
        ref = next((v for v in VARIANTS if v["voice"]==key and v["file"]==variant),None)
        require(ref, f"Unknown variant for {key}. See voice.py sample {key}")
    elif mood == "laugh":
        ref = next((v for v in VARIANTS if v["voice"]==key and v["role"]=="laugh"),ref)
    direction = spec["direction"]
    if mood=="whisper" and "whisper" not in direction:
        direction = (direction+", whisper").strip(", ")
    return rt.BANK/ref["file"], ref["text"], direction, min(1.19, max(.8, MOODS[mood]*spec["speed"]))


def list_voices():
    print("OmniVoice ·", (rt.BANK/"OmniVoice-Reel.mp3").as_uri())
    for key, item in sorted(BANK.items()):
        print(key, item["name"], "·", item["label"], "·", ", ".join(item["tracks"]))
    for path in sorted((rt.home()/"private-voices").glob("*/voice.json")):
        print(path.parent.name, "· เสียงส่วนตัว เก็บในเครื่องนี้")
    print("ฟังตัวอย่างด้วย python scripts/voice.py sample f02")


def sample(key):
    src, _, _, _ = select(key)
    if key not in BANK:
        print(key, "·", src.as_uri())
        return
    item = BANK[key]
    print(item["name"], "·", item["label"])
    preview = rt.BANK/f"{key}-voice.mp3"
    if preview.is_file():
        print("ตัวอย่าง ·", preview.as_uri())
    for mood, ref in item["tracks"].items():
        print(mood, "·", (rt.BANK/ref["file"]).as_uri())
    for variant in VARIANTS:
        if variant["voice"] == key:
            print("variant", variant["file"], "·", (rt.BANK/variant["file"]).as_uri())


def load_plan(path):
    plan = rt.read_json(path)
    require(isinstance(plan, dict) and isinstance(plan.get("scenes"),list)
            and 1<=len(plan["scenes"])<=500, "Expected 1–500 scenes")
    require(not (plan.keys()-{"voice","scenes","steps","tailMs","seconds"}), "Unknown voice plan field")
    number(plan.get("tailMs",330), "tailMs", 0,10000,True)
    if "seconds" in plan:
        number(plan["seconds"], "seconds", .5, 3600)
    number(plan.get("steps",18), "steps", 4,64,True)
    seen=set()
    for i, row in enumerate(plan["scenes"]):
        require(isinstance(row,dict) and token(row.get("id")), f"Use an alphanumeric scene id at line {i+1}")
        ident=row["id"]
        require(ident.lower() not in seen, f"Duplicate scene {ident}")
        seen.add(ident.lower())
        allowed={"voice","caption","inferenceText","id","pauseBeforeMs","duration","speed","mood",
                 "seed","take","variant","file","slotSeconds"}
        require(not (row.keys()-allowed), f"Unknown field(s) in {ident}: {sorted(row.keys()-allowed)}")
        row["caption"]=validate_text(row.get("caption"),ident+" caption")
        row["pauseBeforeMs"]=number(row.get("pauseBeforeMs", 120 if i==0 else 280),
                                    ident+" pauseBeforeMs",0,10000,True)
        if "slotSeconds" in row:
            number(row["slotSeconds"],ident+" slotSeconds",.2,600)
        if "file" in row:
            require(set(row)<= {"id","file","caption","pauseBeforeMs","slotSeconds"}, f"Do not mix a recording and synthesis in {ident}")
            require(isinstance(row["file"],str) and not Path(row["file"]).is_absolute(),
                    f"{ident}: use a recording relative to the plan")
            f=(path.parent/row["file"]).resolve()
            require(f.is_relative_to(path.parent.resolve()) and f.suffix.lower() in {".wav",".flac"}
                    and f.is_file(), f"{ident}: missing project WAV or FLAC")
            row["file"]=f
            continue
        row["voice"]=row.get("voice",plan.get("voice"))
        row["mood"]=row.get("mood","normal")
        row["take"]=row.get("take","A")
        require(token(row["take"]), f"Invalid take in {ident}")
        select(row["voice"],row["mood"],row.get("variant"))
        row["inferenceText"]=validate_text(row.get("inferenceText",row["caption"]),ident+" inferenceText")
        if "duration" in row:
            number(row["duration"], ident+" duration",.4,30)
            require("speed" not in row, f"Choose speed or duration in {ident}")
        if "speed" in row:
            number(row["speed"], ident+" speed",.7,1.35)
        if "seed" in row:
            number(row["seed"], ident+" seed",0,2**32-1,True)
        if row["voice"]==CLEAR:
            require(row["mood"] == "normal" and "speed" not in row and plan.get("steps",16)==16,
                    "sea-clear-b uses natural delivery and 16 steps. Adjust duration and pauseBeforeMs.")
    slots = [row["slotSeconds"] for row in plan["scenes"] if "slotSeconds" in row]
    require(sum(slots)<=3600, "Split the plan into clips shorter than 1 hour")
    if len(slots)==len(plan["scenes"]) and "seconds" in plan:
        require(sum(round(n*48000) for n in slots)==round(plan["seconds"]*48000),
                "The total of slotSeconds must match seconds")
    return plan


def recipe(row, steps=18):
    key = row["voice"]
    src, text, direction, speed = select(key,row["mood"],row.get("variant"))
    clear = key==CLEAR
    seed = row.get("seed",43046 if clear else DEFAULT_SEED)
    if row["take"]!="A" and "seed" not in row:
        seed = (seed+int(hashlib.sha256(row["take"].encode()).hexdigest()[:8],16)) % 2**32
    args = dict(language="th",text=row["inferenceText"], num_step=16 if clear else steps,
                denoise=True,normalize_text=False,pad_duration=.03,fade_duration=.015)
    if not clear:
        if direction:
            args["instruct"]=direction
        if "duration" not in row:
            args["speed"]=row.get("speed",speed)
        args["guidance_scale"]=2.2
        if row["mood"] in ("laugh","sad"):
            args["text"]=("[laughter] " if row["mood"]=="laugh" else "[sigh] ")+args["text"]
    if "duration" in row:
        args["duration"]=float(row["duration"])
    signature=[rt.REV,"workshop-2-v1",rt.digest(src),text,args,seed,row["take"]]
    cache=hashlib.sha256(json.dumps(signature,sort_keys=True).encode()).hexdigest()
    return src,text,args,seed,cache


def main():
    p=argparse.ArgumentParser(description=__doc__)
    actions=p.add_subparsers(dest="action",required=True)
    actions.add_parser("list",help="Show voice IDs and available reference moods")
    actions.add_parser("sample",help="List local audition files").add_argument("voice")
    imp=actions.add_parser("import",help="Import your own authorized WAV and exact transcript locally")
    imp.add_argument("voice")
    imp.add_argument("--wav",type=Path)
    group=imp.add_mutually_exclusive_group(required=True)
    group.add_argument("--text")
    group.add_argument("--text-file",type=Path)
    group.add_argument("--discover",action="store_true",help="Import a local Sea-Clear-B archive")
    actions.add_parser("check",help="Validate a plan without synthesis").add_argument("plan",type=Path)
    render=actions.add_parser("render",help="Create narration.wav, timeline.json and narration.srt locally")
    render.add_argument("plan",type=Path)
    render.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    rt.verify_bank()
    if a.action=="list":
        list_voices()
    elif a.action=="sample":
        sample(a.voice)
    elif a.action=="import":
        if a.discover:
            require(a.voice==CLEAR and not a.wav, "Use import sea-clear-b --discover")
            wav, transcript=discover()
        else:
            wav, transcript=a.wav, rt.read(a.text_file) if a.text_file else a.text
        save_private(a.voice,wav,transcript)
        print("บันทึกเสียงส่วนตัวในเครื่องแล้ว ·", a.voice)
    else:
        path=a.plan.resolve()
        plan=load_plan(path)
        print("เสียงที่เลือก ·",", ".join(dict.fromkeys(r.get("voice","ไฟล์เสียง") for r in plan["scenes"])),
              "·",len(plan["scenes"]),"ช่วง",flush=True)
        if a.action=="render":
            cfg=rt.read_config()
            env={**os.environ,**rt.OFFLINE}
            env["PATH"]=os.pathsep.join([str(Path(cfg["ffmpeg"]).parent),env.get("PATH","")])
            cmd=[cfg["voice_python"],"-I","-B","-X","utf8",str(rt.HERE/"omni_speak.py"),str(path),str(a.out.resolve())]
            status=sp.run(cmd,env=env)
            if status.returncode:
                sys.exit(status.returncode)


if __name__=="__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, sp.SubprocessError) as exc:
        sys.exit(f"Workshop 2 voice: {exc}")
