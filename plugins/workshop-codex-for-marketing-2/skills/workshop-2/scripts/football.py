"""Portrait football analysis from licensed footage. Time in seconds and a 352x198 reference grid."""
from __future__ import annotations
import argparse, json, math, subprocess
from functools import lru_cache
from pathlib import Path

import cv2 as cv
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W,H,FPS=1080,1920,30
FONTS=Path(__file__).resolve().parents[1]/"assets"/"fonts"
GREEN=(164,255,52)
RED=(255,90,87)
MILK=(247,252,242)
BLACK=(7,17,21)
cv.setNumThreads(1)
cv.ocl.setUseOpenCL(False)


def local(root,name,suffixes):
    path=(root/name).resolve()
    if (not path.is_file() or not path.is_relative_to(root) or Path(name).is_absolute() or
        path.suffix.lower() not in suffixes or path.is_relative_to(FONTS.parent)):
        raise ValueError(f"ตรวจไฟล์วัตถุดิบในโครงการ {name}")
    return path


def at(keys,t,camera=False):
    if t<=keys[0][0]:
        return keys[0][1:]
    for a,b in zip(keys,keys[1:]):
        if t<=b[0]:
            f=(t-a[0])/(b[0]-a[0])
            if camera:
                f=f*.65+f*f*(3-2*f)*.35
            return [l+(r-l)*f for l,r in zip(a[1:],b[1:])]
    return keys[-1][1:]


def draw(im,plate,x,y,alpha=1):
    h,w=plate.shape[:2]
    x,y=round(x),round(y)
    if alpha<=0 or x<0 or y<0 or x+w>W or y+h>H:
        return
    target=im[y:y+h,x:x+w]
    opacity=plate[:,:,3:4].astype(np.float32)*(min(1,alpha)/255)
    target[:]=target+(plate[:,:,:3].astype(np.float32)-target)*opacity


@lru_cache(maxsize=160)
def typeplate(s,label_size,color,stroke=0):
    font=ImageFont.truetype(str(FONTS/"Kanit-SemiBold.ttf"),label_size)
    l,t,r,b=font.getbbox(s,stroke_width=stroke)
    canvas=Image.new("RGBA",(r-l+4,b-t+4))
    ImageDraw.Draw(canvas).text((2-l,2-t),s,font=font,fill=color+(255,),
                                 stroke_width=stroke,stroke_fill=BLACK+(242,))
    return np.asarray(canvas)


@lru_cache(maxsize=40)
def badge(label,color):
    p=typeplate(label,45,BLACK)
    w=p.shape[1]+58
    mask=np.zeros((148,w+64),np.uint8)
    cv.fillConvexPoly(mask,np.int32([(46,24),(w+36,24),(w+17,96),(27,96)]),255,cv.LINE_AA)
    cv.fillConvexPoly(mask,np.int32([(w//2+15,101),(w//2+47,101),(w//2+31,123)]),255,cv.LINE_AA)
    glow=cv.GaussianBlur(mask,(31,31),8)
    opacity=np.maximum(mask,glow//3)
    art=np.empty((148,w+64,4),np.uint8)
    art[:,:,:3]=color
    art[:,:,3]=opacity
    y=60-p.shape[0]//2
    dest=art[y:y+p.shape[0],32+29:32+29+p.shape[1]]
    dest[:,:,:3]=dest[:,:,:3]+(p[:,:,:3].astype(float)-dest[:,:,:3])*(p[:,:,3:4]/255)
    return art


def tag(im,anchor,label,color,skip):
    art=badge(label,color)
    x,y=anchor
    left,top=x-art.shape[1]//2,y-143
    rect=(left,top,left+art.shape[1],top+126)
    if top<134 or top>1190 or left<10 or rect[2]>1040:
        return None
    if skip and min(rect[2],skip[2])>max(rect[0],skip[0]) and min(rect[3],skip[3])>max(rect[1],skip[1]):
        return None
    draw(im,art,left,top)
    return rect


def source(path):
    cap=cv.VideoCapture(str(path),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,1])
    if not cap.isOpened():
        raise RuntimeError(f"เปิดฟุตเทจไม่ได้ {path}")
    return cap


def grid(path,start,step,out):
    """Inspect 16 consecutive sample points to author source-relative keyframes."""
    if step<=0 or start<0:
        raise ValueError("ตรวจเวลาเริ่มและระยะห่าง")
    cap=source(path)
    freq=cap.get(cv.CAP_PROP_FPS)
    board=np.zeros((4*219,4*352,3),np.uint8)
    index=-1
    for n in range(16):
        i=round((start+n*step)*freq)
        if i-index>100:
            cap.set(cv.CAP_PROP_POS_FRAMES,i)
            index=i-1
        while index<i and cap.grab():
            index+=1
        if index!=i:
            if n==0:
                raise ValueError("ไม่พบภาพที่เวลาเริ่มต้น")
            break
        ok,im=cap.retrieve()
        if not ok:
            raise RuntimeError(f"อ่านภาพเฟรมที่ {i} ไม่ได้")
        im=cv.resize(im,(352,198),interpolation=cv.INTER_AREA)
        for x in range(0,352,25):
            cv.line(im,(x,0),(x,197),(88,88,88),1,cv.LINE_AA)
            if x%50==0:
                cv.putText(im,str(x),(x,11),0,.35,(18,236,255),1,cv.LINE_AA)
        for y in range(25,198,25):
            cv.line(im,(0,y),(351,y),(88,88,88),1,cv.LINE_AA)
            cv.putText(im,str(y),(1,y),0,.35,(18,236,255),1,cv.LINE_AA)
        x,y=n%4*352,n//4*219
        board[y:y+198,x:x+352]=im
        cv.putText(board,f"{i/freq:.3f}s    frame {i}",(x+6,y+214),0,.42,(230,246,245),1,cv.LINE_AA)
    cap.release()
    Image.fromarray(board[:,:,::-1]).save(out,quality=93)


class Play:
    def __init__(self,project):
        self.root=project.resolve().parent
        self.p=p=json.loads(project.read_text(encoding="utf-8-sig"))
        lines=p.get('captions',[])
        if p.get("lineFile"):
            lines=local(self.root,p["lineFile"],{".txt"}).read_text(encoding="utf-8-sig").strip().splitlines()
        if not len(lines)==len(p["headlines"])==len(p["kickers"])==10 or not all(x.strip() for x in lines):
            raise ValueError("ใส่บท หัวข้อ และคำกำกับให้ครบอย่างละสิบช่วง")
        self.shot=self.cap=None
        self.index=-1
        prev=0
        for shot in p["shots"]:
            if shot["clock"][0][0]!=prev:
                raise ValueError("ช่วงภาพต้องต่อกันพอดี")
            for k in ("clock","camera","ball","hero","rival"):
                if k not in shot:
                    continue
                keys=shot[k][1] if k in ("hero","rival") else shot[k]
                if not keys or any(b[0]<=a[0] for a,b in zip(keys,keys[1:])):
                    raise ValueError(f"คีย์เฟรม {k} ต้องเรียงตามเวลา")
            if min(s for _,s in shot["clock"])<0 or min(w for _,_,_,w in shot['camera'])<=0:
                raise ValueError("ค่าเวลาและขนาดกล้องไม่ถูกต้อง")
            local(self.root,shot["src"],{".mp4",".mov",".mkv",".webm",".m4v"})
            prev=shot["clock"][-1][0]
        if prev!=60:
            raise ValueError("ความยาวโครงการต้องครบ 60 วินาที")
        yy,xx=np.ogrid[-1:1:H*1j,-1:1:W*1j]
        # Top, bottom and edge protection keeps overlays separate from play.
        shade=np.uint8(np.clip(265-24*xx**2-171*np.abs(yy)**4-125*np.abs(yy)**8,19,255))
        self.shade=cv.merge([shade]*3)
        x=np.arange(256)/255
        self.lut=np.uint8(np.clip(255*(x**.82*1.12-.041),0,255))

    def read(self,shot,s):
        if self.shot is not shot:
            if self.cap is not None:
                self.cap.release()
            self.cap=source(self.root/shot["src"])
            self.shot=shot
            self.rate=self.cap.get(cv.CAP_PROP_FPS)
            self.index=-1
        frame=round(s*self.rate)
        if frame<self.index or frame-self.index>15:
            self.cap.set(cv.CAP_PROP_POS_FRAMES,frame)
            self.index=frame-1
        if self.index!=frame:
            while self.index<frame:
                if not self.cap.grab():
                    raise ValueError(f"ฟุตเทจไม่ถึงวินาที {s:.3f} ใน {shot['src']}")
                self.index+=1
            ok,self.im=self.cap.retrieve()
            if not ok:
                raise RuntimeError("อ่านเฟรมไม่ได้")
        return self.im

    def frame(self,t):
        p=self.p
        shot=next(row for row in p["shots"] if t<row["clock"][-1][0])
        s=at(shot['clock'],t)[0]
        im=self.read(shot,s)
        cx,cy,span=at(shot['camera'],t,True)
        flash=max([0]+[math.exp((t0-t)*9) for t0 in p.get('punches',[]) if t0<=t<t0+.43])
        scale=W/span*(1+.032*flash)
        # Translate reference-grid y values at native aspect, even with a 4:3 source.
        vertical=scale*(352*im.shape[0]/(198*im.shape[1]))
        ox,oy=W/2-scale*cx,H/2-vertical*cy
        def loc(x,y):
            return round(ox+x*scale),round(oy+y*vertical)
        transform=np.array([[scale*352/im.shape[1],0,ox],[0,vertical*198/im.shape[0],oy]])
        # Cropping, desaturation and grading precede all graphics.
        img=cv.warpAffine(im,transform,(W,H),flags=cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE)
        top,bot=max(round(oy),0),min(H,round(oy+198*vertical))
        if bot<=top or ox>0 or ox+352*scale<W:
            raise ValueError("กล้องเลยขอบภาพ ตรวจตำแหน่งและความกว้าง")
        for edge,ref in [(img[:top],img[top:top+8]),(img[bot:],img[bot-8:bot])]:
            if len(edge):
                edge[:]=cv.resize(cv.resize(ref,(18,1),interpolation=cv.INTER_AREA),(W,len(edge)))
        img=cv.cvtColor(cv.LUT(img,self.lut),cv.COLOR_BGR2RGB)
        gray=min(1,max(0,(t-p.get('gray',60))/.4))
        hold=shot.get('hold')
        mono=max(gray,.64 if hold and hold[0]<=t<hold[1] else 0)
        if mono:
            lum=cv.cvtColor(img,cv.COLOR_RGB2GRAY)
            cv.addWeighted(img,1-mono,cv.cvtColor(lum,cv.COLOR_GRAY2RGB),mono,0,dst=img)
        cv.multiply(img,self.shade,img,scale=1/255)
        # Feather away the first/last few pixels before the blurred extensions.
        for edge in (img[:top+76],img[max(0,bot-76):]):
            if len(edge):
                n=min(len(edge),76)
                if np.shares_memory(edge,img[0]):
                    edge[:-n]//=4
                    strip=edge[-n:]
                    weight=np.linspace(.25,1,n)
                else:
                    edge[n:]//=4
                    strip=edge[:n]
                    weight=np.linspace(1,.25,n)
                strip[:]=strip*weight[:,None,None].astype(np.float32)
        if flash>.01:
            cv.convertScaleAbs(img,img,alpha=1+.26*flash,beta=12*flash)
        if hold and hold[0]<=t<hold[1]:
            polygon=np.array([loc(*xy) for xy in hold[2]],np.int32)
            m=np.zeros((H,W),np.uint8)
            cv.fillPoly(m,[polygon],255)
            cv.add(img,(38,63,9),dst=img,mask=m)
            cv.polylines(img,[polygon],True,GREEN,5,cv.LINE_AA)
        if not gray:
            seen=None
            for key,col in (("hero",GREEN),("rival",RED)):
                if key in shot:
                    name,keys=shot[key]
                    if keys[0][0]<=s<=keys[-1][0]:
                        seen=tag(img,loc(*at(keys,s)),name,col,seen)
            ball=shot.get('ball')
            if ball and ball[0][0]<=s<=ball[-1][0]:
                spot=loc(*at(ball,s))
                if 95<spot[0]<985 and 251<spot[1]<1510:
                    r=round(14*scale)
                    for d in range(4):
                        cv.ellipse(img,spot,(r,r),d*90+t*30,0,64,GREEN,5,cv.LINE_AA)
            ar=shot.get("arrow")
            if ar and ar[0]<=t<ar[1]:
                _,_,x,y,x2,y2=ar
                k=min(1,(t-ar[0])/.16)
                cv.arrowedLine(img,loc(x,y),loc(x+k*(x2-x),y+k*(y2-y)),GREEN,9,cv.LINE_AA,tipLength=.23)
        else:
            # Original football mark: hand-built pentagon surrounded by seam lines.
            r=round(84+18*gray)
            x,y=540,1299
            cv.circle(img,(x,y),r+8,BLACK,-1,cv.LINE_AA)
            cv.circle(img,(x,y),r,MILK,-1,cv.LINE_AA)
            pent=[]
            for i in range(5):
                a=i*math.pi*.4-1.7
                def pt(a,n):
                    return (round(x+math.cos(a)*r*n),round(y+math.sin(a)*r*n))
                pent.append(pt(a,.43))
                cv.line(img,pt(a,.4),pt(a,1),BLACK,5,cv.LINE_AA)
                cv.fillConvexPoly(img,np.array([pt(a-.28,.97),pt(a,.73),pt(a+.28,.97)],np.int32),BLACK,cv.LINE_AA)
            cv.fillConvexPoly(img,np.array(pent,np.int32),BLACK,cv.LINE_AA)
        i=int(t//6)
        phase=t%6
        accent=GREEN if gray<.5 else MILK
        cv.rectangle(img,(65,90),(76,132),accent,-1)
        draw(img,typeplate(p["title"],47,MILK,2),93,86)
        draw(img,typeplate(f"{i+1:02} / 10",40,accent,1),822,87)
        for k in range(10):
            cv.rectangle(img,(66+k*92,163),(149+k*92,169),accent if k<=i else (69,87,98),-1)
        kicker=typeplate(p["kickers"][i],44,accent,1)
        draw(img,kicker,68,1510)
        header=typeplate(p['headlines'][i],100,MILK,3)
        if header.shape[1]>900:
            header=cv.resize(header,(900,round(900*header.shape[0]/header.shape[1])),interpolation=cv.INTER_AREA)
        draw(img,header,62,1588-21*min(1,phase*5))
        draw(img,typeplate(p["credit"],36,(206,216,218)),68,1726)
        return img


def render(project,output):
    play=Play(project)
    output.parent.mkdir(exist_ok=True,parents=True)
    cmd=["ffmpeg","-v","error","-nostdin","-n","-f","rawvideo","-pix_fmt","rgb24",
         "-s","1080x1920","-r","30","-i","pipe:0","-an","-filter_threads","1","-vf",
         "scale=out_color_matrix=bt709,format=yuv420p","-colorspace","bt709","-color_trc","bt709",
         "-color_primaries","bt709","-c:v","libx264","-threads","1","-preset","veryfast","-crf","18",
         "-movflags","+faststart",str(output)]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as pipe:
        for i in range(FPS*60):
            pipe.stdin.write(play.frame(i/FPS))
        pipe.stdin.close()
        if pipe.wait():
            raise RuntimeError("FFmpeg เข้ารหัสภาพไม่สำเร็จ")


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("project",type=Path)
    ap.add_argument("output",type=Path)
    mode=ap.add_mutually_exclusive_group()
    mode.add_argument("--grid",type=float,nargs=2,metavar=("START","STEP"))
    mode.add_argument("--preview",type=float,help="Export one frame by output time in seconds")
    args=ap.parse_args()
    if args.output.exists():
        ap.error("เลือกชื่อไฟล์ใหม่เพื่อไม่ให้เขียนทับงานเดิม")
    args.output.parent.mkdir(exist_ok=True,parents=True)
    if args.grid or args.preview is not None:
        if args.output.suffix.lower() not in (".jpg",".jpeg",".png"):
            ap.error("ภาพตัวอย่างต้องใช้ชื่อไฟล์ .jpg หรือ .png")
        if args.grid:
            grid(args.project,*args.grid,args.output)
        elif 0 <= args.preview < 60:
            Image.fromarray(Play(args.project).frame(args.preview)).save(args.output,quality=95)
        else:
            ap.error("--preview ต้องใส่เวลาเริ่มตั้งแต่ 0 ถึงก่อน 60")
    else:
        render(args.project,args.output)
