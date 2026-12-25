"""LE PETIT MOTEUR 3D DES FIGURES (outil : le jeu ne l'importe pas).

Il eclaire des formes simples (capsules, cones, ellipsoides, boites, toiles)
comme le ferait le soleil : lancer de rayons sur la carte graphique, un
soleil bas au nord-ouest, la lumiere du ciel, un rebond sur le sol, et
l'ombre portee sur une terre qui n'est pas dessinee. tools/cuire_figures.py
decrit les scenes (une bande, un village) et range les images dans
data/figures.

Le monde d'une figure est en metres : x vers la droite, y vers le fond,
z vers le haut. La camera est sans perspective, vue de trois quarts haut.
Chaque point rendu a trois couches (la lumiere s'additionne) :
  base   la couleur de tout ce qui n'est pas a la couleur du peuple
  teinte la lumiere recue par les etoffes du peuple (le jeu la multiplie par
         la couleur du peuple : une seule cuisson pour tous les peuples)
  alpha  ce que la figure et son ombre cachent du sol
  neige  (l'alpha de teinte) ou la neige tient, l'hiver : les toits, le bois,
         la terre battue ; pas les gens, ni le feu
"""

from __future__ import annotations

import math
import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import moderngl
import numpy as np

ELEV = math.radians(42.0)  # la camera, au-dessus de l'horizon
SUN = (-0.68, 0.46, 0.80)  # vers le soleil (nord-ouest, bas)

# Les matieres (voir matiere() dans le programme).
PEAU, CHEVEUX, CUIR, FOURRURE, ETOFFE, CHAUME, BOIS, TORCHIS, PIERRE, BRAISE = range(1, 11)
VANNERIE, BRONZE, POTERIE, LIN, CHARBON, VERDURE, TENTE, POIL, GALON, OR = range(11, 21)
TERRE, EPI, BRIQUE, OS = range(21, 25)

CAPSULE, ELLIPSE, BOITE, CONE, TOILE, TRIANGLE = range(6)


def norm(v):
    v = np.asarray(v, float)
    return v / (np.linalg.norm(v) or 1.0)


def quat(z=0.0, x=0.0, y=0.0):
    """Rotation : autour de z (le cap), puis de x (piquer), puis de y (pencher)."""

    def mul(a, b):
        aw, ax, ay, az = a
        bw, bx, by, bz = b
        return (
            aw * bw - ax * bx - ay * by - az * bz,
            aw * bx + ax * bw + ay * bz - az * by,
            aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw,
        )

    q = (math.cos(z / 2), 0, 0, math.sin(z / 2))
    q = mul(q, (math.cos(x / 2), math.sin(x / 2), 0, 0))
    q = mul(q, (math.cos(y / 2), 0, math.sin(y / 2), 0))
    return (q[1], q[2], q[3], q[0])


class Scene:
    """Des formes ; `pousse` les decale et les tourne (un repere local)."""

    def __init__(self, seed=1):
        self.p = []
        self.patches = []  # la terre battue : (x, y, rx, ry, cap, force)
        self.rng = np.random.default_rng(seed)
        self.o = np.zeros(3)
        self.a = 0.0
        self.k = 1.0
        self.v = None  # l'age des formes (0 : neuf, 1 : vieux) ; None : au hasard

    # --- le repere local
    def au(self, x, y, a=0.0, k=1.0, z=0.0):
        s = Scene.__new__(Scene)
        s.p, s.patches, s.rng = self.p, self.patches, self.rng
        s.o = self.pt((x, y, z))
        s.a, s.k, s.v = self.a + a, self.k * k, self.v
        return s

    def pt(self, v):
        x, y, z = (float(c) for c in v)
        c, s = math.cos(self.a), math.sin(self.a)
        return self.o + self.k * np.array([x * c - y * s, x * s + y * c, z])

    def vec(self, v):
        x, y, z = (float(c) for c in v)
        c, s = math.cos(self.a), math.sin(self.a)
        return self.k * np.array([x * c - y * s, x * s + y * c, z])

    def _add(self, typ, mat, centre, rayon, a, ra, b, rb, c, extra):
        v = float(self.rng.random())
        self.p.append(
            [*centre, rayon + 0.02, typ, mat, v if self.v is None else self.v, self.k, *a, ra, *b, rb, *c, extra]
        )

    # --- les formes
    def capsule(self, a, b, ra, rb, mat):
        a, b, ra, rb = self.pt(a), self.pt(b), ra * self.k, rb * self.k
        if np.linalg.norm(b - a) <= abs(ra - rb) + 1e-4:
            r = max(ra, rb)
            q = a if ra >= rb else b
            return self._add(ELLIPSE, mat, q, r, q, 0, (r, r, r), 0, (0, 0, 0), 1)
        m = (a + b) / 2
        self._add(CAPSULE, mat, m, np.linalg.norm(b - a) / 2 + max(ra, rb), a, ra, b, rb, (0, 0, 0), 0)

    def cone(self, a, b, ra, rb, mat):
        a, b, ra, rb = self.pt(a), self.pt(b), ra * self.k, rb * self.k
        m = (a + b) / 2
        self._add(CONE, mat, m, math.hypot(np.linalg.norm(b - a) / 2, max(ra, rb)), a, ra, b, rb, (0, 0, 0), 0)

    def boule(self, c, r, mat, z=0.0, x=0.0, y=0.0):
        r = (r, r, r) if np.isscalar(r) else r
        c, r = self.pt(c), np.array(r, float) * self.k
        q = quat(z + self.a, x, y)
        self._add(ELLIPSE, mat, c, float(max(r)), c, 0, r, 0, q[:3], q[3])

    def boite(self, c, h, mat, z=0.0, x=0.0, y=0.0):
        c, h = self.pt(c), np.array(h, float) * self.k
        q = quat(z + self.a, x, y)
        self._add(BOITE, mat, c, float(np.linalg.norm(h)), c, 0, h, 0, q[:3], q[3])

    def toile(self, a, u, v, mat, tri=False, e=0.0):
        a, u, v = self.pt(a), self.vec(u), self.vec(v)
        if tri:
            m = a + (u + v) / 3
            r = max(np.linalg.norm(a - m), np.linalg.norm(a + u - m), np.linalg.norm(a + v - m))
        else:
            m = a + (u + v) / 2
            r = max(np.linalg.norm(u + v), np.linalg.norm(u - v)) / 2
        self._add(TRIANGLE if tri else TOILE, mat, m, r, a, e, u, 0, v, 0)

    def terre(self, x, y, rx, ry, a=0.0, force=1.0, sombre=0.0, haut=0.0):
        o = self.pt((x, y, 0))
        self.patches.append([o[0], o[1], rx * self.k, ry * self.k, a + self.a, force, sombre, haut * self.k])


_VERT = "#version 330\nin vec2 pos; void main(){ gl_Position=vec4(pos,0.,1.); }"

_FRAG = """#version 330
uniform sampler2D tP; uniform sampler2D tT; uniform int N, NT; uniform vec2 taille, origine; uniform float pas; uniform int graine;
uniform vec3 oeil, droite, haut, soleil; uniform float flouSoleil;
layout(location=0) out vec4 sBase; layout(location=1) out vec4 sTeinte;
const float PI=3.14159265;
uint etat;
float al(){ etat=etat*747796405u+2891336453u; uint w=((etat>>((etat>>28u)+4u))^etat)*277803737u; w=(w>>22u)^w; return float(w)/4294967295.; }
float h11(float p){ p=fract(p*.1031); p*=p+33.33; p*=p+p; return fract(p); }
float h31(vec3 p){ p=fract(p*.1031); p+=dot(p,p.zyx+31.32); return fract((p.x+p.y)*p.z); }
float br(vec3 p){ vec3 i=floor(p),f=fract(p); f=f*f*(3.-2.*f);
 return mix(mix(mix(h31(i),h31(i+vec3(1,0,0)),f.x),mix(h31(i+vec3(0,1,0)),h31(i+vec3(1,1,0)),f.x),f.y),
            mix(mix(h31(i+vec3(0,0,1)),h31(i+vec3(1,0,1)),f.x),mix(h31(i+vec3(0,1,1)),h31(i+vec3(1,1,1)),f.x),f.y),f.z); }
float fb(vec3 p){ return br(p)*.55+br(p*2.1+7.)*.3+br(p*4.3+3.)*.15; }
vec4 P(int i,int k){ return texelFetch(tP,ivec2(k,i),0); }
vec3 tourne(vec4 q, vec3 v){ return v+2.*cross(q.xyz,cross(q.xyz,v)+q.w*v); }
vec3 detourne(vec4 q, vec3 v){ return tourne(vec4(-q.xyz,q.w),v); }
float dot2(vec3 v){ return dot(v,v); }
vec4 capsule(vec3 ro, vec3 rd, vec3 pa, vec3 pb, float ra, float rb){
 vec3 ba=pb-pa,oa=ro-pa,ob=ro-pb; float rr=ra-rb,m0=dot(ba,ba),m1=dot(ba,oa),m2=dot(ba,rd),m3=dot(rd,oa),m5=dot(oa,oa),m6=dot(ob,rd),m7=dot(ob,ob);
 float d2=m0-rr*rr,k2=d2-m2*m2,k1=d2*m3-m1*m2+m2*rr*ra,k0=d2*m5-m1*m1+m1*rr*ra*2.-m0*ra*ra,h=k1*k1-k0*k2; if(h<0.) return vec4(-1.);
 float t=(-sqrt(h)-k1)/k2,y=m1-ra*rr+t*m2; if(y>0.&&y<d2) return vec4(t,normalize(d2*(oa+t*rd)-ba*y));
 float h1=m3*m3-m5+ra*ra,h2=m6*m6-m7+rb*rb; if(max(h1,h2)<0.) return vec4(-1.); vec4 r=vec4(1e20);
 if(h1>0.){ t=-m3-sqrt(h1); r=vec4(t,(oa+t*rd)/ra); } if(h2>0.){ t=-m6-sqrt(h2); if(t<r.x) r=vec4(t,(ob+t*rd)/rb); } return r; }
vec4 cone(vec3 ro, vec3 rd, vec3 pa, vec3 pb, float ra, float rb){
 vec3 ba=pb-pa,oa=ro-pa,ob=ro-pb; float m0=dot(ba,ba),m1=dot(oa,ba),m2=dot(rd,ba),m3=dot(rd,oa),m5=dot(oa,oa),m9=dot(ob,ba);
 if(m1<0.){ if(dot2(oa*m2-rd*m1)<(ra*ra*m2*m2)) return vec4(-m1/m2,-ba*inversesqrt(m0)); }
 else if(m9>0.){ if(dot2(ob*m2-rd*m9)<(rb*rb*m2*m2)) return vec4(-m9/m2,ba*inversesqrt(m0)); }
 float rr=ra-rb,hy=m0+rr*rr,k2=m0*m0-m2*m2*hy,k1=m0*m0*m3-m1*m2*hy+m0*ra*(rr*m2),k0=m0*m0*m5-m1*m1*hy+m0*ra*(rr*m1*2.-m0*ra),h=k1*k1-k2*k0; if(h<0.) return vec4(-1.);
 float t=(-k1-sqrt(h))/k2,y=m1+t*m2; if(y<0.||y>m0) return vec4(-1.); return vec4(t,normalize(m0*(m0*(oa+t*rd)+rr*ba*ra)-ba*hy*y)); }
vec4 forme(int i, vec3 ro, vec3 rd){
 vec4 t1=P(i,1),a=P(i,2),b=P(i,3),c=P(i,4); int ty=int(t1.x+.5);
 if(ty==0) return capsule(ro,rd,a.xyz,b.xyz,a.w,b.w);
 if(ty==3) return cone(ro,rd,a.xyz,b.xyz,a.w,b.w);
 if(ty==1){ vec3 o=detourne(c,ro-a.xyz)/b.xyz,d=detourne(c,rd)/b.xyz; float A=dot(d,d),B=dot(o,d),C=dot(o,o)-1.,h=B*B-A*C; if(h<0.) return vec4(-1.); float t=(-B-sqrt(h))/A; return vec4(t,normalize(tourne(c,(o+t*d)/b.xyz))); }
 if(ty==2){ vec3 o=detourne(c,ro-a.xyz),d=detourne(c,rd); d=mix(d,vec3(1e-5),lessThan(abs(d),vec3(1e-5))); vec3 m=1./d,n=m*o,k=abs(m)*b.xyz,t1_=-n-k,t2_=-n+k; float tn=max(max(t1_.x,t1_.y),t1_.z),tf=min(min(t2_.x,t2_.y),t2_.z); if(tn>tf||tf<0.) return vec4(-1.); return vec4(tn,tourne(c,-sign(d)*step(t1_.yzx,t1_.xyz)*step(t1_.zxy,t1_.xyz))); }
 vec3 n=cross(b.xyz,c.xyz); float dn=dot(rd,n); if(abs(dn)<1e-9) return vec4(-1.); vec3 o=a.xyz-ro; float t=dot(o,n)/dn; vec3 q=ro+t*rd-a.xyz; float uu=dot(b.xyz,b.xyz),vv=dot(c.xyz,c.xyz),uv=dot(b.xyz,c.xyz),qu=dot(q,b.xyz),qv=dot(q,c.xyz),D=uu*vv-uv*uv; float u=(qu*vv-qv*uv)/D,v=(qv*uu-qu*uv)/D;
 if(u<0.||v<0.||(ty==4&&(u>1.||v>1.))||(ty==5&&u+v>1.)) return vec4(-1.); return vec4(t,normalize(n)*(dn>0.?-1.:1.)); }
bool bulle(int i, vec3 ro, vec3 rd, float tm){ vec4 s=P(i,0); vec3 o=ro-s.xyz; float b=dot(o,rd),c=dot(o,o)-s.w*s.w; if(c<0.) return true; if(b>0.) return false; float h=b*b-c; return h>0.&&-b-sqrt(h)<tm; }
bool ombre(vec3 ro, vec3 rd){ for(int i=0;i<N;i++) if(bulle(i,ro,rd,1e9)){ float t=forme(i,ro,rd).x; if(t>.004) return true; } return false; }
float touche(vec3 ro, vec3 rd, out vec3 n, out int id){ float tm=1e9; id=-1; for(int i=0;i<N;i++) if(bulle(i,ro,rd,tm)){ vec4 h=forme(i,ro,rd); if(h.x>.002&&h.x<tm){ tm=h.x; n=h.yzw; id=i; } } if(rd.z<0.){ float t=-ro.z/rd.z; if(t>0.&&t<tm){ tm=t; n=vec3(0,0,1); id=-2; } } return tm; }
vec3 S(float r,float g,float b){ return pow(vec3(r,g,b)/255.,vec3(2.2)); }
// la matiere : couleur (lineaire), et .w la part a la couleur du peuple ; n : la normale, ridee
vec4 matiere(int i, vec3 p, inout vec3 n, out vec3 feu){
 feu=vec3(0.); vec4 t1=P(i,1),a=P(i,2),b=P(i,3),c=P(i,4); int ty=int(t1.x+.5),m=int(t1.y+.5); float v=t1.z,k=t1.w; vec3 q=(p-P(i,0).xyz)/k+v*37.; vec2 l;   // l : le long du pan (m), et vers le bas
 if(ty==3||ty==0){ vec3 ax=b.xyz-a.xyz; float L=length(ax); ax/=L; vec3 d=p-a.xyz; float y=dot(d,ax); vec3 r=d-ax*y; vec3 e1=normalize(abs(ax.z)<.9?cross(ax,vec3(0,0,1)):vec3(1,0,0)); e1=normalize(e1-ax*dot(e1,ax)); vec3 e2=cross(ax,e1); l=vec2(atan(dot(r,e2),dot(r,e1))*max(a.w,b.w)*.7,(L-y))/k; }
 else if(ty>=4){ vec3 d=p-a.xyz; l=vec2(dot(d,normalize(b.xyz)),dot(d,normalize(c.xyz)))/k; }
 else { vec3 d=detourne(c,p-a.xyz)/k; vec3 an=abs(detourne(c,n)); l=an.z>.6?d.xy:(an.x>.6?d.yz:d.xz); if(an.z<=.6) l.y=-l.y; }
 float f=fb(q*9.),g=fb(q*30.),w=0.; vec3 col=vec3(.5);
 vec3 gr=vec3(br(q*22.)-.5,br(q*22.+9.)-.5,br(q*22.+19.)-.5);
 if(m==1) col=mix(S(118.,78.,54.),S(150.,102.,72.),v)*(.9+.2*g);
 else if(m==2) col=mix(S(40.,30.,25.),S(84.,58.,40.),v*g);
 else if(m==3){ col=mix(S(146.,108.,70.),S(196.,158.,112.),clamp(f*1.3-.2+.5*(v-.5),0.,1.)); n=normalize(n+gr*.35); }
 else if(m==4){ float s=br(vec3(q.xy*40.,q.z*14.)); col=mix(S(74.,56.,42.),S(142.,114.,84.),s*.7+.3*f)*(.75+.5*v); n=normalize(n+gr*.8); }
 else if(m==5){ w=.95*(.78+.36*f)*(.95+.10*step(.5,fract(l.y*9.+v)))*(.76+.38*v); col=S(96.,84.,72.)*.06; n=normalize(n+gr*.30+.22*sin(l.x*26.+v*9.)*vec3(.7,.4,0.)); }
 else if(m==6){ float brin=br(vec3(l.x*19.,l.y*1.3,v*20.)),br2=br(vec3(l.x*61.+l.y*3.,l.y*7.,v*9.)),tache=fb(q*1.7+v*11.); float rang=fract(l.y*1.25+.22*br(vec3(l.x*2.2,l.y,v*5.))+v); float vieux=clamp(smoothstep(.10,.95,v)+.55*(tache-.5),0.,1.); vec3 neuf=mix(S(150.,118.,68.),S(206.,172.,108.),clamp(.18+.42*brin+.42*(br2-.3),0.,1.)), gris=mix(S(92.,82.,66.),S(150.,138.,116.),clamp(.15+.5*brin+.4*(br2-.3),0.,1.)); col=mix(neuf,gris,vieux); col*=.82+.20*smoothstep(0.,.35,rang); col=mix(col,S(82.,84.,48.),.45*vieux*smoothstep(.50,.78,fb(q*3.1+5.))); n=normalize(n+vec3(brin-.5,br2-.5,(br2-.5)*.6)*.75); }
 else if(m==7){ float s=br(vec3(l.x*34.,l.y*2.,v*7.)); col=mix(S(98.,78.,58.),S(166.,142.,110.),s*.6+.4*v); n=normalize(n+gr*.4); }
 else if(m==8){ col=mix(S(158.,128.,92.),S(190.,162.,122.),f)*(.9+.2*g); col*=mix(.72,1.,smoothstep(0.,.5,p.z/k)); n=normalize(n+gr*.25); }
 else if(m==9){ col=mix(S(112.,108.,102.),S(164.,158.,148.),f*.8+.3*v)*(.8+.4*g); n=normalize(n+gr*.5); }
 else if(m==10){ col=S(60.,20.,8.); float h=clamp((p.z-P(i,2).z)/max(.01,P(i,3).z-P(i,2).z),0.,1.); feu=mix(vec3(2.3,1.35,.32),vec3(1.7,.30,.02),smoothstep(.05,.95,h+.35*(v-.5))); }
 else if(m==11){ float t=step(.5,fract(l.x*11.+.5*floor(l.y*16.))); col=mix(S(120.,88.,52.),S(184.,146.,94.),t*.6+.4*f); col*=.72+.4*smoothstep(0.,.3,fract(l.y*16.)); }
 else if(m==12){ col=S(186.,128.,62.); float s=pow(max(dot(reflect(-soleil,n),oeil),0.),14.); feu=vec3(1.1,.80,.42)*s*.9; }
 else if(m==13) col=mix(S(142.,82.,54.),S(178.,110.,74.),f);
 else if(m==14){ col=mix(S(186.,172.,142.),S(222.,210.,182.),f)*(.92+.12*step(.5,fract(l.y*9.))); n=normalize(n+gr*.3+.2*sin(l.x*24.+v*9.)*vec3(.7,.4,0.)); }
 else if(m==15) col=mix(S(30.,26.,24.),S(70.,62.,56.),g);
 else if(m==16){ col=mix(S(66.,88.,36.),S(124.,138.,62.),f*.8+.3*v); n=normalize(n+gr*.9); }
 else if(m==17){ float pan=floor(l.x*1.15+v*3.); float t=h31(vec3(pan,floor(l.y*.9+pan*.37),v*50.)); col=mix(S(150.,116.,80.),S(208.,178.,136.),clamp(.25+.6*t+.5*(f-.5),0.,1.)); float cout=min(fract(l.x*1.15+v*3.),1.-fract(l.x*1.15+v*3.)); col*=mix(.62,1.,smoothstep(.0,.05,cout)); col*=mix(.60,1.,smoothstep(.10,.75,p.z/k)); col*=mix(.55,1.,smoothstep(.05,.7,l.y)); n=normalize(n+gr*.35+.30*sin(l.x*7.+v*20.)*vec3(.6,.6,0.)); }
 else if(m==18){ col=mix(S(96.,74.,50.),S(156.,126.,88.),f*.7+.4*v); n=normalize(n+gr*.7); }
 else if(m==19){ w=.92*(.8+.3*f); col=vec3(.004); }
 else if(m==20){ col=S(226.,178.,82.); float s=pow(max(dot(reflect(-soleil,n),oeil),0.),10.); feu=vec3(1.6,1.2,.55)*s+vec3(.25,.17,.04); }
 else if(m==21) col=mix(S(128.,102.,72.),S(166.,138.,100.),f);
 else if(m==22){ col=mix(S(176.,146.,70.),S(222.,194.,112.),g); n=normalize(n+gr*1.1); }
 else if(m==23){ vec2 z=vec2(l.x*2.6+.5*floor(l.y*5.),l.y*5.); vec2 e=min(fract(z),1.-fract(z)); col=mix(S(158.,124.,88.),S(196.,162.,120.),h31(vec3(floor(z),v*9.))*.6+.4*f); col*=mix(.78,1.,smoothstep(.0,.12,min(e.x*.5,e.y))); }
 else if(m==24) col=mix(S(196.,182.,150.),S(232.,222.,196.),f);
 return vec4(col,w); }
vec3 dirSoleil(){ float r=flouSoleil*sqrt(al()),an=6.2832*al(); vec3 t=normalize(cross(soleil,vec3(0,0,1))),b=cross(soleil,t); return normalize(soleil+r*(cos(an)*t+sin(an)*b)); }
vec3 demi(vec3 n){ float u=al()*2.-1.,a=6.2832*al(),r=sqrt(1.-u*u); return normalize(n*1.0001+vec3(r*cos(a),r*sin(a),u)); }
const vec3 SOL=vec3(.27,.235,.150);
vec3 LS=vec3(1.74,1.52,1.18), LC=vec3(.52,.58,.68);
vec3 ciel(vec3 d){ float h=clamp(d.z,0.,1.); vec3 c=mix(LC*1.10+vec3(.10,.08,.03),LC,h); return c*(1.+.55*max(dot(d,normalize(vec3(soleil.xy,.35))),0.)); }
float bosse(vec2 p){ return br(vec3(p*3.1,2.))*.6+br(vec3(p*9.,5.))*.4; }
float releve(vec2 p){ float h=0.,b0=0.; for(int i=0;i<NT;i++){ vec4 b=texelFetch(tT,ivec2(1,i),0); if(abs(b.w)<.01) continue; vec4 a=texelFetch(tT,ivec2(0,i),0); vec2 d=p-a.xy; float c=cos(b.x),s=sin(b.x); d=vec2(d.x*c+d.y*s,-d.x*s+d.y*c)/a.zw; float q=b.w*smoothstep(1.,.05,abs(d.y))*smoothstep(1.02,.86,abs(d.x)); if(q>0.) h=max(h,q); else b0=min(b0,q); } return h+b0; }
vec2 terre(vec2 p){ float m=0.,so=0.; for(int i=0;i<NT;i++){ vec4 a=texelFetch(tT,ivec2(0,i),0),b=texelFetch(tT,ivec2(1,i),0); vec2 d=p-a.xy; float c=cos(b.x),s=sin(b.x); d=vec2(d.x*c+d.y*s,-d.x*s+d.y*c)/a.zw; float r=length(d)+.42*(fb(vec3(p*1.3,3.+a.x))-.5)+.20*(br(vec3(p*6.,1.))-.5); float q=smoothstep(1.,.55,r); m=max(m,b.y*q); so=max(so,b.z*q); } return vec2(m,so); }
void main(){
 ivec2 ip=ivec2(gl_FragCoord.xy); etat=uint(ip.x)*1973u+uint(ip.y)*9277u*7u+uint(graine)*26699u+1u; al(); al();
 vec4 B=vec4(0.); vec3 T=vec3(0.); float N_=0.; const int NE=ECHANTILLONS;
 for(int e=0;e<NE;e++){
  vec2 j=vec2(al()+al()-1.,al()+al()-1.)*.85; vec2 e2=(gl_FragCoord.xy+j-origine)*pas; vec3 ro=droite*e2.x+haut*e2.y+oeil*60., rd=-oeil; vec3 n; int id; float t=touche(ro,rd,n,id); vec3 p=ro+rd*t;
  if(id==-1) continue;
  vec3 feu=vec3(0.); vec4 m; float cv=1.; vec3 ng=n;
  if(id==-2){ vec2 te=terre(p.xy); cv=te.x; float q=fb(vec3(p.xy*2.2,1.)),q2=br(vec3(p.xy*17.,8.)); m=vec4(mix(S(112.,94.,68.),S(158.,136.,100.),clamp(q*1.2-.1,0.,1.))*(.82+.36*q2)*(1.-.72*te.y),0.); float ep=.03; vec2 g=vec2(bosse(p.xy+vec2(ep,0))-bosse(p.xy-vec2(ep,0)),bosse(p.xy+vec2(0,ep))-bosse(p.xy-vec2(0,ep)))/(2.*ep); vec2 g2=vec2(releve(p.xy+vec2(ep,0))-releve(p.xy-vec2(ep,0)),releve(p.xy+vec2(0,ep))-releve(p.xy-vec2(0,ep)))/(2.*ep); n=normalize(vec3(-g*.05*step(.02,cv)-g2*step(.02,cv),1.)); }
  else { m=matiere(id,p,n,feu); if(dot(n,ng)<.15) n=normalize(ng+.5*n); }
  vec3 o=p+ng*.012; vec3 E=vec3(0.); vec3 ds=dirSoleil(); float nl=dot(n,ds); float vis=0.; if(nl>0.&&dot(ng,ds)>0.) vis=ombre(o,ds)?0.:1.; E+=LS*max(nl,0.)*vis; if(id>=0&&nl<0.&&P(id,1).x>3.5&&(abs(P(id,1).y-5.)<.5||abs(P(id,1).y-19.)<.5||abs(P(id,1).y-17.)<.5)) E+=LS*(-nl)*.75*(ombre(p-ng*.012,ds)?0.:1.);
  vec3 di=demi(n); if(dot(di,ng)>0.){ vec3 n2; int i2; float t2=touche(o,di,n2,i2); if(i2==-1||di.z>0.&&i2==-2) E+=ciel(di); else { vec3 p2=o+di*t2,f2=vec3(0.); vec4 m2; if(i2==-2) m2=vec4(SOL,0.); else { m2=matiere(i2,p2,n2,f2); m2.rgb+=m2.w*vec3(.22,.12,.10); } float nl2=dot(n2,soleil); float v2=0.; if(nl2>0.) v2=ombre(p2+n2*.012,soleil)?0.:1.; E+=m2.rgb*(LS*max(nl2,0.)*v2+LC*.75)+f2*.5; } }
  if(id==-2){ vec3 E0=LS*soleil.z+LC*1.06; float s=1.-clamp(dot(E/E0,vec3(.34,.42,.24)),0.,1.); s=clamp(s*.92,0.,.72); B+=vec4(m.rgb*E*cv+vec3(.0025,.0035,.007)*s*(1.-cv), cv+(1.-cv)*s); N_+=cv*smoothstep(.25,.65,fb(vec3(p.xy*.9,4.))+.25)*.62; }
  else { B+=vec4(m.rgb*E+feu,1.); T+=m.w*E; int mt=int(P(id,1).y+.5); if((mt>=6&&mt<=9)||mt==11||mt==16||mt==17||mt==21||mt>=23) N_+=smoothstep(.34,.60,ng.z+.40*(fb(p*1.5)-.5))*(mt==17?.85:1.); }
 }
 sBase=B/float(NE); sTeinte=vec4(T,N_)/float(NE); }
"""

_ctx = None


def contexte():
    global _ctx
    if _ctx is None:
        _ctx = moderngl.create_standalone_context(require=330)
    return _ctx


_progs: dict = {}


def cuire(scene: Scene, ppm: float, boite, passes=24, par_passe=8, elev=ELEV, sun=SUN):
    """Rend la scene : `ppm` points par metre, `boite` (gauche, bas, droite,
    haut) en metres autour du pied (0, 0). Rend (base HxWx4, teinte HxWx4 : la
    lumiere des etoffes, la neige), lineaires, premultipliees, la ligne 0 en haut ; et le pied en points."""
    c = contexte()
    x0, y0, x1, y1 = boite
    w, h = int(round((x1 - x0) * ppm)), int(round((y1 - y0) * ppm))
    if par_passe not in _progs:
        _progs[par_passe] = c.program(vertex_shader=_VERT, fragment_shader=_FRAG.replace("ECHANTILLONS", str(par_passe)))
    prog = _progs[par_passe]
    data = np.array(scene.p, "f4").reshape(-1, 5, 4)
    tp = c.texture((5, len(data)), 4, data.tobytes(), dtype="f4")
    pat = np.array(scene.patches or [[0, 0, 1, 1, 0, 0, 0, 0]], "f4").reshape(-1, 2, 4)
    tt = c.texture((2, len(pat)), 4, pat.tobytes(), dtype="f4")
    for t in (tp, tt):
        t.filter = (moderngl.NEAREST, moderngl.NEAREST)
    cib = [c.texture((w, h), 4, dtype="f4") for _ in range(2)]
    fbo = c.framebuffer(cib)
    vbo = c.buffer(np.array([-1, -1, 1, -1, -1, 1, 1, 1], "f4").tobytes())
    vao = c.vertex_array(prog, [(vbo, "2f", "pos")])
    fbo.use()
    fbo.clear()
    c.enable(moderngl.BLEND)
    c.blend_func = moderngl.ONE, moderngl.ONE
    tp.use(0)
    tt.use(1)
    s, k = math.sin(elev), math.cos(elev)
    for n, v in dict(
        tP=0, tT=1, N=len(data), NT=len(scene.patches), origine=(-x0 * ppm, -y0 * ppm), pas=1.0 / ppm,
        oeil=(0.0, -k, s), droite=(1.0, 0.0, 0.0), haut=(0.0, s, k), soleil=tuple(norm(sun)), flouSoleil=0.035, taille=(w, h),
    ).items():
        if n in prog:
            prog[n].value = v
    for i in range(passes):
        prog["graine"].value = i + 1
        # Par bandes : un dessin trop long ferait redemarrer la carte graphique.
        for y in range(0, h, 64):
            fbo.scissor = (0, y, w, min(64, h - y))
            vao.render(moderngl.TRIANGLE_STRIP)
        c.finish()
    fbo.scissor = None
    out = [np.frombuffer(t.read(), "f4").reshape(h, w, 4)[::-1] / passes for t in cib]
    for t in (tp, tt, *cib, fbo, vbo, vao):
        t.release()
    return out[0], out[1], (-x0 * ppm, h + y0 * ppm)


def composer(base, teinte, couleur):
    """Les couches et la couleur du peuple (0..255) -> RGBA 8 bits premultiplie."""
    t = (np.array(couleur, float) / 255.0) ** 2.2
    lin = base[..., :3] + teinte[..., :3] * t
    a = np.clip(base[..., 3], 0, 1)
    rgb = np.clip(lin, 0, 1) ** (1 / 2.2)
    # premultiplie : la couleur (droite) codee, puis fois alpha
    droit = np.where(a[..., None] > 1e-3, lin / np.maximum(a[..., None], 1e-3), 0)
    rgb = np.clip(droit, 0, 1) ** (1 / 2.2) * a[..., None]
    return (np.concatenate([rgb, a[..., None]], -1) * 255 + 0.5).astype(np.uint8)
