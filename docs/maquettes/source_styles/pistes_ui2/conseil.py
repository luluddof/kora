"""PISTE 2 : le conseil. Des gens vous parlent, avec leurs nombres."""
from commun import *
from visages import visage
def dire(t, r, vers, col=BLANC):
    """Une bulle de parole, sa pointe vers la bouche."""
    x, y, w, h = r
    if vers[0] < x: p = [(vers[0], vers[1]), (x + 3, vers[1] - 16), (x + 3, vers[1] + 12)]
    else: p = [(vers[0], vers[1]), (vers[0] + 14, y + h - 3 if vers[1] > y else y + 3), (vers[0] + 44, y + h - 3 if vers[1] > y else y + 3)]
    t.poly(col, p, (150, 136, 114), 1.6); t.boite(col, r, 14, (150, 136, 114), 1.6); t.poly(col, [p[0], (p[1][0] + 1.6, p[1][1] + 1), (p[2][0] + 1.6, p[2][1] - 1)] if vers[0] < x else p)
def reponse(t, x, y, w, bw, verbe, a, b, col=ENCRE, h=56):
    bouton(t, x, y, bw, h, verbe, taille=20); t.mot(a, "g", 20, col, x + bw + 18, y + 24); t.mot(b, "n", 18, GRIS, x + bw + 18, y + 47)
def conseil_village():
    t = Image(carte("an48", .15)); x0, y0, w, h = 22, 122, 1190, 724
    # les onglets, puis la page
    X = x0 + 8
    for i, n in enumerate(("Le conseil", "Bâtir", "Métiers", "Guerriers", "Chef et familles")):
        bw = larg(n, "g", 20) + 44; on = i == 0; t.boite((20, 14, 8), (X + 1, 82, bw, 48), 10, a=40); t.boite(PAPIER if on else (222, 211, 187), (X, 78 if on else 82, bw, 60), 10); X += bw + 6
        t.mot(n, "g", 20, ENCRE, X - 6 - bw / 2, 107, "c")
    carton(t, (x0, y0, w, h), 12); t.poly(PAPIER, [(x0 + 8, 116), (x0 + 8 + larg("Le conseil", "g", 20) + 44, 116), (x0 + 8 + larg("Le conseil", "g", 20) + 44, 130), (x0 + 8, 130)])
    # celle qui a un probleme parle la premiere
    visage(t, 188, 280, 1.42, "gardienne", (46, 146, 284, 300)); t.mot("La gardienne du grain", "g", 22, ENCRE, 188, 474, "c")
    t.mot("1439 vivres", "k", 42, ENCRE, 188, 520, "c"); q = larg("−112 par semaine", "k", 27); fleche(t, 188 - q / 2 - 8, 543, 1.15); t.mot("−112 par semaine", "k", 27, ROUGE, 188 + 8, 553, "c")
    dire(t, (366, 146, 820, 180), (300, 300)); X = 392
    t.phrase(["On mange ", ("200", "k", None), " par semaine, ", ("1", "k", None), " se gâte et on en rapporte ", ("89", "k", None), "."], 30, X, 188, "m"); t.mot("Dans 14 semaines, le grenier est vide.", "k", 38, ROUGE, X, 234)
    t.phrase(["La récolte n'arrive que dans ", ("22 semaines", "g", None), "."], 21, X, 274); t.phrase(["Si rien ne change, environ ", ("70 personnes", "g", None), " mourront ou partiront."], 21, X, 302)
    t.mot("Que répondez-vous ?", "g", 22, ENCRE, 366, 362); Y = 378
    for v, a, b, c in (("Mangeons moins", "Personne ne meurt.", "Deux fois moins de naissances.", VERT), ("Pêchons plus", "On perd 18 personnes au lieu de 70.", "Les bûcherons vont pêcher à la rivière.", ENCRE), ("Ne payons plus en grain", "On perd 32 personnes au lieu de 70.", "Nos achats chez les voisins s'arrêtent.", ENCRE)): reponse(t, 366, Y, 820, 270, v, a, b, c); Y += 66
    # les autres, d'un mot
    t.trait(FILET, [(46, 596), (1188, 596)], 1.6)
    for i, (q, role, bien, l1, l2, choix) in enumerate((("chasseur", "Le chasseur", "Tout va bien.", ["La pêche rapporte ", ("57", "g", None), ","], ["la cueillette ", ("32", "g", None), "."], None), ("guerrier", "Le guerrier", "La palissade tient.", ["Les Lilimae veulent"], ["une alliance."], 10), ("ancienne", "L'ancienne", "Les familles sont unies.", ["Mais une fièvre court"], ["dans les maisons."], 10))):
        X = 46 + i * 388; visage(t, X + 62, 692, .64, q, (X, 622, 124, 146)); XX = X + 142
        t.mot(role, "g", 21, ENCRE, XX, 640); t.mot(bien, "g", 20, VERT, XX, 668); t.phrase(l1, 19, XX, 696); t.phrase(l2, 19, XX, 720)
        if choix: bouton(t, XX, 736, 112, 34, "Répondre", "accent"); t.mot(f"avant {choix} semaines", "n", 18, GRIS, XX, 794)
        t.mot({"chasseur": "+89 par semaine", "guerrier": "aucune troupe", "ancienne": "stabilité 81"}[q], "g", 18, ENCRE, X + 62, 794, "c")
    etiquette(t, 1370, 424, "Ilsen", None, "200 habitants")
    barre(t, "Ilsen", "200 habitants", "Printemps, an 48", "semaine 11", 1, [("121", "argent"), ("99", "prestige")], True, "4 naissances et 5 morts par an"); t.finir("conseil_village")
def conseil_carte():
    t = Image(carte("an20_loin", .22)); P = {k: (v[0], v[1]) for k, v in LIEUX["an20_loin"].items()}; nx, ny = P["Nera"]; dx, dy = LIEUX["lieux_loin"]["-6,4"]
    def tete(q, x, y, r, choisi=False):
        t.poly((20, 14, 8), ovale(x + 2, y + 3, r + 4, r + 4), a=60)
        if choisi: t.poly((255, 255, 255), ovale(x, y, r + 8, r + 8)); t.poly(ENCRE, ovale(x, y, r + 5, r + 5))
        else: t.poly((178, 52, 46), ovale(x, y, r + 3, r + 3))
        visage(t, x, y - 8 * r / 27, r / 60, q, ("rond", r - (0 if not choisi else 0)))
    pointilles(t, [(nx - 30, ny + 20), (nx - 80, ny + 58), (dx + 26, dy - 46), (dx, dy)]); t.poly((255, 255, 255), ovale(dx, dy, 23, 11)); t.poly(ENCRE, ovale(dx, dy, 19, 8.4)); t.poly((255, 255, 255), ovale(dx, dy, 13, 5)); curseur(t, dx + 2, dy - 2, 1.2)
    etiquette(t, dx - 6, dy + 28, "Aller ici", None, "2 semaines de marche")
    for n, p in (("Tadita", 48), ("Emaemae", 31), ("Arare", 60), ("Illi", 57)):
        x, y = P[n]; tete(n.lower(), x, y, 24)
        wn = max(larg(n, "g", 19), larg(f"{p} personnes", "n", 17)) + 22; etiquette(t, x + 32, y - 25, n, None, f"{p} personnes", ancre="g")
    tete("nera", nx, ny, 32, True); etiquette(t, nx + 46, ny - 26, "Nera", None, "50 personnes", ancre="g")
    vx, vy = P["Ilta"]; t.poly((20, 14, 8), ovale(vx + 2, vy + 12, 58, 26), a=50); t.poly((240, 224, 184), ovale(vx, vy + 8, 58, 25)); [hutte(t, vx + a, vy + b, .62) for a, b in ((-24, 4), (22, 2), (0, 20))]
    x, y = vx + 66, vy - 44; carton(t, (x, y, 160, 88), 8); t.mot("Anmae, village", "g", 19, ENCRE, x + 12, y + 22); t.mot("116 personnes", "n", 17, ENCRE, x + 12, y + 42); bouton(t, x + 10, y + 51, 140, 29, "Entrer et bâtir")
    # la gardienne previent
    visage(t, 78, 150, .62, "gardienne", (22, 84, 112, 134)); dire(t, (152, 84, 376, 196), (122, 164)); X = 168
    t.mot("Anmae : 2767 vivres", "g", 22, ENCRE, X, 112); fleche(t, X + 8, 131, 1); t.mot("−64 par semaine", "k", 22, ROUGE, X + 24, 139); t.phrase(["On mange ", ("116", "g", None), ", on en rapporte ", ("56", "g", None), ", ", ("4", "g", None), " se gâtent."], 19, X, 166)
    t.phrase(["Vide dans ", ("43 semaines", "g", ROUGE), ", récolte dans ", ("49", "g", None), "."], 19, X, 190); t.mot("Mange-t-on les semences ?", "g", 19, ENCRE, X, 220); bouton(t, X, 232, 112, 34, "Répondre", "accent"); t.mot("avant 16 semaines", "n", 18, GRIS, X + 124, 255)
    # la personne a la tete du clan parle
    y = 588; t.boite((20, 14, 8), (0, y - 5, W, H), 1, a=40); t.poly(PAPIER, [(0, y), (W, y), (W, H), (0, H)]); t.trait((178, 166, 146), [(0, y), (W, y)], 1.6)
    visage(t, 144, 660, 1.24, "nera", (22, 540, 244, 274)); t.mot("À la tête du clan de Nera", "g", 20, ENCRE, 144, 842, "c")
    dire(t, (304, 606, 478, 238), (246, 676)); X = 326
    t.mot("Nous passerons l'hiver.", "k", 30, VERT, X, 646); t.phrase(["Nous mangeons ", ("50", "g", None), " vivres par semaine"], 20, X, 680); t.phrase(["et nous en rapportons ", ("59", "g", None), "."], 20, X, 705)
    t.mot("1150 vivres", "k", 36, ENCRE, X, 755); fleche(t, X + larg("1150 vivres", "k", 36) + 26, 745, 1.1, False, VERT); t.mot("+9 par semaine", "k", 24, VERT, X + larg("1150 vivres", "k", 36) + 44, 753)
    t.mot("Notre réserve est pleine : nous pouvons aider.", "n", 20, ENCRE, X, 794); t.phrase(["Nous vous sommes fidèles : ", ("65", "g", None), " sur 100."], 20, X, 820)
    X = 806; t.mot("Que répondez-vous ?", "g", 22, ENCRE, X, 620); croix(t, W - 36, 613, 8); Y = 632
    for v, a, b, c, acc in (("Nourrissez Anmae", "500 vivres : Anmae tient jusqu'à la récolte.", "2 semaines de marche. Il vous en restera environ 650.", VERT, 0), ("Partez ailleurs", "Cliquez un lieu sur la carte.", "Le clan y marche.", ENCRE, 0), ("Chassez le troupeau", "Rien à gagner : la réserve est pleine.", "Une chance sur quatre : 1 à 2 morts. Répondre avant 3 semaines.", ENCRE, 1)):
        bouton(t, X, Y, 218, 48, v, "accent" if acc else "plein", 20); t.mot(a, "g", 20, c, X + 234, Y + 20); t.mot(b, "n", 18, GRIS, X + 234, Y + 42); Y += 55
    X2 = X
    for v in ("Camper", "Honorer", "Séparer", "Réunir", "Fonder un village"): bw = larg(v, "g", 18) + 28; bouton(t, X2, Y + 4, bw, 38, v, "vide"); X2 += bw + 10
    colonne(t); barre(t, "Kora", "362 personnes", "Automne, an 20", "semaine 36", 3, [("100", "prestige")], note="1 village et 5 clans"); t.finir("conseil_carte")
def colonne(t):
    x, y, w = W - 170, 84, 148; carton(t, (x, y, w, 6 * 42 + 8), 10)
    for i, (ic, n) in enumerate(RUBRIQUES): t.icone(ic, 24, ENCRE, x + 14, y + 13 + i * 42); t.mot(n, "g", 19, ENCRE, x + 50, y + 32 + i * 42)
    bouton(t, x - 14, y + 272, w + 14, 42, "Choisir un savoir", "accent")
if __name__ == "__main__": conseil_village(); conseil_carte()
