"""Deux contrôles. 1) les portes murées : un seuil qu'aucun fournisseur n'atteint. 2) LA FORCE GRATUITE : une boucle qui rend plus qu'elle ne prend."""
import math, sys
from nature import EFFETS, M, SOURCES, TROUVEES
from profondeurs import dessiner

ENERGIE = {"force": 1, "force_legere": 1, "courant": 1, "reseau": 1, "courant_garde": 1, "brule": 10}      # une mesure de combustible vaut dix journées de bras


def murs(effets):
    lim = {}
    for s in list(SOURCES) + ["eau_ouverte"]:
        lim.setdefault(s, []).append((0, s, True))
    for m in TROUVEES:
        lim.setdefault(m, []).append((0, m, True))
        for q, l in M[m]["q"].items():
            lim.setdefault(q, []).append((l, m, True))
    for e, d in effets.items():
        for p, a, b in d["rend"]:
            lim.setdefault(p, []).append((b, e, a == b))
            if p in M:
                for q, l in M[p]["q"].items():
                    lim.setdefault(q, []).append((l, e, True))
    out = []
    for e, d in effets.items():
        for p, n, q in d["prend"]:
            if not any(x != e and (l >= n + .05 or (fixe and l >= n)) for l, x, fixe in lim.get(p, ())):
                out.append((e, p, n, max((l for l, x, _ in lim.get(p, ()) if x != e), default=None)))
    return out


def boucles(effets):
    """Entre les formes de force (mouvement, courant, combustible...), on cherche le tour qui coûte le moins.
    S'il coûte 1 ou moins pour rendre 1, c'est de la force gratuite. Renvoie (le coût du meilleur tour, le tour)."""
    arcs = {}
    for e, d in effets.items():
        rend = set()
        for p, a, b in d["rend"]:
            rend.add(p)
            if p in M and "brule" in M[p]["q"]:
                rend.add("brule")
        rend &= set(ENERGIE)
        if not rend or d["verbe"] == "prendre":         # prendre à la nature n'est pas créer : la rivière, le soleil, le charbon
            continue
        for p, n, q in d["prend"]:
            src = {p} if p in ENERGIE else ({"brule"} if p in M and "brule" in M[p]["q"] else set())
            tot = sum(q2 * ENERGIE.get(p2, 10) for p2, _, q2 in d["prend"] if p2 in ENERGIE or (p2 in M and "brule" in M[p2]["q"]))
            for s in src:
                for r in rend:
                    if tot / ENERGIE[r] < arcs.get((s, r), (9e9,))[0]:
                        arcs[(s, r)] = (tot / ENERGIE[r], e)
    N = sorted({x for a in arcs for x in a})
    D = {(a, b): (math.log(arcs[a, b][0]) if (a, b) in arcs and arcs[a, b][0] > 0 else (math.inf if (a, b) not in arcs else -9), [arcs[a, b][1]] if (a, b) in arcs else []) for a in N for b in N}
    for k in N:
        for a in N:
            for b in N:
                x = D[a, k][0] + D[k, b][0]
                if x < D[a, b][0] - 1e-12:
                    D[a, b] = (x, D[a, k][1] + D[k, b][1])
    best = min(((D[a, a][0], D[a, a][1]) for a in N), default=(math.inf, []))
    return (math.exp(best[0]) if best[0] < 50 else math.inf), best[1]


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 200
    a = int(sys.argv[2]) if len(sys.argv) > 2 else 1001
    print("murs dans la nature connue :", murs(EFFETS))
    print("meilleur tour, nature connue :", boucles(EFFETS))
    pire, compte, mur, nb = (9, None), 0, {}, []
    for g in range(a, a + n):
        d = dessiner(g)["effets"]
        t = dict(EFFETS, **d)
        b = boucles(t)
        nb.append(len(d))
        compte += b[0] <= 1
        pire = min(pire, (b[0], g, b[1]), key=lambda x: x[0])
        for x in murs(t):
            mur[x[0], x[1]] = mur.get((x[0], x[1]), 0) + 1
    print(n, "mondes ; force gratuite dans", compte, "; tour le moins cher", pire)
    print("effets profonds par monde", min(nb), sum(nb) / len(nb), max(nb))
    print("portes murées :", sorted(mur.items(), key=lambda x: -x[1])[:20])
    # l'essai de l'essai : un bloc tricheur doit être vu
    t = dict(EFFETS)
    t["triche"] = dict(t["moteur_courant"], prend=[("courant", 1.5, .7)])
    print("bloc tricheur vu :", boucles(t)[0] <= 1)
