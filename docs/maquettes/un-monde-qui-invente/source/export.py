"""Sort trois mondes pour la page : les faits que l'on montre, plus toutes leurs causes."""
import json, sys
import tout as T
THEME = {"Nourrir": ("cultiver", "moudre", "garder_le_grain", "garder_la_viande", "garder_le_froid", "monter_l_eau", "cuire_le_repas", "presser", "percer_la_terre"), "Atelier": ("avoir_un_feu_fort", "souffler", "faire_tourner", "battre", "scier", "tourner_juste", "filer", "tisser"),
         "Porter et dire": ("porter_sur_terre", "porter_sur_l_eau", "passer_la_mer", "passer_la_riviere", "envoyer_un_message", "garder_le_cap", "signaler", "marcher"), "Savoir": ("garder_les_signes", "copier_les_signes", "compter", "mesurer_le_temps", "voir_petit", "voir_loin", "voir_de_haut", "eclairer"),
         "Se battre": T.ARMES + ("effrayer",), "Vivre": ("s_abriter", "chauffer_la_maison", "feter")}
QUEL = {f: k for k, v in THEME.items() for f in v}
def une(a):
    g, fin, k = a
    mo = T.monde(g, 20, k=k)
    mo.suite, cours = [], {n: [] for n in T.MONDE}
    while mo.an < fin:
        mo.pas()
        if mo.an % 100 == 0:
            for n, q in mo.peuples.items():
                cours[n].append(round(q.pop * 5))
        if mo.an % 1000 == 0:
            mo.suite.append((mo.an, {n: T.photo(mo, q) for n, q in mo.peuples.items()}))
    if not k:
        return {"graine": g, "cours": cours}
    keep, pile = set(), []
    for f in mo.faits:
        if f.genre in ("societe", "monde", "destin", "metier", "idee") or f.genre == "usage" or f.genre == "matiere" and any(x in f.texte for x in (": bronze", ": cuivre", ": fer", ": acier", ": verre", ": papier", ": brique", ": chaux", ": plomb", ": or ", ": fonte")):
            pile.append(f.n)
    montre = set(pile)
    while pile:
        n = pile.pop()
        if n in keep: continue
        keep.add(n); pile += [c for c in mo.faits[n - 1].causes if c]
    F = {f.n: [f.an, f.peuple, f.genre, f.texte, [c for c in f.causes if c], (QUEL.get(f.cle[1], "") if f.genre == "usage" and len(f.cle) > 1 else {"societe": "Société", "monde": "Se battre", "matiere": "Atelier", "destin": "Destin", "metier": "Métiers", "idee": "Idées"}.get(f.genre, "")), int(f.n in montre), mo.effets.get(f.n, []), [f.cle[1], f.cle[-1]] if f.genre == "usage" and len(f.cle) > 1 else []] for f in mo.faits if f.n in keep}
    dom = {an: {n: {f: [v[1], v[0]] for f, v in q["dom"].items()} for n, q in s.items()} for an, s in mo.suite if an % 1000 == 0}
    S = [[an, {n: [q["pop"], q["ville"], q["etat"], q["hier"], q["caps"]["chaleur"], q["metaux"], q["curs"], q["tenus"], q["metiers"]] for n, q in s.items()}] for an, s in mo.suite]
    return {"graine": g, "faits": F, "suite": S, "dom": dom, "cours": cours}
if __name__ == "__main__":
    from multiprocessing import Pool
    J = [(int(g), 8000, k) for k in (1.0, 0.0) for g in sys.argv[1].split(",")]
    with Pool(3) as p: Z = p.map(une, J, chunksize=1)
    json.dump(Z, open("mondes.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    for z in Z[:len(Z) // 2]: print(z["graine"], len(z["faits"]), sum(v[6] for v in z["faits"].values()))
