"""Workshop 2 runtime. Never change an existing Workshop 1 or user Python installation."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess as sp
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
BANK = SKILL / "assets" / "voices"
REV = "3fc979d1cd72492cd679c5ac2611e0d7ac047ba1"
MODEL_ID = "k2-fsa/OmniVoice"
VISUAL_PACKAGES = ("Pillow>=10.3,<13", "numpy>=1.24,<3", "scipy>=1.11,<2",
                   "opencv-python-headless>=4.10,<6", "requests>=2.32,<3", "pyshp>=2.3,<4")
OFFLINE = {"HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1", "HF_HUB_DISABLE_TELEMETRY": "1"}


def home():
    path = Path(os.getenv("WORKSHOP2_HOME") or Path.home()/".workshop-marketing-2").expanduser().resolve()
    # A private runtime can contain recordings. Never save them inside the skill or source checkout.
    protected = [SKILL, (Path.home()/".workshop-marketing-1").resolve()]
    if os.getenv("WORKSHOP_HOME"):
        protected.append(Path(os.environ["WORKSHOP_HOME"]).expanduser().resolve())
    if SKILL.parent.parent.name == "workshop-codex-for-marketing-2":
        protected.append(SKILL.parent.parent)
        if SKILL.parent.parent.parent.name == "plugins":
            protected.append(SKILL.parent.parent.parent.parent)
    if any(path.is_relative_to(base) for base in protected) or path == Path.home().resolve():
        raise ValueError("Choose WORKSHOP2_HOME outside Workshop 1, the repository and installed skill")
    return path


def read(path):
    return Path(path).read_text(encoding="utf-8-sig")


def read_json(path):
    return json.loads(read(path))


def read_config():
    path = home()/"runtime.json"
    if not path.is_file():
        raise ValueError("Run install.py first or set WORKSHOP2_HOME to the installed Workshop 2 runtime")
    result = read_json(path)
    if result.get("workshop") != 2 or result.get("provider") != "OmniVoice":
        raise ValueError("Unexpected runtime. Use the Workshop 2 installer")
    return result


def save_config(config):
    root = home()
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = root/"runtime.json"
    if path.exists():
        if read_json(path) == config:
            return
        backup = root/"backups"/f"runtime-{time.time_ns()}.json"
        backup.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        shutil.copy2(path, backup)
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        staged = Path(tmp)/"runtime.json"
        staged.write_text(json.dumps(config, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
        staged.replace(path)


def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as src:
        for block in iter(lambda: src.read(4 << 20), b""):
            h.update(block)
    return h.hexdigest()


def verify_bank():
    hashes = read_json(BANK/"integrity.json")
    for filename, sha in hashes.items():
        path = BANK/filename
        if path.name != filename or path.is_symlink() or not path.is_file() or digest(path) != sha:
            raise ValueError(f"Missing or changed voice asset: {filename}")
    voices, variants = read_json(BANK/"voices.json"), read_json(BANK/"variants.json")
    if len(voices) != 24 or len(variants) != 60:
        raise ValueError("Incomplete Workshop 1 voice bank")
    for key, voice in voices.items():
        refs = [track["file"] for track in voice["tracks"].values()]
        if not key.startswith("a"):
            refs.append(f"{key}-voice.mp3")
        if not set(refs).issubset(hashes):
            raise ValueError(f"Voice references missing: {key}")
    for variant in variants:
        if variant["voice"] not in voices or variant["file"] not in hashes:
            raise ValueError(f"Unknown voice variant: {variant['file']}")


def previous_settings():
    """Workshop 1 is a read-only hint, never a destination."""
    for root in (os.getenv("WORKSHOP_HOME"), Path.home()/".workshop-marketing-1"):
        if root:
            path = Path(root).expanduser()/"runtime.json"
            try:
                config = read_json(path)
                if isinstance(config, dict) and config.get("provider") == "OmniVoice":
                    yield config
            except (OSError, ValueError):
                continue


def interpreter(root):
    root = Path(root).expanduser()
    if root.is_file():
        return root.absolute()  # Do not resolve a venv symlink to the global Python executable.
    if os.name == "nt":
        return root/"python.exe" if (root/"python.exe").is_file() else root/"Scripts"/"python.exe"
    return root/"bin"/"python"


def programs(configs, kind):
    for cfg in configs:
        yield cfg.get(kind+"_python")
    yield home()/kind
    if kind == "voice":
        yield home()/"omni"
        for key in ("VIRTUAL_ENV", "CONDA_PREFIX", "OMNIVOICE_HOME"):
            if os.getenv(key):
                root = Path(os.environ[key])
                yield root
                yield root/".venv"
                yield root/"venv"
        for root in (Path.home()/".venvs", Path.home()/"miniconda3/envs",
                     Path.home()/"anaconda3/envs", Path.home()/".local/share/uv/tools"):
            for folder in root.glob("*mni*"):
                if folder.is_dir():
                    yield folder
        for name in ("OmniVoice", "omnivoice", "omni-whisper-runtime"):
            yield Path.home()/name/".venv"
            yield Path.home()/name/"venv"
    yield sys.executable
    yield shutil.which("python3")
    yield shutil.which("python")


def compatible(py, kind):
    if not py.is_file():
        return False
    if kind == "voice":
        test = ("from omnivoice import OmniVoice; import torch, torchaudio, numpy, scipy, soundfile;"
                "assert hasattr(OmniVoice,'generate') and hasattr(OmniVoice,'create_voice_clone_prompt')")
    else:
        test = ("import cv2, numpy, scipy, requests, shapefile, PIL.features;"
                "assert PIL.features.check('raqm'), 'Pillow requires RAQM for Thai glyphs'")
    try:
        result = sp.run([str(py), "-I", "-B", "-X", "utf8", "-c",
                         "import sys; assert sys.version_info >= (3,10); "+test],
                        env={**os.environ, **OFFLINE}, capture_output=True, timeout=150)
        return result.returncode == 0
    except (OSError, sp.TimeoutExpired):
        return False


def find_python(configs, preferred, kind):
    if preferred:
        py = interpreter(preferred).absolute()
        if not compatible(py, kind):
            raise ValueError(f"Cannot load {kind} dependencies in {py}. Existing environment unchanged. "
                             "Supply a compatible interpreter or omit the option for isolated setup.")
        return py
    seen = set()
    for candidate in programs(configs, kind):
        if candidate:
            py = interpreter(candidate).absolute()
            if py not in seen and compatible(py, kind):
                return py
            seen.add(py)
    return None


def model_candidates(configs, py):
    for cfg in configs:
        if cfg.get("model"):
            yield Path(cfg["model"])
    root = home()
    yield root/"models"/REV
    for old in (os.getenv("WORKSHOP_HOME"), Path.home()/".workshop-marketing-1"):
        if old:
            yield Path(old)/"models"/REV
    if os.getenv("OMNIVOICE_HOME"):
        base = Path(os.environ["OMNIVOICE_HOME"])
        yield base
        yield base/"model"
    if py:
        base = py.parent.parent
        for folder in (base, base.parent):
            yield folder/"model"
            yield folder/"models"/"OmniVoice"
            yield folder/"models"/REV
    default_hub = Path(os.getenv("HF_HOME", Path.home()/".cache/huggingface"))/"hub"
    for hub in (os.getenv("HF_HUB_CACHE"), os.getenv("HUGGINGFACE_HUB_CACHE"), default_hub):
        if hub:
            snapshots = Path(hub).expanduser()/"models--k2-fsa--OmniVoice"/"snapshots"
            yield snapshots/REV
            yield from snapshots.glob("*")
    for path in ("OmniVoice", "omnivoice", "models/OmniVoice", "models/omnivoice",
                 "OmniVoice/model", "omnivoice/model"):
        yield Path.home()/path


def valid_model(path, verify=True):
    weights = read_json(HERE/"omni_weights.json")
    try:
        if not all((path/name).stat().st_size == item["bytes"] for name,item in weights.items()):
            return False
        return not verify or all(digest(path/name) == item["sha256"] for name,item in weights.items())
    except OSError:
        return False


def find_model(configs, preferred, py):
    if preferred:
        path = Path(preferred).expanduser().resolve()
        if not valid_model(path):
            raise ValueError(f"Invalid --model directory or unexpected checkpoint: {path}. "
                             "Specify the complete model including audio_tokenizer. No download attempted.")
        return path
    seen = set()
    mismatched = []
    for candidate in model_candidates(configs, py):
        path = candidate.expanduser().resolve()
        if path in seen:
            continue
        seen.add(path)
        if valid_model(path):
            return path
        if (path/"model.safetensors").is_file() and (path/"audio_tokenizer").is_dir():
            managed = path == (home()/"models"/REV).resolve()
            # A previous interrupted local download may resume. Do not replace existing external models.
            if not managed or valid_model(path,verify=False):
                mismatched.append(path)
    if mismatched:
        raise ValueError(f"Existing OmniVoice model does not match {REV}: {mismatched[0]}. "
                         "Specify a verified --model directory to avoid a second download.")
    return None


def pip(py, *packages):
    sp.run([str(py), "-B", "-m", "pip", "install", "--disable-pip-version-check",
            "--no-input", "--retries", "3", *map(str, packages)], check=True)


def install_python(kind):
    """Only create/repair environments explicitly marked as ours."""
    if sys.version_info[:2] not in ((3,11), (3,12)):
        raise ValueError("Use Python 3.11 or 3.12 to create the workshop environments")
    directory = home()/kind
    marker = directory/".workshop-2-venv"
    if directory.exists() and (directory.is_symlink() or not marker.is_file() or read(marker) != kind):
        raise ValueError(f"Refusing to modify an unmanaged Python environment at {directory}")
    directory.mkdir(parents=True, exist_ok=True)
    marker.write_text(kind, encoding="utf-8")
    py = interpreter(directory)
    if not py.is_file():
        sp.run([sys.executable, "-B", "-m", "venv", str(directory)], check=True)
    if kind == "voice":
        index = [] if platform.system()=="Darwin" else ["--index-url", "https://download.pytorch.org/whl/cpu"]
        pip(py, "torch==2.8.0", "torchaudio==2.8.0", *index)
        pip(py, "omnivoice==0.2.1", "scipy", "soundfile")
    else:
        pip(py, *VISUAL_PACKAGES)
    if not compatible(py, kind):
        raise ValueError(f"{kind} setup failed. Verify installed dependencies in {py}")
    return py


def fetch_model(py):
    path = home()/"models"/REV
    files = list(read_json(HERE/"omni_weights.json")) + ["README.md","LICENSE","audio_tokenizer/LICENSE"]
    print("OmniVoice · CC BY-NC · downloading verified checkpoint (~3.27 GB)", flush=True)
    code = ("from huggingface_hub import snapshot_download;import json,sys;"
            "snapshot_download(sys.argv[1],revision=sys.argv[2],local_dir=sys.argv[3],"
            "allow_patterns=json.loads(sys.argv[4]),max_workers=2)")
    sp.run([str(py), "-I", "-B", "-c", code, MODEL_ID, REV, str(path), json.dumps(files)],
           env={**os.environ, "HF_HUB_DISABLE_TELEMETRY":"1"}, check=True)
    if not valid_model(path):
        raise ValueError("OmniVoice model verification failed. No alternative voice engine was used.")
    return path


def ffmpeg_pair(ff, probe):
    def supports(path, arg, flag):
        if not path or not Path(path).is_file():
            return False
        try:
            p = sp.run([str(path), "-hide_banner", arg], capture_output=True, timeout=20)
            return p.returncode == 0 and flag in p.stdout+p.stderr
        except (OSError, sp.TimeoutExpired):
            return False
    if (supports(ff, "-filters", b"subtitles") and supports(ff, "-encoders", b"libx264")
            and supports(probe, "-version", b"ffprobe")):
        return str(Path(ff).absolute()), str(Path(probe).absolute())
    return None


def ffmpeg_in(folder):
    ext = ".exe" if os.name == "nt" else ""
    return ffmpeg_pair(folder/("ffmpeg"+ext), folder/("ffprobe"+ext))


def find_ffmpeg(configs, preferred, allow_setup):
    if preferred:
        pair = ffmpeg_in(Path(preferred).expanduser())
        if not pair:
            raise ValueError("Expected FFmpeg with libass and libx264, plus FFprobe in --ffmpeg-dir")
        return pair
    for cfg in [*configs, dict(ffmpeg=shutil.which("ffmpeg"), ffprobe=shutil.which("ffprobe"))]:
        pair = ffmpeg_pair(cfg.get("ffmpeg"),cfg.get("ffprobe"))
        if not pair and cfg.get("ffmpeg"):
            pair = ffmpeg_in(Path(cfg["ffmpeg"]).parent)
        if pair:
            return pair
    directory = home()/"tools"/"ffmpeg-1.1.0"

    def portable(base):
        for path in base.rglob("ffprobe.exe" if os.name=="nt" else "ffprobe"):
            pair = ffmpeg_in(path.parent)
            if pair:
                return pair
        return None

    pair = portable(directory)
    if not pair and allow_setup and not directory.exists():
        directory.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=directory.parent) as tmp:
            candidate = Path(tmp)/"tools"
            try:
                pip(sys.executable, "--no-deps", "--only-binary=:all:", "--target", candidate,
                    "ffmpeg-binaries==1.1.0")
            except sp.CalledProcessError as exc:
                raise ValueError("Install FFmpeg with libass and libx264, plus FFprobe. Set --ffmpeg-dir.") from exc
            if portable(candidate):
                candidate.rename(directory)
                pair = portable(directory)
    if not pair:
        raise ValueError("Install FFmpeg (libass, libx264) and FFprobe, then use --ffmpeg-dir PATH_TO_BIN")
    return pair


def setup(args):
    verify_bank()
    existing = read_config() if (home()/"runtime.json").is_file() else {}
    configs = [existing, *previous_settings()]
    offline = args.offline or args.check
    # Validate every explicit path before installing anything. Reuse Python & model independently.
    py = find_python(configs, args.python, "voice")
    model = find_model(configs, args.model, py)
    visual = find_python(configs, args.visual_python, "visual")
    if offline:
        missing = [k for k, v in (("OmniVoice (--python)", py), ("model (--model)", model),
                                   ("visual Python + RAQM (--visual-python)",visual)) if not v]
        if missing:
            raise ValueError("Missing "+", ".join(missing)+". Run install.py without --offline or --check for setup.")
    ff, probe = find_ffmpeg(configs, args.ffmpeg_dir, not offline)
    print(f"OmniVoice Python: {py or 'new isolated environment'}\nModel: {model or 'first download'}",flush=True)
    visual = visual or install_python("visual")
    py = py or install_python("voice")
    model = model or fetch_model(py)
    return dict(workshop=2, provider="OmniVoice", voice_python=str(py), model=str(model), revision=REV,
                visual_python=str(visual), ffmpeg=ff, ffprobe=probe)
