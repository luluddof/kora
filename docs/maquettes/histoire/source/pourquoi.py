import sys, json, moteur as M, juge
from monde_reel import corrige, monde
r=json.load(open(sys.argv[1]))[int(sys.argv[2])][2]; D=M.Donnees(corrige=corrige); M.R.update(r); m=monde(D,1,dt=40)
regs=sys.argv[3].split(","); ids=sys.argv[4].split(","); an=[int(x) for x in sys.argv[5].split(",")]
for a in an:
    m.court(a)
    for p in m.p:
        if p.nom in regs:
            print("##",a,p.nom,f"dens={p.dens:.1f} presse={p.presse:.2f} surplus={p.surplus:.2f} menace={p.menace:.2f}")
            for i in ids:
                if i in D.arme:
                    A=D.arme[i]; print("   ",i, f"part={p.a[i]:.4f} m={p.ma[i]:.1f}" if i in p.a else "PAS: "+str([(f,v,round(p.F[f],1)) for f,v in A['dem'] if p.F[f]<v])+str([x for x in A.get('phenomenes',()) if x not in p.phen])+f" mat={p.mat(A):.2f}"); continue
                t=D.tech[i]
                if i in p.connu:
                    if t["op"]:
                        d=p.u[t["op"]]; cm=sum(u*D.tech[x].get("travail",1)*(1-.1*p.m[x]) for x,u in d.items()); tm=max(.05,sum(u*D.tech[x].get("terre",1)*(1+.06*p.m[x]) for x,u in d.items())); am=sum(u*p.apport(D.tech[x]) for x,u in d.items())
                        print("   ",i,f"u={d[i]:.3f} act={p.act.get(t['op'][0],0):.2f} m={p.m[i]:.1f} avantage={p.avantage(t,cm,tm,am):+.2f} apport={p.apport(t)-am:+.2f} mat={p.mat(t):.2f} taille={p.taille_ok(t):.2f} tient={sum(x*(p.W.get(g,0)-.1) for g,x in t['tient'].items()):+.2f} interdit={p.interdit(t):.1f}", {x:round(u,2) for x,u in d.items() if u>.05})
                    else: print("   ",i,f"u={p.ut[i]:.3f} m={p.m[i]:.1f} mat={p.mat(t):.2f} taille={p.taille_ok(t):.2f}")
                else:
                    L,ph,ma=p.manque(t); print("   ",i,"PAS:",[(f,v,round(p.F[f],1)) for f,v in L],ph,f"mat={p.mat(t):.2f}", "POSSIBLE" if p.possible(t) else "")
