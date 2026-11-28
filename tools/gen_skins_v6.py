import random
from PIL import Image
random.seed(14)
OUT='/home/claude/bpla-threat/src/main/resources/assets/bpla_threat/textures/entity/'
def n(c,a=8): d=random.randint(-a,a); return tuple(max(0,min(255,v+d)) for v in c)+(255,)
def rect(px,x,y,w,h,c,a=8):
    for i in range(w):
        for j in range(h): px[x+i,y+j]=n(c,a)
variants=[ # куртка, шапка, штаны, шарф, кожа, волосы
 ((40,55,95),(200,40,40),(50,70,120),(240,200,40),(224,180,150),(70,45,30)),
 ((85,95,55),(40,60,160),(45,45,50),(40,80,190),(210,165,135),(30,25,20)),
 ((30,30,34),(230,200,50),(60,80,130),(40,80,190),(230,190,160),(150,110,60)),
 ((150,35,40),(30,30,34),(55,75,125),(240,240,240),(220,175,145),(90,60,35)),
 ((95,65,45),(120,120,125),(40,40,45),(240,200,40),(200,150,120),(25,20,15)),
 ((95,100,108),(240,240,240),(50,65,110),(200,40,40),(228,186,158),(120,80,45)),
 ((30,40,70),(40,110,60),(70,70,75),(240,200,40),(215,170,140),(60,40,25)),
 ((110,30,50),(230,120,40),(45,60,105),(40,80,190),(225,182,152),(160,120,70)),
]
for vi,(jacket,hat,pants,scarf,skin,hair) in enumerate(variants):
    img=Image.new("RGBA",(64,64),(0,0,0,0)); px=img.load()
    # голова в стиле жителя: коробка 8x10x8 на (0,32), нос 2x4x2 на (32,32), шапка-слой 8x10x8 (+0.5) на (32,40)
    for (x,y,w,h) in ((0,0,64,16),): rect(px,x,y,w,h,(0,0,0),0)
    for x in range(64):
        for y in range(16): px[x,y]=(0,0,0,0)
    for (x,y,w,h) in ((8,32,8,8),(16,32,8,8),(0,40,8,10),(8,40,8,10),(16,40,8,10),(24,40,8,10)): rect(px,x,y,w,h,skin,6)
    rect(px,8,32,8,8,hair,6); rect(px,24,40,8,10,hair,6)
    for (x,y) in ((0,40),(16,40)): rect(px,x,y,8,4,hair,6)
    rect(px,8,40,8,2,hair,6)
    dark=tuple(int(v*0.45) for v in hair)+(255,)
    for x in range(9,15): px[x,43]=dark                                # монобровь, как у жителей
    for (x,c) in ((9,(250,250,250)),(10,(40,110,60)),(13,(40,110,60)),(14,(250,250,250))): px[x,44]=c+(255,)
    for x in range(10,14): px[x,48]=(120,70,60,255)                    # рот
    for x in range(8,16): px[x,49]=n(tuple(int(v*0.9) for v in skin),4)
    if vi%3==1:                                                        # щетина/борода у части
        for x in range(9,15):
            for y in (48,49): px[x,y]=n(tuple(int(v*0.8) for v in hair),5)
    # нос
    nose=tuple(int(v*0.92) for v in skin)
    for (x,y,w,h) in ((34,32,2,2),(36,32,2,2),(32,34,2,4),(34,34,2,4),(36,34,2,4),(38,34,2,4)): rect(px,x,y,w,h,nose,4)
    # шапка: верх целиком, бока/перёд/затылок — 3 верхних ряда, отворот
    rect(px,40,40,8,8,hat,10)
    for (x,y) in ((32,48),(40,48),(48,48),(56,48)): rect(px,x,y,8,3,hat,10)
    for x in range(32,64): px[x,50]=n(tuple(min(255,int(v*1.2)) for v in hat),6)
    if vi%2==0: px[44,40]=n((240,240,240),0); px[43,40]=n((240,240,240),0)
    # туловище: куртка
    for (x,y,w,h) in ((20,16,8,4),(28,16,8,4),(16,20,4,12),(20,20,8,12),(28,20,4,12),(32,20,8,12)): rect(px,x,y,w,h,jacket,8)
    for y in range(22,32): px[23,y]=n(tuple(int(v*0.6) for v in jacket),3)      # молния
    for x in range(16,40): px[x,20]=n(scarf,8); px[x,21]=n(scarf,8)              # шарф
    for y in range(22,27): px[25,y]=n(scarf,8); px[26,y]=n(scarf,8)              # конец шарфа
    for x in range(16,40): px[x,31]=n(tuple(int(v*0.7) for v in jacket),3)       # низ куртки
    # руки (правая, левая — зеркально)
    for (x,y,w,h) in ((44,16,4,4),(40,20,4,12),(44,20,4,12),(48,20,4,12),(52,20,4,12)): rect(px,x,y,w,h,jacket,8)
    rect(px,48,16,4,4,(35,30,30),4)
    for x in range(40,56):
        for y in (30,31): px[x,y]=n((35,30,30),4)                                  # перчатки
    # ноги
    for (x,y,w,h) in ((4,16,4,4),(0,20,4,12),(4,20,4,12),(8,20,4,12),(12,20,4,12)): rect(px,x,y,w,h,pants,8)
    rect(px,8,16,4,4,(40,30,25),4)
    for x in range(0,16):
        for y in (29,30,31): px[x,y]=n((50,35,25) if vi%3 else (30,30,30),5)        # ботинки
    img.save(OUT+f'protester/protester_{vi}.png')
# ракета
img=Image.new("RGBA",(64,64),(0,0,0,0)); px=img.load()
def box(u,v,w,h,d,c,band=None):
    for (x,y,ww,hh) in ((u+d,v,w,d),(u+d+w,v,w,d),(u,v+d,d,h),(u+d,v+d,w,h),(u+d+w,v+d,d,h),(u+2*d+w,v+d,w,h)):
        for i in range(ww):
            for j in range(hh):
                cc=c
                if band and (j%band[0])<band[1] and hh>8: cc=(30,30,30)
                px[x+i,y+j]=n(cc,6)
box(0,0,3,4,3,(70,70,75))
box(12,0,5,30,5,(215,215,210),band=(10,2))
box(0,36,12,7,1,(90,100,80)); box(26,36,1,7,12,(90,100,80))
img.save(OUT+'missile.png')
print("ok")
