"""Workshop 2 installer, adapted from MetaFxClub Workshop 1. No changes to Workshop 1."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess as sp
import sys
import tempfile
import time

if sys.version_info < (3, 10):
    sys.exit("Please run with Python 3.11 or 3.12.")
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent
NAME = "workshop-codex-for-marketing-2"
MARKET = "metafxclub-workshop-2"
SELECTOR = NAME+"@"+MARKET
PLUGIN = ROOT/"plugins"/NAME
SKILL = PLUGIN/"skills"/"workshop-2"
MARKER = ".installed-by-workshop-2"
sys.path.insert(0, str(SKILL/"scripts"))
import omni_runtime as rt


def verify_source():
    market = rt.read_json(ROOT/".agents/plugins/marketplace.json")
    items = market["plugins"]
    if market["name"] != MARKET or len(items) != 1 or items[0]["name"] != NAME:
        raise ValueError("Expected only Workshop 2 in this marketplace")
    src = items[0]["source"]
    if src.get("source") != "local" or (ROOT/src["path"]).resolve() != PLUGIN:
        raise ValueError("Workshop 2 must use its bundled local plugin")
    info = rt.read_json(PLUGIN/".codex-plugin/plugin.json")
    if info["name"] != NAME or not info["version"]:
        raise ValueError("Unexpected Workshop 2 manifest")
    for rel in ("SKILL.md", "scripts/workshop.py", "scripts/voice.py",
                "assets/gallery/board.jpg", "assets/gallery/menu.html"):
        if not (SKILL/rel).is_file():
            raise ValueError(f"Missing {rel}. Use a complete Workshop 2 checkout.")
    manifest = rt.read_json(SKILL / "assets/samples/quality.json")
    if len(manifest) != 8 or [item["style"] for item in manifest]!=list("ABCDEFGH"):
        raise ValueError("Sample manifest incomplete. Please download the whole release.")
    for item in manifest:
        movie=SKILL/"assets"/"samples"/(item["style"]+".mp4")
        if not movie.is_file() or rt.digest(movie)!=item["sha256"]:
            raise ValueError(f"Missing or incomplete video {movie.name}. Please download a complete release.")
    for key in "ABCDEFGH":
        for rel in (f"recipes/{key}.md",f"recipes/{key}.json",f"assets/gallery/{key}.jpg",f"assets/samples/{key}.srt",f"assets/samples/{key}.mp4"):
            target=SKILL/rel
            if not target.is_file() or not target.stat().st_size:
                raise ValueError(f"Missing or empty file: {rel}. Download the complete ZIP.")
            with target.open("rb") as stream:
                header=stream.read(12)
            if target.suffix==".mp4" and (header[4:8]!=b"ftyp" or target.stat().st_size<100000):
                raise ValueError(f"Missing MP4 or LFS placeholder: {rel}")
            if target.suffix==".jpg" and not header.startswith(b"\xff\xd8"):
                raise ValueError(f"Invalid image: {rel}")
    for script in ("visual_checks","production_plan","brand","movie","map_history","viral","football","finance","film","mix","sea_picture","omni_speak","orbit","catalog","native","ab_personal","_ab_video","football_personal","map_personal","gallery_server","fetch_ce"):
        if not (SKILL/"scripts"/(script+".py")).is_file():raise ValueError(f"Missing renderer: {script}")
    if any(f.is_symlink() for f in PLUGIN.rglob("*")):
        raise ValueError("Workshop 2 source contains a symbolic link")
    return info["version"]


def contents(folder):
    files = {}
    for f in folder.rglob("*"):
        if f.is_symlink():
            raise ValueError(f"Unexpected symbolic link in skill: {f.name}")
        if f.is_file() and f.name != MARKER and "__pycache__" not in f.parts and f.suffix != ".pyc":
            files[f.relative_to(folder)] = rt.digest(f)
    return files


def backup(target):
    dest = rt.home()/"backups"/f"workshop-2-{time.time_ns()}"
    if dest.is_relative_to(target):
        raise ValueError("Choose a runtime outside the installed skill")
    dest.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    shutil.copytree(target, dest, symlinks=True)
    print("Saved previous Workshop 2 at", dest, flush=True)


def copy_skill(folder):
    folder = Path(folder).expanduser().resolve()
    target = folder/"workshop-2"
    marker = target/MARKER
    if target.is_relative_to(SKILL) or ROOT.is_relative_to(target) or rt.home().is_relative_to(target):
        raise ValueError("Use a separate parent folder for the installed skill")
    if target.is_symlink() or (target.exists() and
            (marker.is_symlink() or not marker.is_file() or rt.read(marker) != SELECTOR)):
        raise ValueError(f"Destination belongs to someone else. Kept files at {target}")
    files = contents(SKILL)
    if target.exists() and contents(target) == files:
        return target
    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder, prefix=".install-") as temp:
        new = Path(temp)/"new"
        old = Path(temp)/"old"
        shutil.copytree(SKILL, new, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        if contents(new) != files:
            raise ValueError("Incomplete skill copy. Existing files unchanged.")
        (new/MARKER).write_text(SELECTOR, encoding="utf-8")
        if target.exists():
            backup(target)
            target.rename(old)
        try:
            new.rename(target)
        except OSError:
            if old.exists():
                old.rename(target)
            raise
    return target


def codex_cli():
    exe = shutil.which("codex")
    if not exe and os.name == "nt" and os.getenv("LOCALAPPDATA"):
        desktop = Path(os.environ["LOCALAPPDATA"])/"Programs/OpenAI/Codex/bin/codex.exe"
        if desktop.is_file():
            exe = str(desktop)
    if exe and sp.run([exe, "plugin", "add", "--help"], capture_output=True).returncode == 0:
        return exe
    return None


def native(cli, version, previous=None):
    def command(*args):
        return json.loads(sp.check_output([cli, "plugin", *map(str,args), "--json"], encoding="utf8"))
    if os.getenv("CODEX_HOME"):
        Path(os.environ["CODEX_HOME"]).expanduser().mkdir(parents=True, exist_ok=True)
    if previous and previous.get("mode") == "plugin":
        current = Path(previous["skill"])
        if current.is_dir() and current.name == "workshop-2" and contents(current) != contents(SKILL):
            backup(current)
    command("marketplace", "add", ROOT)
    data = command("add", SELECTOR)
    listing = command("list")
    row = next((p for p in listing.get("installed", listing.get("plugins", []))
                if p.get("pluginId") == SELECTOR), None)
    if not row or not row.get("installed") or not row.get("enabled") or row.get("version") != version:
        raise ValueError(f"Check that Codex enabled {SELECTOR} version {version}")
    target = Path(data["installedPath"])/"skills"/"workshop-2"
    if contents(target) != contents(SKILL):
        raise ValueError("Codex installed a different skill. Check the marketplace source and version.")
    return target


def links(dest):
    print(f"SKILL · {dest/'SKILL.md'}")
    print("README ·", (ROOT/"README.md").as_uri())
    print("คู่มือติดตั้ง ·", (ROOT/"SETUP-TH.md").as_uri())
    for label, rel in (("บอร์ดตัวอย่าง", "gallery/board.jpg"), ("เมนู", "gallery/menu.html"),
                       ("ฟังตัวอย่างรวม", "voices/OmniVoice-Reel.mp3"),
                       ("เสียงแพร", "voices/f02-voice.mp3"), ("เสียงคราม", "voices/m08-voice.mp3")):
        print(label, "·", (dest/"assets"/rel).as_uri())
    print("เปิดแชตใหม่ใน Codex แล้วพิมพ์ $workshop-2 เพื่อเลือกแนวคลิปและฟังเสียง")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--python", default=os.getenv("OMNIVOICE_PYTHON"), help="Existing OmniVoice interpreter or venv")
    p.add_argument("--model", default=os.getenv("OMNIVOICE_MODEL_DIR") or os.getenv("OMNIVOICE_MODEL"),
                   help="Existing local OmniVoice checkpoint directory")
    p.add_argument("--visual-python", default=os.getenv("WORKSHOP2_VISUAL_PYTHON"))
    p.add_argument("--ffmpeg-dir", default=os.getenv("WORKSHOP2_FFMPEG_DIR"))
    p.add_argument("--home", type=Path, help="Private Workshop 2 runtime. Also set WORKSHOP2_HOME for future use.")
    p.add_argument("--skill-dir", type=Path, help="Standalone skills parent directory instead of native plugin")
    p.add_argument("--offline", action="store_true", help="Reuse local dependencies only")
    p.add_argument("--check", action="store_true", help="Check source and dependencies without installing")
    args = p.parse_args()
    if args.home:
        os.environ["WORKSHOP2_HOME"] = str(args.home.expanduser().resolve())
    print("OmniVoice · CC BY-NC · https://huggingface.co/k2-fsa/OmniVoice#license", flush=True)
    version = verify_source()
    config = rt.setup(args)
    if args.check:
        print("Source, voices, model, interpreters and FFmpeg checked. No installation performed.")
        links(SKILL)
        return
    old = rt.read_config() if (rt.home()/"runtime.json").is_file() else {}
    if not args.skill_dir and old.get("mode") == "standalone":
        args.skill_dir = Path(old["skill"]).parent
    cli = None if args.skill_dir else codex_cli()
    if cli:
        dest = native(cli, version, old)
        mode = "plugin"
    else:
        dest = copy_skill(args.skill_dir or Path.home()/".agents/skills")
        mode = "standalone"
    config.update(mode=mode, source=str(ROOT), skill=str(dest), version=version)
    rt.save_config(config)
    print(f"Enabled Workshop 2 v{version} ({mode}) · {rt.home()/'runtime.json'}", flush=True)
    sp.run([config["visual_python"], "-B", "-X", "utf8", str(dest/"scripts/workshop.py"), "menu"], check=True)
    links(dest)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, OSError, sp.SubprocessError) as exc:
        sys.exit(f"Workshop 2 setup stopped: {exc}")
