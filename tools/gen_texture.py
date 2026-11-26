import random, sys
from PIL import Image
random.seed(7)
W,H=128,64
img=Image.new("RGBA",(W,H),(0,0,0,0))
px=img.load()
def noise(c,amt=10):
    d=random.randint(-amt,amt); return tuple(max(0,min(255,x+d)) for x in c)+(255,)
def face(x,y,w,h,base,ring=None,edge=True,axis_len=None):
    for i in range(w):
        for j in range(h):
            c=base
            if edge and (i==0 or j==0 or i==w-1 or j==h-1): c=tuple(int(v*0.82) for v in base)
            if ring and axis_len is not None:
                k = i if axis_len=='x' else j
                if k%ring==ring-1: c=tuple(int(v*0.7) for v in base)
            px[x+i,y+j]=noise(c)
def box(u,v,w,h,d,base,top=None,ring=None):
    top=top or tuple(min(255,int(c*1.12)) for c in base)
    bot=tuple(int(c*0.8) for c in base)
    # top/bottom: width w, height d (d runs along length for fuselage)
    face(u+d,v,w,d,top,ring,axis_len='y'); face(u+d+w,v,w,d,bot,ring,axis_len='y')
    # sides: east d x h, front w x h, west d x h, back w x h
    face(u,v+d,d,h,base,ring,axis_len='x'); face(u+d,v+d,w,h,base)
    face(u+d+w,v+d,d,h,base,ring,axis_len='x'); face(u+2*d+w,v+d,w,h,base)
GREY=(78,82,84); WING=(96,100,98); DARK=(40,40,42); PROP=(28,26,24); FIN=(88,92,90)
box(0,0,4,4,30,GREY,ring=6)          # фюзеляж
box(70,0,3,3,3,DARK)                  # нос
box(0,55,10,1,4,WING); box(0,49,16,1,4,WING); box(0,43,22,1,4,WING); box(0,36,30,1,5,WING)
box(70,10,1,6,5,FIN); box(84,10,1,6,5,FIN)
box(84,0,2,2,2,DARK)
box(94,0,1,8,1,PROP); box(100,0,8,1,1,PROP)
img.save(sys.argv[1]); print("saved")
