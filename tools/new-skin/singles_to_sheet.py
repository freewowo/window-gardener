"""把逐帧生成的 4 张单帧拼成 2x2 拼图（1024x1024，每格 512，留 40px 边距）。
用法: python singles_to_sheet.py <单帧目录> <输出拼图路径>
"""
import struct, zlib, os, glob, sys

def read_png(path):
    d=open(path,'rb').read(); p=8; idat=b''; w=h=bd=ct=0
    while p<len(d):
        n=struct.unpack_from('>I',d,p)[0]; t=d[p+4:p+8]; c=d[p+8:p+8+n]; p+=12+n
        if t==b'IHDR': w,h,bd,ct=struct.unpack_from('>IIBB',c,0)
        elif t==b'IDAT': idat+=c
        elif t==b'IEND': break
    ch=4 if ct==6 else 3; raw=zlib.decompress(idat); stride=w*ch
    rows=[]; prev=bytearray(stride); pos=0
    for y in range(h):
        f=raw[pos]; pos+=1; line=bytearray(raw[pos:pos+stride]); pos+=stride
        if f:
            for i in range(stride):
                a=line[i-ch] if i>=ch else 0; b=prev[i]; cp=prev[i-ch] if i>=ch else 0
                if f==1: line[i]=(line[i]+a)&255
                elif f==2: line[i]=(line[i]+b)&255
                elif f==3: line[i]=(line[i]+((a+b)//2))&255
                elif f==4:
                    pp=a+b-cp; pa=abs(pp-a); pb=abs(pp-b); pc=abs(pp-cp)
                    pr=a if pa<=pb and pa<=pc else (b if pb<=pc else cp)
                    line[i]=(line[i]+pr)&255
        rows.append(line); prev=line
    return w,h,ch,rows

def chunk(t,d):
    c=t+d; return struct.pack('>I',len(d))+c+struct.pack('>I',zlib.crc32(c)&0xffffffff)

src,out=sys.argv[1],sys.argv[2]
files=sorted(glob.glob(os.path.join(src,'*.png')), key=os.path.getmtime)
assert len(files)==4, 'need 4 frames, got %d' % len(files)
imgs=[read_png(f) for f in files]
CW=CH=1024; CELL=512; PAD=40; TW=CELL-2*PAD
canvas=bytearray(CW*CH*4)
for idx,(w,h,ch,rows) in enumerate(imgs):
    gy,gx=divmod(idx,2)
    for yy in range(TW):
        sy=min(int(yy*h/TW),h-1); r=rows[sy]
        oy=gy*CELL+PAD+yy
        for xx in range(TW):
            sx=min(int(xx*w/TW),w-1); i=sx*ch
            ox=gx*CELL+PAD+xx; o=(oy*CW+ox)*4
            canvas[o]=r[i]; canvas[o+1]=r[i+1]; canvas[o+2]=r[i+2]
            canvas[o+3]=r[i+3] if ch==4 else 255
raw=bytearray()
for y in range(CH):
    raw.append(0); raw+=canvas[y*CW*4:(y+1)*CW*4]
png=b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',CW,CH,8,6,0,0,0))+chunk(b'IDAT',zlib.compress(bytes(raw),6))+chunk(b'IEND',b'')
open(out,'wb').write(png)
print('sheet ->', out, len(png))
