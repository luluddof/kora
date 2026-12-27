"""Les mesures du monde reuni. 1 la part du pays ; 2 pas de reine ; 3 le neuf continue ; 5 dix faits changes ; 7 tout a une cause."""
import copy, json, statistics as st, sys
from collections import Counter
import tout as T
FIN = 6000
def change(i):
    M = T.MONDE
    def m(n, terres=None, sans=(), plus=(), lieu=None, vois=None):
        t, l, te, mo, v = M[n]; M[n] = ((set(t) - set(sans)) | set(plus), dict(l, **(lieu or {})), te, mo, v if vois is None else vois)
    if i == 1: m("Steppe", lieu={"betes": {"boeuf", "chien"}})
    if i == 2: m("Bambou", sans=[x for x in M["Bambou"][0] if "gisement" in x])
    if i == 3: m("Grand-Fleuve", lieu={"pluie": .7})
    if i == 4: m("Chênes", sans=["riviere"], lieu={"eau": .05, "voie_d_eau": .1})
    if i == 5: m("Chênes", sans=["foret_temperee"], lieu={"prix_feu": .32})
    if i == 6:
        m("Bambou", vois={})
        for n in M:
            if "Bambou" in M[n][4]: m(n, vois={a: b for a, b in M[n][4].items() if a != "Bambou"})
    if i == 7: m("Archipel", sans=["cote"], lieu={"voie_d_eau": .05, "en_mer": 0, "houle": 0})
    if i == 8: m("Forêt froide", lieu={"froid": .1, "chaud": .8, "neige": 0})
    if i == 9: m("Volcans", lieu={"pluie": .05})
    if i == 10: m("Hautes-Terres", vois={"Bambou": .5}); m("Bambou", vois={**M["Bambou"][4], "Hautes-Terres": .5})
QUI = {1: "Steppe", 2: "Bambou", 3: "Grand-Fleuve", 4: "Chênes", 5: "Chênes", 6: "Bambou", 7: "Archipel", 8: "Forêt froide", 9: "Volcans", 10: "Hautes-Terres"}
def une(a):
    g, i, seuls = a
    change(i)
    mo = T.monde(g, FIN, seuls=seuls)
    ch = Counter(min(4, int(f.an / FIN * 5)) for f in mo.faits if f.genre == "usage")
    sans = 0
    for f in mo.faits:
        if f.genre == "usage" and not f.causes: sans += 1
    fer = {n: next((f.an for f in mo.faits if f.peuple == n and f.genre == "matiere" and any(x in f.texte for x in (": bronze", ": cuivre"))), None) for n in mo.peuples}
    return {"cas": a, "fin": mo.suite[-1][1], "neuf": [ch[k] for k in range(5)], "sans_cause": sans, "usages": sum(ch.values()), "cuivre": fer, "faits": len(mo.faits)}
def pareil(a, b, i):
    F = set(a["dom"]) & set(b["dom"]) & UTILES; return sum(a["dom"][f][i] == b["dom"][f][i] for f in F) / max(1, len((set(a["dom"]) | set(b["dom"])) & UTILES))
UTILES = set()
if __name__ == "__main__":
    from multiprocessing import Pool
    J = [(g, 0, False) for g in range(11, 17)] + [(g, 0, True) for g in range(11, 15)] + [(g, i, False) for i in range(1, 11) for g in (11, 12, 13)]
    with Pool(5, maxtasksperchild=1) as p: Z = p.map(une, J, chunksize=1)
    json.dump(Z, open("sortie_mesures_tout.json", "w", encoding="utf-8"), ensure_ascii=False)
    L = list(T.MONDE)
    # un besoin qu'une seule famille d'objets peut servir ne dit rien sur le pays : on ne le compte pas
    UTILES |= {f for f, ss in T.N.SERT.items() if len(ss) > 1 or any(len(v) > 1 for s in ss for v in s.variantes.values())}
    print("besoins comptes", len(UTILES), "sur", len(T.N.SERT))
    for mot, sel in (("relies", False), ("chacun seul", True)):
        X = [z["fin"] for z in Z if z["cas"][1] == 0 and z["cas"][2] == sel]
        for i, quoi in ((0, "familles d'objets"), (3, "gestes"), (4, "matieres"), (1, "objets entiers")):
            me = st.mean(pareil(a[n], b[n], i) for n in L for k, a in enumerate(X) for b in X[:k])
            au = st.mean(pareil(a[n], b[m], i) for n in L for m in L if n != m for k, a in enumerate(X) for b in X[:k])
            print(f"1 {mot:12s} {quoi}: meme pays {me:.2f} autre pays {au:.2f} part du pays {(me - au) / (1 - au):.0%}")
    X = [z for z in Z if z["cas"][1] == 0 and not z["cas"][2]]
    c = Counter(d[1] for z in X for q in z["fin"].values() for d in q["dom"].values()); s = Counter(d[0] for z in X for q in z["fin"].values() for d in q["dom"].values()); n = sum(c.values())
    print("2 reines", [(k, f"{v / n:.1%}") for k, v in c.most_common(4)], [(k, f"{v / n:.1%}") for k, v in s.most_common(3)], "formes", len(c))
    print("3 nouveautes par cinquieme", [round(st.mean(z["neuf"][k] for z in X)) for k in range(5)])
    print("7 usages sans cause", sum(z["sans_cause"] for z in X), "sur", sum(z["usages"] for z in X))
    print("  cuivre ou bronze", {q: [z["cuivre"][q] for z in X] for q in L})
    print("  copies seules", {q: [z["cuivre"][q] for z in Z if z["cas"][2]] for q in L})
    for i in range(1, 11):
        A = [z["fin"][QUI[i]] for z in Z if z["cas"][1] == i]; B = [z["fin"][QUI[i]] for z in Z if z["cas"][1] == 0 and not z["cas"][2]][:3]
        ch = st.mean(pareil(a, b, 0) for a in A for b in B); bb = st.mean(pareil(a, b, 0) for k, a in enumerate(B) for b in B[:k])
        v = lambda S, f: [q["dom"].get(f, ("-", "-"))[1][:30] for q in S]
        f = {1: "rompre_une_ligne", 2: "tuer_au_loin", 3: "garder_le_grain", 4: "faire_tourner", 5: "avoir_un_feu_fort", 6: "porter_sur_terre", 7: "porter_sur_terre", 8: "garder_la_viande", 9: "s_abriter", 10: "porter_sur_terre"}[i]
        print(f"5 fait {i:2d} {QUI[i]:13s} pareil entre tirages {bb:.2f}, contre le monde change {ch:.2f} | {v(B, f)} -> {v(A, f)} | feu {[q['caps']['chaleur'] for q in B]} -> {[q['caps']['chaleur'] for q in A]} tenus {[q['tenus'] for q in B]} -> {[q['tenus'] for q in A]} metaux {[len(q['metaux']) for q in B]} -> {[len(q['metaux']) for q in A]}")
