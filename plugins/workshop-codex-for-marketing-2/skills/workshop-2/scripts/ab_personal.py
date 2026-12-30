"""Personal bridge to a separately supplied Brand Story or Movie Science editor."""
from __future__ import annotations

import argparse
from hashlib import sha256
from itertools import accumulate
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from pprint import pformat

from _ab_video import FONT_ROOT, finite, make_overlay, media_path, run

FPS = 30
ENCODERS = {"A": ["engine/render.py"], "B": ["tools/cut.py", "tools/text.py", "tools/comp.py"]}
REVIEWED = {
    "A": {
        "engine/gfx.py": "e79c6d5f745b37bdbfd5a36576aac54ccb55f4f7a3d95c63dfe3d1d8fdfec850",
        "engine/paths.py": "d1903fb32c1ae4f8a20d8c800009fb3390e05dbfa895016bfa5a0d08039b18cb",
        "engine/render.py": "c21ce1c87ce0a6a26b389e9aa3a2a4cff7b4f3a9ddc96483066833ee4fdfc22d",
    },
    "B": {
        "tools/comp.py": "f6566606dbcf45a910d64ed790f0bb77a2bd0086aea714e02cbb734eac0377db",
        "tools/proj.py": "912cbade9e130b3a698e40bd6f7c0a5eecd3ff77a171c47cf40d7e2057f143b1",
        "tools/text.py": "3bf9361d4408aca22390bbfe7ef103c431b5296382519cad003986ff282f818b",
        "tools/cut.py": "1f3f92a6a4277e44d209b67141dd2274a7e4563d122ea873e8c45ec35b62f97b",
    },
}
FONTS = {
    "A": ["Kanit-Medium.ttf", "Kanit-SemiBold.ttf", "Kanit-Bold.ttf"],
    "B": ["Kanit-Regular.ttf", "Kanit-Medium.ttf", "Kanit-SemiBold.ttf"],
}


def reviewed_sources(style, engine):
    result = {}
    for name, expected in REVIEWED[style].items():
        path = engine / name
        if not path.is_file():
            raise ValueError(f"Original editor installation is missing {name}")
        source = path.read_bytes().replace(b"\r\n", b"\n")
        if sha256(source).hexdigest() != expected:
            raise ValueError(f"Unsupported original editor revision: {name}")
        result[name] = source
    return result


def stage_engine(style, destination, sources):
    fonts = destination / "fonts"
    fonts.mkdir(parents=True)
    for name in FONTS[style]:
        shutil.copyfile(FONT_ROOT / name, fonts / name)
    for name, source in sources.items():
        path = destination / name
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(source)


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")


def text(value):
    return " ".join(value.split())


def timeline(config, base):
    scenes, shots = [], []
    start = 0
    for idx, scene in enumerate(config["scenes"]):
        frames = round(finite(scene.get("duration", 5), "scene duration", 1, 60) * FPS)
        clips = scene["clips"]
        seconds = [finite(c.get("duration", frames / FPS), "clip duration", 1 / FPS, 60) for c in clips]
        if not clips or abs(sum(seconds) - frames / FPS) > .5 / FPS:
            raise ValueError(f"Clips do not add up in scene {idx + 1}")
        bounds = [0, *(round(t * FPS) for t in accumulate(seconds[:-1])), frames]
        cap = config["captions"][idx] if "captions" in config else scene["caption"]
        scenes.append((scene, cap, start / FPS, (start + frames) / FPS))
        for left, right, c in zip(bounds, bounds[1:], clips):
            if left == right:
                raise ValueError(f"Clip must be at least one frame in scene {idx + 1}")
            asset = media_path(c["src"], base)
            offset = finite(c.get("start", 0), "media start", 0, 3600)
            shots.append((idx, c, asset, offset, (start + left) / FPS, (start + right) / FPS))
        start += frames
    duration = start / FPS
    if not scenes or (config.get("width", 1080), config.get("height", 1920), config.get("fps", FPS)) != (1080, 1920, FPS):
        raise ValueError("The supplied engines require a 1080×1920 30fps project")
    if abs(config.get("duration", duration) - duration) > .0005:
        raise ValueError("Scene durations disagree with project duration")
    return scenes, shots, duration


def speaking_windows(scenes, timing):
    if timing is None:
        return [(start, end) for _, _, start, end in scenes]
    rows = json.loads(timing.read_text(encoding="utf-8-sig"))
    if len(rows) != len(scenes):
        raise ValueError("Timing must have one {start,end} entry per scene")
    windows = []
    for row, (_, _, start, end) in zip(rows, scenes, strict=True):
        first = finite(row["start"], "speech start", start, end)
        last = finite(row["end"], "speech end", first, end)
        if last <= first:
            raise ValueError("Speech intervals must be positive")
        windows.append((first, last))
    return windows


def source_alias(sources, asset, credit, offset, seconds):
    key = (asset, credit)
    if key not in sources:
        sources[key] = {"alias": f"source{len(sources) + 1:03d}", "tail": 0.0}
    source = sources[key]
    source["tail"] = max(source["tail"], offset + seconds + .6)
    return source["alias"]


def brand_plan(directory, scenes, shots, windows, duration, sources):
    caps, cards, media, flashes = [], [], [], []
    for (_, cap, _, _), (start, end) in zip(scenes, windows):
        rows = cap.splitlines()
        caps.append({"t0": start, "t1": end, "l1": rows[0], "l2": text(" ".join(rows[1:]))})
    for idx, clip, asset, offset, start, end in shots:
        scene = scenes[idx][0]
        credit = clip.get("credit", "")
        alias = source_alias(sources, asset, credit, offset, end - start)
        media.append({"src": alias, "ss": offset, "t0": start, "t1": end, "bw": clip.get("grade") == "mono"})
        if clip.get("transition") == "flash":
            flashes.append(start)
        if scene.get("label") or credit:
            cards.append({"kind": "stat", "t0": start, "t1": end,
                          "small": scene.get("phase", ""), "big": scene.get("label") or "ภาพประกอบ", "sub": credit})
    save(directory / "plan.json", {"dur": duration, "shots": media, "caps": caps, "cards": cards, "flash": flashes})


def movie_plan(directory, config, scenes, shots, windows, duration, sources):
    project_shots, footage, generated = [], {}, []
    for idx, clip, asset, offset, start, end in shots:
        scene = scenes[idx][0]
        credit = clip.get("credit", "")
        focus = clip.get("focus", [.5, .5])[0]
        graphic = clip.get("graphic", scene.get("graphic"))
        if graphic:
            asset = directory / f"diagram-{len(generated) + 1:02d}.png"
            generated.append({"asset": asset, "graphic": graphic})
            focus, offset, credit = .5, 0, "แผนภาพประกอบ"
        alias = source_alias(sources, asset, credit, offset, end - start)
        footage[alias] = (alias, credit or "ภาพประกอบ", "")
        project_shots.append((start, alias, offset, 1.0, focus, clip.get("transition", "cut"), f"shot{len(project_shots):03d}"))
    captions = [text(cap) for _, cap, _, _ in scenes]
    labels = {f"L{i + 1:02d}": [scene["term"]] for i, (scene, _, _, _) in enumerate(scenes) if scene.get("term")}
    settings = {"TITLE": config["title"], "FOOTAGE": footage, "SHOTS": project_shots,
                "CROP": {s[-1]: (0, 1080) for s in project_shots},
                "TAIL": duration - windows[-1][1], "KEY": {}, "ENG": {}, "LABELS": labels, "COVER_END": 1.9,
                "COVER": {"box1": "เรื่องเล่าวิทยาศาสตร์", "big": text(scenes[0][0].get("headline", config["title"])),
                          "mid": "ภาพและเหตุผล", "box2": "ฉากสมมติ"}}
    (directory / "project.py").write_text(
        "\n".join(f"{key} = {pformat(value, sort_dicts=False)}" for key, value in settings.items()) + "\n",
        encoding="utf-8")
    (directory / "script.txt").write_text("\n".join(captions) + "\n", encoding="utf-8")
    (directory / "work").mkdir()
    save(directory / "work" / "vo_lines.json", [
        {"n": f"L{i + 1:02d}", "text": cap, "start": start, "end": end}
        for i, (cap, (start, end)) in enumerate(zip(captions, windows, strict=True))])
    return generated


def stage_media(mode, directory, sources, diagrams):
    for row in diagrams:
        graphic_scene = {"caption": "", "graphic": row["graphic"]}
        make_overlay(row["asset"], "movie", graphic_scene, {}, (540, 960),
                     FONT_ROOT / "Kanit-SemiBold.ttf", FONT_ROOT / "NotoLoopedThai-Bold.ttf")
    folder = directory / ("src" if mode == "A" else "footage")
    folder.mkdir()
    for (asset, _), info in sources.items():
        still = asset.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}
        cmd = ["ffmpeg", "-nostdin", "-v", "error", "-threads", "1", "-filter_threads", "1"]
        if still:
            cmd += ["-loop", "1"]
        cmd += ["-i", str(asset), "-t", f"{info['tail']:.6f}", "-map", "0:v:0", "-an"]
        filters = "fps=30,tpad=stop_mode=clone:stop_duration=2"
        if mode == "B":
            filters += ",scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2:color=0x0b1420"
        else:
            filters += ",scale=trunc(iw/2)*2:trunc(ih/2)*2"
        run(cmd + ["-vf", filters + ",setsar=1", "-c:v", "libx264", "-threads", "1",
                   "-preset", "ultrafast", "-crf", "19", "-pix_fmt", "yuv420p", str(folder / (info["alias"] + ".mp4"))])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("style", choices=("A", "B"))
    parser.add_argument("project", type=Path)
    parser.add_argument("job", type=Path, help="new private staging directory")
    parser.add_argument("--engine-root", type=Path, required=True, help="your separate trusted original installation")
    parser.add_argument("--timing", type=Path, help="optional JSON array of absolute narration start/end seconds")
    parser.add_argument("--narration", type=Path, help="optional own voice audio to mux on native execution")
    parser.add_argument("--stage-media", action="store_true", help="also prepare local MP4 inputs")
    parser.add_argument("--run-original", action="store_true", help="execute your original picture modules and optional mux")
    args = parser.parse_args()
    style, engine, job = args.style, args.engine_root.resolve(), args.job.resolve()
    if style == "A" and ("'" in str(job) or "\n" in str(job)):
        raise ValueError("Use a staging path without apostrophes or newlines for A's concat parser")
    pinned = reviewed_sources(style, engine)
    if args.run_original:
        fonts = [name for name in FONTS[style] if not (FONT_ROOT / name).is_file()]
        if fonts:
            raise ValueError(f"Workshop font files are missing: {', '.join(fonts)}")
        if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
            raise ValueError("Original rendering requires ffmpeg and ffprobe on PATH")
    config = json.loads(args.project.read_text(encoding="utf-8-sig"))
    scenes, shots, duration = timeline(config, args.project.resolve().parent)
    windows = speaking_windows(scenes, args.timing)
    narration = args.narration
    if narration is None and config.get("narration"):
        narration = args.project.resolve().parent / config["narration"]
    if narration:
        narration = media_path(str(narration.resolve()), job)
        seconds = float(run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries",
                             "stream=duration", "-of", "csv=p=0", str(narration)]).strip())
        finite(seconds, "narration duration", .001, duration + 1 / FPS)
    job.mkdir(parents=True, exist_ok=False)
    sources = {}
    diagrams = []
    env = {"PYTHONUTF8": "1"}
    silent = job / "picture.mp4"
    runtime = job / ".original-engine"
    commands = [[sys.executable, "-I", "-B", "-X", "utf8", str(runtime / name)] for name in ENCODERS[style]]
    if style == "A":
        brand_plan(job, scenes, shots, windows, duration, sources)
        env.update({"BSF_WORK": str(job), "FROM": "0", "TO": str(duration)})
        commands[0] += [str(job / "plan.json"), str(silent)]
    else:
        diagrams = movie_plan(job, config, scenes, shots, windows, duration, sources)
        commands[-1] += ["0", str(duration), str(silent)]
    save(job / "native-job.json", {"cwd": str(job), "environment": env, "arguments": commands,
                                    "engineFiles": REVIEWED[style],
                                    "inputs": [{"path": str(asset), "credit": credit, **info} for (asset, credit), info in sources.items()],
                                    "diagrams": [{**row, "asset": str(row["asset"])} for row in diagrams],
                                    "narration": str(narration) if narration else None, "duration": duration})
    if args.stage_media or args.run_original:
        stage_media(style, job, sources, diagrams)
    if args.run_original:
        stage_engine(style, runtime, pinned)
        for argv in commands:
            subprocess.run(argv, cwd=job, env={**os.environ, **env}, check=True)
        frames = int(run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=nb_frames", "-of", "csv=p=0", str(silent)]).strip())
        if frames != round(duration * FPS):
            raise ValueError(f"Original renderer produced {frames} frames, expected {round(duration * FPS)}")
        if narration:
            run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(silent), "-i", str(narration),
                 "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-af", "apad",
                 "-c:a", "aac", "-b:a", "160k", "-t", str(duration), str(job / "picture-with-voice.mp4")])
    print(job / "native-job.json")


if __name__ == "__main__":
    main()
