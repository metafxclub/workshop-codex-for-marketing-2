"""Run the verified one-map frame exporter with the current Workshop Canvas story."""
from __future__ import annotations
import argparse, hashlib, importlib.util, subprocess, sys, tempfile
from pathlib import Path

PIN = {
    'engine/shoot.py':'f75f8e27acc0a12c9042aea18aff39f8d09506637979ad89f7cb1263c95d9724',
    'tools/compat.py':'6dd83bd033a2f1b76610cbce827900d79336a83a1f011903cfd62a3cfefb49da'
}

def reviewed_sources(engine):
    verified = {}
    for name, digest in PIN.items():
        data=(engine/name).read_bytes().replace(b'\r\n',b'\n')
        if hashlib.sha256(data).hexdigest()!=digest:
            raise ValueError('ไม่รู้จักรุ่นตัวส่งออกแผนที่ '+name)
        verified[name]=data
    if importlib.util.find_spec('playwright') is None:
        raise ValueError('เพิ่ม playwright ใน Python ตัดต่อเพื่อต่อกับเอนจินแผนที่เดิม')
    return verified

def run_native(engine,project,out,preview=None):
    from map_history import export_page
    if out.exists() or out.suffix.lower()!=('.mp4' if preview is None else '.jpg'):
        raise ValueError('เลือกชื่อไฟล์ใหม่ .mp4 หรือ .jpg สำหรับภาพตัวอย่าง')
    if preview is not None and not 0<=preview<60:
        raise ValueError('เลือกวินาทีตั้งแต่ 0 ถึงก่อน 60')
    original=reviewed_sources(engine)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        root=Path(tmp).resolve()
        for name,raw in original.items():
            (root/name).parent.mkdir(exist_ok=True)
            (root/name).write_bytes(raw)
        page=export_page(project)
        api="""window.ready.then(()=>{
        document.getElementById('atlas').id='c';
        window.renderAt=scene;
        window.DUR=60;
        window.READY=true;
        });"""
        page=page.replace('</script></body></html>',api+'</script></body></html>')
        (root/'engine/index.html').write_text(page,encoding='utf8')
        loader="""import sys
sys.path.insert(0, sys.argv[1])
import shoot
if len(sys.argv)==4:
    shoot.stills('workshop2',sys.argv[2],[sys.argv[3]])
else:
    shoot.video('workshop2',sys.argv[2],1,1920)
"""
        path=root/('stills' if preview is not None else 'film.mp4')
        cmd=[sys.executable,'-I','-B','-X','utf8','-c',loader,str(root/'engine'),str(path)]
        if preview is not None:cmd.append(str(float(preview)))
        subprocess.run(cmd,cwd=root,check=True)
        if preview is not None:
            path=next(path.glob('*.jpg'))
        path.replace(out)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('engine',type=Path)
    p.add_argument('project',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--preview',type=float)
    a=p.parse_args()
    run_native(a.engine.resolve(),a.project.resolve(),a.output.resolve(),a.preview)
