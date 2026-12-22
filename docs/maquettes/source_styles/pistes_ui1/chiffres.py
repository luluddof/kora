"""PISTE 1 : LES CHIFFRES D'ABORD."""
from trait import *
HB = 68
def barre(s, date, semaine, vitesse, comptes):
    pygame.draw.rect(s, PAPIER, (0, 0, W, HB)); pygame.draw.line(s, ENCRE, (0, HB), (W, HB), 2)
    mot(s, date, "x", 23, ENCRE, 24, 31); mot(s, semaine, "r", 18, GRIS, 24, 54); temps(s, 214, 14, vitesse)
    x = W - 24; blocs = []
    for ic, nom, n, d, unite in reversed(comptes):
        t = f"{signe(d)} {unite}" if d else "stable"; w = 38 + larg(str(n), "x", 28) + 8 + larg(t, "b", 18); x -= w; blocs.append((x, ic, nom, n, d, t)); x -= 30
    for x, ic, nom, n, d, t in blocs:
        icone(s, ic, 30, ENCRE, x, 20); mot(s, nom, "r", 17, GRIS, x + 38, 26); X = mot(s, str(n), "x", 28, ENCRE, x + 38, 54); mot(s, t, "b", 18, ton(d), X + 8, 54)
def a_decider(s, x, y, w, choses):
    h = 46 + 62 * len(choses); boite(s, x, y, w, h, PAPIER, None, 8, ombre=True)
    mot(s, f"{len(choses)} réponses attendues", "x", 21, ENCRE, x + 18, y + 31)
    for i, (ic, t, d) in enumerate(choses):
        Y = y + 46 + i * 62; pygame.draw.line(s, TRAIT, (x + 18, Y), (x + w - 18, Y)); icone(s, ic, 30, ENCRE, x + 18, Y + 16)
        mot(s, t, "b", 19, ENCRE, x + 60, Y + 27); mot(s, d, "r", 17, GRIS, x + 60, Y + 48); bouton(s, x + w - 122, Y + 12, 104, 38, "Répondre", k=18)
    return y + h
def nom_carte(s, x, y, nom, n):
    w = larg(nom, "b", 19) + larg(f"  {n}", "r", 18) + 20; boite(s, x, y, w, 30, PAPIER, None, 6, ombre=True); X = mot(s, nom, "b", 19, ENCRE, x + 10, y + 21); mot(s, f"  {n}", "r", 18, ENCRE, X, y + 21)
def releve(s, x, y, w, lignes, total, pas=32):
    """Le releve de compte : ce qui entre, ce qui sort, ce qui reste."""
    for t, n in lignes:
        mot(s, t, "r", 20, ENCRE, x, y); mot(s, signe(n), "b", 21, ton(n), x + w, y, "d"); y += pas
    pygame.draw.line(s, ENCRE, (x, y - 18), (x + w, y - 18), 2); y += 10; mot(s, total[0], "x", 22, ENCRE, x, y); mot(s, signe(total[1]), "x", 28, ton(total[1]), x + w, y, "d"); return y
def onglets(s, x, y, w, noms, actif, h=42):
    pygame.draw.rect(s, PAPIER2, (0, y, w, h)); pygame.draw.line(s, TRAIT, (0, y + h - 1), (w, y + h - 1), 1)
    for ic, t in noms:
        on = t == actif; L = larg(t, "x" if on else "m", 20) + 62
        if on: pygame.draw.rect(s, PAPIER, (x, y, L, h)); pygame.draw.rect(s, ACCENT, (x, y, L, 4))
        icone(s, ic, 22, ACCENT if on else ENCRE, x + 16, y + 11); mot(s, t, "x" if on else "m", 20, ENCRE, x + 46, y + 28); x += L + 4
def village():
    s = fond("chiffres_village"); LP = 1012; X0, X1 = 36, LP - 36
    boite(s, -20, HB, LP + 20, H - HB + 20, PAPIER, None, 2, ombre=True)
    barre(s, "Printemps, an 48", "semaine 11, en pause", 1, (("vivres", "Vivres", 1439, -112, "par semaine"), ("gens", "Habitants", 200, -1, "par an"), ("pieces", "Argent", 121, 1, "par semaine"), ("prestige", "Prestige", 99, 0, "")))
    # le titre
    x = mot(s, "Ilsen", "x", 42, ENCRE, X0, 118); suite(s, x + 24, 117, ("200", "b", 20, ENCRE), (" habitants", "r", 20, GRIS), ("     Stabilité ", "r", 20, GRIS), ("81, bonne", "b", 20, VERT), ("     Défense ", "r", 20, GRIS), ("palissade niveau 3", "b", 20, ENCRE))
    bouton(s, X1 - 112, 84, 112, 40, "Fermer", dessin=croix)
    onglets(s, X0 - 16, 138, LP, (("ble", "Vivres"), ("hutte", "Bâtir"), ("hache", "Métiers"), ("armee", "Guerriers"), ("chef", "Chef et familles")), "Vivres")
    # la grande nouvelle
    mot(s, "Vivres au grenier", "r", 20, GRIS, X0, 214); x = mot(s, "1439", "x", 76, ENCRE, X0 - 3, 274) + 26
    fleche(s, x, 221, 22, ROUGE); mot(s, "−112 par semaine", "x", 34, ROUGE, x + 32, 242); suite(s, x, 274, ("Vide dans ", "m", 24, ENCRE), ("14 semaines", "x", 24, ENCRE), (", la récolte arrive dans 22 semaines.", "m", 24, ENCRE))
    # le releve
    mot(s, "Chaque semaine", "x", 22, ENCRE, X0, 330); yf = releve(s, X0, 366, 380, (("Pêche, 2 équipes", 57), ("Cueillette", 32), ("Repas des 200 habitants", -200), ("Grain gâté", -1)), ("Il manque", -112))
    # la courbe
    gx, gy, gw, gh = 492, 352, X1 - 492, 122; mot(s, "Le grenier dans les semaines qui viennent", "x", 22, ENCRE, gx, 330); px = gw / 26; base = gy + gh
    def f(g, k):
        pygame.draw.rect(g, (246, 214, 200), (14 * px * k, 0, 8 * px * k, gh * k))
        pygame.draw.polygon(g, (222, 208, 172), [(0, 8 * k), (14 * px * k, gh * k), (0, gh * k)]); pygame.draw.line(g, ENCRE, (0, 8 * k), (14 * px * k, gh * k), 3 * k)
    forme(s, gx, gy, gw, gh, f); pygame.draw.line(s, ENCRE, (gx, base), (gx + gw, base), 2)
    mot(s, "1439", "x", 22, ENCRE, gx + 14, base - 14); xz = gx + 18 * px; mot(s, "8 semaines", "x", 20, ROUGE, xz, gy + 56, "c"); mot(s, "sans vivres", "b", 19, ROUGE, xz, gy + 80, "c")
    xr = gx + 22 * px; pygame.draw.line(s, VERT, (xr, gy), (xr, base), 3); icone(s, "ble", 30, VERT, xr + 8, gy + 4); mot(s, "+6070", "x", 24, VERT, xr + 8, gy + 62)
    for w_, t, a in ((0, "Aujourd'hui", "g"), (14, "14 semaines", "c"), (22, "22 semaines", "c")): pygame.draw.line(s, ENCRE, (gx + w_ * px, base), (gx + w_ * px, base + 6), 2); mot(s, t, "r", 18, ENCRE, gx + w_ * px, base + 24, a)
    mot(s, "récolte", "b", 18, VERT, xr, base + 44, "c"); mot(s, "vide", "b", 18, ROUGE, gx + 14 * px, base + 44, "c")
    # que faire
    y = 584; mot(s, "Ce que vous pouvez faire", "x", 22, ENCRE, X0, y); C2, C3, C4 = 300, 782, 812
    mot(s, "Personnes mortes ou parties", "r", 18, GRIS, C3, y, "d"); y += 12
    for t, cout, n, col, b, plein in (("Ne rien changer", "le grenier se vide avant la récolte", "70", ROUGE, None, False), ("Manger moins", "deux fois moins de naissances", "0", VERT, "Rationner", True), ("Pêcher plus", "l'équipe de bûcherons passe à la pêche", "18", ROUGE, "Envoyer pêcher", False), ("Ne plus payer en grain", "les achats aux voisins s'arrêtent", "32", ROUGE, "Arrêter les achats", False)):
        pygame.draw.line(s, TRAIT, (X0, y), (X1, y)); mot(s, t, "b", 21, ENCRE, X0, y + 37); mot(s, cout, "r", 19, GRIS, C2, y + 37); mot(s, n, "x", 30, col, C3, y + 40, "d")
        if b: bouton(s, C4, y + 9, X1 - C4, 40, b, plein)
        y += 60
    # la carte
    xi, yi = LIEUX["chiffres_village"]["Lidi"]; nom_carte(s, xi - 86, yi + 30, "Ilsen", "200 habitants")
    a_decider(s, LP + 20, HB + 18, W - LP - 40, (("epidemie", "La fièvre à Ilsen", "encore 10 semaines pour répondre"), ("peuples", "Alliance avec les Lilimae ?", "encore 10 semaines pour répondre")))
    menus(s, W - 20 - 6 * 80, H - 74, 80); verifier(s, "chiffres_village")
def carte():
    s = fond("chiffres_carte"); L = LIEUX["chiffres_carte"]; LP = 444; X0, X1 = 24, LP - 24
    GENS = (("Anmae", "Ilta", 116, 2767, -64), ("Tadita", "Tadita", 48, 1104, 0), ("Nera", "Nera", 50, 1150, 0), ("Emaemae", "Emaemae", 31, 713, 0), ("Arare", "Arare", 60, 1380, 0), ("Illi", "Illi", 57, 1311, 0))
    # le voyage que la souris propose
    nx, ny = L["Nera"]; vx, vy = 500, 352; pointille(s, [(nx - 14, ny + 6), (vx + 16, vy - 4)], ACCENT); souris(s, vx, vy)
    for nom, cle, n, *_ in GENS:
        x, y = L[cle]
        if nom == "Nera": anneau(s, x, y, 15, BLANC); nom_carte(s, x + 24, y - 15, nom, f"{n} personnes")
        elif nom == "Emaemae": nom_carte(s, x - 98, y + 18, nom, f"{n} personnes")
        elif nom == "Anmae": nom_carte(s, x - 78, y + 22, nom, f"{n} habitants")
        else: nom_carte(s, x + 17, y - 15, nom, f"{n} personnes")
    boite(s, vx - 36, vy + 34, 262, 62, PAPIER, None, 6, ombre=True); suite(s, vx - 24, vy + 59, ("Aller ici : ", "b", 19, ENCRE), ("1 semaine de marche", "r", 19, ENCRE)); mot(s, "55 vivres par semaine, 43 l'hiver", "r", 18, GRIS, vx - 24, vy + 83)
    # le clan
    boite(s, -20, HB, LP + 20, H - HB + 20, PAPIER, None, 2, ombre=True)
    barre(s, "Automne, an 20", "semaine 36, en pause", 3, (("vivres", "Vivres", 8425, -64, "par semaine"), ("gens", "Habitants", 362, 3, "par an"), ("prestige", "Prestige", 100, 0, "")))
    mot(s, "Clan de Nera", "x", 34, ENCRE, X0, 120); bouton(s, X1 - 104, 90, 104, 38, "Fermer", k=18, dessin=croix)
    suite(s, X0, 150, ("50", "b", 20, ENCRE), (" personnes, ", "r", 20, GRIS), ("fidèle", "b", 20, VERT), (" (65 sur 100)", "r", 20, GRIS))
    mot(s, "Vivres du clan", "r", 20, GRIS, X0, 200); x = mot(s, "1150", "x", 66, ENCRE, X0 - 3, 254) + 22; mot(s, "Réserve pleine", "x", 28, VERT, x, 226); mot(s, "assez pour passer l'hiver", "m", 21, ENCRE, x, 253)
    mot(s, "Chaque semaine", "x", 21, ENCRE, X0, 300); releve(s, X0, 332, X1 - X0, (("Chasse et cueillette", 59), ("Repas des 50 personnes", -50)), ("Reste", 9), 30); mot(s, "la réserve est pleine : ce surplus se perd", "r", 18, GRIS, X0, 427)
    y = 468; mot(s, "Ce que Nera peut faire", "x", 21, ENCRE, X0, y); y += 14
    for t, a, b_, b, plein in (("Changer de place", "choisissez un endroit", "sur la carte", "Déplacer", False), ("Nourrir Anmae : 923 vivres", "sinon son grenier sera vide", "dans 43 semaines", "Donner", True), ("Chasser le troupeau", "encore 3 semaines ; rien à", "gagner, la réserve est pleine", "Chasser", False)):
        pygame.draw.line(s, TRAIT, (X0, y), (X1, y)); mot(s, t, "b", 20, ENCRE, X0, y + 27); mot(s, a, "r", 18, GRIS, X0, y + 49); mot(s, b_, "r", 18, GRIS, X0, y + 69); bouton(s, X1 - 112, y + 34, 112, 38, b, plein, k=18); y += 82
    pygame.draw.line(s, TRAIT, (X0, y), (X1, y)); y += 13; w = (X1 - X0 - 12) / 2
    for i, t in enumerate(("Vivre à Anmae", "Camper ici", "Couper en deux", "Honorer Nera")): bouton(s, int(X0 + (i % 2) * (w + 12)), y + (i // 2) * 44, int(w), 36, t, k=18)
    # mon peuple
    x, y, w = 1108, HB + 18, 408; boite(s, x, y, w, 298, PAPIER, None, 8, ombre=True); mot(s, "Mon peuple", "x", 21, ENCRE, x + 18, y + 31)
    c1, c2, c3 = x + 200, x + 284, x + w - 18
    for t, c in (("Personnes", c1), ("Vivres", c2), ("Par semaine", c3)): mot(s, t, "r", 17, GRIS, c, y + 58, "d")
    for i, (nom, _c, n, v, d) in enumerate(GENS):
        Y = y + 70 + i * 37
        if nom == "Nera": pygame.draw.rect(s, BLANC, (x + 6, Y, w - 12, 37))
        else: pygame.draw.line(s, TRAIT, (x + 18, Y), (x + w - 18, Y))
        if nom == "Nera": pygame.draw.rect(s, ACCENT, (x + 6, Y, 4, 37))
        icone(s, "hutte" if i == 0 else "camp", 22, ENCRE, x + 18, Y + 7); mot(s, nom, "b", 19, ENCRE, x + 50, Y + 25); mot(s, str(n), "r", 19, ENCRE, c1, Y + 25, "d"); mot(s, str(v), "b", 19, ENCRE, c2, Y + 25, "d"); mot(s, signe(d) if d else "plein", "b", 19, ton(d) if d else VERT, c3, Y + 25, "d")
    a_decider(s, x, y + 314, w, (("troupeau", "Le grand troupeau", "Nera, encore 3 semaines"), ("ble", "Manger les semences ?", "Anmae, encore 16 semaines")))
    menus(s, W - 20 - 6 * 80, H - 74, 80); verifier(s, "chiffres_carte")
if __name__ == "__main__":
    for n in sys.argv[1:] or ("village", "carte"): globals()[n]()
