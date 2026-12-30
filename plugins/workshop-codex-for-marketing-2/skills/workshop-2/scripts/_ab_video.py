"""Original, local video composition for the two workshop short-film profiles."""
from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path
import re
from itertools import accumulate
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unicodedata

from PIL import Image, ImageDraw, ImageFont, features


FONT_ROOT = Path(__file__).resolve().parents[1] / "assets/fonts"


def media_path(path, base):
    if not isinstance(path, str) or not path.strip():
        raise ValueError("Missing local asset path")
    result = (base / path).resolve()
    if not result.is_file():
        raise ValueError(f"Missing asset: {result}")
    return result


def finite(value, label, minimum, maximum):
    if type(value) not in (float, int) or not minimum <= value <= maximum:
        raise ValueError(f"{label} must be between {minimum} and {maximum}")
    return float(value)


def run(command, cwd=None):
    try:
        child = subprocess.run(command, cwd=cwd, capture_output=True, text=True,
                               encoding="utf-8", errors="replace", check=False)
    except OSError as exc:
        raise ValueError(f"Could not run {command[0]}: {exc}") from exc
    if child.returncode:
        raise ValueError(child.stderr.strip()[-2500:] or f"{command[0]} failed")
    return child.stdout


def thai_font(path, size):
    return ImageFont.truetype(str(path), size=size, layout_engine=ImageFont.Layout.RAQM)


def chunks(text):
    result = []
    for word in re.findall(r"\S+\s*", text):
        result.append(word)
    return result


def cluster_chunks(text):
    clusters = []
    for letter in text:
        if unicodedata.category(letter).startswith("M") and clusters:
            clusters[-1] += letter
        elif clusters and clusters[-1][-1] in "เแโใไ":
            clusters[-1] += letter
        else:
            clusters.append(letter)
    return clusters


def wrap(draw, text, font, width):
    rows = []
    for paragraph in text.splitlines():
        row = ""
        for part in chunks(paragraph):
            combined = row + part
            if row and draw.textlength(combined.rstrip(), font=font, language="th") > width:
                rows.append(row.rstrip())
                row = ""
            if draw.textlength(part.rstrip(), font=font, language="th") > width:
                for cluster in cluster_chunks(part):
                    if row and draw.textlength(row + cluster, font=font, language="th") > width:
                        rows.append(row.rstrip())
                        row = ""
                    row += cluster
            else:
                row += part
        if row.strip():
            rows.append(row.rstrip())
    return rows


def letterbox(draw, text, x, y, width, scale, font, size, minimum, color, nlines=2, centered=False):
    for numeric in range(size, minimum - 1, -2):
        selected = thai_font(font, max(10, round(numeric * scale)))
        lines = wrap(draw, text, selected, width)
        if len(lines) <= nlines:
            break
    else:
        raise ValueError(f"Text exceeds {nlines} readable lines: {text}")
    leading = round(numeric * scale * 1.24)
    for row, phrase in enumerate(lines):
        draw.text((x, y + row * leading), phrase, font=selected, fill=color,
                  anchor="mt" if centered else "lt", language="th",
                  stroke_width=max(1, round(scale * 1.5)), stroke_fill=(15, 14, 17, 150))
    return len(lines) * leading


def make_overlay(path, mode, scene, clip, dimensions, font, bold):
    width, height = dimensions
    s = width / 1080
    im = Image.new("RGBA", dimensions)
    d = ImageDraw.Draw(im)

    def rect(x, y, w, h, color, radius=0):
        coords = tuple(round(z * s) for z in (x, y, x+w, y+h))
        d.rounded_rectangle(coords, radius=round(radius*s), fill=color)

    def text(value, x, y, allowed, size, minimum, color, rows=2, center=False, weight=bold):
        if value:
            return letterbox(d, value, round(x*s), round(y*s), round(allowed*s), s,
                             weight, size, minimum, color, rows, center)
        return 0

    def gradient(first, last, rgb, initial, final):
        for i in range(round(first*s), min(height, round(last*s))):
            t=(i/s-first)/(last-first)
            d.line((0,i,width,i), fill=(*rgb, round(initial+(final-initial)*t)))

    if mode == "brand":
        highlight = (239, 189, 111, 255)
        pale = (255, 244, 221, 255)
        gradient(0, 770, (34, 21, 15), 255, 15)
        gradient(1240, 1920, (38, 22, 15), 24, 251)
        rect(74, 113, 67, 7, highlight, 3)
        text(scene.get("phase"), 75, 145, 860, 30, 24, highlight, 1, weight=font)
        text(scene.get("headline"), 74, 229, 930, 91, 52, pale, 2)
        text(scene["caption"], 77, 488, 915, 52, 39, pale, 2, weight=font)
        rect(69, 1504, 942, 8, (240, 183, 106, 235), 4)
        text(clip.get("tag", scene.get("label")), 77, 1559, 920, 49, 34, highlight, 1, weight=font)
        text(scene.get("detail"), 78, 1644, 920, 37, 28, pale, 1, weight=font)
        text(clip.get("credit", ""), 78, 1765, 913, 25, 20, (224, 211, 183, 235), 2, weight=font)
    else:
        highlight = (129, 231, 228, 255)
        pale = (237, 245, 250, 255)
        gradient(0, 630, (12, 22, 36), 246, 25)
        gradient(1160, 1920, (9, 19, 35), 5, 247)
        rect(68, 121, 48, 11, highlight, 5)
        text(scene.get("phase"), 69, 153, 920, 31, 25, highlight, 1, weight=font)
        text(scene.get("headline"), 69, 235, 940, 93, 47, pale, 2)
        text(scene.get("detail"), 73, 478, 928, 38, 30, pale, 2, weight=font)
        graphic = clip.get("graphic", scene.get("graphic"))
        if graphic:
            rect(74, 641, 932, 702, (9, 23, 40, 227), 32)
            rect(98, 668, 884, 650, (17, 38, 59, 245), 25)
            top, bottom = graphic.get("labels", ["นาฬิกาบนยาน", "นาฬิกาบนโลก"])
            message = graphic.get("message", "เปรียบเทียบตามผู้สังเกต")
            graphic_type = graphic.get("kind", "clocks")
            text(message, 540, 728, 815, 44, 30, pale, 2, True)
            if graphic_type == "clocks":
                for x, a, hue in ((348, .23, highlight), (731, .72, (245, 186, 125, 255))):
                    rr, cy = 106, 1028
                    d.ellipse(tuple(round(n*s) for n in (x-rr,cy-rr,x+rr,cy+rr)), outline=hue, width=round(5*s))
                    for q in range(12):
                        phi = q * math.tau/12
                        inner, outer = rr-17, rr-3
                        d.line(tuple(round(n*s) for n in (x+inner*math.cos(phi),cy+inner*math.sin(phi),
                               x+outer*math.cos(phi),cy+outer*math.sin(phi))), fill=hue, width=round(3*s))
                    for phi, length in ((-1.57, 44), (a*math.tau-1.57, 74)):
                        d.line(tuple(round(n*s) for n in (x,cy,x+length*math.cos(phi),cy+length*math.sin(phi))),
                               fill=hue,width=round(7*s))
                text(top, 348, 1203, 338, 34, 23, highlight, 1, True)
                text(bottom, 731, 1203, 338, 34, 23, (245, 186, 125, 255), 1, True)
            else:
                # Original two-path schematic, deliberately not a simulated orbit plot.
                rect(190, 955, 700, 6, (53, 103, 135, 255), 3)
                rect(275, 1095, 530, 6, (53, 103, 135, 255), 3)
                d.ellipse(tuple(round(n*s) for n in (491,940,589,1038)), fill=(11, 12, 20, 255), outline=highlight, width=round(5*s))
                for y, hue, x in ((955, highlight, 285), (1095, (245,186,125,255), 676)):
                    d.polygon([(round(px*s),round(py*s)) for px,py in ((x,y-24),(x+58,y),(x,y+24),(x+12,y))], fill=hue)
                text(top, 540, 1155, 815, 33, 22, highlight, 1, True)
                text(bottom, 540, 1212, 815, 33, 22, (245, 186, 125, 255), 1, True)
        rect(69, 1506, 942, 185, (8, 16, 28, 218), 27)
        rect(70, 1524, 7, 149, highlight, 3)
        text(scene["caption"], 97, 1540, 886, 48, 37, pale, 2, weight=font)
        text(clip.get("credit", ""), 74, 1752, 936, 24, 19, (185, 212, 224, 248), 2, weight=font)
    im.save(path)


def render_clip(source, clip, style, shape, frames, fps, overlay, output):
    width, height = shape
    vf = f"fps={fps},setsar=1,format=yuv420p"
    treatment = ""
    grade = clip.get("grade", "color")
    if grade == "mono":
        treatment = ",eq=contrast=1.05:brightness=-0.045:saturation=0"
    elif grade not in ("color", "warm", "cool"):
        raise ValueError(f"Unknown grade {grade!r}")
    elif grade == "warm":
        treatment = ",eq=contrast=1.04:saturation=1.06,colorbalance=rs=0.023:bs=-0.024"
    elif grade == "cool":
        treatment = ",eq=contrast=1.06:saturation=0.87,colorbalance=bs=0.016:rs=-0.018"
    fit = clip.get("fit", "contain" if style == "brand" else "cover")
    if fit == "contain":
        fg_height = round(height * .46 / 2) * 2
        small_w, small_h = width//3, height//3
        shift = round(height * (.04 if style == "brand" else -.05))
        graph = (
            f"[0:v]{vf}{treatment},split[fg0][bg0];[bg0]scale={small_w}:{small_h}:force_original_aspect_ratio=increase,"
            f"crop={small_w}:{small_h},boxblur=10:1,eq=brightness=-0.13:saturation=0.80,"
            f"scale={width}:{height}[bg];[fg0]scale={width}:{fg_height}:force_original_aspect_ratio=decrease:"
            f"force_divisible_by=2[fg];[bg][fg]overlay=x=(W-w)/2:y=(H-h)/2+({shift})[base]"
        )
    elif fit == "cover":
        frac=clip.get("focus", [.5,.5])
        if not isinstance(frac, list) or len(frac)!=2:
            raise ValueError("clip.focus must contain horizontal and vertical fractions")
        x,y=(finite(v,"focus coordinate",0,1) for v in frac)
        graph=(f"[0:v]{vf},crop=w='trunc(min(iw,ih*9/16)/2)*2':h='trunc(min(ih,iw*16/9)/2)*2':"
               f"x='(iw-ow)*{x:.4f}':y='(ih-oh)*{y:.4f}'{treatment},scale={width}:{height}[base]")
    else:
        raise ValueError("clip.fit must be contain or cover")
    transition = clip.get("transition", "cut")
    if transition not in ("cut", "dip", "flash"):
        raise ValueError("clip.transition must be cut, dip or flash")
    graph += f";[base]tpad=stop_mode=clone:stop_duration={frames/fps:.8f}[padded]"
    if transition != "cut":
        graph += f";[padded]fade=t=in:s=0:n={min(5,frames)}:c={'0x42536A' if transition=='flash' else '0x101923'}[fade]"
    graph += f";[{'padded' if transition=='cut' else 'fade'}][1:v]overlay=eof_action=repeat:shortest=0,setsar=1[out]"
    cmd=["ffmpeg","-nostdin","-v","error","-y","-filter_complex_threads","1","-threads","1"]
    if source.suffix.lower() in (".jpg",".jpeg",".png",".webp"):
        cmd+= ["-framerate",str(fps)]
    else:
        cmd += ["-ss", str(finite(clip.get("start",0),"clip.start",0,18000))]
    cmd += ["-i",str(source),"-i",str(overlay),"-filter_complex",graph,"-map","[out]","-an",
            "-frames:v",str(frames),"-r",str(fps),"-c:v","libx264","-threads","1","-preset","veryfast",
            "-crf","19","-pix_fmt","yuv420p","-fps_mode","cfr",str(output)]
    run(cmd)


def main(style):
    parser=argparse.ArgumentParser(description=f"Render the workshop {style} short from local media")
    parser.add_argument("project",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    project=args.project.resolve()
    output=args.output.resolve()
    cfg=json.loads(project.read_text(encoding="utf-8-sig"))
    if not features.check("raqm"):
        raise ValueError("Install Pillow with RAQM for Thai text layout")
    base=project.parent
    width=cfg.get("width",1080)
    height=cfg.get("height",1920)
    fps=cfg.get("fps",30)
    if type(width) is not int or type(height) is not int or not 360<=width<=1080 or width%6 or width*16!=height*9 or fps not in (24,25,30):
        raise ValueError("Use a 9:16 canvas from 360 to 1080 pixels wide, and 24, 25 or 30 fps")
    font=media_path(cfg.get("font",str(FONT_ROOT/"Kanit-SemiBold.ttf")),base)
    bold=media_path(cfg.get("font_bold",str(FONT_ROOT/("NotoSerifThai-Bold.ttf" if style=="brand" else "NotoLoopedThai-Bold.ttf"))),base)
    scenes=cfg["scenes"]
    top_caps=cfg.get("captions")
    if not isinstance(scenes,list) or not scenes or len(scenes)>96:
        raise ValueError("Provide one to 96 scenes")
    if top_caps is not None and (not isinstance(top_caps,list) or len(top_caps)!=len(scenes)):
        raise ValueError("captions must have one entry per scene")
    ready=[]
    prior=0
    for n,scene in enumerate(scenes):
        if top_caps is not None:
            scene={**scene,"caption":top_caps[n]}
        if not isinstance(scene.get("caption"),str) or not scene["caption"].strip():
            raise ValueError(f"Scene {n+1} needs a text caption")
        scene_frames=round(finite(scene.get("duration",5),"scene.duration",1,60)*fps)
        clips=scene.get("clips",[])
        if not isinstance(clips,list) or not clips:
            raise ValueError(f"Scene {n+1} needs local clips")
        seconds=[finite(c.get("duration",scene_frames/fps),"clip.duration",1/fps,60) for c in clips]
        if abs(sum(seconds)-scene_frames/fps)>.5/fps:
            raise ValueError(f"Clip lengths in scene {n+1} must add up to its frame duration")
        boundaries=[0,*(round(t*fps) for t in accumulate(seconds[:-1])),scene_frames]
        lengths=[end-start for start,end in zip(boundaries,boundaries[1:])]
        if any(length<=0 for length in lengths):
            raise ValueError(f"Every clip in scene {n+1} must have at least one frame")
        for c,frames in zip(clips,lengths):
            ready.append((scene,c,media_path(c.get("src"),base),frames,n))
        prior+=scene_frames
    if "duration" in cfg and abs(finite(cfg["duration"],"duration",1,3600)-prior/fps)>.0005:
        raise ValueError("Scene durations do not match project.duration")
    narration=media_path(cfg["narration"],base) if cfg.get("narration") else None
    if narration:
        meta=json.loads(run(["ffprobe","-v","error","-select_streams","a:0","-show_entries",
                             "stream=duration:format=duration","-of","json",str(narration)]))
        if not meta.get("streams"):
            raise ValueError("Narration has no audio stream")
        try:
            audio_seconds=float(meta["streams"][0].get("duration") or meta["format"]["duration"])
        except (KeyError,TypeError,ValueError) as exc:
            raise ValueError("Could not determine the narration duration") from exc
        if not math.isfinite(audio_seconds) or audio_seconds>prior/fps+1/fps:
            raise ValueError("Fit the narration to the video timeline before attaching it")
    if output.suffix.lower()!=".mp4" or output in {x[2] for x in ready} or output==narration:
        raise ValueError("Choose an MP4 output distinct from all source files")
    output.parent.mkdir(parents=True,exist_ok=True)
    scratch=Path(cfg.get("scratch",os.environ.get("TMPDIR",str(output.parent)))).resolve()
    scratch.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(prefix=f"{style}-",dir=scratch) as temp:
        directory=Path(temp)
        segments=[]
        for idx,(scene,clip,src,frames,n) in enumerate(ready):
            name=f"segment-{idx:03d}.mp4"
            overlay=directory/"overlay.png"
            make_overlay(overlay,style,scene,clip,(width,height),font,bold)
            render_clip(src,clip,style,(width,height),frames,fps,overlay,directory/name)
            segments.append(f"file '{name}'\nduration {frames/fps:.9f}\n")
            print(f"{style} {idx+1}/{len(ready)} · scene {n+1}",flush=True)
        (directory/"join.txt").write_text("".join(segments),encoding="utf-8")
        stage=directory/"complete.mp4"
        cmd=["ffmpeg","-nostdin","-v","error","-y","-f","concat","-safe","1","-i","join.txt"]
        if narration:
            cmd += ["-i",str(narration),"-map","0:v:0","-map","1:a:0","-af","apad",
                    "-c:a","aac","-b:a","160k","-t",f"{prior/fps:.8f}"]
        else:
            cmd += ["-map","0:v:0","-an"]
        cmd += ["-c:v","copy","-movflags","+faststart",str(stage)]
        run(cmd,cwd=directory)
        info=json.loads(run(["ffprobe","-v","error","-select_streams","v:0","-show_entries",
                             "stream=width,height,nb_frames","-of","json",str(stage)]))["streams"][0]
        if (info["width"],info["height"],int(info["nb_frames"]))!=(width,height,prior):
            raise ValueError(f"Wrong dimensions or frame count in the render: {info}")
        with TemporaryDirectory(prefix=".workshop-video-",dir=output.parent) as transfer:
            pending=Path(transfer)/output.name
            shutil.copyfile(stage,pending)
            pending.replace(output)
    print(f"{output} · {prior/fps:.3f}s · {width}×{height} · {fps}fps",flush=True)
