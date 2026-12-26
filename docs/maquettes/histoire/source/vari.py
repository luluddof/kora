"""vari.py REGLAGE.json RANG graines "cle=v,cle=v" ... : compare des variantes a la main, avec les deux juges. Garde tout dans vari.json."""
import sys, json, statistics as st, multiprocessing as mp
import moteur as M, juge, premiers
from monde_reel import corrige
D = None
CLES = "agriculture village elevage cuivre bronze fer roue cavalerie ecriture monnaie papier imprimerie poudre vapeur etat ville empire loi_ecrite".split()
def un(a):
    global D
    if D is None: D = M.Donnees(corrige=corrige)
    r, g, i = a; M.R.update(r); m, d = juge.suit(D, g, dt=40)
    T = {}
    for k in CLES:
        q = D.repere[k]["dates"]; v = [n for n in d if q.get(n) is not None]; j = [n for n in v if k in d[n]]; f = [n for n in d if q.get(n) is None and k in d[n]]
        T[k] = (len(v), len(j), len(f), [d[n][k] - q[n] for n in j if q[n] > -20000])
    return i, juge.note(D, d), premiers.note(D, premiers.nees(m)), T, {p.nom: round(p.dens, 1) for p in m.p}, {p.nom: sum(c[1] == "chute" for c in p.chron) for p in m.p}
if __name__ == "__main__":
    b = json.load(open(sys.argv[1]))[int(sys.argv[2])][2]; G = [int(x) for x in sys.argv[3].split(",")]; V = []
    for s in sys.argv[4:]: r = dict(b); r.update({x.split("=")[0]: float(x.split("=")[1]) for x in s.split(",") if "=" in x}); V.append(r)
    with mp.Pool(8) as P: L = P.map(un, [(r, g, i) for i, r in enumerate(V) for g in G], chunksize=1)
    json.dump([[0, 0, r, {}] for r in V], open("vari.json", "w"))
    for i, s in enumerate(sys.argv[4:]):
        X = [x for x in L if x[0] == i]; print(f"== {s} : reperes {st.mean(x[1] for x in X):.3f}, premieres dates {st.mean(x[2] for x in X):.3f} ; gens", {n[:9]: round(st.mean(x[4][n] for x in X), 1) for n in X[0][4]}, "chutes", round(st.mean(sum(x[5].values()) for x in X)))
        print("  " + " | ".join(f"{k} {X[0][3][k][0]}:{st.mean(x[3][k][1] for x in X):.1f}+{st.mean(x[3][k][2] for x in X):.1f} e{round(st.median([e for x in X for e in x[3][k][3]] or [9999]))}" for k in CLES))
