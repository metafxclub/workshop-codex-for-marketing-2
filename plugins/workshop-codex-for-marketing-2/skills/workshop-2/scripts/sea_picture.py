"""Silent footage timeline. All times are resolved seconds, rounded at boundaries."""
from __future__ import annotations

import json
import math
from pathlib import Path
import subprocess
import tempfile


_BT709 = ("scale=iw:ih:out_color_matrix=bt709:out_range=tv,format=yuv444p,"
          "setparams=range=limited:color_primaries=bt709:color_trc=bt709:colorspace=bt709")


def _run(cmd):
    proc = subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, encoding="utf-8", errors="replace")
    if proc.returncode:
        raise RuntimeError(f"{cmd[0]} failed: {proc.stderr[-1600:]}")
    return proc.stdout


def _probe(path):
    info = json.loads(_run(["ffprobe", "-v", "error", "-select_streams", "v:0",
                            "-show_streams", "-show_format", "-of", "json", str(path)]))
    if not info["streams"]:
        raise ValueError(f"No picture stream in {path.name}")
    stream = info["streams"][0]
    ratio = stream["width"] / stream["height"]
    sar = stream.get("sample_aspect_ratio", "1:1")
    if sar not in ("N/A", "0:1"):
        a, b = map(int, sar.split(":"))
        ratio *= a / b
    rotation = next((s["rotation"] for s in stream.get("side_data_list", [])
                     if "rotation" in s), stream.get("tags", {}).get("rotate", 0))
    if int(rotation) % 180 == 90:
        ratio = 1 / ratio
    duration = stream.get("duration", info["format"].get("duration"))
    return ratio, float(duration) if duration not in ("N/A", None) else None, int(stream.get("nb_frames", 0))


def _pair(values, low, high):
    x, y = map(float, values)
    if not (low <= x <= high and low <= y <= high):
        raise ValueError(f"Expected a pair in [{low}, {high}], got {values}")
    return x, y


def _frame_source(shot, w, h, fps, count, aspect):
    """Pre-fit a still once. Only animate the bounded viewport at frame rate."""
    fit = shot.get("fit", "cover")
    z0, z1 = _pair(shot.get("zoom", (1, 1)), 1, 10)
    start = _pair(shot.get("focus", (.5, .5)), 0, 1)
    finish = _pair(shot.get("focus_end", start), 0, 1)
    is_still = shot["kind"] == "image"
    prefix = "[0:v]trim=end_frame=1," if is_still else (
        f"[0:v]settb=AVTB,setpts=(PTS-STARTPTS)/{float(shot.get('speed', 1)):.10g},"
        f"fps={fps}:round=near,trim=end_frame={count},")
    r = aspect / (w / h)
    if fit == "contain":
        # Keep the entire artwork visible, including at the maximum magnification.
        pad = max(z0, z1)
        fw, fh = max(2, round(w * min(r, 1) / pad)), max(2, round(h * min(1 / r, 1) / pad))
        bw, bh = max(2, w // 4), max(2, h // 4)
        prefix += (f"split=2[bg][fg];[bg]scale={bw}:{bh}:force_original_aspect_ratio=increase,"
                   f"crop={bw}:{bh},gblur=sigma={max(2,bw/21):.2f},eq=brightness=-0.20:saturation=0.60,"
                   f"scale={w}:{h},setsar=1,format=yuv444p[blur];"
                   f"[fg]scale={fw}:{fh}:flags=lanczos,setsar=1,format=yuv444p[art];"
                   "[blur][art]overlay=(W-w)/2:(H-h)/2:format=yuv444,")
        r = 1
        start = finish = (.5, .5)
        sw, sh = w, h
    elif fit == "cover":
        # Never allocate a panorama at full target-height scale. The viewport below
        # undoes this temporary squeeze, retaining the original display aspect.
        sw = round(w * min(2.0, max(1, r)))
        sh = round(h * min(2.0, max(1, 1 / r)))
        prefix += f"scale={sw}:{sh}:flags=lanczos,setsar=1,format=yuv444p,"
    else:
        raise ValueError(f"Unknown fit {fit!r}")
    if is_still and count > 1:
        prefix += f"loop=loop={count-1}:size=1:start=0,"
    # Perspective's output frame counter starts at 1. Evaluate the two camera
    # rectangles with a smoothstep to avoid integer crop jitter or sudden stops.
    if r != 1 or z0 != 1 or z1 != 1:
        u = f"((on-1)/{max(1,count-1)})"
        ease = f"({u}*{u}*(3-2*{u}))"
        def coord(axis, edge):
            dim, fraction = (sw, min(1, 1 / r)) if axis == 0 else (sh, min(1, r))
            def point(focus, zoom):
                span = fraction / zoom
                return dim * ((1 - span) * focus[axis] + span * edge)
            a, b = point(start, z0), point(finish, z1)
            return f"{a:.9f}+({b-a:.9f})*{ease}" if abs(a-b) > 1e-8 else f"{a:.9f}"
        coords = ":".join(f"{xy}{i}='{coord(axis,(i >> axis) & 1)}'"
                          for i in range(4) for axis, xy in enumerate("xy"))
        prefix += f"perspective={coords}:sense=source:eval=frame:interpolation=cubic,"
        if (sw, sh) != (w, h):
            prefix += f"scale={w}:{h}:flags=lanczos,"
    return prefix + f"setsar=1,{_BT709},settb=1/{fps},setpts=N,fps={fps}[front]"


def _timeline(plan, fps):
    result, cursor = [], 0
    for s in plan["shots"]:
        a, b = round(float(s["start"]) * fps), round(float(s["end"]) * fps)
        if a != cursor or b <= a:
            raise ValueError(f"Non-contiguous or empty shot {len(result)+1} at frame {a}")
        tr = s.get("transition", "cut")
        if tr not in ("cut", "fade", "dip"):
            raise ValueError(f"Unknown transition {tr!r}")
        n = 0 if tr == "cut" else round(float(s.get("transition_s", .33)) * fps)
        if n < 0 or n >= b - a:
            raise ValueError(f"Transition exceeds shot {len(result)+1}")
        result.append((s, b - a, tr, n))
        cursor = b
    if not result or cursor != round(float(plan["duration"]) * fps):
        raise ValueError("Shot boundaries do not cover the timeline")
    return result, cursor


def render(plan: dict, root: Path, out: Path) -> Path:
    """Return out/picture.mp4 after checking the silent master frame count."""
    root, out = Path(root).resolve(), Path(out).resolve()
    w, h, fps = (int(plan[k]) for k in ("width", "height", "fps"))
    if w < 2 or h < 2 or w % 2 or h % 2 or fps <= 0 or fps != float(plan["fps"]):
        raise ValueError("Expected even dimensions and a positive integer fps")
    timeline, total = _timeline(plan, fps)
    out.mkdir(parents=True, exist_ok=True)
    final = out / "picture.mp4"
    ff = ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-y"]
    with tempfile.TemporaryDirectory(dir=out, prefix="sea-picture-") as work:
        tmp = Path(work)
        files, metadata = [], {}
        for i, (shot, count, tr, n) in enumerate(timeline):
            rel = Path(shot["path"])
            if rel.is_absolute() or ".." in rel.parts or shot["kind"] not in ("image", "video"):
                raise ValueError(f"Invalid media for shot {i+1}")
            src = root / rel
            if not src.is_file():
                raise FileNotFoundError(src)
            if src not in metadata:
                metadata[src] = _probe(src)
            aspect, seconds, _ = metadata[src]
            opts = ["-threads", "2"]
            if shot["kind"] == "video":
                seek, speed = float(shot.get("in", 0)), float(shot.get("speed", 1))
                if seek < 0 or speed <= 0 or not math.isfinite(seek + speed):
                    raise ValueError(f"Invalid source timing for shot {i+1}")
                if seconds is not None and seek + count * speed / fps > seconds + 1e-5:
                    raise ValueError(f"Shot {i+1} needs more footage from {rel.name}")
                opts += ["-ss", str(seek)]
            else:
                opts += ["-framerate", str(fps)]
            opts += ["-i", str(src)]
            graph = _frame_source(shot, w, h, fps, count, aspect)
            if n and i:
                # Only the approved final frame survives under the incoming image.
                opts += ["-threads", "1", "-framerate", str(fps), "-i", str(tmp / f"{i-1}.png")]
                effect = "fadeblack" if tr == "dip" else "fade"
                graph += (f";[1:v]{_BT709},loop=loop={n+1}:size=1:start=0,"
                          f"setsar=1,settb=1/{fps},setpts=N,fps={fps}[back];[back][front]"
                          f"xfade=transition={effect}:duration={n/fps:.9f}:offset=0[scene]")
            elif n:
                graph += f";[front]fade=in:s=0:n={n}[scene]"
            else:
                graph += ";[front]null[scene]"
            tail = i+1 < len(timeline) and timeline[i+1][3] > 0
            if tail:
                graph += f";[scene]split[v][end];[end]select='eq(n,{count-1})',setpts=PTS-STARTPTS[last]"
            else:
                graph += ";[scene]null[v]"
            part = tmp / f"s{i:05d}.mp4"
            cmd = ff + opts + ["-filter_complex_threads", "3", "-filter_complex", graph,
                  "-map", "[v]", "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                  "-colorspace", "bt709", "-color_range", "tv", "-color_primaries", "bt709", "-color_trc", "bt709",
                  "-crf", "15", "-preset", "veryfast", "-threads", "3", "-bf", "0",
                  "-r", str(fps), "-fps_mode", "cfr", "-video_track_timescale", str(fps*1000),
                  "-frames:v", str(count), str(part)]
            if tail:
                cmd += ["-map", "[last]", "-threads", "1", "-frames:v", "1", "-update", "1", str(tmp / f"{i}.png")]
            _run(cmd)
            if _probe(part)[2] != count:
                raise ValueError(f"Shot {i+1} returned too few frames, choose a longer source")
            files.append(f"file '{part.name}'\n")
        listing = tmp / "parts.txt"
        listing.write_text("".join(files), encoding="ascii")
        master = tmp / "master.mp4"
        # All segments have identical frame rate, time base, and no B-frames.
        # Rebase by packet number to remove any concat microsecond rounding.
        _run(ff + ["-f", "concat", "-safe", "1", "-i", str(listing), "-map", "0:v:0",
                   "-an", "-c:v", "copy", "-bsf:v", "setts=ts=N*1000:duration=1000",
                   "-video_track_timescale", str(fps*1000), "-movflags", "+faststart", str(master)])
        _, length, frames = _probe(master)
        if frames != total or length is None or abs(length - total / fps) > .0001:
            raise RuntimeError(f"Picture timing mismatch: {frames} frames, {length}s")
        master.replace(final)
    return final
