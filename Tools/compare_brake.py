import numpy as np,wave
from PIL import Image, ImageDraw
def scan(file,t,d,step=0.1):
 with wave.open(file+'.wav') as f:
  rate=f.getframerate()
  f.setpos(int(t*rate))
  a=np.frombuffer(f.readframes(int((d+.25)*rate)),'<i2').reshape(-1,f.getnchannels()).mean(1)[::rate//12000]
 w=np.lib.stride_tricks.sliding_window_view(a,3000)[::int(12000*step)]
 return 20*np.log10(1+abs(np.fft.rfft(w*np.hanning(3000),axis=1)[:,:751]))

# Run from Local/Brake. References are 12 kHz mono, previews 48 kHz stereo.
def chart(fast):
    out=Image.new('RGB',(1330,820),'#111927')
    draw=ImageDraw.Draw(out)
    for j,title in enumerate(['Recording','Previous','Revised']):
        draw.text((65+420*j,8), title,fill='white')
    for i,(model,high,stop) in enumerate([('231',226,463),('233',246,485),('235',772,280)]):
        y=55+i*255
        duration=15 if fast else 44
        top=800 if fast else 3000
        draw.text((4,y-20),'E'+model+' Hz',fill='#71dfcd')
        for h in range(0,top+1,top//4):
            draw.text((5,y+201-210*h//top),str(h))
        for j,prefix in enumerate(['','old/','new/']):
            t=(high-12 if fast else stop-42) if not j else (0 if fast else 36)
            s=scan(prefix+model,t,duration,0.05)
            smooth=np.median(np.lib.stride_tricks.sliding_window_view(
                np.pad(s,((0,0),(25,25)),mode='edge'),51,axis=1),axis=2)
            v=np.clip((s-smooth)[:,:top//4+1].T[::-1]/30,0,1)
            rgb=np.stack([15+240*v**2,22+225*v,45+150*np.sin(v*2.8)],axis=2)
            x=65+j*420
            out.paste(Image.fromarray(rgb.astype('uint8')).resize((405,210)),(x,y))
            for k in range(5):
                draw.text((x+k*96,y+213),str(round(t+duration*k*96/405,1))+' s')
            if fast:
                a=s[240:270].mean(axis=0)
                print(prefix+model,'peak 250-400 Hz',4*(63+a[63:101].argmax()))
    out.save('high.png' if fast else 'brake.png')

if __name__=='__main__':
    chart(True)
    chart(False)
