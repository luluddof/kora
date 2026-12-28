"""Écrire les données de la page : un monde entier à explorer, une chaîne à ouvrir, trois mondes à comparer, trois futurs."""
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from moteur import Monde, CHER
from nature import AXES, BESOINS, M, SOURCES, TROUVEES
import profondeurs
import texte as T

AX = list(AXES)
INF = 99.0


def places(effets):
    """Pour chaque effet, le moins de chaque puissance qu'il faut avoir atteint pour y arriver, par n'importe quel chemin."""
    donne = {}
    for e, d in effets.items():
        for port, _, b in d["rend"]:
            donne.setdefault(port, []).append((b, e))
            if port in M:
                for q, l in M[port]["q"].items():
                    donne.setdefault(q, []).append((l, e))
    for m in TROUVEES:
        donne.setdefault(m, []).append((0, "*" + m))
        for q, l in M[m]["q"].items():
            donne.setdefault(q, []).append((l, "*" + m))
    for s in list(SOURCES) + ["eau_ouverte"]:
        donne.setdefault(s, []).append((0, "="))
    pos = {}
    for k, a in enumerate(AX):
        P = {e: INF for e in effets}
        P["="] = 0.0
        for m in TROUVEES:
            P["*" + m] = INF
        for _ in range(60):
            bouge = False
            for x in P:
                if x == "=":
                    continue
                if x[0] == "*":
                    f = M[x[1:]]["prof"]
                    y = min((P[j] for l, j in donne.get("creuse", ()) if l >= f), default=INF) if f > .1 else 0.0
                else:
                    y = 0.0
                    for port, niv, q in effets[x]["prend"]:
                        z = min((P[j] for l, j in donne.get(port, ()) if l >= niv - 1e-9 and j != x), default=INF)
                        y = max(y, z, niv if port == a else 0)
                if y < P[x] - 1e-9:
                    P[x] = y
                    bouge = True
            if not bouge:
                break
        for e in effets:
            pos.setdefault(e, []).append(round(P[e], 2) if P[e] < INF else None)
    return pos


def arbre(w, v, e):
    """La chaîne d'un effet, bloc par bloc : {n° : (nom, sorte, [enfants])}. On ne tourne jamais en rond."""
    N, pile, rac = {}, [v.idx[e]], v.idx[e]
    while pile:
        i = pile.pop()
        if i in N:
            continue
        c = v.N[i]
        enf = []
        for r in range(len(v.besoin[i])):
            j = w.fournisseur(v, i, r, sens=True)
            if j is not None:
                enf.append(j)
                pile.append(j)
        if c[0] == "e":
            d = w.effets[c[1]]
            N[i] = [d["nom"], "e", enf, c[1], d["phrase"]]
        elif c[0] == "s":
            N[i] = [SOURCES.get(c[1], "de l'eau libre"), "s", enf, c[1], ""]
        else:
            n = M[c[1]]["nom"]
            N[i] = [n + (f" (vient {T.de(w.peuples[c[2]].nom)})" if c[0] == "i" else ""), c[0], enf, c[1], ""]
    # combien de fois chaque bloc sert, si l'on déplie tout
    ordre, vu = [], set()

    def visite(i):
        if i in vu:
            return
        vu.add(i)
        for j in N[i][2]:
            visite(j)
        ordre.append(i)
    visite(rac)
    fois = {i: 0 for i in N}
    fois[rac] = 1
    for i in reversed(ordre):
        for j in N[i][2]:
            fois[j] += fois[i]
    prof = {}
    for i in ordre:
        prof[i] = 1 + max((prof[j] for j in N[i][2]), default=0)
    return dict(racine=rac, blocs={i: x + [fois[i]] for i, x in N.items()}, total=sum(fois.values()), profondeur=prof[rac], sortes=len(N))


def suivre(g, genre, cibles=(), leger=False):
    w = Monde(g, genre)
    sus, hauts, hist, arbres, vies = {}, {}, {}, {}, []
    der_photo, w.pieces = -99, {}
    while w.an < w.fin:
        w.avancer()
        an = round(w.an)
        photo = w.an - der_photo >= 40
        if photo:
            der_photo = w.an
        for p in w.peuples:
            S = sus.setdefault(p.id, {})
            K = set(p.connu) if p.pop > 1 else set()
            for e in sorted(K):
                if e not in S or S[e][-1][1] is not None:
                    S.setdefault(e, []).append([an, None])
            for e, L in S.items():
                if e not in K and L[-1][1] is None:
                    L[-1][1] = an
            if p.v is None or p.pop < 1:
                continue
            pc = w.pieces.setdefault(p.id, {})                 # avec quoi c'est fait, la première fois : les effets, pas les matières
            for e in sorted(K):
                if e not in pc and not w.effets[e]["depart"] and e in p.v.idx and p.v.cout[p.v.idx[e]] < CHER:
                    pc[e] = sorted({p.v.N[j][1] for _, j, _ in w.fournisseurs(p.v, p.v.idx[e]) if j is not None and p.v.N[j][0] == "e"})
            H = hauts.setdefault(p.id, {})
            for port, l in p.v.haut.items():
                L = H.setdefault(port, [])
                l = round(l, 2)
                if not L or abs(L[-1][1] - l) > .12 or (l > -9) != (L[-1][1] > -9):
                    L.append([an, l])
            if photo:
                hist.setdefault(p.id, []).append([an, round(p.pop), [round(max(0, p.v.haut.get(a, 0)), 2) for a in AX], p.age, w.nombres(p),
                                                  {b: T.nom_chaine(w.effets, w_e(p, b), *w.source(p.v, p.v.tete[b][1], p.v.tete[b][4])) for b in BESOINS if b in p.v.tete},
                                                  source_dit(w, w.origine(p.v, p.v.tete["S:travail"][1])) if "S:travail" in p.v.tete else ""])
            for c in cibles:
                if c not in arbres and c in p.connu:
                    hier, p.fait = p.fait, {}                  # la chaîne refaite de rien, sans les outils d'hier
                    v = w.voir(p, w.imports(p))
                    p.fait = hier
                    if v.cout[v.idx[c]] < CHER:
                        arbres[c] = dict(arbre(w, v, c), peuple=p.nom, an=an, nom=w.effets[c]["nom"])
    return w, sus, hauts, hist, arbres


def source_dit(w, n):
    """D'où vient la force, en deux mots."""
    if n[0] == "e":
        return {"bras": "les bras", "trait": "les bêtes", "roue_eau": "l'eau qui descend", "moulin_vent": "le vent", "lumiere_courant": "le soleil", "pierres_lourdes": "les pierres lourdes",
                "miroirs_ciel": "les miroirs du ciel", "puits_feu": "le feu sous nos pieds", "roue_mer": "la marée"}.get(n[1], w.effets[n[1]]["nom"])
    return M[n[1]]["nom"] if n[1] in M else SOURCES.get(n[1], n[1])


def w_e(p, b):
    return p.v.N[p.v.tete[b][1]][1]


def grand(a):
    g, genre, cibles = a
    w, sus, hauts, hist, arbres = suivre(g, genre, cibles)
    pos = places(w.effets)
    eff = {e: dict(n=d["nom"], f=d["phrase"], v=d["verbe"], c=d["chose"], d=[[a, b] for a, b, _ in d["prend"]], r=[[x, a, b] for x, a, b in d["rend"]], p=pos[e], m=d["metiers"], x=int(d["profond"]), o=int(d["depart"]),
                   k=d.get("dechet"), y=d["rendement"]) for e, d in w.effets.items()}
    cau = {}
    for ev in w.evts:
        if ev["genre"] in ("trouve", "reprise"):
            pm = ev.get("permis")
            cau.setdefault(ev["p"], {}).setdefault(ev["e"], []).append([ev["an"], T.cause(w, ev), pm["par"][1] if pm and pm["par"][0] == "e" else None, pm["port"] if pm else None])
    faits = {}
    for ev in w.evts:
        if ev["genre"] in ("chute", "separe", "monde", "age", "eteint", "oubli"):
            faits.setdefault(ev["p"], []).append([ev["an"], ev["genre"], T.dire(w, ev), T.cause(w, ev)])
    return dict(graine=g, genre=genre, fin=w.fin, effets=eff, peuples=[dict(n=p.nom, t=p.lieu["type"], ne=p.ne, astre=p.lieu["astre"], mere=p.mere) for p in w.peuples],
                sus=sus, hauts=hauts, hist={i: [h[:4] for h in L] for i, L in hist.items()}, causes=cau, pieces=w.pieces, faits=faits, arbres=arbres, constantes=w.prof["constantes"])


def resume(a):
    """Un monde en court : le peuple le plus nombreux à chaque moment, ce qu'il fait pour vivre, ses dix nombres, ses autres mondes."""
    g, genre = a
    w, sus, hauts, hist, _ = suivre(g, genre)
    dates = list(range(500, w.fin + 1, 250))
    lig = []
    for t in dates:
        best = None
        for i, L in hist.items():
            if w.peuples[i].lieu["astre"]:
                continue
            h = next((h for h in reversed(L) if h[0] <= t), None)
            if h and t - h[0] < 200 and (best is None or h[1] > best[1][1]):
                best = (i, h)
        i, h = best
        lig.append([t, w.peuples[i].nom, h[1], w.effets[h[3]]["nom"] if h[3] else None, h[4], h[5], h[6]])
    pr = {}
    for ev in w.evts:
        if ev["genre"] == "trouve":
            pr.setdefault(ev["e"], (ev["an"], ev["p"], T.cause(w, ev)))
    prof = sorted((x[0], w.effets[e]["nom"], w.effets[e]["phrase"], w.peuples[x[1]].nom, x[2], e) for e, x in pr.items() if w.effets[e]["profond"])
    monde = [(ev["an"], w.peuples[ev["p"]].nom, w.peuples[ev["mere"]].nom) for ev in w.evts if ev["genre"] == "monde"]
    sep = [(ev["an"], w.peuples[ev["p"]].nom, ev["raison"], T.cause(w, ev)) for ev in w.evts if ev["genre"] == "separe" and ev["raison"] != "place"]
    fin = {w.peuples[i].nom: [L[-1][1], L[-1][3] and w.effets[L[-1][3]]["nom"], L[-1][4]] for i, L in hist.items() if w.peuples[i].pop > 1}
    chutes = [(ev["an"], w.peuples[ev["p"]].nom, T.CAUSES[ev["cause"]]) for ev in w.evts if ev["genre"] == "chute"]
    return dict(graine=g, genre=genre, pays=[p.nom for p in w.peuples if not p.lieu["astre"]], lignes=lig, profonds=prof, mondes=monde, separes=sep, fin=fin, chutes=chutes, constantes=w.prof["constantes"],
                jamais=[d["nom"] for e, d in w.effets.items() if d["profond"] and e not in pr],
                premiers={e: pr[e][0] for e in ("champ", "ecriture", "cuivre", "fer", "vapeur", "dynamo", "sortir_ciel", "puce") if e in pr})


if __name__ == "__main__":
    g, genre = int(sys.argv[1]), sys.argv[2]
    d = grand((g, genre, ("sortir_ciel", "puce", "etoile_feu", "aimant_lance")))
    s = json.dumps(d, ensure_ascii=False, separators=(",", ":"))
    print(len(s), {k: len(json.dumps(x, ensure_ascii=False, separators=(",", ":"))) for k, x in d.items()})
    for c, a in d["arbres"].items():
        print(c, a["peuple"], a["an"], "total", a["total"], "prof", a["profondeur"], "sortes", a["sortes"], sorted(((x[-1], x[0]) for x in a["blocs"].values()), reverse=True)[:14], [(x[0], x[-1]) for x in a["blocs"].values() if x[3] in ("moudre", "roue_eau", "moulin_vent", "roue", "feu")])
    json.dump(d, open("./grand.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
