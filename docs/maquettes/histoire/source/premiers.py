"""premiers.py REGLAGE.json RANG graines... : la premiere apparition dans le monde de chaque technique, comparee a la vraie. Le juge le plus severe."""
import sys, json, statistics as st, multiprocessing as mp
import moteur as M
from monde_reel import monde, corrige
AGES = [(-99999, -9000), (-9000, -6000), (-6000, -3500), (-3500, -2000), (-2000, -800), (-800, 0), (0, 700), (700, 1300), (1300, 1650), (1650, 1850)]
def vraie(t): return min(a for _, a in t["premier"])
def nees(m):
    N = {}
    for p in m.p:
        for c in p.chron:
            if c[1] in ("invente", "arme") and (c[2] not in N or c[0] < N[c[2]]): N[c[2]] = c[0]
    for p in m.p:                                            # les gestes de depart, ou recus en ouvrant un metier : personne ne les « invente »
        for i in list(p.m) + list(p.a):
            if not i.startswith("_"): N.setdefault(i, None)
    return N
def marge(v): return 1500 if v < -6000 else 1000 if v < -2000 else 600 if v < 0 else 400 if v < 1300 else 250
def note(D, N):
    """1 si la date est dans la marge, 0.5 a deux marges, 0 si jamais ou tres loin ; les choses d'avant -9000 ne comptent pas."""
    s = n = 0
    for B in (D.tech, D.arme):
        for i, t in B.items():
            v = vraie(t) if t.get("premier") else None
            if v is None or v < -9000 or v > 1840: continue
            if i in N and N[i] is None: continue
            n += 1
            if i in N: s += min(1, max(0, 2 / max(1, abs(N[i] - v) / marge(v)) - 0)) if abs(N[i] - v) > 2 * marge(v) else 1 - .25 * max(0, abs(N[i] - v) / marge(v) - 1)
    return s / n
def un(a):
    r, g = a; D = M.Donnees(corrige=corrige); M.R.update(r); m = monde(D, g, dt=40); m.court(1850); return nees(m)
if __name__ == "__main__":
    r = json.load(open(sys.argv[1]))[int(sys.argv[2])][2]; G = [int(x) for x in sys.argv[3:]]; D = M.Donnees(corrige=corrige)
    with mp.Pool(min(6, len(G))) as P: L = P.map(un, [(r, g) for g in G])
    print("note des premieres dates", [round(note(D, N), 3) for N in L])
    for a, b in AGES[1:]:
        T = [(i, vraie(t)) for B in (D.tech, D.arme) for i, t in B.items() if t.get("premier") and a <= vraie(t) < b]; L0 = L; L = [{i: a for i, a in N.items() if a is not None} for N in L0]; T = [x for x in T if any(x[0] in N for N in L) or not all(x[0] in N for N in L0)]; e = [N[i] - v for i, v in T for N in L if i in N]
        print(f"nees de {a} a {b} : {len(T):3} choses, trouvees {len(e) / max(1, len(T) * len(L)):4.0%}, ecart median {round(st.median(e)) if e else None}, avance de plus de deux marges {sum(N[i] - v < -2 * marge(v) for i, v in T for N in L if i in N) / max(1, len(e)):.0%}, retard {sum(N[i] - v > 2 * marge(v) for i, v in T for N in L if i in N) / max(1, len(e)):.0%}"); L = L0
    donnes = {i for i in D.tech if all(i in N and N[i] is None for N in L)} | {i for i in D.arme if all(i in N and N[i] is None for N in L)}; L = [{i: a for i, a in N.items() if a is not None} for N in L]
    W = sorted(((st.median([N.get(i, 2400) - vraie(t) for N in L]) / marge(vraie(t)), i, vraie(t), [N.get(i) and round(N[i]) for N in L]) for B in (D.tech, D.arme) for i, t in B.items() if i not in donnes and t.get("premier") and -9000 <= vraie(t) <= 1840), key=lambda x: x[0])
    print("les plus en avance :", "; ".join(f"{i} {v} -> {n}" for _, i, v, n in W[:28])); print("les plus en retard :", "; ".join(f"{i} {v} -> {n}" for _, i, v, n in W[-28:]))
