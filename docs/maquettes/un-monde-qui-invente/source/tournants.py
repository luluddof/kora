"""Les tournants d'un pays : on range les faits par ce qu'ils ont change, et l'on groupe les variantes d'un meme objet."""
from collections import defaultdict
import tout as T
GARDE = 16


def tournants(m, p):
    F = {int(n): f for n, f in m["faits"].items()}
    cite = defaultdict(list)
    for n, f in F.items():
        for c in f[4]:
            cite[c].append(n)
    mine = sorted(n for n, f in F.items() if f[1] == p and f[6])
    groupes, ouvert, deja, note = [], {}, defaultdict(int), {}
    for n in mine:
        f = F[n]
        if f[2] == "usage":
            besoin, forme = f[8]
            objet = f[3].split(" : ", 1)[1].split(" (avant")[0].split(". ")[0].rstrip(".")
            g = ouvert.get(besoin)
            if g and g["forme"] == forme:  # la meme idee, en mieux ou dans une autre matiere
                g["suite"].append(n)
                continue
            jumeau = next((h for h in reversed(groupes[-12:]) if h.get("objet") == objet and f[0] - F[h["n"]][0] <= 200), None)
            if jumeau:  # le meme objet repond a un autre besoin
                jumeau["mots"].append(T.N.POUR.get(besoin, besoin).capitalize() if not jumeau["mots"] else T.N.POUR.get(besoin, besoin))
                ouvert[besoin] = {"forme": forme, "suite": []}
                continue
            g = {"n": n, "forme": forme, "objet": objet, "suite": [], "mots": [], "besoin": besoin}
            ouvert[besoin] = g
            groupes.append(g)
        else:
            groupes.append({"n": n, "suite": [], "mots": []})
    vus = set()
    for g in groupes:
        n, f = g["n"], F[g["n"]]
        t = f[3]
        if f[2] == "usage":
            ns = [n, *g["suite"]]
            # la forme qui a le plus change la vie du pays parle pour le groupe
            enfants = {k for q in ns for c in (F[q][4][:1] + [q]) for k in cite[c] if F[k][2] != "usage" and F[k][0] >= f[0]}
            s = 1.1 * min(3, max(len(F[q][7]) for q in ns)) + sum({"destin": 1.6, "metier": .8, "idee": .7, "societe": .8}.get(F[k][2], 0) for k in list(enfants)[:4]) + .4 * (g["forme"] not in vus)
            vus.add(g["forme"])
        else:
            cle = t.split(" [")[0]
            d = deja[cle]
            deja[cle] += 1
            base = {"destin": 3.0, "societe": 1.9, "metier": 1.0, "idee": 1.5, "matiere": 2.2, "monde": 1.6}[f[2]]
            if t.startswith("Le pouvoir tombe"):
                base = 2.2
            elif "ne tiennent plus qu'une part" in t:
                base = 1.0
            s = base * (.45 ** d) + .4 * min(3, len(cite[n]))
        note[n] = s
    ordre = sorted(groupes, key=lambda g: -note[g["n"]])
    L = ordre[:GARDE - 4]
    L += [g for g in ordre[GARDE - 4:] if F[g["n"]][0] > 4500 and note[g["n"]] > .8][:5]  # la fin de l'histoire compte aussi
    out = []
    for g in sorted(L, key=lambda g: (F[g["n"]][0], g["n"])):
        mots = ([T.N.POUR.get(g["besoin"], g["besoin"]).capitalize()] + [w[0].lower() + w[1:] for w in g["mots"]]) if g["mots"] else []
        out.append([g["n"], g["suite"], mots])
    return out
