import numpy as np, subprocess, sys, os
SR=44100; out=sys.argv[1]; rng=np.random.default_rng(3)
def save(name,x,q=6):
    x=x/np.max(np.abs(x))*0.92
    raw=(x*32767).astype('<i2').tobytes(); p=f"{out}/{name}.ogg"
    subprocess.run(["ffmpeg","-y","-loglevel","error","-f","s16le","-ar",str(SR),"-ac","1","-i","-","-c:a","libvorbis","-q:a",str(q),p],input=raw,check=True)
    print(p, os.path.getsize(p), f"{len(x)/SR:.1f}s")
def onepole_lp(x,fc):
    a=np.exp(-2*np.pi*fc/SR); y=np.empty_like(x); s=0.0
    for i in range(len(x)): s=(1-a)*x[i]+a*s; y[i]=s
    return y
def lp(x,fc):  # быстрый ФНЧ через FFT
    X=np.fft.rfft(x); f=np.fft.rfftfreq(len(x),1/SR); X*=1/np.sqrt(1+(f/fc)**4); return np.fft.irfft(X,len(x))
def bp(x,lo,hi):
    X=np.fft.rfft(x); f=np.fft.rfftfreq(len(x),1/SR); X*=((f>lo)&(f<hi)); return np.fft.irfft(X,len(x))
def echoes(x,taps):
    y=x.copy()
    for d,g in taps:
        n=int(d*SR); y[n:]+=g*x[:-n]
    return y

# ---------- Сирена воздушной тревоги (электромеханическая, как городская) ----------
T=34.0; t=np.arange(int(SR*T))/SR
s=np.zeros_like(t)
up=t<6; s[up]=1-np.exp(-t[up]/1.9)
mid=(t>=6)&(t<27); tm=t[mid]-6; s[mid]=(1-np.exp(-6/1.9))*(0.80+0.20*np.cos(2*np.pi*tm/10.5))
s0=s[mid][-1]; dn=t>=27; s[dn]=s0*np.exp(-(t[dn]-27)/2.2)
s=np.convolve(s,np.ones(2000)/2000,'same')
def siren(speed,base):
    f=base*speed; ph=2*np.pi*np.cumsum(f)/SR
    amps=[1,0.55,0.32,0.2,0.12,0.07,0.04]
    w=sum(a*np.sin((k+1)*ph) for k,a in enumerate(amps))
    w*=1+0.04*np.sin(ph*0.5)             # неравномерность ротора
    return w*speed**1.6
main=siren(s,455)
far=siren(np.roll(s,int(0.9*SR)),447)*0.45   # вторая сирена дальше по городу
noise=bp(rng.standard_normal(len(t)),300,2500)*0.06*s
sig=lp(main+far+noise,2600)
sig=echoes(sig,[(0.12,0.42),(0.26,0.33),(0.41,0.27),(0.63,0.2),(0.9,0.14),(1.3,0.09),(1.8,0.06)])
sig*=np.minimum(1,t/0.3)*np.minimum(1,(T-t)/1.5)
save("alert_siren",sig)

# ---------- Отбой: мягкий колокольный сигнал ----------
T=6.0; t=np.arange(int(SR*T))/SR; y=np.zeros_like(t)
def bell(f0,start,dur=3.5,g=1.0):
    tt=t-start; m=tt>=0; v=np.zeros_like(t); x=tt[m]
    for ratio,amp,dec in [(1,1,1.6),(2.0,0.35,0.9),(3.0,0.12,0.5),(4.16,0.06,0.3)]:
        v[m]+=amp*np.sin(2*np.pi*f0*ratio*x)*np.exp(-x/dec)
    v[m]*=np.minimum(1,x/0.006); return v*g
for f0,st in [(659.25,0.0),(783.99,0.45),(1046.5,0.9)]: y+=bell(f0,st)
for f0 in (523.25,659.25,783.99): y+=bell(f0,1.8,g=0.45)
y=lp(y,5000); y=echoes(y,[(0.09,0.3),(0.21,0.2),(0.37,0.12)])
y*=np.minimum(1,(T-t)/1.2)
save("alert_clear",y)

# ---------- Мотор: тарахтящий двухтактник + винт, бесшовная петля 2 сек ----------
T=2.0; n=int(SR*T); t=np.arange(n)/SR; y=np.zeros(n)
N=216  # вспышек за 2 сек ~108 Гц
pos=(np.arange(N)+rng.normal(0,0.06,N))*n/N
L=int(0.03*SR); k=np.arange(L)/SR
for p in pos:
    a=1+rng.normal(0,0.18)
    pulse=a*(0.8*np.sin(2*np.pi*870*k)*np.exp(-k/0.0035)+np.sin(2*np.pi*270*k)*np.exp(-k/0.009))
    pulse[:60]+=a*0.6*rng.standard_normal(60)
    idx=(int(p)+np.arange(L))%n; np.add.at(y,idx,pulse)   # кольцевое наложение = бесшовность
prop=0.35*np.sin(2*np.pi*216*t)+0.15*np.sin(2*np.pi*432*t)
y=y/np.max(np.abs(y))+prop
y*=1+0.08*np.sin(2*np.pi*1.0*t)   # лёгкое «плавание» оборотов (целое число периодов)
Y=np.fft.rfft(y); f=np.fft.rfftfreq(n,1/SR); Y*=1/np.sqrt(1+(f/3500)**4); y=np.fft.irfft(Y,n)  # циклический ФНЧ
save("drone_buzz",y)
