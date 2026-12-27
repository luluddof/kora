import json, statistics as st
from collections import Counter
def genre(t):
    for k, m in ((0, ("Fêter",)), (1, ("Effrayer", "Se faire entendre", "Rompre une ligne")), (2, ("Aller chercher",)), (3, ("Tirer en marche",)), (4, ("Tuer de loin", "Percer")), (5, ("Prendre un lieu", "Tenir un lieu"))):
        if t.startswith(m): return k
    return None
MOT = {"mur_contre_assaut": ("Les murs protègent {} contre un assaut", 1), "conseil": ("Le conseil pèse {}", 1), "part_armee": ("La part des gens sous les armes est {}", 0), "pop_etat": ("Un État réunit {} de gens", 1), "hierarchie": ("L'écart entre les chefs et les gens est {}", 0), "duree_etat": ("Un pouvoir dure {} longtemps", 1), "prix_combattant": ("Équiper un combattant coûte {}", 1), "plus_grande_ville": ("La plus grande ville est {} grande", 1)}
BESOIN = {"feter": (0, "pour la fête"), "effrayer": (1, "pour faire peur"), "percer_la_terre": (2, "pour ouvrir la roche"), "tirer_en_marche": (3, "pour tirer à cheval ou en marche"), "tuer_au_loin": (4, "pour tuer de loin"), "percer_l_armure": (4, "contre l'armure"), "rompre_une_ligne": (4, "pour rompre une ligne"), "briser_un_mur": (5, "contre les murs")}
def resume():
    O = {}
    SUR = {(q, n): r for q, n, r in json.load(open("confirme_poudre.json", encoding="utf-8"))}
    for quand in ("tot", "leger", "lourd"):
        O[quand] = []
        for z in json.load(open(f"sortie_poudres_{quand}.json", encoding="utf-8")):
            n = z["peuple"]; T = []
            for x in z["avec"]:
                u = []
                for k, (deb, haut, quand_haut, nom, dom) in x["suivi"].items():
                    b, f = k.split("|")
                    if f not in BESOIN: continue
                    g, mot = BESOIN[f]
                    part = "presque tous" if haut >= .9 else "la plupart" if haut >= .6 else f"jusqu'à {haut * 100:.0f} sur cent"
                    u.append([deb, b, g, f"{mot} : {nom}." + (f" La plupart des gens s'en servent à partir de +{dom} ans." if dom else f" Au plus {max(5, haut * 100):.0f} personnes sur cent."), round(haut, 2)])
                T.append({"usages": sorted(u, key=lambda v: (v[1] != n, v[0]))})
            ch = []
            for k, (m, plus) in MOT.items():  # confirmer_poudre.py : six suites de chaque cote, moyenne des 600 dernieres annees
                A, B, t = SUR[quand, n][k]
                if abs(t) > 4 and abs(A - B) > .12 * abs(B) and max(abs(A), abs(B)) > .01:
                    r = A / B if B else 9.9
                    ch.append(m.format("plus" if A > B else "moins") + (f" ({r:.1f} fois ce que l'on voit sans elle).".replace(".", ",", 1) if r >= 1 else f" ({(1 - r) * 100:.0f} % de moins)."))
            v = z["avant"]["vu"]["pluie"]
            O[quand].append({"pays": n, "an": z["an"], "metaux": [{"etain": "l'étain", "cuivre": "le cuivre", "bronze": "le bronze", "plomb": "le plomb", "or": "l'or", "fer_doux": "le fer", "acier": "l'acier", "acier_fin": "l'acier fin", "fonte": "la fonte"}.get(m, m) for m in z["avant"]["metaux"]], "pluie": "il y pleut beaucoup" if v > .5 else "il y pleut peu" if v < .25 else "il y pleut assez", "tirages": T, "change": ch})
    return O
if __name__ == "__main__":
    O = resume()
    for q in O:
        print("==", q); c = [Counter(), Counter()]
        for z in O[q]:
            f = [{g: a for a, b, g, *_ in reversed(t["usages"]) if b == z["pays"]} for t in z["tirages"]]
            for x in f:
                for g in x: c[0][g] += 1
            print(f"{z['pays']:13s}", f, z["change"])
        print(dict(c[0]), "tirages sur 16")
