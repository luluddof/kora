"""portes.py : combien de choses sont possibles selon le nombre de generations (toutes les matieres la, tous les phenomenes vus)."""
import moteur as M
from monde_reel import corrige
D=M.Donnees(corrige=corrige)
def atteint(g):
    F=dict(M.BASE) if isinstance(M.BASE,dict) else dict(zip(M.FONC,M.BASE)); su=set()
    while True:
        n=len(su)
        for t in list(D.tech.values())+list(D.arme.values()):
            if t["id"] in su: continue
            if all(F.get(f,0)>=v-1e-9 for f,v in t.get("demande",{}).items()):
                su.add(t["id"])
                if t["id"] in D.tech:
                    for f,v in t.get("fournit",{}).items(): F[f]=max(F.get(f,0),v+g*(t.get("par_generation") or {}).get(f,0))
        if len(su)==n: return su
A={g:atteint(g) for g in range(4)}; T=set(D.tech)|set(D.arme)
print(len(T),{g:len(a) for g,a in A.items()},T-A[3])
