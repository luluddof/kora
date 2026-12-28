"""Les mesures des cinq questions, sur des graines que l'on n'a jamais regardées.   mesures.py a|b|c|d|e  première_graine  combien"""
import collections
import json
import math
import random
import statistics as st
import sys
from concurrent.futures import ProcessPoolExecutor
from moteur import Monde, tirage
from nature import EFFETS, AXES, M, TROUVEES, SOURCES
from pays import MONDES
import profondeurs
import texte

GENRES = ["nôtre", "îles", "sec", "vert"]
NPROC = 4

# ------------------------------------------------------------------ a) l'ordre : vingt paires écrites AVANT de mesurer
PAIRES = [("troupeau", "ecriture"), ("champ", "ecriture"), ("poterie", "cuivre"), ("poterie", "ecriture"), ("roue", "fer"), ("charrue", "fer"), ("cuivre", "fer"), ("bronze", "fer"),
          ("ecriture", "fer"), ("ecriture", "monnaie"), ("roue_eau", "moulin_vent"), ("moulin_vent", "vapeur"), ("aiguille", "presse"), ("horloge", "vapeur"), ("presse", "vapeur"),
          ("vapeur", "dynamo"), ("rail", "voiture"), ("voiture", "aile"), ("fil_parle", "onde"), ("onde", "calculateur")]


def premiers(w, qui=None):
    d = {}
    for ev in w.evts:
        if ev["genre"] in ("trouve", "reprise") and (qui is None or ev["p"] == qui):
            d.setdefault(ev["e"], ev["an"])
    return d


def atteint(sans=(), effets=EFFETS, tout=False):
    """Avec toute la nature sous la main, que peut-on finir par faire si l'on retire ces effets ? (dit si une paire est forcée)"""
    haut = {}

    def met(port, l):
        if l > haut.get(port, -99):
            haut[port] = l
            return True
        return False
    for s in SOURCES:
        met(s, 0)
    met("eau_ouverte", 0)
    su = set()
    while True:
        bouge = False
        for m in TROUVEES:
            if M[m]["prof"] <= haut.get("creuse", 0) + 1e-9 and met(m, 0):
                bouge = True
                for q, l in M[m]["q"].items():
                    met(q, l)
        for e, d in effets.items():
            if e in su or e in sans or any(haut.get(p, -99) < n - 1e-9 for p, n, _ in d["prend"]):
                continue
            su.add(e)
            bouge = True
            for port, _, b in d["rend"]:
                met(port, b)
                if port in M:
                    for q, l in M[port]["q"].items():
                        met(q, l)
        if not bouge:
            return (su, haut) if tout else su


def brouiller(graine, force):
    """Les mêmes effets, avec des seuils déplacés au hasard : l'ordre tient-il à nos chiffres ?"""
    r = random.Random(f"brouille|{graine}")
    prof = profondeurs.dessiner(graine)
    neufs = {}
    for e, d in EFFETS.items():
        d = dict(d)
        d["prend"] = [(p, n if p not in AXES or n < .6 else max(.3, n + force * (2 * r.random() - 1)), q) for p, n, q in d["prend"]]
        d["prix"] = d["prix"] * 10 ** (force * (2 * r.random() - 1))
        neufs[e] = d
    refaits = 0
    for _ in range(40):                                # un seuil déplacé peut fermer une porte pour tout le monde : on rend leur seuil à ceux-là, et on les compte
        su, haut = atteint(effets=neufs, tout=True)
        ferme = [e for e in EFFETS if e not in su and all(haut.get(p, -99) >= n - 1e-9 for p, n, _ in EFFETS[e]["prend"])]
        if not ferme:
            break
        for e in ferme:
            neufs[e]["prend"] = EFFETS[e]["prend"]
        refaits += len(ferme)
    return dict(prof, refaits=refaits, effets=dict(neufs, **prof["effets"]))


def fa(a):
    g, genre, force = a
    w = Monde(g, genre, fin=9000, profondeurs=brouiller(g, force) if force else None).vivre()
    d = premiers(w)
    par = [premiers(w, p.id) for p in w.peuples if p.ne < 4000]
    return g, genre, force, {f"{x}<{y}": (d.get(x), d.get(y)) for x, y in PAIRES}, {f"{x}<{y}": [(q.get(x), q.get(y)) for q in par] for x, y in PAIRES}


# ------------------------------------------------------------------ b) les signatures
DATES = [3000, 5000, 6000, 7000, 8000, 10000, 13000, 16000]


def fb(a):
    g, genre = a
    types = MONDES[genre][0]
    w = Monde(g, genre, fixe=dict(enumerate(types))).vivre()
    out = []
    for t in DATES:
        vu = {}
        for h in w.histo:
            if h[0] <= t:
                vu[h[1]] = h
        for i, h in vu.items():
            p = w.peuples[i]
            if p.ne < 4000 and t - h[0] < 200:
                out.append((g, genre, p.lieu["type"], t, h[5]))
    chaines, noms = set(), collections.Counter()
    for ev in w.evts:
        if ev["genre"] == "usage":
            chaines.add((ev["besoin"], ev["e"]) + tuple(ev["source"]))
    ages = {p.id: [ev["e"] for ev in w.evts if ev["genre"] == "age" and ev["p"] == p.id] for p in w.peuples if p.ne < 4000}
    sus = {p.id: sorted(p.connu) for p in w.peuples if p.ne < 4000}
    return out, len(chaines), [(w.peuples[i].lieu["type"], a) for i, a in ages.items()], [(w.peuples[i].lieu["type"], s) for i, s in sus.items()]


def dist(x, y, e):
    return math.sqrt(sum(((a - b) / s) ** 2 for a, b, s in zip(x, y, e)) / len(e))


# ------------------------------------------------------------------ c) les profondeurs
def fc(a):
    g, genre = a
    w = Monde(g, genre).vivre()
    pf = [e for e, d in w.effets.items() if d["profond"]]
    d = premiers(w)
    qui = max((p for p in w.peuples if p.pop > 1 and p.v), key=lambda p: (len([e for e in p.connu if e in pf]), p.pop))
    return dict(g=g, genre=genre, c=w.prof["constantes"], total=len(pf), sus={e: d[e] for e in pf if e in d}, ages=[ev["e"] for ev in w.evts if ev["genre"] == "age" and ev["p"] == qui.id and w.effets[ev["e"]]["profond"]],
                sig=w.nombres(qui), nom=qui.nom, mondes=[(w.peuples[ev["p"]].nom, ev["an"]) for ev in w.evts if ev["genre"] == "monde"], pop=sum(p.pop for p in w.peuples),
                sep=[(w.peuples[ev["p"]].nom, ev["an"], ev["raison"]) for ev in w.evts if ev["genre"] == "separe" and ev["raison"] != "place"],
                chaine={b: (w.source(qui.v, t[1], t[4])[0], qui.v.N[t[1]][1]) for b, t in qui.v.tete.items()})


# ------------------------------------------------------------------ d) les chutes
def fd(a):
    g, genre = a
    w = Monde(g, genre).vivre()
    ch = []
    for ev in w.evts:
        if ev["genre"] != "chute":
            continue
        apres = {}
        for x in w.evts:
            if x["genre"] == "reprise" and x["p"] == ev["p"] and x["e"] in ev["perdus"] and x["an"] >= ev["an"]:
                apres.setdefault(x["e"], x["an"] - ev["an"])
        rel = next((h[0] - ev["an"] for h in w.histo if h[1] == ev["p"] and h[0] > ev["an"] and h[3] >= ev["de"] - .05), None)
        ch.append(dict(g=g, p=ev["p"], an=ev["an"], cause=ev["cause"], E=ev["de"], n=len(ev["perdus"]), repris=len(apres), delai=sorted(apres.values()), releve=rel))
    return dict(g=g, genre=genre, chutes=ch, peuples=[(p.id, p.nom, p.ne, p.pop > 1) for p in w.peuples], eteints=sum(1 for e in w.evts if e["genre"] == "eteint"), oublis=sum(1 for e in w.evts if e["genre"] == "oubli"))


# ------------------------------------------------------------------ e) la cause dite est-elle vraie ? On la retire, et on regarde.
def fe(a):
    g, genre, ev, genre_cause, sans = a
    w = Monde(g, genre, sans=sans, fin=ev["an"] + 900)
    while w.an < ev["an"] + 900:
        w.avancer()
        if ev["e"] in w.peuples[ev["p"]].connu if ev["p"] < len(w.peuples) else False:
            break
    an = next((x["an"] for x in w.evts if x["genre"] in ("trouve", "reprise") and x["p"] == ev["p"] and x["e"] == ev["e"]), None)
    return genre_cause, ev["e"], ev["an"], an


def cas_e(g, genre, combien):
    """On tire des inventions au hasard dans un monde neuf, et l'on prépare le retrait de chaque cause annoncée (et d'une cause au hasard, pour comparer)."""
    w = Monde(g, genre, fin=9500).vivre()
    r = random.Random(f"e|{g}")
    L = [ev for ev in w.evts if ev["genre"] == "trouve" and w.peuples[ev["p"]].ne == 0 and ev["an"] > 1500]
    cas, maillons = [], collections.Counter()
    for ev in w.evts:
        if ev["genre"] not in ("usage", "bloc"):
            maillons[(ev["genre"], len([x for x in texte.cause(w, ev) if x]))] += 1
    for ev in r.sample(L, min(combien, len(L))):
        q = (ev["p"],)
        ev = {k: ev[k] for k in ("an", "p", "e", "besoin", "permis", "voisin")}
        if ev["besoin"]:
            cas.append((g, genre, ev, "besoin", {"besoin": (ev["besoin"],), "qui": q}))
        pm = ev["permis"]
        if pm and pm["par"][0] == "e" and not w.effets[pm["par"][1]]["depart"]:
            cas.append((g, genre, ev, "permis", {"effet": (pm["par"][1],), "qui": q}))
        elif pm and pm["par"][0] == "i":
            cas.append((g, genre, ev, "vendeur", {"paire": (ev["p"], pm["par"][2])}))
        if ev["voisin"] is not None:
            cas.append((g, genre, ev, "voisin", {"paire": (ev["p"], ev["voisin"])}))
        avant = [x["e"] for x in w.evts if x["genre"] == "trouve" and x["p"] == ev["p"] and x["an"] < ev["an"] and (not pm or x["e"] != pm["par"][1])]
        if avant:
            cas.append((g, genre, ev, "au hasard", {"effet": (avant[int(r.random() * len(avant))],), "qui": q}))
    return cas, maillons


def lancer(f, L):
    with ProcessPoolExecutor(NPROC) as ex:
        return list(ex.map(f, L))


def main():
    q, g0, n = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    graines = [(g0 + i, GENRES[i % 4]) for i in range(n)]
    if q == "a":
        tout = atteint()
        forcee = {f"{x}<{y}": y not in atteint((x,)) for x, y in PAIRES}
        print("tout s'atteint :", len(tout), "/", len(EFFETS))
        L = [(g0 + i, "nôtre", 0) for i in range(n)] + [(g0 + i, k, 0) for k in GENRES[1:] for i in range(max(2, n // 4))] + [(g0 + i, "nôtre", f) for f in (.2, .4) for i in range(max(2, n // 2))]
        R = lancer(fa, L)
        for nom, sel in (("pays comme les nôtres", lambda r: r[1] == "nôtre" and not r[2]), ("autres pays", lambda r: r[1] != "nôtre"), ("seuils bougés de 0,2", lambda r: r[2] == .2), ("seuils bougés de 0,4", lambda r: r[2] == .4)):
            S = [r for r in R if sel(r)]
            libre = juste = 0
            det = {}
            for k in forcee:
                ok = sum(1 for r in S if r[3][k][0] is not None and (r[3][k][1] is None or r[3][k][0] < r[3][k][1]))
                det[k] = ok / len(S)
                if not forcee[k]:
                    libre += len(S)
                    juste += ok
            pp = [(x, y) for r in S for k in forcee for x, y in r[4][k] if x is not None and y is not None]
            print(f"\n{nom} ({len(S)} mondes) : paires justes dans la majorité des mondes {sum(v > .5 for v in det.values())}/20 ; en moyenne {100 * st.mean(det.values()):.0f} % ; paires libres {100 * juste / max(1, libre):.0f} % ; dans chaque peuple {100 * sum(x < y for x, y in pp) / max(1, len(pp)):.0f} %")
            print("  ", "  ".join(f"{k}{'*' if forcee[k] else ''} {100 * v:.0f}" for k, v in det.items()))
        print("* forcée : la seconde ne peut pas exister sans la première.  forcées :", sum(forcee.values()))
    if q == "b":
        R = lancer(fb, graines)
        X = [x for r in R for x in r[0]]
        e = [max(.05, st.pstdev([x[4][i] for x in X])) for i in range(10)]
        res = {}
        for t in DATES:
            Y = [x for x in X if x[3] == t]
            au, me = [], []
            for i in range(len(Y)):
                for j in range(i):
                    a, b = Y[i], Y[j]
                    if a[0] == b[0] and a[2] != b[2]:
                        au.append(dist(a[4], b[4], e))
                    if a[0] != b[0] and a[2] == b[2]:
                        me.append(dist(a[4], b[4], e))
            res[t] = (st.mean(au), st.mean(me), st.mean(au) / st.mean(me))
            print(t, "pays différents, même monde %.2f ; même pays, deux mondes %.2f ; rapport %.2f" % res[t], len(au), len(me))
        # combien de façons de vivre différentes ? on arrondit la signature à un pas d'écart
        for t in DATES:
            Y = [x for x in X if x[3] == t]
            print(t, "signatures", len({tuple(round(a / s) for a, s in zip(x[4], e)) for x in Y}), "pour", len(Y), "peuples ; écart de chaque nombre", [round(st.pstdev([x[4][i] for x in Y]) / e[i], 2) for i in range(10)])
        print("chaînes différentes par monde", st.mean(r[1] for r in R))
        ag = [(x, tuple(a)) for r in R for x, a in r[2]]
        print("suites d'âges différentes", len({a for _, a in ag}), "/", len(ag), "; âges portés", collections.Counter(e_ for _, a in ag for e_ in a).most_common(40))
        J = [len(set(a) & set(b)) / len(set(a) | set(b)) for r in R for i, (x, a) in enumerate(r[3]) for y, b in r[3][:i] if x != y]
        print("savoirs communs entre deux pays à la fin", round(st.mean(J), 3))
        # lequel des nombres sépare les pays ? part de la variance expliquée par le type de pays
        for t in DATES:
            Y = [x for x in X if x[3] == t]
            r2 = []
            for i in range(10):
                gr = collections.defaultdict(list)
                for x in Y:
                    gr[x[2]].append(x[4][i])
                m = st.mean(x[4][i] for x in Y)
                tot = sum((x[4][i] - m) ** 2 for x in Y)
                r2.append(round(sum(len(v) * (st.mean(v) - m) ** 2 for v in gr.values()) / tot, 2) if tot > 1e-9 else 0)
            print(t, "part due au pays :", r2)
    if q == "c":
        R = lancer(fc, graines)
        json.dump(R, open("./c.json", "w", encoding="utf-8"), ensure_ascii=False)
        print("effets profonds atteints", round(st.mean(len(r["sus"]) / r["total"] for r in R), 2), [f"{len(r['sus'])}/{r['total']}" for r in R])
        J = [len(set(a["sus"]) & set(b["sus"])) / max(1, len(set(a["sus"]) | set(b["sus"]))) for i, a in enumerate(R) for b in R[:i]]
        print("profondeurs communes entre deux mondes", round(st.mean(J), 2), "min", round(min(J), 2), "max", round(max(J), 2))
        print("suites d'âges profonds différentes", len({tuple(r["ages"]) for r in R}), "/", len(R))
        e = [max(.05, st.pstdev([r["sig"][i] for r in R])) for i in range(10)]
        print("étendue des dix nombres à la fin", [(round(min(r["sig"][i] for r in R), 2), round(max(r["sig"][i] for r in R), 2)) for i in range(10)])
        for r in R:
            print(r["g"], r["genre"], r["nom"], "pop", texte.nombre(r["pop"]), "mondes", len(r["mondes"]), [m for m in r["mondes"] if m[0] in ("la Terre sœur", "le Monde sombre")], "âges", r["ages"], r["c"])
    if q == "d":
        R = lancer(fd, graines)
        C = [c for r in R for c in r["chutes"]]
        n_p = [sum(1 for c in r["chutes"] if c["p"] == p[0]) for r in R for p in r["peuples"]]
        print("chutes par monde", [len(r["chutes"]) for r in R], "moyenne", round(st.mean(len(r["chutes"]) for r in R), 1))
        print("peuples sans chute", round(sum(x == 0 for x in n_p) / len(n_p), 2), "; plus de 8 chutes", sum(x > 8 for x in n_p), "/", len(n_p))
        print("causes", collections.Counter(c["cause"] for c in C))
        for a, b, nom in ((0, 3, "clans"), (3, 5.5, "pays"), (5.5, 20, "planète")):
            print(" ", nom, sum(a <= c["E"] < b for c in C), collections.Counter(c["cause"] for c in C if a <= c["E"] < b))
        per = [c for c in C if c["n"]]
        print("savoirs perdus par chute", round(st.mean(c["n"] for c in C), 1), "; repris", round(sum(c["repris"] for c in per) / sum(c["n"] for c in per), 2), "; délai médian", st.median([x for c in per for x in c["delai"]]))
        rel = [c["releve"] for c in C if c["releve"] is not None]
        print("se relève", round(len(rel) / len(C), 2), "; en", st.median(rel), "ans (médiane)")
        print("éteints", sum(r["eteints"] for r in R), "; oublis", sum(r["oublis"] for r in R))
        for r in R:
            print(r["g"], r["genre"], collections.Counter(r["peuples"][c["p"]][1] for c in r["chutes"]).most_common(9))
    if q == "e":
        cas, mail = [], collections.Counter()
        for c, m in lancer2(cas_e, [(g, k, 9) for g, k in graines]):
            cas += c
            mail += m
        print("cas", len(cas), "; maillons par événement", dict(collections.Counter({k: v for k, v in mail.items()})))
        R = lancer(fe, cas)
        json.dump(R, open("./e.json", "w", encoding="utf-8"), ensure_ascii=False)
        for k in ("besoin", "permis", "vendeur", "voisin", "au hasard"):
            L = [(a, b if b is not None else a + 900) for c, _, a, b in R if c == k]
            if L:
                d = [b - a for a, b in L]
                print(f"{k:10} {len(L):4} cas ; plus tard d'au moins 30 ans : {100 * sum(x >= 30 for x in d) / len(d):.0f} % ; retard médian {st.median(d):.0f} ans ; jamais dans les 900 ans : {100 * sum(b is None for c, _, a, b in R if c == k) / len(L):.0f} % ; plus tôt de 30 ans {100 * sum(x <= -30 for x in d) / len(d):.0f} %")


def _s(a):
    return cas_e(*a)


def lancer2(f, L):
    with ProcessPoolExecutor(NPROC) as ex:
        return list(ex.map(_s, L))


if __name__ == "__main__":
    main()
