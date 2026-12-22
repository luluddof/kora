"""PISTE 1, image B : la carte ; chaque groupe est un petit dessin qui a son nom."""
from commun import *
SABLE = (240, 224, 184); P = {k: (v[0], v[1]) for k, v in LIEUX["an20"].items()}
def sol(t, x, y, rx, ry, choisi=False):
    if choisi: t.poly((20, 14, 8), ovale(x + 2, y + 4, rx + 8, ry + 8), a=50); t.poly((255, 255, 255), ovale(x, y, rx + 7, ry + 7)); t.poly(ENCRE, ovale(x, y, rx + 3.4, ry + 3.4))
    t.poly(mel(SABLE, (150, 130, 90), .35), ovale(x, y, rx + 1.2, ry + 1.2)); t.poly(SABLE, ovale(x, y, rx, ry))
def camp(t, x, y, i=0, choisi=False):
    s = 1.1 if choisi else .82; sol(t, x, y, 62 * s, 27 * s, choisi)
    for dx, dy, q in ((-28, -4, .84), (26, -5, .84), (-2, -10, 1.0)): tente(t, x + dx * s, y + dy * s, s * q * 1.05, ((206, 92, 74), (214, 178, 128), (196, 150, 100))[(0 if q == 1 else 1 + (dx > 0))])
    feu(t, x + 8 * s, y + 13 * s, .8 * s); gens(t, x - 14 * s, y + 16 * s, 25 * s, i); gens(t, x + 30 * s, y + 13 * s, 25 * s, i + 3, "", -1)
def nom(t, x, y, n, pers): etiquette(t, x, y, n, None, f"{pers} personnes")
def village(t, x, y):
    sol(t, x, y, 92, 46); palissade(t, x, y, 90, 44, -178, -2, 17)
    for dx, dy, i in ((-52, -8, 0), (-14, -18, 1), (-34, 14, 2)): hutte(t, x + dx, y + dy, .62)
    grenier(t, x + 44, y + 18, .52, 2767 / 10000, ROUGE); gens(t, x + 2, y + 24, 23, 1); gens(t, x - 10, y + 27, 23, 4)
    palissade(t, x, y, 90, 44, 178, 104, 17); palissade(t, x, y, 90, 44, 76, 2, 17)
def fiche(t):
    x, y, w = 22, 84, 408; carton(t, (x, y, w, 656), 12); t.boite(ENCRE, (x, y, w, 8), 4); X = x + 22; xd = x + w - 22
    t.mot("Clan de Nera", "t", 28, ENCRE, X, y + 46); t.mot("50 personnes", "g", 19, ENCRE, X + larg("Clan de Nera", "t", 28) + 14, y + 45); croix(t, xd - 8, y + 38, 7)
    t.mot("1150 vivres", "k", 46, ENCRE, X, y + 98); fleche(t, X + 9, y + 124, 1.15, False, VERT); t.mot("+9 par semaine", "k", 26, VERT, X + 28, y + 132)
    t.phrase(["On mange ", ("50", "g", None), ". La chasse et la cueillette"], 19, X, y + 166); t.phrase(["rapportent ", ("59", "g", None), ". La réserve est pleine."], 19, X, y + 190)
    t.trait(FILET, [(X, y + 210), (xd, y + 210)], 1.5)
    t.mot("Le clan passera l'hiver", "k", 26, VERT, X, y + 246); t.mot("Au plus bas, il aura encore 1023 vivres.", "n", 19, ENCRE, X, y + 274); t.mot("Il vous est fidèle : 65 sur 100.", "n", 19, ENCRE, X, y + 298)
    t.trait(FILET, [(X, y + 318), (xd, y + 318)], 1.5); t.mot("Ce que vous pouvez faire", "g", 21, ENCRE, X, y + 350); Y = y + 368
    for v, a, b, c in (("Déplacer", "Cliquez un lieu sur la carte :", "le clan y marche.", ENCRE), ("Nourrir Anmae", "Porter 500 vivres :", "Anmae tient jusqu'à la récolte.", VERT), ("Honorer", "Fidélité 85 au lieu de 65,", "pour 5 de prestige.", ENCRE)):
        bouton(t, X, Y, 142, 58, v, taille=19); t.mot(a, "g", 18, c, X + 154, Y + 25); t.mot(b, "n", 17, GRIS, X + 154, Y + 47); Y += 70
    X2 = X
    for v in ("Camper", "Séparer", "Réunir", "S'installer"): bw = larg(v, "g", 18) + 24; bouton(t, X2, Y + 6, bw, 38, v, "vide"); X2 += bw + 8.6
if __name__ == "__main__":
    t = Image(carte("an20", .22)); nx, ny = P["Nera"]; dx, dy = LIEUX["lieux"]["-6,4"]
    # la chasse et la cueillette de Nera
    pointilles(t, [(nx - 70, ny + 18), (nx - 112, ny + 62), (dx + 34, dy - 74), (dx, dy)])
    sol(t, 566, 236, 78, 30)
    for a, b, q, z in ((-44, -4, 1.15, 1), (-8, -12, 1.15, 1), (26, -2, 1.2, 1), (-22, 14, 1.1, 1)): bete(t, 566 + a, 236 + b, q, -z)
    camp(t, nx, ny, 0, True)
    for i, (a, b) in enumerate(((-106, -40), (-88, -26), (-122, -24))): gens(t, nx + a, ny + b, 26, i * 3 + 1, "leve", -1, long=False); lance(t, nx + a - 10, ny + b - 2, 24)
    buisson(t, nx + 118, ny + 22, 1); gens(t, nx + 95, ny + 30, 26, 2, "tend"); gens(t, nx + 141, ny + 30, 26, 4, "tend", -1); panier(t, nx + 117, ny + 37, .85); [(carton(t, (a, b, larg(m, "g", 17) + 16, 25), 6), t.mot(m, "g", 17, ENCRE, a + 8, b + 18)) for a, b, m in ((nx - 162, ny - 18, "12 chassent"), (nx + 74, ny + 42, "14 cueillent"))]
    for n, i, p in (("Tadita", 1, 48), ("Emaemae", 2, 31), ("Arare", 3, 60), ("Illi", 4, 57)): x, y = P[n]; camp(t, x, y, i); nom(t, x, y + 27, n, p)
    vx, vy = P["Ilta"]; village(t, vx, vy)
    # ou l'on peut aller
    t.poly((255, 255, 255), ovale(dx, dy, 25, 12)); t.poly(ENCRE, ovale(dx, dy, 21, 9)); t.poly((255, 255, 255), ovale(dx, dy, 15, 5.6)); curseur(t, dx + 2, dy - 2, 1.25)
    etiquette(t, dx + 22, dy + 30, "Aller ici", None, "2 semaines de marche")
    etiquette(t, nx - 10, ny + 37, "Nera", None, "50 personnes"); etiquette(t, nx - 98, ny - 150, "Une chasse possible", None, "répondre en 3 semaines") if False else None
    carton(t, (470, 108, 206, 82), 10); t.poly(PAPIER, [(566, 206), (557, 188), (575, 188)]); t.mot("Un troupeau passe", "g", 19, ENCRE, 573, 130, "c"); t.mot("répondre en 3 semaines", "n", 17, GRIS, 573, 149, "c"); bouton(t, 516, 156, 114, 27, "Répondre", "accent")
    # le village
    x, y, w = 1010, 372, 348; t.poly(PAPIER, [(960, 440), (x + 2, 424), (x + 2, 448)]); carton(t, (x, y, w, 150), 10); t.poly(PAPIER, [(960, 440), (x + 2, 424), (x + 2, 448)]); t.mot("Anmae", "g", 21, ENCRE, x + 16, y + 28); t.mot("village, 116 personnes", "n", 17, GRIS, x + 20 + larg("Anmae", "g", 21), y + 28)
    a = mot
    t.mot("2767 vivres", "k", 24, ENCRE, x + 16, y + 58); t.mot("−64 par semaine", "k", 22, ROUGE, x + 28 + larg("2767 vivres", "k", 24), y + 58); t.mot("On mange 116, on en rapporte 56, 4 se gâtent.", "n", 17, ENCRE, x + 16, y + 81); t.phrase([("Vide dans 43 semaines", "g", ROUGE), ", récolte dans 49."], 17, x + 16, y + 102); bouton(t, x + 16, y + 112, 190, 29, "Entrer et bâtir")
    x, y, w = 776, 556, 236; t.poly(PAPIER, [(900, 520), (890, y + 1), (910, y + 1)]); carton(t, (x, y, w, 82), 10); t.poly(PAPIER, [(900, 520), (890, y + 1), (910, y + 1)]); t.mot("Manger les semences ?", "g", 19, ENCRE, x + w / 2, y + 22, "c"); t.mot("répondre en 16 semaines", "n", 17, GRIS, x + w / 2, y + 41, "c"); bouton(t, x + w / 2 - 57, y + 48, 114, 27, "Répondre", "accent")
    fiche(t); rubriques(t); barre(t, "Kora", "362 personnes", "Automne, an 20", "semaine 36", 3, [("100", "prestige")], note="1 village et 5 clans"); t.finir("dessin_carte")
