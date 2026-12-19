// Conservative exterior sampling for M3 passing stock. One byte per triangle.
#include <algorithm>
#include <cmath>
#include <vector>
using namespace std;
struct Point {float x,y,z; unsigned color;};
extern "C" void exterior(const Point* p,int count,unsigned char* keep) {
    constexpr int w=2200,h=850;
    vector<float> depth(w*h);
    vector<int> id(w*h);
    for(int view=0;view<12;view++) {
        float yaw=view%8*0.78539816f, pitch=view<8?.075f:(view<10?1.38f:-.38f);
        if(view>=8) yaw=(view%2?1:-1)*1.57079633f;
        float c=cos(yaw),s=sin(yaw),u=cos(pitch),v=sin(pitch);
        fill(depth.begin(),depth.end(),-100.f);
        fill(id.begin(),id.end(),-1);
        for(int i=0;i<count;i++){
            float x[3],y[3],z[3];
            for(int j=0;j<3;j++){
                auto a=p[i*3+j];
                float d=a.x*s+a.z*c;
                x[j]=1100+100*(a.x*c-a.z*s);
                y[j]=425+100*((a.y-2)*u-d*v);
                z[j]=(a.y-2)*v+d*u;
            }
            float ax=x[1]-x[0],ay=y[1]-y[0],bx=x[2]-x[0],by=y[2]-y[0];
            float det=ax*by-ay*bx;
            if(abs(det)<1e-6) continue;
            int left=max(0,int(ceil(*min_element(x,x+3)))), right=min(w-1,int(*max_element(x,x+3)));
            int top=max(0,int(ceil(*min_element(y,y+3)))),bottom=min(h-1,int(*max_element(y,y+3)));
            for(int row=top;row<=bottom;row++)for(int col=left;col<=right;col++){
                float dx=col-x[0],dy=row-y[0];
                float a=(dx*by-dy*bx)/det,b=(dy*ax-dx*ay)/det;
                if(a<0||b<0||a+b>1)continue;
                float d=z[0]+a*(z[1]-z[0])+b*(z[2]-z[0]);
                int k=row*w+col;
                if(d>depth[k]) {depth[k]=d;id[k]=i;}
            }
        }
        for(int i:id)if(i>=0)keep[i]=1;
    }
}
