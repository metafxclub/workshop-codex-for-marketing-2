"""Continuous 16:9 relief atlas. Input times in seconds, geography in lon/lat."""
from __future__ import annotations
import argparse, io, json, math, subprocess, zipfile
from functools import lru_cache
from pathlib import Path
import cv2 as cv
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import shapefile

W, H, FPS = 1920, 1080, 30
FONTS = Path(__file__).resolve().parents[1] / "assets" / "fonts"
PAPER, GOLD, INK, RED = (255,249,226), (255,210,119), (11,23,29), (211,54,37)
cv.setNumThreads(1)
cv.ocl.setUseOpenCL(False)


def local(root,name,suffixes):
    path=(root/name).resolve()
    if (not path.is_file() or not path.is_relative_to(root) or Path(name).is_absolute() or
        path.suffix.lower() not in suffixes or path.is_relative_to(FONTS.parent)):
        raise ValueError(f"ตรวจไฟล์วัตถุดิบในโครงการ {name}")
    return path


def curve(x):
    z = min(1.0, max(0.0, x))
    return z*z*(3-2*z)


def sample(rows, t, smooth=False):
    """Interpolate keyframes without overshooting specified place or scale."""
    if t < rows[0][0]:
        return rows[0][1:]
    for a,b in zip(rows, rows[1:]):
        if t < b[0]:
            p = (t-a[0])/(b[0]-a[0])
            if smooth:
                p = curve(p)
            return [l+(r-l)*p for l,r in zip(a[1:],b[1:])]
    return rows[-1][1:]


@lru_cache(maxsize=256)
def stamp(line, size, color, serif=False, stroke=2):
    name = "NotoSerifThai-Bold.ttf" if serif else "NotoLoopedThai-Bold.ttf"
    if any(char.isascii() and char.isalpha() for char in line):
        name="Kanit-SemiBold.ttf"
    font = ImageFont.truetype(str(FONTS / name), size)
    l,t,r,b = font.getbbox(line, stroke_width=stroke)
    im = Image.new("RGBA", (r-l+4,b-t+4))
    ImageDraw.Draw(im).text((2-l,2-t),line,font=font,fill=color+(255,),
                            stroke_width=stroke,stroke_fill=INK+(222,))
    return np.array(im)


def label(image, x, y, line, size, color=PAPER, serif=False, anchor=.5, opacity=1, stroke=2):
    line=str(line).translate(str.maketrans("0123456789","๐๑๒๓๔๕๖๗๘๙"))
    plate = stamp(line,size,color,serif,stroke)
    h,w = plate.shape[:2]
    x,y = round(x-anchor*w), round(y-h/2)
    if x < 0 or y < 0 or x+w>W or y+h>H or opacity <= 0:
        return
    target = image[y:y+h,x:x+w]
    a = plate[:,:,3:4].astype(np.float32)*(opacity/255)
    target[:] = target+(plate[:,:,:3].astype(np.float32)-target)*a


def rowgroups(path):
    # Read only GIS geometry from the zipped layer, never execute or unpack extras.
    with zipfile.ZipFile(path) as z:
        file = next(f for f in z.namelist() if f.lower().endswith(".shp"))
        data = io.BytesIO(z.read(file))
    with shapefile.Reader(shp=data) as source:
        for shape in source.iterShapes():
            yield shape


class Atlas:
    def __init__(self, project):
        root=project.resolve().parent
        self.p=p=json.loads(project.read_text(encoding="utf-8-sig"))
        lines=p.get("captions", [])
        if p.get("lineFile"):
            lines=local(root,p["lineFile"],{".txt"}).read_text(encoding="utf-8-sig").strip().splitlines()
        if len(lines)!=10 or any(not x.strip() for x in lines) or len(p["headlines"])!=10:
            raise ValueError("ใช้บท 10 วลีกับหัวเรื่องย่อย 10 ช่วง")
        for key in ("camera","years","progress","route"):
            rows=p[key]
            if len(rows)<2 or any(b[0]<=a[0] for a,b in zip(rows,rows[1:])):
                raise ValueError(f"ลำดับเวลาต้องเพิ่มขึ้นใน {key}")
        self.cos=math.cos(math.radians(p["latitude"]))
        if self.cos<.25 or min(x[3] for x in p["camera"])<=0:
            raise ValueError("ตรวจละติจูดและความกว้างมุมกล้อง")
        # A local equirectangular map with scale correct at the chosen parallel.
        frames=p["camera"]
        self.west=min(x-s*.51 for _,x,y,s in frames)-1
        self.east=max(x+s*.51 for _,x,y,s in frames)+1
        self.north=max(y+s*self.cos*.30 for _,x,y,s in frames)+1
        self.south=min(y-s*self.cos*.30 for _,x,y,s in frames)-1
        if self.west < -180 or self.east>180 or self.south < -90 or self.north>90:
            raise ValueError("กรอบภูมิภาคต้องไม่ข้ามเส้นวันที่หรือขั้วโลก")
        unit=min(82.,5500/(self.east-self.west),3300*self.cos/(self.north-self.south))
        self.dx,self.dy=unit,unit/self.cos
        width=math.ceil((self.east-self.west)*self.dx)
        height=math.ceil((self.north-self.south)*self.dy)
        def shapes(key):
            if not p.get(key):
                return
            for shape in rowgroups(local(root,p[key],{".zip"})):
                if not getattr(shape, "bbox", None):
                    continue
                west,south,east,north=shape.bbox
                if east<self.west or west>self.east or south>self.north or north<self.south:
                    continue
                xy=np.array(shape.points, dtype=np.float32)
                xy[:,0]=(xy[:,0]-self.west)*self.dx
                xy[:,1]=(self.north-xy[:,1])*self.dy
                yield np.split(np.rint(xy).astype(np.int32),list(shape.parts)[1:])
        land=np.zeros((height,width),np.uint8)
        for parts in shapes("land"):
            cv.fillPoly(land,parts,255)
        for parts in shapes("lakes"):
            cv.fillPoly(land,parts,0)
        if not land.any():
            raise ValueError("ไม่พบแผ่นดิน ตรวจไฟล์และกรอบแผนที่")
        shaded=np.full_like(land,206)
        if p.get("relief"):
            with zipfile.ZipFile(local(root,p["relief"],{".zip"})) as z:
                tif=next(n for n in z.namelist() if n.lower().endswith(".tif"))
                texture=Image.open(io.BytesIO(z.read(tif)))
                coords=((180+self.west)*texture.width/360,(90-self.north)*texture.height/180,
                        (180+self.east)*texture.width/360,(90-self.south)*texture.height/180)
                shaded=np.asarray(texture.resize((width,height),Image.Resampling.BICUBIC,
                                                 box=coords).convert("L"))
        # Sea bathymetry is intentionally decorative. Coast and rivers use GIS lines.
        delta=cv.distanceTransform(255-land,cv.DIST_L2,3)
        shore=np.uint8(np.clip(74-np.sqrt(delta)*7,0,74))
        del delta
        terrain=np.uint8(np.clip((shaded.astype(np.float32)-206)*1.25+115,28,182))
        bg=np.empty((height,width,3),np.uint8)
        for c,(base,ocean) in enumerate(((6,11),(7,32),(4,44))):
            bg[:,:,c]=np.where(land==255,terrain+base,shore//2+ocean)
        for parts in shapes("rivers"):
            cv.polylines(bg,parts,False,(60,99,110),1,cv.LINE_AA)
        cv.drawContours(bg,cv.findContours(land,cv.RETR_LIST,cv.CHAIN_APPROX_SIMPLE)[0],
                        -1,(194,187,153),1,cv.LINE_AA)
        # Fine 5-degree graticule stays attached to the terrain in every camera move.
        for x in range(-180,181,5):
            j=round((x-self.west)*self.dx)
            if 0<=j<width:
                bg[:,j]=cv.add(bg[:,j],10)
        for y in range(-90,91,5):
            j=round((self.north-y)*self.dy)
            if 0<=j<height:
                bg[j]=cv.add(bg[j],10)
        self.texture=bg
        self.soft=cv.GaussianBlur(bg,(5,5),.86)
        yy,xx=np.ogrid[-1:1:H*1j,-1:1:W*1j]
        sh=np.uint8(np.clip(298-71*xx**2-64*yy**2-119*yy**8,60,255))
        self.vignette=cv.merge([sh]*3)
        self.landmarks=np.array(p["route"],np.float64)

    def frame(self,t):
        p=self.p
        lon,lat,span=sample(p["camera"],t,True)
        sx=W/span
        sy=sx/self.cos
        def pos(x,y):
            return (round(W/2+(x-lon)*sx),round(H/2+(lat-y)*sy))
        k=sx/self.dx
        matrix=np.array([[k,0,W/2-(lon-self.west)*sx],[0,k,H/2-(self.north-lat)*sy]])
        im=cv.warpAffine(self.texture if k>.84 else self.soft,matrix,(W,H),flags=cv.INTER_LINEAR)
        cv.multiply(im,self.vignette,im,scale=1/255)
        for a,b,x,y,text in p.get("region_labels",[]):
            if a<=t<b:
                label(im,*pos(x,y),text,46,(203,211,201),True,opacity=min(1,(t-a)*4,(b-t)*4))
        progress=sample(p["progress"],t)[0]
        active=[pos(x,y) for mark,x,y in self.landmarks if mark<progress]
        head=pos(*sample(p["route"],progress))
        active.append(head)
        path=np.array(active,np.int32)
        thick=round(max(8,min(18,5+sx*.065)))
        for color,width in ((INK,thick+4),(RED,thick),(GOLD,2)):
            cv.polylines(im,[path],False,color,width,cv.LINE_AA)
        if len(active)>2:
            # Small dots mark intermediate landmarks along the route.
            for point in active[::4]:
                cv.circle(im,point,4,PAPER,-1,cv.LINE_AA)
        for r,c,stroke in [(round(20+11*math.sin(4*t)**2),GOLD,2),(14,INK,-1),(10,GOLD,-1)]:
            cv.circle(im,head,r,c,stroke,cv.LINE_AA)
        for a,b,x,y,style in p.get("events",[]):
            if not a<=t<b:
                continue
            px,py=pos(x,y)
            def line(ax,ay,bx,by,w=5,col=GOLD):
                cv.line(im,(px+ax,py+ay),(px+bx,py+by),col,w,cv.LINE_AA)
            cv.circle(im,(px,py),42,INK,-1,cv.LINE_AA)
            cv.circle(im,(px,py),41,GOLD,2,cv.LINE_AA)
            cv.ellipse(im,(px,py),(49,49),-90,0,360*curve((t-a)*1.6),RED,4,cv.LINE_AA)
            if style=="ship":
                cv.fillConvexPoly(im,np.int32([[px-27,py+8],[px+27,py+8],[px+17,py+21],[px-17,py+21]]),GOLD,cv.LINE_AA)
                line(-7,-24,-7,7,3)
                cv.fillConvexPoly(im,np.int32([[px-3,py-25],[px+18,py+2],[px-3,py+2]]),PAPER,cv.LINE_AA)
            elif style=="battle":
                for d in (-1,1):
                    line(-20*d,-20,21*d,21,5,PAPER)
                    line(6*d,20,20*d,6,5)
            elif style=="stop":
                line(-20,0,20,0,9,(255,119,76))
            else:
                raise ValueError("event ต้องเป็น ship, battle หรือ stop")
        for a,b,x,y,text,direction in p["labels"]:
            if not a<=t<b:
                continue
            px,py=pos(x,y)
            amount=min(curve((t-a)*4),curve((b-t)*4))
            mag=75+round((1-amount)*21)
            dx,dy,align={"top":(0,-mag-18,.5),"bottom":(0,mag+18,.5),
                         "right":(mag,0,0),"left":(-mag,0,1)}[direction]
            if not (0<px<W and 0<py<H) or not 211 < py+dy < 873:
                continue
            if not any(begin <= t < end and (mx,my)==(x,y) for begin,end,mx,my,_ in p.get("events",[])):
                cv.circle(im,(px,py),6,PAPER,-1,cv.LINE_AA)
            if amount>.2:
                cv.line(im,(px+int(dx*.62),py+int(dy*.62)),(px+int(dx*.82),py+int(dy*.70)),GOLD,2,cv.LINE_AA)
            label(im,px+dx,py+dy,text,51,PAPER,anchor=align,opacity=amount,stroke=4)
        # Map furniture. Separate the title and event from the fixed scale and time.
        chapter=min(9,int(t//6))
        cv.rectangle(im,(66,57),(74,166),GOLD,-1)
        label(im,97,77,p["title"],35,GOLD,anchor=0)
        label(im,97,137,p["headlines"][chapter],54,PAPER,True,0,1,3)
        label(im,1828,76,p["strap"],30,PAPER,anchor=1)
        label(im,1828,126,p["note"],29,(215,222,213),anchor=1)
        year=round(sample(p['years'],t)[0])
        stamp_text=f"{year}  {p['era']}".translate(str.maketrans("0123456789","๐๑๒๓๔๕๖๗๘๙"))
        radius=max(174,stamp(stamp_text,42,GOLD).shape[1]//2+32)
        for rad,col in [(39,GOLD),(37,INK)]:
            cv.line(im,(960-radius+36,971),(960+radius-36,971),col,2*rad,cv.LINE_AA)
        label(im,960,970,stamp_text,42,GOLD)
        # Longitude scale is approximate and varies with the centre latitude.
        step=111.32*math.cos(math.radians(lat))/sx
        nearest=min((10,20,50,100,200,500,1000,2000,5000),key=lambda k:abs(k/step-182))
        end=80+round(nearest/step)
        cv.line(im,(80,997),(end,997),PAPER,2)
        for x in (80,(80+end)//2,end):
            cv.line(im,(x,987),(x,999),PAPER,3)
        label(im,80,953,f"ราว {nearest} กม.",29,anchor=0)
        cv.line(im,(1628,983),(1832,983),(130,150,153),2)
        cv.line(im,(1628,983),(1628+round(t*204/60),983),GOLD,4)
        label(im,1832,948,f"{chapter+1:02d}   /   10",30,anchor=1)
        return im


def render(project,output):
    atlas=Atlas(project)
    output.parent.mkdir(exist_ok=True,parents=True)
    cmd=["ffmpeg","-v","error","-nostdin","-n","-f","rawvideo","-pix_fmt","rgb24",
         "-s","1920x1080","-r","30","-i","pipe:0","-an","-filter_threads","1","-vf",
         "scale=out_color_matrix=bt709,format=yuv420p","-colorspace","bt709","-color_trc","bt709",
         "-color_primaries","bt709","-c:v","libx264","-threads","1","-preset","veryfast","-crf","18",
         "-movflags","+faststart",str(output)]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as pipe:
        for i in range(FPS*60):
            pipe.stdin.write(atlas.frame(i/FPS))
        pipe.stdin.close()
        if pipe.wait():
            raise RuntimeError("FFmpeg เข้ารหัสภาพไม่สำเร็จ")


HTML = r"""<!doctype html>
<html lang="th"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; font-src data:; script-src 'unsafe-inline'; style-src 'unsafe-inline'">
<title>แผนที่เล่าเรื่อง</title>
<style>
@font-face{font-family:Thai;src:url(data:font/ttf;base64,__THAI__)}
@font-face{font-family:Book;src:url(data:font/ttf;base64,__BOOK__)}
@font-face{font-family:Digits;src:url(data:font/ttf;base64,__DIGITS__)}
html{background:#09171f;color:#f1e7d1;font:18px Thai,Digits,sans-serif}
body{margin:2vh auto;width:min(96vw,144vh)}
canvas{display:block;width:100%;height:auto;box-shadow:0 5px 45px #040a0f69}
nav{display:flex;gap:16px;align-items:center;margin-top:18px}input{accent-color:#ffd277;flex:1;min-width:32px}
button{font:inherit;border:0;border-radius:5px;padding:8px 22px;background:#ffd277;color:#0b171d}
p{line-height:1.6;min-height:1.75em}small{color:#a6b0ad}details{font:14px Digits,sans-serif}pre{white-space:pre-wrap}
</style>
</head><body>
<canvas id="atlas" width="1920" height="1080"></canvas>
<nav><button disabled id="go">เล่น</button><input disabled id="seek" type="range" aria-label="เลือกวินาที" min="0" max="60" step="0.01" value="0"><output id="stamp">0 / 60</output></nav>
<p id="caption">กำลังอ่านข้อมูลภูมิประเทศ</p>
<small>ภาพตัวอย่างสำหรับตรวจจังหวะ • ไม่มีเสียง • แผนที่ฐาน Natural Earth</small>
<details><summary>สิทธิ์การใช้ฟอนต์</summary><pre id="license"></pre></details>
<script>
'use strict';
const p=__PROJECT__, m=__PROJECTION__, $=id=>document.getElementById(id);
const base=new Image(), el=$('atlas'), ctx=el.getContext('2d',{alpha:false});
const ink='#0b171d', gold='#ffd277', paper='#fff9e2', red='#d33625';
const w=el.width,h=el.height;
const dim=ctx.createLinearGradient(0,0,0,h);
for(const [x,a] of [[0,.7],[.21,.03],[.7,0],[1,.83]]) dim.addColorStop(x,'rgba(0,12,21,'+a+')');
const ease=a=>a*a*(3-2*a);
function track(rows,t,smooth=false){
 if(t<=rows[0][0])return rows[0].slice(1);
 const k=rows.findIndex(a=>a[0]>t); if(k<0)return rows[rows.length-1].slice(1);
 const a=rows[k-1],b=rows[k];let u=(t-a[0])/(b[0]-a[0]);
 if(smooth)u=ease(u);
 return a.slice(1).map((v,i)=>v+(b[i+1]-v)*u);
}
function text(str,x,y,size=44,color=paper,align='center',book=false,fade=1){
 ctx.save();ctx.globalAlpha=fade;ctx.textBaseline='middle';ctx.textAlign=align;
 ctx.font=size+'px '+(book?'Book':'Thai')+',Digits,sans-serif';
 ctx.strokeStyle='rgba(6,19,26,.87)';ctx.lineWidth=size*.116;ctx.strokeText(str,x,y);
 ctx.fillStyle=color;ctx.fillText(str,x,y);ctx.restore();
}
function circle(x,y,r,color,line=0){
 ctx.beginPath();ctx.arc(x,y,r,0,2*Math.PI);
 if(line){ctx.strokeStyle=color;ctx.lineWidth=line;ctx.stroke()}else{ctx.fillStyle=color;ctx.fill()}
}
function path(points,color,line=0){
 ctx.beginPath();points.forEach(([x,y],i)=>i?ctx.lineTo(x,y):ctx.moveTo(x,y));
 if(line){ctx.strokeStyle=color;ctx.lineWidth=line;ctx.stroke()}else{ctx.fillStyle=color;ctx.fill()}
}
const thai=x=>String(x).replace(/[0-9]/g,n=>'๐๑๒๓๔๕๖๗๘๙'[+n]);
const geo=(x,y)=>[(x-m.west)*m.dx,(m.north-y)*m.dy];
function scene(seconds){
 const t=Math.min(60,Math.max(0,seconds)),i=Math.min(9,Math.floor(t/6));
 const [lon,lat,span]=track(p.camera,t,true), [cx,cy]=geo(lon,lat);
 const scale=w/(span*m.dx), pos=(x,y)=>[w/2+(x-lon)*m.dx*scale,h/2+(lat-y)*m.dy*scale];
 ctx.lineJoin='round';ctx.lineCap='round';ctx.imageSmoothingQuality='high';
 ctx.drawImage(base,cx-w/scale/2,cy-h/scale/2,w/scale,h/scale,0,0,w,h);
 ctx.fillStyle=dim;ctx.fillRect(0,0,w,h);
 for(const [a,b,x,y,name] of p.region_labels||[])if(t>=a&&t<b){
   text(name,...pos(x,y),46,'#cbd3c9','center',true,Math.min(1,(t-a)*4,(b-t)*4));
 }
 const [r]=track(p.progress,t),cursor=pos(...track(p.route,r));
 const pts=p.route.filter(wp=>wp[0]<r).map(wp=>pos(wp[1],wp[2]));
 pts.push(cursor);
 const thickness=Math.max(8,Math.min(18,5+w/span*.065));
 path(pts,ink,thickness+4);path(pts,red,thickness);path(pts,gold,2);
 for(let j=0;j<pts.length-1;j+=4)circle(...pts[j],4,paper);
 circle(...cursor,20+11*Math.sin(4*t)**2,gold,2);circle(...cursor,14,ink);circle(...cursor,10,gold);
 const live=(p.events||[]).filter(([a,b])=>t>=a&&t<b);
 for(const [a,b,x,y,k] of live){
   ctx.save();ctx.translate(...pos(x,y));circle(0,0,42,ink);circle(0,0,41,gold,2);
   ctx.beginPath();ctx.arc(0,0,49,-Math.PI/2,-Math.PI/2+2*Math.PI*ease(Math.min(1,(t-a)*1.6)));
   ctx.lineWidth=4;ctx.strokeStyle=red;ctx.stroke();
   if(k==='ship'){
     path([[-27,8],[27,8],[17,21],[-17,21]],gold);path([[-7,-24],[-7,7]],gold,3);
     path([[-3,-25],[18,2],[-3,2]],paper);
   }else if(k==='battle'){
     for(const d of [-1,1]){path([[-20*d,-20],[21*d,21]],paper,5);path([[6*d,20],[20*d,6]],gold,5)}
   }else{path([[-20,0],[20,0]],'#ff774c',9)}
   ctx.restore();
 }
 for(const [a,b,x,y,name,k] of p.labels)if(t>=a&&t<b){
   const [px,py]=pos(x,y),alpha=ease(Math.min(1,4*(t-a),4*(b-t))),d=75+(1-alpha)*21;
   const [dx,dy,align]=({top:[0,-d-18,'center'],bottom:[0,d+18,'center'],left:[-d,0,'right'],right:[d,0,'left']})[k];
   if(px<0||px>w||py+dy<211||py+dy>873)continue;
   if(!live.find(row=>row[2]===x&&row[3]===y))circle(px,py,6,paper);
   if(alpha>.2)path([[px+dx*.62,py+dy*.62],[px+dx*.82,py+dy*.70]],gold,2);
   text(name,px+dx,py+dy,51,paper,align,false,alpha);
 }
 path([[70,57],[70,166]],gold,8);text(p.title,97,82,35,gold,'left');
 text(p.headlines[i],97,143,54,paper,'left',true);text(p.strap,1828,82,30,paper,'right');
 text(p.note,1828,133,29,'#d7ded5','right');
 const label=thai(Math.round(track(p.years,t)[0]))+'  '+p.era;
 ctx.font='42px Thai,Digits';const rad=Math.max(174,ctx.measureText(label).width/2+32);
 for(const [radius,col] of [[39,gold],[37,ink]])path([[960-rad+36,971],[960+rad-36,971]],col,radius*2);
 text(label,960,978,42,gold);
 const km=111.32*Math.cos(lat*Math.PI/180)*span/w,vals=[10,20,50,100,200,500,1000,2000,5000];
 const val=vals.reduce((i,j)=>Math.abs(i/km-182)<Math.abs(j/km-182)?i:j),end=80+val/km;
 path([[80,997],[end,997]],paper,2);for(const q of [80,(80+end)/2,end])path([[q,987],[q,999]],paper,3);
 text('ราว '+thai(val)+' กม.',80,956,29,paper,'left');
 path([[1628,983],[1832,983]],'#829699',2);path([[1628,983],[1628+t*204/60,983]],gold,4);
 text(thai(String(i+1).padStart(2,'0')+'   /   10'),1832,952,30,paper,'right');
 $('stamp').textContent=t.toFixed(1)+' / 60';
 $('caption').textContent=p.captions[i];$('seek').value=t;
}
let id=0,playing=false,start=0;
function pause(){
 cancelAnimationFrame(id);playing=false;$('go').textContent='เล่น';
}
function tick(now){
 const t=Math.min(60,(now-start)/1000);
 scene(t);if(t<60)id=requestAnimationFrame(tick);else pause();
}
$('go').onclick=()=>{
 if(playing){pause();return}
 playing=true;$('go').textContent='พัก';
 let t=Number($('seek').value);start=performance.now()-(t>=60?0:t*1000);
 id=requestAnimationFrame(tick);
};
$('seek').oninput=()=>{pause();scene(Number($('seek').value))};
$('license').textContent=__OFL__;
base.src='data:image/jpeg;base64,__TERRAIN__';
window.ready=Promise.all([base.decode(),...['Thai','Book','Digits'].map(name=>document.fonts.load('48px '+name))]).then(()=>{
 scene(0);$('go').disabled=false;$('seek').disabled=false;return true;
});
window.capture=(t,png=false)=>{scene(t);return el.toDataURL(png?'image/png':'image/jpeg',.97).split(',')[1]};
</script></body></html>
"""


def export_page(project):
    """Generate one standalone HTML file. Raw data never becomes executable source."""
    import base64
    atlas=Atlas(project)
    p=dict(atlas.p)
    if p.get("lineFile"):
        p["captions"]=local(project.resolve().parent,p["lineFile"],{".txt"}).read_text(encoding="utf-8-sig").strip().splitlines()
    geo={k:getattr(atlas,k) for k in ("west","north","dx","dy")}
    texture=io.BytesIO()
    Image.fromarray(atlas.texture).save(texture,format="JPEG",quality=96,subsampling=0)
    def js(value):
        return json.dumps(value,ensure_ascii=True).replace("<","\\u003c").replace(">","\\u003e")
    doc=HTML
    for token,font in [("THAI","NotoLoopedThai-Bold.ttf"),("BOOK","NotoSerifThai-Bold.ttf"),("DIGITS","Kanit-SemiBold.ttf")]:
        doc=doc.replace("__"+token+"__",base64.b64encode((FONTS/font).read_bytes()).decode("ascii"))
    ofl="\n\n".join((FONTS/name).read_text(encoding="utf-8") for name in ("OFL.txt","OFL-Kanit.txt"))
    return (doc.replace("__TERRAIN__",base64.b64encode(texture.getvalue()).decode("ascii"))
               .replace("__OFL__",js(ofl)).replace("__PROJECTION__",js(geo))
               .replace("__PROJECT__",js(p)))


def render_canvas(project,output,preview=None):
    """Optional frame-accurate Chromium renderer, independent of real-time playback."""
    import base64, os, shutil
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RuntimeError("ติดตั้ง playwright และ Chromium ก่อนใช้ --browser หรือใช้ --canvas แทน") from exc
    if preview is not None and (not 0<=preview<=60 or output.suffix.lower()!='.png'):
        raise ValueError("--preview ต้องระบุวินาที 0 ถึง 60 และชื่อไฟล์ .png")
    with sync_playwright() as pw:
        html=export_page(project)
        exe=os.getenv("WORKSHOP_CHROME") or shutil.which("chromium") or shutil.which("google-chrome")
        browser=pw.chromium.launch(headless=True,executable_path=exe)
        try:
            page=browser.new_page()
            page.set_content(html,wait_until="load",timeout=120000)
            page.evaluate("window.ready")
            if preview is not None:
                output.write_bytes(base64.b64decode(page.evaluate("t => window.capture(t,true)",preview)))
                return
            cmd=["ffmpeg","-v","error","-nostdin","-n","-threads","1","-f","image2pipe",
                 "-framerate","30","-vcodec","mjpeg","-i","pipe:0","-an","-filter_threads","1",
                 "-vf","scale=in_color_matrix=bt601:out_color_matrix=bt709:out_range=tv,format=yuv420p",
                 "-colorspace","bt709","-color_trc","bt709","-color_primaries","bt709",
                 "-c:v","libx264","-threads","1","-preset","veryfast","-crf","18","-movflags","+faststart",str(output)]
            with subprocess.Popen(cmd,stdin=subprocess.PIPE) as pipe:
                for i in range(FPS*60):
                    encoded=page.evaluate("t => window.capture(t)",i/FPS)
                    pipe.stdin.write(base64.b64decode(encoded))
                pipe.stdin.close()
                if pipe.wait():
                    raise RuntimeError("FFmpeg เข้ารหัสภาพจาก Canvas ไม่สำเร็จ")
        finally:
            browser.close()


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("project",type=Path)
    ap.add_argument("output",type=Path)
    mode=ap.add_mutually_exclusive_group()
    mode.add_argument("--canvas",action="store_true",help="Export a standalone HTML player")
    mode.add_argument("--browser",action="store_true",help="Render via Playwright + Chromium")
    ap.add_argument("--preview",type=float,help="With --browser, export one PNG at this second")
    args=ap.parse_args()
    if args.preview is not None and not args.browser:
        ap.error("--preview requires --browser")
    if args.output.exists():
        ap.error("เลือกชื่อไฟล์ใหม่เพื่อไม่ให้เขียนทับงานเดิม")
    args.output.parent.mkdir(exist_ok=True,parents=True)
    if args.canvas and args.output.suffix.lower()=='.html':
        args.output.write_text(export_page(args.project),encoding="utf-8")
    elif args.canvas:
        ap.error("--canvas requires .html")
    elif args.browser:
        render_canvas(args.project,args.output,args.preview)
    else:
        render(args.project,args.output)
