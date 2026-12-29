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

TERRES = {
    "fleuve": {"bois", "eau", "eau_vive", "rive", "terre", "herbe", "gibier", "argile", "sec", "aurochs", "sable", "sel"},
    "steppe": {"herbe", "gibier", "vent", "chevaux", "chevres", "terre", "silex", "cuivre", "ocre"},
    "foret": {"bois", "gibier", "eau", "terre", "argile", "silex", "etain", "aurochs"},
    "cote": {"bois", "eau", "rive", "vent", "gibier", "terre", "obsidienne", "chevres", "sable", "argile", "sel"},
    "montagne": {"bois", "gibier", "chevres", "cuivre", "etain", "eau", "eau_vive", "herbe", "vent", "fer", "terre"},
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


def vie(terre, dire, graine, ans=60, sans=(), voisin=None, gens=(60, 600), autres=()):
    pays = frozenset(TERRES[terre] - set(sans))
    rng = random.Random(f"{terre}:{dire}:{graine}")
    mats = iv.matieres_de(pays)
    s = iv.Savoir()
    c = iv.Contexte(gens[0], direction(dire, pays), pays, mats)
    iv.origine(s, c)
    faits = []
    for m in range(ans * 12):
        g = gens[0] * (gens[1] / gens[0]) ** (m / (ans * 12))
        c = c._replace(gens=g, voisins=((voisin[0], voisin[1]),) if voisin else ())
        faits += [(m, k, t) for k, t in iv.mois(s, c, rng, m)]
        if voisin:
            voisin[2](m)
    return s, faits, c


def cos(a, b):
    na, nb = (math.sqrt(sum(v * v for v in x.values())) for x in (a, b))
    return sum(v * b.get(k, 0.0) for k, v in a.items()) / (na * nb) if na and nb else 0.0


def _un(a):
    terre, dire, g, sans = a
    s, faits, c = vie(terre, dire, g, sans=sans)
    nees = [m for m, k, _t in faits if k in ("nee", "facon")]
    appris = [(t, [l for l in t.chaine[1:] if s.appris.get(l, t.usage) != t.usage]) for m, k, t in faits if k in ("nee", "facon")]
    return a, iv.empreinte(s), nees, sum(bool(x) for _t, x in appris) / max(1, len(appris)), sum(not t.morte for t in s.techniques) + sum(map(len, s.facons.values())), iv.grandeurs(s)


def mesures(n):
    cas = [(t, d, g, ()) for t in TERRES for d in PLUS for g in range(n)]
    sans = [(t, d, g, ("cuivre", "etain", "fer")) for t in ("steppe", "montagne") for d in PLUS for g in range(n)]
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
    b, t = devine(0, 1)
    print(f"U3 : la terre retrouvee {b}/{t} ({100 * b / t:.0f} %)")
    print(f"U4 : techniques qui se servent d'un geste appris ailleurs : {100 * moy([v[2] for k, v in R.items() if not k[3]]):.0f} %")
    nees = [v[1] for k, v in R.items() if not k[3]]
    tr = [moy([sum(1 for m in x if 144 * i <= m < 144 * (i + 1)) for x in nees]) for i in range(5)]
    print(f"U5 : nees par cinquieme de l'histoire {[round(x, 1) for x in tr]} ; dernier / moyenne = {tr[-1] / moy(tr):.2f} ; techniques vivantes a la fin {moy([v[3] for k, v in R.items() if not k[3]]):.0f}")
    av = moy([len(v[1]) for k, v in R.items() if not k[3] and k[0] in ("steppe", "montagne")])
    ss = moy([len(v[1]) for k, v in R.items() if k[3]])
    print(f"U6 : inventions avec metal {av:.0f}, sans {ss:.0f} ({100 * ss / av - 100:+.0f} %)")
    print("grandeurs a la fin, par direction :")
    for d in PLUS:
        g = [v[4] for k, v in R.items() if k[1] == d and not k[3]]
        print("  ", d, {x: round(moy([q[x] for q in g]), 1) for x in g[0]})


if __name__ == "__main__":
    if sys.argv[1] == "recit":
        s, faits, c = vie(sys.argv[2], sys.argv[3], int(sys.argv[4]) if len(sys.argv) > 4 else 1)
        for m, k, t in faits:
            if k in ("reine", "facon"):
                print(f"an {m // 12:2} {k:6} {t.usage:9} g{t.gen:<2} {t.d_ou:8} {t.venu and "<" + t.venu:10} {iv.dit(t)}")
        print(len(s.techniques), "filieres nees,", sum(not t.morte for t in s.techniques), "vivantes,", sum(map(len, s.facons.values())), "facons", {k: round(v, 1) for k, v in iv.grandeurs(s).items()})
    else:
        mesures(int(sys.argv[2]) if len(sys.argv) > 2 else 6)
