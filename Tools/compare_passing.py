"""Run in Local/PassingAudio. References are mono 12 kHz, tests stereo 48 kHz."""
import wave
import numpy as np
from PIL import Image, ImageDraw

def spectrum(path,start):
    with wave.open(path+'.wav') as f:
        rate=f.getframerate()
        assert f.getsampwidth()==2
        f.setpos(start*rate)
        x=np.frombuffer(f.readframes(rate*16),'<i2').reshape(-1,f.getnchannels()).mean(1)
    w=np.lib.stride_tricks.sliding_window_view(x,rate//10)[::rate//40]
    return np.abs(np.fft.rfft(w*np.hanning(w.shape[1]),axis=1)[:,:400])**2

def compare():
    out=Image.new('RGB',(1350,720),'#101927')
    draw=ImageDraw.Draw(out)
    for col,title in enumerate(['Recording  /  candidate','Previous','Revised']):
        draw.text((75+425*col,15),title,fill='white')
    for i,(name,ref,start) in enumerate([('east','../Tokaido/east',816),('near','../Brake/235',173)]):
        y=80+i*330
        draw.text((6,y-28),['E233  /  Ofuna - Totsuka','E235  /  Kinshicho - Shin-Koiwa'][i],fill='#71dfcd')
        for hz in (0,250,500,1000,2000,4000):
            draw.text((12,y+215-220*(hz/4000)**0.5),str(hz))
        for j,(path,t) in enumerate([(ref,start),('old/'+name,0),('new/'+name,0)]):
            x=75+425*j
            p=spectrum(path,t)
            band=np.stack([10*np.log10(1+p[:,l:h].mean(1)) for l,h in
                           [(2,8),(8,22),(22,50),(50,100),(100,200),(200,400)]],axis=1)
            delta=band[160:360].mean(0)-band[:120].mean(0)
            print(path,delta.round(1))
            db=10*np.log10(1+p)
            indices=np.rint(np.linspace(1,0,220)**2*399).astype(int)
            change=db-np.mean(db[:120],axis=0)
            smooth=np.lib.stride_tricks.sliding_window_view(change,10,axis=0).mean(-1)
            v=np.clip((smooth[:,indices].T+4)/22,0,1)
            pixels=np.stack([15+240*v*v,22+225*v,45+150*np.sin(v*2.8)],axis=2)
            out.paste(Image.fromarray(pixels.astype('uint8')).resize((400,220)),(x,y))
            for k in range(4):
                draw.text((x+100*k,y+225),str(t+4*k)+' s')
            draw.text((x,y+252),f'80-210 Hz  {delta[1]:+.1f} dB     1-2 kHz  {delta[4]:+.1f} dB',fill='#71dfcd')
    out.save('comparison.png')

if __name__=='__main__':
    compare()
