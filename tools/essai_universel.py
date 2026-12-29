"""LES MESURES DE L'ARBRE QUI POUSSE (docs/superpowers/specs/2026-12-29-un-seul-arbre-qui-pousse.txt) : U1 a U7, sans le jeu.

    python tools/essai_universel.py recit TERRE DIRECTION [graine]     un peuple, 60 ans, ce qu'il invente
    python tools/essai_universel.py mesures [graines]                  U1 a U7
"""
import math
import random
import sys
from concurrent.futures import ProcessPoolExecutor

sys.path.insert(0, ".")
from src.kora import inventer as iv  # noqa: E402

AN = 26  # quinzaines
TERRES = {
    "fleuve": {"voisins", "village", "bois", "eau", "eau_vive", "rive", "terre", "herbe", "gibier", "argile", "sec", "aurochs", "sable", "sel"},
    "steppe": {"voisins", "village", "herbe", "gibier", "vent", "chevaux", "chevres", "terre", "silex", "cuivre", "ocre"},
    "foret": {"voisins", "village", "bois", "gibier", "eau", "terre", "argile", "silex", "etain", "aurochs"},
    "cote": {"voisins", "village", "bois", "eau", "rive", "vent", "gibier", "terre", "obsidienne", "chevres", "sable", "argile", "sel"},
    "montagne": {"voisins", "village", "bois", "gibier", "chevres", "cuivre", "etain", "eau", "eau_vive", "herbe", "vent", "fer", "terre"},
}
BASE = {"chasser": 3, "pecher": 1, "cultiver": 3, "elever": 1.5, "garder": 1.5, "vetir": 1.5, "batir": 1.5, "porter": 1.5, "frapper": 1.5, "proteger": 1, "echanger": 1.5, "retenir": 1, "accorder": 1, "croire": 1.5}
PLUS = {
    "guerriers": {"frapper": 6, "proteger": 3, "porter": 1.5},
    "paysans": {"cultiver": 6, "garder": 2.5, "batir": 2},
    "marchands": {"echanger": 5, "porter": 4, "retenir": 1.5},
    "pasteurs": {"elever": 7, "vetir": 2, "porter": 1.5},
    "pretres": {"croire": 5, "retenir": 3, "accorder": 2.5},
}


def direction(nom, pays):
    d = {u: BASE[u] + PLUS.get(nom, {}).get(u, 0) for u in BASE}
    if not pays & {"eau", "rive"}:
        d["pecher"] = 0.0
    t = sum(d.values())
    return {u: v / t for u, v in d.items()}


def vie(terre, dire, graine, ans=60, sans=(), voisin=None, gens=(60, 600), tout_a=None):
    pays = frozenset(TERRES[terre] - set(sans))
    rng = random.Random(f"{terre}:{dire}:{graine}")
    mats = iv.matieres_de(pays)
    s = iv.Savoir()
    c = iv.Contexte(gens[0], direction(dire, pays), pays, mats)
    iv.origine(s, c)
    faits = []
    for m in range(ans * AN):
        if tout_a and m == tout_a * AN:  # l'echange lointain : toutes les matieres
            pays = pays.union(*TERRES.values(), {"roche_noire", "ocre", "sel"})
            c = c._replace(pays=pays)
        g = gens[0] * (gens[1] / gens[0]) ** (m / (ans * AN))
        c = c._replace(gens=g, matieres=iv.matieres_de(pays, s), vie=iv.vie_de(c.direction, g), voisins=((voisin[0], voisin[1]),) if voisin else ())
        faits += [(m, k, t) for k, t in iv.quinzaine(s, c, rng, m)]
        if voisin:
            voisin[2](m)
    return s, faits, c


def _paire(a):
    """Deux peuples d'une meme terre et de deux directions : voisins, ou chacun chez soi."""
    terre, d1, d2, g, force, ans = a
    pays = frozenset(TERRES[terre])
    mats = iv.matieres_de(pays)
    S = [iv.Savoir(), iv.Savoir()]
    R = [random.Random(f"{terre}:{d}:{g}:p") for d in (d1, d2)]
    D = [direction(d, pays) for d in (d1, d2)]
    n = [0, 0]
    for s, d in zip(S, D):
        iv.origine(s, iv.Contexte(60, d, pays, mats))
    for m in range(ans * AN):
        q = 60 * 10 ** (m / (ans * AN))
        for i in (0, 1):
            c = iv.Contexte(q, D[i], pays, iv.matieres_de(pays, S[i]), ((S[1 - i], force),) if force else (), iv.vie_de(D[i], q))
            n[i] += sum(k in ("nee", "facon") and x.d_ou == "copie" for k, x in iv.quinzaine(S[i], c, R[i], m))
    return force, cos(iv.empreinte(S[0]), iv.empreinte(S[1])), sum(n) / 2


def rencontre(n=2):
    cas = [(t, a, b, g, f, 60) for t in ("fleuve", "montagne", "cote") for a, b in (("guerriers", "paysans"), ("marchands", "pasteurs"), ("pretres", "guerriers")) for g in range(700, 700 + n) for f in (0.0, 0.3)]
    with ProcessPoolExecutor(14) as ex:
        R = list(ex.map(_paire, cas))
    a, b = ([x[1] for x in R if x[0] == f] for f in (0.0, 0.3))
    print(f"U7 : ressemblance de deux directions, chacune chez soi {sum(a) / len(a):.2f} ; voisines {sum(b) / len(b):.2f} ; copies par peuple en 60 ans {sum(x[2] for x in R if x[0]) / len(b):.0f}")


def cos(a, b):
    na, nb = (math.sqrt(sum(v * v for v in x.values())) for x in (a, b))
    return sum(v * b.get(k, 0.0) for k, v in a.items()) / (na * nb) if na and nb else 0.0


def _un(a):
    terre, dire, g, sans = a
    s, faits, c = vie(terre, dire, g, sans=sans)
    nees = [m for m, k, _t in faits if k in ("nee", "facon")]
    appris = [(t, t.venu and t.venu != t.usage) for m, k, t in faits if k in ("nee", "facon")]
    return a, iv.empreinte(s), nees, sum(bool(x) for _t, x in appris) / max(1, len(appris)), sum(not t.morte for t in s.techniques) + sum(map(len, s.facons.values())), iv.grandeurs(s), {u: frozenset(iv.plat(iv.reine(s, u).chaine)[1:]) for u in iv.USAGES if iv.reine(s, u)}, {u: iv.force(s, c, u) for u in iv.USAGES}


def mesures(n, d0=500):
    cas = [(t, d, g, ()) for t in TERRES for d in PLUS for g in range(d0, d0 + n)]
    sans = [(t, d, g, ("cuivre", "etain", "fer")) for t in ("steppe", "montagne") for d in PLUS for g in range(d0, d0 + n)]
    with ProcessPoolExecutor(14) as ex:
        R = {r[0]: r[1:] for r in ex.map(_un, cas + sans, chunksize=2)}
    moy = lambda x: sum(x) / max(1, len(x))  # noqa: E731
    # Sans l'usage : ce que le peuple sait faire, pas ce a quoi il passe son temps (la part d'un metier n'entre deja pas dans l'empreinte).
    E = {k: v[0] for k, v in R.items() if not k[3]}
    pareil, autre, terre = [], [], []
    K = sorted(E)
    for i, a in enumerate(K):
        for b in K[i + 1:]:
            if a[0] == b[0] and a[1] == b[1]:
                pareil.append(cos(E[a], E[b]))
            elif a[0] == b[0]:
                autre.append(cos(E[a], E[b]))
            elif a[1] == b[1]:
                terre.append(cos(E[a], E[b]))
    print(f"ressemblance : meme terre et direction {moy(pareil):.3f} ; autre direction {moy(autre):.3f} ; autre terre {moy(terre):.3f}")
    ecart = (1 - moy(autre)) / max(1e-9, 1 - moy(pareil))
    print(f"U1 : l'ecart entre deux directions = {ecart:.2f} fois l'ecart du seul hasard")

    def devine(champ, fixe):
        bon = tot = 0
        for k in K:
            centres = {}
            for j in K:
                if j != k and j[fixe] == k[fixe]:
                    centres.setdefault(j[champ], []).append(E[j])
            best = max(centres, key=lambda x: moy([cos(E[k], e) for e in centres[x]]))
            bon += best == k[champ]
            tot += 1
        return bon, tot
    b, t = devine(1, 0)
    print(f"U2 : la direction retrouvee {b}/{t} ({100 * b / t:.0f} %, le hasard : 20 %)")
    # LE COEUR DU METIER : a-t-on, entre deux directions, la meme facon principale ? (1 : pareille) ; et chacun est-il bon dans ce qu'il fait ?
    pres = {u: moy([len(x & y) / len(x | y) for i, a in enumerate(K) for b in K[i + 1:] if a[0] == b[0] and a[1] != b[1] for x, y in [(R[a][5].get(u), R[b][5].get(u))] if x and y]) for u in iv.USAGES}
    print("coeur du metier, d'une direction a l'autre (1 : pareil) :", " ".join(f"{u} {x:.2f}" for u, x in pres.items()), f"; moyenne {moy(list(pres.values())):.2f}")
    F = {d: {u: moy([R[k][6][u] for k in K if k[1] == d]) for u in iv.USAGES} for d in PLUS}
    print("rang de chaque direction dans ses deux metiers :", " | ".join(f"{d} " + " ".join(str(1 + sum(F[o][u] > F[d][u] for o in PLUS)) for u in sorted(PLUS[d], key=lambda u: -PLUS[d][u])[:2]) for d in PLUS), "; le plus haut", round(max(max(x.values()) for x in F.values())))
    b, t = devine(0, 1)
    print(f"U3 : la terre retrouvee {b}/{t} ({100 * b / t:.0f} %)")
    print(f"U4 : inventions dont l'idee vient d'un autre metier : {100 * moy([v[2] for k, v in R.items() if not k[3]]):.0f} %")
    nees = [v[1] for k, v in R.items() if not k[3]]
    tr = [moy([sum(1 for m in x if 12 * AN * i <= m < 12 * AN * (i + 1)) for x in nees]) for i in range(5)]
    print(f"U5 : nees par cinquieme de l'histoire {[round(x, 1) for x in tr]} ; dernier / moyenne = {tr[-1] / moy(tr):.2f} ; techniques vivantes a la fin {moy([v[3] for k, v in R.items() if not k[3]]):.0f}")
    av = moy([len(v[1]) for k, v in R.items() if not k[3] and k[0] in ("steppe", "montagne")])
    ss = moy([len(v[1]) for k, v in R.items() if k[3]])
    print(f"U6 : inventions avec metal {av:.0f}, sans {ss:.0f} ({100 * ss / av - 100:+.0f} %)")
    print("grandeurs a la fin, par direction :")
    for d in PLUS:
        g = [v[4] for k, v in R.items() if k[1] == d and not k[3]]
        print("  ", d, {x: round(moy([q[x] for q in g]), 1) for x in g[0]})


BASE_REGLES = {n: getattr(iv, n) for n in ("PLEIN", "FOULE", "STYLE", "USURE", "PEINE", "VIE", "MAINS", "SEUIL", "ESSAIS", "PROMET", "CURIEUX")}


def _regle(a):
    k, regl, cas = a
    for n, v in {**BASE_REGLES, **regl}.items():  # le meme processus sert a plusieurs reglages : tout remettre d'abord
        setattr(iv, n, v)
    _a, e, nees, *_ = _un(cas)
    return k, cas, e, len(nees)


def grille(regls, n=3, terres=("fleuve", "montagne", "cote")):
    """U1 et U2 en court, pour chaque reglage : une ligne chacun."""
    cas = [(i, x, (t, d, g, ())) for i, x in enumerate(regls) for t in terres for d in PLUS for g in range(n)]
    with ProcessPoolExecutor(14) as ex:
        R = list(ex.map(_regle, cas, chunksize=3))
    for i, x in enumerate(regls):
        E = {c: e for k, c, e, _n in R if k == i}
        nb = [z for k, _c, _e, z in R if k == i]
        K = sorted(E)
        moy = lambda v: sum(v) / max(1, len(v))  # noqa: E731
        par = [cos(E[a], E[b]) for j, a in enumerate(K) for b in K[j + 1:] if a[:2] == b[:2]]
        aut = [cos(E[a], E[b]) for j, a in enumerate(K) for b in K[j + 1:] if a[0] == b[0] and a[1] != b[1]]
        bon = terre = 0
        for k in K:
            def pres(j):
                return moy([cos(E[k], E[b]) for b in K if b != k and b[j[0]] == j[1] and b[1 - j[0]] == k[1 - j[0]]])
            bon += max(PLUS, key=lambda d: pres((1, d))) == k[1]
            terre += max(terres, key=lambda t: pres((0, t))) == k[0]
        print(f"{str(x):75} meme {moy(par):.2f} autre {moy(aut):.2f}  U1 {(1 - moy(aut)) / (1 - moy(par)):.2f}  U2 {100 * bon // len(K):3} %  terre {100 * terre // len(K):3} % (hasard {100 // len(terres)})  inventions {moy(nb):.0f}", flush=True)


CLES = ("modeler", "cuire", "polir", "plier", "labourer", "arroser", "tisser", "monter", "atteler", "tourner", "rouler", "marteler", "four", "charbon", "souffler", "fondre", "mouler", "allier", "compter", "ecrire", "part_due",
        "briques", "ajuster", "vouter", "greer", "border", "pale", "aile", "engrener", "tremper", "imprimer", "vapeur", "ambre", "calculer", "capter")


def _ages(a):
    terre, dire, g, ans, regl = a
    for n, v in {**BASE_REGLES, **regl}.items():
        setattr(iv, n, v)
    s, faits, c = vie(terre, dire, g, ans, gens=(60, 600) if ans <= 60 else (60, 60 * 10 ** (ans / 60)))
    out = {}
    for m, k, t in faits:
        if k in ("nee", "facon"):
            for l in t.chaine[1:]:
                out.setdefault(l, m // AN)
    return a, {l: y for l, y in out.items()}, {l for l, m in s.maitrise.items() if m > 1}, iv.grandeurs(s)


def ages(ans, n=2, regl={}):
    """A quel age chaque geste arrive : combien de peuples l'ont eu, l'an median, combien le tiennent a la fin."""
    cas = [(t, d, g, ans, regl) for t in TERRES for d in PLUS for g in range(n)]
    with ProcessPoolExecutor(14) as ex:
        R = list(ex.map(_ages, cas))
    if len(sys.argv) > 5:
        eus = sorted(((sorted(o[l] for _a, o, _f, _g in R if l in o), l) for l in CLES), key=lambda x: -len(x[0]))
        print(regl, " ".join(f"{l}:{100 * len(y) // len(R)}%@{y[len(y) // 2]}" for y, l in eus if y))
        return
    for l in CLES:
        ys = sorted(o[l] for _a, o, _f, _g in R if l in o)
        print(f"{l:10} {100 * len(ys) // len(R):3} % des peuples, an median {ys[len(ys) // 2] if ys else '-':>4}, tenu a la fin {100 * sum(l in f for _a, _o, f, _g in R) // len(R):3} %  ",
              " ".join(f"{t[:4]}{sum(l in o for a, o, _f, _g in R if a[0] == t):2}" for t in TERRES), "|", " ".join(f"{d[:4]}{sum(l in o for a, o, _f, _g in R if a[1] == d):2}" for d in PLUS))


def _rend(a):
    terre, dire, g = a
    pays = frozenset(TERRES[terre])
    rng = random.Random(f"{terre}:{dire}:{g}")
    s, d = iv.Savoir(), direction(dire, pays)
    c = iv.Contexte(60, d, pays, iv.matieres_de(pays))
    iv.origine(s, c)
    out = {}
    for m in range(60 * AN + 1):
        n = 60 * 10 ** (m / (60 * AN))
        c = c._replace(gens=n, vie=iv.vie_de(d, n))
        iv.quinzaine(s, c, rng, m)
        if m in (1, 5 * AN, 12 * AN, 25 * AN, 60 * AN):
            out[m // AN] = {u: iv.force(s, c, u) for u in iv.USAGES if c.direction[u] > 0}
    return dire, out


def etalon(n=2):
    """Ce que rend chaque metier, a l'an 0, 5, 12, 25, 60 (arbre.ETALON) : la mediane, et le plus haut dixieme a l'an 60."""
    with ProcessPoolExecutor(8) as ex:
        R = list(ex.map(_rend, [(t, d, g, ) for t in TERRES for d in PLUS for g in range(3000, 3000 + n)]))
    for u in iv.USAGES:
        v = {a: sorted(o[a][u] for _d, o in R if u in o[a]) for a in (0, 5, 12, 25, 60)}
        print(f"{u:10}", " ".join(f"an {a}: {x[len(x) // 2]:.2f}" for a, x in v.items()), f"  dixieme {v[60][int(0.9 * len(v[60]))]:.2f}")


def _loin(a):
    terre, dire, g, ans, gens = a
    s, faits, c = vie(terre, dire, g, ans, gens=gens, tout_a=80)
    trouve = {}
    for m, k, t in faits:
        if k in ("nee", "facon"):
            for l in t.chaine[1:]:
                trouve.setdefault(l, m // AN)
    par = [sum(1 for m, k, _t in faits if k in ("nee", "facon") and i * ans <= 6 * (m / AN) < (i + 1) * ans) for i in range(6)]
    return terre, dire, trouve, par, iv.grandeurs(s)


def loin(ans=300, haut=1_000_000):
    """TRES LOIN : l'histoire s'endort-elle ? Et de qui les techniques tardives viennent-elles ?"""
    cas = [(t, d, 900, ans, (60, haut)) for t, d in (("fleuve", "paysans"), ("fleuve", "marchands"), ("fleuve", "pretres"), ("montagne", "guerriers"), ("montagne", "marchands"), ("montagne", "paysans"),
                                                     ("cote", "marchands"), ("cote", "guerriers"), ("steppe", "pasteurs"), ("steppe", "guerriers"), ("foret", "paysans"), ("foret", "pretres"))]
    with ProcessPoolExecutor(12) as ex:
        for t, d, tr, par, gr in ex.map(_loin, cas):
            print(f"{t:9}{d:10} par sixieme {par}  {({x: round(v, 1) for x, v in gr.items()})}\n          ",
                  " ".join(f"{l}@{tr[l]}" for l in ("cuire", "marteler", "fondre", "allier", "tremper", "pale", "aile", "imprimer", "roche_noire", "vapeur", "verre", "lentille", "ambre", "moteur", "fil_parlant", "portance", "froid", "calculer", "regler_seul", "capter") if l in tr), flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "etalon":
        etalon(*map(int, sys.argv[2:]))
        sys.exit()
    if sys.argv[1] == "rencontre":
        rencontre(*map(int, sys.argv[2:]))
        sys.exit()
    if sys.argv[1] == "loin":
        loin(*map(int, sys.argv[2:]))
        sys.exit()
    if sys.argv[1] == "grille":
        grille([eval(x) for x in sys.argv[2:]])
    elif sys.argv[1] == "ages":
        ages(int(sys.argv[2]), int(sys.argv[3]) if len(sys.argv) > 3 else 2, eval(sys.argv[4]) if len(sys.argv) > 4 else {})
    elif sys.argv[1] == "recit":
        s, faits, c = vie(sys.argv[2], sys.argv[3], int(sys.argv[4]) if len(sys.argv) > 4 else 1)
        for m, k, t in faits:
            if k in ("reine", "facon"):
                print(f"an {m // AN:2} {k:6} {t.usage:9} g{t.gen:<2} {t.d_ou:8} {t.venu and "<" + t.venu:10} {iv.dit(t)}")
        print(len(s.techniques), "filieres nees,", sum(not t.morte for t in s.techniques), "vivantes,", sum(map(len, s.facons.values())), "facons", {k: round(v, 1) for k, v in iv.grandeurs(s).items()})
    else:
        mesures(int(sys.argv[2]) if len(sys.argv) > 2 else 6)
