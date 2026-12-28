"""Local scientific signal processing for uniform and timestamped data."""
from __future__ import annotations
import numpy as np
from scipy import signal

def _starts(n,bins):
    widths,extra=divmod(n,bins)
    index=np.arange(bins)
    return widths*index+np.minimum(index,extra)


def curve(t,y,limit=1800):
    if len(y)<=limit:
        ix=np.arange(len(y))
    else:
        # Preserve array_split boundaries and first tied extrema.
        bins=limit//2
        width,extra=divmod(len(y),bins)
        cut=(width+1)*extra
        points=[np.array([0,len(y)-1])]
        for base,block,columns in ((0,y[:cut],width+1),(cut,y[cut:],width)):
            if len(block):
                view=block.reshape(-1,columns)
                starts=base+np.arange(len(view))*columns
                points.extend((starts+view.argmin(1),starts+view.argmax(1)))
        ix=np.unique(np.concatenate(points))
    return dict(x=t[ix].tolist(),y=y[ix].tolist())

def metrics(x):
    ac=x-x.mean();std=float(ac.std());peak=float(np.abs(ac).max())
    return [['均值',float(x.mean())],['RMS',float(np.sqrt(np.mean(x*x)))],['标准差',std],
            ['去均值峰值',peak],['峰值因子',peak/std if std>1e-12 else None],
            ['峭度（Pearson）',float(np.mean((ac/std)**4)) if std>1e-12 else None],['峰峰值',float(np.ptp(x))]]

def spectrum(x,fs):
    w=signal.windows.hann(len(x),sym=False)
    f=np.fft.rfftfreq(len(x),1/fs);amp=np.abs(np.fft.rfft((x-x.mean())*w))*2/w.sum()
    amp[0]/=2
    if len(x)%2==0:amp[-1]/=2
    return f,amp

def peaks(f,a):
    ids=signal.find_peaks(a)[0]
    if len(a)>2 and a[-1]>a[-2]:ids=np.r_[ids,len(a)-1]
    if not len(ids) or float(a.max())<1e-12:return []
    return [[float(f[i]),float(a[i])] for i in sorted(ids,key=lambda i:a[i],reverse=True)[:6]]

def markers(rpm,n,d,D,angle):
    if not (np.isfinite([rpm,n,d,D,angle]).all() and 0<rpm<=1e6 and n==int(n) and 2<=n<=100 and 0<d<D and 0<=angle<=90):
        raise ValueError('请核实转速、滚动体数、直径与接触角。两个直径需采用相同单位。')
    fr=rpm/60.;ratio=d/D*np.cos(np.deg2rad(angle))
    with np.errstate(over='ignore',invalid='ignore',divide='ignore'):
        bsf=D/(2*d)*fr*(1-ratio**2)
    if not np.isfinite(bsf):
        raise ValueError('几何参数超出可计算范围，请核对滚动体直径、节圆直径和单位。')
    return [['转频',fr],['BPFO 外圈',n/2*fr*(1-ratio)],['BPFI 内圈',n/2*fr*(1+ratio)],
            ['BSF 滚动体',bsf],['FTF 保持架',fr/2*(1-ratio)]]

def regular(x,fs,offset,nperseg,lo=0.,hi=0.):
    if not 64<=len(x)<=65536:raise ValueError('片段需在 64 至 65536 个采样点之间。')
    if not np.isfinite(x).all() or not 0<fs<=1e8 or np.abs(x).max()>1e9:raise ValueError('信号或采样率无效。')
    if nperseg not in (128,256,512,1024,2048):raise ValueError('请使用给定的 STFT 窗长。')
    nperseg=min(nperseg,len(x));ac=x-x.mean()
    if lo or hi:
        if not 0<lo<hi<fs/2:raise ValueError('带通范围必须大于 0 Hz 且小于奈奎斯特频率。')
        env_input=signal.sosfiltfilt(signal.butter(4,[lo,hi],btype='bandpass',fs=fs,output='sos'),ac)
    else:env_input=ac
    envelope=np.abs(signal.hilbert(env_input))
    f,a=spectrum(x,fs);ef,ea=spectrum(envelope,fs)
    sf,st,z=signal.stft(ac,fs=fs,nperseg=nperseg,noverlap=nperseg//2,window='hann',boundary=None,padded=False)
    mag=np.abs(z);peak_mag=float(mag.max())
    db=20*np.log10(np.maximum(mag/max(peak_mag,1e-30),1e-5))
    # Pool time and frequency for display only; retain physical bin edges.
    ts=_starts(len(st),min(180,len(st)))
    fslices=_starts(len(sf),min(256,len(sf)))
    time_pool=np.maximum.reduceat(db,ts,axis=1)
    pooled=np.maximum.reduceat(time_pool,fslices,axis=0)
    def edges(centers,groups,lower,upper):
        i=groups[1:]
        return [lower]+((centers[i-1]+centers[i])/2).tolist()+[upper]
    return dict(stats=metrics(x),wave=curve(offset+np.arange(len(x))/fs,x),
        fft=dict(x=f.tolist(),y=a.tolist(),peaks=peaks(f,a)),
        envelope=dict(x=ef.tolist(),y=ea.tolist(),peaks=peaks(ef,ea)),
        stft=dict(t_edges=edges(st+offset,ts,float(st[0]+offset-nperseg/fs/4),float(st[-1]+offset+nperseg/fs/4)),
                  f_edges=edges(sf,fslices,0.,fs/2),db=np.round(pooled.clip(-80,0),1).tolist(),
                  step=fs/nperseg,window=nperseg,peak=peak_mag),
        resolution=fs/len(x),band=[lo,hi] if lo else None)

def decompose(x,fs,k=3,alpha=2000.,iterations=180):
    """Mirrored, positive-frequency VMD updates with tau=0 (noise tolerance)."""
    x=x-x.mean();n=len(x)
    if not 256<=n<=8192 or not 2<=k<=5 or not 100<=alpha<=10000:raise ValueError('VMD 需要 256 至 8192 点、2 至 5 个模态，alpha 为 100 至 10000。')
    m=n//2;ext=np.r_[x[:m][::-1],x,x[-m:][::-1]]
    f=np.fft.rfftfreq(len(ext));spec=np.fft.rfft(ext)
    u=np.zeros((k,len(f)),complex);centers=np.arange(k)*.5/k
    converged=False
    for step in range(iterations):
        prev=u.copy()
        for j in range(k):
            # Alternating minimization of the augmented, bandwidth-penalized objective.
            u[j]=(spec-(u.sum(0)-u[j]))/(1+alpha*(f-centers[j])**2)
            p=np.abs(u[j])**2
            if p.sum()>1e-20:centers[j]=np.sum(f*p)/p.sum()
        delta=np.sqrt(np.sum(np.abs(u-prev)**2)/max(np.sum(np.abs(prev)**2),1e-24))
        if delta<1e-5:converged=True;break
    order=np.argsort(centers);centers=centers[order]
    modes=np.fft.irfft(u[order],n=len(ext),axis=1)[:,m:m+n]
    residual=x-modes.sum(0)
    t=np.arange(n)/fs
    return dict(centers=(centers*fs).tolist(),modes=[curve(t,mode,1000) for mode in modes],
                residual_rms=float(np.sqrt(np.mean(residual**2))),converged=converged,iterations=step+1,k=k,alpha=alpha)
