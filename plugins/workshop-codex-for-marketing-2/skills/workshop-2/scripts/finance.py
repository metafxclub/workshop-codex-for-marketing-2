"""An independent two-period financial explainer with direct bar labels."""
import sys,json,subprocess as sp, math
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from film import fit,pair

def number(value):
    return f'{value:,.2f}'.rstrip('0').rstrip('.')
def card(p,row,i):
    bg=Image.new('RGB',(1080,1920),'#080e17')
    d=ImageDraw.Draw(bg)
    for y in range(140,1720,35):
        for x in range(40,1061,35): d.point((x,y),'#314661')
    mint='#65e8be';white='#f3f6ff';muted='#a5b7d0'
    d.rounded_rectangle((66,106,162,148),radius=10,fill=mint)
    d.text((114,128),'W2',font=__import__('film').font(30),fill='#142822',anchor='mm')
    fit(d,(185,127),'MARKET   /   BRIEF',30,515,white,'lm')
    fit(d,(986,127),f'{i+1:02d}    /    {len(p["scenes"]):02d}',34,225,muted,'rm')
    d.line((68,194,996,194),fill='#273849',width=2)
    fit(d,(72,290),row['headline'],85,928,white,'lm','Kanit-Bold',0)
    fit(d,(73,385),p['label'],42,896,'#ffc977','lm')
    d.rounded_rectangle((66,491,996,1292),44,fill='#101e2f',outline='#273b53',width=3)
    fit(d,(128,562),row['label'],50,605,white,'lm')
    fit(d,(932,566),row['unit'],36,276,muted,'rm')
    for y in (807,920,1033,1146):d.line((125,y,937,y),fill='#26394f',width=2)
    for period,x in zip(p['periods'],[326,741],strict=True):
        fit(d,(x,1215),period,39,305,muted)
    lines=pair(row['caption'])
    if len(lines)>2:raise ValueError('Two subtitle lines maximum')
    for j,line in enumerate(lines):fit(d,(517,1435+j*82),line,55,910,white)
    fit(d,(73,1668),p.get('footnote','ข้อมูลสมมติ  •  เพื่อการศึกษา'),31,905,muted,'lm')
    return bg
def paint(base,row,sec):
    im=base.copy();d=ImageDraw.Draw(im)
    old,new=map(float,[row['old'],row['new']])
    if not all(math.isfinite(a) and 0<=a<1e12 for a in [old,new]):raise ValueError('ใช้ข้อมูลเปรียบเทียบที่ไม่ติดลบ')
    top=max(old,new,.001)
    c='#65e8be' if new>=old else '#ff896f'
    for j,(x,v,ink) in enumerate(zip((326,741),(old,new),('#789beb',c))):
        u=1-(1-min(1,max(0,(sec-.34*j)/.94)))**3
        h=round(328*u*v/top)
        d.rounded_rectangle((x-122,1146-h,x+122,1147),radius=min(18,h//3),fill=ink)
        fit(d,(x,1085-h),number(v),69,340,'#fff','mm','Kanit-Bold',0)
    change=('เริ่มจากศูนย์' if old==0 else f'{(new/old-1)*100:+.1f}%')
    if sec>=1.25:fit(d,(530,658),change,54,530,c)
    return im
def main(project,output):
    p=json.loads(project.read_text(encoding='utf-8-sig'))
    if sum(round(a['duration']*30) for a in p['scenes'])!=1800:raise ValueError('Need 1800 frames')
    cmd=['ffmpeg','-v','error','-nostdin','-n','-f','rawvideo','-pix_fmt','rgb24','-s','1080x1920','-r','30','-i','-','-c:v','libx264','-threads','2','-crf','18','-preset','veryfast','-pix_fmt','yuv420p','-an',str(output)]
    with sp.Popen(cmd,stdin=sp.PIPE) as enc:
        n=0
        for i,row in enumerate(p['scenes']):
            base=card(p,row,i)
            for frame in range(round(30*row['duration'])):
                if frame<=40:im=paint(base,row,frame/30)
                painted=im.copy()
                d=ImageDraw.Draw(painted)
                d.rounded_rectangle((69,1600,995,1607),3,'#34475e')
                d.rounded_rectangle((69,1600,69+round(926*(n+1)/1800),1607),3,'#65e8be')
                if frame<8:painted=painted.crop((0,0,1080,1920)).transform((1080,1920),Image.Transform.AFFINE,(1,0,0,0,1,-(8-frame)**2),fillcolor='#080e17')
                enc.stdin.write(painted.tobytes());n+=1
    if enc.returncode:raise RuntimeError('Video encoding failed')
if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]))
