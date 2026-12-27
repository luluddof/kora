"""LA MEME DECOUVERTE DANS D'AUTRES MONDES. Un peuple voit bruler la poudre un jour donne. On garde le meme passe, puis on
joue DEUX suites avec elle et DEUX sans elle (autres tirages). Ce qui change plus qu'entre deux tirages vient d'elle."""
import json, sys
import tout as T
from poudre import FORMES
SOC = ("pop_etat", "plus_grande_ville", "hierarchie", "part_armee", "conseil", "plusieurs", "contrainte_", "duree_etat", "mise_decisive", "mur_contre_assaut", "defenseurs_un_jour", "usure_nature", "prix_combattant", "annees_combattant", "pillage")
def etat(mo, nom):
    p = mo.peuples[nom]; o = p.etat["o"]
    return {k: float(o[k]) for k in SOC} | {"murs": getattr(max(p.par_f.get("tenir_un_mur", ()), key=lambda t: t.part.get("tenir_un_mur", 0), default=None), "nom", "-")}
def une(a):
    graine, an, nom, fin = a
    mo = T.monde(graine, an)
    q = mo.peuples[nom]
    avant = {"caps": {k: round(v, 2) for k, v in q.caps.items()}, "metaux": T.Societe.metal(mo, q), "dom": T.photo(mo, q)["dom"], "soc": etat(mo, nom), "vu": {k: q.etat["vu"][k] for k in ("armure", "perce", "mur", "mur_ep", "mur_h", "pluie", "chaud", "cavaliers", "terrain")}}
    R = {"graine": graine, "an": an, "peuple": nom, "avant": avant, "avec": [], "sans": []}
    for k in (1, 2):
        for quoi in ("avec", "sans"):
            suivi = {}
            def voir(m, S=suivi):  # la part des gens qui prennent une forme a poudre, pour chaque besoin
                for q2 in m.peuples.values():
                    for f, L in q2.par_f.items():
                        pt = sum(t.part.get(f, 0) for t in L if t.modele.schema in FORMES)
                        if pt >= .05:
                            e = S.setdefault(f"{q2.nom}|{f}", [m.an - an, 0, 0, "", 0])
                            if pt > e[1]:
                                best = max((t for t in L if t.modele.schema in FORMES), key=lambda t: t.part.get(f, 0))
                                e[1:4] = [round(pt, 2), m.an - an, best.nom]
                            if pt >= .6 and not e[4]:
                                e[4] = m.an - an
            w = T.bifurquer(mo, graine * 100 + k, an + fin, T.montrer_la_poudre(nom) if quoi == "avec" else None, voir if quoi == "avec" else None)
            x = {"soc": {n: etat(w, n) for n in (nom, *T.MONDE[nom][4])}}
            if quoi == "avec":
                F = [f for f in w.faits if f.an >= an]
                x["formes"] = [(f.an, f.peuple, f.cle[1], f.texte) for f in F if f.genre in ("neuf", "derive", "copie", "mieux") and len(f.cle) > 1 and f.cle[1] in FORMES]
                noms = {n for q2 in w.peuples.values() for t in q2.tenus.values() if t.modele.schema in FORMES for n in [t.nom]}
                x["usages"] = [(f.an, f.peuple, f.texte) for f in F if f.genre == "usage" and any(y in f.texte for y in noms | {"tube à main", "tube à boulets", "flèches à feu", "lance à feu", "pétards", "pot qui éclate", "poudre "})]
                n0 = next((f.n for f in F if f.cle and f.cle[-1] == "la_poudre_qui_brule"), 0)
                suite, vus = [], {n0}
                for f in F:
                    if any(c in vus for c in f.causes):
                        vus.add(f.n)
                        if f.genre in ("monde", "societe", "effort") or f.genre == "usage" and not any(y in f.texte for y in noms):
                            suite.append((f.an, f.peuple, f.genre, f.texte))
                x["suites"] = suite[:40]
                x["suivi"] = suivi
                x["fin"] = {n: {"niveau": round(q2.caps.get("poudre", 0), 1), "dom": {f: t.nom for f in q2.par_f if (t := max(q2.par_f[f], key=lambda t: t.part.get(f, 0))).modele.schema in FORMES}} for n, q2 in w.peuples.items() if q2.caps.get("poudre")}
            R[quoi].append(x)
    return R
if __name__ == "__main__":
    from multiprocessing import Pool
    AN, G = {"tot": (3000, 1), "leger": (7000, 31), "lourd": (7000, 32)}[sys.argv[1]]
    J = [(G, AN, n, 2500) for n in T.MONDE]
    with Pool(5, maxtasksperchild=1) as p:
        Z = p.map(une, J, chunksize=1)
    json.dump(Z, open(f"sortie_poudres_{sys.argv[1]}.json", "w", encoding="utf-8"), ensure_ascii=False)
    for z in Z:
        print("==", z["peuple"], z["an"], z["avant"]["metaux"][:4], {k: z["avant"]["vu"][k] for k in ("pluie", "mur")})
        for x in z["avec"]:
            print("   formes", [(a, b[:6], c) for a, b, c, _ in x["formes"]][:9]); print("   usages", [(a, b[:6], c) for a, b, c in x["usages"]][:7]); print("   suites", [(a, b[:6], d[:110]) for a, b, c, d in x["suites"]][:6])
