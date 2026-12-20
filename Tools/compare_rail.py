"""Run from Local/Rail with 12 kHz mono references and 48 kHz stereo previews."""
import wave
import numpy as np
from PIL import Image, ImageDraw

def spectrum(path,start,length):
    with wave.open(path+'.wav') as f:
        rate=f.getframerate()
        assert rate in (12000,48000) and f.getsampwidth()==2
        f.setpos(round(start*rate))
        a=np.frombuffer(f.readframes(rate*8),'<i2').reshape(-1,f.getnchannels()).mean(1)
    size=length*(rate//12000)
    w=np.lib.stride_tricks.sliding_window_view(a,size)[::rate//200]
    return 20*np.log10(1+abs(np.fft.rfft(w*np.hanning(size),axis=1)[:,:length//3+1])/size)

def compare(route=False):
    out=Image.new('RGB',(1340,835),'#111927')
    draw=ImageDraw.Draw(out)
    for j,title in enumerate(['Recording (candidate)','Previous','Revised']):
        draw.text((80+415*j,10),title,fill='white')
    rows=[('pair','route',234,480),('ofuna','route',243,480)] if route else [
        ('joint','231',714,480),('turnout','233',820,480),('curve','233',820,2400)]
    for i,(name,model,start,length) in enumerate(rows):
        y=60+i*257
        draw.text((6,y-21),name.upper()+'  Hz',fill='#71dfcd')
        for h in range(0,4001,1000):
            draw.text((5,y+200-210*h//4000),str(h))
        for j,p in enumerate([model if route else '../Brake/'+model,'old/'+name,'new/'+name]):
            t=start if not j else 0
            s=spectrum(p,t,length)
            # Suppress spectral tilt with the time median, using the same dB scale.
            contrast=s-np.median(s,axis=0)
            v=np.clip((contrast.T[::-1]+3)/27,0,1)
            rgb=np.stack([15+240*v**2,22+225*v,45+150*np.sin(v*2.8)],axis=2)
            x=80+j*415
            out.paste(Image.fromarray(rgb.astype('uint8')).resize((400,210)),(x,y))
            for k in range(4):
                draw.text((x+k*100,y+215),str(t+k*2)+' s')
            if i==2:
                a=contrast[:,560:640]
                print(p,'peak 2800-3200 Hz',2800+5*np.argmax(np.percentile(a,95,axis=0)))
            else:
                a=contrast[:,32:].mean(1)
                print(p,'95th percentile, dB', round(float(np.percentile(a,95)),1))
    if route: out.crop((0,0,1340,570)).save('route.png')
    else: out.save('rail.png')
if __name__=='__main__':
    compare()
    compare(True)
