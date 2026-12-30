"""Check actual railheads against train paths on the six-track approach."""
from m46_spacing import *


def inspect(folder):
    _,data,idx=read(folder/files[0])
    t=np.loadtxt('Local/M453/tokaido.csv',delimiter=',',skiprows=1)
    jo=np.fromfile(folder/files[1],'<f4',offset=16).reshape(-1,8)[:,:2]
    paths=[jo]
    with (folder/files[2]).open('rb') as f:
        for _ in range(2):
            count=struct.unpack('<I',f.read(4))[0]
            paths.append(np.fromfile(f,'<f4',count*3).reshape(-1,3)[:,[0,2]])
    gaps=[]
    errors=[]
    for m in range(6400,9191,10):
        a=t[m+50]
        u=a[3:5][::-1]*[1,-1]
        i=m//100
        f=data[idx[1,i-1]:idx[1,i+2]].view('<u4').reshape(-1,3,4)
        p=f[f[:,0,3]>>24==15].view('<f4')[:,:,[0,2]]-a[1:3]
        along=p@a[3:5]
        select=(along.min(1)<=0)&(along.max(1)>=0)
        s=along[select]
        x=p[select]@u
        j,k=np.argmin(s,axis=1),np.argmax(s,axis=1)
        r=np.arange(len(j))
        points=np.sort(x[r,j]+(x[r,k]-x[r,j])*(-s[r,j])/np.maximum(s[r,k]-s[r,j],1e-9))
        rails=[(v.min()+v.max())/2 for v in np.split(points,np.where(np.diff(points)>.4)[0]+1)]
        assert len(rails)==12,(m,rails)
        centres=np.mean(np.reshape(rails,(6,2)),axis=1)
        gaps.append(np.diff(centres))
        for path,line in zip(paths,[2,5,3]):
            q=path-a[1:3]
            j=np.argmin(np.sum(q*q,axis=1))
            q=q[j-3:j+4]
            errors.append(abs(np.interp(0,q@a[3:5],q@u)-centres[line]))
    print('Sections',len(gaps),'minimum metres',np.min(gaps[17:-16],axis=0),'path deviation',max(errors))
    assert np.min(gaps[17:-16])>3.94 and max(errors)<.06


if __name__=='__main__':inspect(stage if (stage/files[0]).exists() else res)
