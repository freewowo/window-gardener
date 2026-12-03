"""离线复刻 C++ DrawGaze，生成眼神向左/中/右的对比预览图，验证坐标与配色。"""
import os
import sys
sys.path.insert(0, os.path.dirname(__file__))
from pngutil import read_png, write_png

# 与 main.cpp 的 kGazeStyle 一致（RGB 语义，这里从 BGR 数组还原回 RGB 便于读图）
STYLE = {
 'raccoon': ((244,236,220), (6,7,7), (253,253,253)),
 'tiger':   ((236,218,196), (80,52,34), (253,253,253)),
}
# (cx,cy,rx,ry,pr) 每只眼
EYES = {
 'raccoon_idle': [(41.7,65.4,15,15,11.5),(90.1,65.3,15,15,11.5)],
 'tiger_idle':   [(39.3,57.1,13,13,9.5),(85.2,56.5,14,14,10.5)],
 'raccoon_stalk':[(34.1,71.0,12.5,12.5,9),(75.8,71.0,14,14,10.5)],
 'tiger_stalk':  [(28.6,59.8,13.5,13.5,10),(70.0,60.0,15,15,11.5)],
}


def draw_gaze(rows, w, h, eyes, style, gx, gy, scale=6):
    white, pupil, hi = style
    out = [bytearray(r) for r in rows]
    for (cx,cy,rx,ry,pr) in eyes:
        roomx, roomy = rx-pr, ry-pr
        px = cx + gx*roomx*0.86
        py = cy + gy*roomy*0.86
        px = max(cx-roomx, min(cx+roomx, px))
        py = max(cy-roomy, min(cy+roomy, py))
        hx, hy, hr = px-0.30*pr, py-0.36*pr, 0.22*pr
        for y in range(max(0,int(cy-ry)-1), min(h,int(cy+ry)+2)):
            for x in range(max(0,int(cx-rx)-1), min(w,int(cx+rx)+2)):
                ce=cp=ch=0.0
                for sy in range(8):
                    for sx in range(8):
                        fx=x+(sx+0.5)*0.125; fy=y+(sy+0.5)*0.125
                        ex=(fx-cx)/rx; ey=(fy-cy)/ry
                        if ex*ex+ey*ey<=1.0:
                            ce+=1.0
                            ddx=fx-px; ddy=fy-py
                            if ddx*ddx+ddy*ddy<=pr*pr: cp+=1.0
                        hdx=fx-hx; hdy=fy-hy
                        if hdx*hdx+hdy*hdy<=hr*hr: ch+=1.0
                if ce<=0 and ch<=0: continue
                ce/=64; cp/=64; ch/=64
                d=out[y]
                for c in range(3):
                    v=d[4*x+c]
                    v=v+(white[c]-v)*ce
                    if cp>0: v=v*(1-cp)+pupil[c]*cp
                    if ch>0: v=v+(hi[c]-v)*ch
                    d[4*x+c]=int(max(0,min(255,v+0.5)))
    return out


def sheet(paths, labels, out):
    ims=[read_png(p) for p in paths]
    # 每格按最大尺寸，放大 scale 倍
    sc=5
    cw=max(i[0] for i in ims)+8; ch=max(i[1] for i in ims)+8
    W=cw*sc*len(ims); H=ch*sc
    canvas=[bytearray(b'\xff\xff\xff\xff'*(W)) for _ in range(H)]
    for k,(w,h,rows) in enumerate(ims):
        ox0=k*cw*sc
        for y in range(H):
            for x in range(W-ox0):
                if x>=w*sc or y>=h*sc: continue
                sy=y//sc; sx=x//sc
                if sy>=h or sx>=w: continue
                p=rows[sy][4*sx:4*sx+4]
                a=p[3]/255.0
                R=int(p[0]*a+255*(1-a));G=int(p[1]*a+255*(1-a));B=int(p[2]*a+255*(1-a))
                canvas[y][4*(ox0+x):4*(ox0+x)+4]=bytes((R,G,B,255))
    write_png(out,W,H,canvas)
    print('sheet',W,H,out, labels)


if __name__=='__main__':
    key=sys.argv[1]           # raccoon_idle / tiger_stalk ...
    skin=key.split('_')[0]
    src='art/%s/%s/f01.png'%(skin, key[len(skin)+1:])
    w,h,rows=read_png(src)
    tmp=[]
    for tag,gx,gy in [('L',-1,0),('C',0,0),('R',1,0)]:
        g=draw_gaze(rows,w,h,EYES[key],STYLE[skin],gx,gy)
        p='.workbuddy/eyes/gaze_%s_%s.png'%(key,tag)
        write_png(p,w,h,g); tmp.append(p)
    sheet(tmp,[ 'L','C','R'], '.workbuddy/eyes/gaze_%s_compare.png'%key)
