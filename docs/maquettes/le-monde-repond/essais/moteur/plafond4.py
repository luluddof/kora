# -*- coding: utf-8 -*-
"""APRES LE GEL : jusqu'ou la regle POURRAIT separer les pays ? On rejoue des mondes LOCAL (memes parties). Pour le plus grand peuple de chaque pays, on cherche parmi TOUTES les facons que la nature lui permet la meilleure,
avec ses six nombres, puis avec les six nombres des cinq autres pays. Si la meilleure reste la meme, la vie que l'on mene ne pese pas assez."""
import sys, itertools, statistics as st, collections
from mesures4 import *
from raison import NOTES
NOTES_L = NOTES["LOCAL"]
def meilleures(s, k, vie):
    """la meilleure facon pour cette vie, et le tableau (log10 de la taille propre, accord) de toutes les facons permises"""
    v0 = s.vie; s.vie = vie; s._ac = {}; b = None; T = []
    for x in FAC[k]:
        z = ST[s.i, k].get(x)
        if z is None: z = ST[s.i, k][x] = s.statique(x)
        if isinstance(z, str): continue
        u = s.gain(k, z)[1] + s.pli_de(k, x[3]); T.append((math.log10(z[0]), s.accord(z[5])))
        if b is None or u > b[0]: b = (u, x)
    s.vie = v0; s._ac = {}; return b, T
FAC = {k: [(k, b, A, f) for b in BASES[k] for n in (0, 1, 2) for A in itertools.combinations(AIDES[k], n) if b not in A and va_bien((k, b, A, 0)) for f in range(5)] for k in Q4}
ST = collections.defaultdict(dict)
def un(g):
    w = Monde(g, table='LOCAL'); o = []
    while w.an < 6000:
        w.pas()
        if w.an in (3000, 6000):
            ST.clear(); S = {p: max(gens_du_pays(w, p), key=lambda a: (a[1], a[0].i))[0] for p in NP}
            for k in Q4:
                B = {}
                for p, s in S.items():
                    s.refais(); s.situe(); ici, T = meilleures(s, k, s.vie); B[p] = ici[1]; d = max(s.p[k], key=s.p[k].get); u = s.gain(k, s.st[k][d])[1] + s.pli_de(k, d[3]); autres = [meilleures(s, k, S[q].vie)[0][1] for q in NP if q != p]
                    o.append((w.an, k, sim(d, ici[1]), (ici[0] - u) / VAL[k], m(sim(ici[1], y) for y in autres), m(ici[1] == y for y in autres), m(ici[1][1] == y[1] for y in autres), st.pstdev(x for x, _ in T), st.pstdev(y for _, y in T), 10 ** (max(y for _, y in T) - min(y for _, y in T))))
                o.append((w.an, k, 'paires', m(sim(B[p], B[q]) for p, q in C6)))
    return o
if __name__ == '__main__':
    with Pool(int(sys.argv[1])) as p: O = [x for o in p.map(un, range(601, 601 + int(sys.argv[2])), chunksize=1) for x in o]
    for a in (3000, 6000):
        for k in Q4:
            L = [x for x in O if x[0] == a and x[1] == k and x[2] != 'paires']; Q = [x[3] for x in O if x[0] == a and x[1] == k and x[2] == 'paires']; f = lambda i: m(x[i] for x in L)
            print('an %d %-18s | la facon d\'aujourd\'hui ressemble a la meilleure : %.0f ; il manque %.2f de la valeur | meilleure facon avec la vie d\'un AUTRE pays : exactement la meme %.0f %%, meme corps %.0f %%, ressemble %.0f | si chaque pays avait sa meilleure facon, deux pays se ressembleraient de %.0f | ecart type des tailles propres (puissances de dix) %.2f, des accords %.2f' % (a, CHOSES[k], 100 * f(2), f(3), 100 * f(5), 100 * f(6), 100 * f(4), 100 * m(Q), f(7), f(8)))
        L = [x for x in O if x[0] == a and x[2] != 'paires']; print('   an %d, les quatre : meilleure facon inchangee avec la vie d\'un autre pays %.0f %% ; ressemblance plafond entre pays %.0f' % (a, 100 * m(x[5] for x in L), 100 * m(x[3] for x in O if x[0] == a and x[2] == 'paires')))
    # la table repete-t-elle la loi de taille ? effet par effet : taille qu'il apporte contre note
    for k in Q4:
        X = []
        for (q, e), n in NOTES_L.items():
            if q != k: continue
            y = EFF[e].sert[k][1]; x = math.log10(y['m']) if k == SO else math.log10(y['t']) * (.4 if EFF[e].sert[k][0] == 'B' else 1.) if k == CO else -math.log10(y.get('e', 1.)) if k == AC else math.log10(y.get('h', 1.)); X.append((x, n, EFF[e].sert[k][0]))
        for t in 'BA':
            Y = [z for z in X if z[2] == t]
            if len(Y) > 3: print('   la note et la taille, %-18s %s (%d effets) : lien avec' % (CHOSES[k], 'corps' if t == 'B' else 'ajouts', len(Y)), ', '.join('%s %+.2f' % (NOMS[i], st.correlation([z[0] for z in Y], [z[1][i] for z in Y])) if len(set(z[1][i] for z in Y)) > 1 else '%s -' % NOMS[i] for i in range(6)))
