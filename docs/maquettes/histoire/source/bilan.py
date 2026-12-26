"""bilan.py REGLAGE.json RANG graines... : par repere, combien de regions l'ont en vrai / dans le moteur, et l'ecart."""
import sys, json, statistics as st, multiprocessing as mp, moteur as M, juge
from monde_reel import corrige
def un(a):
    r, g = a; D = M.Donnees(corrige=corrige); M.R.update(r); m, d = juge.suit(D, g, dt=40); 
    return d, juge.note(D, d), {p.nom: (round(p.dens, 1), round(p.surplus, 2), {k: round(v, 1) for k, v in p.F.items()}, {q: max(x, key=x.get) for q, x in p.idees.items() if x}, sorted(p.a, key=lambda i: -p.a[i])[:5], {k: round(v, 2) for k, v in p.act.items() if k in M.VIVRES}, {g: round(v, 2) for g, v in p.W.items() if v > .08}, {t: round(v, 2) for t, v in p.X.items() if v > .3}) for p in m.p}
if __name__ == "__main__":
    r = json.load(open(sys.argv[1]))[int(sys.argv[2])][2]; G = [int(x) for x in sys.argv[3:]] or [1, 2, 3, 4]
    with mp.Pool(min(6, len(G))) as P: S = P.map(un, [(r, g) for g in G])
    D = M.Donnees(corrige=corrige); print("notes", [round(s[1], 3) for s in S])
    print(f"{'repere':17}{'vrai':>5}{'juste':>7}{'manque':>7}{'a tort':>7}{'jamais':>7}   ecart median (ans), et par region vrai/moteur")
    for k, q in D.repere.items():
        if k not in juge.TEST: continue
        J = Mq = T = N = 0; E = []; ex = []
        for i, reg in D.region.items():
            lim = reg.get("contact") or 1850; v = q["dates"].get(i); v = v if v is not None and v <= lim else None; X = []
            for d, *_ in S:
                s = d[i].get(k); s = s if s is not None and s <= lim else None; X.append(s)
                if v is None and s is None: N += 1
                elif v is None: T += 1
                elif s is None: Mq += 1
                else: J += 1; E.append(s - v)
            Z = [x for x in X if x is not None]; ex.append(f"{i[:6]}:{v if v is not None else '-'}/{int(st.median(Z)) if len(Z) * 2 > len(X) else '-'}")
        n = len(S); print(f"{k:17}{sum(q['dates'].get(i) is not None for i in D.region):5}{J/n:7.1f}{Mq/n:7.1f}{T/n:7.1f}{N/n:7.1f}   {int(st.median(E)) if E else '':>6}  {' '.join(ex)}")
    for n, x in S[0][2].items(): print(n, *x, sep=" | ")
