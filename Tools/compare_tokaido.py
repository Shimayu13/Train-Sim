"""Run in Local/Tokaido with east.wav (12 kHz PCM16) and old/new previews."""
import wave
import numpy as np
from PIL import Image, ImageDraw

def spectrum(path, start):
    with wave.open(path+'.wav') as f:
        fs = f.getframerate()
        assert f.getsampwidth() == 2 and fs in (12000,48000)
        f.setpos(start*fs)
        x = np.frombuffer(f.readframes(20*fs),'<i2').reshape(-1,f.getnchannels()).mean(1)
    frames = np.lib.stride_tricks.sliding_window_view(x,fs//20)[::fs//100]
    return 20*np.log10(.001+abs(np.fft.rfft(frames*np.hanning(fs//20),axis=1)[:,:201])/frames.shape[1])

def compare():
    out = Image.new('RGB',(1360,925),'#10172a')
    draw = ImageDraw.Draw(out)
    for j,title in enumerate(['E233  /  Recording','Previous','Revised']):
        draw.text((90+420*j,12),title,fill='white')
    for i,(name,t) in enumerate([('departure',736),('middle',856),('approach',964)]):
        y = 70+i*290
        draw.text((10,y-26),name.upper()+'   Hz',fill='#71dfcd')
        for h in range(0,4001,1000):
            draw.text((17,y+199-210*h//4000),str(h))
        for j,(path,start) in enumerate([('east',t),('old/'+name,0),('new/'+name,0)]):
            s = spectrum(path,start)
            contrast = s-np.median(s,axis=0)
            v = np.clip((contrast.T[::-1]+3)/25,0,1)
            pixels = np.stack([15+240*v**2,22+225*v,45+150*np.sin(v*2.8)],axis=2)
            x = 90+420*j
            out.paste(Image.fromarray(pixels.astype('uint8')).resize((400,210)),(x,y))
            for k in range(4):
                draw.text((x+100*k,y+214),str(start+k*5)+' s')
            band = s[:,55:175].mean(1)
            impact = np.percentile(band,95)-np.median(band)
            ring = np.percentile(s[:,147:149].max(1)-np.median(s[:,135:160],axis=1),95)
            label = f'Impact {impact:.1f} dB    |    2.95 kHz contrast {ring:.1f} dB'
            draw.text((x,y+235),label,fill='#71dfcd')
            print(name,path,label)
    out.save('comparison.png')

if __name__ == '__main__':
    compare()
