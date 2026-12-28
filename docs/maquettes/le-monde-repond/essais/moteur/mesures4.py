# -*- coding: utf-8 -*-
"""LES MESURES DE LA RAISON LOCALE. mesures4.py jouer G0 G1 dossier variantes... | lire dossier
jouer(), melange(), ressemble(), nouveaute : copies de mesures3.py, sans changement (memes definitions).
Definitions neuves, ecrites AVANT de mesurer :
  LES QUATRE CHOSES = se souvenir, s'accorder, se battre, se faire confiance.
  L1 = ressemblance BRUTE (pas « au-dela du hasard » : c'est ainsi que TAILLE vaut environ 88) entre les melanges de facons de deux pays d'un meme monde, moyenne des quatre choses, des 15 paires, des 20 mondes. Meme pays tenu par le meme peuple :
       garde (l'empire compte). A cote : sans ces paires ; au-dela du hasard ; et entre les facons principales du plus grand peuple de chaque pays.
  L2 = (ressemblance du meme pays dans deux mondes) - (ressemblance de deux pays differents pris dans deux mondes), an 3000, quatre choses, brute. BROUILLE a quatre melanges (monde g : melange g % 4). Pour que les trois variantes se comparent,
       on ne prend partout que les paires de mondes qui ont le meme g % 4 : 40 paires de mondes. A cote : toutes les paires, pour LOCAL et TAILLE. Intervalle a 90 % : on retire au sort les mondes, groupe par groupe.
  L4 = nouveautes (definition de T1) par pays en 6 000 ans, et mondes vivants (quatre peuples ou plus a l'an 6000)."""
import sys, os, pickle, random, time, math, itertools, collections, statistics as st
from multiprocessing import Pool
from monde4 import *
from raison import NOMS
VAR = {'TAILLE': {}, 'LOCAL': dict(table='LOCAL'), 'BROUILLE': dict(table='BROUILLE'), 'LOCAL3': dict(table='LOCAL', pas10=3.), 'LOCAL30': dict(table='LOCAL', pas10=30.), **{'sans_' + n: dict(table='LOCAL', ote=i) for i, n in enumerate(NOMS)}}
Q4 = (SO, AC, BA, CO)
JAL = (1000, 2000, 3000, 4000, 5000, 6000); CRAQUE = {'accord', 'province', 'faim', 'froid', 'mefiance'}; NP = list(PAYS); C6 = list(itertools.combinations(NP, 2))
def gens_du_pays(w, p): return [(s, s.N * s.T[p] / sum(s.T.values())) for s in w.P if s.T.get(p, 0) > 0]
def melange(L, k, p):
    """la part des gens du pays qui fait chaque facon, pour la chose k"""
    o = {}; Z = 0.
    for s, n in L:
        d = s.q[p] if k == MA else s.p[k]; t = sum(d.values()); Z += n
        for x, v in d.items(): o[x] = o.get(x, 0.) + n * v / t
    return {x: v / Z for x, v in o.items()} if Z else {}
def voisines(x):
    """toutes les facons a UN morceau de celle-ci : ce que le temps libre peut essayer"""
    k, b, A, f = x; o = set()
    for g in range(6): o.add((k, b, A, g))
    for c in BASES[k]: o.add((k, c, A, f))
    for i in range(len(A)): o.add((k, b, A[:i] + A[i + 1:], f))
    for e in AIDES[k]:
        if e in A or e == b: continue
        if len(A) < 2: o.add((k, b, tuple(sorted(A + (e,))), f))
        else: o.add((k, b, tuple(sorted((A[0], e))), f)); o.add((k, b, tuple(sorted((A[1], e))), f))
    o.discard(x); return sorted(y for y in o if y[1] not in y[2])
def puits(s, eu, p):
    """pourquoi rien de neuf : les facons a un morceau de la principale, rangees une par une (part de chaque sorte)"""
    c = collections.Counter()
    for k in range(8):
        d = s.q[p] if k == MA else s.p[k]; x = max(d, key=d.get)
        for y in voisines(x):
            if not va_bien(y): continue
            z = s.statique(y)
            if isinstance(z, str): c['non : ' + z.split()[0]] += 1; continue
            if y in eu[k]: c['deja eue'] += 1; continue
            f = y[3]; V = VAL[k]
            if k == MA:
                if not z[0].get(p): c['non : pays'] += 1; continue
                u = s.gain_ici(z, p, s.Uq[p][1])[1] + s.pli_de(k, f) - s.Uq[p][0] if p in s.Uq else 0.
            else: u = s.gain(k, z)[1] + s.pli_de(k, f) - s.Um[k]
            c['moins bonne' if u < 0 else 'a peine meilleure' if u < .04 * V else 'meilleure'] += 1
    return dict(c)
def photo(w, eu):
    o = {}; Z = sum(s.N for s in w.P); M_ = {}
    for p in NP:
        L = gens_du_pays(w, p)
        if not L: o[p] = None; continue
        s = max(L, key=lambda a: (a[1], a[0].i))[0]; mel = [melange(L, k, p) for k in range(8)]; n = sum(a for _, a in L)
        o[p] = dict(n=n, i=s.i, N=s.N, T=sum(s.T.values()), C=list(s.C), K=list(s.K), mel=mel, dom=[max(d, key=d.get) for d in [s.q[p]] + s.p[1:]], caps=list(s.caps), ok=[e for e in range(NE) if s.bute(e) is None], xm=s.xm, pli=list(s.pli), vie=s.vie, peuples=sorted(((round(a), q.i, q.N, q.vie, [max(q.p[k], key=q.p[k].get) for k in range(4, 8)], [q.accord((k, *max(q.p[k], key=q.p[k].get)[1:3])) if w.table else 0. for k in range(4, 8)]) for q, a in L), reverse=True)[:12], np=len(L), puits=puits(s, eu[p], p), mat={EFF[e].nom: s.M[EFF[e].mat, EFF[e].mats][1] for e in range(NE) if EFF[e].mat})
        for k in range(8):
            for x, v in mel[k].items(): M_[p, x] = v * n / Z / 8
    return dict(pays=o, monde=M_, n=len(w.P), Z=Z, gens={s.i: s.N for s in w.P})
def jouer(a):
    v, g, d = a; f = '%s/%s_%d.pk' % (d, v, g)
    if os.path.exists(f): return
    a = VAR[v]; un = 2 * (g % 6); t0 = time.time(); tb = a.get('table'); w = Monde(g, table=tb + str(g % 4) if tb == 'BROUILLE' else tb, pas10=a.get('pas10', 10.), ote=a.get('ote'))
    dep = {(k, NUM[n], (), 0) for k, L in DEPART.items() for n, _ in L} | {(CH, NUM['le bois brûle'], (PEAU,), 0)}; vu = {p: {x: 0 for x in dep} for p in NP}; vu1 = {p: set(dep) for p in NP}; corps = {p: {x[:2] for x in dep} for p in NP}; prin = {p: [None] * 8 for p in NP}; eu = {p: [{x for x in dep if x[0] == k} for k in range(8)] for p in NP}
    ev = []; serie = []; barres = {p: {} for p in NP}; ph = {}; nc = 0; att = []; T4 = []; r4 = random.Random(g * 7 + 1); pas = 0
    while w.an < 6000:
        pas += len(w.P); w.pas(); an = w.an
        for c in w.conquetes[nc:]:
            q = [s for s in w.P if s.i not in (c['s'], c['v'])]; t = r4.choice(q) if q else None; c['tem'] = [[x for x, y in e.items() if y >= .15] for e in t.p] if t else [[]] * 8; att.append(c)
        nc = len(w.conquetes)
        while att and an >= att[0]['an'] + 100:
            c = att.pop(0); s = w.par_id[c['s']]; viv = not s.mort
            def sert(L, plus): return [(k, x, round(s.p[k][x], 2)) for k in (AC, SO, PO, CO) for x in L[k] if x not in c['avant'][k] and s.p[k].get(x, 0) >= max(.15, plus)] if viv else []
            T4.append(dict(an=c['an'], s=c['s'], v=c['v'], ps=c['ps'], pv=c['pv'], cause=c['cause'], fois=c['fois'], a=c['a'], doux=c['doux'], vit=viv, neuf=any(x not in c['avant'][k] for k in (AC, SO, PO, CO) for x in c['du_v'][k]), sert=sert(c['du_v'], 0), severe=sert(c['du_v'], c['a'] + .05), tem=sert(c['tem'], 0)))
        if an % 20 == 0:
            for p in NP:
                L = gens_du_pays(w, p)
                if not L: continue
                g1 = max(L, key=lambda a: (a[1], a[0].i))[0]
                for k in range(8):
                    if s_ok(g1) and g1.C[k] >= 1000 and (k, 1000) not in barres[p]: barres[p][k, 1000] = an
                    if s_ok(g1) and g1.C[k] >= 10000 and (k, 10000) not in barres[p]: barres[p][k, 10000] = an
                    m = melange(L, k, p)
                    for x, y in m.items():
                        if y < .05: continue
                        if y >= .15:
                            if x not in vu[p]:
                                s = max(L, key=lambda a: (a[1] * (a[0].q[p] if k == MA else a[0].p[k]).get(x, 0), a[0].i))[0]; so = s.src.get(x, '?'); q = prin[p][k]; fois = 1.
                                if q and x in s.st[k]:
                                    z = s.st[k].get(q) or s.statique(q); fois = 99. if isinstance(z, str) else s.st[k][x][0].get(p, 0.) / max(1e-9, z[0].get(p, 0.)) if k == MA else s.x_de(k, z, *s.ici) / max(1e-12, s.x_de(k, s.st[k][x], *s.ici))
                                ev.append(('b' if so == 'reste' else 'n', an, p, k, x, so, fois, x[:2] not in corps[p], bool(q) and q[3] != x[3], s.i, int(s.N))); corps[p].add(x[:2]); eu[p][k].add(x)
                            elif an - vu[p][x] >= 100: ev.append(('r', an, p, k, x))
                        if x in vu[p] or y >= .15: vu[p][x] = an
                    if m: prin[p][k] = max(m, key=lambda x: (m[x], x))
                    for s, _ in L:
                        if s.T[p] >= .1 * SURFACE[p]:
                            for x, y in (s.q[p] if k == MA else s.p[k]).items():
                                if y >= .15 and x not in vu1[p]: vu1[p].add(x); ev.append(('N' if s.src.get(x) != 'reste' else 'B', an, p, k, x))
        if an % 100 == 0: serie.append((an, {p: sum(n for _, n in gens_du_pays(w, p)) for p in NP}, len(w.P), {p: w.libre[p] / SURFACE[p] for p in NP}, {p: max([s.N for s, _ in gens_du_pays(w, p)] or [0]) for p in NP}))
        if an in JAL: ph[an] = photo(w, eu)
    G = lambda an: max(ph[an]['gens'], key=lambda i: (ph[an]['gens'][i], i)) if ph[an]['gens'] else None
    tous = w.P + w.morts; o = dict(ev=ev, serie=serie, barres=barres, ph=ph, T4=T4, grand={a: G(a) for a in JAL}, chutes=[(s.i,) + c for s in tous for c in s.chutes], fins=collections.Counter(s.fin[1] if isinstance(s.fin[1], str) else s.fin[1][0] for s in w.morts), nb=dict(guerres=w.guerres, ratees=w.defaites, prises=w.prises, soumis=w.soumis, scissions=w.scissions, colons=w.colons, borne=w.borne, peuples=w.n),
        craque=collections.Counter(x[2] for s in tous for x in s.dits if x[1] == 'craque'), non=sum((collections.Counter(s.non) for s in tous), collections.Counter()), essais=sum(s.essais for s in tous), vus=sum(s.vus for s in tous), dits={s.i: (s.ne, s.pays, s.mere, s.fin, s.dits) for s in tous} if v in ('TAILLE', 'LOCAL', 'BROUILLE') else None, sec=time.time() - t0, pas=pas)
    pickle.dump(o, open(f + '.tmp', 'wb')); os.replace(f + '.tmp', f)
def s_ok(s): return bool(s.st[0])

# ------------------------------------------------------------ LIRE
def m(x): x = list(x); return sum(x) / len(x) if x else float('nan')
def boot(G, f, n=1000):
    r = random.Random(3); L = sorted(x for x in (f([r.choice(G) for _ in G]) for _ in range(n)) if x == x); return (L[int(.05 * n)], L[int(.95 * len(L)) - 1]) if len(L) > 20 else (float('nan'),) * 2
_s = {}
def sim(x, y):
    q = _s.get((x, y))
    if q is None: a = {x[1], *x[2]}; b = {y[1], *y[2]}; q = _s[x, y] = .8 * len(a & b) / len(a | b) + .2 * (x[3] == y[3])
    return q
def noyau(A, B): return sum(v * u * sim(x, y) for x, v in A.items() for y, u in B.items())
def ressemble(A, B, k): return noyau(A[k], B[k]) / math.sqrt(noyau(A[k], A[k]) * noyau(B[k], B[k]))
def au_sort(P, k, r):
    ok = set(P['ok']); n = len(P['dom'][k][2]); B = [e for e in BASES[k] if e in ok]; A = [e for e in AIDES[k] if e in ok]
    for _ in range(40):
        b = r.choice(B); c = tuple(sorted(r.sample(A, min(n, len(A)))))
        if b not in c and va_bien((k, b, c, 0)): break
    else: c = ()
    F = [f for f in range(6) if all(P['caps'][CAPS.index(a)] >= v for a, v in FORMES[f][6].items())]; return (k, b, c, r.choice(F))
def hasard(P, Q, k, r, n=10): return m(sim(au_sort(P, k, r), au_sort(Q, k, r)) for _ in range(n))

def charge(d, V=None):
    R = collections.defaultdict(dict)
    for f in sorted(os.listdir(d)):
        if f.endswith('.pk'):
            v, g = f[:-3].rsplit('_', 1)
            if V is None or v in V: R[v][int(g)] = pickle.load(open('%s/%s' % (d, f), 'rb'))
    return R
def l1(R, G, a, K=Q4, seul=False):
    """par monde : la moyenne des paires de pays ; rend {monde: (somme, nombre)} pour pouvoir retirer les mondes au sort"""
    o = {}
    for g in G:
        P = R[g]['ph'][a]['pays']; X = [m(ressemble(P[p]['mel'], P[q]['mel'], k) for k in K) for p, q in C6 if P[p] and P[q] and not (seul and P[p]['i'] == P[q]['i'])]; o[g] = (sum(X), len(X))
    return o
moy = lambda o: (lambda G: 100 * sum(o[g][0] for g in G) / max(1, sum(o[g][1] for g in G)))
def l2_table(R, G, a, K=Q4, tout=False):
    """{(g, h): (somme meme pays, n, somme pays differents, n)}"""
    o = {}
    for g, h in itertools.combinations(G, 2):
        if g % 4 != h % 4 and not tout: continue
        A, B = R[g]['ph'][a]['pays'], R[h]['ph'][a]['pays']; S = []; D = []
        for p in NP:
            for q in NP:
                if A[p] and B[q]: (S if p == q else D).append(m(ressemble(A[p]['mel'], B[q]['mel'], k) for k in K))
        o[g, h] = (sum(S), len(S), sum(D), len(D))
    return o
def l2_val(T, L=None):
    x = [0.] * 4
    for q in (L if L is not None else T):
        for i in range(4): x[i] += T[q][i]
    return 100 * x[0] / x[1], 100 * x[2] / x[3]
def l2_boot(T, G, n=1000):
    r = random.Random(4); gr = [[g for g in G if g % 4 == j] for j in range(4)]; o = []
    for _ in range(n):
        L = []
        for H in gr:
            c = [r.choice(H) for _ in H]; L += [(min(x, y), max(x, y)) for x, y in itertools.combinations(c, 2) if x != y]
        if L: a, b = l2_val(T, L); o.append(a - b)
    o.sort(); return o[int(.05 * len(o))], o[int(.95 * len(o)) - 1]
def lire(d):
    R = charge(d); V = [v for v in VAR if v in R]; G = sorted(set.intersection(*(set(R[v]) for v in V))); r = random.Random(5); print('graines', G[0], 'a', G[-1], ':', len(G), 'mondes ;', ', '.join(V))
    print('\nL1. RESSEMBLANCE BRUTE des quatre choses entre deux pays du meme monde [intervalle a 90 %]')
    for v in V:
        for a in (1000, 3000, 6000):
            T = l1(R[v], G, a); lo, hi = boot(G, moy(T)); S = l1(R[v], G, a, seul=True); P = lambda g: R[v][g]['ph'][a]['pays']; H = [m(hasard(P(g)[p], P(g)[q], k, r) for k in Q4) for g in G for p, q in C6 if P(g)[p] and P(g)[q]]; h = 100 * m(H); X = moy(T)(G)
            do = 100 * m(m(sim(P(g)[p]['dom'][k], P(g)[q]['dom'][k]) for k in Q4) for g in G for p, q in C6 if P(g)[p] and P(g)[q]); co = [100 * m(ressemble(P(g)[p]['mel'], P(g)[q]['mel'], k) for g in G for p, q in C6 if P(g)[p] and P(g)[q]) for k in Q4]
            print('  %-9s an %d : %.1f [%.1f a %.1f] | sans les paires d\'un meme peuple %.1f (paires d\'un meme peuple : %.0f %%) | au-dela du hasard %.1f | facons principales %.1f | %s' % (v, a, X, lo, hi, moy(S)(G) if sum(S[g][1] for g in G) else float('nan'), 100 * (1 - sum(S[g][1] for g in G) / sum(T[g][1] for g in G)), 100 * (X - h) / (100 - h), do, ', '.join('%s %.0f' % (CHOSES[k], x) for k, x in zip(Q4, co))))
    print('\nL2. LE MEME PAYS DANS DEUX MONDES contre DEUX PAYS DIFFERENTS DANS DEUX MONDES (paires de mondes au meme melange)')
    for v in V:
        for a in (3000, 6000):
            T = l2_table(R[v], G, a); x, y = l2_val(T); lo, hi = l2_boot(T, G); ch = []
            for k in Q4: p, q = l2_val(l2_table(R[v], G, a, (k,))); ch.append('%s %.0f - %.0f = %+.0f' % (CHOSES[k], p, q, p - q))
            t = l2_val(l2_table(R[v], G, a, tout=True)) if v != 'BROUILLE' and a == 3000 else None
            print('  %-9s an %d : meme pays %.1f, pays differents %.1f, ECART %.1f [%.1f a %.1f] | %s%s' % (v, a, x, y, x - y, lo, hi, ' ; '.join(ch), ' | toutes les paires de mondes : %.1f' % (t[0] - t[1]) if t else ''))
    print('\nL4. NOUVEAUTES par pays, par 1000 ans, et mondes vivants')
    for v in V:
        t = [sum(e[0] == 'n' and z * 1000 < e[1] <= z * 1000 + 1000 for g in G for e in R[v][g]['ev']) / len(G) / 6 for z in range(6)]; n = lambda H: sum(e[0] == 'n' for g in H for e in R[v][g]['ev']) / len(H) / 6; lo, hi = boot(G, n); q = [sum(e[0] == 'n' and e[3] in Q4 for g in G for e in R[v][g]['ev']) / len(G) / 6, sum(e[0] == 'r' for g in G for e in R[v][g]['ev']) / len(G) / 6]
        N = [R[v][g]['ph'][6000]['n'] for g in G]; N3 = [R[v][g]['ph'][3000]['n'] for g in G]
        print('  %-9s %s total %.1f [%.1f a %.1f] ; des quatre choses %.1f ; reprises %.1f | mondes vivants %d sur %d ; peuples a 3000 mediane %d (%d a %d), a 6000 %d (%d a %d) ; milliers de gens a 3000 %.0f, a 6000 %.0f ; borne %.0f ; guerres %.0f' % (v, ' '.join('%5.1f' % x for x in t), sum(t), lo, hi, *q, sum(x >= 4 for x in N), len(G), st.median(N3), min(N3), max(N3), st.median(N), min(N), max(N), m(R[v][g]['ph'][3000]['Z'] for g in G) / 1000, m(R[v][g]['ph'][6000]['Z'] for g in G) / 1000, m(R[v][g]['nb']['borne'] for g in G), m(R[v][g]['nb']['guerres'] for g in G)))
    print('\nTEMPS : %.1f s par monde (LOCAL), %.1f (TAILLE)' % (m(R['LOCAL'][g]['sec'] for g in G), m(R['TAILLE'][g]['sec'] for g in G)) if 'TAILLE' in R and 'LOCAL' in R else '')
if __name__ == '__main__':
    if sys.argv[1] == 'jouer':
        g0, g1, d = int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]; os.makedirs(d, exist_ok=True); L = [(v, g, d) for v in sys.argv[5:] for g in range(g0, g1 + 1)]; t = time.time()
        with Pool(7) as p:
            for i, _ in enumerate(p.imap_unordered(jouer, L, chunksize=1)):
                if i % 20 == 19 or i + 1 == len(L): print(i + 1, '/', len(L), time.strftime('%H:%M:%S'), '%.0f s' % (time.time() - t), flush=True)
    else: lire(sys.argv[2])
