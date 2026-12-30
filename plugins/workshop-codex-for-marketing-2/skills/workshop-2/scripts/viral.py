"""Follow the subject through non-overlapping cuts and annotate source frames."""
import json,math,sys,subprocess as sp
from pathlib import Path
from PIL import Image,ImageDraw
import cv2,numpy as np
from film import fit,check_src,pair

def validate(p,folder):
    cuts={}
    for a in p['scenes']:
        src=check_src(folder,a['src'])
        start=a['startAt']; stop=start+a['speed']*a['duration']
        if not 0<=start<stop or not 0<=a['focus']<=1:raise ValueError('Bad source time or focus')
        if any(start<e-.001 and stop>b+.001 for b,e in cuts.setdefault(src,[])):raise ValueError('ห้ามนำช่วงฟุตเทจเดิมมาใช้ซ้ำ')
        cuts[src].append((start,stop))
        if 'phrases' in a and ''.join(a['phrases']).replace(' ','')!=a['caption'].replace(' ',''):raise ValueError('ปรับวลีเน้นให้ตรงกับบท')
    if sum(round(a['duration']*30) for a in p['scenes'])!=1800:raise ValueError('Expected 60 seconds')

def phrases(a):
    pieces=a.get('phrases') or pair(a['caption'])
    ticks=np.cumsum([max(1,len(x)) for x in pieces])
    return [(a['duration']*t/ticks[-1],x) for t,x in zip(ticks,pieces)]

def render(project,out):
    cv2.setNumThreads(1)
    root=project.parent;p=json.loads(project.read_text(encoding='utf-8-sig'))
    validate(p,root)
    cmd=['ffmpeg','-v','error','-nostdin','-n','-f','rawvideo','-pix_fmt','bgr24','-s','1080x1920','-r','30','-i','-','-c:v','libx264','-threads','2','-crf','18','-preset','veryfast','-pix_fmt','yuv420p','-an',str(out)]
    with sp.Popen(cmd,stdin=sp.PIPE) as enc:
        for i,a in enumerate(p['scenes']):
            video=cv2.VideoCapture(str(root/a['src']))
            fps=video.get(cv2.CAP_PROP_FPS)
            if not fps>0:raise ValueError(a['src'])
            video.set(cv2.CAP_PROP_POS_FRAMES,round(a['startAt']*fps))
            idx=-1
            captions=[]
            for end,text in phrases(a):
                title=Image.new('RGBA',(1080,178))
                fit(ImageDraw.Draw(title),(533,89),text,75,910,'#ffe66d','mm','Kanit-ExtraBold',6)
                img=np.array(title); captions.append((end,img[:,:,:3][:,:,::-1],img[:,:,3:]/255))
            for j in range(round(a['duration']*30)):
                t=j/30
                goal=int(t*fps*a['speed'])
                while idx<goal:
                    ok,fr=video.read()
                    if not ok:raise ValueError(f"คลิปสั้นเกินช่วงที่เลือก ฉาก {i+1}")
                    idx+=1
                h,w=fr.shape[:2]
                scale=max(1260/h,1080/w)*max(1,a.get('zoom',1))
                x=int(min(max(a['focus']*w-540/scale,0),w-1080/scale))
                y=max(0,int((h-1260/scale)/2))
                hero=cv2.resize(fr[y:y+int(1260/scale),x:x+int(1080/scale)],(1080,1260))
                fill=cv2.GaussianBlur(cv2.resize(hero,(108,192)),(27,27),9)
                frame=cv2.resize(cv2.convertScaleAbs(fill,alpha=.55),(1080,1920))
                frame[300:1560]=hero
                if a.get('mark') in ('ring','arrow') and t<2.4:
                    pts=np.array(a.get('track',[[0,a['focus'],.48]]))
                    px=int((np.interp(t,pts[:,0],pts[:,1])*w-x)*scale)
                    py=300+int((np.interp(t,pts[:,0],pts[:,2])*h-y)*scale)
                    if a['mark']=='ring':
                        for wid,ink in [(16,(88,34,22)),(9,(209,245,30)),(3,(231,255,217))]:
                            cv2.ellipse(frame,(px,py),(144,144),-90,0,round(min(1,.11+t*2.4)*360),ink,wid,cv2.LINE_AA)
                    else:
                        dx=round(260+math.sin(t*10)*20)
                        for wid,ink in [(40,(235,239,251)),(24,(44,35,244))]:
                            cv2.arrowedLine(frame,(px-dx,py-dx),(px,py),ink,wid,cv2.LINE_AA,tipLength=.23)
                end,pix,alpha=next(c for c in captions if t<c[0])
                frame[1364:1542]=frame[1364:1542]*(1-alpha)+pix*alpha
                if i in (2,4) and j<5:frame=cv2.convertScaleAbs(frame,alpha=1,beta=(5-j)*13)
                enc.stdin.write(frame.tobytes())
            video.release()
    if enc.returncode:raise RuntimeError('FFmpeg failed')
if __name__=='__main__':render(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
