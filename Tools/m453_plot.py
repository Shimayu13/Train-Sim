from m453_sources import cache,json,np
import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
plt.rcParams['font.family']='Hiragino Sans'
meta=json.loads((cache/'alignment.json').read_text())
fig,(top,bottom)=plt.subplots(2,1,figsize=(12,6),sharex=True,layout='constrained')
top.set_title('戸塚 → 横浜   上り線の推定縦断図     /     太線はトンネル区間',loc='left',fontsize=16)
for line,label,color in [('tokaido','東海道線','#ca5800'),('yokosuka','横須賀線','#1764a4')]:
    a=np.loadtxt(cache/(line+'.csv'),delimiter=',',skiprows=1)[5400:]
    for ax,y in [(top,a[:,5]+meta['datum_m']),(bottom,a[:,6]*1000)]:
        ax.plot(a[:,0]/1000,y,label=label,color=color)
        for lo,hi in meta[line]['tunnels']:
            i=slice(lo-5350,hi-5350+1)
            ax.plot(a[i,0]/1000,y[i],lw=5,color=color)
        for lo,hi in meta[line]['platforms'].values():
            ax.axvspan(lo/1000,hi/1000,color=color,alpha=.09)
for name,x in [('戸塚',5.55),('東戸塚',9.45),('保土ケ谷',14.52),('横浜',17.34)]:
    top.text(x,44,name,ha='center')
top.set_ylim(0,49)
top.legend(loc='center right')
top.set_ylabel('推定標高 (m)')
bottom.set_ylabel('勾配 (‰)')
bottom.set_xlabel('大船からのモデル上の距離 (km)     /     '+meta['credit'])
for ax in (top,bottom):
    ax.grid(alpha=.2)
    ax.set_xlim(5.35,17.7)
fig.savefig(cache/'profile.png',dpi=140)
