"""Workshop Codex for Marketing 2. Direct a project, render visuals, align and mix."""
from __future__ import annotations
from pathlib import Path
import argparse,sys,json,subprocess as sp,os,shutil
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from catalog import CAT,CODES,SKILL,RECIPES,GALLERY,SAMPLES,select,brief
import omni_runtime as rt
from production_plan import template,check_plan,check_stills
from visual_checks import validate_visual

def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))
def save(path,data):
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf8')
def menu():
    print('![เมนูสารคดี A–H]('+(GALLERY/'board.jpg').as_uri()+')')
    print('[เลือกภาพ วิธีเล่า และดูคลิปตัวอย่าง]('+(GALLERY/'menu.html').as_uri()+')')
    print('[เลือกคู่ภาพและบท 64 คู่]('+(GALLERY/'menu.html').as_uri()+'#pairs)')
    print('[ฟังเสียงรวม]('+(SKILL/'assets/voices/OmniVoice-Reel.mp3').as_uri()+')')
    for key,c in CAT.items():
        link=(SAMPLES/(key+'.mp4')).as_uri()
        print(f"- [{key} · {c['name']}]({link})  {c['story']}")
    print('เลือกเพียง B เพื่อใช้ทั้งชุด หรือ เลือก B เล่าแบบ H ภาพ C ฟุตเทจ G ตัดแบบ A')
def outside(path):
    if path.is_relative_to(SKILL) or any((base/'.agents/plugins/marketplace.json').exists() for base in (path,*path.parents) if SKILL.is_relative_to(base)):
        raise ValueError('เก็บโปรเจกต์กับผลลัพธ์ไว้ภายนอกโฟลเดอร์ปลั๊กอิน')
def initialize(a):
    sel=select(a.style,a.story,a.visual,a.footage,a.edit,a.voice)
    if not a.topic.strip():raise ValueError('กรุณาระบุหัวข้อ')
    root=a.out.resolve()
    outside(root)
    if root.exists() and (not root.is_dir() or any(root.iterdir())):raise ValueError('เลือกโฟลเดอร์ใหม่เพื่อเก็บงานเดิมไว้')
    root.mkdir(parents=True,exist_ok=True);(root/'assets').mkdir()
    project=read(RECIPES/(sel['visual']+'.json'))
    direction=dict(topic=a.topic,**sel)
    save(root/'direction.json',direction)
    save(root/'plan.json',template(direction))
    (root/'brief.md').write_text(brief(sel,a.topic)+'\n',encoding='utf-8')
    for code in sorted(set(sel[k] for k in ('story','footage','visual','edit'))):
        shutil.copyfile(RECIPES/(code+'.md'),root/(code+'.md'))
    save(root/'project.json',project)
    (root/'sources.md').write_text('# ที่มาและสิทธิ์\n\n| ชื่อไฟล์ | เจ้าของ | URL | สิทธิ์ | ช่วงเวลา | ภาพจริงหรือจำลอง |\n|---|---|---|---|---|---|\n',encoding='utf8')
    print((root/'brief.md').read_text(encoding='utf8'))
    print('ไฟล์ตัวอย่างโครงสร้างอยู่ที่',root/'project.json','เปลี่ยนบทและสื่อก่อนเรนเดอร์')
def extract(data,code):
    if 'captions' in data and not isinstance(data['captions'],list):
        raise ValueError('captions ต้องเป็นรายการข้อความ')
    if code in 'CE':
        if data.get('lineFile'):raise ValueError('Use captions inside project.json for a single source of truth')
        lines=data['captions']
        if len(lines)!=10:raise ValueError('C/E use ten captions')
        return [(x,6) for x in lines]
    rows=data['scenes']
    if not isinstance(rows,list) or not all(isinstance(r,dict) for r in rows):
        raise ValueError('scenes ต้องเป็นรายการฉาก')
    if 'captions' in data:
        if len(data['captions'])!=len(rows):raise ValueError('captions count mismatch')
        if code in 'DFGH':
            # These renderers burn in scene.caption even when captions is present.
            def normalized(text):
                return ''.join(text.replace('|',' ').split()) if isinstance(text,str) else None
            for i,(caption,scene) in enumerate(zip(data['captions'],rows),1):
                if not normalized(caption) or normalized(caption)!=normalized(scene.get('caption')):
                    raise ValueError(f'ฉาก {i} captions ไม่ตรงกับ caption ที่ขึ้นจอ แก้ให้ตรงกันหรือใช้ caption รายฉากเท่านั้น')
        return [(t,r['duration']) for t,r in zip(data['captions'],rows)]
    return [(r['caption'],r['duration']) for r in rows]
def preflight(root):
    selection=read(root/'direction.json')
    key=selection['visual']
    for dim in ['style','story','visual','footage','edit']:
        if selection[dim] not in CAT:raise ValueError('Unrecognized selection '+dim)
    p=read(root/'project.json')
    if any(x in p for x in ('scratch','narration','font','font_bold')):
        raise ValueError('Use the Workshop 2 voice, fonts and temporary paths')
    if p.get('profile',None if key in 'GH' else key)!=key:raise ValueError('Profile mismatch. Select the JSON of the visual renderer.')
    if p.get('duration')!=60:raise ValueError('This workshop uses 60-second projects')
    lines=extract(p,key)
    for text,d in lines:
        if not isinstance(text,str) or not text.replace('|','').strip() or type(d) not in (int,float) or not .8<d<=30:
            raise ValueError('ตรวจข้อความและเวลาในแต่ละช่วง')
    if not lines or abs(sum(t for _,t in lines)-60)>.00001:raise ValueError('ภาพรวมกันต้องยาว 60 วินาที')
    if key in 'AB':
        if any(not isinstance(s.get('clips'),list) or not all(isinstance(c,dict) for c in s['clips']) for s in p['scenes']):
            raise ValueError('A/B ต้องมีรายการ clips ในแต่ละฉาก')
        files=[c.get('src') for a in p['scenes'] for c in a['clips']]
    elif key=='C':files=[p[f] for f in ('land','lakes','rivers','relief') if p.get(f)]
    elif key=='E':
        if not isinstance(p.get('shots'),list) or not p['shots'] or not all(isinstance(a,dict) for a in p['shots']):
            raise ValueError('E ต้องมีรายการ shots')
        files=[a.get('src') for a in p['shots']]
    else:files=[a['src'] for a in p['scenes'] if a.get('src')]
    if any(not isinstance(name,str) or not name.strip() for name in files):
        raise ValueError('ตรวจชื่อไฟล์ src ของแต่ละช็อต')
    bad=[]
    demo_hashes={rt.digest(v) for path in (SAMPLES,GALLERY) for v in path.glob('*') if v.suffix.lower() in {'.mp4','.jpeg','.jpg','.png'}}
    for name in sorted(set(files)):
        f=(root/name).resolve()
        if Path(name).is_absolute() or not f.is_relative_to(root.resolve()) or not f.is_file() or f.is_relative_to(SKILL) or rt.digest(f) in demo_hashes:bad.append(name)
    if bad:raise ValueError('ไม่มีไฟล์ในโปรเจกต์หรือเป็นสื่อจากเมนูที่ห้ามใช้ทำคลิปใหม่\n'+'\n'.join(bad))
    check_stills(root,files)
    validate_visual(root,p,key)
    rows=[]
    overrides=p.get('speech',{})
    if not isinstance(overrides,dict):raise ValueError('speech ต้องระบุเป็นรายฉาก')
    for i,(text,d) in enumerate(lines):
        ident=f'{i+1:02}'
        edit=overrides.get(ident,{})
        if not isinstance(edit,dict) or set(edit)-{'pauseBeforeMs','inferenceText','take','duration','mood','seed','variant'}:raise ValueError('Invalid speech control '+ident)
        pause=edit.get('pauseBeforeMs',220 if selection['edit']=='H' else 150)
        if type(pause) is not int or not 0<=pause<=10000:raise ValueError('ตรวจ pauseBeforeMs ฉาก '+ident)
        row=dict(id=ident,caption=text.replace('|',' '),pauseBeforeMs=pause,slotSeconds=d,duration=round(d-pause/1000-.24,3))
        row.update(edit)
        if type(row['duration']) not in (int,float) or not .4<=row['duration']<=30:raise ValueError('ตรวจเวลาเสียงฉาก '+ident)
        if row['duration']+pause/1000>d:raise ValueError('เสียงเกินช่วง '+ident)
        rows.append(row)
    if set(overrides)-{r['id'] for r in rows}:raise ValueError('Unknown speech scene')
    plan=dict(voice=selection['voice'],scenes=rows,seconds=60,tailMs=70,steps=16 if selection['voice']=='sea-clear-b' else 18)
    return selection,plan

def build(a,config):
    root=a.project.resolve()
    outside(root)
    sel,plan=preflight(root)
    audit=check_plan(root,sel,plan["scenes"])
    from tempfile import TemporaryDirectory
    from voice import load_plan
    with TemporaryDirectory() as tmp:
        path=Path(tmp)/'voice.json';save(path,plan);load_plan(path)
    code=sel['visual']
    print('พร้อมสร้างภาพ',code,'เสียง',sel['voice'],len(plan['scenes']),'ช่วง',flush=True)
    if a.cmd=='check':return
    out=a.out.resolve()
    outside(out)
    if a.engine:
        if code in ('A','B'):
            from ab_personal import reviewed_sources
            reviewed_sources(code,a.engine.resolve())
        elif code=='C':
            from map_personal import reviewed_sources
            reviewed_sources(a.engine.resolve())
        elif code=='E':
            from football_personal import reviewed_sources
            reviewed_sources(a.engine.resolve())
        elif code in ('D','G'):
            from native import stage
            with TemporaryDirectory() as test:stage(a.engine.resolve(),code,Path(test))
        else:
            raise ValueError('--engine รองรับ A B C D E และ G')
    if out.exists() and (not out.is_dir() or any(out.iterdir())):raise ValueError('Use an empty output directory')
    out.mkdir(exist_ok=True,parents=True)
    py=[config['visual_python'],'-B','-X','utf8']
    save(out/'voice.json',plan)
    save(out/'direction-check.json',audit)
    sp.run([*py,HERE/'voice.py','render',out/'voice.json','--out',out/'voice'],check=True)
    project=root/'project.json'
    if check_plan(root,read(root/'direction.json'),plan['scenes'])!=audit:
        raise ValueError('แผนหรือเนื้อหาเปลี่ยนระหว่างพากย์ กรุณาตรวจและเริ่มงานใหม่')
    picture=out/'picture.mp4'
    if a.engine and code in ('A','B'):
        with TemporaryDirectory(dir=out) as tmp:
            job=Path(tmp)/'personal'
            sp.run([*py,HERE/'ab_personal.py',code,project,job,'--engine-root',a.engine.resolve(),'--run-original'],check=True)
            (job/'picture.mp4').replace(picture)
    elif a.engine and code=='C':
        from map_personal import run_native
        run_native(a.engine.resolve(),project,picture)
    elif a.engine and code=='E':
        from football_personal import run_native
        run_native(a.engine.resolve(),project,picture)
    elif a.engine:
        from native import run_native
        run_native(code,a.engine.resolve(),project,out/'voice/narration.wav',picture)
    else:
        script=CAT[code]['script']
        sp.run([*py,HERE/(script+'.py'),project,picture],check=True)
    from mix import mix
    qc=mix(picture,out/'voice',out/'final.mp4',sel['edit'],quiet=a.dry)
    if check_plan(root,read(root/'direction.json'),plan['scenes'])!=audit:
        raise ValueError('ข้อมูลโปรเจกต์เปลี่ยนระหว่างเรนเดอร์ ต้องตรวจใหม่ก่อนส่ง')
    save(out/'receipt.json',dict(selection=sel,renderer=code,direction_check=audit,engine='original' if a.engine else 'workshop',project_sha256=rt.digest(project),qc=qc))
    print(out/'final.mp4')
def main():
    parser=argparse.ArgumentParser()
    subs=parser.add_subparsers(dest='cmd',required=True)
    subs.add_parser('menu')
    choose=subs.add_parser('init')
    choose.add_argument('style',choices=list(CODES),type=str.upper)
    for flag in ('story','visual','footage','edit'):choose.add_argument('--'+flag,type=str.upper,choices=list(CODES))
    choose.add_argument('--topic',required=True);choose.add_argument('--voice')
    choose.add_argument('--out',type=Path,required=True)
    for k in ('render','check'):
        run=subs.add_parser(k)
        run.add_argument('project',type=Path)
        if k=='render':
            run.add_argument('--out',required=True,type=Path);run.add_argument('--engine',type=Path,help='Optional verified A/B/C root or D/E/G engine directory')
            run.add_argument('--dry',action='store_true',help='Voice only without sound effects')
    a=parser.parse_args()
    if a.cmd=='menu':menu();return
    if a.cmd=='init':initialize(a);return
    cfg=rt.read_config()
    if os.path.normcase(os.path.abspath(sys.executable))!=os.path.normcase(os.path.abspath(cfg['visual_python'])):
        if os.environ.get('WORKSHOP2_REEXEC'):raise ValueError('Use an actual Python executable instead of a shim')
        os.environ['WORKSHOP2_REEXEC']='1'
        sys.exit(sp.call([cfg['visual_python'],'-B','-X','utf8',str(Path(__file__).resolve()),*sys.argv[1:]]))
    os.environ['PATH']=os.pathsep.join([str(Path(cfg[k]).parent) for k in ('ffmpeg','ffprobe')]+[os.environ.get('PATH','')])
    build(a,cfg)
if __name__=='__main__':
    try:main()
    except (ValueError,OSError,KeyError,TypeError,sp.CalledProcessError) as e:sys.exit('Workshop 2 · '+str(e))
