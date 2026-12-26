"""etsi.py REGLAGE.json RANG graines(1,2,3) cas,cas SORTIE.json : des mondes ou l'on change UNE chose. Garde de quoi compter les regularites (regularites.py)."""
import sys, json, multiprocessing as mp
import moteur as M, juge, ages
from monde_reel import monde, corrige
CAS = dict(temoin={}, sans_contact=dict(couper=True), sans_cheval=dict(sans=("cheval",)), sans_etain=dict(sans=("etain",)),
           sans_betes_de_trait=dict(sans=("boeuf", "buffle", "ane", "cheval", "chameau")), sans_argile=dict(sans=("argile",)), sans_charbon=dict(sans=("charbon",)),
           sans_cereales=dict(sans=("cereales_seches", "mil", "riz", "mais")), sans_croissant=dict(retire=("croissant_fertile",)))
D = None
def un(a):
    global D
    cas, g, r = a
    if D is None: D = M.Donnees(corrige=corrige)
    M.R.update(r); m = monde(D, g, dt=40, **CAS[cas]); d = {p.nom: {} for p in m.p}; F = {p.nom: dict(ecrit=None, etat=None, usages={}, dispersion=[], nb=[]) for p in m.p}
    while m.an < 1850:
        m.pas()
        for p in m.p:
            f = F[p.nom]
            for k, t in juge.TEST.items():
                if k not in d[p.nom] and t(p):
                    d[p.nom][k] = m.an
                    if k == "ecriture": f["ecrit"] = (p.F["coordonner"], [c[1] for c in p.chron if c[2] in ("ecriture_comptes", "ecriture_rituelle", "alphabet")][:1])
                    if k == "etat": f["etat"] = (p.F["conserver"], p.act.get("champ", 0), p.vassal is None, p.usage("tubercules_terre"), p.usage("piece_frappee"), any("etat" in d[v.nom] for v in p.voisins))
            if int(m.an) % 400 == 0:
                f["nb"].append((m.an, len(p.connu), round(p.dens, 2), round(p.F["coordonner"], 1), round(p.F["memoire"], 1), round(p.F["porter_terre"], 1), ages.matiere(p), round(p.usage("piece_frappee"), 2), round(p.presse, 2)))
            for t in ("bronze_etain", "araire", "papier", "chariot", "bas_fourneau"):
                u = p.usage(t)
                if u > 0: f["usages"].setdefault(t, []).append(round(u, 2))
    for p in m.p:
        ch = p.chron; pr = {}
        for c in ch:
            if c[1] in ("invente", "copie", "arme", "arme_copiee", "pense", "adopte_idee"): pr.setdefault(c[2], (c[0], c[1]))
        F[p.nom].update(d=d[p.nom], premier=pr, rare=sum(1 for t in p.connu if p.usage(t) < .1), connu=sorted(p.connu), F={k: round(v, 1) for k, v in p.F.items()}, dens=round(p.dens, 1), surplus=round(p.surplus, 2),
                        idees={q: max(x, key=x.get) for q, x in p.idees.items() if x}, chutes=[(c[0], int(c[2].split()[0]), c[3]) for c in ch if c[1] == "chute"], oublie=sum(c[1] == "oublie" for c in ch), age=ages.age(p),
                        voie={t: round(p.usage(t), 2) for t in ("haut_fourneau", "fonte_precoce", "bas_fourneau", "cheminee_tirage", "acier_creuset", "acier_fondu")})
        F[p.nom]["usages"] = {t: L[::2][:150] for t, L in F[p.nom]["usages"].items()}
    return cas, g, F
if __name__ == "__main__":
    r = json.load(open(sys.argv[1]))[int(sys.argv[2])][2]; G = [int(x) for x in sys.argv[3].split(",")]; C = sys.argv[4].split(",") if sys.argv[4] != "tout" else list(CAS)
    with mp.Pool(8) as P: S = P.map(un, [(c, g, r) for c in C for g in G], chunksize=1)
    json.dump(S, open(sys.argv[5], "w")); COL = ("agriculture", "roue", "cuivre", "bronze", "fer", "cavalerie", "ecriture", "etat", "empire", "monnaie", "imprimerie", "poudre", "vapeur")
    print(f"{'regions qui l_ont':22}" + "".join(f"{k[:9]:>10}" for k in COL))
    for c in C:
        L = [s[2] for s in S if s[0] == c]; print(f"{c:22}" + "".join(f"{sum(k in x['d'] for f in L for x in f.values()) / len(L):10.1f}" for k in COL))
