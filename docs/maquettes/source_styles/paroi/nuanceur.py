"""LE NUANCEUR (GLSL) : la matiere, les lavis, l'eau, les frontieres, la lumiere du feu."""

COMMUN = """
uniform sampler2D tA, tB, tPeint, tGens, tGrave, tRive;
uniform vec4 lavis[16];
uniform vec3 cNu, cNuO, cEau, cEauP, cEcume, cRiv, cRivB, cFeu, cPenombre, cNuit;
uniform vec2 feu; uniform float neige, tuile, forceTerre, vignette;

// --- la matiere, ancree sur la sphere ; deux echelles qui se fondent quand on zoome
float gJ0, gJ1, gFr, gL0, gL1;
void echelles(){ float j=log2(2048./(tuile*casePx)); float k=floor(j); gFr=smoothstep(.25,.75,j-k); gJ0=1./(tuile*exp2(k)*CASE); gJ1=gJ0*.5; gL0=max(0.,j-k); gL1=max(0.,j-k-1.); }
vec4 deux(sampler2D t, vec2 u){ vec4 a=vec4(0.); if(gFr<.999) a=textureLod(t,u*gJ0,gL0); if(gFr>.001) a=mix(a,textureLod(t,u*gJ1+vec2(.37,.11),gL1),gFr); return a; }
vec4 lire(sampler2D t, vec3 m){ vec3 a=abs(m), w=a*a; w*=w; w*=w; w/=w.x+w.y+w.z; vec4 s=vec4(0.); float q=0.;
  if(w.z>.04){ s+=w.z*deux(t,atan(m.xy/a.z)); q+=w.z; }
  if(w.x>.04){ s+=w.x*deux(t,atan(m.zy/a.x)+vec2(.5,.2)); q+=w.x; }
  if(w.y>.04){ s+=w.y*deux(t,atan(m.xz/a.y)+vec2(.2,.7)); q+=w.y; }
  return s/q; }
vec3 teinte(vec3 c, vec3 p, float a){ return mix(c, p, clamp(a,0.,1.)); }
"""

PIGMENTS = COMMUN + """
uniform float relief, reliefNuit;
vec3 style(ivec2 p){
  echelles();
  vec2 P=vec2(p); vec3 m=monde(p); int s0=sol(p);
  if(s0==255){                                   // hors du monde : le noir de la salle, une lueur au bord
    return cNuit*.5*(.7+.6*hash1(vec3(P,3.)))*.35;
  }
  vec4 A=lire(tA,m), B=lire(tB,m);
  // --- le relief : la matiere, les montagnes du monde (la bosse de la roche), le bord de l'enduit
  int e=2; vec2 g=vec2(lire(tA,monde(p+ivec2(e,0))).r-A.r, lire(tA,monde(p+ivec2(0,e))).r-A.r);
#if MATIERE==1
  vec2 gb=vec2(lire(tB,monde(p+ivec2(e,0))).g-B.g, lire(tB,monde(p+ivec2(0,e))).g-B.g);
#endif
  int E=18; vec2 gt=vec2(hauteur(p+ivec2(E,0))-hauteur(p-ivec2(E,0)), hauteur(p+ivec2(0,E))-hauteur(p-ivec2(0,E)));
  float db=dBrume(p), dv=dVue(p);
  float tr=(A.a-.5), ta=(A.b-.5), fi=(B.a-.5);
  float bord=db+ (ta*26.+tr*13.+fi*8.);
  float K=smoothstep(-1.5,1.5,bord);              // le connu : la ou l'on a peint
  vec2 pente=g*mix(reliefNuit,relief,K);
#if MATIERE==1
  float bk=smoothstep(17.,34.,casePx); pente=mix(gb*7.*bk+g*reliefNuit*mix(1.5,.4,bk), g*relief, K);
  vec2 gl=vec2(dBrume(p+ivec2(3,0))-dBrume(p-ivec2(3,0)), dBrume(p+ivec2(0,3))-dBrume(p-ivec2(0,3)))/6.;
  pente+=gl*2.2*exp(-abs(bord-1.)/3.2);           // l'epaisseur de l'enduit
#endif
  pente+=gt*forceTerre*K;
  // --- la roche nue
  vec3 c=mix(cNuO,cNu,smoothstep(.18,.62,A.b*.55+A.r*.45));
  c=mix(c,cNu*1.06,B.g*.55*float(MATIERE==0));
  c*=1.-.62*B.r*.9; c*=.93+.14*A.g; c*=1.-.20*B.b*float(MATIERE==0);
#if MATIERE==2
  c=mix(cNuO,cNu,smoothstep(.10,.75,A.b)); c*=.90+.20*A.a; c=mix(c,vec3(.20,.42,.36),B.g*.30*(1.-K*.4)); c*=1.-.35*B.r;
#endif
  float seuil=clamp(.44*B.a+.48*A.a+.09*A.g,0.,1.);
  float gsoir=0.;
  // --- les lavis de la terre
  vec2 off=vec2(ta*34.+tr*7., (A.r-.5)*38.+fi*5.);
  ivec2 q=p+ivec2(off); int s=sol(q); if(s==255) s=s0;
  float dc=dCote(p)+tr*5.+fi*4.;
  bool eau=(s0==EAU);
  if(s==EAU||s==COTE) s=s0;
  if(!eau){
    vec4 lv=lavis[s];
    if(s==SAVANE||s==PLAINE||s==STEPPE){ float hu=smoothstep(1.35,2.9,humidite(p)+ta*.9); lv.rgb=mix(lv.rgb,lavis[VALLEE].rgb*vec3(1.08,1.02,.92),hu*.42); lv.a+=hu*.16; }   // plus vert la ou il pleut
    float d=lv.a*(.46+1.08*A.b)*(.76+.48*A.a);
    d+=.30*lv.a*exp(-dSol(q)/7.);                  // le pigment s'accumule au bord du lavis
    #if MATIERE==2
    float cov=lv.a*smoothstep(-.5,2.5,dSol(q));
#else
    float cov=smoothstep(seuil*.70-.16,seuil*.70+.46,d*1.06);
#endif
    c=mix(c,c*.18+lv.rgb*(.74+.16*A.r),cov*.94);
    if(neige>0.){ float nn=neige*smoothstep(.30,.62,A.b*.45+B.a*.25+.30-.30*float(s==JUNGLE))*(s==VALLEE||s==MARAIS?.46:1.); c=mix(c,vec3(.925,.905,.865)*(.90+.14*A.r),nn); }
#if MATIERE==2
    { float t=dSol(q)-1.; float si=exp(-t*t/3.); c=mix(c,vec3(.17,.11,.07),.80*si*step(dCote(p),190.)*0.+.72*si*(1.-step(24.,dc)*0.)); }
#endif
#if MATIERE==1
    c=mix(c,c*vec3(.66,.52,.42),.62*smoothstep(2.6,.9,abs(dSol(q)-1.5))*smoothstep(.22,.42,seuil+.1));   // le trait qui cerne le lavis
#endif
    c=mix(c,vec3(.93,.84,.66)*(.92+.12*A.g),.80*smoothstep(15.,5.,dc)*smoothstep(-1.,2.,dc)*step(dCote(p),190.));   // le sable du rivage
    c*=1.-.45*smoothstep(3.6,1.2,abs(dc-1.));
  }
  // --- les peuples : un souffle de pigment, plus dense au bord
  int z=zone(p); if(z>=0){ vec3 zc=zoneCouleur(z); float mz=max(zc.r,max(zc.g,zc.b)); zc*=max(1.,.74/mz); float dz=dZone(p)+ta*10.;
    float o=.30+.52*exp(-max(dz,0.)/(.62*casePx)); float gout=smoothstep(.70,.22,seuil)*.35+.72;
    vec3 pz=mix(zc,zc*zc*1.18,.45); c=mix(c,pz*(.55+.55*dot(c,vec3(.33))),clamp(o*gout,0.,.86)*float(!eau)); }
  // --- les champs : des coups de peigne
  float ch=champ(p); if(ch>.2&&!eau){ float k=6.2831/( .30*casePx ); float r=sin((P.x*.86+P.y*.5+ta*20.)*k); c=mix(c,vec3(.80,.60,.20),.85*smoothstep(.2,.36,ch)); c=mix(c,vec3(.36,.17,.08),.75*smoothstep(.15,.65,r)*smoothstep(.2,.36,ch)); }
  // --- l'eau
  if(eau){
    float pr=clamp(-dc/190.,0.,1.); c=mix(cEau,cEauP,smoothstep(0.,.9,pr))*(.80+.34*A.b)*(.92+.16*A.g);
    // des lignes a la main qui suivent la cote et s'effacent au large
    float u=(-dc+ta*20.)/(17.+pr*20.); float l=abs(fract(u)-.5)*2.; float w=mix(.30,.10,pr);
    float trait=smoothstep(1.-w,1.-w*.35,l)*step(.35,u); trait*=smoothstep(.36,.60,A.b*.6+A.a*.5)*(1.-smoothstep(.30,.95,pr));
    c=mix(c,cEcume,trait*.78); c=mix(c,cEcume,.90*smoothstep(-7.,-3.,dc)*smoothstep(1.,-2.,dc)*smoothstep(.25,.5,A.a+.12));
    pente*=.55;
  }
  // --- les rivieres : un sillon, l'eau dedans, l'argile blanche sur une levre
  float dr=texelFetch(tRive,p,0).r+tr*2.2+fi*1.6;
  if(dr<14.&&!eau){
    float f=smoothstep(1.,-1.,dr); vec2 gr=vec2(texelFetch(tRive,lim(p+ivec2(2,0)),0).r-texelFetch(tRive,lim(p-ivec2(2,0)),0).r, texelFetch(tRive,lim(p+ivec2(0,2)),0).r-texelFetch(tRive,lim(p-ivec2(0,2)),0).r)*.25;
    c=mix(c,cRivB,.70*smoothstep(8.,2.5,dr)*(1.-f)); c=mix(c,cRiv*(.85+.3*A.b),f*.97);
    pente+=gr*1.5*exp(-pow((dr-.5)/2.2,2.));
  }
  // --- les tampons (arbres, monts, betes) : le pigment accroche les grains de la roche
#if MATIERE==2
  pente+=vec2(texelFetch(tPeint,lim(p+ivec2(2,0)),0).a-texelFetch(tPeint,lim(p-ivec2(2,0)),0).a, texelFetch(tPeint,lim(p+ivec2(0,2)),0).a-texelFetch(tPeint,lim(p-ivec2(0,2)),0).a)*-.55;
#endif
  vec4 T=texelFetch(tPeint,p,0); if(T.a>.01){ vec3 tc=T.rgb/T.a; float cv=smoothstep(seuil*.62-.08,seuil*.62+.20,T.a); c=mix(c,tc*(.86+.26*A.r),cv*.97); }
  // --- ce que l'on n'a pas vu : la roche sans peinture (et les betes gravees)
  vec3 nu=mix(cNuO,cNu,.35+.3*A.b)*(1.-.5*B.r); float grv=texelFetch(tGrave,p,0).r;
#if MATIERE==1
  float br=smoothstep(17.,34.,casePx); nu=vec3(.52,.38,.26)*mix(.62+.55*A.r,.40+.72*B.g,br)*(.9+.2*A.g); nu=mix(nu,vec3(.86,.70,.44),B.b*.55);
#endif
#if MATIERE==2
  nu=mix(vec3(.10,.17,.21),vec3(.13,.27,.27),B.g*.8+.2*A.b)*(.86+.28*A.g)*(1.-.3*B.r); nu=mix(nu,vec3(2.35,1.72,.80)*(.85+.3*A.a),grv);
#endif
  vec2 gg=vec2(texelFetch(tGrave,lim(p+ivec2(2,0)),0).r-texelFetch(tGrave,lim(p-ivec2(2,0)),0).r, texelFetch(tGrave,lim(p+ivec2(0,2)),0).r-texelFetch(tGrave,lim(p-ivec2(0,2)),0).r);
  c=mix(nu,c,K); pente-=gg*1.3*(1.-K);
  // --- la lumiere : un feu, pres des siens ; elle vacille
  float vac=1.+.035*sin(temps*7.1)+.025*sin(temps*11.7+1.3);
  vec2 vf=(feu-P)/taille.y; float df=length(vf); vec3 L=normalize(vec3(vf/(df+.25)*.80,.72)); vec3 n=normalize(vec3(-pente,1.));
  float o=clamp(dot(n,L)/L.z,.0,2.); o=mix(1.,o,1.);
  float vue=.50*smoothstep(-5.,9.,dv+ta*10.)+.50*smoothstep(-40.,185.,dv);
  float loin=smoothstep(-192.,0.,dv); loin*=loin;
  float chaud=1.10-.20*smoothstep(.2,1.3,df);
  vec3 lum=mix(cPenombre*(.80+.62*loin), cFeu*chaud*vac, vue);
  lum=mix(cNuit*(.62+2.1*loin), lum, K);
  float gris=dot(c,vec3(.30,.55,.15)); c=mix(mix(vec3(gris),c,.94),c,vue);
  c*=lum*mix(.62+.38*o*o, o, .60);
  c+=(1.-K)*grv*vec3(.110,.083,.060)*(1.+1.5*loin)*float(MATIERE!=2);
#if MATIERE==2
  { vec3 v3=vec3(0.,0.,1.); vec3 hv=normalize(L+v3); float nh=max(dot(n,hv),0.); float sp=pow(nh,60.)+.28*pow(nh,9.); float metal=mix(1.,.45,float(eau))*(.35+.65*A.a); c+=cFeu*vec3(1.,.80,.46)*sp*metal*(.42*vue+.16*K+.06)*smoothstep(1.7,.1,df)+vec3(.9,.65,.3)*grv*(1.-K)*sp*.25; }
#endif
  // --- les gens et les villages : peints epais, toujours lisibles
  vec4 G=texelFetch(tGens,p,0); if(G.a>.004){ vec3 gc=G.rgb/G.a; float cv=smoothstep(seuil*.34-.05,seuil*.34+.16,G.a); float lg=max(dot(lum,vec3(.33)),.55); c=mix(c,gc*mix(vec3(1.),cFeu,.55)*lg*(.86+.14*o),cv); }
#ifdef PLANETE
  vec2 sr=(P-vec2(1536.,916.))/1541.; float r2=dot(sr,sr); vec3 ns=vec3(sr,sqrt(max(0.,1.-r2))); float ls=max(0.,dot(ns,normalize(vec3(-.52,-.55,.65)))); c*=mix(mix(.34,3.0,pow(ls,1.7)),mix(.66,1.06,ls),K); c+=vec3(.13,.076,.042)*pow(r2,9.)*(.35+.9*ls)*(1.-K*.5);
#endif
  vec2 vg=(P/taille-.5)*vec2(1.05,1.1); c*=1.-vignette*dot(vg,vg);
  return c;
}
"""

TAMPON_V = """#version 330
uniform vec2 taille; in vec2 coin; in vec2 centre; in vec2 dim; in float rot; in vec2 cel; in vec3 c0; in vec3 c1; in vec3 c2; in float alpha;
out vec2 uv; flat out vec3 v0,v1,v2; flat out float va;
uniform vec2 pasAtlas;
void main(){ float c=cos(rot),s=sin(rot); vec2 q=coin*dim*.5; q=vec2(q.x*c-q.y*s,q.x*s+q.y*c)+centre; vec2 n=q/taille*2.-1.; gl_Position=vec4(n.x,n.y,0.,1.);
 uv=(cel+.004+(coin*.5+.5)*.992)*pasAtlas; v0=c0;v1=c1;v2=c2;va=alpha; }"""
TAMPON_F = """#version 330
uniform sampler2D atlas; in vec2 uv; flat in vec3 v0,v1,v2; flat in float va; out vec4 o;
void main(){ vec3 t=texture(atlas,uv).rgb; float a=1.-(1.-t.r)*(1.-t.g)*(1.-t.b); if(a<.004) discard; vec3 c=(v0*t.r+v1*t.g+v2*t.b)/max(t.r+t.g+t.b,1e-4); o=vec4(c*a*va,a*va); }"""
