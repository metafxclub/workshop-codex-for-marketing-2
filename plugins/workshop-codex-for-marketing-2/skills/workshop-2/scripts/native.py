"""Optional, private D/G adapters. Stage only pinned code, never third-party examples or voices."""
from pathlib import Path
import json,sys,tempfile,hashlib,subprocess as sp,os,shutil
from PIL import Image,ImageDraw
from film import check_src,FONT
from viral import validate,phrases
HERE=Path(__file__).resolve().parent

def stage(engine,code,folder):
    profile={'G':'space','D':'viral'}[code]
    allowed=json.loads((HERE/'native-checks.json').read_text())[profile]
    dest=folder/'original'/'engine'; (dest/'fonts').mkdir(parents=True)
    for name,digests in allowed.items():
        data=(engine/name).read_bytes()
        if hashlib.sha256(data).hexdigest() not in digests:raise ValueError(f'ไม่รู้จักรุ่นของ {name} กรุณาตรวจโค้ดก่อนใช้งาน')
        (dest/name).write_bytes(data)
    for f in FONT.glob("Kanit-*.ttf"):shutil.copyfile(f,dest/'fonts'/f.name)
    return dest
def run_native(code,engine,project,vo,out):
    if code not in ('D','G'):raise ValueError('Native engine flag supports D and G only')
    p=json.loads(project.read_text(encoding='utf-8-sig'))
    def store(f,data): (work/f).write_text(json.dumps(data,ensure_ascii=False),encoding='utf8')
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        work=Path(tmp).resolve()
        dest=stage(engine,code,work)
        env=dict(os.environ,PROJECT=str(work),PYTHONPATH=str(HERE),PYTHONNOUSERSITE='1',
                 PYTHONUTF8='1',OPENCV_FFMPEG_THREADS='1',OPENCV_FOR_THREADS_NUM='1')
        def invoke(name,*args):
            sp.run([sys.executable,'-B',str(dest/name),*map(str,args)],check=True,cwd=work,env=env)
        if code=='G':
            (work/'assets').mkdir()
            shots=[];clock=0
            for i,a in enumerate(p['scenes']):
                span=a['duration']
                sh=dict(t0=clock,xf=.45,credit=a['credit'],texts=[
                    (0,span,(a.get('series') or p.get('series') or p.get('title') or 'WORKSHOP 02')+f'    /    {i+1:02d}',26,(68,224,192),94,61),
                    (0,span,a['headline'],53,(255,224,165),92,99),
                    (.02,span,a['caption'],43,(255,255,255),960,958,'cc')])
                if a.get('graphic')=='orbit':sh.update(kind='gfx',fn='orbit',args=[float(a['angle'])],xf=.45 if i==3 else 0)
                else:
                    f=check_src(project.parent,a['src'])
                    sh.update(kind='img' if f.suffix.lower() in ('.png','.jpg','.webp','.jpeg') else 'vid',
                       src=str(f),speed=a.get('speed',1),z=[1,a.get('zoom',1)],c=[[.5,.5],[a.get('focus',.5),.5]],**{'in':a.get('startAt',0)})
                shots.append(sh);clock+=span
            store('project.json',dict(vo=str(vo),lead=0,tail=0,xfade=.45))
            (work/'shots.py').write_text('SHOTS='+repr(shots),encoding='utf8')
            (work/'episode_gfx.py').write_text('from orbit import orbital\nimport numpy as np\ndef orbit(t,d,a):return orbital(t,d,a).astype(np.float32)/255\n')
            invoke('render.py',out)
        else:
            validate(p,project.parent)
            cuts=[];ws=[];neon=[];arrows=[];sources={};clock=0
            for a in p['scenes']:
                end=clock+a['duration']
                f=str(check_src(project.parent,a['src']))
                ref=sources.setdefault(f,'F'+str(len(sources)))
                cuts.append(dict(file=ref,end=end,src=a['startAt'],len=a['duration']*a['speed'],cx=a['focus'],note=a['caption']))
                start=clock
                for t,word in phrases(a):
                    ws.append(dict(start=start,end=clock+t,w=word));start=clock+t
                pts=[[clock+t,1920*x,1080*y] for t,x,y in a.get('track',[[0,a['focus'],.48],[2,a['focus'],.48]])]
                kw=dict(start=clock,end=min(end,clock+2.3),x=pts[0][1],y=pts[0][2],path=pts)
                if a.get('mark')=='ring':neon.append(dict(**kw,r=112,width=9,color=[61,255,214]))
                elif a.get('mark')=='arrow':arrows.append(dict(**kw,anim='poke',angle=48))
                clock=end
            store('cuts.json',dict(files={v:k for k,v in sources.items()},crop=1,pieces=cuts))
            store('words.json',ws)
            for kind in ['arrow','ring']:
                im=Image.new('RGBA',(300,300));d=ImageDraw.Draw(im)
                if kind=='arrow':d.polygon([(0,48),(48,0),(211,167),(243,90),(299,299),(88,244),(166,210)],fill='#F53148',outline='white',width=6)
                else:d.ellipse((3,3,297,297),outline='#FF4361',width=16)
                im.save(work/(kind+'.png'))
            store('project.json',dict(name='W2',footage='footage.mp4',vo=str(vo),words='words.json',size=[1080,1920],fps=30,duration=60,src_size=[1920,1080],main_h=1260,main_y=315,circle_img='ring.png',arrow_img='arrow.png',neons=neon,arrows=arrows,cap_y=1460,cap_size=68,cap_stroke=6,cap_color=[255,233,106]))
            invoke('build_footage.py',work)
            invoke('render.py',work/'project.json',work/'result')
            shutil.copyfile(work/'result/_tmp/video.mp4',out)
