# Shot 96: "Then one of them moved." Code-rendered: clean star field, one star starts drifting.
import numpy as np, subprocess, math
from PIL import Image, ImageDraw, ImageFilter
import sys
R = sys.argv[1] if len(sys.argv) > 1 else '.'   # project folder
W,H,FPS,D=1920,1080,30,10.0
src=Image.open(f'{R}/img/096.jpg').convert('RGB')          # 2720x1530
# 1) paint out the baked-in star + trail with a feathered patch of empty sky
box=(1140,200,1740,570); bw,bh=box[2]-box[0],box[3]-box[1]
patch=src.crop((120,20,120+bw,20+bh))
mask=Image.new('L',(bw,bh),0); ImageDraw.Draw(mask).rectangle((24,24,bw-24,bh-24),fill=255)
mask=mask.filter(ImageFilter.GaussianBlur(14))
src.paste(patch,box[:2],mask)
src.save(f'{R}/img/096_clean.jpg',quality=95)
bg=np.asarray(src.resize((int(W*1.06),int(H*1.06)),Image.LANCZOS)).astype(np.float32)
def ease(x): x=min(max(x,0),1); return x*x*(3-2*x)
# star sprite: core + glow + 4 thin spikes
S=161; c=S//2
yy,xx=np.mgrid[0:S,0:S]-c; r=np.hypot(xx,yy)+1e-3
glow=np.exp(-(r/4.4)**2)*1.0+np.exp(-(r/18)**2)*0.5
spk=(np.exp(-(np.abs(yy)/1.1)**2)*np.exp(-np.abs(xx)/44)+np.exp(-(np.abs(xx)/1.1)**2)*np.exp(-np.abs(yy)/44))*0.6
sprite=np.clip(glow+spk,0,1.6)
p0=np.array([1240.,250.]); p1=np.array([760.,395.])         # in 1920x1080 frame space
ff=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(FPS),'-i','-',
    '-c:v','libx264','-preset','medium','-crf','17','-pix_fmt','yuv420p',f'{R}/clips/096.mp4'],stdin=subprocess.PIPE)
N=int(D*FPS); trail=[]
for i in range(N):
    t=i/FPS
    z=ease(t/D)*0.04                                         # slow push-in
    ox=int((bg.shape[1]-W)/2*(1-z*10/1.0) if False else (bg.shape[1]-W)//2)
    sc=1+z; cw,ch=W/sc,H/sc
    cx,cy=bg.shape[1]/2,bg.shape[0]/2
    fr=Image.fromarray(bg.astype(np.uint8)).resize((W,H),Image.BILINEAR,box=(cx-cw/2,cy-ch/2,cx+cw/2,cy+ch/2))
    f=np.asarray(fr).astype(np.float32)
    m=ease((t-1.6)/7.6)                                      # still for 1.6 s, then glides
    pos=p0+(p1-p0)*m
    pos=np.array([W/2,H/2])+(pos-np.array([W/2,H/2]))*sc
    trail.append(pos.copy()); trail=trail[-14:]
    tw=0.88+0.12*math.sin(t*7.3)*math.sin(t*3.1+1)
    for k,tp in enumerate(trail[:-1]):                      # faint short fading trail
        a=(k+1)/len(trail)*0.10*min(1,m*6)
        x0,y0=int(tp[0])-c,int(tp[1])-c
        f[y0:y0+S,x0:x0+S]+= (sprite*a*255*0.5)[...,None]*np.array([0.85,0.9,1.0])
    x0,y0=int(pos[0])-c,int(pos[1])-c
    f[y0:y0+S,x0:x0+S]+= (sprite*tw*255)[...,None]*np.array([0.95,0.97,1.0])
    ff.stdin.write(np.clip(f,0,255).astype(np.uint8).tobytes())
ff.stdin.close(); ff.wait(); print('ok', ff.returncode)
