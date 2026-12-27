"""LA POUDRE CHANGE-T-ELLE VRAIMENT LE PAYS ? Six suites avec elle, six sans, pour les 24 cas. On prend la moyenne des 600
dernieres annees (un pouvoir qui tombe juste a la fin ne trompe plus), et on ne retient qu'un ecart de plus de quatre fois
l'erreur : avec pres de deux cents comparaisons, un seuil plus bas donnerait plusieurs faux effets. -> confirme_poudre.json"""
import json, math, statistics as st, sys
sys.dont_write_bytecode = True
from multiprocessing import Pool
import tout as T
from memes_poudres import etat
from resume_poudre import MOT

CAS = {"tot": (3000, 1), "leger": (7000, 31), "lourd": (7000, 32)}
N, DUREE = 6, 2500


def une(a):
    quand, nom = a
    an, g = CAS[quand]
    mo = T.monde(g, an)
    out = {}
    for quoi in ("avec", "sans"):
        out[quoi] = []
        for k in range(N):
            L = []

            def voir(m, L=L):
                if m.an > an + DUREE - 600:
                    e = etat(m, nom)
                    L.append([e[c] for c in MOT])
            T.bifurquer(mo, g * 1000 + 17 * k + (0 if quoi == "avec" else 500), an + DUREE, T.montrer_la_poudre(nom) if quoi == "avec" else None, voir)
            out[quoi].append([st.mean(c) for c in zip(*L)])
    r = {}
    for i, c in enumerate(MOT):
        A, B = [x[i] for x in out["avec"]], [x[i] for x in out["sans"]]
        e, se = st.mean(A) - st.mean(B), math.sqrt(st.variance(A) / N + st.variance(B) / N)
        r[c] = [st.mean(A), st.mean(B), e / se if se > 0 else 0.0]
    return quand, nom, r


if __name__ == "__main__":
    J = [(q, n) for q in CAS for n in T.MONDE]
    with Pool(8, maxtasksperchild=1) as p:
        Z = p.map(une, J, chunksize=1)
    json.dump(Z, open("confirme_poudre.json", "w", encoding="utf-8"), ensure_ascii=False)
    for q, n, r in Z:
        print(q, n, {c: (round(a, 2), round(b, 2), round(t, 1)) for c, (a, b, t) in r.items() if abs(t) > 2.5})
