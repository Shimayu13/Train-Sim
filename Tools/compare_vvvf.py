"""Run in Local/Spectrum with 48 kHz signed PCM16 references. Requires numpy and Pillow."""
import wave
import numpy as np
from PIL import Image, ImageDraw

def spectrum(path, start):
    with wave.open(path) as f:
        assert f.getframerate() == 48000 and f.getsampwidth() == 2
        f.setpos(start*48000)
        a = np.frombuffer(f.readframes(21*48000),'<i2').reshape(-1,f.getnchannels()).mean(1)
    frames = np.lib.stride_tricks.sliding_window_view(a,12000)[::2400][:400]
    return 20*np.log10(1+abs(np.fft.rfft(frames*np.hanning(12000),axis=1)[:,:751]))

def compare():
    out = Image.new('RGB',(1300,865),'#12192a')
    d = ImageDraw.Draw(out)
    for col,title in enumerate(['Recording','Previous','Revised']):
        d.text((70+col*410,10),title,fill='white')
    for row,(stock,path,start,lo,hi) in enumerate([
        (231,'231.wav',6,1500,2300),(233,'e233-3622.wav',10,900,1850),
        (235,'e234-1109.wav',31,2100,2650)]):
        y=60+row*275
        d.text((8,y-22),f'E{stock}   Hz',fill='#7adeca')
        for h in range(0,3001,500):
            d.text((14,y+226-h*230//3000),str(h))
        for col,(name,offset) in enumerate([(path,start),(f'old{stock}.wav',0),(f'../VVVF/E{stock}.wav',0)]):
            s=spectrum(name,offset)
            # Local spectral contrast relative to a 200 Hz neighbourhood.
            base=np.median(np.lib.stride_tricks.sliding_window_view(np.pad(s,((0,0),(25,25)),mode='edge'),51,axis=1),axis=2)
            v=np.clip((s-base).T[::-1]/32,0,1)
            rgb=np.stack([15+240*v**2,22+225*v,45+150*np.sin(v*2.8)],axis=2)
            x=70+col*410
            out.paste(Image.fromarray(rgb.astype('uint8')).resize((400,230)),(x,y))
            for t in range(0,20,5):
                d.text((x+t*20,y+232),str(t)+' s')
            print(stock,name,[4*int(lo//4+s[t*20:t*20+12,lo//4:hi//4].mean(0).argmax()) for t in (3,7,10,12)])
    out.save('comparison.png')

if __name__=='__main__':
    compare()
