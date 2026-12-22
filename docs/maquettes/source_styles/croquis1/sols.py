"""LES QUATRE PAYS : les programmes de la carte graphique. Les distances des champs A et B sont en pixels 1x."""
# ------------------------------------------------------------------------------------------------ 1. LE REALISTE
ARBRES = """
// des houppiers poses au sol : r = hauteur (cases), g = au-dessus du sol, b = tirage. pas : cases entre deux arbres
void arbres(vec2 u, float pas, float sel, float r0, float r1, float haut, float dens, inout float h, inout float t, inout float al){
 vec2 q=u/pas, i=floor(q), f=fract(q); for(int b=-1;b<=1;b++)for(int a=-1;a<=1;a++){ vec2 o=vec2(a,b); vec3 k=h32(i+o+sel); float g=dens-fract(k.z*7.31+k.x); if(g<=0.) continue;
  vec2 d=f-o-(k.xy*.8+.1); float r=mix(r0,r1,k.z)*sqrt(min(1.,g*7.)); float e=1.-dot(d,d)/(r*r); if(e<=0.) continue; float z=sqrt(e)*r*pas*haut; if(z>t){ t=z; al=.05+.9*k.z; } } }
"""
REAL1 = ARBRES + """
vec4 passe(ivec2 p){ if(brume(p)==0 && dBrume(p)<-150.) return vec4(0.);
 vec2 v=vec2(p),u=lieu(p); vec4 a=A(v),b=B(v); float L0=smoothstep(.10,.42,a.x);
 float hors=smoothstep(2.,70.,-a.y); vec3 c=collines(u,.135,3,.11,.75);
 float amp=mix(.95,2.3,L0)*hors*mix(1.,.6,smoothstep(0.,20.,a.z)); float h=c.x*amp + .42*smoothstep(-2.,34.,-a.y) + a.x*5.;
 float val=smoothstep(-2.,6.,a.y); h+=val*.05*gd(u*.55).x;
 float lr=b.w*.62+.6; h-=.16*smoothstep(lr+7.,lr-1.,a.w);
 float sec=lr+2.; float t=0.,al=0.; float eau=step(a.w,lr);
 float n=gd(u*.42+31.).x, n2=gd(u*1.3+5.).x;
 float gal=smoothstep(26.,7.,a.w-lr)*smoothstep(-.30,.25,n+.4*n2);                                    // la foret-galerie
 float dv=val*(gal*.92+.10*smoothstep(.0,.3,n2)); float ds=(1.-val)*(.018+.62*smoothstep(.14,.55,n+.6*n2)*(1.-.45*L0)); float bo=smoothstep(0.,3.,a.z);
 float dens=mix(dv+ds,.99,bo); if(a.w>sec){ arbres(u,.30,11.,.34,.62,.9,dens,h,t,al); if(bo>.0) arbres(u,.42,51.,.40,.66,1.,bo*.9,h,t,al); else arbres(u,.17,91.,.26,.46,.7,dens*mix(.16,.42,val),h,t,al); }
 if(t>0.) t*=1.+.35*gd(u*17.).x; return vec4(h+max(t,0.),t,al,c.y); }
"""
REAL2 = """
vec3 S(float r,float g,float b){ return vec3(r,g,b)/255.; }
vec4 passe(ivec2 p){
 vec2 v=vec2(p),u=lieu(p); vec4 a=A(v),b=B(v),c=P1(v); float K=casePx; vec3 lum=normalize(vec3(-.62,-.58,.62));
 float inc=-b.x; float br1=gd(u*.23+3.).x, br2=gd(u*.62+9.).x, br3=gd(u*1.7+1.).x;
 // --- la brume : un voile pale, uni, qui s'effiloche au bord
 vec3 voile=S(214.,216.,212.)+.045*br1+.02*br2; float bm=smoothstep(-44.,30.,inc+34.*br2+15.*br3+26.*br1);
 if(bm>.995) return vec4(voile,1.);
 float e=1.; vec2 g=vec2(P1(v+vec2(e,0)).r-P1(v-vec2(e,0)).r,P1(v+vec2(0,e)).r-P1(v-vec2(0,e)).r)*K/(2.*e); vec3 n=normalize(vec3(-g,1.));
 float dif=max(0.,dot(n,lum))/lum.z; vec2 dir=normalize(lum.xy); float tg=lum.z/length(lum.xy)/K, om=0.;
 for(int i=1;i<=14;i++){ float d=float(i)*1.5+float(i*i)*.42; om=max(om,(P1(v+dir*d).r-c.r-d*tg)*K*.16/(1.+.02*d)); } float jour=1.-clamp(om,0.,1.);
 float lr=b.w*.62+.6, val=smoothstep(-3.,5.,a.y+3.*br3), bo=smoothstep(-2.,2.,a.z), L0=smoothstep(.10,.42,a.x);
 float cr=c.a; float n3=gd(u*3.1).x, n4=gd(u*9.).x;
 vec3 herbe=mix(S(150.,134.,92.),S(196.,176.,126.),clamp(.55+.9*br1+.5*br2+.35*n3,0.,1.)); herbe=mix(herbe,S(118.,118.,70.),.55*smoothstep(.55,.15,cr)*(1.-.4*L0)); herbe=mix(herbe,S(205.,190.,156.),smoothstep(.62,.95,cr)*(.25+.55*L0));
 herbe=mix(herbe,S(170.,150.,118.),L0*.35);
 vec3 pre=mix(S(92.,112.,62.),S(136.,146.,88.),clamp(.45+.8*br2+.6*n3,0.,1.)); vec3 sol0=mix(herbe,pre,val); sol0*=1.+.10*n4; sol0=mix(sol0,S(60.,78.,42.),bo);
 sol0=mix(sol0,S(206.,188.,142.),smoothstep(lr+3.4,lr+.8,a.w)*.5);
 vec3 col=sol0; if(c.g>.004){ vec3 vert=mix(S(58.,84.,38.),S(104.,122.,52.),fract(c.b*5.3)); vec3 roux=mix(S(150.,92.,40.),S(176.,130.,54.),fract(c.b*9.1)); float rx=step(.80,fract(c.b*13.7))*(1.-bo); vec3 sv=mix(S(98.,100.,52.),S(128.,118.,62.),fract(c.b*3.1)); vec3 ar=mix(mix(sv,vert,max(val,bo)),roux,rx); if(bo>.5) ar=mix(S(44.,80.,40.),S(84.,116.,52.),fract(c.b*5.3)); col=ar*(.72+3.2*c.g); }
 vec3 sol1=col; col*= (vec3(.46,.52,.64)*(.62+.38*n.z) + vec3(.66,.58,.44)*dif*jour);
 // --- l'eau : claire a la rive, profonde au milieu, un reflet du ciel
 float w=smoothstep(lr+.6,lr-.5,a.w); if(w>0.){ float f=clamp((lr-a.w)/max(1.2,lr*.75),0.,1.); vec3 ea=mix(S(112.,170.,172.),S(38.,102.,140.),f); ea+=.10*smoothstep(.12,.5,gd(vec2(u.x*3.,u.y*11.)).x)*f; ea*=mix(.62,1.,jour); col=mix(col,ea,w); }
 // --- deja vu : la lumiere s'eteint et l'air s'epaissit
 float vu=smoothstep(-16.,16.,b.y+8.*br3); vec3 cd=mix(col,sol1*(vec3(.46,.52,.64)+vec3(.62,.56,.44)*dif),.35+.4*step(.004,c.g)); vec3 loin=mix(vec3(dot(cd,vec3(.3,.6,.1))),cd,.60)*.74+S(34.,35.,38.); loin=mix(loin,S(164.,168.,168.),.26); col=mix(loin,col*1.06,vu);
 // --- le territoire : une teinte au bord, un trait net
 float z=b.z; if(z>-4.){ float in_=smoothstep(-.6,.6,z); col=mix(col,S(214.,52.,40.),in_*(.035+.46*exp(-max(z,0.)/10.))); col=mix(col,S(255.,236.,214.),smoothstep(2.6,1.7,abs(z))*.85); col=mix(col,S(206.,34.,30.),smoothstep(1.75,1.0,abs(z))); }
 col=mix(col,voile,bm); return vec4(col,1.); }
"""
# ------------------------------------------------------------------------------------------------ 2. LA MAQUETTE
MAQ1 = ARBRES + """
vec4 passe(ivec2 p){ vec2 v=vec2(p),u=lieu(p); vec4 a=A(v),b=B(v); float L0=smoothstep(.10,.42,a.x); float pl=smoothstep(-.7,.7,b.x);
 if(b.x<-1.5) return vec4(0.);
 float hors=smoothstep(4.,60.,-a.y); vec3 c=collines(u,.12,2,.055,.7); float h=.62+(c.x+.35)*mix(.62,1.5,L0)*hors + .22*smoothstep(-2.,17.,-a.y)+a.x*1.8; h+=.02*gd(u*.9).x;
 float lr=b.w*.66+1.0; float lit=smoothstep(lr+2.2,lr-.6,a.w); h-=.15*lit; float eau=step(a.w,lr);
 float rim=smoothstep(6.5,5.5,b.x); h=mix(h,.62+a.x*2.2,rim*.0);
 float t=0.,al=0.; float n=gd(u*.36+31.).x, n2=gd(u*1.1+5.).x, val=smoothstep(-2.,4.,a.y), bo=step(5.,a.z);
 float dv=val*(.86*smoothstep(30.,10.,a.w-lr)*smoothstep(-.30,.12,n+.5*n2)+.05), ds=(1.-val)*(.015+.85*smoothstep(.16,.42,n+.5*n2)*(1.-.5*L0));
 float vu=smoothstep(-1.,1.,b.y), dens=mix(dv+ds,1.,bo); if(vu<.5&&bo<.5) dens=0.;
 if(a.w>lr+5. && b.x>12.){ if(bo>.5) arbres(u,.50,51.,.46,.68,.95,1.,h,t,al); else arbres(u,.46,11.,.34,.54,1.1,dens,h,t,al); }
 if(t>0.) t*=1.+.22*gd(u*11.).x+.12*gd(u*23.).x; return vec4((h+max(t,0.))*pl,t,al,c.y); }
"""
MAQ2 = """
vec3 S(float r,float g,float b){ return vec3(r,g,b)/255.; }
float grain(vec2 u,float k){ return hash1(vec3(floor(u*k),3.)); }
vec4 passe(ivec2 p){
 vec2 v=vec2(p),u=lieu(p); vec4 a=A(v),b=B(v),c=P1(v); float K=casePx; vec3 lum=normalize(vec3(-.58,-.62,.66));
 float e=1.; vec2 g=vec2(P1(v+vec2(e,0)).r-P1(v-vec2(e,0)).r,P1(v+vec2(0,e)).r-P1(v-vec2(0,e)).r)*K/(2.*e); g*=min(1.,2.2/(length(g)+.01)); vec3 n=normalize(vec3(-g,1.));
 float dif=max(0.,dot(n,lum))/lum.z; vec2 dir=normalize(lum.xy); float tg=lum.z/length(lum.xy)/K, om=0.;
 for(int i=1;i<=16;i++){ float d=float(i)*2.+float(i*i)*.42; om=max(om,(P1(v+dir*d).r-c.r-d*tg)*K*.10/(1.+.05*d)); } float jour=1.-clamp(om,0.,1.);
 float creux=0.; for(int i=0;i<8;i++){ float an=float(i)*.785; creux+=clamp((P1(v+11.*vec2(cos(an),sin(an))).r-c.r)*2.,0.,1.); } creux=1.-creux*.075;
 float n1=gd(u*.5+3.).x, n2=gd(u*1.6+9.).x, f1=grain(u,34.), f2=grain(u+7.,20.); vec3 col;
 if(b.x<0.){                                                             // --- la table : de larges planches de noyer
  float r=u.y*.155, pl=floor(r), fr=fract(r); vec3 k=h32(vec2(pl,4.)); float ve=gd(vec2(u.x*.10+k.x*30.,u.y*1.5)).x; float fi=gd(vec2(u.x*.35+k.y*9.,u.y*9.)).x, fi2=gd(vec2(u.x*.6,u.y*22.)).x;
  col=mix(S(92.,62.,44.),S(122.,84.,58.),clamp(.5+.55*sin((u.y*1.3+ve*4.)*2.4)*.35+.35*fi+.18*fi2+(k.z-.5)*.5,0.,1.)); float jo=min(fr,1.-fr)/.155; col*=mix(.45,1.,smoothstep(.0,.055,jo)); 
  col*=.62+.42*dif*jour; col*=.90+.10*creux; return vec4(col,1.); }
 float lr=b.w*.66+1.0, val=smoothstep(-1.5,1.5,a.y+2.5*n2), bo=smoothstep(-2.,2.,a.z), L0=smoothstep(.10,.42,a.x); float vu=smoothstep(-1.2,1.2,b.y+1.2*n2);
 vec3 sable=mix(S(206.,166.,104.),S(228.,194.,136.),clamp(.5+n1+.3*n2,0.,1.)); sable*=.90+.20*f1; sable=mix(sable,S(190.,140.,88.),.4*smoothstep(.5,.1,c.a)); sable=mix(sable,S(248.,230.,196.),smoothstep(.7,1.,c.a)*.5);
 vec3 mousse=mix(S(104.,142.,62.),S(140.,172.,80.),clamp(.5+n1*1.2+.4*n2,0.,1.)); mousse*=.80+.40*mix(f1,f2,.5); vec3 peint=mix(sable,mousse,val); peint=mix(peint,S(62.,92.,48.)*(.8+.4*f1),bo);
 peint=mix(peint,S(222.,196.,150.)*(.85+.3*f1),smoothstep(lr+4.6,lr+3.,a.w)*(1.-bo)*.8);
 vec3 platre=S(240.,232.,216.)*(.975+.05*f1)+.02*n1; platre=mix(platre,S(206.,214.,196.),val*.75); platre=mix(platre,S(186.,202.,180.),bo);
 if(c.g>.004){ vec3 k=fract(c.b*vec3(5.3,9.1,13.7)); vec3 ar=mix(S(86.,128.,54.),S(128.,160.,66.),k.x); if(bo<.5) ar= k.z<.34? mix(S(214.,112.,44.),S(232.,158.,56.),k.y): ar; else ar=mix(S(48.,98.,56.),S(82.,132.,62.),k.x); ar*=.84+.32*f1; peint=ar; platre=mix(S(214.,216.,202.),S(188.,204.,182.),bo); }
 float w=smoothstep(lr+.5,lr-.5,a.w);
 vec3 lu=vec3(.50,.51,.56)*creux+vec3(.60,.54,.44)*dif*jour; col=mix(platre*(vec3(.56,.555,.57)*creux+vec3(.42,.40,.37)*dif*mix(.45,1.,jour)),peint*lu,vu);
 // --- la resine : bleue, brillante, un lisere clair sur chaque rive
 if(w>0.){ float f=clamp((lr-a.w)/max(1.5,lr*.8),0.,1.); vec3 re=mix(S(70.,164.,190.),S(16.,92.,146.),f); re*=mix(.70,1.,jour); float rf=smoothstep(.55,.75,f)*smoothstep(.10,.32,gd(vec2(u.x*1.6+u.y*.6,u.y*2.2)).x); re+=rf*.42*jour; re+=.30*smoothstep(.30,.02,abs(f-.16))*jour*.5; vec3 pr=S(168.,190.,204.)*(.72+.25*jour); col=mix(col,mix(pr,re,vu),w); }
 // --- la tranche du plateau : du contreplaque nu
 float rim=smoothstep(6.,5.2,b.x); vec3 cp=S(222.,188.,138.)*(.90+.10*gd(vec2(u.x*2.,u.y*14.)).x); cp*=mix(1.,.74,smoothstep(.8,.2,abs(b.x-3.))*.7); col=mix(col,cp*(.62+.42*jour),rim);
 float z=b.z; if(z>-3.) col=mix(col,S(198.,44.,34.),smoothstep(-.5,.5,z)*.42*exp(-max(z,0.)/9.)*(1.-.4*w));
 return vec4(col,1.); }
"""
# ------------------------------------------------------------------------------------------------ 3. L'ATLAS CLAIR
ATL1 = """
vec4 passe(ivec2 p){ if(brume(p)==0 && dBrume(p)<-24.) return vec4(0.); vec2 v=vec2(p),u=lieu(p); vec4 a=A(v); float L0=smoothstep(.10,.42,a.x); float hors=smoothstep(0.,90.,-a.y);
 vec3 c=collines(u,.115,2,.05,.6); float h=(c.x+.4)*mix(.55,1.9,L0)*hors+a.x*7.+.10*smoothstep(-2.,30.,-a.y); return vec4(h,0.,0.,c.y); }
"""
ATL2 = """
vec3 S(float r,float g,float b){ return vec3(r,g,b)/255.; }
vec4 passe(ivec2 p){
 vec2 v=vec2(p),u=lieu(p); vec4 a=A(v),b=B(v),c=P1(v); vec3 papier=S(253.,253.,251.); if(b.x<-9.) return vec4(papier,1.); float K=casePx;
 float e=2.; vec2 g=vec2(P1(v+vec2(e,0)).r-P1(v-vec2(e,0)).r,P1(v+vec2(0,e)).r-P1(v-vec2(0,e)).r)*K/(2.*e); vec3 n=normalize(vec3(-g*.75,1.)); vec3 lum=normalize(vec3(-.6,-.6,.75)); float dif=dot(n,lum)/lum.z;
 float val=smoothstep(-.6,.6,a.y), bo=smoothstep(-.6,.6,a.z), L0=smoothstep(.12,.45,a.x);
 vec3 col=mix(S(246.,234.,200.),S(232.,208.,160.),L0); col=mix(col,S(196.,223.,160.),val); col=mix(col,S(140.,193.,132.),bo);
 // les bois : de petits houppiers ronds, ranges comme un signe de carte
 if(bo>.5){ vec2 q=u/.42; float r=floor(q.y); q.x+=mod(r,2.)*.5; vec2 f=fract(q)-.5; float d=length(f*vec2(1.,1.05))-.27; col=mix(col,S(112.,170.,108.),smoothstep(.05,-.02,d)*smoothstep(3.,7.,a.z)); }
 float vu=smoothstep(-.7,.7,b.y);
 col*=mix(vec3(.62,.60,.68),vec3(1.),smoothstep(.35,1.,dif)); col=mix(col,vec3(1.),smoothstep(1.02,1.5,dif)*.5);
 // une courbe de niveau toutes les demi-cases, un trait sur cinq plus fort
 float hh=c.r/.30, fw=max(length(vec2(P1(v+vec2(1,0)).r-c.r,P1(v+vec2(0,1)).r-c.r))/.30,.002), i=floor(hh+.5), d=abs(hh-i)/fw; float fo=mod(i,5.)<.5?1.:0.; col=mix(col,S(176.,140.,92.),smoothstep(mix(1.3,1.9,fo),mix(.4,.8,fo),d)*mix(.34,.62,fo)*(1.-val)*(1.-bo)*smoothstep(.16,.07,fw));
 col=mix(col,S(150.,178.,112.),smoothstep(1.3,.4,abs(a.y))*.55*(1.-bo));
 float lr=b.w*.62+.65; col=mix(col,S(255.,255.,255.),smoothstep(lr+1.7,lr+.7,a.w)*.75); col=mix(col,mix(S(56.,146.,226.),S(30.,112.,206.),smoothstep(1.,4.,b.w)),smoothstep(lr+.4,lr-.4,a.w));
 // deja vu : la meme carte, passee ; au bord de la vue un filet gris
 vec3 pas=mix(vec3(dot(col,vec3(.3,.59,.11))),col,.55); pas=mix(pas,S(238.,240.,242.),.52); col=mix(pas,col,vu); col=mix(col,S(120.,128.,140.),smoothstep(1.2,.5,abs(b.y))*.40);
 float z=b.z; col=mix(col,mix(col,S(232.,50.,36.),.40),smoothstep(-.4,.4,z)*smoothstep(11.,10.,z)); col=mix(col,mix(col,S(232.,50.,36.),.03),smoothstep(10.,11.,z)); col=mix(col,S(222.,36.,28.),smoothstep(2.0,1.1,abs(z)));
 col=mix(papier,col,smoothstep(-.5,.5,b.x)); col=mix(col,S(150.,154.,160.),smoothstep(1.2,.5,abs(b.x))*.8); return vec4(col,1.); }
"""
# ------------------------------------------------------------------------------------------------ 4. LE PAPIER DECOUPE
PAP1 = """
vec4 passe(ivec2 p){ vec2 v=vec2(p),u=lieu(p); vec4 a=A(v); float L0=smoothstep(.10,.42,a.x); float h=gd(u*.105+4.).x+.40*gd(u*.24+7.).x+.13*gd(u*.62+2.).x;
 float et=h*1.15+mix(-.18,1.35,L0); et-=1.6*smoothstep(38.,4.,-a.y)+1.6*smoothstep(-60.,-14.,a.z);                      // l'etage : 0, 1, 2, 3
 float fe=.22*gd(u*2.6).x+.10*gd(u*5.).x; vec2 q=u/.62,i=floor(q),f=fract(q); float m=9.; for(int b=-1;b<=1;b++)for(int c=-1;c<=1;c++){ vec2 o=vec2(c,b),d=f-o-(h22(i+o)*.7+.15); m=min(m,dot(d,d)); }
 return vec4(et,fe,sqrt(m),1.); }
"""
PAP2 = """
vec3 S(float r,float g,float b){ return vec3(r,g,b)/255.; }
float dEt(vec2 v,float n){ float k=2.; float h=P1(v).r; vec2 g=vec2(P1(v+vec2(k,0)).r-P1(v-vec2(k,0)).r,P1(v+vec2(0,k)).r-P1(v-vec2(0,k)).r)/(2.*k); return clamp((h-n)/max(length(g),.0012)*.5,-60.,60.); }
// une feuille : son ombre sur ce qui est dessous, puis elle ; la tranche prend la lumiere en haut a gauche
void feuille(inout vec3 c, float d, float o, float o2, vec3 t, float f){ c*=1.-f*smoothstep(-2.6,2.2,o); c*=1.-f*.55*smoothstep(-1.4,1.4,o2); c=mix(c,t,smoothstep(-.5,.5,d)); c=mix(c,min(t*1.10+.03,1.),smoothstep(-.4,.4,d)*smoothstep(1.7,.7,d)*.8); }
float riv(vec2 v){ return A(v).w-(B(v).w*.70+1.1); }
float dBois(vec2 v,float n){ vec4 c=P1(v); return A(v).z-n+9.*(.42-c.b); }
vec4 passe(ivec2 p){
 vec2 v=vec2(p),u=lieu(p),L=vec2(-1.,-1.15); vec2 o=v+L*5.5,s=v+L*2.2; vec4 a=A(v),b=B(v),c1=P1(v),ao=A(o),as=A(s),bo=B(o),bs=B(s);
 float fib=1.+.030*gd(u*vec2(7.,9.)).x+.022*(hash1(vec3(floor(u*30.),1.))-.5);
 vec3 col=S(44.,134.,178.); col=mix(col,S(86.,170.,204.),smoothstep(.5,-.5,abs(fract(u.y*2.2+.25*gd(u*.8).x)-.5)-.05)*0.);
 float r=riv(v),ro=riv(o),rs=riv(s);
 feuille(col,r,ro,rs,S(146.,182.,98.),.42);                                                     // la vallee, fendue par les rivieres
 feuille(col,min(-a.y,r),min(-ao.y,ro),min(-as.y,rs),S(243.,203.,118.),.40);                    // la savane
 float e1=min(dEt(v,.27),r-3.),e1o=min(dEt(o,.27),ro-3.),e1s=min(dEt(s,.27),rs-3.); feuille(col,e1,e1o,e1s,S(236.,180.,92.),.36);
 float e2=dEt(v,.78); if(e2>-14.) feuille(col,min(e2,r-3.),dEt(o,.80),dEt(s,.80),S(224.,154.,74.),.36);
 float e3=dEt(v,1.30); if(e3>-14.) feuille(col,min(e3,r-3.),dEt(o,1.30),dEt(s,1.30),S(204.,126.,64.),.36);
 float e4=dEt(v,1.8); if(e4>-14.) feuille(col,min(e4,r-3.),dEt(o,1.8),dEt(s,1.8),S(180.,104.,60.),.36);
 if(a.z>-26.){ feuille(col,dBois(v,-3.),dBois(o,-3.),dBois(s,-3.),S(92.,148.,84.),.42); feuille(col,dBois(v,9.),dBois(o,9.),dBois(s,9.),S(66.,124.,76.),.42); feuille(col,dBois(v,24.),dBois(o,24.),dBois(s,24.),S(48.,102.,68.),.42); }
 float z=b.z; if(abs(z)<30.||z>0.) { col=mix(col,S(226.,60.,48.),smoothstep(-.4,.4,z)*(.04+.30*smoothstep(12.,11.,z))); feuille(col,2.7-abs(z),2.7-abs(bs.z),-9.,S(216.,40.,34.),.45); }
 // deja vu : un papier calque pose dessus ; inconnu : la grande feuille qui couvre tout, on la decoupe en marchant
 vec3 cq=mix(col,S(238.,232.,222.),.66); float vu=-b.y; col*=1.-.24*smoothstep(-3.,3.,-bo.y)*smoothstep(.5,-.5,vu); col=mix(col,cq,smoothstep(-.5,.5,vu)); col=mix(col,S(252.,249.,242.),smoothstep(-.4,.4,vu)*smoothstep(2.0,1.,vu)*.8);
 vec2 oo=v+L*13.; float cv=-b.x; col*=1.-.50*smoothstep(-6.,6.,-B(oo).x); feuille(col,cv,-bo.x,-bs.x,S(98.,80.,108.),.35);
 return vec4(col*fib,1.); }
"""
