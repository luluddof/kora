"""PISTE 1, image A : le village que l'on voit."""
from commun import *
def scene(t):
    rnd = random.Random(11); pre = (190, 204, 146); t.s.fill(pre)
    for _ in range(46): x, y = rnd.uniform(0, W), rnd.uniform(70, H); t.poly(mel(pre, (214, 220, 164), rnd.uniform(.3, .8)), courbe([(x + rnd.uniform(60, 150) * math.cos(a), y + rnd.uniform(16, 44) * math.sin(a)) for a in (0, 1, 2, 3.1, 4.2, 5.2)], True), a=150)
    # la riviere
    L = courbe([(1600, 372), (1452, 432), (1352, 528), (1300, 640), (1226, 740), (1180, 900)], n=16)
    def ruban(e): 
        g, d = [], []
        for i, p in enumerate(L):
            q = L[min(i + 1, len(L) - 1)]; o = L[max(i - 1, 0)]; dx, dy = q[0] - o[0], q[1] - o[1]; n = math.hypot(dx, dy) or 1; g.append((p[0] - dy / n * e, p[1] + dx / n * e)); d.append((p[0] + dy / n * e, p[1] - dx / n * e))
        return g + d[::-1]
    t.poly((222, 208, 160), ruban(72)); t.poly((92, 152, 192), ruban(62)); t.poly((112, 172, 208), ruban(46))
    for _ in range(30):
        i = rnd.randrange(6, len(L) - 6); e = rnd.uniform(-42, 42); x, y = L[i][0] + e, L[i][1] + rnd.uniform(-8, 8); t.trait((176, 212, 232), courbe([(x - 11, y), (x - 4, y - 2.5), (x + 4, y + 1.5), (x + 11, y - 1)], n=5), 1.6)
    # les champs, et le chemin
    t.trait((214, 196, 150), courbe([(1190, 480), (1240, 456), (1268, 400), (1276, 330), (1310, 280)]), 22); t.trait((214, 196, 150), courbe([(1236, 460), (1276, 486), (1316, 512)]), 18); t.trait((214, 196, 150), courbe([(842, 690), (838, 760), (800, 820), (790, 900)]), 26)
    for j in range(2):
        for i in range(4): ox, oy = iso(1288, 146, i * 66, j * 60); champ(t, ox, oy, 60, 54, 1, i + j * 4)
    gens(t, 1306, 246, 27, 3, "porte"); panier(t, 1314, 238, .7, (220, 180, 90))
    # la foret
    A = [(rnd.uniform(440, 1185), rnd.uniform(96, 168), rnd.uniform(.95, 1.35), rnd.randrange(9)) for _ in range(52)] + [(470 + rnd.uniform(-30, 20), 205 + i * 16, 1.0, i) for i in range(3)]
    for x, y, s, i in sorted((a for a in A if not (900 < a[0] < 1010 and a[1] > 130)), key=lambda a: a[1]): arbre(t, x, y, s, i)
    for x, y, q, i in ((470, 842, 1.2, 0), (520, 870, 1.3, 2), (430, 872, 1.3, 4), (1040, 862, 1.2, 1), (1094, 874, 1.2, 2), (1480, 846, 1.2, 0), (1520, 872, 1.3, 5)): arbre(t, x, y, q, i)
    for x, y in ((528, 222), (612, 206), (664, 200)): buisson(t, x, y, 1.15)
    gens(t, 562, 228, 32, 0, "tend", -1); panier(t, 582, 230, 1); gens(t, 640, 210, 32, 2, "tend"); panier(t, 588, 214, .01)
    # les bucherons
    t.poly((150, 106, 66), [(944, 196), (956, 196), (957, 184), (943, 184)], (92, 60, 38)); t.rond((214, 172, 118), 950, 184, 7, 3, (92, 60, 38), 1)
    for q in range(3): t.trait((128, 88, 54), [(976 + q * 6, 200 - q * 5), (1010 + q * 6, 204 - q * 5)], 6); t.rond((214, 172, 118), 1010 + q * 6, 204 - q * 5, 2.6)
    gens(t, 926, 200, 31, 5, "leve", 1, long=False); t.trait((96, 66, 40), [(934, 172), (944, 160)], 2); t.poly((110, 108, 104), [(940, 158), (948, 156), (950, 166), (944, 166)])
def village(t):
    cx, cy, rx, ry = 840, 470, 385, 245; sol = (226, 206, 164)
    t.poly(mel(sol, (190, 204, 146), .5), ovale(cx, cy, rx + 16, ry + 13)); t.poly(sol, ovale(cx, cy, rx, ry)); t.poly(clair(sol, .35), courbe([(720, 560), (860, 500), (1040, 520), (1060, 590), (900, 640), (760, 630)], True), a=200)
    palissade(t, cx, cy, rx, ry, -176, -4); palissade(t, cx, cy, rx, ry, 9, 20)
    maison(t, 786, 306, 104, 58, 30, 38, (196, 150, 84)); t.trait((96, 66, 40), [(786 + 90, 306 - 6), (786 + 90, 306 - 74)], 2.4); t.poly((63, 150, 150), courbe([(877, 233), (893, 238), (909, 233), (909, 248), (893, 253), (877, 248)], True, 4))
    for x, y in ((948, 326), (1030, 318), (1112, 350), (974, 384), (1056, 384), (1140, 408)): hutte(t, x, y, .92, porte=1 if x < 1050 else -1)
    gens(t, 1006, 398, 27, 1); gens(t, 1096, 408, 27, 4, "porte"); gens(t, 1016, 402, 19, 6)
    # l'atelier : un toit ouvert, des pots
    maison(t, 1140, 484, 70, 46, 30, 24, (190, 146, 88), ouvert=True)
    for i, (x, y) in enumerate(((1118, 534), (1132, 541), (1150, 545))): t.poly((184, 100, 62), courbe([(x - 4, y - 14), (x + 4, y - 14), (x + 7, y - 7), (x + 4, y), (x - 4, y), (x - 7, y - 7)], True, 5), (110, 54, 32), 1)
    gens(t, 1172, 542, 28, 7, "tend", -1)
    # le grenier, le plus gros dessin
    grenier(t, 602, 600, 1.2, 1439 / 15000, ROUGE)
    gens(t, 700, 612, 32, 1, "leve", -1, (150, 70, 58)); panier(t, 724, 616, 1.1, None)
    # la maison des guerriers
    maison(t, 742, 636, 64, 42, 26, 28, (178, 138, 84), (196, 162, 120)); gens(t, 806, 688, 30, 5, long=False, habit=(120, 76, 58)); lance(t, 815, 688)
    # la place : deux familles
    feu(t, 900, 610, 1.1)
    for i, (dx, h, g) in enumerate(((-24, 34, 0), (0, 35, 1), (22, 23, 2))): gens(t, 812 + dx, 588 + i % 2 * 4, h, g + 1, "leve" if i == 1 else "")
    for i, (dx, h, g) in enumerate(((-22, 35, 3), (2, 34, 4), (24, 22, 7))): gens(t, 1000 + dx, 612 + i % 2 * 4, h, g + 2, "leve" if i == 0 else "", -1)
    # le terrain libre
    P = lambda X, Y: iso(948, 630, X, Y); c = [P(0, 0), P(92, 0), P(92, 56), P(0, 56)]; t.poly((244, 234, 206), c)
    for a, b in zip(c, c[1:] + c[:1]):
        for q in range(0, 10, 2): t.trait((130, 104, 72), [(a[0] + (b[0] - a[0]) * q / 10, a[1] + (b[1] - a[1]) * q / 10), (a[0] + (b[0] - a[0]) * (q + 1.1) / 10, a[1] + (b[1] - a[1]) * (q + 1.1) / 10)], 2)
    for a in c: t.trait(BOIS, [a, (a[0], a[1] - 13)], 3.4)
    palissade(t, cx, cy, rx, ry, 176, 97); palissade(t, cx, cy, rx, ry, 82, 20)
    for a in (97, 82): x, y = cx + rx * math.cos(math.radians(a)), cy + ry * math.sin(math.radians(a)); pieu(t, x, y + 2, 54, 13)
def panneau(t):
    x, y, w = 22, 84, 408; t.poly((20, 14, 8), [(x + w - 2, 392), (x + w + 100, 436), (x + w - 2, 434)], a=50); carton(t, (x, y, w, 620), 12); t.poly(PAPIER, [(x + w - 2, 388), (x + w + 100, 430), (x + w - 2, 428)]); t.boite(ROUGE, (x, y, w, 8), 4); X = x + 22
    t.mot("Grenier", "t", 26, ENCRE, X, y + 46); t.mot("de la place pour 15000", "n", 17, GRIS, x + w - 20, y + 45, "d")
    t.mot("1439 vivres", "k", 46, ENCRE, X, y + 96); fleche(t, X + 9, y + 121, 1.15); t.mot("−112 par semaine", "k", 26, ROUGE, X + 28, y + 130)
    t.phrase(["On mange ", ("200", "g", None), ". La pêche rapporte ", ("57", "g", None), ","], 19, X, y + 164); t.phrase(["la cueillette ", ("32", "g", None), ". Il s'en gâte ", ("1", "g", None), "."], 19, X, y + 188)
    t.trait(FILET, [(X, y + 208), (x + w - 22, y + 208)], 1.5)
    t.mot("Vide dans 14 semaines", "k", 28, ROUGE, X, y + 246); t.mot("La récolte est dans 22 semaines.", "n", 19, ENCRE, X, y + 274); t.phrase(["Si rien ne change, environ ", ("70 personnes", "g", None)], 19, X, y + 298); t.mot("mourront ou partiront.", "n", 19, ENCRE, X, y + 322)
    t.trait(FILET, [(X, y + 342), (x + w - 22, y + 342)], 1.5); t.mot("Ce que vous pouvez faire", "g", 21, ENCRE, X, y + 374); Y = y + 392
    for verbe, a, b, c in (("Manger moins", "Personne ne meurt.", "Deux fois moins de naissances.", VERT), ("Pêcher plus", "On en perd 18 au lieu de 70.", "Les bûcherons vont à la rivière.", ENCRE), ("Ne plus payer en grain", "On en perd 32 au lieu de 70.", "Vos achats s'arrêtent.", ENCRE)):
        bw = 142
        if larg(verbe, "g", 19) > bw - 14: t.boite(ENCRE, (X, Y, bw, 58), 7); t.mot("Ne plus payer", "g", 19, (255, 250, 240), X + bw / 2, Y + 26, "c"); t.mot("en grain", "g", 19, (255, 250, 240), X + bw / 2, Y + 47, "c")
        else: bouton(t, X, Y, bw, 58, verbe, taille=19)
        t.mot(a, "g", 18, c, X + bw + 12, Y + 25); t.mot(b, "n", 17, GRIS, X + bw + 12, Y + 47); Y += 72
def bulle(t, x, y, titre, note, vers):
    w = 186; t.poly(PAPIER, [(vers[0], vers[1]), (vers[0] - 9, y + 81), (vers[0] + 9, y + 81)]); carton(t, (x, y, w, 82), 10); t.poly(PAPIER, [(vers[0], vers[1]), (vers[0] - 9, y + 80), (vers[0] + 9, y + 80)])
    t.mot(titre, "g", 19, ENCRE, x + w / 2, y + 22, "c"); t.mot(note, "n", 17, GRIS, x + w / 2, y + 41, "c"); bouton(t, x + 34, y + 48, w - 68, 27, "Répondre", "accent")
def etiquettes(t):
    etiquette(t, 758, 128, "Cueillette", "+32", "par semaine", VERT, vers=(694, 196)); etiquette(t, 1010, 112, "Bûcherons", None, "1 équipe au travail")
    etiquette(t, 1362, 78, "8 champs", None, "récolte dans 22 semaines, environ 6070 vivres"); etiquette(t, 1420, 620, "Pêche", "+57", "par semaine, 2 équipes", VERT)
    etiquette(t, 806, 402, "Chef et familles", None, "stabilité 81, bonne", suite=True); etiquette(t, 1070, 424, "Habitants", None, "mangent 200 par semaine")
    bulle(t, 716, 464, "La fièvre", "répondre en 10 semaines", (806, 556)); bulle(t, 910, 480, "Alliance des Lilimae", "répondre en 10 semaines", (990, 578))
    etiquette(t, 1144, 566, "Ateliers et métiers", None, "3 équipes", suite=True); etiquette(t, 760, 716, "Guerriers", None, "aucune troupe levée", suite=True)
    x, y = 962, 726; t.poly(PAPIER, [(x, y - 34), (x - 9, y + 1), (x + 9, y + 1)]); carton(t, (x - 76, y, 152, 86), 8); t.mot("Terrain libre", "g", 19, ENCRE, x, y + 21, "c"); t.mot("rien en chantier", "n", 17, ENCRE, x, y + 41, "c"); bouton(t, x - 56, y + 50, 112, 29, "Bâtir")
    etiquette(t, 566, 736, "Palissade", None, "bonne défense", vers=(590, 672))
if __name__ == "__main__":
    t = Image(); scene(t)
    pirogue(t, 1366, 530, 1.0, -.5); gens(t, 1346, 532, 28, 1, "leve", -1); gens(t, 1384, 516, 28, 2, long=False); pirogue(t, 1246, 742, 1.0, -.7); gens(t, 1230, 750, 28, 5, "tend", -1, long=False); gens(t, 1262, 728, 28, 4)
    village(t); panneau(t); etiquettes(t); barre(t, "Ilsen", "200 habitants", "Printemps, an 48", "semaine 11", 1, [("121", "argent"), ("99", "prestige")], True, "4 naissances et 5 morts par an"); t.finir("dessin_village")
