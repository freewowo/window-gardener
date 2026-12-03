"""自动检测各形象每帧瞳孔/眼白，输出 EyeDef 初值（按尺寸+距离过滤干扰块）。"""
import os
import sys
sys.path.insert(0, os.path.dirname(__file__))
from pngutil import read_png


def components(mask, w, h, min_n=12):
    seen = [[False]*w for _ in range(h)]
    out = []
    for y in range(h):
        for x in range(w):
            if mask[y][x] and not seen[y][x]:
                stack=[(x,y)]; seen[y][x]=True; pts=[]
                while stack:
                    cx,cy=stack.pop(); pts.append((cx,cy))
                    for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
                        nx,ny=cx+dx,cy+dy
                        if 0<=nx<w and 0<=ny<h and mask[ny][nx] and not seen[ny][nx]:
                            seen[ny][nx]=True; stack.append((nx,ny))
                if len(pts)>=min_n:
                    xs=[p[0] for p in pts]; ys=[p[1] for p in pts]
                    out.append((len(pts), min(xs),min(ys),max(xs),max(ys), sum(xs)/len(pts),sum(ys)/len(pts)))
    return out


def is_pupil(skin, r,g,b,a):
    if a < 150: return False
    if skin == 'cat':   return r<70 and g<70 and b<70
    if skin == 'raccoon': return r<45 and g<45 and b<45      # 纯黑瞳，排除深棕眼罩
    if skin == 'tiger':   return r<135 and g<100 and b<80 and r>=g>=b and r-b>20
    return False


def is_white(skin, r,g,b,a):
    if a < 150: return False
    if skin == 'cat':     return r>235 and g>235 and b>235
    if skin == 'raccoon': return r>238 and g>230 and b>212   # 米白眼白
    if skin == 'tiger':   return r>205 and g>185 and b>160 and r>=g>=b
    return False


def pick(cands, hx, hy, maxdist, size_range):
    lo,hi=size_range
    ok=[c for c in cands if lo<=c[3]-c[1]+1<=hi and lo<=c[4]-c[2]+1<=hi]
    ok=[c for c in ok if abs(c[5]-hx)<maxdist and abs(c[6]-hy)<maxdist]
    if not ok: return None
    ok.sort(key=lambda c:(c[5]-hx)**2+(c[6]-hy)**2)
    return ok[0]


def analyze(skin, path, hints):
    w,h,im = read_png(path)
    pm=[[False]*w for _ in range(h)]; wm=[[False]*w for _ in range(h)]
    for y in range(h):
        for x in range(w):
            r,g,b,a = im[y][4*x:4*x+4]
            pm[y][x]=is_pupil(skin,r,g,b,a); wm[y][x]=is_white(skin,r,g,b,a)
    pcs=components(pm,w,h,16); wcs=components(wm,w,h,16)
    print('\n%s %-8s %dx%d'%(skin, os.path.basename(os.path.dirname(path))+'/'+os.path.basename(path), w,h))
    for hi,(hx,hy) in enumerate(hints):
        p=pick(pcs,hx,hy,22,(8,30))
        wn=pick(wcs,hx,hy,22,(14,40))
        if not p:
            print('  eye%d hint(%d,%d): NO PUPIL  all=%s'%(hi,hx,hy,
                  [(c[5],c[6],c[3]-c[1]+1,c[4]-c[2]+1) for c in pcs[:6]]))
            continue
        n,x0,y0,x1,y1,cx,cy=p
        pr=max(x1-x0+1,y1-y0+1)/2.0
        if wn:
            n2,wx0,wy0,wx1,wy1,wx,wy=wn
            rx=(wx1-wx0+1)/2.0; ry=(wy1-wy0+1)/2.0
            print('  eye%d: white(%.1f,%.1f) rx=%.1f ry=%.1f  pupil(%.1f,%.1f) pr=%.1f'
                  %(hi,wx,wy,rx,ry,cx,cy,pr))
        else:
            print('  eye%d: pupil(%.1f,%.1f) pr=%.1f  NO WHITE (all=%s)'
                  %(hi,cx,cy,pr,[(c[5],c[6],c[3]-c[1]+1,c[4]-c[2]+1) for c in wcs[:6]]))


HINTS={
 'cat':     {'idle':[(72,100),(142,98)], 'stalk':[(125,89)]},
 'raccoon': {'idle':[(42,65),(90,65)],   'stalk':[(34,71),(76,71)]},
 'tiger':   {'idle':[(40,58),(85,57)],   'stalk':[(46,60),(94,60)]},
}

if __name__=='__main__':
    skin=sys.argv[1]
    for act in ['idle','stalk']:
        for i in range(1,5):
            p='art/%s/%s/f%02d.png'%(skin,act,i) if skin!='cat' else ('art/sprites/idle/f%02d.png'%i if act=='idle' else 'art/moves/stalk/f%02d.png'%i)
            if os.path.exists(p): analyze(skin,p,HINTS[skin][act])
