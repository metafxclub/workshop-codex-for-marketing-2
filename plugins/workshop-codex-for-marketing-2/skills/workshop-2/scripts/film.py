"""Render real media for H/G. Titles are composited after camera moves."""
import subprocess as sp
import sys, tempfile, json, math
from pathlib import Path
from functools import lru_cache
from PIL import Image, ImageFont, ImageDraw
from sea_picture import render
import numpy as np

FONT=Path(__file__).resolve().parents[1]/'assets/fonts'
@lru_cache(maxsize=96)
def font(size,face='Kanit-SemiBold'):
    return ImageFont.truetype(str(FONT/(face+'.ttf')),size,layout_engine=ImageFont.Layout.RAQM)

def check_src(folder,src):
    path=(folder/src).resolve()
    if not path.is_relative_to(folder.resolve()) or not path.is_file() or not src or Path(src).is_absolute():
        raise ValueError('ต้องมีไฟล์วัตถุดิบในโฟลเดอร์โปรเจกต์ '+str(src))
    if path.suffix.lower() not in ('.mov','.mp4','.mkv','.webm','.jpg','.jpeg','.png','.webp','.m4v'):
        raise ValueError('ใช้ไฟล์ภาพหรือวิดีโอเท่านั้น')
    if path.is_relative_to(FONT.parent):
        raise ValueError('ห้ามใช้เมนูหรือคลิปตัวอย่างเป็นวัตถุดิบ')
    return path

def fit(d,xy,text,size,width,color,anchor='mm',face='Kanit-SemiBold',stroke=1):
    for n in range(size,20,-2):
        f=font(n,face)
        if d.textlength(text,font=f)<=width:
            d.text(xy,text,font=f,fill=color,anchor=anchor,stroke_width=stroke,stroke_fill='#06121a')
            return
    raise ValueError('ข้อความยาวเกินพื้นที่ '+text)
def pair(text):
    if '|' in text:return text.split('|')
    gaps=[i for i,c in enumerate(text) if c==' ']
    if not gaps or len(text)<24:return [text]
    i=min(gaps,key=lambda x:abs(x-len(text)/2))
    return [text[:i],text[i+1:]]

def overlay(pic,scene,i,mode):
    sea=mode=='H'
    w,h=(1080,1920) if sea else (1920,1080)
    canvas=Image.new('RGBA',(w,h))
    mask=Image.new('L',(1,h))
    mask.putdata([int(207*(max(0,1-y/(h*.32),1-(h-y)/(h*(.33 if sea else .22))))**.76) for y in range(h)])
    canvas.paste((1,11,20,255),(0,0,w,h),mask.resize((w,h)))
    d=ImageDraw.Draw(canvas)
    if sea:
        d.rounded_rectangle((78,121,130,129),radius=4,fill='#66e2c5')
        fit(d,(155,126),scene.get('series','ลึกลับใต้ทะเล')+'    /    '+f'{i+1:02d}',35,800,'#8beddc','lm')
        fit(d,(76,239),scene['headline'],83,930,'#fff1cf','lm','NotoSerifThai-Bold' if all(ord(c)>127 or c==' ' for c in scene['headline']) else 'Kanit-Bold',3)
        fit(d,(90,1378),scene['credit'],27,898,'#d3e5eb','lm')
        lines=pair(scene['caption'])
        if len(lines)>2:raise ValueError('ใช้ซับไม่เกินสองบรรทัด')
        for j,line in enumerate(lines):
            fit(d,(511,1474+j*85),line,59,900,'white','mm','Kanit-SemiBold',4)
        d.line((89,1632,230,1632),fill='#96ded0',width=5)
    else:
        fit(d,(90,83),scene.get('series','L U N A R')+'   /   '+f'{i+1:02d}',31,1580,'#6adecc','lm')
        fit(d,(90,155),scene['headline'],55,1740,'#ffda99','lm')
        fit(d,(960,944),scene['caption'].replace('|',' '),45,1710,'#ffffff','mm','Kanit-SemiBold',3)
        fit(d,(1825,1017),scene['credit'],25,1400,'#cadce2','rm')
    canvas.save(pic)

def draw_orbit(folder,i,scene,fps):
    from orbit import orbital
    name=f'_orbit{i}.mp4'
    dst=folder/name
    span=scene['duration']
    cmd=['ffmpeg','-v','error','-nostdin','-n','-f','rawvideo','-pix_fmt','rgb24','-s','1920x1080','-r',str(fps),'-i','-','-threads','2','-pix_fmt','yuv420p','-preset','veryfast',str(dst)]
    with sp.Popen(cmd,stdin=sp.PIPE) as enc:
        for j in range(round(span*fps)+1):enc.stdin.write(orbital(j/fps,span,scene['angle']).tobytes())
    if enc.returncode:raise RuntimeError('Orbit encoding failed')
    return dst

def film(project,output,mode):
    data=json.loads(project.read_text(encoding='utf-8-sig'))
    w,h,fps=(1080,1920,24) if mode=='H' else (1920,1080,30)
    shots=[];root=project.parent
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        tmp=Path(tmp)
        start=0
        for i,a in enumerate(data['scenes']):
            end=start+a['duration']
            if a.get('graphic')=='orbit' and mode=='G':
                src=draw_orbit(tmp,i,a,fps)
            else:src=check_src(root,a['src'])
            rel='input'+str(i)+src.suffix
            try:(tmp/rel).hardlink_to(src)
            except OSError:
                from shutil import copyfile
                copyfile(src,tmp/rel)
            focus=a.get('focus',.5)
            shots.append(dict(path=rel,kind='image' if src.suffix.lower() in ['.jpg','.jpeg','.png','.webp'] else 'video',start=start,end=end,
                   fit=a.get('fit','cover'),focus=[focus,.5],focus_end=[a.get('endFocus',focus),.5],
                   zoom=[1,a.get('zoom',1)],speed=a.get('speed',1),transition='cut' if not i else a.get('transition','fade' if mode=='G' or i in [2,4,7,9] else 'cut'),transition_s=.29,
                   **{'in':a.get('startAt',0)}))
            series=data.get('series') or data.get('title') or 'WORKSHOP 02'
            overlay(tmp/f'{i}.png',dict({'series':series},**a),i,mode)
            start=end
        if abs(start-60)>.0001:raise ValueError('ตัวอย่างต้องมีภาพครบ 60 วินาที')
        picture=render(dict(shots=shots,width=w,height=h,fps=fps,duration=start),tmp,tmp)
        listing=tmp/'titles.txt'
        listing.write_text(''.join(f"file {i}.png\nduration {t['duration']}\n" for i,t in enumerate(data['scenes']))+f'file {len(shots)-1}.png\n')
        sp.run(['ffmpeg','-v','error','-nostdin','-n','-filter_complex_threads','2','-i',str(picture),'-f','concat','-safe','1','-threads','1','-i',str(listing),
            '-filter_complex',f'[1:v]settb=1/{fps},format=rgba[t];[0:v][t]overlay=0:0:repeatlast=1,fade=in:st=0:d=0.24,fade=out:st=59.43:d=0.57,format=yuv420p',
            '-frames:v',str(60*fps),'-c:v','libx264','-crf','18','-threads','2','-preset','veryfast','-an',str(output)],check=True)

if __name__=='__main__':
    p=Path(sys.argv[1]).resolve()
    film(p,Path(sys.argv[2]).resolve(),json.loads(p.read_text(encoding='utf-8-sig'))['profile'])
