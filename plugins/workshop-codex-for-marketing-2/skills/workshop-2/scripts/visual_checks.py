"""Check the selected renderer's inputs before starting local speech synthesis."""
from __future__ import annotations

from itertools import accumulate
import json
import math
from pathlib import Path
import subprocess

STILLS = {'.jpg', '.jpeg', '.png', '.webp'}


def number(value, name, lo=0, hi=math.inf):
    if type(value) not in (int, float) or not lo <= value <= hi or not math.isfinite(value):
        raise ValueError(f'ตรวจค่า {name}')
    return value


def source_length(path):
    """Use video timestamps, never a container duration extended by an audio track."""
    if path.suffix.lower() in STILLS:
        from PIL import Image
        with Image.open(path) as image:
            image.verify()
        return None

    cmd = ['ffprobe', '-v', 'error', '-select_streams', 'v:0']
    result = subprocess.run([*cmd, '-of', 'json', '-show_entries', 'stream=duration,width,height', str(path)],
                            capture_output=True, check=False)
    if result.returncode:
        raise ValueError(f'เปิดวิดีโอไม่ได้ {path.name}')
    streams = json.loads(result.stdout).get('streams')
    if not streams or not streams[0].get('width') or not streams[0].get('height'):
        raise ValueError(f'ไม่มีภาพวิดีโอใน {path.name}')
    duration = streams[0].get('duration')
    if duration in (None, 'N/A'):
        # WebM often has no per-stream duration. Read packet timestamps without decoding.
        args = [*cmd, '-of', 'csv=p=0', '-show_entries', 'packet=pts_time,duration_time', str(path)]
        first, last = math.inf, -math.inf
        with subprocess.Popen(args, stdout=subprocess.PIPE, text=True) as packets:
            for line in packets.stdout:
                fields = line.strip().split(',')
                if len(fields) < 2 or fields[0] == 'N/A':
                    continue
                t = float(fields[0])
                first = min(first, t)
                last = max(last, t + (0 if fields[1] == 'N/A' else float(fields[1])))
        if packets.returncode or last <= first:
            raise ValueError(f'ตรวจความยาววิดีโอไม่ได้ {path.name}')
        duration = last - first
    return number(float(duration), f'ความยาว {path.name}')


def check_ab(project, check_clip):
    # Mirror _ab_video.main: round cumulative boundaries, not each fractional clip.
    fps = project.get('fps', 30)
    width, height = project.get('width', 1080), project.get('height', 1920)
    if (type(width) is not int or type(height) is not int or not 360 <= width <= 1080
            or width % 6 or width*16 != height*9 or fps not in (24, 25, 30)):
        raise ValueError('A/B ใช้ภาพแนวตั้ง 9:16 กว้าง 360–1080 พิกเซล และ 24, 25 หรือ 30 fps')
    total = 0
    for i, scene in enumerate(project['scenes'], 1):
        frames = round(number(scene['duration'], 'duration', 1, 60) * fps)
        total += frames
        clips = scene['clips']
        durations = [number(c.get('duration', frames/fps), 'clip.duration', 1/fps, 60) for c in clips]
        if not clips or abs(sum(durations) - frames/fps) > .5/fps:
            raise ValueError(f'ฉาก {i} ผลรวมเวลา clips ไม่ตรงกับเวลาฉาก')
        bounds = [0, *(round(t*fps) for t in accumulate(durations[:-1])), frames]
        for clip, left, right in zip(clips, bounds, bounds[1:]):
            if right <= left:
                raise ValueError(f'ฉาก {i} คลิปต้องมีอย่างน้อยหนึ่งเฟรม')
            if clip.get('speed', 1) != 1:
                raise ValueError(f'ฉาก {i} A/B ไม่รองรับการเปลี่ยน speed ของคลิป')
            start = number(clip.get('start', 0), 'clip.start', 0, 18000)
            check_clip(clip, i, start + (right-left)/fps)
    if total != 60*fps:
        raise ValueError('จำนวนเฟรม A/B ไม่ครบ 60 วินาที')


def check_opencv(root, project, key):
    """D seeks to a start frame, E reads an interpolated source clock with holds/replays."""
    import cv2
    if key == 'D':
        from viral import validate
        for scene in project['scenes']:
            number(scene.get('startAt'), 'startAt')
            number(scene.get('speed'), 'speed')
        validate(project, root)
        shots = project['scenes']
    else:
        from football import Play, at
        for shot in project['shots']:
            if not shot.get('clock'):
                raise ValueError('E ต้องมี clock สำหรับแต่ละช็อต')
            for t, s in shot['clock']:
                number(t, 'clock', 0, 60)
                number(s, 'เวลาในฟุตเทจ')
        Play(root / 'project.json')  # Validate shot continuity, camera and tracking keyframes.
        shots = project['shots']
    # Decode only the furthest requested frame of each file using the actual backend.
    for name in dict.fromkeys(s['src'] for s in shots):
        video = cv2.VideoCapture(str(root / name))
        try:
            fps = video.get(cv2.CAP_PROP_FPS)
            if not video.isOpened() or not math.isfinite(fps) or fps <= 0 or Path(name).suffix.lower() in STILLS:
                raise ValueError(f'เปิดฟุตเทจไม่ได้ {name}')
            last = -1
            for shot in shots:
                if shot['src'] != name:
                    continue
                if key == 'D':
                    t = (round(shot['duration'] * 30) - 1) / 30
                    end = round(shot['startAt'] * fps) + int(t * fps * shot['speed'])
                else:
                    clock = shot['clock']
                    end = max((round(at(clock, j/30)[0] * fps) for j in range(1800)
                               if clock[0][0] <= j/30 < clock[-1][0]), default=-1)
                last = max(last, end)
            if last < 0 or not video.set(cv2.CAP_PROP_POS_FRAMES, last) or not video.read()[0]:
                raise ValueError(f'ฟุตเทจ {name} ไม่ถึงเฟรมที่ต้องใช้ เวลาประมาณ {last/fps:.3f} วินาที')
        finally:
            video.release()


def check_map(root, project):
    if not project.get('land'):
        raise ValueError('C ต้องระบุไฟล์แผ่นดิน land')
    from map_history import Atlas
    try:
        atlas = Atlas(root / 'project.json')
        atlas.frame(0)
    except Exception as exc:
        # Dependencies raise different exceptions for broken GIS layers and missing ZIP members.
        raise ValueError(f'ตรวจไฟล์แผนที่ C และกรอบภูมิภาค ({type(exc).__name__}) {exc}') from exc


def validate_visual(root, project, key):
    lengths = {}

    def check_clip(clip, index, end):
        if not clip.get('src'):
            raise ValueError(f'ฉาก {index} ต้องระบุ src')
        path = root / clip['src']
        if path not in lengths:
            lengths[path] = source_length(path)
        available = lengths[path]
        if available is not None and end > available + 1e-5:
            raise ValueError(f'ฉาก {index} ฟุตเทจ {path.name} สั้นเกินไป ต้องถึง {end:.3f} วินาที มี {available:.3f}')

    if key in 'AB':
        return check_ab(project, check_clip)
    width, height = (1920, 1080) if key in 'CG' else (1080, 1920)
    fps = 24 if key == 'H' else 30
    for name, expected in [('width', width), ('height', height), ('fps', fps)]:
        if project.get(name, expected) != expected:
            raise ValueError(f'ภาพ {key} ใช้ {name} = {expected}')
    if key == 'C':
        return check_map(root, project)
    if key in 'DE':
        return check_opencv(root, project, key)
    if key == 'F':
        if sum(round(s['duration'] * fps) for s in project['scenes']) != 1800:
            raise ValueError('F ต้องมี 1800 เฟรม')
        for i, scene in enumerate(project['scenes'], 1):
            if scene.get('src'):
                raise ValueError(f'ฉาก {i} ภาพ F วาดกราฟจาก old และ new และไม่แสดงไฟล์ src')
            for field in ('old', 'new'):
                try:
                    value = float(scene[field])
                except (TypeError, ValueError, KeyError):
                    raise ValueError(f'ฉาก {i} ตรวจตัวเลข {field}') from None
                if isinstance(scene[field], bool) or not 0 <= value < 1e12:
                    raise ValueError(f'ฉาก {i} {field} ต้องไม่ติดลบและน้อยกว่า 10¹²')
        return

    # G/H use rounded absolute boundaries in sea_picture._timeline.
    from film import check_src
    start = 0
    for i, scene in enumerate(project['scenes'], 1):
        stop = start + scene['duration']
        frames = round(stop*fps) - round(start*fps)
        start = stop
        if key == 'G' and scene.get('graphic') == 'orbit':
            number(scene.get('angle'), f'angle ฉาก {i}', -math.inf)
            if scene.get('src'):
                raise ValueError(f'ฉาก {i} เลือก graphic orbit หรือ src อย่างใดอย่างหนึ่ง')
            continue
        if not scene.get('src'):
            raise ValueError(f'ฉาก {i} ต้องระบุ src')
        check_src(root, scene['src'])
        seek = number(scene.get('startAt', 0), 'startAt')
        speed = number(scene.get('speed', 1), 'speed')
        if not speed:
            raise ValueError(f'ฉาก {i} speed ต้องมากกว่าศูนย์')
        check_clip(scene, i, seek + frames * speed / fps)
