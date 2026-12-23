"""Предпросмотр небольших построек с настоящими формами блоков (плиты, ступени, люки, заборы, ковры…):
каждый блок → набор коробок плоского цвета, кадр считает маленький трассировщик на C (собирается сам).
Для проверки планировки без запуска игры."""
import ctypes, math, os, subprocess, sys
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'gen4'))
from voxview import color

C_SRC = r'''
#include <math.h>
#include <stdint.h>
typedef struct {float a[6]; float c[3]; float glow;} Box;
void render(const Box*b,int n,int W,int H,const float*eye,const float*f,const float*r,const float*u,float k,float zcut,uint8_t*out){
  for(int y=0;y<H;y++)for(int x=0;x<W;x++){
    float sx=(x+0.5f-W/2.0f)/k, sy=(H/2.0f-y-0.5f)/k, d[3],inv[3];
    float L=0; for(int i=0;i<3;i++){d[i]=f[i]+r[i]*sx+u[i]*sy;L+=d[i]*d[i];} L=sqrtf(L);
    for(int i=0;i<3;i++){d[i]/=L; inv[i]=1.0f/(fabsf(d[i])<1e-7f?1e-7f:d[i]);}
    float best=1e9f;int bi=-1,ax=0;
    for(int j=0;j<n;j++){const float*a=b[j].a;float t0=0.02f,t1=best;int ha=0;
      for(int i=0;i<3;i++){float p=(a[i]-eye[i])*inv[i],q=(a[i+3]-eye[i])*inv[i];if(p>q){float t=p;p=q;q=t;}
        if(p>t0){t0=p;ha=i;} if(q<t1)t1=q; if(t0>t1)break;}
      if(t0<=t1&&t0>0.02f&&t0<best){best=t0;bi=j;ax=ha;}}
    float c[3]={150,190,230};
    if(bi>=0){float s=ax==1?(d[1]<0?1.0f:0.62f):(ax==0?0.76f:0.88f); if(b[bi].glow>0)s=1.15f;
      float fog=1.0f/(1.0f+best*0.012f);
      float hx=eye[0]+d[0]*best,hy=eye[1]+d[1]*best,hz=eye[2]+d[2]*best;
      float e=0; {float q[3]={hx-floorf(hx+1e-4f),hy-floorf(hy+1e-4f),hz-floorf(hz+1e-4f)}; for(int i=0;i<3;i++)if(i!=ax&&(q[i]<0.035f||q[i]>0.965f))e=1;}
      if(e)s*=0.86f; for(int i=0;i<3;i++)c[i]=b[bi].c[i]*s*(0.45f+0.55f*fog);}
    for(int i=0;i<3;i++)out[(y*W+x)*3+i]=c[i]<0?0:c[i]>255?255:(uint8_t)c[i];}
}
'''
_lib = None


def lib():
    global _lib
    if _lib is None:
        open('/tmp/boxview.c', 'w').write(C_SRC)
        subprocess.check_call(['gcc', '-O3', '-march=native', '-ffast-math', '-shared', '-fPIC', '-o', '/tmp/boxview.so', '/tmp/boxview.c', '-lm'])
        _lib = ctypes.CDLL('/tmp/boxview.so')
    return _lib


ROT = {'north': 0, 'east': 1, 'south': 2, 'west': 3}


def turn(b, n):
    """Коробка в кубе 1×1×1, повёрнутая n раз по часовой (вид сверху): (x,z) → (1−z, x)."""
    x0, y0, z0, x1, y1, z1 = b
    for _ in range(n % 4):
        x0, z0, x1, z1 = 1 - z1, x0, 1 - z0, x1
    return (x0, y0, z0, x1, y1, z1)


EXTRA = [('concrete_stairs', None)]
SPECIAL = {'waxed_copper_bulb': (255, 214, 150), 'waxed_oxidized_cut_copper': (84, 158, 130), 'copper_grate': (120, 90, 70),
           '#top': (96, 145, 66), '#soil': (128, 92, 62), '#path': (150, 125, 80), 'polished_deepslate': (72, 72, 74), 'deepslate_tiles': (54, 54, 56),
           'cobbled_deepslate': (78, 78, 82), 'smooth_stone': (160, 160, 160), 'water': (60, 100, 210), 'moss': (90, 115, 45), 'shelf': (120, 85, 50),
           'packed_mud': (142, 106, 80), 'mud_brick': (137, 104, 79), 'observer': (90, 90, 90), 'lever': (120, 110, 100), 'ladder': (150, 115, 65)}


def col(st):
    n = st.split('[')[0].replace('minecraft:', '').replace('@wood', 'spruce')
    for k, c in SPECIAL.items():
        if n.startswith(k) or (k in n and not k.startswith('#') and k not in ('water', 'moss')): return c
    return color(n)


def shapes(st):
    n = st.split('[')[0].replace('minecraft:', '')
    p = dict(kv.split('=') for kv in st[st.index('[') + 1:-1].split(',')) if '[' in st else {}
    f = ROT.get(p.get('facing', 'north'), 0)
    if n.endswith('_slab'):
        t = p.get('type', 'bottom')
        return [(0, 0, 0, 1, .5, 1)] if t == 'bottom' else [(0, .5, 0, 1, 1, 1)] if t == 'top' else [(0, 0, 0, 1, 1, 1)]
    if n.endswith('_stairs'):
        top = p.get('half') == 'top'
        a = (0, .5, 0, 1, 1, 1) if top else (0, 0, 0, 1, .5, 1)
        b = (0, 0, 0, 1, .5, .5) if top else (0, .5, 0, 1, 1, .5)
        return [a, turn(b, f)]
    if 'carpet' in n or 'pressure_plate' in n: return [(0, 0, 0, 1, .07, 1)]
    if n.endswith('trapdoor'):
        if p.get('open') == 'true': return [turn((0, 0, .81, 1, 1, 1), f)]
        return [(0, .81, 0, 1, 1, 1)] if p.get('half') == 'top' else [(0, 0, 0, 1, .19, 1)]
    if n.endswith('_door'):
        if p.get('open') == 'true':
            return [turn((0, 0, 0, .19, 1, 1) if p.get('hinge', 'left') == 'left' else (.81, 0, 0, 1, 1, 1), f)]
        return [turn((0, 0, .81, 1, 1, 1), f)]
    if n.endswith('_fence') or n.endswith('_wall') or n == 'iron_bars' or n.endswith('_pane'):
        w = .125 if n.endswith('_fence') or 'bars' in n or 'pane' in n else .25
        o = [(.5 - w, 0, .5 - w, .5 + w, 1, .5 + w)]
        for d, k in ROT.items():
            if p.get(d) in ('true', 'low', 'tall'): o.append(turn((.5 - w * .7, .1, 0, .5 + w * .7, .9, .5), k))
        return o
    if n.endswith('wall_sign'): return [turn((0, .28, .875, 1, .78, 1), f)]
    if n.endswith('wall_banner'): return [turn((.05, -.8, .9, .95, .9, 1), f)]
    if n.endswith('_sign'): return [(.45, 0, .45, .55, .6, .55), (0, .55, .46, 1, 1.05, .54)]
    if n.endswith('_shelf'): return [turn((0, 0, .69, 1, 1, 1), f)]
    if n in ('lantern', 'soul_lantern', 'copper_lantern'): return [(.3, .06, .3, .7, .6, .7)]
    if n == 'ladder': return [turn((0, 0, .9, 1, 1, 1), f)]
    if n == 'lever': return [turn((.35, .25, .8, .65, .75, 1), f)]
    if n == 'chest': return [(.06, 0, .06, .94, .88, .94)]
    if n in ('decorated_pot',): return [(.06, 0, .06, .94, 1, .94)]
    if n.startswith('potted') or n == 'flower_pot': return [(.3, 0, .3, .7, .4, .7), (.2, .4, .2, .8, .95, .8)]
    if n.endswith('candle'): return [(.4, 0, .4, .6, .4, .6)]
    if n.endswith('_cake') or n == 'cake': return [(.06, 0, .06, .94, .5, .94)]
    if n.endswith('chain'): return [(.42, 0, .42, .58, 1, .58)]
    if n.endswith('button'): return [turn((.3, .35, .88, .7, .65, 1), f)]
    return [(0, 0, 0, 1, 1, 1)]


def view(cells, out, eye, target, size=(760, 480), fov=60, skip=None):
    """cells: {(x,y,z): состояние}. skip(x,y,z,state) → True, если блок не рисовать (срез)."""
    rows = []
    for (x, y, z), st in cells.items():
        if st in ('#air', '#safe', '#stair', '#clear', '#keep') or (skip and skip(x, y, z, st)): continue
        c = col(st)
        for b in shapes(st):
            rows.append([x + b[0], y + b[1], z + b[2], x + b[3], y + b[4], z + b[5], *c, 1.0 if 'bulb' in st or 'lantern' in st else 0.0])
    B = np.array(rows, dtype=np.float32)
    W, H = size
    f = np.array(target, float) - np.array(eye, float); f /= np.linalg.norm(f)
    r = np.array([-f[2], 0, f[0]]); r /= np.linalg.norm(r)
    u = np.cross(r, f)
    k = (H / 2) / math.tan(math.radians(fov) / 2)
    img = np.zeros((H, W, 3), dtype=np.uint8)
    fa = lambda a: np.asarray(a, dtype=np.float32).ctypes.data_as(ctypes.c_void_p)
    e_, f_, r_, u_ = (np.asarray(a, dtype=np.float32) for a in (eye, f, r, u))
    L = lib()
    L.render(B.ctypes.data_as(ctypes.c_void_p), len(B), W, H, *(a.ctypes.data_as(ctypes.c_void_p) for a in (e_, f_, r_, u_)),
             ctypes.c_float(k), ctypes.c_float(0), img.ctypes.data_as(ctypes.c_void_p))
    im = Image.fromarray(img)
    if out: im.save(out)
    return im
