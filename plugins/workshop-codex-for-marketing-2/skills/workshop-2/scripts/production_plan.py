"""Bind the chosen direction to the prepared project. Editorial review remains a human/agent step."""
from __future__ import annotations
from pathlib import Path
from functools import lru_cache
import hashlib, json
from catalog import RECIPES,GALLERY,CAT
from omni_runtime import digest

def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))

def template(direction):
    return {
        'selection':direction.copy(),
        'story':{'opening':'','turn':'','ending':''},
        'footage':'','edit':'',
    }

@lru_cache(maxsize=32)
def menu_pixels(path,mtime):
    from PIL import Image
    with Image.open(path) as im:
        return (im.size,hashlib.sha256(im.convert('RGB').tobytes()).digest())

def check_stills(root, files):
    stills=[root/name for name in set(files) if Path(name).suffix.lower() in {'.jpg','.jpeg','.png','.webp'}]
    if not stills:return
    from PIL import Image
    menus={menu_pixels(p,p.stat().st_mtime_ns) for p in GALLERY.glob('*.jpg')}
    for path in stills:
        with Image.open(path) as im:
            if im.size in {s for s,_ in menus} and (im.size,hashlib.sha256(im.convert('RGB').tobytes()).digest()) in menus:
                raise ValueError('ภาพตรงกับภาพเมนูที่ห้ามใช้ทำคลิปใหม่ '+path.name)

def check_plan(root,sel,rows):
    code=sel['visual']
    if not isinstance(sel.get('topic'),str) or not sel['topic'].strip():
        raise ValueError('ระบุหัวข้อใน direction.json')
    path=root/'plan.json'
    if not path.is_file():
        raise ValueError('โปรเจกต์เดิมยังไม่มี plan.json ให้สร้างตาม SKILL.md โดยเก็บงานเดิมไว้')
    plan=read(path)
    if not isinstance(plan,dict) or plan.get('selection')!=sel:
        raise ValueError('ตัวเลือกหรือหัวข้อไม่ตรงกับ plan.json ให้วางแผนตามตัวเลือกล่าสุดก่อน')
    story=plan.get('story')
    if not isinstance(story,dict):
        raise ValueError('ต้องวางโครงเรื่องใน plan.json')
    parts=[story.get(k) for k in ('opening','turn','ending')]+[plan.get('footage'),plan.get('edit')]
    if not all(isinstance(a,str) and a.strip() for a in parts):
        raise ValueError('กรอกบทเปิด จุดเปลี่ยน ตอนจบ เหตุผลเลือกภาพ และจังหวะตัดใน plan.json ก่อนเริ่มพากย์')
    project=read(root/'project.json')
    model=read(RECIPES/(code+'.json'))
    original=model.get('captions') or [x['caption'] for x in model['scenes']]
    norm=lambda x:''.join(x.replace('|','').split())
    ref={norm(x) for x in original}
    if any(norm(row['caption']) in ref for row in rows):
        raise ValueError('ยังมีบทสาธิต '+code+' ใน project.json ปรับเนื้อหาให้ตรงกับหัวข้อที่ขอ')
    path=root/'sources.md'
    if not path.is_file() or not any(
            ln.strip() and not ln.lstrip().startswith('#') and 'ชื่อไฟล์' not in ln
            and ln.strip().strip(' |-:') for ln in path.read_text(encoding='utf-8-sig').splitlines()):
        raise ValueError('กรอกที่มาและสิทธิ์จริงใน sources.md รวมถึงกรณีวาดเองหรือใช้ข้อมูลสมมติ')
    return {'selection':sel,'applied':{d:CAT[sel[d]][d] for d in ('story','visual','footage','edit')},
            'sha256':{name:digest(root/name) for name in ('direction.json','project.json','plan.json','sources.md')}}
