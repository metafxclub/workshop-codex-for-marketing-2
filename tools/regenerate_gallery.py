#!/usr/bin/env python3
"""Rebuild Workshop 2 JPEGs from the final sample MP4s. Never read cached stills."""
import argparse
from pathlib import Path
import subprocess as sp
import sys

from PIL import Image,ImageDraw,ImageFont,ImageOps
from io import BytesIO

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--samples',required=True,type=Path,help='Directory containing final A.mp4 ... H.mp4')
parser.add_argument('--output',required=True,type=Path,help='New or empty output directory for the 9 JPEGs')
parser.add_argument('--skill',type=Path,help='Workshop 2 skill directory with scripts/catalog.py and assets/fonts (default samples/../..)')
args=parser.parse_args()
SAMPLES=args.samples.expanduser().resolve()
GALLERY=args.output.expanduser().resolve()
SKILL=(args.skill.expanduser().resolve() if args.skill else SAMPLES.parent.parent)
if not (SKILL/'scripts/catalog.py').is_file() or not (SKILL/'assets/fonts/Kanit-SemiBold.ttf').is_file():
    parser.error('Provide --skill /path/to/skills/workshop-2 for scripts/catalog.py and assets/fonts/Kanit-SemiBold.ttf')
if GALLERY.exists() and (not GALLERY.is_dir() or any(GALLERY.iterdir())):
    parser.error('--output must be a new or empty directory')
if GALLERY==SAMPLES or GALLERY==SKILL/'assets/gallery':
    parser.error('Choose a separate output directory')
sys.dont_write_bytecode=True
sys.path.insert(0,str(SKILL/'scripts'))
from catalog import CAT,CODES
if ''.join(CODES)!='ABCDEFGH':
    parser.error('Expected A-H in catalog.py')
for key in CODES:
    path=SAMPLES/f'{key}.mp4'
    if not path.is_file() or not path.stat().st_size:
        parser.error(f'Missing final video {path}')
GALLERY.mkdir(parents=True,exist_ok=True)
def ff(k,v,t):
    blob=sp.check_output(['ffmpeg','-nostdin','-loglevel','error','-ss',str(t),'-threads','1','-i',str(v),'-vf','scale=880:-2','-frames:v','1','-f','image2pipe','-vcodec','png','-threads','1','-'])
    if not blob:
        raise RuntimeError(f'Missing frame at {t}s in {v}')
    return Image.open(BytesIO(blob)).convert('RGB')
def font(size):return ImageFont.truetype(str(SKILL/'assets/fonts/Kanit-SemiBold.ttf'),size)
def roundcrop(bg,src,box,r):
    x,y,w,h=box
    m=Image.new('L',(w,h));ImageDraw.Draw(m).rounded_rectangle((0,0,w-1,h-1),r,fill=255)
    bg.paste(ImageOps.fit(src,(w,h)),(x,y),m)
def plate(k,v):
    ts={'A':[1,22,42],'B':[1.2,12.5,25],'C':[34.7],'D':[1.2,13.6,25.5],'E':[3.63,16.7,38.6],'F':[3.3,26.5,39.4],'G':[11.3],'H':[2,33,51]}[k]
    pictures=[ff(k,v,t) for t in ts]
    target=Image.new('RGB',(1200,720),'#0a151d')
    if len(pictures)==1:target=ImageOps.fit(pictures[0],(1200,720))
    else:
        for j,pic in enumerate(pictures):roundcrop(target,pic,(402*j,0,396,720),4)
    target.save(GALLERY/f'{k}.jpg',quality=92,subsampling=0,optimize=True)
def text(x,y,t,size,col='#f4f9fd',maxw=650,anchor='lm'):
    f=font(size)
    while d.textlength(t,font=f)>maxw and size>14:
        size-=1;f=font(size)
    d.text((x,y),t,font=f,anchor=anchor,fill=col)
for k in CODES:
    print(f'{k}  {SAMPLES / (k+".mp4")}',flush=True)
    plate(k,SAMPLES/f'{k}.mp4')
board=Image.new('RGB',(2240,1524),'#09131d');d=ImageDraw.Draw(board)
teal='#84f2d5'; muted='#a7bfcc'
text(88,72,'METAFXCLUB     /     DOCUMENTARY WORKSHOP     02',31,teal,1300)
text(86,166,'เลือกแนวสารคดีของคุณ',82,maxw=1300)
text(2152,85,'8 แนว     •     ตัวอย่างละ 1 นาที',35,'#eff6f8',700,'rm')
text(2152,155,'เลือกตัวอักษรเดียว หรือผสมบท ภาพ และจังหวะตัด',33,muted,910,'rm')
sub=['ตามแก้โจทย์ลูกค้าจนเห็นผล','เทียบฉากสมมติกับหลักฐาน','เดินเส้นทางตามเวลา','ชี้เบาะแสก่อนเฉลย','หยุดภาพ ย้อนจังหวะสำคัญ','เทียบข้อมูลทีละบรรทัด','ภาพสำรวจสลับแผนภาพ','เปิดปริศนาทีละชั้น']
for i,k in enumerate(CODES):
    a=CAT[k];x=82+i%4*525;y=260+i//4*544;accent='#'+a['color']
    d.rounded_rectangle((x,y,x+500,y+515),25,fill='#132331',outline='#293e4c',width=2)
    pic=Image.open(GALLERY/f'{k}.jpg');roundcrop(board,pic,(x+11,y+11,478,287),17)
    d.rounded_rectangle((x+24,y+330,x+95,y+402),14,fill=accent)
    text(x+59,y+367,k,47,'#0b1c26',67,'mm')
    text(x+116,y+348,a['name'],40,maxw=360)
    text(x+116,y+397,sub[i],29,muted,360)
    d.line((x+25,y+439,x+475,y+439),fill='#304657',width=2)
    text(x+26,y+476,a['title'],25,accent,365)
    text(x+472,y+476,'9:16' if a['aspect']==9 else '16:9',26,muted,94,'rm')
text(86,1414,'ลองสั่ง',32,teal)
text(254,1414,'“เลือก B เรื่องเวลาบนดวงจันทร์”    หรือ    “เลือก H เล่าแบบ C ใช้ฟุตเทจ G”',36,maxw=1470)
text(2152,1414,'OmniVoice    /    TH',32,muted,360,'rm')
board.save(GALLERY/'board.jpg',quality=94,subsampling=0,optimize=True)
print(f'Wrote 8 cards and board.jpg to {GALLERY}',flush=True)
