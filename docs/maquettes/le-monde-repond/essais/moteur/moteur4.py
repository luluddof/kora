# -*- coding: utf-8 -*-
"""MOTEUR 4 = moteur 3 + LA RAISON LOCALE (raison.py), rien d'autre. Cherchez « LOCAL » : ce sont les seules lignes neuves. LE MOTEUR DE « GRANDIR ». Un pas = 10 ans. mode = 'TAILLE' (une facon de faire tient jusqu'a une taille) ou 'SANS' (elle donne le meme gain a toutes les tailles : la moyenne de
ce qu'elle donne sur l'escalier) ou 'SANS2' (les choses craquent avec la taille, comme dans TAILLE, mais les gens jugent chaque facon par sa moyenne : le tri ignore la taille). Une facon de faire = (chose, corps, ajouts, qui tient l'outil) ; la matiere est la meilleure que l'on a, elle se calcule."""
import math, random, json, os
from nature3 import *
from raison import NOTES, REPAS, OUVERT, EAU_MANGE, FLOTTE, coefs
PAS, BORNE = 10, 400                                            # dix ans ; borne technique : peuples au plus dans le monde (w.borne compte les fois ou elle sert)
def tient(x): return 1. / (1. + x * math.sqrt(x))               # la part de la chose que l'on a quand on est x fois la taille ou elle tient (la moitie a x = 1)
ESC = [(10 ** (2 + j / 2), .05 * 10 ** (.3 * j)) for j in range(11)]          # l'escalier : de 100 a 10 000 000 de gens, de 0,05 a 50 par km2
ESC = [(n, d, math.sqrt(n / d / math.pi)) for n, d in ESC]
GRAND_ESC = sum(max(0., .4 * math.log10(n / 300)) for n, _, _ in ESC) / len(ESC)
_f = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'kappa.json')
KAPPA = json.load(open(_f)) if os.path.exists(_f) else {'SANS': [1.] * 8}     # SANS seulement : autant de malheurs en moyenne que TAILLE (calibre.py, graines 1 a 6)
DEPART = {MA: [('la plante sauvage se cueille', .5), ('la bête se guette et se frappe', .5)], CH: [('le bois brûle', 1.)], PO: [('le dos porte', 1.)], FA: [('la pierre éclate en lame', 1.)], SO: [('la voix répète', 1.)],
          AC: [('le cercle se parle', 1.)], BA: [('la lance frappe', 1.)], CO: [('on se fie au visage connu', 1.)]}
DEBUT = {e.n for e in EFF if e.debut}; PEAU = NUM['la peau garde la chaleur du corps']
_va = {}
def va_bien(w):
    r = _va.get(w)
    if r is None: r = _va[w] = va(w[0], w[1], w[2])
    return r
def borne(x, a, b): return a if x < a else b if x > b else x
def tire(d, r):
    """une cle tiree selon son poids"""
    x = r.random() * sum(d.values())
    for k, v in d.items():
        x -= v
        if x <= 0: return k
    return k
REQ = sorted({(e.mat, e.mats) for e in EFF if e.mat}, key=repr)

class Peuple:
    def __init__(s, w, i, pays, N, T):
        s.w, s.i, s.pays, s.N, s.T = w, i, pays, float(N), {pays: float(T)}; r = random.Random(w.graine * 7919 + i * 31 + 5); s.x, s.y = r.random(), r.random()
        s.E = {e: [1., 0.] for e in sorted(DEBUT)}; s.p = [{} for _ in range(8)]; s.st = [{} for _ in range(8)]; s.src = {}
        for k, L in DEPART.items():
            for nom, v in L: s.p[k][k, NUM[nom], (), 0] = v
        s.p[CH] = {(CH, NUM['le bois brûle'], (PEAU,), 0): 1.}; s.q = {pays: dict(s.p[MA])}; s.Uq = {}                 # q : manger se juge pays par pays (un empire ne vit pas de la maree dans la steppe)
        s.caps = [1.] * 5; s.B = 1.; s.pli = [1., 0, 0, 0, 0, 0]; s.K = [.8] * 8; s.t = [.2] * 8; s.C = [100.] * 8; s.Um = [0.] * 8; s.Rp = 31.; s.xm = .5; s.feu = 0.; s.fatigue = .5; s.paix = 0; s.mort = False; s.manque = None; s.vus = 0
        s.v = []; s.dits = []; s.hist = [s.N]; s.pertes = []; s.chutes = []; s.casse = [False] * 8; s.main = None; s.geste = None; s.cible = None; s.ne = w.an; s.mere = None; s.fin = None; s.x = s.x; s.apport = {}; s.essais = 0; s.non = {}; s.vie = (.5,) * 6; s._ac = {}      # LOCAL : les six nombres de la vie, entre 0 et 1
    def dit(s, q, *a): s.dits.append((s.w.an, q) + a)
    def perd(s, cause, n):
        if n > 0: s.pertes.append((s.w.an, cause, n))
    # ------------------------------------------------------------ CE QUE LA NATURE REPOND
    def bute(s, e):
        """rien si l'effet marche ici ; sinon ce qui manque"""
        r = s.bu.get(e, 0)
        if r != 0: return r
        x = EFF[e]; r = None
        for c, v in x.besoin.items():
            if s.caps[CAPS.index(c)] < v: r = ('cap', c); break
        else:
            for a, v in x.pays.items():
                if (s.P[a] < v) if v >= 0 else (s.P[a] > -v): r = ('pays', a); break
            else:
                if x.mat and s.M[x.mat, x.mats][0] is None: r = ('mat', x.mat[0])
        s.bu[e] = r; return r
    def refais(s):
        """les nombres qui bougent lentement : ce que le pays donne, la chaleur, la force, la finesse, la vitesse, les signes, les matieres, et la taille que tient chaque facon de faire"""
        w = s.w; T = sum(s.T.values())
        if s.T.get(s.pays, 0) <= 0: s.pays = max(s.T, key=lambda p: (s.T[p], p))              # le siege perdu : on gouverne depuis ce qui reste
        s.P = P = dict(PAYS[s.pays])
        for p, t in s.T.items():
            if p != s.pays and t >= .1 * T:
                for a, v in PAYS[p].items():
                    if v > P[a]: P[a] = v
        c = [1.] * 5; g = w.taille
        for k in range(8):
            for x, v in s.p[k].items():
                if v < .1: continue
                d = {}
                for e in (x[1],) + x[2]:
                    n = 1 + .04 * s.E[e][1] if e in s.E else 1.
                    for a, y in EFF[e].donne.items(): d[a] = d.get(a, 0.) + y * n
                for a, y in d.items():
                    q = CAPS.index(a); c[q] = max(c[q], 1 + y + ((max(0., .4 * math.log10(s.N * v / 300 + 1e-9)) if g else GRAND_ESC) if q < 2 else 0.))
        s.caps = [max(a, b - .3) for a, b in zip(c, s.caps)]
        loin = [PAYS[q] for q in PAYS if CONTACT.get((s.pays, q), 0) >= .3 and w.res[q]] if s.Rp >= 100 else []
        src = lambda a: P.get(a, 0) >= .5 or any(q.get(a, 0) >= 1 for q in loin); ici = [(m, d) for m, (d, so, ch) in MATIERES.items() if ch <= s.caps[0] and all(src(a) for a in so)]
        s.M = {}
        for q in REQ:
            (a, v), seul = q; b = (None, '')
            for m, d in ici:
                if d[a] >= v and (seul is None or m in seul) and (b[0] is None or d[a] > b[0]): b = (d[a], m)
            s.M[q] = b
        s.bu = {}; s.idx = {a: sum(PAYS[p][a] * t for p, t in s.T.items()) / T for a in P}; s.froid = sum(PAYS[p]['froid'] * t for p, t in s.T.items()) / T
        s.st[MA] = {}
        for p in [p for p in s.q if p not in s.T]: del s.q[p]
        for p in s.T:
            if p not in s.q: s.q[p] = dict(s.p[MA])
            for x in list(s.q[p]): s.vaut_ici(p, x)
            s.propre_ici(p)
        s.assemble()
        for k in range(1, 8):
            for x in list(s.p[k]):
                z = s.statique(x)
                if isinstance(z, str): s.reste(k, x)
                else: s.st[k][x] = z
            s.propre(k)
    def vaut_ici(s, p, x):
        """cette facon de manger marche-t-elle dans ce pays ? sinon on garde ce qui en marche encore"""
        q = s.q[p]; z = s.st[MA].get(x) or s.statique(x)
        if not isinstance(z, str) and z[0].get(p): s.st[MA][x] = z; return
        v = q.pop(x); _, b, A, f = x; P = PAYS[p]; ok = lambda e: e in s.E and not s.bute(e) and not any((P[a] < v) if v >= 0 else (P[a] > -v) for a, v in EFF[e].pays.items())
        if not ok(b): return
        A = tuple(e for e in A if ok(e))
        for y in ((MA, b, A, f), (MA, b, A, 0)):
            z = s.statique(y)
            if va_bien(y) and not isinstance(z, str) and z[0].get(p):
                if y not in s.p[MA]: s.src[y] = 'reste'
                q[y] = q.get(y, 0.) + v; s.st[MA][y] = z; return
    def propre_ici(s, p):
        q = s.q[p]
        if not q:
            for nom, v in DEPART[MA]:
                x = (MA, NUM[nom], (), 0); q[x] = v; s.st[MA][x] = s.statique(x)
        t = sum(q.values())
        for x in q: q[x] /= t
    def assemble(s):
        """la part de tout le peuple qui mange de chaque facon : chaque pays pese ce qu'il nourrit"""
        C = {p: t * sum(v * s.st[MA][x][0].get(p, 0.) for x, v in s.q[p].items()) + 1e-9 for p, t in s.T.items()}; Z = sum(C.values()); o = {}
        for p in s.T:
            for x, v in s.q[p].items(): o[x] = o.get(x, 0.) + v * C[p] / Z
        s.p[MA] = o; return Z
    def reste(s, k, x):
        """un morceau ne marche plus (oublie, plus assez de chaleur, matiere perdue) : on continue sans lui, si le corps tient encore"""
        v = s.p[k].pop(x); s.st[k].pop(x, None); _, b, A, f = x
        if b not in s.E or s.bute(b): return
        A = tuple(e for e in A if e in s.E and not s.bute(e)); y = (k, b, A, f); z = s.statique(y)
        if isinstance(z, str): y = (k, b, A, 0); z = s.statique(y)
        if isinstance(z, str) or not va_bien(y): return
        if y not in s.p[k]: s.src[y] = 'reste'
        s.p[k][y] = s.p[k].get(y, 0.) + v; s.st[k][y] = z
    def propre(s, k):
        d = s.p[k]
        if not d:
            for nom, v in DEPART[k]:
                x = (k, NUM[nom], (), 0); d[x] = v; s.st[k][x] = s.statique(x)
        t = sum(d.values())
        for x in d: d[x] /= t
    def statique(s, x):
        """les nombres d'une facon de faire pour ce peuple, sans la taille. Rend un mot si la nature ou les mains disent non"""
        k, b, A, f = x; F = FORMES[f]
        for c, v in F[6].items():
            if s.caps[CAPS.index(c)] < v: return 'cap ' + c
        n = 0.; feu = 0.; fixe = F[2]; peine = 0.; val = {}
        for e in (b,) + A:
            y = EFF[e]; r = s.bute(e)
            if r: return r[0] + ' ' + r[1]
            n += s.E[e][1] if e in s.E else 0.; feu += y.feu; fixe += y.F; q = 1 + .08 * (s.M[y.mat, y.mats][0] - y.mat[1]) if y.mat else 1.; i = s.idx[y.fort] if y.fort else None
            for a, m in y.sert[k][1].items():
                if a == 'j': peine += m
                elif a == 'v': val['v'] = max(val.get('v', 0), m)
                elif a == 'n': val['n'] = m * 1.
                elif a == 'e': val['e'] = val.get('e', 1.) * m
                elif e == b:
                    if k == PO and i is not None: m *= (min(i, 5) / 5) ** 1.5
                    elif k == FA and i is not None: m *= min(1.15, .8 + .07 * i)
                    val[a] = m * q
                else: val[a] = val.get(a, 1.) * (1 + (m * q - 1) * (min(1.3, i / 3.5) if i is not None else 1.) if m > 1 else m)
        lv = 1.08 ** (n / (1 + len(A))); g = lv * F[1] ** EXPO[k]; peine = max(1., peine) * F[3]; B = EFF[b]
        if k == MA:                                             # pays par pays : chaque morceau doit y marcher, et il y est plus ou moins bon
            r = {}
            for p in s.T:
                P = PAYS[p]; n = g
                for e in (b,) + A:
                    y = EFF[e]
                    if any((P[a] < v) if v >= 0 else (P[a] > -v) for a, v in y.pays.items()): n = 0.; break
                    m = y.sert[k][1]['r']; q = 1 + .08 * (s.M[y.mat, y.mats][0] - y.mat[1]) if y.mat else 1.
                    n *= m * q * (P[y.fort] / 3 if y.fort else 1.) if e == b else 1 + (m * q - 1) * (min(1.3, P[y.fort] / 3.5) if y.fort else 1.)
                if n > 0: r[p] = n
            if not r: return 'pays'
            v1, v2 = r, 0.
        elif k == CH: v1, v2 = val.get('b', 1.) * g, sum(t * val['s'] * PAYS[p][B.fort] / (5 if B.fort == 'bois' else 3) if B.fort else t * val['s'] for p, t in s.T.items()) / sum(s.T.values()); v2 = (v2, 'bois' in B.tags)
        elif k == PO: v1, v2 = .2 * val['d'] * math.sqrt(g), 0.
        elif k == FA: v1, v2 = 150. * val['p'] ** 4 * g, 0.
        elif k == SO: v1, v2 = 120. * val['m'] ** 3.3 * g, 0.
        elif k == AC: v1, v2 = val['n'] ** (math.log(.4) / math.log(1 - val['e'])) * g, math.pi * (15 * val['v']) ** 2
        elif k == BA: v1, v2 = 330. * val['h'] * g, (val['a'] * lv ** .3, val.get('d', 1.))
        else: v1, v2 = val['t'] * g, 0.
        return (v1, v2, fixe, peine, feu, (k, b, A))
    # ------------------------------------------------------------ LES HUIT LOIS : x = combien de fois on depasse la taille que cette facon tient
    # ------------------------------------------------------------ LOCAL : LA RAISON LOCALE
    def vit(s):
        """les six nombres, avec ce que ce peuple a deja ; jamais le nom d'un pays"""
        T = sum(s.T.values()); D = s.N / T; q = s.p[MA]; cercle = math.pi * s.Rp ** 2
        garde = sum(v * REPAS[x[1]][0] for x, v in q.items())                                  # GARDE = part de ce qui nourrit x ce qui s'en garde un an sous cle (table A)
        libre = sum(t * s.w.libre[p] / SURFACE[p] for p, t in s.T.items()) / T                 # la terre libre a cote
        partir = sum(v * REPAS[x[1]][1] for x, v in q.items()) * (.7 + .3 * libre)             # PARTIR = part de ce qui nourrit x ce qui marche avec nous (table A) x (0,7 ; 1 si tout est libre)
        serres = (math.log10(D) + 1.3) / 3                                                     # SERRES = 0 a 0,05 personne par km2, 1 a 50, en puissances de dix (l'escalier du moteur 3)
        autres = min(sum(k * v.N for v, k in s.v if not v.mort), D * max(0., cercle - T))       # les voisins que l'on touche, au plus ce que contient le cercle ou l'on porte, une fois notre terre otee
        etrangers = autres / (autres + s.N)                                                    # ETRANGERS = les autres / (les autres + nous)
        ouvert = sum(t * OUVERT[p] for p, t in s.T.items()) / T                                # OUVERT = (herbe + pas de bois + pas de pente) / 15, moyenne sur la terre
        eau = .5 * sum(v for x, v in s.p[PO].items() if x[1] in FLOTTE) + .5 * sum(v for x, v in q.items() if x[1] in EAU_MANGE)   # EAU = moitie transports qui flottent, moitie manger venu de l'eau
        s.vie = tuple(borne(a, 0., 1.) for a in (garde, partir, serres, etrangers, ouvert, eau)); s._ac = {}
    def accord(s, c):
        """de -1 a +1 : cette facon (chose, corps, ajouts) va-t-elle avec la vie que l'on mene ?"""
        a = s._ac.get(c)
        if a is None: q = coefs(s.w.table, c, s.w.ote); a = s._ac[c] = q[0] + sum(u * v for u, v in zip(q[1], s.vie))
        return a
    def tenue(s, z):
        """la taille que tient cette facon, ICI"""
        return z[0] * s.w.pas10 ** s.accord(z[5]) if s.w.table else z[0]
    def x_de(s, k, z, N, D, R):
        if k == PO: return (R / z[0]) ** 2
        if k == CH: a, bois = z[1]; return D * (s.b0 / z[0] + s.feu) / (a * min(1., .015 * s.Rp / 31) * (s.B if bois else 1.) + 1e-9)
        if k == FA: return N / z[0]
        h = s.tenue(z)                                          # LOCAL : le meme nombre pour juger et pour craquer
        if k == SO: return N / h
        if k == CO: return N / (h * s.lien)
        if k == AC: return N / (min(h, D * z[1]) * (.5 + .5 * s.K[CO]))
        return N / (min(h * (1 + s.C[AC] / 100) ** .4, 3 * D * math.pi * s.Rp ** 2) * (.4 + .6 * s.K[AC]))
    def gain(s, k, z):
        """(la part de la chose que l'on a, ce qu'il en reste une fois la peine et les mains fixes payees)"""
        V = VAL[k]
        if s.w.taille:
            N, D, R = s.ici; h = tient(s.x_de(k, z, N, D, R))
            if s.w.tri: return h, max(-V, V * h - z[3] - z[2] * 300. / N)
        a = b = 0.
        for N, D, R in ESC: g = tient(s.x_de(k, z, N, D, R)); a += g; b += max(0., V * g - z[3] - z[2] * 300. / N)
        return h if s.w.taille else a / len(ESC), b / len(ESC)
    def situe(s):
        """la taille d'aujourd'hui, et ce que les choses dont les autres dependent valent en ce moment"""
        T = sum(s.T.values()); R = math.sqrt(T / math.pi); N = s.N; D = N / T; s.ici = (N, D, R); s.b0 = .6 + .35 * s.froid; s.lien = 1 + 3 * max(s.pli) ** 2; s.outil = .6 + .4 * s.K[FA]; tl = s.w.taille
        s.Rp = math.exp(sum(v * math.log(s.st[PO][x][0]) for x, v in s.p[PO].items())); s.teff = 1 / (1 + (R / (2 * s.Rp)) ** 2) if tl else sum(1 / (1 + (r / (2 * s.Rp)) ** 2) for _, _, r in ESC) / len(ESC)
        if s.w.table: s.vit()
    def gain_ici(s, z, p, moy):
        """manger, dans un pays : meme calcul ; moy = ce que rend ici, au km2, ce que l'on fait deja"""
        V = VAL[MA]; r = z[0].get(p, 0.) + 1e-9
        if s.w.taille:
            h = tient(s.xm * moy / r)
            if s.w.tri: return h, max(-V, V * h - z[3] - z[2] * 300. / s.N)
        a = b = 0.
        for N, D, R in ESC: g = tient(D / (s.teff * s.outil * r)); a += g; b += max(0., V * g - z[3] - z[2] * 300. / N)
        return h if s.w.taille else a / len(ESC), b / len(ESC)
    def pli_de(s, k, f): return .12 * VAL[k] * (s.pli[f] - max(s.pli[c] for c in CONTRAIRE[f]))
    def mange(s, tl):
        """rend (peine, feu) ; met a jour, pays par pays, qui mange de quoi"""
        Z = s.assemble() * s.teff * s.outil; s.xm = s.N / Z; s.C[MA] = Z; s.K[MA] = tient(s.xm); s.t[MA] = 1 - s.K[MA]; st = s.st[MA]; tot = feu = 0.; be = (1 + 2 * s.t[MA]) / VAL[MA]; s.Uq = {}
        for x, v in s.p[MA].items(): z = st[x]; feu += v * z[4]; tot += v * (z[3] + (min(300., z[2] * 300. / s.N) if tl else 0.))
        for p, d in s.q.items():
            moy = sum(v * st[x][0].get(p, 0.) for x, v in d.items()); U = {x: s.gain_ici(st[x], p, moy)[1] + s.pli_de(MA, x[3]) for x in d}; m = sum(v * U[x] for x, v in d.items()); s.Uq[p] = (m, moy)
            if len(d) > 1:
                n = {x: v * math.exp(borne(be * (U[x] + (.08 * VAL[MA] if v >= .5 else 0.) - m), -3, 3)) for x, v in d.items()}; q = sum(n.values()); n = {x: v / q for x, v in n.items() if v / q >= .004}; q = sum(n.values()); s.q[p] = {x: v / q for x, v in n.items()}
        s.assemble(); s.st[MA] = {x: st[x] for x in s.p[MA]}; s.Um[MA] = sum(m for m, _ in s.Uq.values()) / len(s.Uq)
        c = s.t[MA] > .5
        if c and not s.casse[MA]: s.casse[MA] = True; s.dit('craque', MA, int(s.N), int(Z))
        elif s.casse[MA] and s.t[MA] < .4: s.casse[MA] = False; s.dit('tient', MA, int(s.N), max(s.p[MA], key=s.p[MA].get))
        return tot, feu
    def pese(s):
        """ou en est chacune des huit choses, a la taille d'aujourd'hui"""
        s.situe(); N, D, R = s.ici; tot = 0.; feu = 0.; tl = s.w.taille
        for k in (PO, FA, MA, CH, SO, CO, AC, BA):
            if k == MA: a, b = s.mange(tl); tot += a; feu += b; continue
            d, st = s.p[k], s.st[k]; G = 0.; U = {}; V = VAL[k]
            for x, v in d.items():
                z = st[x]; g, u = s.gain(k, z); G += v * g; f = x[3]; feu += v * z[4]; tot += v * (z[3] + (min(300., z[2] * 300. / N) if tl else 0.)); U[x] = u + s.pli_de(k, f)
            if True:
                s.K[k] = G if tl else min(1., G / s.w.kappa[k]); G = borne(G, 1e-6, .999999); s.C[k] = N / (1 / G - 1) ** (2 / 3)
            t = s.t[k] = 1 - s.K[k]; m = sum(v * U[x] for x, v in d.items()); s.Um[k] = m
            if len(d) > 1:                                      # les gens passent peu a peu a ce qui rend plus ; l'ancien garde un avantage ; quand cela craque, on change plus vite
                be = (1 + 2 * t) / V; n = {x: v * math.exp(borne(be * (U[x] + (.08 * V if v >= .5 else 0.) - m), -3, 3)) for x, v in d.items()}; q = sum(n.values()); n = {x: v / q for x, v in n.items()}
                for x in [x for x, v in n.items() if v < .004]: del n[x]; st.pop(x, None)
                q = sum(n.values()); s.p[k] = {x: v / q for x, v in n.items()}
            c = t > .5
            if c and not s.casse[k]: s.casse[k] = True; s.dit('craque', k, int(N), int(s.C[k]))
            elif s.casse[k] and t < .4: s.casse[k] = False; s.dit('tient', k, int(N), max(s.p[k], key=s.p[k].get))
        s.feu = feu; s.fatigue = tot / 250.
        a = u = 0.
        for x, v in s.p[CH].items():
            z = s.st[CH][x]
            if z[1][1]: u += v * D * (s.b0 / z[0] + feu) / (z[1][0] * min(1., .015 * s.Rp / 31) + 1e-9)
        s.B = borne(s.B + .1 * (1 / (1 + u * u) - s.B), .05, 1.)
    # ------------------------------------------------------------ DIX ANS DE VIE
    def pas(s, r):
        w = s.w; an = w.an; N = s.N; g = s.geste; t = s.t
        if (an // PAS + s.i) % 3 == 0 or not s.st[0]: s.refais()
        s.pese(); trop = lambda k: max(0., 2 * t[k] - 1)
        # naitre et mourir
        x = s.xm; faim = -.01 * (x - 1) if x > 1 else 0.; faim = max(faim, -.03); froid = .0015 * trop(CH) * s.froid / 3; mef = .001 * trop(CO); a = (.005 + (.002 if g == 'grandir' else -.003 if g == 'petit' else 0.)) * max(0., 1 - x) - .003 * max(0., s.fatigue - 1)
        s.perd('faim', -faim * PAS * N); s.perd('froid', froid * PAS * N); s.perd('mefiance', mef * PAS * N); s.N = N = N * math.exp((a + faim - froid - mef) * PAS)
        # la terre
        T = sum(s.T.values())
        if x > .45 and g != 'petit':
            v = T * .15 * math.sqrt(s.K[PO] * s.K[AC]) * min(1., x - .3) * (1.6 if g == 'grandir' else 1.)
            for p in sorted(s.T, key=lambda p: (p != s.pays, p)):
                a = min(v, w.libre[p])
                if a > 0: s.T[p] += a; w.libre[p] -= a; v -= a
        elif x < .12 and T > 200:
            for p in s.T: w.libre[p] += .04 * s.T[p]; s.T[p] *= .96
        # les mains et les generations
        M = {}; Q = {}; L = [0.] * 6; tv = sum(VAL)
        for k in range(8):
            for y, v in s.p[k].items():
                F = FORMES[y[3]]; L[y[3]] += v * VAL[k] / tv
                for e in (y[1],) + y[2]: M[e] = M.get(e, 0.) + N * v * F[4]; Q[e] = max(Q.get(e, 0.), v * F[5])
        seuil = 12 * (1 + 2 * trop(SO)); dors = []
        for e, h in s.E.items():
            m = M.get(e, 0.)
            if m: h[0] = max(m, .8 * h[0]); h[1] = min(EFF[e].mur, h[1] + .4 * min(1., 2 * Q[e]))
            elif e not in DEBUT: h[0] *= .8; h[1] = max(0., h[1] - .1); dors.append(e)
        for e in sorted(dors, key=lambda e: -s.E[e][0])[:int(1 + max(0., math.log10(N / 100))) * (3 if g == 'abri' else 1)]: s.E[e][0] = max(s.E[e][0], min(30., .01 * N))       # l'abri : un temple, une cour, une fete
        for e in [e for e, h in s.E.items() if h[0] < seuil and e not in DEBUT]:
            if r.random() < .15: s.oublie(e, 'mains')
        if t[SO] > .5 and r.random() < .3 * trop(SO):
            c = [e for e in s.E if s.E[e][1] > 1]
            if c: e = r.choice(c); s.E[e][1] = max(0., s.E[e][1] - 2)
        # le pli : il vient en 150 ans, il part en 400
        for f in range(6): a = L[f] - s.pli[f]; s.pli[f] += a * PAS / (150. if a > 0 else 400.)
        # le temps libre
        l = borne(2 - 1.2 * s.fatigue, .2, 1.5) * (2 if g == 'loisir' else 1) * w.essais * .4 * (N / 100) ** .25; n = int(l) + (r.random() < l - int(l))
        for _ in range(n): s.essaie(r)
        # la rencontre
        for v, k in s.v:
            if v.mort: continue
            k = k * (5 if g == 'approcher' and s.cible is v else 1) * w.essais
            if r.random() < .12 * k: s.voit(v, r)
            if k > 1 and r.random() < .12 * (k - 1): s.voit(v, r); s.voit(v, r)
        if x > 1.3 and s.v: s.fuit(.03 * N, r, 'faim')
        if t[CO] > .5 and r.random() < .15 * trop(CO): s.fuit((.03 + .07 * r.random()) * N, r, 'mefiance')
    def oublie(s, e, par):
        del s.E[e]; s.dit('oublie', e, par)
        for k in range(8):
            if k == MA:
                s.st[k] = {y: z for y, z in s.st[k].items() if y[1] != e and e not in y[2]}; s.bu[e] = ('oubli', '')
                for p in s.q:
                    for y in [y for y in s.q[p] if y[1] == e or e in y[2]]: s.vaut_ici(p, y)
                    s.propre_ici(p)
                s.bu.pop(e); s.assemble(); continue
            for y in [y for y in s.p[k] if y[1] == e or e in y[2]]: s.reste(k, y)
            s.propre(k)
    def fuit(s, n, r, cause):
        c = [v for v, k in s.v if not v.mort and v.xm < s.xm]
        if c and n >= 3 and s.N - n > 25: v = r.choice(c); s.perd(cause, n); v.recoit(s, n); s.dit('fuite', cause, int(n), v.i)
    # ------------------------------------------------------------ LE NEUF
    def accueille(s, x, r, d_ou):
        """une facon neuve arrive ; la nature repond ; puis les gens jugent : vaut-elle mieux, a notre taille, que ce que l'on fait ?"""
        k = x[0]
        if x in s.p[k]: return False
        if not va_bien(x): return False
        z = s.statique(x)
        if isinstance(z, str):
            s.non[z] = s.non.get(z, 0) + 1
            if z[:3] == 'mat': s.manque = z[4:]
            return False
        for e in (x[1],) + x[2]:
            if e not in s.E: s.E[e] = [12., 0.]; s.dit('decouvre', e, d_ou)
        V = VAL[k]; f = x[3]; seuil = V * (.04 - .16 * max(0., 2 * s.t[k] - 1))
        if k == MA:
            o = False
            for p in s.q:
                if not z[0].get(p) or p not in s.Uq or x in s.q[p]: continue
                m, moy = s.Uq[p]
                if s.gain_ici(z, p, moy)[1] + s.pli_de(k, f) < m + seuil: continue
                a = borne(12 / (s.N * FORMES[f][4]), .02, .25); q = s.q[p]
                for y in q: q[y] *= 1 - a
                q[x] = a; o = True
            if o: s.st[k][x] = z; s.src[x] = d_ou; s.assemble()
            return o
        if s.gain(k, z)[1] + s.pli_de(k, f) < s.Um[k] + seuil: return False
        a = borne(12 / (s.N * FORMES[f][4]), .02, .25)            # le neuf entre avec douze mains : deux familles dans une bande, un quartier dans une ville
        for y in s.p[k]: s.p[k][y] *= 1 - a
        s.p[k][x] = a; s.st[k][x] = z; s.src[x] = d_ou; return True
    def essaie(s, r):
        """le temps libre : on change au hasard UN morceau d'une chose que l'on fait deja, une chose tiree au sort (jamais celle qui craque)"""
        k = r.randrange(8); x = tire(s.p[k], r); _, b, A, f = x; q = r.random(); s.essais += 1
        def un(L):
            if r.random() < .6:
                c = [e for e in L if e in s.E]
                if c: return r.choice(c)
            return r.choice(L)
        if q < .15: f = r.randrange(6)
        elif q < .25 and A: j = r.randrange(len(A)); A = A[:j] + A[j + 1:]
        elif q < .38: b = un(BASES[k])
        else:
            e = un(AIDES[k])
            if e in A or e == b: return
            if len(A) < 2: A = A + (e,)
            else: j = r.randrange(2); A = (A[1 - j], e)
        if b in A: return
        s.accueille((k, b, tuple(sorted(A)), f), r, 'essai')
    def voit(s, v, r):
        """la rencontre (marche, mariage) : on voit une facon de faire du voisin"""
        k = r.randrange(8); x = tire(v.p[k], r)
        if r.random() > FORMES[x[3]][7]: return
        if x in s.p[k]: return
        neuf = [e for e in (x[1],) + x[2] if e not in s.E]
        if s.accueille(x, r, 'rencontre'):
            for e in neuf: s.E[e] = [20., .6 * v.E[e][1] if e in v.E else 0.]
        else: s.vus += 1
    def recoit(s, v, n, terres=None):
        """n personnes de v entrent dans s : elles gardent leurs gestes et leurs facons de faire. terres : celles qui viennent avec elles (deja ajoutees a s.T)"""
        n = min(n, v.N)
        if n <= 0: return
        a = n / (s.N + n); f = n / v.N
        for e, h in v.E.items():
            if e in DEBUT: continue
            m = h[0] * f; y = s.E.get(e)
            if y is None:
                if m >= 3: s.E[e] = [m, .8 * h[1]]
            else: y[0] += m; y[1] += a * max(0., h[1] - y[1])
        for p, t in s.T.items():                                # manger : la ou la terre vient avec ses gens, ses gens continuent ; ailleurs, les venus font ce qu'ils savent, si cela marche ici
            c = (terres.get(p, 0.) / t if p in s.q else 1.) if terres is not None else a; d = v.q.get(p) or v.p[MA]
            d = {x: y for x, y in d.items() if all(e in s.E for e in (x[1],) + x[2])}
            if c <= 0 or not d: continue
            q = s.q.get(p, {}); z = sum(d.values()); q = {x: y * (1 - c) for x, y in q.items()}
            for x, y in d.items():
                if c * y / z >= .003:
                    if x not in s.p[MA] and x not in q: s.src[x] = 'gens'
                    q[x] = q.get(x, 0.) + c * y / z
            s.q[p] = q
        s.p[MA] = dict(s.p[MA])
        for k in range(1, 8):
            for x, y in v.p[k].items():
                if a * y < .003: continue
                if x not in s.p[k]:
                    if any(e not in s.E for e in (x[1],) + x[2]): continue
                    z = s.statique(x)
                    if isinstance(z, str): continue
                    s.st[k][x] = z; s.p[k][x] = 0.; s.src[x] = 'gens'
                s.p[k][x] += y * a / (1 - a)
            s.propre(k)
        for i in range(6): s.pli[i] += a * (v.pli[i] - s.pli[i])
        s.N += n; v.N -= n; s.refais()
    def force(s):
        """ceux que l'on peut rassembler, nourrir sur place et faire obeir x ce que valent leurs armes ; et de combien ils valent plus chez eux"""
        a = d = 0.
        for x, v in s.p[BA].items(): y = s.st[BA][x]; z = y[1]; a += v * z[0] * (1.5 ** s.accord(y[5]) if s.w.table else 1.); d += v * z[1]          # LOCAL : la valeur des armes x 1,5 puissance l'accord
        return .12 * s.N * s.K[AC] * (s.C[BA] / (s.C[BA] + s.N) if s.w.taille else s.K[BA]) * (.4 + .6 * s.K[PO]) * a, 1.4 * d * (1 + .05 * PAYS[s.pays]['pente'])
