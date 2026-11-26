import numpy as np, subprocess, sys, os
SR=44100; out=sys.argv[1]; rng=np.random.default_rng(7)
def save(name,x,q=5):
    x=x/np.max(np.abs(x))*0.92
    raw=(x*32767).astype('<i2').tobytes(); p=f"{out}/{name}.ogg"
    subprocess.run(["ffmpeg","-y","-loglevel","error","-f","s16le","-ar",str(SR),"-ac","1","-i","-","-c:a","libvorbis","-q:a",str(q),p],input=raw,check=True)
    print(name, os.path.getsize(p), f"{len(x)/SR:.1f}s")
def lp(x,fc):
    X=np.fft.rfft(x); f=np.fft.rfftfreq(len(x),1/SR); X*=1/np.sqrt(1+(f/fc)**4); return np.fft.irfft(X,len(x))
def bp(x,lo,hi):
    X=np.fft.rfft(x); f=np.fft.rfftfreq(len(x),1/SR); X*=((f>lo)&(f<hi)); return np.fft.irfft(X,len(x))
def echoes(x,taps):
    y=x.copy()
    for d,g in taps:
        n=int(d*SR); y[n:]+=g*x[:-n]
    return y
def T(s): return np.arange(int(SR*s))/SR

# выстрел ПВО: короткий хлопок + свист стрелы
t=T(0.6); n=rng.standard_normal(len(t))
thump=lp(n,900)*np.exp(-t/0.05)+0.6*np.sin(2*np.pi*90*t)*np.exp(-t/0.08)
whoosh=bp(n,1500,6000)*np.exp(-((t-0.12)/0.12)**2)*0.4
save("aa_shot", thump+whoosh)

# пуск ракеты: шипящий рёв, нарастание и уход
t=T(1.8); n=rng.standard_normal(len(t))
env=np.minimum(1,t/0.05)*np.exp(-t/0.9)
roar=lp(n,2500)*env + 0.3*bp(n,3000,8000)*env
save("aa_launch", echoes(roar,[(0.15,0.25),(0.4,0.12)]))

# взрыв в небе: далёкий раскатистый хлопок с эхом
t=T(4.0); n=rng.standard_normal(len(t))
boom=lp(n,600)*np.exp(-t/0.35)+0.8*np.sin(2*np.pi*48*t)*np.exp(-t/0.4)
crack=bp(n,800,3000)*np.exp(-t/0.06)*0.5
s=lp(boom+crack,1800)
save("sky_boom", echoes(s,[(0.3,0.5),(0.7,0.35),(1.2,0.25),(1.9,0.15),(2.6,0.08)]))

# сирена баллистики: та же электромеханическая сирена, но быстрые взлёты-спады (каждые ~2 сек), 22 сек
Tt=22.0; t=T(Tt)
spin=np.where(t<3,1-np.exp(-t/0.9),1.0)
spin=spin*(0.72+0.28*np.cos(2*np.pi*t/2.2))
spin=np.where(t>19, spin*np.exp(-(t-19)/1.2), spin)
f=470*spin; ph=2*np.pi*np.cumsum(f)/SR
w=sum(a*np.sin((k+1)*ph) for k,a in enumerate([1,0.55,0.32,0.2,0.12,0.07]))*spin**1.4
w=lp(w,2600); w=echoes(w,[(0.12,0.4),(0.27,0.3),(0.45,0.22),(0.8,0.14),(1.3,0.08)])
w*=np.minimum(1,t/0.2)*np.minimum(1,(Tt-t)/1.0)
save("ballistic_siren", w)

# свист ракеты: нисходящий свист + нарастающий рёв, ~3 сек
Tt=3.2; t=T(Tt); n=rng.standard_normal(len(t))
fw=2400*np.exp(-t/1.6)+400; ph=2*np.pi*np.cumsum(fw)/SR
whistle=np.sin(ph)*0.5*np.minimum(1,t/0.3)
roar=lp(n,1200)*(t/Tt)**2*1.4
save("missile_incoming", (whistle+roar)*np.minimum(1,(Tt-t)/0.05))

# гул толпы: много «голосов» — шумовые слоги с формантами, 8 сек
Tt=8.0; t=T(Tt); y=np.zeros_like(t)
for v in range(40):
    f0=rng.uniform(95,240); start=rng.uniform(0,Tt-1.0)
    for syl in range(rng.integers(3,9)):
        st=start+syl*rng.uniform(0.12,0.3)
        if st>Tt-0.3: break
        dur=rng.uniform(0.08,0.22); m=(t>=st)&(t<st+dur); tt=t[m]-st
        if not m.any(): continue
        src=np.sign(np.sin(2*np.pi*f0*tt*(1+0.05*np.sin(2*np.pi*3*tt))))
        vowel=rng.choice([500,700,350,600,450])
        y[m]+=0.3*src*np.sin(np.pi*tt/dur)*(1+0.5*np.sin(2*np.pi*vowel*tt))
y=bp(y,150,3000); y=echoes(y,[(0.07,0.4),(0.18,0.3),(0.33,0.2)])
y*=np.minimum(1,t/0.6)*np.minimum(1,(Tt-t)/0.8)
save("maidan_crowd", y)
