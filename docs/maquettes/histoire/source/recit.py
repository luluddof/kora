"""recit.py : remonte la chaine des causes d'une chose, dans une region (« ce probleme a fait naitre cette invention »)."""
import sys, json, re, moteur as M
from monde_reel import monde, corrige
def nom(D, i):
    for T in (D.tech, D.phen, D.arme, D.idee, D.fil, D.region, D.facon):
        if i in T: return T[i].get("nom", i)
    return i
def an(a): return f"{-a} av. J.-C." if a < 0 else f"an {a}"
def chaine(D, m, p, quoi, prof=7, vus=None):
    vus = vus if vus is not None else set()
    if (p.nom, quoi) in vus or prof < 0: return []
    vus.add((p.nom, quoi)); ev = next((c for c in p.chron if c[2] == quoi and c[1] in ("invente", "copie", "voit", "arme", "arme_copiee", "pense", "adopte_idee")), None)
    if not ev: return []
    L = []
    for c in ev[3]:
        x = re.split(r" : ", str(c)); x = x[1].split(" (")[0] if len(x) > 1 and x[0] in M.FONC else x[0]
        if x in D.region: L += chaine(D, m, next(v for v in m.p if v.nom == x), quoi, prof - 1, vus)
        else: L += chaine(D, m, p, x, prof - 1, vus)
    return L + [(ev[0], p.nom, ev[1], quoi, ev[3])]
def dire(D, L):
    V = dict(invente="invente", copie="apprend de ses voisins", voit="remarque", arme="invente l'arme", arme_copiee="copie l'arme", pense="se met à croire", adopte_idee="reçoit l'idée")
    for a, r, g, q, c in sorted(L, key=lambda x: x[0]): print(f"  {an(a):>16} {nom(D, r):22} {V[g]} : {nom(D, q)}   [{'; '.join(re.sub(r'^(.*) : (.*) \((.*)\)$', lambda z: z[1] + ' grâce à ' + nom(D, z[2]), str(x)) if ' : ' in str(x) else nom(D, str(x)) for x in c)}]")
if __name__ == "__main__":
    D = M.Donnees(corrige=corrige); r = json.load(open(sys.argv[1]))[int(sys.argv[2])][2]; M.R.update(r); m = monde(D, int(sys.argv[3]), dt=40).court(1850)
    for x in sys.argv[4:]:
        reg, q = x.split(":")
        for p in m.p:
            if p.nom == reg or reg == "*":
                L = chaine(D, m, p, q)
                if L: print(f"== {nom(D, q)} — {nom(D, p.nom)}"); dire(D, L); break
