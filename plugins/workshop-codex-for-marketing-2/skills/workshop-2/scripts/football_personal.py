"""Optional private adapter for E. A separately supplied renderer draws the frames.

Use run_native(engine, project, out) for the 60 second silent MP4. For a still:
python football_personal.py ENGINE PROJECT.json FRAME.png --preview 3.6

The external engine owns full-height cropping, grading, neon labels and the grey
freeze. Only horizontal framing transfers. Workshop coordinates supply the
manual masks, ball, arrow and text. No original examples, models or audio load.
"""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from types import ModuleType

import cv2 as cv
import numpy as np
import PIL
from PIL import Image, ImageDraw, ImageEnhance, ImageFont

from football import FONTS, FPS, GREEN, RED, W, H, Play, at, local, source

PIN = 'ff48834447e5dd478ddce0a8f34ed43cef0bcb9c977cc6b5bae0b23fa09e9ff4'
PX = 1920 / 352
PY = 1080 / 198


def reviewed_sources(engine: Path) -> dict[str, bytes]:
    """Accept the installation or its engine subfolder. Only render.py is read."""
    engine = Path(engine).resolve()
    root = engine / 'engine' if (engine / 'engine').is_dir() else engine
    name = root / 'render.py'
    if not name.is_file() or name.is_symlink() or name.stat().st_size > 100_000:
        raise ValueError('ไม่พบ engine/render.py ของตัวตัดต่อฟุตบอลที่ตรวจแล้ว')
    data = name.read_bytes().replace(b'\r\n', b'\n')
    if hashlib.sha256(data).hexdigest() != PIN:
        raise ValueError('ไม่รู้จักรุ่นของตัวตัดต่อฟุตบอล โปรดตรวจโค้ดก่อนใช้')
    return {'engine/render.py': data}


def _inspect(path):
    cap = source(path)
    try:
        if (cap.get(cv.CAP_PROP_FRAME_WIDTH), cap.get(cv.CAP_PROP_FRAME_HEIGHT)) != (1920, 1080):
            raise ValueError(f'ตัวตัดต่อภายนอกต้องการฟุตเทจ 1920 × 1080 ตรวจ {path.name}')
        fps = cap.get(cv.CAP_PROP_FPS)
        frames = cap.get(cv.CAP_PROP_FRAME_COUNT)
        if not (0 < fps <= 240 and frames > 1):
            raise ValueError(f'ตรวจอัตราเฟรมของ {path.name}')
        return (frames - 1) / fps
    finally:
        cap.release()


def _convert(folder: Path, project: Path):
    """Build data-only camera and head tracks in a private scratch directory."""
    p = Play(project).p
    root = project.resolve().parent
    gray = float(p.get('gray', 60))
    if not p['shots'][-1]['clock'][0][0] < gray <= 60:
        raise ValueError('เวลาเริ่มจบขาวดำต้องอยู่ในช็อตสุดท้าย')
    files = {}
    config = ModuleType('clip')
    config.SHOTS = []
    config.DUR = 60
    config.SRC_DIR = str(folder / 'src')
    config.EXPOSURE_FLASH = p.get('punches', [])
    (folder / 'src').mkdir()
    (folder / 'trk').mkdir()
    for i, shot in enumerate(p['shots']):
        media = local(root, shot['src'], {'.mov','.m4v','.mp4','.mkv','.webm'})
        if media not in files:
            ident = f'm{len(files):03}'
            limit = _inspect(media)
            files[media] = ident, limit
            # Engine resolves a source ID as <SRC_DIR>/<id>.mp4 on every platform.
            staged = folder / 'src' / (ident+'.mp4')
            try:
                os.link(media, staged)
            except OSError:
                shutil.copyfile(media, staged)
        ident, limit = files[media]
        clock = shot['clock']
        segs = []
        for (ta, sa), (tb, sb) in zip(clock, clock[1:]):
            if not 0 <= sa <= sb <= limit:
                raise ValueError(f'เวลาต้นทางของช็อต {i+1} เกินภาพที่มีหรือย้อนทิศ')
            if ta < gray:
                segs.append((ta, min(tb, gray), sa, at(clock, min(tb, gray))[0]))
        # This editor interpolates its camera in source time; hold on repeated times.
        centers = []
        for ta, tb, sa, sb in segs:
            for t in np.linspace(ta, tb, max(2, math.ceil((tb-ta)*8)+1)):
                pos = at(clock, float(t))[0]
                if not centers or pos > centers[-1][0]:
                    centers.append((pos, PX*at(shot['camera'], float(t), True)[0]))
        tags = []
        for key, tint in [('hero', GREEN), ('rival', RED)]:
            if key not in shot:
                continue
            name, track = shot[key]
            left = max(track[0][0], segs[0][2])
            right = min(track[-1][0], segs[-1][3])
            if right <= left:
                continue
            if not isinstance(name, str) or not 1 <= len(name) <= 48:
                raise ValueError('โปรดใช้ป้ายผู้เล่นสั้น ๆ')
            stem = f't{i:03}_{key}'
            rows = []
            count = max(2, math.ceil((right-left)*60)+1)
            if count > 7200:
                raise ValueError('ตรวจช่วงเวลาคีย์เฟรมผู้เล่น')
            for ts in np.linspace(left, right, count):
                x, y = at(track, float(ts))
                # Only the head positions are consumed. No detector boxes are claimed.
                rows.append([float(ts), PX*x, PY*y, PX*x, PY*y, 0., 0.])
            (folder / 'trk' / (stem+'.json')).write_text(json.dumps({'rows': rows}),encoding='utf-8')
            # Full-height cropping can put a head too near an edge for a label.
            # Limit tag windows instead of clamping a pointer to an off-screen player.
            begin = None
            for n, (ts, x, y, *_) in enumerate(rows):
                center = at(centers, ts)[0]
                visible = 22*PY <= y < 145*PY and abs(x-center) < 286
                if visible and begin is None:
                    begin = ts
                if begin is not None and (not visible or n == len(rows)-1):
                    stop = ts if visible else rows[n-1][0]
                    if stop-begin >= .12:
                        tags.append({'file':stem,'label':name,'col':tint,'a':begin,'b':stop})
                    begin = None
        config.SHOTS.append({'src':ident,'segs':segs,'cxk':centers,'tags':tags})
    if gray < 60:
        last = config.SHOTS[-1]
        end = last['segs'][-1][-1]
        config.SHOTS.append({'src':last['src'], 'segs':[(gray,60,end,end)],
                             'endcard':True, 'grayfade':.4})
    return p, config


def _open(folder, engine, project):
    # Executed in a fresh child. None of the user's module paths or clip.py files
    # are placed on sys.path. The only staged Python is the verified byte stream.
    code = reviewed_sources(engine)['engine/render.py']
    entry = folder / 'engine' / 'render.py'
    entry.parent.mkdir()
    entry.write_bytes(code)
    thai = FONTS / 'Kanit-SemiBold.ttf'
    bundled = folder / 'assets' / 'fonts' / 'ArchivoBlack-Regular.ttf'
    bundled.parent.mkdir(parents=True)
    shutil.copyfile(thai, bundled)
    p, config = _convert(folder, project)
    os.environ['PROJ'] = str(folder)
    sys.modules['clip'] = config
    sys.argv[:] = [str(entry), 'silent.mp4']
    spec = importlib.util.spec_from_file_location('private_football_frames', entry)
    renderer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(renderer)
    return p, renderer


def _frame(p, renderer, t, fonts):
    picture = renderer.frame_at(t)
    brightness = renderer.exposure(t)
    if brightness:
        picture = ImageEnhance.Brightness(picture).enhance(1+brightness)
    index = next(i for i,s in enumerate(p['shots']) if t<s['clock'][-1][0])
    shot = p['shots'][index]
    mapped = renderer.SHOTS[index]
    draw = ImageDraw.Draw(picture, 'RGBA')
    if t < p.get('gray', 60):
        ts = renderer.src_time(mapped, t)
        cx = renderer.cx_for(mapped, ts)
        def xy(x,y):
            return (round(W/2+(x*PX-cx)*W/renderer.CW), round(y*PY*H/1080))
        hold = shot.get('hold')
        if hold and hold[0] <= t < hold[1]:
            polygon = [xy(*pt) for pt in hold[2]]
            draw.polygon(polygon, fill=GREEN+(64,), outline=GREEN, width=5)
        ball = shot.get('ball')
        if ball and ball[0][0] <= ts <= ball[-1][0]:
            x,y = xy(*at(ball, ts))
            r = 120
            for arc in range(4):
                a = arc*90+t*25
                draw.arc((x-r,y-r,x+r,y+r),a,a+60,fill=GREEN,width=5)
        arrow = shot.get('arrow')
        if arrow and arrow[0] <= t < arrow[1]:
            x,y = xy(*arrow[2:4])
            u,v = xy(*arrow[4:6])
            a = math.atan2(v-y,u-x)
            draw.line((x,y,u,v),fill=GREEN,width=8)
            ends = [(u-36*math.cos(a+k),v-36*math.sin(a+k)) for k in (-.58,.58)]
            draw.polygon([(u,v)]+ends,fill=GREEN)
    for k in range(170):
        draw.rectangle((0,1410+3*k,W,1412+3*k), fill=(4,14,20,round(220*k/169)))
    chapter = min(9, int(t//6))
    for text,font,y,color in [(p['kickers'][chapter],fonts[0],1630,GREEN),(p['headlines'][chapter],fonts[1],1724,'white')]:
        if draw.textlength(text,font=font)>935:
            raise ValueError(f'ป้ายช่วงที่ {chapter+1} ยาวเกินกรอบตัวตัดต่อภายนอก')
        draw.text((73,y),text,anchor='lm',font=font,fill=color,stroke_width=2,stroke_fill=(4,14,20))
    return picture


def _worker(engine, project, out, preview):
    if out.exists() or out.is_symlink():
        raise FileExistsError(out)
    out.parent.mkdir(parents=True,exist_ok=True)
    if preview is not None and not (0<=preview<60 and out.suffix.lower()=='.png'):
        raise ValueError('--preview ใช้เวลา 0 ถึงก่อน 60 วินาที และชื่อไฟล์ PNG')
    if preview is None and out.suffix.lower()!='.mp4':
        raise ValueError('ตั้งชื่อไฟล์วิดีโอเป็น MP4')
    with tempfile.TemporaryDirectory() as tmp:
        p, renderer = _open(Path(tmp),engine,project)
        fonts = [ImageFont.truetype(str(FONTS/'Kanit-SemiBold.ttf'),size) for size in (49,92)]
        try:
            if preview is not None:
                _frame(p,renderer,preview,fonts).save(out)
                return
            cmd = ['ffmpeg','-nostdin','-v','error','-n','-f','rawvideo','-pix_fmt','rgb24',
                   '-s','1080x1920','-r','30','-i','pipe:0','-an','-filter_threads','1',
                   '-c:v','libx264','-preset','veryfast','-crf','18','-pix_fmt','yuv420p',
                   '-threads','1','-movflags','+faststart',str(out)]
            with subprocess.Popen(cmd,stdin=subprocess.PIPE) as proc:
                for i in range(FPS*60):
                    proc.stdin.write(_frame(p,renderer,i/FPS,fonts).tobytes())
                proc.stdin.close()
                if proc.wait():
                    raise RuntimeError('FFmpeg เข้ารหัสภาพไม่สำเร็จ')
        finally:
            for reader in renderer.READ.values():
                reader.cap.release()


def _invoke(engine, project, out, preview=None):
    reviewed_sources(engine)
    env = dict(os.environ, PYTHONNOUSERSITE='1', PYTHONUTF8='1', OPENCV_FFMPEG_THREADS='1',
               OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1', OPENCV_FOR_THREADS_NUM='1')
    env['PYTHONPATH'] = os.pathsep.join(dict.fromkeys(
        str(Path(module.__file__).resolve().parents[1]) for module in (cv,np,PIL)))
    args = [sys.executable,'-B','-X','utf8',str(Path(__file__).resolve()),'--child',
            str(engine.resolve()),str(project.resolve()),str(out.absolute())]
    if preview is not None:
        args += ['--preview',str(preview)]
    with tempfile.TemporaryDirectory() as cwd:
        subprocess.run(args,cwd=cwd,env=env,check=True)


def run_native(engine: Path, project: Path, out: Path):
    """Render the user's local, verified installation into a silent E video."""
    _invoke(Path(engine),Path(project),Path(out))


if __name__ == '__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('engine',type=Path)
    ap.add_argument('project',type=Path)
    ap.add_argument('out',type=Path)
    ap.add_argument('--preview',type=float)
    ap.add_argument('--child',action='store_true',help=argparse.SUPPRESS)
    args=ap.parse_args()
    (_worker if args.child else _invoke)(args.engine,args.project,args.out,args.preview)
