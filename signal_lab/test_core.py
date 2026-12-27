import numpy as np
from .core import regular,markers,decompose,spectrum
def run():
    fs=12000;n=12000;t=np.arange(n)/fs
    x=(1+.45*np.sin(2*np.pi*120*t))*np.cos(2*np.pi*2400*t)
    r=regular(x,fs,0,512,1800,3000)
    assert abs(r['fft']['peaks'][0][0]-2400)<=1
    assert abs(r['envelope']['peaks'][0][0]-120)<=1
    assert abs(r['fft']['peaks'][0][1]-1)<1e-5
    print('FFT, envelope: ',r['fft']['peaks'][:1],r['envelope']['peaks'][:1])
    theory=dict(markers(1800,8,10,50,0))
    assert abs(theory['BPFO 外圈']-96)<1e-10
    assert abs(theory['BPFI 内圈']-144)<1e-10
    try:regular(x,fs,0,512,1000,fs)
    except ValueError:pass
    else:raise AssertionError('invalid band accepted')
    # Verify peak and amplitude calibration including even-length Nyquist.
    f,a=spectrum(np.cos(np.pi*np.arange(n)),fs)
    assert abs(a[-1]-1)<1e-5
    assert regular(np.zeros(64),fs,0,512)['stats'][4][1] is None
    t=np.arange(8192)/fs
    x=np.sin(2*np.pi*300*t)+.5*np.sin(2*np.pi*1200*t)+.2*np.sin(2*np.pi*3000*t)
    d=decompose(x,fs)
    print('VMD:',d['centers'],d['residual_rms'],d['converged'])
    assert len(d['modes'])==3 and d['residual_rms']<.1*np.sqrt(np.mean(x*x))
    assert np.allclose(d['centers'],[300,1200,3000],atol=90)
    print('Core test OK')
if __name__=='__main__':run()
