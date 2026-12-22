// ESTAMPE : la planche (pierre, bois, bronze), l'epreuve du trait, le tirage en couleurs.
uniform vec4 cam, rot; uniform sampler2D tMien; uniform int epoque, tirage; uniform float veilleur;
const vec3 PALE=vec3(.165,.300,.520); const vec3 MERPALE=vec3(.735,.800,.815); const vec3 PAPIER_VU=vec3(.905,.860,.750);
float gAA=.02;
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
 vec2 v=q-o; float ang=atan(v.y,v.x); float n=(bruit(vec3(cos(ang),sin(ang),0.)*2.1+h*19.)-.5);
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
// --- LA PLANCHE : ce qui n'est pas encore grave. La pierre, le bois, le bronze selon l'age.
vec3 planche(vec3 m, float L, ivec2 p, float px){
 vec3 q=m/(CASE*L);
 if(epoque==0){ // l'ardoise : des feuillets poses l'un sur l'autre, et des rayures au silex
  vec3 x=q*.155+.22*(vec3(bruit(q*.31),bruit(q*.31+5.),bruit(q*.31+11.))-.5); vec3 i=floor(x),f=fract(x),id=vec3(0.),ce=vec3(0.); float d1=9.,d2=9.;
  for(int u=-1;u<=1;u++)for(int v=-1;v<=1;v++)for(int t=-1;t<=1;t++){ vec3 g=vec3(t,v,u),o=hash3(i+g)*.9+.05; vec3 r=g+o-f; float d=dot(r,r); if(d<d1){ d2=d1; d1=d; id=i+g; ce=r; } else if(d<d2) d2=d; }
  float e=sqrt(d2)-sqrt(d1); vec3 h=hash3(id+3.); vec3 c=h.x<.4?vec3(.178,.188,.228):h.x<.75?vec3(.200,.211,.252):vec3(.224,.235,.275);
  vec3 coup=ce+(h-.5)*1.5; float on=length(coup)*9.; float w=fwidth(on); float ep=.16*smoothstep(.55,.10,e+.34*bruit(q*.8+h*7.))*smoothstep(.02,.10,e); c=mix(c,vec3(.138,.146,.185),smoothstep(ep+w*.7,ep-w*.7,abs(fract(on)-.5)));
  float lum=.10*smoothstep(.70,.95,h.y)*smoothstep(.55,.66,bruit(q*.4+h*3.)); c=mix(c,vec3(.310,.320,.360),smoothstep(lum+w*.6,lum-w*.6,abs(fract(on+.5)-.5))*step(.01,lum));
  float we=fwidth(e); c=mix(c,vec3(.085,.088,.120),smoothstep(.014+we,.014-we,e));
  return c; }
 if(epoque==2){ // le bronze : un disque tourne, des frises (spirales, dents de loup), le vert-de-gris au fond des tailles
  float la=asin(clamp(m.y,-1.,1.)), dl=L*CASE, v=la/(dl*3.6); float n=floor(v), f=fract(v); int ty=int(mod(n,4.)); float cl=max(cos((n+.5)*dl*3.6),.05); float tour=max(4.,floor(2.*PI*cl/(dl*3.6))); float u=atan(m.x,m.z)/(2.*PI)*tour;
  vec2 dd=vec2(p)/taille; float refl=.5+.5*sin((dd.x*1.25+dd.y*.8)*6.2+1.3); refl=smoothstep(.35,1.,refl);
  vec3 c=mix(vec3(.560,.365,.200),vec3(.800,.575,.330),refl*.75+.12*bruit(vec3(la/dl*9.,3.,u*.05))); float px3=1./(3.6*px); 
  float fin=abs(fract(la/dl*3.)-.5); c=mix(c,c*.86,smoothstep(.12,.04,fin)*.7);
  float g=0.,b2=0.; float bord=min(f,1.-f); g=smoothstep(.030+px3,.030-px3,abs(bord-.045)); b2=smoothstep(.014+px3,.014-px3,abs(bord-.110));
  if(ty==1||ty==3){ float U=fract(u)-.5, V=f-.5; if(ty==1){ float r=length(vec2(U,V)), an=atan(V,U*(mod(floor(u),2.)*2.-1.)); float sp=abs(fract(r*11.-an/(2.*PI))-.5)/11.; g=max(g,smoothstep(.020+px3,.020-px3,sp)*step(r,.335)); }
   else { float h=1.-abs(fract(u*2.)-.5)*2.; float dt=(V+.36)-h*.62; float dedans=smoothstep(px3,-px3,dt)*step(-.36,V); g=max(g,smoothstep(.016+px3,.016-px3,abs(dt)*.6)*step(-.36,V)); g=max(g,dedans*smoothstep(.10,.03,abs(fract((u*2.+V*1.6)*4.)-.5)*.5)*.8); } }
  g=max(g,b2*.8); c=mix(c,vec3(.255,.330,.270),g*.78);
 return c; }
 // le bois : les cernes d'une boule tournee ; des aplats et des traits, aucun flou
 vec3 a=normalize(vec3(.35,.80,.28)); float h=dot(q,a); vec3 r=q-a*h; float kn=bruit(q*.075+7.); float noeud=smoothstep(.70,.95,kn);
  float c0=length(r)*.22+2.1*bruit(q*.085)+.16*bruit(q*.45)+noeud*2.6; float n=floor(c0), f=fract(c0), w=fwidth(c0);
 vec3 c=mix(vec3(.465,.300,.212),vec3(.500,.325,.230),hash1(vec3(n,2.,5.)));
 float ep=.07+.10*hash1(vec3(n,8.,1.)); c=mix(c,vec3(.330,.200,.145),smoothstep(1.-ep-w,1.-ep+w,f));                 // le bois d'ete : un trait gras
 float f3=c0*5.; float w3=fwidth(f3); float fil=.30*(smoothstep(.40,.75,bruit(q*vec3(.30)+floor(f3+.5)*3.3)))-.02; c=mix(c,vec3(.385,.240,.170),smoothstep(fil+w3,fil-w3,abs(fract(f3+.5)-.5))*(1.-smoothstep(.7,.8,f)));
 return c;
}
vec3 palier(vec3 c, float h, vec3 pap){ float w=fwidth(h)+1e-5; float t=smoothstep(-w,w,h-.42)*.5+smoothstep(-w,w,h-.60)*.5; vec3 ombre=E.papier.b>.9?mix(c,vec3(.700,.790,.870),.42):mix(c,c*c,.24); return mix(ombre,mix(c,pap,.26),t); }
vec3 style(ivec2 p){
 int s0=sol(p); vec2 P2=vec2(p)+.5;
 float L=exp2(round(log2(58./casePx))), cs=L*casePx*(casePx<20.?.82:1.); gAA=1.1/cs;
 if(s0==255){ // le ciel : l'indigo passe a la main, des etoiles taillees d'un coup de gouge
  encres(tirage>=0?tirage:0); vec2 g=P2/86.; vec2 i=floor(g); vec3 h=hash3(vec3(i,3.)); vec2 q=(g-i-.2-.6*h.xy)*86.; float r=2.5+8.5*h.z*h.z; float e=max(plein((abs(q.x)*2.6+abs(q.y)-r)*.02),plein((abs(q.y)*2.6+abs(q.x)-r*.8)*.02));
  vec2 cc=vec2(cam.x,cam.y); vec3 c=mix(vec3(.105,.125,.215),vec3(.050,.055,.110),smoothstep(0.,1.,P2.y/taille.y)); return mix(c,vec3(.93,.88,.74),h.z>.35?e:0.); }
 vec3 m=monde(p); int sa=tirage>=0?tirage:saison(p); encres(sa);
 vec3 q=m/(CASE*L); float grain=bruit(vec3((q.x+q.z)*.42,q.y*13.+.8*bruit(q*.6),q.z*.42)); float gros=bruit(q*.9); if(epoque==0) grain=.10+.80*bruit(q*vec3(7.,7.5,7.))*(.55+.75*bruit(q*.8)); else if(epoque==2) grain=.5;
 int b0=brume(p); float dB=dBrume(p), dV=dVue(p); vec4 mi=mien(p);
 // le bord du tirage : la gouge a laisse des dents
 float dent=(bruit(q*1.7)-.5)*9.+(bruit(q*5.)-.5)*5.;
 vec3 c; float lat=asin(clamp(m.y,-1.,1.)), lon=atan(m.x,m.z), dl=L*CASE; float i0=floor(lat/dl);
 if(dB<dent*.5){ // LA PLANCHE
  c=planche(m,L,p,cs); float d=-dB+dent*.5;
  c=mix(c,epoque==0?vec3(.62,.60,.58):epoque==2?vec3(.95,.80,.52):vec3(.850,.690,.510),1.-smoothstep(7.,8.4,d+5.*gros));
  if(d<cs*1.25) for(int r=1;r>=-1;r--){ float i=i0+float(r), lc=(i+.5)*dl, cl=max(cos(lc),.02), n=max(1.,floor(2.*PI*cl/dl)), w=2.*PI/n, imp=mod(i,2.)*.5; float j0=floor(lon/w-imp);
   for(int k=-1;k<=1;k++){ float j=j0+float(k); vec3 h=hash3(vec3(i+.5,mod(j+n,n)+.5,17.)); float lo=(j+.5+imp+(h.x-.5)*.62)*w, la=lc+(h.y-.5)*.62*dl; float cla=cos(la); vec2 e=ecran(vec3(cla*sin(lo),sin(la),cla*cos(lo))).xy; ivec2 ip=ivec2(e); float de=-dBrume(ip); if(de<cs*.12||de>cs*.62||ip.x<8||ip.y<8||ip.x>int(taille.x)-9||ip.y>int(taille.y)-9) continue;
    vec2 g=vec2(dBrume(ip+ivec2(6,0))-dBrume(ip-ivec2(6,0)),dBrume(ip+ivec2(0,6))-dBrume(ip-ivec2(0,6))); g/=length(g)+1e-4; vec2 v=P2-e; float a=dot(v,g)/cs, b=dot(v,vec2(-g.y,g.x))/cs; float lo2=.20+.22*h.z; float t=clamp((a+lo2)/(2.*lo2),0.,1.); float la2=(.030+.050*h.y)*sin(PI*pow(t,.6))*step(abs(a),lo2);
    c=mix(c,epoque==0?vec3(.52,.53,.55):epoque==2?vec3(.95,.80,.52):vec3(.850,.690,.510),smoothstep(la2+.012,la2-.012,abs(b))*step(.002,la2)); } }
  c=mix(c,vec3(.10,.08,.09),1.-smoothstep(2.0,3.2,d));
 } else {
  bool vu=dV>dent*.7; ivec2 pc=p+ivec2(2,-2), pe=p+ivec2(-2,1);
  // --- les aplats, chacun avec son leger decalage
  int s=sol(pc); vec3 pap=vu?E.papier:PAPIER_VU; 
  float dc=dCote(p), dce=dCote(pe); float dt=dSol(pc);
  vec3 kp=mix(pap,PALE,.42);
  if(vu){
   c=(s==EAU)?pap:aplat(s); c=mix(c,pap,(1.-smoothstep(1.0,2.4,dt+1.6*(gros-.5)))*(s==EAU?0.:.9));
   c=palier(c,mi.g*.55+.62*bruit(q*vec3(.10))+.10*bruit(q*.34),pap); c=mix(c,mix(c,pap,.30),smoothstep(.66,.80,grain)*.55); c=mix(c,c*c*.9,smoothstep(.30,.16,grain)*(epoque==0?.0:.22)); if(epoque==2&&s!=EAU){ float re=abs(fract(dot(m,normalize(vec3(.3,1.,.2)))/(CASE*L)*7.)-.5); float ton=smoothstep(.62,.36,bruit(q*vec3(.16))*.8+.2*gros); c=mix(c,mix(c,E.noir,.42),smoothstep(.06+.16*ton,.02+.12*ton,re)*(.25+.55*ton)); }
  } else { c=pap; float tr=0.; float ly=dot(m,vec3(0,1,0))/(CASE*L);
   if(s==VALLEE) tr=.62; else if(s==MARAIS) tr=.80; else if(s==FORET) tr=.75; else if(s==JUNGLE) tr=1.; c=mix(pap,s==MARAIS?vec3(.770,.800,.770):vec3(.800,.800,.700),tr*(.85+.3*step(.55,grain)));
   c=mix(c,kp,(1.-smoothstep(.8,2.2,dSol(p)))*.75*step(.32,bruit(q*2.3))); }
  // --- l'eau : le degrade a la main, puis des tailles qui suivent le rivage
  if(dce<0.){ float d=-dce; vec3 w; if(vu){ w=mix(mix(E.ecume,E.eau,.55),E.eau,smoothstep(0.,46.,d)); w=mix(w,E.large,smoothstep(60.,185.,d)); w=mix(w,mix(w,pap,.35),smoothstep(.62,.80,grain)*.35); }
   else w=mix(MERPALE,MERPALE*.93,smoothstep(20.,150.,d));
   float k=sqrt(max(d,0.))*(epoque==2?1.75:epoque==0?.72:1.02)+.55*(bruit(q*.8)-.5); float n=floor(k); float fr=abs(fract(k)-.5); float lar=(epoque==0?.21:.17)*(1.-smoothstep(4.,epoque==2?22.:13.,k))+.03; float li=smoothstep(lar+.05,lar-.05,fr)*step(1.,n)*smoothstep(.30,.42,bruit(q*vec3(.7)+n*7.3)+.35*(1.-smoothstep(2.,8.,k)))*(1.-smoothstep(epoque==2?19.:11.,epoque==2?23.:13.,k));
   c=mix(w,vu?mix(E.ecume,pap,.3):PAPIER_VU,li*(vu?.95:.8)); }
  // --- le relief : des coups de gouge le long des pentes, a l'ombre seulement (plus gras quand la pente est raide)
  if(dc>0.&&s!=FORET&&s!=JUNGLE){ ivec2 e=ivec2(12,0); vec2 g=vec2(mien(p+e.xy).g-mien(p-e.xy).g, mien(p+e.yx).g-mien(p-e.yx).g)/24.; float gl=length(g)+1e-6; float dh=.0190*pow(L,.6); float hh=mi.g+.0022*(bruit(q*1.3)-.5); float d=abs(fract(hh/dh)-.5)*dh/gl;
   float om=dot(-g/gl,normalize(vec2(.75,.66))); float n=floor(hh/dh+.5); float coupe=smoothstep(.36,.52,bruit(q*.42+n*3.1)); float ep=(1.3+min(3.4,gl*cs*45.))*smoothstep(-.15,.75,om)*coupe*smoothstep(2.,14.,gl*cs*900.);
   float a=ep<=.25?0.:smoothstep(ep+.8,ep-.8,d); c=mix(c,vu?mix(aplat(sol(p)),E.noir,.34):mix(pap,PALE,.22),a*.85);
   float ep2=(1.2+min(2.,gl*cs*25.))*smoothstep(.1,.8,-om)*coupe; float a2=ep2<=.25?0.:smoothstep(ep2+.8,ep2-.8,d); c=mix(c,vu?mix(aplat(sol(p)),pap,.62):pap,a2*.8); }
  if(sol(p)==VALLEE && mi.r>9. && mi.a<54.){ float u=mi.r/11.; float n=floor(u); float li=smoothstep(.17-.02*n,.05,abs(fract(u)-.5))*smoothstep(.50,.58,bruit(q*.75+n*5.7)); c=mix(c,vu?mix(E.vallee,E.noir,.40):mix(pap,PALE,.24),li*.85); }
  // --- le pays de quelqu'un : la couleur du peuple, passee au chiffon depuis la frontiere
  int z=zone(p); if(z>=0){ vec3 zc=zoneCouleur(z); if(!vu) zc=mix(zc,PAPIER_VU,.30); float d=dZone(p); float a=exp(-d/36.); c=mix(c,zc,(vu?.035:.12)+(vu?.26:.26)*a);
 }
  // --- les champs
  float ch=champ(p); if(ch>.30&&vu&&dc>0.){ float u=dot(m,normalize(vec3(.8,.5,.3)))/(CASE*L)*4.6; float si=smoothstep(.12,.20,abs(fract(u)-.5)); c=mix(mix(E.savane,pap,.25),mix(E.vallee,E.noir,.45),1.-si); }
  // --- les tailles
  for(int r=1;r>=-2;r--){ float i=i0+float(r), lc=(i+.5)*dl, cl=max(cos(lc),.02), n=max(1.,floor(2.*PI*cl/dl)), w=2.*PI/n, imp=mod(i,2.)*.5; float j0=floor(lon/w-imp);
   for(int k=-1;k<=1;k++){ float j=j0+float(k); vec3 h=hash3(vec3(i+.5,mod(j+n,n)+.5,17.)); float lo=(j+.5+imp+(h.x-.5)*.62)*w, la=lc+(h.y-.5)*.62*dl; float cla=cos(la); vec3 e=ecran(vec3(cla*sin(lo),sin(la),cla*cos(lo)));
    vec2 t=(P2-e.xy)*vec2(1.,-1.)/cs; if(abs(t.x)>.86||t.y<-.16||t.y>1.55) continue; ivec2 ip=ivec2(e.xy); ivec4 g=texelFetch(tSols,lim(ip),0); if(g.b==0||g.r==EAU||g.r==255||g.r==COTE||releve(g.r)) continue;
    vec4 mm=mien(ip); if(mm.r<cs*.13||mm.b>.5||dBrume(ip)<9.||champ(ip)>.25) continue; vec3 h2=hash3(vec3(j*1.7+3.,i*1.3+5.,n)); float gr=bruit(vec3(j*.21+i*.07,i*.23,3.)); if(g.r!=FORET&&g.r!=JUNGLE) h2.z=h2.z<.7?h2.z+max(0.,.62-gr)*1.5*step(gr,.62)*step(h2.z+max(0.,.62-gr)*1.5,.80)+(h2.z+max(0.,.62-gr)*1.5>.80?.10:0.):h2.z-step(gr,.50)*.25*step(.80,h2.z); poncif(c,t,g.r,h2,dVue(ip)>4.?2:1,0.,vec2(0.)); } }
  // --- les hauteurs, sur une grille deux fois plus lache (seulement pres d'elles)
  if(releve(s0)||releve(sol(p+ivec2(0,int(cs*1.1))))||releve(sol(p+ivec2(0,int(cs*2.2))))||releve(sol(p+ivec2(int(cs),int(cs*.5))))||releve(sol(p+ivec2(-int(cs),int(cs*.5))))){ float dl2=dl*1.55, cs2=cs*2.05; gAA=1.1/cs2; float i1=floor(lat/dl2);
   for(int r=1;r>=-2;r--){ float i=i1+float(r), lc=(i+.5)*dl2, cl=max(cos(lc),.02), n=max(1.,floor(2.*PI*cl/dl2)), w=2.*PI/n, imp=mod(i,2.)*.5; float j0=floor(lon/w-imp);
    for(int k=-1;k<=1;k++){ float j=j0+float(k); vec3 h=hash3(vec3(i+.5,mod(j+n,n)+.5,41.)); float lo=(j+.5+imp+(h.x-.5)*.5)*w, la=lc+(h.y-.5)*.5*dl2; float cla=cos(la); vec3 e=ecran(vec3(cla*sin(lo),sin(la),cla*cos(lo)));
     vec2 t=(P2-e.xy)*vec2(1.,-1.)/cs2; if(abs(t.x)>.86||t.y<-.05||t.y>1.5) continue; ivec2 ip=ivec2(e.xy); ivec4 g=texelFetch(tSols,lim(ip),0); if(g.b==0||!releve(g.r)) continue; vec4 mm=mien(ip); if(mm.r<cs2*.10||mm.b>.5||dBrume(ip)<9.) continue;
     hauteurs(c,t,g.r,hash3(vec3(j*1.3+3.,i*1.9+5.,n)),dVue(ip)>4.?2:1); } } gAA=1.1/cs; }
  // --- la riviere : cernee d'encre, un filet de papier au milieu des grandes
  float dr=mi.r+1.4*(bruit(q*2.2)-.5); if(dr<4.5&&dc>-3.){ vec3 w=vu?E.eau:mix(pap,PALE,.30); c=mix(c,vu?E.noir:mix(pap,PALE,.62),smoothstep(3.6,2.4,dr)); c=mix(c,w,smoothstep(.6,-.6,dr)); float de=mi.a-mi.r; float fil=smoothstep(1.5,.6,abs(mi.a-de*.36))*smoothstep(5.,7.,de)*smoothstep(.46,.56,bruit(q*.9+4.)); c=mix(c,vu?mix(E.ecume,E.eau,.15):pap,fil*.8); }
  // --- le rivage : le trait le plus gras
  float er=2.6+1.8*gros; c=mix(c,vu?E.noir:mix(pap,PALE,.66),smoothstep(er+.8,er-.8,abs(dc-1.)));
  // --- la limite de ce qu'on voit : la couleur s'arrete net
  float dv=abs(dV-dent*.7); if(vu) c=mix(c,pap,(1.-smoothstep(2.5,4.,dv))); 
 }
 // l'horizon : le degrade a la main (bokashi), plus lourd du cote de l'ombre
 float zz=(zProf(p)-1./cam.w)/(1.-1./cam.w); vec2 dir=normalize(P2-cam.xy+.01); float cotes=.5+.5*dot(dir,vec2(.62,.78)); float hz=exp(-max(zz,0.)*mix(9.,2.6,cotes)); c=mix(c,vec3(.070,.080,.165),clamp(hz*(.55+.4*cotes),0.,.93));
 return c;
}
