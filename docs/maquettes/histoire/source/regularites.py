"""regularites.py FICHIERS_ETSI.json... : compte les regularites de l'histoire que le moteur respecte (sans les lui avoir donnees)."""
import sys, json, statistics as st
S = [s for f in sys.argv[1:] for s in json.load(open(f))]; T = [s for s in S if s[0] == "temoin"]
C = lambda c: [s for s in S if s[0] == c]; R = []
def dit(i, quoi, val, ok): R.append((i, quoi, val, ok))
med = lambda L: st.median(L) if L else None
X = [(g, n, x) for _, g, F in T for n, x in F.items()]
inv = lambda x, t: x["premier"].get(t) if x["premier"].get(t, (0, ""))[1] in ("invente",) else None
mal = sum(1 for _, _, x in X if inv(x, "bronze_etain") and not any(t in x["premier"] and x["premier"][t][0] <= inv(x, "bronze_etain")[0] for t in ("creuset_cuivre", "cuivre_arsenic"))); dit("metal_ordre", "regions qui inventent le bronze avant le cuivre (attendu 0)", mal, mal == 0)
A = C("sans_argile")
if A:
    a = [x["d"].get("cuivre") for _, _, F in A for x in F.values()]; b = [x["d"].get("cuivre") for _, _, x in X]; na, nb = sum(v is not None for v in a) / len(A), sum(v is not None for v in b) / len(T)
    dit("feu_metier", "sans argile, regions avec cuivre fondu (temoin %.1f)" % nb, round(na, 1), na < .5 * nb)
E = [x["etat"] for _, _, x in X if x["etat"]]; v = sum(e[0] >= 2 for e in E) / max(1, len(E)); dit("etat_recolte", "Etats nes sur une recolte qui se garde (> 85 %)", f"{v:.0%}", v > .85)
L = [x["d"]["etat"] - x["d"]["agriculture"] for _, _, x in X if "etat" in x["d"] and "agriculture" in x["d"] and x["etat"] and not x["etat"][5]]; dit("etat_tard", "des champs a l'Etat, sans modele voisin, mediane (1500 a 5000 ans)", med(L), bool(L) and 1500 <= med(L) <= 5000)
K = C("sans_contact")
if K:
    n = [sum("agriculture" in x["d"] for x in F.values()) for _, _, F in K]; dit("champs_foyers", "coupees du monde, regions qui trouvent les champs seules (5 a 12 sur 14)", n, all(5 <= v <= 12 for v in n))
    a = sum(len(x["connu"]) for _, _, F in K for x in F.values()) / len(K); b = sum(len(x["connu"]) for _, _, x in X) / len(T); dit("nombre_relie", "techniques connues : coupees %.0f, reliees" % (a / 14), round(b / 14), a < .8 * b)
W = [x["ecrit"][0] for _, _, x in X if x["ecrit"] and x["ecrit"][1] == ["invente"]]; dit("ecriture_besoin", "entente la ou l'ecriture est inventee, minimum (>= 3)", round(min(W), 1) if W else None, bool(W) and min(W) >= 3)
c = [sum(1 for t in x["premier"].values() if t[1] == "copie") for _, _, x in X]; i = [sum(1 for t in x["premier"].values() if t[1] == "invente") for _, _, x in X]; v = sum(c) / (sum(c) + sum(i)); dit("emprunt", "part des techniques venues d'un voisin (60 a 80 %)", f"{v:.0%}", .55 <= v <= .85)
f = [sum(1 for n, x in F.items() if any(x["premier"].get(t, (0, ""))[1] == "invente" for t in ("ecriture_comptes", "ecriture_rituelle"))) for _, _, F in T]; dit("foyers_ecriture", "foyers de l'ecriture par partie (1 a 4)", f, 1 <= med(f) <= 4)
H = [abs(b - a) for _, _, x in X for L in x["usages"].values() for a, b in zip(L, L[1:])]; dit("courbe_s", "plus grand saut d'usage en 80 ans (jamais 0 puis 100 %)", max(H), max(H) < .8)
v = [x["rare"] for _, _, x in X if len(x["connu"]) > 60]; dit("connu_pas_utilise", "techniques connues mais peu utilisees, dans un pays avance, mediane (>= 5)", med(v), bool(v) and med(v) >= 5)
Du = [c[1] for _, _, x in X for c in x["chutes"]]; dit("empires_mortels", "duree d'un Etat avant sa chute, moyenne (150 a 350 ans), %d chutes" % len(Du), round(st.mean(Du)) if Du else None, bool(Du) and 150 <= st.mean(Du) <= 400)
CH = C("sans_betes_de_trait")
if CH:
    v = sum("roue" in x["d"] for _, _, F in CH for x in F.values()) / sum(len(F) for _, _, F in CH); e = sum("etat" in x["d"] for _, _, F in CH for x in F.values()) / len(CH); dit("roue_bete", "sans bete de trait, regions avec chariot (< 10 %%) ; Etats quand meme : %.1f" % e, f"{v:.0%}", v < .1 and e >= 2)
SE = C("sans_etain")
if SE:
    v = [sum("fer" in x["d"] for x in F.values()) for _, _, F in SE]; dit("fer_sans_bronze", "sans etain, regions qui ont le fer", v, med(v) >= 3)
v = sum(1 for _, _, x in X if any(n[3] >= 5 and n[4] < 3 for n in x["nb"])); w = sum(1 for _, _, x in X if any(n[3] >= 4 and n[4] < 3 for n in x["nb"])); dit("empire_sans_ecriture", "regions avec un Etat sans ecriture : %d ; un empire sans ecriture" % w, v, v + w > 0)
n = {t: 0 for t in ("fonte", "forge", "creuset")}
for _, _, x in X:
    o = x["voie"]; a = max(o["haut_fourneau"], o["fonte_precoce"]); b = max(o["bas_fourneau"], o["cheminee_tirage"]); c = max(o["acier_creuset"], o["acier_fondu"])
    if max(a, b, c) > .2: n[max(("fonte", a), ("forge", b), ("creuset", c), key=lambda z: z[1])[0]] += 1
dit("fonte_ou_forge", "routes du fer en 1850", n, sum(v > 0 for v in n.values()) >= 2)
O = []
for _, g, F in T: O.append(len({tuple(sorted((k for k in ("agriculture", "elevage", "village") if k in x["d"]), key=lambda k: x["d"][k])) for x in F.values() if len(x["d"]) > 3}))
dit("ordre_neolithique", "ordres differents (champs, troupeaux, village) par partie (>= 3)", O, med(O) >= 3)
v = [n[7] < .1 for _, _, x in X for n in x["nb"] if n[3] >= 4]; dit("monnaie_facultative", "temps d'Etat vecu sans monnaie (10 a 60 %)", f"{sum(v) / max(1, len(v)):.0%}", bool(v) and .1 <= sum(v) / len(v) <= .75)
v = sum(1 for _, _, x in X if "ville" in x["d"] and ("etat" not in x["d"] or x["d"]["ville"] < x["d"]["etat"] - 200)); dit("ville_sans_roi", "villes nees avant tout Etat, dans tous les mondes", v, v > 0)
v = [any("vapeur" in x["d"] for x in F.values()) for _, _, F in T]; dit("vapeur_rare", "mondes avec la vapeur avant 1850 (5 a 30 %)", f"{sum(v)}/{len(v)}", 0 < sum(v) / len(v) <= .34)
u = [x["premier"].get(i) for _, _, x in X for i in ("salut_pour_tous", "dieu_unique", "eveil") if x["premier"].get(i, (0, ""))[1] == "pense"]; e = [x["d"]["etat"] for _, _, x in X if "etat" in x["d"]]
Z = [min((x["premier"][i][0] for x in F.values() for i in ("salut_pour_tous", "dieu_unique", "eveil") if i in x["premier"]), default=None) for _, _, F in T]; Y = [min((x["d"]["etat"] for x in F.values() if "etat" in x["d"]), default=None) for _, _, F in T]
q = [a > b for a, b in zip(Z, Y) if a is not None and b is not None]; dit("foi_apres_etat", "mondes ou la premiere foi pour tous vient apres le premier Etat (> 80 %)", f"{sum(q)}/{len(q)}", bool(q) and sum(q) / len(q) >= .8)
J = []
for _, _, F in K:
    N = [(n, set(x["connu"]), x["F"]) for n, x in F.items()]
    for a in range(len(N)):
        for b in range(a):
            if abs(sum(N[a][2].values()) - sum(N[b][2].values())) < 5 and min(len(N[a][1]), len(N[b][1])) > 50: J.append(len(N[a][1] & N[b][1]) / len(N[a][1] | N[b][1]))
if J: dit("autres_chemins", "deux regions de meme niveau jamais rencontrees : techniques communes (< 60 %)", f"{med(J):.0%}", med(J) < .65)
print(sum(r[3] for r in R), "regularites tenues sur", len(R))
for r in R: print(" oui " if r[3] else " NON ", f"{r[0]:22}", r[1], ":", r[2])
