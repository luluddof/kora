"""LES INVENTIONS CHANGENT-ELLES LE SORT DES PEUPLES ? Six mondes, et trois temoins ou personne n'essaie rien (k=0). temoin.py"""
import math
import statistics as st
import sys
from collections import Counter
from multiprocessing import Pool
sys.dont_write_bytecode = True
import tout as T

FIN = 8000


def un(a):
    g, k = a
    mo = T.monde(g, FIN, k=k)
    s = {x[0]: x[1] for x in mo.suite}
    F = [(f.an, f.peuple, f.genre, f.texte) for f in mo.faits if f.genre in ("destin", "metier", "idee", "societe")]
    return g, k, s, F


if __name__ == "__main__":
    n = int((sys.argv + ["6"])[1])
    J = [(g, 1.0) for g in range(21, 21 + n)] + [(g, 0.0) for g in range(21, 21 + max(1, n // 2))]
    with Pool(min(n, 5), maxtasksperchild=2) as pool:
        Z = pool.map(un, J, chunksize=1)
    N, R = [z for z in Z if z[1]], [z for z in Z if not z[1]]
    print("an 8000 | sans rien (3 tirages) | avec les inventions (6 tirages)")
    for n in T.MONDE:
        for c in ("pop", "ville", "hier"):
            print(f"{n:13s} {c:6s}", [z[2][FIN][n][c] for z in R], "|", [z[2][FIN][n][c] for z in N])
    # Quelle part de l'ecart vient du pays, et quelle part de l'histoire (le tirage) ?
    for c in ("pop", "ville", "hier", "urbain", "lecteurs", "tension"):
        f = (lambda x: math.log(max(1e-3, x))) if c in ("pop", "ville") else (lambda x: x)
        X = {n: [f(z[2][FIN][n][c]) for z in N] for n in T.MONDE}
        dans = st.mean(st.pvariance(v) for v in X.values())
        entre = st.pvariance([st.mean(v) for v in X.values()])
        print(f"{c:9s} part de l'histoire (tirage) {100 * dans / (dans + entre):.0f} %, du pays {100 * entre / (dans + entre):.0f} %")
    print("curseurs en 8000 (6 mondes x 8 peuples) :", {k: (sum(z[2][FIN][n]["curs"][k] > .8 for z in N for n in T.MONDE), sum(z[2][FIN][n]["curs"][k] < .2 for z in N for n in T.MONDE)) for k in ("plusieurs", "conseil", "contrainte", "verites", "science")}, "(en haut, en bas) sur", 8 * len(N))
    for g, k, s, F in N:
        c = Counter(x[2] for x in F)
        d = [x for x in F if x[2] == "destin"]
        print("graine", g, dict(c), "| chutes", Counter(x[1] for x in d if x[3].startswith("Le pouvoir tombe")), "| prises", Counter(x[1] + " par " + x[3].split(" tiennent")[0].replace("Ceux de ", "") for x in d if "tiennent" in x[3]), "| causes de chute", Counter(x[3].split("[")[1][:-1] for x in d if x[3].startswith("Le pouvoir tombe")))
    q = Counter("sans raison" if "on ne sait" in x[3] else "avec" for z in N for x in z[3] if x[2] == "societe")
    print("faits de societe :", q)
