"""Trois recits courts, choisis par le calcul : un objet, ce qu'il a change, puis ce qui en est sorti, de cause en cause."""
import json
from collections import defaultdict
from functools import lru_cache
POIDS = {"destin": 3.0, "societe": 1.6, "metier": 1.6, "idee": 1.4, "monde": 1.0, "usage": 1.0}


def chaines(m):
    F = {int(n): f for n, f in m["faits"].items()}
    suites = defaultdict(list)
    for n, f in F.items():
        for c in f[4]:
            if c in F:
                suites[c].append(n)
    # un usage cite son invention ; ce qui cite l'invention vient de l'usage
    usage = {}
    for n, f in sorted(F.items()):
        if f[2] == "usage" and f[4] and (f[4][0] not in usage or f[7] and not F[usage[f[4][0]]][7]):
            usage[f[4][0]] = n

    # Un pays qui s'est libere entre les deux commence une autre histoire.
    LIB = defaultdict(list)
    for f in F.values():
        if "n'obéit plus à ceux" in f[3]:
            LIB[f[1]].append(f[0])
    libre = lambda n, k: F[n][2] == "destin" and "Ceux d" in F[n][3] and any(F[n][0] < a <= F[k][0] for a in LIB[F[k][1]])
    # Ce qui etait deja arrive avant, a l'identique, sans l'objet, pese peu : l'objet n'y a pas change grand-chose.
    PREMIER = {}
    for n, f in sorted(F.items(), key=lambda x: x[1][0]):
        PREMIER.setdefault((f[1], f[3].split(" [")[0]), n)
    pese = lambda k: POIDS[F[k][2]] * (1 if PREMIER[F[k][1], F[k][3].split(" [")[0]] == k else .4)

    @lru_cache(None)
    def loin(n):
        best = (0.0, ())
        for k in suites[n]:
            f = F[k]
            if f[2] not in POIDS or f[2] == "usage" or f[0] - F[n][0] > 700 and F[n][2] != "invention" and F[n][2] != "usage":
                continue
            if f[3].startswith("Une part du pays"):
                continue
            if libre(n, k):
                continue
            s, c = loin(k)
            s += pese(k)
            if s > best[0]:
                best = (s, (k,) + c)
        return best
    out = []
    for inv, u in usage.items():
        s, c = loin(inv)
        c = [k for i, k in enumerate(c) if F[k][0] >= F[u][0] and F[k][3].split(" [")[0] not in {F[j][3].split(" [")[0] for j in c[:i]}]
        if len(c) >= 2:
            div = len({F[k][3].split(" [")[0] for k in c}) / len(c)
            out.append((div * sum(pese(k) for k in c[:6]) + 1.5 * bool(F[u][7]) + 1.5 * (len({F[k][1] for k in c[:6]}) > 1), u, c[:6]))
    return F, sorted(out, reverse=True)


if __name__ == "__main__":
    import sys
    Z = json.load(open(sys.argv[1] if len(sys.argv) > 1 else "mondes.json", encoding="utf-8"))
    for i, m in enumerate(Z[:len(Z) // 2]):
        F, L = chaines(m)
        print("== monde", i + 1, len(L))
        for s, u, c in L[:9]:
            print(round(s, 1), F[u][1], F[u][0], F[u][3][:90], "=>", " ; ".join(F[u][7]))
            for k in c: print("      ", F[k][0], F[k][1], F[k][3][:150])
