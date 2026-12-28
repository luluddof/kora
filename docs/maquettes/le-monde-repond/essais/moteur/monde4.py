# -*- coding: utf-8 -*-
"""LE MONDE : la terre partagee ou libre, les voisins, la scission, la guerre, les colonies, la mort, la main du joueur. Aucune regle ne garde un peuple par pays."""
from moteur4 import *
GESTES = ['grandir', 'petit', 'approcher', 'accueillir', 'battre', 'loisir', 'abri', 'reunir']
class Monde:
    def __init__(w, graine, mode='TAILLE', mains=None, essais=1., bruit=None, table=None, pas10=10., ote=None):
        w.table, w.pas10, w.ote = NOTES.get(table), pas10, ote   # LOCAL : None (TAILLE), 'LOCAL' ou 'BROUILLE0..3' ; ote = un des six nombres enleve (apres coup)
        w.graine, w.taille, w.essais, w.an, w.n, w.borne, w.colons = graine, mode != 'SANS', essais, 0, 0, 0, 0; w.tri = mode == 'TAILLE'; w.kappa = KAPPA.get(mode); w.P = []; w.morts = []; w.libre = dict(SURFACE); w.res = {p: [1] for p in PAYS}; w.conquetes = []; w.guerres = w.defaites = w.soumis = w.scissions = w.prises = 0; w.par_id = {}
        r = random.Random(graine * 101 + 3)
        for p in PAYS:
            for _ in (0, 1): w.neuf(p, 80 + 40 * r.random(), 1500.)
        for i, m in (mains or {}).items(): w.par_id[i].main = m
        if bruit is not None: w.par_id[bruit].N += 1
        w.contacts()
        for s in w.P:                                           # chacun part avec assez de terre pour vivre de cueillette et de chasse
            s.refais(); s.situe(); r = s.st[MA]; q = sum(v * r[x][0].get(s.pays, 0) for x, v in s.p[MA].items()); t = max(1500., s.N / (.55 * q)); w.libre[s.pays] -= t - s.T[s.pays]; s.T[s.pays] = t; s.refais(); s.situe()
    def neuf(w, p, N, T):
        T = min(T, w.libre[p]); s = Peuple(w, w.n, p, N, T); w.libre[p] -= T; w.n += 1; w.P.append(s); w.par_id[s.i] = s; return s
    def contacts(w):
        w.res = {p: [s for s in w.P if s.T.get(p, 0) > 0] for p in PAYS}
        for s in w.P:
            V = {}; loin = 1 + .5 * max(0., math.log10(s.Rp / 31))
            def pres(p, n, k):
                L = sorted((v for v in w.res[p] if v is not s), key=lambda v: ((v.x - s.x) ** 2 + (v.y - s.y) ** 2, v.i))[:n]
                for v in L: V[v.i] = max(V.get(v.i, 0.), k)
            for p in sorted(s.T): pres(p, 4, .9)
            for q in PAYS:
                k = CONTACT.get((s.pays, q), 0)
                if k and q not in s.T: pres(q, 2, min(1., k * loin))
            s.v = [(w.par_id[i], V[i]) for i in sorted(V)]
    def meurt(w, s, par):
        s.mort = True; s.fin = (w.an, par); s.N = 0.; s.T = {}; w.P.remove(s); w.morts.append(s); s.dit('fin', par)
        for v in w.P: v.v = [(q, k) for q, k in v.v if q is not s]
    def rend(w, s):
        for p, t in s.T.items(): w.libre[p] += t
    def detache(w, m, n, T, cause):
        """un peuple neuf sort du peuple m avec n personnes et les terres T : memes facons, memes habitudes"""
        if len(w.P) >= BORNE: w.borne += 1; return None
        p = max(T, key=lambda p: (T[p], p)); s = Peuple(w, w.n, p, n, 0.); w.n += 1; s.T = dict(T); f = n / m.N; r = random.Random(w.graine * 13 + s.i); s.x = borne(m.x + .25 * (r.random() - .5), 0, 1); s.y = borne(m.y + .25 * (r.random() - .5), 0, 1); s.mere = m.i
        s.E = {e: [h[0] * f if e not in DEBUT else 1., h[1]] for e, h in m.E.items()}; s.p = [dict(d) for d in m.p]; s.q = {p: dict(m.q[p]) for p in T if p in m.q}; s.src = dict(m.src); s.caps = list(m.caps); s.B = m.B; s.pli = list(m.pli); s.K = list(m.K); s.Rp = m.Rp; s.paix = w.an + 40; m.paix = max(m.paix, w.an + 40)
        for q, t in T.items():
            if q in m.T: m.T[q] = max(0., m.T[q] - t)
        m.T = {q: t for q, t in m.T.items() if t > 1.}; m.N -= n; m.perd(cause, n); w.P.append(s); w.par_id[s.i] = s; s.refais(); s.situe(); m.refais(); m.situe(); s.v = [(m, .9)] + m.v[:4]; m.v = [(s, .9)] + m.v; m.dit('part', s.i, int(n), cause, p); s.dit('naissance', m.i, int(n), cause); return s
    def pas(w):
        an = w.an; pas = an // PAS
        if pas % 5 == 0: w.contacts()
        if pas % 2 == 0 and an:
            w.la_main(); w.faire_la_guerre()
        for s in list(w.P):
            if s.mort: continue
            r = random.Random(w.graine * 1000003 + an * 1009 + s.i * 7919); s.pas(r)
            if s.N < 25:                                        # trop peu pour vivre seuls : les derniers rejoignent un voisin, leur terre redevient libre
                v = next((v for v, _ in s.v if not v.mort), None); w.rend(s)
                if v and s.N > 1: v.recoit(s, s.N)
                w.meurt(s, 'eteint'); continue
            w.scinder(s, r); w.partir(s, r); s.chute()
        w.an += PAS
    def scinder(w, s, r):
        a = max(0., 2 * s.t[AC] - 1); T = sum(s.T.values()); loin = [p for p in sorted(s.T) if p != s.pays and s.T[p] > 300] if len(s.T) > 1 else []
        if loin and s.N > 200 and r.random() < .15 * max(0., 2 * s.t[PO] - 1):              # la province lointaine
            p = r.choice(loin); w.scissions += w.detache(s, s.N * min(.6, s.T[p] / T), {p: s.T[p]}, 'province') is not None; return
        if s.N >= 60 and r.random() < .25 * a:
            f = .2 + .3 * r.random()
            if loin and r.random() < .6: p = r.choice(loin); t = {p: s.T[p]}; f = borne(s.T[p] / T, .1, .6)
            else: t = {p: x * f for p, x in s.T.items()}
            w.scissions += w.detache(s, s.N * f, t, 'accord') is not None
    def partir(w, s, r):
        """des colons : quand tout est plein ici, un groupe part vers un pays touche ou il reste de la terre libre"""
        if s.xm < .75 or s.N < 150 or s.geste == 'petit' or any(w.libre[p] > 100 for p in s.T): return
        c = [q for q in PAYS if CONTACT.get((s.pays, q), 0) and q not in s.T and w.libre[q] > 500]
        if c and r.random() < .1: q = r.choice(c); t = min(1500., w.libre[q]); w.libre[q] -= t; n = w.detache(s, min(.1 * s.N + 30, 300.), {q: t}, 'colons'); w.colons += n is not None; w.libre[q] += 0 if n else t
    # ------------------------------------------------------------ LA GUERRE
    def faire_la_guerre(w):
        r = random.Random(w.graine * 97 + w.an * 13 + 5)
        for s in sorted(w.P, key=lambda s: (r.random(), s.i)):
            if s.mort or s.paix > w.an or s.geste == 'petit': continue
            f = s.force()[0]; best = None; ds = s.N / sum(s.T.values())
            for v, k in s.v:
                if v.mort or k < .3 or v.paix > w.an: continue
                fv, d = v.force(); a = f * k ** .5 / (fv * d + 1e-6); dv = v.N / sum(v.T.values()); b = max(0., s.xm - .55) * min(1.5, ds / dv) ; c = 'la terre'
                if s.manque and any(PAYS[v.pays].get(z, 0) >= 1 for z in SOURCES[s.manque]) and b < .25: b = .25; c = 'une matière'
                if s.t[CH] > .5 and v.B * PAYS[v.pays]['bois'] > 1.5 * s.B * PAYS[s.pays]['bois'] and b < .3: b = .3; c = 'le bois'
                e = a * math.exp(r.gauss(0, .2)); u = b * min(e, 4.) if e > 1.2 else 0.
                if s.geste == 'battre' and s.cible is v: u = max(u, e)
                if u > 0 and (best is None or u > best[0]): best = (u, v, a, c, b, e)
            if best is None: continue
            u, v, a, c, b, e = best; h = 1 + .6 * s.pli[3] - .5 * s.pli[1]
            if r.random() < (.35 * b * h if s.geste != 'battre' else .9): w.bataille(s, v, a, c, e, r)
    def bataille(w, s, v, a, c, e, r):
        an = w.an; w.guerres += 1; s.paix = an + 30; v.paix = an + 20; doux = e > 5 and v.N < .3 * s.N and r.random() < .6; N0, V0 = s.N, v.N
        if not doux:
            a *= math.exp(r.gauss(0, .5))
            if a <= 1: w.defaites += 1; s.perd('bataille', .06 * s.N); v.perd('guerre', .03 * v.N); s.N *= .94; v.N *= .97; s.dit('defaite', v.i, c, int(V0)); v.dit('repousse', s.i, c, int(N0)); return
            s.perd('guerre', .03 * s.N); s.N *= .97; part = min(1., .15 + .3 * math.log2(a))
        else: part = 1.; w.soumis += 1
        if v.N * (1 - part) < 40: part = 1.
        avant = [dict(d) for d in s.p]; du_v = [max(d, key=d.get) for d in v.p]; aux_v = [dict(d) for d in v.p]; g = v.N * part; mort = 0. if doux else .10 * g; v.N -= mort; fuite = 0. if doux else .25 * g; reste = g - mort - fuite; N1 = s.N; n = s.N + reste
        t = {p: x * part for p, x in v.T.items()}
        f = [q for q, k in v.v if q is not s and not q.mort]
        if fuite > 1 and f: q = r.choice(f); q.recoit(v, fuite); q.dit('refugies', v.i, int(fuite))
        else: reste += fuite
        for p, x in t.items(): s.T[p] = s.T.get(p, 0.) + x
        s.recoit(v, min(reste, v.N), t); s.situe()
        if part < 1: v.T = {p: x * (1 - part) for p, x in v.T.items()}; v.perd('guerre', V0 - v.N); v.refais()
        w.prises += 1; s.dit('conquete', v.i, v.pays, c, int(N1), int(V0), round(part, 2), int(s.N)); v.dit('vaincu', s.i, c, round(part, 2), int(V0))
        w.conquetes.append(dict(an=an, s=s.i, v=v.i, ps=s.pays, pv=v.pays, cause=c, fois=s.N / N0, a=reste / s.N, avant=[{x: y for x, y in d.items() if y >= .05} for d in avant], du_v=[[x for x, y in d.items() if y >= .15] for d in aux_v], doux=doux))
        if part >= 1: w.meurt(v, ('avale', s.i))
    # ------------------------------------------------------------ LA MAIN DU JOUEUR : la taille et les rencontres, jamais une technique
    def la_main(w):
        for s in list(w.P):
            if s.main is None or s.mort: continue
            r = random.Random(w.graine * 211 + w.an * 17 + s.i); vs = [v for v, k in s.v if not v.mort and k >= .3]; s.cible = None
            if s.main == 'hasard': s.geste = r.choice(GESTES); s.cible = r.choice(vs) if vs else None
            else:                                               # il lit le peigne : huit barres et un trait
                bas = [k for k in range(8) if s.C[k] < s.N and k != MA]; k = min(bas, key=lambda k: s.C[k]) if bas else None
                mieux = [v for v in vs if k is not None and v.C[k] > 1.5 * s.C[k]]; petits = [v for v in vs if v.N < .5 * s.N and v.pays in s.T]
                if s.C[AC] < .6 * s.N and not mieux: s.geste = 'petit' if s.xm < .8 else 'loisir'
                elif mieux: s.geste = 'approcher'; s.cible = max(mieux, key=lambda v: (v.C[k], v.i))
                elif k is None and petits and s.C[CO] > 1.3 * s.N and s.C[AC] > 1.3 * s.N: s.geste = 'reunir'; s.cible = max(petits, key=lambda v: (v.N, v.i))
                elif k is None and vs and s.C[BA] > s.N and s.C[AC] > 1.5 * s.N and s.xm > .5 and s.paix <= w.an:
                    v = min(vs, key=lambda v: (v.force()[0] * v.force()[1], v.i)); s.geste, s.cible = ('battre', v) if s.force()[0] > 1.6 * v.force()[0] * v.force()[1] else ('grandir', None)
                else: s.geste = 'grandir' if k is None and s.xm < .9 else 'loisir'
            g, v = s.geste, s.cible
            if g == 'approcher' and v and all(q is not v for q, _ in s.v): s.v.append((v, .5))
            if g == 'accueillir' and vs and s.K[CO] > .4:
                for v in vs:
                    if max(v.t[AC], v.t[CO], 1 - tient(v.xm)) > .5 and v.N > 60: n = .04 * v.N; v.perd('depart', n); s.recoit(v, n); s.dit('accueille', v.i, int(n))
            if g == 'reunir' and v and not v.mort and v.pays in s.T and v.N < .5 * s.N and v.main is None and r.random() < .6 * s.K[CO] * s.K[AC]:
                s.dit('reunit', v.i, int(v.N))
                for p, x in v.T.items(): s.T[p] = s.T.get(p, 0.) + x
                s.recoit(v, v.N, dict(v.T)); s.situe(); w.meurt(v, ('reuni', s.i))
SOURCES = {'dur': ('pierre', 'cuivre', 'fer', 'volcan'), 'souple': ('fibre', 'gibier', 'betes'), 'tient': ('cuivre', 'fer', 'etain', 'betes', 'gibier'), 'feu': ('argile', 'pierre'), 'etanche': ('bois', 'gibier', 'sable', 'cuivre'), 'leger': ('fibre', 'bois'), 'chaud': ('betes', 'gibier')}
def _chute(s):
    """a-t-on perdu 30 % de ses gens relies en moins de 100 ans ? a cause de quoi ?"""
    s.hist.append(s.N); s.hist = s.hist[-10:]; h = max(s.hist)
    if s.N < .7 * h:
        an = s.w.an; d = {}
        for a, c, n in s.pertes:
            if a > an - 100: d[c] = d.get(c, 0.) + n
        c = max(d, key=d.get) if d else '?'; s.chutes.append((an, c, h, s.N, {x: round(y) for x, y in d.items()}, s.pays)); s.dit('chute', c, int(h), int(s.N)); s.hist = [s.N]
    if len(s.pertes) > 60: s.pertes = [x for x in s.pertes if x[0] > s.w.an - 100]
Peuple.chute = _chute
