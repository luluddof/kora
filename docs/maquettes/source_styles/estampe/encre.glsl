// ESTAMPE : la planche (pierre, bois, bronze), l'epreuve du trait, le tirage en couleurs.
uniform vec4 cam, rot; uniform sampler2D tMien; uniform int epoque, tirage; uniform sampler3D tBruit; uniform sampler2D tBetes;
const vec3 PALE=vec3(.165,.300,.520); const vec3 MERPALE=vec3(.735,.800,.815); const vec3 PAPIER_VU=vec3(.905,.860,.750);
float gAA=.02;
// un bruit tout pret (une texture 3D de 64 cases) : une lecture a la place de huit hachages
float br(vec3 x){ vec3 i=floor(x),f=fract(x); f=f*f*(3.-2.*f); return texture(tBruit,(i+f+.5)/64.).r; }
struct Encres { vec3 papier, noir, savane, plaine, steppe, desert, vallee, marais, foret, jungle, colline, roche, feuA, feuB, jungA, eau, large, ecume, plage, acacia; };
Encres E;
void encres(int s){
 if(s==PRINTEMPS) E=Encres(vec3(.968,.935,.835),vec3(.115,.125,.20), vec3(.875,.815,.405),vec3(.760,.815,.470),vec3(.850,.800,.520),vec3(.945,.850,.640),
   vec3(.400,.680,.420),vec3(.500,.720,.590),vec3(.560,.720,.420),vec3(.190,.480,.360),vec3(.790,.740,.450),vec3(.740,.700,.720), vec3(.925,.590,.620),vec3(.300,.560,.350),vec3(.130,.390,.310),
   vec3(.240,.470,.720),vec3(.110,.250,.480),vec3(.700,.840,.880),vec3(.955,.870,.670),vec3(.290,.500,.270));
 else if(s==ETE) E=Encres(vec3(.965,.925,.810),vec3(.10,.12,.17), vec3(.930,.735,.250),vec3(.690,.730,.310),vec3(.890,.740,.350),vec3(.960,.810,.510),
   vec3(.250,.580,.330),vec3(.360,.630,.480),vec3(.290,.510,.280),vec3(.100,.390,.290),vec3(.800,.640,.300),vec3(.690,.620,.600), vec3(.130,.400,.260),vec3(.210,.500,.260),vec3(.070,.310,.230),
   vec3(.110,.420,.660),vec3(.050,.190,.400),vec3(.600,.820,.850),vec3(.965,.850,.590),vec3(.200,.390,.180));
 else if(s==AUTOMNE) E=Encres(vec3(.960,.905,.785),vec3(.125,.105,.135), vec3(.890,.640,.245),vec3(.930,.770,.410),vec3(.870,.700,.390),vec3(.940,.800,.560),
   vec3(.375,.565,.445),vec3(.500,.635,.545),vec3(.800,.440,.200),vec3(.170,.400,.325),vec3(.800,.540,.270),vec3(.690,.600,.580), vec3(.700,.215,.130),vec3(.910,.560,.140),vec3(.105,.310,.255),
   vec3(.165,.330,.520),vec3(.080,.165,.325),vec3(.660,.760,.760),vec3(.950,.840,.620),vec3(.330,.330,.170));
 else E=Encres(vec3(.945,.945,.925),vec3(.085,.120,.215), vec3(.930,.925,.890),vec3(.915,.925,.920),vec3(.920,.915,.880),vec3(.930,.900,.820),
   vec3(.690,.780,.815),vec3(.620,.720,.770),vec3(.800,.850,.870),vec3(.330,.480,.510),vec3(.860,.885,.900),vec3(.600,.660,.740), vec3(.230,.340,.450),vec3(.330,.440,.530),vec3(.160,.300,.360),
   vec3(.175,.290,.470),vec3(.060,.115,.250),vec3(.720,.810,.870),vec3(.900,.880,.820),vec3(.600,.480,.270));
}
vec3 aplat(int s){ return s==SAVANE?E.savane:s==PLAINE?E.plaine:s==VALLEE?E.vallee:s==STEPPE?E.steppe:s==DESERT?E.desert:s==FORET?E.foret:s==JUNGLE?E.jungle:s==MARAIS?E.marais:
  s==COLLINE?E.colline:s==MONTAGNE?E.roche:s==COTE?E.plage:s==TOUNDRA?mix(E.steppe,E.roche,.5):E.papier; }
vec3 ecran(vec3 w){ float x1=w.x*rot.x+w.z*rot.y, z1=-w.x*rot.y+w.z*rot.x, y2=w.y*rot.z-z1*rot.w, z2=w.y*rot.w+z1*rot.z, d=cam.w-z2; return vec3(cam.x+cam.z*x1/d, cam.y-cam.z*y2/d, z2); }
vec4 mien(ivec2 p){ return texelFetch(tMien,lim(p),0); }
float plein(float d){ return smoothstep(gAA,-gAA,d); }
float trait(vec2 q, vec2 a, vec2 b, float wa, float wb){ vec2 d=b-a; float t=clamp(dot(q-a,d)/dot(d,d),0.,1.); return plein(length(q-a-d*t)-mix(wa,wb,t)); }
float cote2(vec2 q, vec2 a, vec2 b){ vec2 d=b-a; return (d.x*(q.y-a.y)-d.y*(q.x-a.x))/length(d); }
void pose(inout vec3 c, vec3 enc, float a){ c=mix(c,enc,a); }

// --- LES TAILLES : un poncif par case, pose entier (jamais coupe au bord d'un sol)
void couronne(inout vec3 c, vec2 q, vec2 o, float r, vec3 h, vec3 feuille, vec3 noir, float creux){
 vec2 v=q-o; float ang=atan(v.y,v.x); float n=(br(vec3(cos(ang),sin(ang),0.)*2.1+h*19.)-.5);
 float R=r*(1.+.42*n+.05*sin(ang*13.+h.x*6.3)); float l=length(v); float d=l-R; if(d>.05) return;
 bool neige=E.papier.b>.9&&noir!=mix(PAPIER_VU,PALE,.46); vec2 dir=vec2(.64,-.77); float cote=dot(v,dir)/r;                                      // >0 : le cote de l'ombre
 pose(c,noir,plein(d-.030*smoothstep(-.9,.3,cote)-.004)); float dedans=plein(d+.004);
 pose(c,feuille,dedans);
 // les coups de gouge : des traits courbes qui partent de l'ombre et s'effilent vers la lumiere
 float arc=length(v-dir*r*-1.15)/r; float t=arc*4.6+h.y*5.; float larg=smoothstep(-.42,.80,cote)*.98;
 float cut=smoothstep(larg+.10,larg-.10,abs(fract(t)-.5)*2.); pose(c,noir,dedans*cut*creux); if(neige) pose(c,E.papier,dedans*step(.16*r,v.y+.05*r*sin(v.x/r*9.+h.x*7.)-v.x*.25));
}
void poncif(inout vec3 c, vec2 q, int s, vec3 h, int etat, float pente, vec2 versant){
 vec3 P=E.papier; bool pale=etat==1; vec3 K=pale?PALE:mix(E.noir,aplat(s),.16); if(pale) P=PAPIER_VU; vec3 L=pale?mix(P,K,.46):K; vec3 F;
 if(s==SAVANE || s==STEPPE || s==PLAINE || s==VALLEE || s==TOUNDRA || s==DESERT){
  bool arbre = (s==SAVANE && h.z>.915) || (s==VALLEE && h.z>.80) || (s==PLAINE && h.z>.93);
  if(arbre){
   if(s==SAVANE){ q/=.95+.65*h.x;
     float a=max(trait(q,vec2(0.),vec2(.02,.34),.050,.030),max(trait(q,vec2(.02,.30),vec2(-.22,.56),.028,.018),trait(q,vec2(.02,.30),vec2(.24,.56),.028,.018)));
     vec2 v=q-vec2(.0,.56); float bord=.02*sin(v.x*34.+h.x*9.); float d=max(length(v/vec2(.50,.235))-1.,-(v.y+bord)/.235)*.20;
     vec3 fe=pale?mix(P,K,.10):E.acacia; pose(c,L,a); pose(c,L,plein(d-.026)); pose(c,fe,plein(d));
     float cr=plein(d)*step(.0,v.x*.35-v.y+.075); pose(c,L,cr*(pale?.0:.92));
     float cut=plein(d)*smoothstep(.13,.07,abs(fract(v.y*15.)-.5))*step(v.x*.35-v.y+.075,0.)*step(v.x,.10); pose(c,pale?L:mix(E.acacia,E.savane,.75),cut*.8); if(!pale&&E.papier.b>.9) pose(c,E.papier,plein(d)*step(.0,v.y-.075-.03*sin(v.x*21.+h.y*7.)-v.x*.12));
     return; }
   q/=.92+.3*h.x; pose(c,L,trait(q,vec2(0.,-.02),vec2(0.,.3),.040,.03)); couronne(c,q,vec2(0.,.50),.27,h,pale?mix(P,K,.07):(h.y>.52?(E.feuA.b>.5?E.feuA:E.feuB):mix(E.vallee,E.feuB,.35)),L,pale?.55:1.); return; }
  float dens = s==VALLEE?.72:(s==SAVANE?.50:s==PLAINE?.42:s==STEPPE?.62:s==TOUNDRA?.45:.16); if(h.z>dens) return;
  vec3 g=pale?mix(P,K,.34):mix(aplat(s),K,s==SAVANE?.62:.55); float w=.026;
  if(s==DESERT){ float d=abs(length(q*vec2(1.,2.2)-vec2(0.,-.3))-.45); pose(c,g,plein(d-.022)*step(0.,q.y)); return; }
  float k=.75+.55*h.y; q/=k; float inc=(h.x-.5)*.10+.05; float a=0.;
  a=max(a,trait(q,vec2(-.02,0.),vec2(-.15+inc,.20),w,.004)); a=max(a,trait(q,vec2(.0,0.),vec2(-.03+inc,.30),w,.004));
  a=max(a,trait(q,vec2(.02,0.),vec2(.09+inc,.25),w,.004)); a=max(a,trait(q,vec2(.035,0.),vec2(.19+inc,.14),w,.004));
  pose(c,g,a); return; }
 if(s==FORET || s==JUNGLE){
  q/=1.16+.42*h.y;
  if(s==JUNGLE && h.z>.62){ vec2 t=vec2(.07*(h.x-.5)*2.,.66); float a=trait(q,vec2(0.),t,.040,.026);
   vec3 fe=pale?mix(P,K,.45):K; for(int i=0;i<6;i++){ float an=-.45+float(i)*.80; vec2 di=vec2(cos(an),sin(an)*.8); vec2 m=t+di*.20+vec2(0.,.07); a=max(a,max(trait(q,t,m,.030,.034),trait(q,m,t+di*.36-vec2(0.,.05),.034,.004))); } pose(c,fe,a); return; }
  if(s==FORET && h.z>.84){ float a=0.,b=0.; vec2 v=q; for(int i=0;i<3;i++){ float y0=.10+float(i)*.21, hw=.27-.065*float(i); float d=max(abs(v.x)-hw*(1.-(v.y-y0)/.34),max(y0-v.y,v.y-y0-.34)); a=max(a,plein(d*.8-.02)); b=max(b,plein(d*.8+.004)); }
   pose(c,L,trait(q,vec2(0.),vec2(0.,.12),.04,.04)); pose(c,L,a); pose(c,pale?mix(P,K,.12):mix(E.jungA,E.feuB,.12),b*step(v.x,.03+.02*sin(v.y*40.))); return; }
  vec3 fe=pale?mix(P,K,.03+.05*h.x):(s==JUNGLE?(h.x>.5?E.jungA:E.jungle):(h.x>.80?E.feuB:h.x>.34?E.feuA:E.feuA.b>.5?mix(E.feuB,E.foret,.6):mix(E.feuA,E.foret,.55)));
  pose(c,L,trait(q,vec2(0.,-.02),vec2(0.,.3),.045,.03)); couronne(c,q,vec2(0.,.50),s==JUNGLE?.40:.36,h,fe,L,pale?.55:1.); return; }
 if(s==MARAIS){ if(h.z>.74) return; vec3 g=pale?mix(P,K,.30):mix(E.marais,K,.78);
  float a=trait(q,vec2(-.26,-.02),vec2(.28,-.02),.018,.010); a=max(a,trait(q,vec2(-.12,-.10),vec2(.36,-.10),.014,.006));
  a=max(a,trait(q,vec2(-.10,0.),vec2(-.13,.36),.016,.010)); a=max(a,trait(q,vec2(.0,0.),vec2(.02,.50),.016,.010)); a=max(a,trait(q,vec2(.10,0.),vec2(.15,.32),.016,.010));
  a=max(a,trait(q,vec2(.02,.42),vec2(.025,.56),.036,.030)); a=max(a,trait(q,vec2(-.13,.30),vec2(-.135,.42),.032,.026)); pose(c,g,a); return; }
}
bool releve(int s){ return s==COLLINE||s==MONTAGNE||s==SOMMET; }
// les hauteurs : des poncifs deux fois plus grands. Une croupe herbue ; un pic, son arete, sa neige.
void hauteurs(inout vec3 c, vec2 q, int s, vec3 h, int etat){
 bool pale=etat==1; vec3 P=pale?PAPIER_VU:E.papier, K=pale?mix(P,PALE,.55):mix(E.noir,aplat(s),.10); vec3 sol0=pale?mix(P,PALE,.05):aplat(s);
 if(s==COLLINE){ if(h.z>.86) return; float H=.30+.16*h.x, B=.60+.22*h.y; vec2 v=q+vec2((h.y-.5)*.25,0.); float d=(length(v/vec2(B,H))-1.)*H; if(v.y<-.03) return;
  float haut=smoothstep(-.03,.10,v.y); pose(c,mix(sol0,P,pale?.0:.10+.12*smoothstep(.1,-.5,v.x)),plein(d)*haut);
  float w=.005+.010*smoothstep(-.7,.4,v.x/B)*smoothstep(1.05,.55,v.x/B); pose(c,K,plein(abs(d+w)-w)*smoothstep(.02,.09,v.y));
  float an=atan(v.y/H,v.x/B); float pr=-d; float lon=(.15+.05*sin(an*23.+h.x*5.))*smoothstep(1.75,.9,an); float ep=.30*(1.-pr/max(lon,.01)); pose(c,K,step(0.,pr)*step(pr,lon)*smoothstep(ep+.05,ep-.05,abs(fract(an*6.5+v.x*1.5)-.5))*step(.02,ep)*smoothstep(.02,.09,v.y)); return; }
 if(h.z>.90) return; float H=(s==SOMMET?1.12:.80)+.34*h.x, B=.58+.16*h.y; vec2 v=q; vec2 S=vec2((h.y-.5)*.24,H); float y=clamp(v.y/H,0.,1.);
 float zg=.030*sin(v.y*13.+h.x*7.)+.018*sin(v.y*31.+h.z*9.); float g=mix(-B,S.x,pow(y,.86))+zg, dr=mix(B,S.x,pow(y,.92))+zg*.7; float f=max(max(g-v.x,v.x-dr)*.78,v.y-H); if(v.y<-.02) return;
 float arete=S.x+(1.-y)*(.10+.16*h.z)+.055*sin(v.y*11.+h.z*6.)*(1.-y*.5)+.03*sin(v.y*27.); float cote=v.x-arete;
 float bas=smoothstep(-gAA,gAA,v.y-.045-.028*sin(v.x*19.+h.x*6.)-.012*sin(v.x*47.)); pose(c,K,plein(f-.020)*bas); vec3 clair=pale?P:mix(aplat(MONTAGNE),P,.46); pose(c,clair,plein(f)*bas);
 float neigeH=H*(s==SOMMET?.40:.70)+.05*sin(v.x*22.+h.x*9.); bool neige=v.y>neigeH;
 if(cote>0.){ float u=(v.y+cote*1.25)*8.5+h.x*4.; float ep=.47-cote*.85; pose(c,pale?mix(P,PALE,.14):(neige?mix(P,aplat(MONTAGNE),.45):aplat(MONTAGNE)),plein(f)*bas); pose(c,K,plein(f)*bas*smoothstep(ep+.07,ep-.07,abs(fract(u)-.5))*step(.02,ep)*(pale?.75:1.)); }
 else if(!neige){ float u=(v.y-cote*1.5)*6.0+h.y*5.; float ep=.20-abs(cote+.03)*.75; pose(c,K,plein(f)*bas*smoothstep(ep+.06,ep-.06,abs(fract(u)-.5))*step(.01,ep)*(pale?.6:.85)); }
 else pose(c,P,plein(f));
 pose(c,K,plein(abs(cote)-.012*(1.2-y))*plein(f)*bas);
}
// --- L'ECHELLE : tout motif vit a deux echelles a la fois, et passe de l'une a l'autre sans saut.
// S : la taille d'un poncif a l'ecran (presque constante). qa et qb : la sphere a deux echelles voisines ; gF : le melange.
vec3 qa,qb; float gF=0.,gN=1.,S=60.;
float bz(float f, float o){ float x=mix(br(qa*f+o),br(qb*f+o),gF); return clamp((x-.5)/gN+.5,0.,1.); }
float bz(vec3 f, float o){ float x=mix(br(qa*f+o),br(qb*f+o),gF); return clamp((x-.5)/gN+.5,0.,1.); }
// des raies : quand la vue s'eloigne, une raie sur deux s'amincit et s'en va ; les autres ne bougent pas. Rend la distance (unites de x) ; id : la raie ; g : son epaisseur
float raies(float x, float pas, out float id, out float g){ float k=floor(log2(pas)), st=exp2(k), e=pas/st-1., u=x/st, n=floor(u+.5); id=n*st; g=mod(abs(n),2.)<.5?1.:1.-smoothstep(.25,.95,e); return abs(u-n)*st; }
// LA GRILLE EMBOITEE : une case de niveau k contient 4 cases de niveau k-1. Chaque case choisit UNE de ses 4 filles :
// le poncif d'une case est celui de sa fille choisie, jusqu'au niveau le plus fin. En s'approchant, un arbre reste donc a sa place, et trois autres poussent entre eux.
const int KB=5, KF=-2, GB=16411;
uint hh(ivec3 p){ uvec3 v=uvec3(p+ivec3(9001,7001,31))*uvec3(0x9E3779B1u,0x85EBCA77u,0xC2B2AE3Du); uint x=(v.x+v.y)^v.z; x^=x>>15; x*=0x2C1B3C6Du; x^=x>>12; x*=0x297A2D39u; x^=x>>15; return x; }
vec3 alea(int i, int j, int k){ return hash3(vec3(float(i)+.5,float(j)+.5,float(k)*7.+.5)); }
ivec2 fille(vec3 h, int i, int j){ return ivec2(h.x<.76?int(h.x*2.63):1-(i&1), h.y<.64?int(h.y*3.12):1-(j&1)); }
int tour(int i, int k){ float lc=(float(i>>(KB-k))+.5)*32.*CASE; return (4*max(1,int(floor(2.*PI*max(cos(lc),.02)/(128.*CASE)+.5))))<<(KB-k); }
// la case (i,j) du niveau k : ou est son poncif, qui est-il, et a-t-il fini de pousser (0..1)
float germe(int i, int j, int k, int n, float ratio, int gr, out vec3 w, out vec3 h){
 j=((j%n)+n)%n; float g=1.; if(k<KB){ int I=i>>1, J=j>>1; ivec2 b=ivec2(i&1,j&1); vec3 a=alea(I,J,k+1+gr); if(b!=fille(a,I,J)){ float t=.62+.24*fract(a.z+.37*float(b.x)+.61*float(b.y)); g=smoothstep(t,t+.13,ratio); if(g<.06) return 0.; } }
 for(int d=k;d>KF;d--){ ivec2 c=fille(alea(i,j,d+gr),i,j); i=2*i+c.x; j=2*j+c.y; }
 float la=(float(i)+.5)*CASE*exp2(float(KF)), lo=(float(j)+.5)/float(n<<(k-KF))*2.*PI-PI, cl=cos(la); w=vec3(cl*sin(lo),sin(la),cl*cos(lo)); h=alea(i,j,gr-9); return g; }
// --- LA PLANCHE : ce qui n'est pas encore grave. Sombre et calme ; de loin en loin, une grande bete au trait clair.
vec3 planche(vec3 m){
 vec3 w=m/CASE, c, clair; float la=asin(clamp(m.y,-1.,1.)), lo=atan(m.x,m.z);
 if(epoque==0){ c=vec3(.118,.126,.160); float e=br(w*.055)+.22*br(w*.21+9.), f=fwidth(e)+1e-5; c=mix(c,vec3(.126,.135,.171),smoothstep(-f,f,e-.66)); c*=.93+.14*br(w*2.3+3.); clair=vec3(.560,.575,.600); }
 else if(epoque==2){ vec2 dd=gl_FragCoord.xy/taille; float re=smoothstep(.2,1.,.5+.5*sin((dd.x*1.25-dd.y*.8)*4.2+2.6)); c=mix(vec3(.225,.170,.115),vec3(.330,.240,.150),re*.55); float id,g,d=raies(la/CASE,1.1*S/casePx,id,g)*casePx; c=mix(c,c*.80,smoothstep(1.6,.6,d/max(g,.05))*g*.55); c=mix(c,vec3(.150,.215,.180),smoothstep(.62,.72,br(w*.09+4.)+.18*br(w*.8))*.40); clair=vec3(.800,.590,.330); }
 else { vec3 a=normalize(vec3(.35,.80,.28)); float h=dot(w,a); vec3 r=w-a*h; float c0=length(r)*.20+1.7*br(w*.060)+.10*br(w*.40), n=floor(c0), f=fract(c0), fw=fwidth(c0);
  c=mix(vec3(.168,.118,.098),vec3(.180,.127,.105),hash1(vec3(n,2.,5.))); c=mix(c,vec3(.128,.088,.076),smoothstep(.955-fw,.955+fw,f)*step(.45,hash1(vec3(n,8.,1.)))); clair=vec3(.700,.510,.350); }
 // les betes : une par grande case de 27, jamais coupee, posee pour toujours a sa place
 float dl=27.*CASE; float oa=3.*CASE, ob=15.*CASE; int i=int(floor((la+oa)/dl)); float lc=(float(i)+.5)*dl; int n=max(1,int(floor(2.*PI*max(cos(lc),.05)/dl+.5))); int j=int(floor((lo+ob+PI)/(2.*PI)*float(n))); uint r=hh(ivec3(i,j,GB)); vec3 h=vec3(float(r&1023u),float((r>>10)&1023u),float((r>>20)&1023u))/1023.;
 if(h.z<.36&&abs(lc)<1.25){ float ce=lc-oa+(h.x-.5)*12.*CASE, co=(float(j)+.5)/float(n)*2.*PI-PI-ob+(h.y-.5)*10.*CASE/cos(lc); vec3 C=vec3(cos(ce)*sin(co),sin(ce),cos(ce)*cos(co)), Ex=vec3(cos(co),0.,-sin(co)), Ny=cross(C,Ex); float gr=(epoque==2?10.:11.+2.5*h.x)*CASE;
  vec2 v=vec2(dot(m-C,Ex),dot(m-C,Ny))/gr; float ti=(h.y-.5)*.22; v=mat2(cos(ti),sin(ti),-sin(ti),cos(ti))*v; if(h.x>.5) v.x=-v.x; vec2 uv=vec2(v.x*100.+50.,35.-v.y*100.); uv=(uv+vec2(10.,25.))/120.;
  if(uv.x>.01&&uv.x<.99&&uv.y>.01&&uv.y<.99){ int b=epoque==0?0:epoque==2?3:((r>>30)&1u)==0u?1:2; vec4 t=texture(tBetes,vec2((uv.x+float(b))/4.,uv.y)); float u=gr/100./CASE*casePx; // pixels par unite de la boite
   float vie=br(w*1.1); float e1=(1.5+2.2*vie)*min(1.,u*.35+.25), e2=(.8+1.3*vie)*min(1.,u*.35+.25); float a=smoothstep(e1+.9,e1-.9,abs(t.r)*u)*smoothstep(.04,.16,vie), b2=smoothstep(e2+.9,e2-.9,t.g*u)*.75; c=mix(c,epoque==1?vec3(.198,.142,.117):mix(c,clair,.06),epoque==2?0.:smoothstep(1.,-1.,t.b*u)*.9); c=mix(c,clair,max(a,b2)*(epoque==0?.52:.40)); } }
 return c;
}
vec3 palier(vec3 c, float h, vec3 pap){ float w=fwidth(h)+1e-5; float t=smoothstep(-w,w,h-.42)*.5+smoothstep(-w,w,h-.60)*.5; vec3 ombre=E.papier.b>.9?mix(c,vec3(.700,.790,.870),.42):mix(c,c*c,.24); return mix(ombre,mix(c,pap,.26),t); }
float fibre(vec3 q){ return br(vec3((q.x+q.z)*.42,q.y*13.+.8*br(q*.6),q.z*.42)); }
vec3 style(ivec2 p){
 int s0=sol(p); vec2 P2=vec2(p)+.5; S=60.*pow(casePx/60.,.28); float lv=log2(S/casePx), k0=floor(lv), cs=S; gF=fract(lv); gN=sqrt(gF*gF+(1.-gF)*(1.-gF)); gAA=1.1/S;
 if(s0==255){ // le ciel : l'indigo passe a la main, des etoiles taillees d'un coup de gouge
  encres(tirage>=0?tirage:0); vec2 g=P2/86.; vec2 i=floor(g); vec3 h=hash3(vec3(i,3.)); vec2 q=(g-i-.2-.6*h.xy)*86.; float r=2.5+8.5*h.z*h.z; float e=max(plein((abs(q.x)*2.6+abs(q.y)-r)*.02),plein((abs(q.y)*2.6+abs(q.x)-r*.8)*.02));
  vec3 c=mix(vec3(.105,.125,.215),vec3(.050,.055,.110),smoothstep(0.,1.,P2.y/taille.y)); return mix(c,vec3(.93,.88,.74),h.z>.35?e:0.); }
 vec3 m=monde(p), w0=m/CASE; int sa=tirage>=0?tirage:saison(p); encres(sa); qa=w0/exp2(k0); qb=qa*.5;
 float gros=bz(.9,0.); float grain=epoque==2?.5:epoque==0?.10+.80*bz(vec3(7.,7.5,7.),0.)*(.55+.75*bz(.8,0.)):clamp((mix(fibre(qa),fibre(qb),gF)-.5)/gN+.5,0.,1.);
 int b0=brume(p); float dB=dBrume(p), dV=dVue(p); vec4 mi=mien(p);
 // le bord du tirage : la gouge a laisse des dents
 float dent=(bz(1.7,0.)-.5)*9.+(bz(5.,0.)-.5)*5.;
 vec3 c; float lat=asin(clamp(m.y,-1.,1.)), lon=atan(m.x,m.z);
 int K=clamp(int(floor(lv+.31)),KF,KB); float cpx=exp2(float(K))*casePx, ratio=cpx/S; int i0=int(floor(lat/(CASE*exp2(float(K)))));
 if(dB<dent*.5){ // LA PLANCHE
  c=planche(m); float d=-dB+dent*.5; vec3 taille0=epoque==0?vec3(.52,.53,.55):epoque==2?vec3(.86,.68,.40):vec3(.800,.630,.455);
  c=mix(c,taille0,1.-smoothstep(7.,8.4,d+5.*gros));
  if(d<S*1.25){ int R=int(ceil(1./ratio)); for(int r=R;r>=-R;r--){ int i=i0+r, n=tour(i,K), j0=int(floor((lon+PI)/(2.*PI)*float(n))); for(int k=-R;k<=R;k++){ vec3 w,h; float g=germe(i,j0+k,K,n,ratio,200,w,h); if(g<=0.) continue; vec2 e=ecran(w).xy; ivec2 ip=ivec2(e); float de=-dBrume(ip); g*=smoothstep(S*.06,S*.20,de)*smoothstep(S*.72,S*.50,de); if(g<.05||ip.x<8||ip.y<8||ip.x>int(taille.x)-9||ip.y>int(taille.y)-9) continue;
    vec2 q=vec2(dBrume(ip+ivec2(6,0))-dBrume(ip-ivec2(6,0)),dBrume(ip+ivec2(0,6))-dBrume(ip-ivec2(0,6))); q/=length(q)+1e-4; vec2 v=P2-e; float a=dot(v,q)/S, b=dot(v,vec2(-q.y,q.x))/S; float lo2=(.20+.22*h.z)*g; float t=clamp((a+lo2)/(2.*lo2),0.,1.); float la2=(.030+.050*h.y)*g*sin(PI*pow(t,.6))*step(abs(a),lo2);
    c=mix(c,taille0,smoothstep(la2+.012,la2-.012,abs(b))*step(.002,la2)); } } }
  c=mix(c,vec3(.07,.055,.06),1.-smoothstep(2.0,3.2,d));
 } else {
  bool vu=dV>dent*.7; ivec2 pc=p+ivec2(2,-2), pe=p+ivec2(-2,1);
  // --- les aplats, chacun avec son leger decalage
  int s=sol(pc); vec3 pap=vu?E.papier:PAPIER_VU; 
  float dc=dCote(p), dce=dCote(pe); float dt=dSol(pc);
  vec3 kp=mix(pap,PALE,.42);
  if(vu){
   c=(s==EAU)?pap:aplat(s); c=mix(c,pap,(1.-smoothstep(1.0,2.4,dt+1.6*(gros-.5)))*(s==EAU?0.:.9));
   c=palier(c,mi.g*.55+.62*br(w0*.10)+.10*br(w0*.34),pap); c=mix(c,mix(c,pap,.30),smoothstep(.66,.80,grain)*.55); c=mix(c,c*c*.9,smoothstep(.30,.16,grain)*(epoque==0?.0:.22));
   if(epoque==2&&s!=EAU){ float id,g,re=raies(dot(w0,normalize(vec3(.3,1.,.2))),S/casePx/6.,id,g)*casePx/S*7.; float ton=smoothstep(.62,.36,br(w0*.16)*.8+.2*gros)*g; c=mix(c,mix(c,E.noir,.42),smoothstep(.06+.16*ton,.02+.12*ton,re)*g*(.25+.55*ton)); }
  } else { c=pap; float tr=0.;
   if(s==VALLEE) tr=.62; else if(s==MARAIS) tr=.80; else if(s==FORET) tr=.75; else if(s==JUNGLE) tr=1.; c=mix(pap,s==MARAIS?vec3(.770,.800,.770):vec3(.800,.800,.700),tr*(.85+.3*step(.55,grain)));
   c=mix(c,kp,(1.-smoothstep(.8,2.2,dSol(p)))*.75*step(.32,bz(2.3,0.))); }
  // --- l'eau : le degrade a la main, puis des tailles qui suivent le rivage
  if(dce<0.){ float d=-dce; vec3 w; if(vu){ w=mix(mix(E.ecume,E.eau,.55),E.eau,smoothstep(0.,46.,d)); w=mix(w,E.large,smoothstep(60.,185.,d)); w=mix(w,mix(w,pap,.35),smoothstep(.62,.80,grain)*.35); }
   else w=mix(MERPALE,MERPALE*.93,smoothstep(20.,150.,d));
   float k=sqrt(max(d,0.))*(epoque==2?1.75:epoque==0?.72:1.02)+.55*(bz(.8,0.)-.5); float n=floor(k); float fr=abs(fract(k)-.5); float lar=(epoque==0?.21:.17)*(1.-smoothstep(4.,epoque==2?22.:13.,k))+.03; float li=smoothstep(lar+.05,lar-.05,fr)*step(1.,n)*smoothstep(.30,.42,bz(.7,n*7.3)+.35*(1.-smoothstep(2.,8.,k)))*(1.-smoothstep(epoque==2?19.:11.,epoque==2?23.:13.,k));
   c=mix(w,vu?mix(E.ecume,pap,.3):PAPIER_VU,li*(vu?.95:.8)); }
  // --- le relief : des coups de gouge le long des pentes, a l'ombre seulement. Rares et pales : ce ne sont pas des labours.
  if(dc>0.&&s!=FORET&&s!=JUNGLE){ ivec2 e=ivec2(12,0); vec2 g=vec2(mien(p+e.xy).g-mien(p-e.xy).g, mien(p+e.yx).g-mien(p-e.yx).g)/24.; float gl=length(g)+1e-6; bool plat=!releve(sol(p)); float id,gr; float dl=raies(mi.g+.0022*(bz(1.3,0.)-.5),(plat?.046:.022)*pow(S/casePx,.6),id,gr)/gl;
   float om=dot(-g/gl,normalize(vec2(.75,.66))); float coupe=smoothstep(plat?.56:.42,plat?.70:.54,bz(plat?.42:.30,id*163.)); float ep=(1.1+min(2.6,gl*S*36.))*smoothstep(.0,.8,om)*coupe*smoothstep(plat?5.:2.,plat?20.:14.,gl*S*900.)*gr;
   float a=ep<=.25?0.:smoothstep(ep+.8,ep-.8,dl); c=mix(c,vu?mix(aplat(sol(p)),E.noir,plat?.20:.32):mix(pap,PALE,.18),a*(plat?.50:.8)); }
  if(sol(p)==VALLEE && mi.r>9. && mi.a<54.){ float u=mi.r/11.; float n=floor(u); float li=smoothstep(.17-.02*n,.05,abs(fract(u)-.5))*smoothstep(.50,.58,bz(.75,n*5.7)); c=mix(c,vu?mix(E.vallee,E.noir,.40):mix(pap,PALE,.24),li*.85); }
  // --- le pays de quelqu'un : la couleur du peuple, passee au chiffon depuis la frontiere
  int z=zone(p); if(z>=0){ vec3 zc=zoneCouleur(z); if(!vu) zc=mix(zc,PAPIER_VU,.30); float d=dZone(p); float a=exp(-d/36.); c=mix(c,zc,(vu?.035:.12)+(vu?.26:.26)*a);
 }
  // --- les champs
  float ch=champ(p); if(ch>.30&&vu&&dc>0.){ float id,g,u=raies(dot(w0,normalize(vec3(.8,.5,.3))),S/casePx/4.,id,g)*casePx; float si=smoothstep(3.4*g+.8,3.4*g-.8,u); c=mix(mix(E.savane,pap,.25),mix(E.vallee,E.noir,.45),si); }
  // --- les tailles : un arbre garde sa place et sa taille a l'ecran ; quand on s'approche, d'autres poussent entre eux
  // combien de pixels fait une case ici, vers l'est et vers le nord : on ne regarde que les cases dont le poncif peut toucher ce pixel
  vec3 o0=ecran(m), Es=vec3(cos(lon),0.,-sin(lon)); float fx=length(ecran(m+Es*.002).xy-o0.xy)/(.002/CASE*casePx), fy=length(ecran(m+cross(m,Es)*.002).xy-o0.xy)/(.002/CASE*casePx); fx=clamp(fx*1.04,.25,1.1); fy=clamp(fy*1.04,.25,1.1);
  float v0=lat/(CASE*exp2(float(K)))-float(i0), hy=ratio*fy; int RY=min(5,int(ceil(1.55/hy))), RN=int(ceil(.16/hy)); for(int r=RN;r>=-RY;r--){ if((v0-float(r)-1.)*hy>1.55||(v0-float(r))*hy<-.16) continue; int i=i0+r, n=tour(i,K); float uu=(lon+PI)/(2.*PI)*float(n), u0=fract(uu), hx=cos(lat)*2.*PI/float(n)/CASE*casePx/S*fx; int j0=int(floor(uu)), RX=min(3,int(ceil(.86/hx))); for(int k=-RX;k<=RX;k++){ if(max(float(k)-u0,u0-float(k)-1.)*hx>.86) continue; vec3 w,h; float gp=germe(i,j0+k,K,n,ratio,0,w,h); if(gp<=0.) continue;
    vec3 e=ecran(w); vec2 t=(P2-e.xy)*vec2(1.,-1.)/S; if(abs(t.x)>.86*gp||t.y<-.16||t.y>1.55*gp) continue; ivec2 ip=ivec2(e.xy); ivec4 g=texelFetch(tSols,lim(ip),0); if(g.b==0||g.r==EAU||g.r==255||g.r==COTE||releve(g.r)) continue;
    vec4 mm=mien(ip); gp*=smoothstep(S*.10,S*.16,mm.r)*(1.-mm.b)*smoothstep(4.,16.,dBrume(ip))*smoothstep(.35,.15,champ(ip)); if(gp<.08) continue; t/=gp; gAA=1.1/(S*gp); vec3 h2=vec3(h.x,h.y,h.z); bool bois=g.r==FORET||g.r==JUNGLE; if(!bois&&t.y>(h.z>.78?1.3:.62)) continue; float tas=br(w/CASE*.21+3.); if(!bois) h2.z=h2.z<.7?h2.z+max(0.,.62-tas)*1.5*step(tas,.62)*step(h2.z+max(0.,.62-tas)*1.5,.80)+(h2.z+max(0.,.62-tas)*1.5>.80?.10:0.):h2.z-step(tas,.50)*.25*step(.80,h2.z); poncif(c,t,g.r,h2,dVue(ip)>4.?2:1,0.,vec2(0.)); } }
  // --- les hauteurs, sur une grille plus lache (seulement pres d'elles)
  if(releve(s0)||releve(sol(p+ivec2(0,int(S*1.1))))||releve(sol(p+ivec2(0,int(S*2.2))))||releve(sol(p+ivec2(int(S),int(S*.5))))||releve(sol(p+ivec2(-int(S),int(S*.5))))){ float cs2=S*2.05, c1=S*1.55; int K2=clamp(int(floor(log2(c1/casePx)+.31)),KF,KB); float r2=exp2(float(K2))*casePx/c1; int i1=int(floor(lat/(CASE*exp2(float(K2))))); float v1=lat/(CASE*exp2(float(K2)))-float(i1), hy2=r2*c1/cs2*fy; int Y2=min(6,int(ceil(1.5/hy2)));
   for(int r=1;r>=-Y2;r--){ if((v1-float(r)-1.)*hy2>1.5||(v1-float(r))*hy2<-.05) continue; int i=i1+r, n=tour(i,K2); float uu=(lon+PI)/(2.*PI)*float(n), u0=fract(uu), hx=cos(lat)*2.*PI/float(n)/CASE*casePx/cs2*fx; int j0=int(floor(uu)), X2=min(4,int(ceil(.86/hx))); for(int k=-X2;k<=X2;k++){ if(max(float(k)-u0,u0-float(k)-1.)*hx>.86) continue; vec3 w,h; float gp=germe(i,j0+k,K2,n,r2,50,w,h); if(gp<=0.) continue; vec3 e=ecran(w);
     vec2 t=(P2-e.xy)*vec2(1.,-1.)/cs2; if(abs(t.x)>.86*gp||t.y<-.05||t.y>1.5*gp) continue; ivec2 ip=ivec2(e.xy); ivec4 g=texelFetch(tSols,lim(ip),0); if(g.b==0||!releve(g.r)) continue; vec4 mm=mien(ip); gp*=smoothstep(cs2*.07,cs2*.12,mm.r)*(1.-mm.b)*smoothstep(4.,16.,dBrume(ip)); if(gp<.08) continue; t/=gp; gAA=1.1/(cs2*gp);
     hauteurs(c,t,g.r,h,dVue(ip)>4.?2:1); } } }
  gAA=1.1/S;
  // --- la riviere : cernee d'encre, un filet de papier au milieu des grandes
  float dr=mi.r+1.4*(bz(2.2,0.)-.5); if(dr<4.5&&dc>-3.){ vec3 w=vu?E.eau:mix(pap,PALE,.30); c=mix(c,vu?E.noir:mix(pap,PALE,.62),smoothstep(3.6,2.4,dr)); c=mix(c,w,smoothstep(.6,-.6,dr)); float de=mi.a-mi.r; float fil=smoothstep(1.5,.6,abs(mi.a-de*.36))*smoothstep(5.,7.,de)*smoothstep(.46,.56,bz(.9,4.)); c=mix(c,vu?mix(E.ecume,E.eau,.15):pap,fil*.8); }
  // --- le rivage : le trait le plus gras
  float er=2.6+1.8*gros; c=mix(c,vu?E.noir:mix(pap,PALE,.66),smoothstep(er+.8,er-.8,abs(dc-1.)));
  // --- la limite de ce qu'on voit : la couleur s'arrete net
  float dv=abs(dV-dent*.7); if(vu) c=mix(c,pap,(1.-smoothstep(2.5,4.,dv))); 
 }
 // l'horizon : le degrade a la main (bokashi), plus lourd du cote de l'ombre
 float zz=(zProf(p)-1./cam.w)/(1.-1./cam.w); vec2 dir=normalize(P2-cam.xy+.01); float cotes=.5+.5*dot(dir,vec2(.62,.78))*smoothstep(1.,.55,zz); float hz=exp(-max(zz,0.)*mix(9.,2.6,cotes)); c=mix(c,vec3(.070,.080,.165),clamp(hz*(.55+.4*cotes),0.,.93));
 return c;
}
