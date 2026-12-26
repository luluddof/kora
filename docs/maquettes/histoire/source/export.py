"""export.py REGLAGE.json RANG SORTIE.json cas:graine ... : enregistre des mondes entiers pour l'explorateur (une page a regarder)."""
import sys, json, multiprocessing as mp
import moteur as M, juge, ages
from monde_reel import monde, corrige
from etsi import CAS
PAS = 200
FILS = ("champ", "elevage", "cueillette", "peche", "textile", "metal", "argile", "transport_terre", "transport_eau", "combustible", "mine", "support", "memoire", "gouvernement", "echange")     # celles que la page montre
def serre(L, noms):
    """Chaque etat identique n'est ecrit qu'une fois ; les noms deviennent des numeros. Dix fois plus leger."""
    T, vu, I, ni = [], {}, [], {}
    def n(x):
        if x not in ni: ni[x] = len(I); I.append(x)
        return ni[x]
    def t(x):
        k = json.dumps(x, separators=(",", ":"))
        if k not in vu: vu[k] = len(T); T.append(x)
        return vu[k]
    for w in L:
        for r, S in w["suite"].items():
            w["suite"][r] = [[e["an"], e["dens"], n(e["maitre"]), t([n(e["age"][k]) for k in e["age"]]), [round(100 * x) for x in e["W"]], [i for i, x in enumerate(e["X"]) if x > .25] and [y for i, x in enumerate(e["X"]) if x > .25 for y in (i, round(100 * x))],
                              t([y for q, i in e["idee"].items() for y in (n(q), n(i))]), t([y for i, x in e["armes"].items() for y in (n(i), round(20 * x))]), [t([n(o)] + [y for i, x in d.items() for y in (n(i), round(20 * x) or 1)]) for o, d in e["u"].items()], t([y for q, i in e["riv"].items() for y in (n(q), n(i))])] for e in S]
    return T, I
D = None
OPS = [("champ", "preparer"), ("champ", "arroser"), ("champ", "fumer"), ("champ", "moudre"), ("textile", "nettoyer"), ("textile", "filer"), ("textile", "tisser"), ("metal", "extraire"), ("metal", "reduire"),
       ("transport_terre", "tirer"), ("transport_eau", "pousser"), ("combustible", "trouver"), ("gouvernement", "decider"), ("memoire", "noter"), ("mine", "assecher"), ("support", "inscrire"), ("echange", "payer"), ("argile", "cuire")]
def un(a):
    global D
    cas, g, r = a
    if D is None: D = M.Donnees(corrige=corrige)
    M.R.update(r); m = monde(D, g, dt=20, **CAS[cas]); S = {p.nom: [] for p in m.p}; prochain = -10000; dates = {p.nom: {} for p in m.p}
    while m.an < 1850:
        m.pas()
        for p in m.p:
            for k, f in juge.TEST.items():
                if k not in dates[p.nom] and f(p): dates[p.nom][k] = round(m.an)
        if m.an >= prochain:
            prochain += PAS
            for p in m.p:
                u = {}
                for c in p.u:
                    if c[0] in FILS and len(p.u[c]) and p.act.get(c[0], 0) > .02: u[c[0] + ":" + c[1]] = {t: round(x, 2) for t, x in p.u[c].items() if x > .04}
                S[p.nom].append(dict(an=round(m.an), dens=round(p.dens, 2), surplus=round(p.surplus, 2), vivre={k: round(p.act.get(k, 0), 2) for k in M.VIVRES}, u=u, F=[round(p.F[f], 1) for f in M.FONC], W=[round(p.W[x], 2) for x in M.GR],
                                     X=[round(p.X[t], 2) for t in M.TENS], idee={q: max(d, key=d.get) for q, d in p.idees.items() if d}, armes={i: round(x, 2) for i, x in p.a.items() if x > .02}, riv={q: sorted(d, key=d.get)[-2] for q, d in p.idees.items() if len(d) > 1 and sorted(d.values())[-2] > .25}, age=ages.age(p), maitre=p.vassal.nom if p.vassal else ""))
    return dict(cas=cas, graine=g, dates=dates, suite=S, chron={p.nom: [(c[0], c[1], c[2], [str(x) for x in c[3]]) for c in p.chron if c[1] != "generation" or c[3][0] in ("3", 3)] for p in m.p})
if __name__ == "__main__":
    r = json.load(open(sys.argv[1]))[int(sys.argv[2])][2]; T = [(x.split(":")[0], int(x.split(":")[1]), r) for x in sys.argv[4:]]
    with mp.Pool(min(8, len(T))) as P: L = P.map(un, T, chunksize=1)
    D = M.Donnees(corrige=corrige)
    noms = {}
    for B in (D.phen, D.tech, D.arme, D.idee, D.fil, D.region, D.facon, D.quest): noms.update({k: v.get("nom", k) for k, v in B.items()})
    cles = list(L[0]["suite"][next(iter(L[0]["suite"]))][0]["age"]); T, I = serre(L, noms)
    idees = {i: dict(q=x["question"], r=x["reponse"], o=x.get("geste_ouvert", ""), f=x.get("geste_ferme", ""), v=[k for k in x.get("rivales", []) if k in D.idee], p=x.get("favorise", []), i=x.get("interdit", [])) for i, x in D.idee.items()}
    duel = {i: [sorted({b for (a, b), v in D.duel.items() if a == i and v > 1.1} | {a for (a, b), v in D.duel.items() if b == i and v < .9}), sorted({b for (a, b), v in D.duel.items() if a == i and v < .9} | {a for (a, b), v in D.duel.items() if b == i and v > 1.1})] for i in D.arme}
    json.dump(dict(idees=idees, duel=duel, mondes=L, T=T, I=I, cles=cles, noms=noms, ops={f"{f['id']}:{o[0]}": o[1] for f in D.fil.values() for o in f["operations"]}, fonc=M.FONC, gr=M.GR, tens=M.TENS, quest={q["id"]: q["nom"] for q in D.quest.values()},
                   histoire={t["id"]: dict(sorte=t.get("sorte"), ferme=t.get("ferme"), sans=t.get("sans")) for t in D.tech.values()}, reperes={k: q["dates"] for k, q in D.repere.items() if k in juge.TEST}), open(sys.argv[3], "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
