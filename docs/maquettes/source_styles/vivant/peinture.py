"""LA PEINTURE DU PAYS : quatre passes sur la carte graphique.
  1 relief   (1536x864)  hauteur du sol en cases, houppiers, hauteur des nuages
  2 lumiere  (1536x864)  le soleil bas : versants, ombres portees ; la lumiere des nuages ; le sens du pinceau
  3 couleur  (1536x864)  la gouache : trois tons par sol et par saison (ombre bleutee, corps, lumiere chaude)
  4 pinceau  (3072x1728) les touches (une touche = une seule couleur), les arbres, l'eau, les frontieres, la brume
"""
import sys, math
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "kit"))
import numpy as np, pygame, moderngl
import rendu
from rendu import Vue, ctx, ENTETE, _VERT, W, H, SS, ICI

def h2(s):
    s = s.lstrip("#"); return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))

# --- la palette : pour chaque sol, OMBRE / CORPS / LUMIERE, par saison -------------------------------------------
SOLS = ["PLAINE", "VALLEE", "STEPPE", "FORET", "COLLINE", "MONTAGNE", "SOMMET", "EAU", "COTE", "DESERT", "TOUNDRA", "GLACE", "MARAIS", "JUNGLE", "SAVANE"]
_ETE = dict(PLAINE="6f8a68 b3bd6c e6de98", VALLEE="3f7560 7db35f c3dc86", STEPPE="8d8a6e cdbd77 efe0a4", FORET="2c5450 4d8453 8fb765", COLLINE="6d7560 a8a266 ddcc8e",
    MONTAGNE="5d6680 a39a93 e4d3bd", SOMMET="8094b8 dfe3ea fff9ee", EAU="1b4f78 2f86a4 7fcfc6", COTE="b09a7e e2cc9b f8ebc6", DESERT="b48768 e0b77c f8dca2", TOUNDRA="6f8080 a3a886 d3d1a6",
    GLACE="93aed0 dfe9f1 fffdf5", MARAIS="4c6f69 86a077 bcc992", JUNGLE="1f4a4c 3c7a55 7db166", SAVANE="8d8260 cdb468 f0da98")
PALETTES = {
    "ETE": _ETE,
    "PRINTEMPS": {**_ETE, "PLAINE": "648d70 a8c573 dfe69a", "VALLEE": "437c68 85b569 cbdd90", "SAVANE": "7f8f80 c0c475 ebe5a2", "FORET": "2e5f58 5a9a5c a2cc72", "STEPPE": "808f72 c0c07c e8e2a4"},
    "AUTOMNE": {**_ETE, "PLAINE": "8c8d8e dcc07c f5e3ac", "VALLEE": "4f7466 94ab5f d6d489", "SAVANE": "908688 deba7a f8e1a9", "FORET": "4f4a50 b5642f e8a748", "STEPPE": "8f8070 d3b277 f2dba4",
        "COLLINE": "74685f b8925b e8c68a", "MARAIS": "54696a 9c9d74 cfc793", "JUNGLE": "25484c 4d7c50 95ad5c", "TOUNDRA": "74727a a88a72 d8b68a"},
    "HIVER": {**_ETE, "PLAINE": "93a6c6 e3e4e2 fdf8ec", "VALLEE": "8aa0c2 dde3e6 fbf6ea", "SAVANE": "98a5c0 e4dfd3 fdf5e3", "FORET": "4c5c74 8c8f97 d9d9d6", "STEPPE": "98a8c6 e2e2dd fcf5e6",
        "COLLINE": "8597bb d6d9dc fbf6ea", "MARAIS": "7d95b0 c0cdd2 eef0ea", "JUNGLE": "35525e 5f8276 b9c8b8", "TOUNDRA": "95a9ca e4e8ec ffffff", "COTE": "a8a49c dcd3bd f5eeda", "EAU": "2b5573 4d8aa0 a5d0cf",
        "MONTAGNE": "6c7ba0 c3c6d0 fbf5ec", "DESERT": "b39a88 dcc6a0 f6e6c4"},
}

COMMUN = """
uniform sampler2D t1, t2, t3, tPal, tRiv, tLisse;
uniform vec4 cam1, cam2; uniform vec3 soleil; uniform float saisonForcee, age, nuit, heure; uniform int nFeux; uniform vec4 feux[24];
const float PI2=6.2831853;
vec4 lire(sampler2D t, vec2 p){ vec2 u=(p+.5)/taille; return texture(t, vec2(u.x,1.-u.y)); }   // p : pixels 2x, y vers le bas
vec4 lireN(sampler2D t, vec2 p){ return textureLod(t, (p+.5)/taille, 0.); }                      // une texture de numpy (y vers le bas)
int sais(ivec2 p){ return saisonForcee<0. ? saison(p) : int(saisonForcee); }
vec3 pal(int s, int ton, int sz){ return texelFetch(tPal, ivec2(s, sz*3+ton), 0).rgb; }
vec2 proj(vec3 w){ float hx=w.x*cam1.x+w.z*cam1.y, z1=-w.x*cam1.y+w.z*cam1.x; float hy=w.y*cam1.z-z1*cam1.w, hz=w.y*cam1.w+z1*cam1.z; return cam2.xy+cam2.z*vec2(hx,-hy)/(cam2.w-hz); }
struct Lieu { vec2 ll, E, N; float cl; };   // longitude, latitude ; une case vers l'est et vers le nord, en pixels
Lieu lieu(vec3 w){ Lieu L; L.ll=vec2(atan(w.x,w.z),asin(clamp(w.y,-1.,1.))); float so=sin(L.ll.x),co=cos(L.ll.x),sa=w.y,ca=sqrt(max(1e-6,1.-sa*sa)); L.cl=ca;
 vec2 a=proj(w); L.E=proj(w+CASE*vec3(co,0.,-so))-a; L.N=proj(w+CASE*vec3(-sa*so,ca,-sa*co))-a; return L; }
// un semis regulier sur la sphere : des rangs de latitude, chacun coupe en cases egales. d : du centre au pixel, en cases (est, nord)
void semis(Lieu L, float g, float di, float dj, float sel, float jeu, out vec3 h, out vec2 d){
 float pas=g*CASE, j=floor(L.ll.y/pas)+dj, n=max(1.,floor(PI2*cos((j+.5)*pas)/pas)), u=L.ll.x/PI2*n, i=floor(u)+di;
 h=hash3(vec3(mod(i,n), j+9000., sel)); vec2 o=(h.xy-.5)*jeu;
 d=vec2((u-(i+.5+o.x))/n*PI2*L.cl, L.ll.y-(j+.5+o.y)*pas)/CASE; }
vec2 centre(Lieu L, vec2 p, vec2 d){ return p-d.x*L.E-d.y*L.N; }
vec3 grad3(vec3 i){ return hash3(i+vec3(91.7,33.1,57.3))*2.-1.; }
float gn(vec3 x){ vec3 i=floor(x),f=fract(x),u=f*f*f*(f*(f*6.-15.)+10.);   // bruit de gradient (doux : le relief n'a pas de plis)
 #define G(a) dot(grad3(i+a),f-a)
 return mix(mix(mix(G(vec3(0,0,0)),G(vec3(1,0,0)),u.x),mix(G(vec3(0,1,0)),G(vec3(1,1,0)),u.x),u.y),mix(mix(G(vec3(0,0,1)),G(vec3(1,0,1)),u.x),mix(G(vec3(0,1,1)),G(vec3(1,1,1)),u.x),u.y),u.z); }
float octave(float px){ return exp2(floor(log2(px/(casePx*.5))*2.+.5)*.5); }   // la taille (cases, par demi-puissances de 2) la plus proche de px pixels 1x
"""
FIN1 = "\nvoid main(){ ivec2 q=ivec2(int(gl_FragCoord.x), int(taille.y)/2-1-int(gl_FragCoord.y)); sortie=passe(q*2); }\n"
FIN2 = "\nvoid main(){ ivec2 p=ivec2(int(gl_FragCoord.x), int(taille.y)-1-int(gl_FragCoord.y)); sortie=vec4(clamp(style(p),0.,1.),1.); }\n"

RELIEF = """
// UNE CROUPE : une forme nette (jamais un bruit) : pente longue du cote du soleil, crete, revers court
float croupes(Lieu L, float g, float sel, float part, float raide){ float m=0.; vec2 ls=normalize(vec2(soleil.x,-soleil.y));
 for(int b=-1;b<=1;b++)for(int a=-1;a<=1;a++){ vec3 h; vec2 d; semis(L,g,float(a),float(b),sel,.9,h,d); if(h.z>part) continue; d/=g;
  float an=(h.x-.5)*1.3; vec2 u=vec2(ls.x*cos(an)-ls.y*sin(an),ls.x*sin(an)+ls.y*cos(an)); float t=dot(d,-u), l=dot(d,vec2(-u.y,u.x));   // t : de l'ombre... vers le revers
  float lg=.62+.30*h.y; l/=lg; t+=.28*l*l*(h.y-.3)*2.; t-=.06*sin(l*5.+h.z*40.); float e=max(0.,1.-l*l); e*=e*(1.6-.6*e); float av=.52*sqrt(e+.02), ar=mix(.40,.20,raide)*sqrt(e+.02);
  float pr = t<0. ? 1.+t/av : 1.-t/ar; if(pr<=0.) continue; pr = t<0. ? pr*pr*(2.2-1.2*pr) : pr*pr*(3.-2.*pr); m=max(m, pr*e*(.55+.45*h.y)); } return m; }
float bille(Lieu L, float g, float sel, float r0, float r1, float K){ float m=0.; for(int b=-1;b<=1;b++)for(int a=-1;a<=1;a++){ vec3 h; vec2 d; semis(L,g,float(a),float(b),sel,.85,h,d); float r=mix(r0,r1,h.z); d/=g; float q=1.-dot(d,d)/(r*r); m+=exp(K*(q>0.?r*q*(1.6-.6*q)*.8:0.)); } return log(m/9.)/K; }
vec4 passe(ivec2 p){
 int s=sol(p); if(s==255) return vec4(0.); vec3 w=monde(p), P=w/CASE; float c1=casePx, ds=dSol(p)/c1, dc=dCote(p)/c1; vec4 R=lireN(tRiv,vec2(p)); Lieu L=lieu(w); Lieu L0=L; vec2 v1=vec2(gn(P/3.1),gn(P/3.1+7.));
 // A : la hauteur des croupes (en part de leur largeur) ; C : la part du pays qu'elles couvrent
 float A=.115, C=.36;
 if(s==SAVANE){A=.125;C=.40;} else if(s==STEPPE) {A=.13;C=.5;} else if(s==COLLINE){A=.30;C=1.;} else if(s==MONTAGNE){A=.44;C=.9;} else if(s==SOMMET){A=.70;C=1.;} else if(s==VALLEE) A=.03; else if(s==MARAIS||s==COTE||s==EAU) A=0.; else if(s==DESERT){A=.17;C=.85;} else if(s==FORET||s==JUNGLE){A=.13;C=.6;}
 A=mix(.035,A,smoothstep(0.,90.,dSol(p))); float h=lireN(tLisse,vec2(p)).r*2.4;
 if(A>.004){ float g=octave(150.); L.ll+=.10*g*CASE*v1; float g2=g*.5; h+=A*g*croupes(L,g,31.,C,.5)+A*g2*.7*croupes(L,g2,32.,C*.40,.5); if(s==MONTAGNE||s==SOMMET){ h+=.45*A*g*1.5*croupes(L,g*1.5,34.,1.,.7)+.30*A*g*.5*croupes(L,g*.5,35.,1.,.5); } }
 float larg=smoothstep(0.,.42,ds); if(s==VALLEE) h-=.24*larg; if(s==MARAIS) h-=.12*larg;
 h-=.10*(1.-smoothstep(0.,.42,max(0.,R.r)/c1))*(s==EAU?0.:1.);
 float bois=(s==FORET||s==JUNGLE)?smoothstep(0.,.05,ds):0.;
 if(s==EAU) h=-.05; else h=max(h,0.)*smoothstep(0.,.7,dc)+.05*smoothstep(0.,.08,dc);
 h+=bois*(s==JUNGLE?.34:.27);
 // la mer de nuages : des boules posees les unes sur les autres, en bancs
 float t=-dBrume(p); float cH=0.;
 if(t>-60.){ L=L0; float g=octave(150.); vec3 V=P/g; L.ll+=g*CASE*(.55*vec2(gn(V*.55+5.),gn(V*.55+17.))+.16*vec2(gn(V*1.7),gn(V*1.7+7.)));
  float loin=smoothstep(60.,190.,t); float b0=bille(L,g*2.3,4.,.50,.84,9.), b1=bille(L,g,1.,.50,.84,11.), b2=bille(L,g*.42,2.,.42,.80,13.), b3=bille(L,g*.19,3.,.42,.80,14.);
  float banc=clamp(.55+1.5*gn(P/(g*2.7)*vec3(1.,1.6,1.)+3.),0.,1.);
  float hb=b0*.62+b1*.58+b2*mix(.42,.16,loin)*(.30+1.2*b1)+b3*mix(.24,.0,loin)*(.15+1.2*b2); hb*=.60+.5*banc;
  // tout l'inconnu est couvert ; les plus hauts nuages debordent un peu sur le connu
  float lb=casePx<24.?20.:52.; float e=min(t/lb+.60,1.15); cH=max(0.,hb*smoothstep(-lb,-.12*lb,t)+e*.85-.46); }
 return vec4(h,bois,cH,gn(P/(octave(90.)*1.1)+5.)); }
"""

LUMIERE = """
vec4 passe(ivec2 p){
 vec2 v=vec2(p); float u=casePx; vec4 c=lire(t1,v); vec3 L=soleil;   // soleil : x vers la droite, y vers le bas, z vers le ciel
 float e=2.; float hx=(lire(t1,v+vec2(e,0)).r-lire(t1,v-vec2(e,0)).r)*u/(2.*e), hy=(lire(t1,v+vec2(0,e)).r-lire(t1,v-vec2(0,e)).r)*u/(2.*e);
 vec3 n=normalize(vec3(-hx,-hy,1.)); float lam=max(0.,dot(n,L))/L.z;
 vec2 dir=normalize(L.xy); float tg=L.z/length(L.xy); float om=0.;
 for(int i=1;i<=16;i++){ float d=float(i*i)*.55+float(i)*1.2; float hh=lire(t1,v+dir*d).r; om=max(om,(hh-c.r-d/u*tg)*9./(1.+.03*d)); }
 float jour=1.-clamp(om,0.,1.);
 // les nuages : meme soleil, plus doux
 float cu=0.; if(c.b>0.){ float e2=2.; float g=octave(150.)*u; float K=1.0*g/(2.*e2);
  float ax=(lire(t1,v+vec2(e2,0)).b-lire(t1,v-vec2(e2,0)).b)*K, ay=(lire(t1,v+vec2(0,e2)).b-lire(t1,v-vec2(0,e2)).b)*K;
  float E2=g*.13; float bx=(lire(t1,v+vec2(E2,0)).b-lire(t1,v-vec2(E2,0)).b)*g/(2.*E2), by=(lire(t1,v+vec2(0,E2)).b-lire(t1,v-vec2(0,E2)).b)*g/(2.*E2);
  vec3 m=normalize(vec3(-(ax*.45+bx*1.1),-(ay*.45+by*1.1),1.)); cu=dot(m,normalize(vec3(L.xy,L.z*1.1))); float oc=0.; for(int i=1;i<=7;i++){ float d=float(i)*g*.075; oc=max(oc,(lire(t1,v+dir*d).b-c.b)*1.5-float(i)*.055); } cu-=clamp(oc,0.,1.)*.55; }
 // le sens du pinceau : le long des pentes, sinon le vent
 vec2 vent=normalize(vec2(1.,.30)), pe=vec2(-hy,hx); if(dot(pe,vent)<0.) pe=-pe; vec2 dd=vent*.45+pe*1.8;
 vec2 gs=vec2(dSol(p+ivec2(8,0))-dSol(p-ivec2(8,0)),dSol(p+ivec2(0,8))-dSol(p-ivec2(0,8))); vec2 ts=vec2(-gs.y,gs.x); if(dot(ts,vent)<0.) ts=-ts; dd+=ts*.16*smoothstep(80.,10.,dSol(p)); dd=normalize(dd);
 return vec4(lam,jour,cu*.5+.5,atan(dd.y,dd.x)); }
"""

COULEUR = """
vec4 passe(ivec2 p){
 int s=sol(p); if(s==255) return vec4(0.); int z=sais(p); vec3 w=monde(p), P=w/CASE; vec4 li=lire(t2,vec2(p));
 float g=octave(90.); float n1=gn(P/(g*2.2)+3.), n2=gn(P/(g*.8)+11.); 
 vec3 om=pal(s,0,z), co=pal(s,1,z), lu=pal(s,2,z);
 if(s==EAU){ float d=-dCote(p); float f=clamp(d/170.,0.,1.); f=clamp(f+n1*.22,0.,1.); vec3 c=mix(lu,co,smoothstep(.0,.30,f)); c=mix(c,om,smoothstep(.28,1.,f)); c*=1.+.10*n2; return vec4(c,1.); }
 float v=li.r*mix(.40,1.,li.g);
 vec3 c = v<1. ? mix(om,co,smoothstep(.38,1.,v)) : mix(co,lu,smoothstep(1.02,1.62,v));
 // de grandes taches de ton : l'herbe seche, la terre rose, la sauge
 vec3 chaud=c*vec3(1.045,.98,.91), frais=mix(c,vec3(dot(c,vec3(.3,.6,.1))),.25)*(z==HIVER?vec3(.955,.985,1.03):vec3(.94,1.01,.99));
 c=mix(c, n1>0.?chaud:frais, smoothstep(.02,.36,abs(n1))*.55); 
 float h=lireN(tLisse,vec2(p)).r; if(s!=VALLEE&&s!=MARAIS) c=mix(c,c*vec3(1.03,.99,.95)+.015,smoothstep(.2,.7,h));
 if(s==MONTAGNE||s==SOMMET||s==COLLINE){ float hr=lire(t1,vec2(p)).r-lireN(tLisse,vec2(p)).r*2.4; float gr=octave(150.); hr/=gr*1.25; if(s!=COLLINE){ vec3 nei=mix(vec3(.55,.64,.82),vec3(.99,.97,.93),smoothstep(.45,1.05,v)); float lim=(s==SOMMET?.08:z==HIVER?.05:.20)+.05*n2; c=mix(c,nei,smoothstep(lim,lim+.05,hr)); } }
 if(z==HIVER && (s==SAVANE||s==PLAINE||s==STEPPE||s==VALLEE)){ float nu=smoothstep(.02,.22,n2+.6*n1+(li.r-1.)*.55-.10); vec3 paille=mix(vec3(.60,.57,.55),vec3(.84,.74,.55),smoothstep(.5,1.1,v)); c=mix(c,paille,nu*.8); }
 return vec4(c,1.); }
"""

PINCEAU = """
vec3 melange(vec3 a, vec3 b, float t){ return mix(a,b,clamp(t,0.,1.)); }
bool eauEn(vec2 c){ return sol(ivec2(c))==EAU; }
// UNE COUCHE DE TOUCHES : chaque touche prend UNE couleur, celle du pays en son centre
vec2 gTouche=vec2(0.);
void touches(inout vec3 col, Lieu L, vec2 p, float g, float sel, float ang, float lng, float lrg, bool eau, float var){
 float best=-1.; vec2 bc=vec2(0.); vec3 bh=vec3(0.); vec2 bl=vec2(0.); float ca=cos(ang),sa=sin(ang);
 for(int b=-1;b<=1;b++)for(int a=-1;a<=1;a++){ vec3 h; vec2 d; semis(L,g,float(a),float(b),sel,.95,h,d); if(h.z<=best) continue;
  vec2 e=vec2(d.x,-d.y)/g; float t=(fract(h.x*57.31)-.5)*.5; float c2=ca-sa*t, s2=sa+ca*t; vec2 l=vec2(e.x*c2+e.y*s2,-e.x*s2+e.y*c2);
  float poil=hash1(vec3(floor(l.y*34./lrg*.32),h.xy*91.)); float bout=lng*(.72+.38*poil); float yb=lrg*(1.-.35*pow(abs(l.x)/lng,3.));
  if(abs(l.x)<bout&&abs(l.y)<yb){ vec2 c=centre(L,p,d); if(eauEn(c)!=eau) continue; best=h.z; bc=c; bh=h; bl=l; } }
 if(best<0.) return; vec3 k=lire(t3,bc).rgb; float j=fract(bh.x*91.7+bh.y*13.1)-.5, m=fract(bh.y*77.7)-.5;
 k*=1.+var*j; k+=var*.55*m*vec3(.9,-.25,-.75); k*=1.+.05*(hash1(vec3(floor(bl.y*70./lrg*.3),bh.xy*31.))-.5)*2.; col=k; gTouche=bc; }

// UN HOUPPIER : une boule peinte de trois tons
vec3 houppier(vec2 e, vec2 ls, vec3 om, vec3 co, vec3 lu, float grain){ float t=dot(e,ls)*.75-.10*e.y+grain; vec3 c=mix(om,co,smoothstep(-.42,-.12,t)); return mix(c,lu,smoothstep(.26,.44,t)); }
vec3 feuille(int s, int z, int ton, float n, float h){ vec3 c=pal(s,ton,z);
 if(s==FORET&&z==AUTOMNE){ vec3 a=ton==0?vec3(.33,.27,.30):ton==1?vec3(.70,.33,.16):vec3(.92,.55,.24), b=ton==0?vec3(.42,.34,.27):ton==1?vec3(.85,.60,.22):vec3(.98,.82,.42), v=ton==0?vec3(.20,.29,.29):ton==1?vec3(.37,.45,.27):vec3(.62,.66,.36);
  float q=n+(h-.5)*.26; return q<-.09?v:q<.12?a:b; }
 return c*(1.+.22*(h-.5))+.05*n; }

vec3 style(ivec2 p){
 int s=sol(p); vec2 v=vec2(p); vec2 ls=normalize(soleil.xy); vec2 uv=v/taille;
 if(s==255){ // le ciel autour de la planete
  float r=length((v-cam2.xy)/(cam2.z*1.0)); vec3 c=mix(vec3(.13,.20,.36),vec3(.07,.11,.23),smoothstep(1.0,1.5,r)); return c; }
 int z=sais(p); vec3 w=monde(p), P=w/CASE; Lieu L=lieu(w); vec4 li=lire(t2,v), re=lire(t1,v); float c1=casePx; bool eau=(s==EAU);
 float dc=dCote(p); float dr=lireN(tRiv,v).r, lr=lireN(tRiv,v).g;
 // --- LA GOUACHE
 float soir=smoothstep(.55,.85,heure), matin=1.-smoothstep(.12,.34,heure); vec3 col=lire(t3,v).rgb; float ang=li.a; if(eau){ vec2 gc=vec2(dCote(p+ivec2(6,0))-dCote(p-ivec2(6,0)),dCote(p+ivec2(0,6))-dCote(p-ivec2(0,6))); vec2 tc=vec2(-gc.y,gc.x); if(tc.x<0.) tc=-tc; tc=normalize(vec2(1.,.06)+tc*.25*smoothstep(150.,20.,-dc)); ang=atan(tc.y,tc.x); }
 float gg=octave(17.), pf=octave(9.); float feuil=re.a; float nuA=smoothstep(.0,.06,re.b);
 gTouche=v; if(nuA<1.){
 touches(col,L,v,gg,11.,ang,.98,.42,eau,.075);
 touches(col,L,v,pf,12.,ang,.95,.34,eau,.07);
 // --- L'EAU
 if(eau){ float d=-dc; float n=gn(P/octave(40.)+vec3(0.,temps*.05,0.)); 
  float e1=d-(7.+5.*n), e2=d-(17.+9.*n); float tr=hash1(floor(P/(octave(12.)*.7)));
  col=mix(col,vec3(.97,.97,.92),(1.-smoothstep(1.6,3.2,abs(e1)))*.85*step(.18,tr)); col=mix(col,vec3(.90,.97,.94),(1.-smoothstep(.8,2.2,abs(e2)))*.45*step(.45,tr)); col=mix(col,vec3(.97,.97,.92),1.-smoothstep(0.,3.,d));
  // les rides : de petits traits clairs, en groupes
  float g=octave(22.); float gr=smoothstep(.02,.2,gn(P/(g*5.)*vec3(1.,2.,1.)+vec3(temps*.02,0.,0.))); for(int b=-1;b<=1;b++)for(int a=-1;a<=1;a++){ vec3 h; vec2 q; semis(L,g,float(a),float(b),21.,.8,h,q); if(h.z>.55*gr+.04) continue; q/=g; float yy=q.y-.10*cos(q.x*7.); float wv=smoothstep(.05,.02,abs(yy))*smoothstep(.36,.26,abs(q.x)); col=mix(col,col*1.12+vec3(.07,.09,.07),wv*.8); } }
 // --- LES HERBES : trois brins couches par le vent ; au printemps des fleurs
 if(!eau&&casePx>34.&&dVue(p)>4.&&(s==PLAINE||s==SAVANE||s==STEPPE||s==VALLEE)&&re.b<=0.){ float g=octave(15.); for(int b=-1;b<=1;b++)for(int a=-1;a<=1;a++){ vec3 h; vec2 q; semis(L,g,float(a),float(b),45.,.9,h,q); if(h.z>.10+.30*smoothstep(-.1,.3,gn(P/octave(60.)+40.))) continue; q/=g; float br=9.; for(int i=0;i<3;i++){ float x0=(float(i)-1.)*.11, l=.34+.12*float(i==1); float t=clamp(q.y/l,0.,1.); float x=x0+(float(i)-1.)*.08*t+.24*t*t; br=min(br,abs(q.x-x)+(q.y<0.||q.y>l?1.:0.)-.022*(1.-t)); }
   float m=1.-smoothstep(.0,.03,br); col=mix(col,h.x>.4?col*vec3(.74,.78,.72):col*1.10+vec3(.05,.05,.02),m*.75);
   if(z==PRINTEMPS&&h.y>.45){ vec2 f=q-vec2(.24,.40); col=mix(col,h.y>.8?vec3(.98,.86,.42):h.y>.62?vec3(.98,.97,.93):vec3(.90,.62,.70),1.-smoothstep(.05,.075,length(f))); } } }
 // --- LES CHAMPS : des parcelles, chacune sa couleur et ses sillons
 float ch=champ(p); if(age>0.&&s==VALLEE&&dVue(p)>10.&&zone(p)==int(joueur)) ch=max(ch,.30*smoothstep(150.,60.,dr)*smoothstep(0.,14.,dSol(p))*step(gn(P/octave(80.)+2.),.10)); if(ch>.05&&!eau){ float g=octave(17.); vec2 F=vec2(9.); vec3 kh=vec3(0.); vec2 kd=vec2(0.); for(int b=-1;b<=1;b++)for(int a=-1;a<=1;a++){ vec3 h; vec2 q; semis(L,g,float(a),float(b),41.,.55,h,q); q=vec2(q.x*.94+q.y*.34,-q.x*.34+q.y*.94)/g; float al=.7+.7*h.x; float d=max(abs(q.x)*al,abs(q.y)*1.1/al)+.10*h.y; if(d<F.x){F.y=F.x;F.x=d;kh=h;kd=q;} else if(d<F.y) F.y=d; }
  vec3 k=kh.z<.36?vec3(.66,.75,.42):kh.z<.62?vec3(.80,.78,.48):kh.z<.78?vec3(.70,.58,.42):vec3(.52,.66,.40); if(z==AUTOMNE) k=mix(k,vec3(.90,.72,.36),.6); if(z==HIVER) k=mix(k,vec3(.90,.91,.92),.75);
  float sil=sin((kh.x>.5?kd.x:kd.y)*22.); k*=1.+.07*sil; k*=.72+.36*li.g; col=mix(col,k,smoothstep(.05,.12,ch+.05*(kh.y-.5))); col=mix(col,vec3(.36,.47,.30),(1.-smoothstep(.02,.08,F.y-F.x))*.45*smoothstep(.05,.12,ch)); }
 // --- LE MARAIS : des flaques qui prennent la couleur du ciel
 if(s==MARAIS){ float m=gn(P/octave(34.)*vec3(1.,1.7,1.))+.5*gn(P/octave(15.)); float ds=dSol(p); float fl=smoothstep(.06,.10,m-.25*smoothstep(26.,0.,ds)); vec3 ciel=mix(vec3(.42,.60,.66),vec3(.80,.86,.82),smoothstep(.1,.5,m+.25*gn(P/octave(9.)*vec3(1.,4.,1.)))); col=mix(col,ciel,fl*.92); col=mix(col,vec3(.24,.36,.33),(1.-smoothstep(.0,.025,abs(m-.25*smoothstep(26.,0.,ds)-.075)))*.6); }
 // --- LES RIVIERES : la berge a l'ombre, le corps, le fil de lumiere
 if(!eau){ vec2 gr=vec2(lireN(tRiv,v+vec2(3,0)).r-lireN(tRiv,v-vec2(3,0)).r,lireN(tRiv,v+vec2(0,3)).r-lireN(tRiv,v-vec2(0,3)).r); gr/=max(1e-3,length(gr)); float cote=dot(gr,ls);   // >0 : la rive du cote du soleil
  float w0=dr+1.6*gn(P/octave(9.)); float ber=smoothstep(7.,1.,w0)*(casePx<24.?.35:1.); col=mix(col,cote>0.?col*vec3(.58,.68,.68):mix(col,vec3(.93,.87,.68),.55),ber*(.35+.45*abs(cote)));
  float riv=1.-smoothstep(-1.2,.4,w0); vec3 rc=mix(pal(EAU,1,z),pal(EAU,2,z),.50+.5*gn(P/octave(26.))); rc=mix(rc,rc*.80,smoothstep(-.2,.9,cote)*smoothstep(-lr*.9,-1.,w0)*.8);
  float ec=gn(P/octave(30.)+vec3(temps*.2)); rc=mix(rc,vec3(.90,.97,.92),smoothstep(.10,.16,ec)*(1.-smoothstep(.0,.5,cote))*smoothstep(2.4,4.,lr)*smoothstep(-1.,-3.,w0)*.75); if(casePx<24.){ rc=mix(rc,vec3(.62,.90,.95),.70); riv=1.-smoothstep(-.6,.9,dr); } col=mix(col,rc,riv); }
 // --- LES ARBRES EPARS : leur ombre longue d'abord
 if(!eau&&s!=MONTAGNE&&s!=SOMMET&&!((s==FORET||s==JUNGLE)&&dSol(p)>octave(21.)*casePx*1.2)){ float g=octave(21.), om=0.; vec2 bq=vec2(0.); float by=-9.; vec3 bh=vec3(0.); int bs=0; float br=1.; float pp=0.;
  for(int b=-1;b<=1;b++)for(int a=-1;a<=1;a++){ vec3 h; vec2 q; semis(L,g,float(a),float(b),51.,.8,h,q); if(h.z>.79) continue; q/=g; if(dot(q,q)>1.15) continue; vec2 c=centre(L,v,q*g); ivec2 ic=ivec2(c); int sc=sol(ic); vec2 rc=lireN(tRiv,c).rg; float dens=lire(t1,c).a; if(rc.r<4.||champ(ic)>.08) continue; 
   float pr=.0; if(sc==SAVANE) pr=.05+.60*smoothstep(.10,.32,dens); else if(sc==PLAINE) pr=.015+.55*smoothstep(.17,.32,dens); else if(sc==VALLEE) pr=.16+.62*smoothstep(casePx*.55,6.,rc.r); else if(sc==COLLINE) pr=.22; else if(sc==STEPPE) pr=.03; if(dSol(ic)<4.) pr*=.4; if(h.z>pr) continue;
   float r=.25+.20*fract(h.z*91.7); bool ac=sc==SAVANE; vec2 ld=vec2(ls.x,-ls.y); // vers le soleil, y vers le nord
   vec2 k=q+ld*(r*1.15); vec2 kk=vec2(dot(k,ld)/(r*1.5),dot(k,vec2(-ld.y,ld.x))/(r*.80)); om=max(om,(1.-smoothstep(.72,1.,dot(kk,kk)))*smoothstep(-20.,10.,dVue(ic)));
   vec2 e=(q-vec2(0.,ac?r*.55:r*.45))/r; if(ac) e*=vec2(.80,1.25); float an=atan(e.y,e.x); if(length(e)<.90+.07*sin(an*5.+h.x*40.)+.05*sin(an*2.+h.y*30.) && -q.y>by){ by=-q.y; bq=e; bh=h; bs=sc; br=r; pp=1.; }
   }
  col=mix(col,col*vec3(.56,.62,.76),om*(z==HIVER?.55:.72));
  if(pp==1.){ int sf=(bs==SAVANE||bs==PLAINE||bs==COLLINE||bs==STEPPE||bs==VALLEE)?bs:VALLEE; vec3 o=vec3(.22,.36,.34), c=vec3(.42,.58,.34), l=vec3(.70,.78,.44); if(z==AUTOMNE){ float q=fract(bh.x*37.3); if(q<.24){o=vec3(.42,.28,.27);c=vec3(.75,.42,.23);l=vec3(.93,.68,.36);} else if(q<.55){o=vec3(.42,.34,.28);c=vec3(.80,.60,.28);l=vec3(.95,.82,.46);} else {o=vec3(.30,.36,.31);c=vec3(.55,.57,.32);l=vec3(.80,.76,.44);} } if(bs==SAVANE&&z!=AUTOMNE){o=vec3(.27,.36,.33);c=vec3(.48,.58,.36);l=vec3(.76,.78,.48);} if(z==HIVER){o=vec3(.36,.38,.48);c=vec3(.62,.62,.66);l=vec3(.96,.96,.95);}
   col=houppier(bq,vec2(ls.x,-ls.y),o,c*(1.+.16*(bh.y-.5)),l,.14*sin(bq.x*6.+bh.x*30.)*sin(bq.y*6.+bh.y*30.)); } }
 // --- LA FORET : des houppiers serres, ceux du sud devant ceux du nord
 if(!eau&&(s==FORET||s==JUNGLE||dSol(p)<octave(11.)*casePx)){ float g=octave(11.); float by=-9.; vec2 be=vec2(0.); vec3 bh=vec3(0.); int bs=0; vec2 bc=vec2(0.); for(int b=-1;b<=1;b++)for(int a=-1;a<=1;a++){ vec3 h; vec2 q; semis(L,g,float(a),float(b),61.,.95,h,q); q/=g; float r=.52+.40*h.z*h.z; vec2 e=(q-vec2(0.,.12))/r; float an=atan(e.y,e.x); if(length(e)>.93+.045*sin(an*5.+h.x*40.)+.03*sin(an*2.+h.y*30.)||-q.y<by) continue; vec2 c=centre(L,v,q*g); int sc=sol(ivec2(c)); if(sc!=FORET&&sc!=JUNGLE) continue; if(lireN(tRiv,c).r<3.) continue; by=-q.y; be=e; bh=h; bs=sc; bc=c; }
  if(by>-9.){ vec4 lc=lire(t2,bc); float lu=lc.r*mix(.45,1.,lc.g); float q=lire(t1,bc).a*1.15; vec3 o=feuille(bs,z,0,q,bh.y), c=feuille(bs,z,1,q,bh.y), l=feuille(bs,z,2,q,bh.y); vec3 k=houppier(be,vec2(ls.x,-ls.y),o,c,l,.10*(bh.x-.5)+(lu-1.)*.42); k*=mix(vec3(.70,.75,.92),vec3(1.),smoothstep(.35,.95,lu)); k*=mix(vec3(.80,.82,.90),vec3(1.),smoothstep(1.,.80,length(be))); col=k; } }
 // --- LES FRONTIERES : un fil de lumiere, la couleur du peuple dessous
 int zn=zone(p); if(zn>=0){ float d=dZone(p); vec3 k=zoneCouleur(zn); float lum=dot(k,vec3(.3,.6,.1)); vec3 vif=mix(vec3(lum),k,1.25); vec3 cl=mix(vif,vec3(1.,.98,.90),.78); col=mix(col,col*mix(vec3(1.),vif*1.5,.5),.10); col=mix(col,vif,.50*exp(-d/13.)); col=mix(col,vif*.95,smoothstep(9.,7.,d)); col=mix(col,cl,smoothstep(4.6,3.0,d)); }
 // --- LA BRUME DU MATIN, dans les creux
 if(matin>0.&&!eau&&re.b<=0.){ float cr=max(s==VALLEE||s==MARAIS?.8:0.,1.-smoothstep(6.,64.,dr)); float br=cr*smoothstep(-.12,.30,gn(P/octave(70.)*vec3(1.,1.8,1.)+vec3(temps*.04))); col=mix(col,vec3(.90,.88,.88),br*matin*.38); }
 // --- LE DEJA VU : le soleil n'y est plus ; un voile pale
 ivec2 it=ivec2(mix(v,gTouche,.9)); float vu=dVue(it)+12.*gn(P/octave(60.)); float voile=1.-smoothstep(-14.,6.,vu); { float g=dot(col,vec3(.30,.55,.15)); vec3 k=mix(vec3(g),col,.78); k=mix(k*vec3(.86,.92,.97),vec3(.66,.75,.81),.33); col=mix(col,k,voile); }
 // --- L'OMBRE des nuages sur le pays
 float on=lire(t1,v+ls*46.).b; col*=mix(vec3(1.),vec3(.58,.66,.84),smoothstep(0.,.25,on)*.75); }
 // --- LA MER DE NUAGES
 if(nuA>0.){ float g=octave(20.); float best=-1.; vec2 bc=v; vec3 bh=vec3(.5); for(int b=-1;b<=1;b++)for(int a=-1;a<=1;a++){ vec3 h; vec2 q; semis(L,g,float(a),float(b),71.,.95,h,q); if(h.z<=best) continue; vec2 e=q/g; if(dot(e,e)*(1.+.5*h.x)<.62+.12*sin(atan(e.y,e.x)*5.+h.x*30.)){ best=h.z; bh=h; bc=centre(L,v,q); } }
  vec4 lb=lire(t2,bc), rb=lire(t1,bc); vec4 l0=lire(t2,v); float c=rb.b>.0?mix(l0.b,lb.b,.35):l0.b; float loin=smoothstep(30.,190.,-dBrume(p));
  float gr=gn(P/(octave(150.)*2.6)*vec3(1.,1.6,1.)+3.); vec3 o=mix(vec3(.50,.58,.76),vec3(.48,.46,.66),soir), m=mix(vec3(.72,.77,.87),vec3(.76,.70,.80),soir), l=mix(mix(vec3(.985,.90,.85),vec3(.97,.94,.88),smoothstep(.1,.4,heure)),vec3(1.,.86,.68),soir); vec3 k=mix(o,m,smoothstep(.40,.72,c)); k=mix(k,l,smoothstep(.76,.97,c)); k*=1.+.035*(bh.x-.5); 
  vec3 fond=mix(mix(vec3(.54,.62,.77),vec3(.75,.78,.85),smoothstep(-.25,.30,gr)),mix(vec3(.52,.50,.68),vec3(.80,.72,.77),smoothstep(-.25,.30,gr)),soir); k=mix(k,mix(fond,k,.40),loin); col=mix(col,k,nuA); }
 // --- LA LUMIERE DU SOIR : chaude du cote du soleil, bleue en face ; le bord de la planete
 float so=dot((uv-.5)*vec2(1.7,1.),ls); vec3 froid=mix(mix(vec3(.92,.96,1.03),vec3(.88,.90,1.06),matin),vec3(.84,.83,1.02),soir), clair=mix(mix(vec3(1.04,1.01,.95),vec3(1.09,.99,.93),matin),vec3(1.13,.99,.80),soir); col*=mix(froid,clair,smoothstep(-.8,.8,so));
 if(nuit>0.){ vec3 al=col; float g=dot(col,vec3(.3,.6,.1)); col=mix(vec3(g),col,.45)*vec3(.17,.24,.44); for(int i=0;i<nFeux;i++){ float d=length(v-feux[i].xy)/feux[i].z; float f=feux[i].w*(exp(-d*d*3.)+.35*exp(-d*1.6)); col+=al*vec3(1.35,.72,.30)*f; col=mix(col,vec3(1.,.80,.42),clamp(feux[i].w*exp(-d*d*60.),0.,1.)); } col=mix(al,col,nuit); }

 float zc=zProf(p); if(casePx<24.){ col*=mix(vec3(.55,.62,.86),vec3(1.),smoothstep(-.9,.35,so*.9+zc-.62)); col=mix(vec3(.66,.82,.95),col,smoothstep(.72,.86,zc)*.8+.2*smoothstep(.718,.74,zc)); }
 return col; }
"""

class Tableau(Vue):
    """Une vue du banc + les passes de la peinture."""
    def __init__(self, nom, heure=.30, saison=None, age=0.0, nuit=0.0):
        rendu.ICI = Path(__file__).resolve().parent if nom in ("monts", "g1", "g2") else ICI
        super().__init__(nom); self.heure, self.saison, self.age, self.nuit, self.feux = heure, saison, age, nuit, []
        c = ctx(); cam = self.obj["camera"]; self.petit = (W, H)
        self.cam1 = (math.cos(cam["yaw"]), math.sin(cam["yaw"]), math.cos(cam["pitch"]), math.sin(cam["pitch"]))
        self.cam2 = (cam["cx"] * SS, cam["cy"] * SS, cam["focal"] * SS, cam["dist"])
        def tex(size, comps, data, dtype="f2", lin=True):
            x = c.texture(size, comps, data, dtype=dtype, alignment=1); f = moderngl.LINEAR if lin else moderngl.NEAREST; x.filter = (f, f); x.repeat_x = x.repeat_y = False; return x
        self.tex["tRiv"] = tex((W, H), 2, self._rives().astype(np.float16).tobytes())
        self.tex["tLisse"] = tex((W, H), 1, self._lisse(self.c["hauteur"][::2, ::2].astype(np.float32)).astype(np.float16).tobytes())
        pal = np.zeros((12, 15, 3), np.float32)
        for k, sz in enumerate(self.obj["saisons"]):
            for i, n in enumerate(self.obj["sols"]):
                for t, hx in enumerate(PALETTES[sz][n].split()): pal[k * 3 + t, i] = np.array(h2(hx)) / 255
        self.tex["tPal"] = tex((15, 12), 3, pal.tobytes(), "f4", False)
        self.p1, self.p2, self.p3 = (c.framebuffer([tex((W, H), 4, None)]) for _ in range(3)); self.temps_passes = {}
    def _lisse(self, a):
        """La hauteur, adoucie sur environ une case (le pas des cases ne se voit plus)."""
        r = max(2, int(self.case_px * .55))
        for _ in range(3):
            for ax in (0, 1):
                pad = [(0, 0), (0, 0)]; pad[ax] = (r + 1, r); q = np.cumsum(np.pad(a, pad, mode="edge"), axis=ax)
                a = (np.take(q, range(2 * r + 1, q.shape[ax]), ax) - np.take(q, range(0, q.shape[ax] - 2 * r - 1), ax)) / (2 * r + 1)
        return a
    def _rives(self):
        """La distance a la rive (pixels 2x, <0 dans l'eau), et la demi-largeur, au pas de l'ecran."""
        M = 90.0; d = np.full((H, W), M * 2, np.float32); lw = np.zeros((H, W), np.float32)
        for r in self.obj["rivieres"]:
            p = np.array(r["pts"], np.float32); half = LARGEURS.get(r["large"], r["large"] * .55) 
            if self.case_px < 12: half = max(1.0, half)
            x0, y0 = np.maximum(p.min(0) - M, 0).astype(int); x1, y1 = np.minimum(p.max(0) + M, (W, H)).astype(int)
            if x1 <= x0 or y1 <= y0: continue
            Y, X = np.mgrid[y0:y1, x0:x1].astype(np.float32); best = np.full(X.shape, 1e9, np.float32)
            for a, b in zip(p[:-1], p[1:]):
                v = b - a; Lg = float(v @ v) + 1e-6; t = np.clip(((X - a[0]) * v[0] + (Y - a[1]) * v[1]) / Lg, 0, 1)
                best = np.minimum(best, (X - a[0] - t * v[0]) ** 2 + (Y - a[1] - t * v[1]) ** 2)
            q = (np.sqrt(best) - half) * 2; s = (slice(y0, y1), slice(x0, x1)); m = q < d[s]; d[s][m] = q[m]; lw[s][m] = half * 2
        return np.stack([d, lw], -1)
    def _passe(self, nom, corps, fin, fbo, temps):
        cst = "\n".join(f"const int {n}={i};" for i, n in enumerate(self.obj["sols"])) + "\n" + "\n".join(f"const int {n}={i};" for i, n in enumerate(self.obj["saisons"]))
        prog = ctx().program(vertex_shader=_VERT, fragment_shader=ENTETE.replace("CONSTANTES", cst) + COMMUN + "\n#line 1\n" + corps + fin)
        def put(k, val):
            if k in prog: prog[k].value = val
        textures = {**self.tex, **{k: f.color_attachments[0] for k, f in (("t1", self.p1), ("t2", self.p2), ("t3", self.p3)) if f is not fbo}}
        for i, (k, x) in enumerate(textures.items()):
            if k in prog: x.use(i); put(k, i)
        put("temps", temps); put("casePx", self.case_px * SS); put("taille", tuple(map(float, self.size))); put("joueur", float(self.obj["joueur"]["zone"]))
        put("cam1", self.cam1); put("cam2", self.cam2); put("soleil", self.soleil()); put("saisonForcee", -1.0 if self.saison is None else float(self.obj["saisons"].index(self.saison))); put("age", self.age); put("nuit", self.nuit); put("heure", self.heure); feux = (list(self.feux) + [(0, 0, 1, 0)] * 24)[:24]; put("nFeux", len(self.feux)); put("feux", feux)
        vao = ctx().vertex_array(prog, [(self.quad, "2f", "pos")]); fbo.use(); ctx().finish(); q = ctx().query(time=True)
        with q: vao.render(moderngl.TRIANGLE_STRIP)
        self.temps_passes[nom] = round(q.elapsed / 1e6, 2)
    def soleil(self):
        """Le soleil va de l'est (l'aube des clans) a l'ouest (le soir des royaumes). x a droite, y vers le bas."""
        a = math.radians(-20 - 140 * self.heure); el = math.radians(25 + 9 * math.sin(math.pi * self.heure)); 
        x, y = math.cos(a), math.sin(a) ; return (x * math.cos(el), y * math.cos(el), math.sin(el))
    def mesurer(self, n=25):
        """Le temps de chaque passe (ms) : le plus court de n images (la machine est partagee), et la mediane."""
        t = []
        for i in range(n): self.peindre(temps=i / 60, lire=False); t.append(dict(self.temps_passes))
        return {k: (min(x[k] for x in t), sorted(x[k] for x in t)[n // 2]) for k in t[0]}, round(min(sum(x.values()) for x in t), 2), round(sorted(sum(x.values()) for x in t)[n // 2], 2)
    def peindre(self, temps=0.0, lire=True, grand=False):
        self._passe("relief", RELIEF, FIN1, self.p1, temps); self._passe("lumiere", LUMIERE, FIN1, self.p2, temps); self._passe("couleur", COULEUR, FIN1, self.p3, temps)
        self._passe("pinceau", PINCEAU, FIN2, self.fbo, temps); self.ms = round(sum(self.temps_passes.values()), 2)
        if not lire: return None
        a = np.frombuffer(self.fbo.read(components=3), np.uint8).reshape(self.size[1], self.size[0], 3)[::-1].astype(np.uint16)
        if grand:   # l'image entiere a 3072x1728, les bords adoucis
            q = np.pad(a, ((1, 1), (1, 1), (0, 0)), mode="edge"); a = ((a * 4 + q[:-2, 1:-1] + q[2:, 1:-1] + q[1:-1, :-2] + q[1:-1, 2:] + 4) // 8).astype(np.uint8); s = pygame.Surface(self.size); pygame.surfarray.blit_array(s, a.transpose(1, 0, 2)); return s
        a = ((a[::2, ::2] + a[1::2, ::2] + a[::2, 1::2] + a[1::2, 1::2] + 2) // 4).astype(np.uint8)
        s = pygame.Surface((W, H)); pygame.surfarray.blit_array(s, a.transpose(1, 0, 2)); return s
    def voir(self, f, canal=None, ech=1.0, dec=0.0):
        """Une passe en gris, pour la regarder."""
        a = np.frombuffer(f.read(components=4, dtype="f2"), np.float16).reshape(H, W, 4)[::-1].astype(np.float32); a = a[..., canal] if canal is not None else a[..., :3]
        a = np.clip((a * ech + dec) * 255, 0, 255).astype(np.uint8); a = np.repeat(a[..., None], 3, -1) if a.ndim == 2 else a
        s = pygame.Surface((W, H)); pygame.surfarray.blit_array(s, a.transpose(1, 0, 2)); return s
HEURES = {'debut': .14, 'pays': .36, 'royaume': .42, 'planete': .42, 'monts': .30}
LARGEURS = {1: .9, 2: 1.15, 3: 1.6, 4: 2.2, 5: 2.9, 6: 3.6, 7: 4.4, 8: 5.0, 9: 5.6}

if __name__ == "__main__":
    import time; Path("tmp").mkdir(exist_ok=True)
    for a in (sys.argv[1:] or ["debut"]):
        n, sz, he = (a.split(":") + ["", ""])[:3]
        t = time.time(); v = Tableau(n, saison=sz or None, heure=float(he or HEURES.get(n, .4))); print(n, "charge", round(time.time() - t, 1)); im = v.peindre(); print(v.temps_passes, v.ms, "ms")
        pygame.image.save(im, f"tmp/{n}_carte.png"); pygame.image.save(v.voir(v.p2, 0, .6), f"tmp/{n}_lam.png"); pygame.image.save(v.voir(v.p2, 2), f"tmp/{n}_nuage.png"); pygame.image.save(v.voir(v.p1, 2,.6), f"tmp/{n}_nh.png")
