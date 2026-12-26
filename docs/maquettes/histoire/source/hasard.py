"""hasard.py REGLAGE.json RANG PREMIERE_GRAINE NOMBRE SORTIE.json : des mondes tires au sort (terres, plantes, betes, minerais, voisins). Que voit-on toujours ? jamais ? parfois ?"""
import sys, json, random, multiprocessing as mp
import moteur as M, juge, ages
from monde_reel import corrige
LIEUX = {  # ce que chaque sorte de pays donne ; (chance, richesse max)
 "grand fleuve": dict(riviere=1, crue=.8, argile=1, roseau=1, pluie=.35, foret=.25, bois=.3, pierre=.4, mer=.3, steppe=.2),
 "plaine de pluie": dict(riviere=.7, crue=.2, argile=.8, pluie=.8, foret=.6, bois=.8, bois_haut=.6, pierre=.5, steppe=.3, mer=.3),
 "montagne": dict(montagne=1, riviere=.4, pluie=.5, foret=.5, bois=.6, bois_haut=.5, pierre=1, argile=.5, steppe=.3),
 "steppe": dict(steppe=1, vent=.9, riviere=.3, pluie=.3, argile=.4, bois=.15, pierre=.3),
 "cote et iles": dict(mer=1, vent=.7, pluie=.8, foret=.7, bois=.8, bois_haut=.7, argile=.6, pierre=.6, montagne=.4, riviere=.3),
 "grande foret": dict(foret=1, pluie=1, riviere=.7, bois=1, bois_haut=.9, bois_elastique=.6, argile=.6, pierre=.4)}
def terre(rng):
    n = rng.choice(list(LIEUX)); T = {k: min(1, max(.05, v * rng.uniform(.7, 1.2))) for k, v in LIEUX[n].items()}
    for r, c, h in (("silex", .8, .8), ("obsidienne", .3, .8), ("cuivre", .75, .9), ("etain", .3, .8), ("fer", .8, .9), ("plomb_argent", .5, .8), ("or", .5, .6), ("charbon", .4, .9), ("sel", .8, .8), ("salpetre_soufre", .5, .8), ("bois_elastique", .5, .8)):
        if rng.random() < c: T[r] = max(T.get(r, 0), rng.uniform(.3, h))
    froid = n in ("steppe",)
    for g, k in ((M.PLANTES, 1 if froid else 2 + (rng.random() < .4)), (M.BETES + ["ane"], rng.choice((0, 1, 2, 3))), (["coton", "lin", "soie"], rng.choice((0, 1, 2)))):
        for r in rng.sample(g, k): T[r] = rng.uniform(.4, 1) * (.35 if froid and r in M.PLANTES else 1)
    if rng.random() < .8: T["chien"] = .7
    return n, T
D = None
def un(a):
    global D
    g, r = a
    if D is None: D = M.Donnees(corrige=corrige)
    M.R.update(r); rng = random.Random(1000 + g); P = []; L = []
    for i in range(9):
        n, T = terre(rng); L.append(n); P.append(M.Peuple(D, f"p{i}", T, rng.uniform(.1, .55), rng.uniform(.3, 1.8)))
    X = [(rng.random(), rng.random()) for _ in P]
    for i, p in enumerate(P):
        o = sorted(range(9), key=lambda j: (X[i][0] - X[j][0]) ** 2 + (X[i][1] - X[j][1]) ** 2)[1:4]; p.voisins = [P[j] for j in o]
    m = M.Monde(D, P, g, -10000, 40); d = {p.nom: {} for p in P}; lignes = {p.nom: [] for p in P}
    while m.an < 1850:
        m.pas()
        for p in P:
            for k, f in juge.TEST.items():
                if k not in d[p.nom] and f(p): d[p.nom][k] = m.an
            x = ages.matiere(p)
            if not lignes[p.nom] or lignes[p.nom][-1][1] != x: lignes[p.nom].append((m.an, x))
    return dict(g=g, lieux=L, d=d, terre={p.nom: p.terre for p in P}, matiere=lignes, ordre={p.nom: ages.ordre(p) for p in P}, commande={p.nom: max(p.idees["qui_commande"], key=p.idees["qui_commande"].get) if p.idees.get("qui_commande") else None for p in P},
                vie={p.nom: ages.vie(p) for p in P}, dens={p.nom: p.dens for p in P}, nb={p.nom: len(p.connu) for p in P}, chutes={p.nom: [(c[0], c[2]) for c in p.chron if c[1] == "chute"] for p in P})
if __name__ == "__main__":
    r = json.load(open(sys.argv[1]))[int(sys.argv[2])][2]; a, n = int(sys.argv[3]), int(sys.argv[4])
    with mp.Pool(8) as P: L = P.map(un, [(a + i, r) for i in range(n)], chunksize=1)
    json.dump(L, open(sys.argv[5], "w")); print(len(L), "mondes")
