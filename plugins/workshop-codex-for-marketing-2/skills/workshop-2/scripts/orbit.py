"""Top-down visual explanation for the moon lesson. Generated locally at frame time."""
import numpy as np, cv2, math
from PIL import Image, ImageDraw,ImageFont
from pathlib import Path
from functools import lru_cache
@lru_cache
def base():
    bg=Image.new("RGB",(1920,1080),"#081524")
    d=ImageDraw.Draw(bg)
    for i in range(7):
        r=70*i
        d.ellipse((960-r,540-r,960+r,540+r),outline="#15344d",width=1)
    for t in range(0,360,3):
        d.arc((620,200,1300,880),t,t+1,fill="#74a6c4",width=4)
    d.rounded_rectangle((896,482,1024,598),radius=20,fill="#c0854c")
    d.rounded_rectangle((904,480,1016,583),radius=15,fill="#ffca79")
    d.rounded_rectangle((892,461,1028,485),radius=10,fill="#f3a24a")
    font=ImageFont.truetype(str(Path(__file__).resolve().parents[1]/"assets/fonts/Kanit-SemiBold.ttf"),27)
    d.text((960,527),"เก้าอี้",font=font,anchor="mm",fill="#3b2822")
    return np.asarray(bg)
def orbital(t,span,a):
    angle=a+120*min(1,max(t,0)/span)
    r=math.radians(angle)
    f=base().copy()
    cv2.ellipse(f,(960,540),(340,340),0,-90,int(angle-90),(59,232,197),5,cv2.LINE_AA)
    X,Y=int(960+340*math.sin(r)),int(540-340*math.cos(r))
    cv2.line(f,(960,540),(X,Y),(137,220,203),2,cv2.LINE_AA)
    for s in (1,-1):
        x,y=round(X+s*43*math.cos(r)),round(Y+s*43*math.sin(r))
        cv2.circle(f,(x,y),20,(36,159,150),-1,cv2.LINE_AA)
    cv2.circle(f,(X,Y),44,(64,223,203),-1,cv2.LINE_AA)
    cv2.circle(f,(X,Y),30,(253,200,159),-1,cv2.LINE_AA)
    for s in [1,-1]:
        x,y=round(X+s*11*math.cos(r)-14*math.sin(r)),round(Y+s*11*math.sin(r)+14*math.cos(r))
        cv2.circle(f,(x,y),4,(55,48,39),-1,cv2.LINE_AA)
    cv2.arrowedLine(f,(round(X-51*math.sin(r)),round(Y+51*math.cos(r))),(round(X-110*math.sin(r)),round(Y+110*math.cos(r))),(255,202,121),8,cv2.LINE_AA,tipLength=.38)
    return f
