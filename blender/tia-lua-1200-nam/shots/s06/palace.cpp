// A single glossy bounce in a corridor. Use the Embree 4 ABI shipped with bpy.
// Only triangles and one geometry ID. Extra words accommodate nested instance IDs.
#include <algorithm>
#include <cmath>
#include <vector>
#include <cstdint>

struct V {
    float x, y, z;
    V operator+(V b) const { return {x+b.x, y+b.y, z+b.z}; }
    V operator-(V b) const { return {x-b.x, y-b.y, z-b.z}; }
    V operator*(V b) const { return {x*b.x, y*b.y, z*b.z}; }
    V operator*(float s) const { return {x*s, y*s, z*s}; }
};
static float dot(V a, V b) { return a.x*b.x+a.y*b.y+a.z*b.z; }
static V unit(V v) { return v*(1.f/sqrtf(dot(v,v)+1.e-16f)); }
static float sat(float x) { return std::clamp(x,0.f,1.f); }
static float sq(float x) { return x*x; }
static float fract(float x) { return x-floorf(x); }
static float hash(unsigned k) {
    k ^= k>>16; k *= 0x7feb352d; k ^= k>>15; k *= 0x846ca68b; k ^= k>>16;
    return (k>>8)*(1.f/16777216);
}
struct alignas(16) Ray {
    V p; float near;
    V d; float time;
    float far; unsigned mask, id, flags;
    V normal; float u,v; unsigned prim,geom,padding[32];
    Ray(V o,V v,float r=100) : p(o),near(.00025f),d(v),time(0),far(r),mask(~0u),id(0),flags(0),geom(~0u) {}
};
extern "C" {
void *rtcNewDevice(const char *);
void *rtcNewScene(void *);
void *rtcNewGeometry(void *,int);
void rtcSetSharedGeometryBuffer(void *,int,unsigned,int,const void *,size_t,size_t,size_t);
void rtcCommitGeometry(void *);
unsigned rtcAttachGeometry(void *,void *);
void rtcCommitScene(void *);
void rtcIntersect1(void *,Ray *,void *);
void rtcOccluded1(void *,Ray *,void *);
void rtcReleaseGeometry(void *);
void rtcReleaseScene(void *);
void rtcReleaseDevice(void *);
}

struct Hall {
    void *scene;
    const int *mat;
    const V *color, *lamp;
    const unsigned *tri;
    const V *normals;
    float source;

    V silk(const Ray &r,V p,V eye,int m) const {
        if(m==3) return {.0006f,.0003f,.0002f}; // unlit face and hair
        auto f=tri+3*r.prim;
        V n=unit(normals[f[0]]*(1-r.u-r.v)+normals[f[1]]*r.u+normals[f[2]]*r.v);
        if(dot(n,eye)<0) n=n*(-1);
        float grazing=sq(1-sat(dot(n,eye)));
        V out={.0004f,.00018f,.00012f};
        // Extend the two jets up and out. Each section can be hidden by a different fold.
        for(int j=0;j<8;j++) {
            int i=j<4?j:1+j%2;
            V v=lamp[2*i]-p;
            if(j>=4) {
                float h=j<6?.61f:1.18f;
                v=v+V{(i==1?-.67f:.67f)*h,-.46f*h,h};
            }
            V l=unit(v);
            float c=dot(n,l);
            if(c<=0) continue;
            Ray shadow(p+n*.0006f,v,.998f);
            rtcOccluded1(scene,&shadow,nullptr);
            if(shadow.far<0) continue;
            float spec=sat(dot(n,unit(l+eye)));
            spec=sq(sq(sq(sq(spec))));
            float gloss=.018f*c+.09f*spec+.95f*grazing*sqrtf(c);
            if(m==1) gloss=.21f*c+1.4f*sq(spec);
            if(m==2) gloss*=1.9f;
            // The floor beam is flagged off the gown. The jets rake across its folds.
            float gain=i==3?.056f:(i==0?.53f:(j<4?4.f:2.1f));
            out=out+lamp[2*i+1]*V{1,.72f,.48f}*(gloss*gain/(.16f+dot(v,v)));
        }
        return out;
    }
    V shade(V o, V d, unsigned seed, float &z, float &wet, bool bounce) const {
        Ray r(o,d);
        rtcIntersect1(scene,&r,nullptr);
        z = r.far;
        if (normals) {
            if (r.geom==~0u) return {};
            wet=1;
            return silk(r,o+d*z,unit(d)*(-1),mat[r.prim]);
        }
        if (r.geom==~0u) return {.003f,.0012f,.001f};
        V p=o+d*z, n=unit(r.normal);
        if(dot(n,d)>0) n=n*(-1);
        int m=mat[r.prim];
        V dye=color[m];
        float gloss=.022f;
        V out={};
        if (m==6) {
            // Paper is brightest at the flame. Split bamboo ribs cast fine vertical shadows.
            float core=sq(sat(1.f-fabsf(n.z)));
            float rib=1-.55f*sat(10.f*(cosf(20*atan2f(n.x,n.y))-.86f));
            return (dye+V{4.f,1.8f,.35f}*core)*rib;
        }
        if (m==3) return dye;
        if (m==11) {
            float y=fabsf(fract(p.y/4)-.5f);
            float silk=.014f+.25f*expf(-sq(y*4.2f)-sq((p.z-2.6f)*.72f));
            if (p.z>4.5f || p.z<.45f) silk*=.07f;
            // Hard shadows travel much faster than their casters on the distant screens.
            V v=lamp[0]-p;
            Ray shadow(p+n*.00045f,v,.998f);
            rtcOccluded1(scene,&shadow,nullptr);
            float falloff=sat(dot(n,unit(v)))/(dot(v,v)+sq(source));
            return dye*(silk*.32f)+dye*lamp[1]*(shadow.far<0?0:falloff*.62f);
        }
        if (m==4) {
            float radius=sqrtf(sq(p.x)+sq(p.z-3.57f));
            float design=1.f+.68f*expf(-sq((radius-1.72f)*47))+.32f*sat(4*(cosf(96*atan2f(p.x,p.z-3.57f))-.7f));
            out=V{.15f,.062f,.013f}*(design*expf(-sq(radius*.52f)));
        }
        if (m==7 || m==8) {
            float rim=sq(sq(1-fabsf(dot(n,unit(d)))));
            float edge=fract(p.z*14+sin(23*p.x)*.17f);
            out=V{.14f,.055f,.014f}*(rim*(.35f+.65f*sat(n.z+.35f)));
            if(m==7 && edge<.06f) dye=dye+V{.09f,.045f,.013f};
        }
        if (m==5 && n.z>.99f) {
            float x=p.x*.94f, y=p.y*1.18f;
            x+=.5f*floorf(y);
            float joint=std::min(fabsf(fract(x)-.5f),.5f-fabsf(fract(y)-.5f));
            float stone=.8f+.2f*sinf(floorf(x+.5f)*52+floorf(y)*38);
            dye=dye*(stone*(.18f+.82f*sat(joint*130)));
            if (!bounce) {
                float scratch=.0014f*sinf(y*87+sinf(31*x))+.001f*sinf(151*y+4*x);
                V q=unit(d);
                q.z=-q.z+scratch+.006f*(hash(seed)-.5f);
                q.x+=.002f*(hash(seed+1)-.5f);
                float a,b;
                wet=(.18f+.56f*sq(sat(1-2*q.z)))*sat(joint*160)*stone;
                out=shade(p+V{0,0,.0005f},q,seed+2,a,b,true)*wet;
            }
            gloss=.012f;
        }
        if(m==1) gloss=.8f;
        if(m==10) out=out+V{.16f,.009f,.001f};
        if(m==12) gloss=.006f;
        if(m==13) gloss=.002f;
        V toEye=unit(d)*(-1);
        V ambient=V{.012f,.008f,.007f}*(1+.45f*n.z);
        out=out+dye*ambient;
        for(int i=0;i<=8;i++) {
            V v=lamp[2*i]-p;
            float e=dot(v,v)+(i==0?sq(source):.32f);
            V l=v*(1.f/sqrtf(e));
            float cosine=dot(n,l);
            if (cosine<0 && m!=7 && m!=8) continue;
            if (!i) {
                Ray shadow(p+n*.00045f,v,.998f);
                rtcOccluded1(scene,&shadow,nullptr);
                if (shadow.far<0) continue;
            }
            float spec=sat(dot(n,unit(l+toEye)));
            spec=sq(sq(sq(sq(spec))));
            spec=sq(spec);
            if (i==0) spec=sq(sq(spec));
            V diffuse=dye*(.3183f*std::max(0.f,cosine));
            if(m==7 || m==8) diffuse=diffuse*(m==8?.5f:.8f)+dye*(.11f*sat(-cosine));
            V bright=m==1?dye:V{1,1,1};
            out=out+(diffuse+bright*(gloss*spec*sat(6*cosine)))*lamp[2*i+1]*(1.f/e);
        }
        return out;
    }
};

extern "C" void trace(int w,int h,int spp,int nv,int nt,int lights,const V *v,const unsigned *tri,const int *mat,
                      const V *color,const V *lamp,const V *camera,V *hdr,float *z,float *wet,float *wings) {
    auto device=rtcNewDevice("threads=4");
    auto scene=rtcNewScene(device);
    auto g=rtcNewGeometry(device,0);
    // RTC_BUFFER_TYPE_VERTEX / INDEX and RTC_FORMAT_FLOAT3 / UINT3.
    rtcSetSharedGeometryBuffer(g,1,0,0x9003,v,0,sizeof(V),nv);
    rtcSetSharedGeometryBuffer(g,0,0,0x5003,tri,0,12,nt);
    rtcCommitGeometry(g);
    rtcAttachGeometry(scene,g);
    rtcReleaseGeometry(g);
    rtcCommitScene(scene);
    std::vector<V> normals;
    if(lights==4) {
        normals.resize(nv);
        for(int i=0;i<nt;i++) {
            auto f=tri+3*i;
            V a=v[f[1]]-v[f[0]], b=v[f[2]]-v[f[0]];
            V n=unit({a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x});
            for(int j=0;j<3;j++) normals[f[j]]=normals[f[j]]+n;
        }
        for(V &n:normals) n=unit(n);
    }
    Hall hall{scene,mat,color,lamp,tri,lights==4?normals.data():nullptr,camera[4].x};
    #pragma omp parallel for schedule(dynamic,4) num_threads(4)
    for (int y=0;y<h;y++) for (int x=0;x<w;x++) {
        int i=y*w+x;
        if(lights==4) {
            V ray=camera[1]+camera[2]*(x+.5f-.5f*w)+camera[3]*(y+.5f-.5f*h);
            V wall=camera[0]+ray*((camera[4].y-camera[0].y)/ray.y);
            Ray shadow(lamp[6],wall-lamp[6],1);
            rtcOccluded1(scene,&shadow,nullptr);
            wings[i]=shadow.far<0;
        }
        V sum={};
        float reflect=0;
        for(int s=0;s<spp;s++) {
            float dx=(s+.5f)/spp,dy=fract(.5f+s*.618034f);
            V d=camera[1]+camera[2]*(x+dx-.5f*w)+camera[3]*(y+dy-.5f*h);
            float depth, mirror=0;
            sum=sum+hall.shade(camera[0],d,i*53+s*123,depth,mirror,false);
            reflect+=mirror;
            if(s==spp/2) z[i]=depth;
        }
        hdr[i]=sum*(1.f/spp);
        wet[i]=reflect/spp;
    }
    rtcReleaseScene(scene);
    rtcReleaseDevice(device);
}
