"""causes_guerre.py N : N mondes ; pourquoi les conquetes, qui les fait, et les bois des pays chauds trouves au froid."""
import sys
sys.dont_write_bytecode = True
import time
from collections import Counter
from multiprocessing import Pool
import tout as T

CHAUD = ("palmier", "bambou", "teck", "ébène")


def un(g):
    t = time.time()
    mo = T.monde(g, 8000, k=1.0)
    R = [(f.an, f.peuple, f.texte) for f in mo.faits if f.genre == "destin" and "[" in f.texte and "tiennent une part" in f.texte]
    U = [(f.peuple, any(w in f.texte for w in CHAUD)) for f in mo.faits if f.genre == "usage" and f.peuple in ("Forêt froide", "Chênes")]
    return g, R, U, {n: (q.pop * 5, T.photo(mo, q)["ville"]) for n, q in mo.peuples.items()}, time.time() - t


if __name__ == "__main__":
    n = int((sys.argv + ["4"])[1])
    with Pool(min(4, n), maxtasksperchild=1) as p:
        Z = p.map(un, range(21, 21 + n), chunksize=1)
    C = Counter()
    for z in Z:
        for an, q, t in z[1]:
            C[t.split("[")[1][:-1].split(" : ")[0]] += 1
    print("causes", C.most_common(30))
    print("qui", Counter((t.split(" tiennent")[0][8:], q) for z in Z for an, q, t in z[1]).most_common())
    print("bois chauds au froid", Counter(u for z in Z for u in z[2]))
    for n in T.MONDE: print(n, [(round(z[3][n][0]), z[3][n][1]) for z in Z])
    print([round(z[4]) for z in Z])
