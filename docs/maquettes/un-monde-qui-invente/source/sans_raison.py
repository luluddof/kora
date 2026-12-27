import sys; sys.dont_write_bytecode=True
from collections import Counter
import tout as T
mo=T.monde(int(sys.argv[1]),8000)
q=Counter((f.texte.split(". [")[0], "on ne sait" in f.texte) for f in mo.faits if f.genre=="societe")
for k in sorted({a for a,_ in q}): print(f"{k:62s} raison {q[(k,False)]:3d}  sans {q[(k,True)]:3d}")
print(Counter(f.texte.split("[")[1][:-1] for f in mo.faits if f.genre=="destin" and f.texte.startswith("Le pouvoir tombe")))
print({n:(round(p.pop*5), round(p.etat["o"]["plus_grande_ville"]), round(p.etat["o"]["urbain"],2), round(p.etat["menace"],2), round(p.etat["fertile"],2)) for n,p in mo.peuples.items()})
for f in mo.faits:
    if f.genre=="societe" and f.peuple in ("Chênes","Bambou"): print(f.an,f.peuple,f.texte[:190])
