"""PISTE 2 : SUR LE LIEU. Presque pas de panneau : chaque chose se lit a cote d'elle-meme."""
from trait import *
import random
EAU = (62, 116, 200)
def courbe(P, n=60):
    """Une ligne souple qui passe par ces points."""
    P = [P[0]] + list(P) + [P[-1]]; out = []
    for i in range(1, len(P) - 2):
        a, b, c, d = P[i - 1:i + 3]
        for j in range(n):
            t = j / n; out.append(tuple(.5 * (2 * b[k] + (c[k] - a[k]) * t + (2 * a[k] - 5 * b[k] + 4 * c[k] - d[k]) * t * t + (3 * b[k] - a[k] - 3 * c[k] + d[k]) * t ** 3) for k in (0, 1)))
    return out + [P[-1]]
def riviere(s, pts, ep):
    def f(g, k):
        Q = [(x * k, y * k) for x, y in courbe(pts)]
        for x, y in Q: pygame.draw.circle(g, EAU, (x, y), ep * k / 2)
        for a, b in zip(Q, Q[1:]): pygame.draw.line(g, EAU, a, b, int(ep * k))
    forme(s, 0, 0, W, H, f, 2)
# --- le village, dessine -----------------------------------------------------------------------
BOIS, BOIS2, CHAUME, CHAUME2, TERRE, NOIR = (122, 84, 50), (88, 58, 34), (222, 184, 104), (176, 132, 62), (232, 208, 166), (48, 34, 24)
def ombre(g, x, y, w, h): pygame.draw.ellipse(g, (20, 40, 26, 70), (x - w / 2, y - h / 2, w, h))
def hutte(s, x, y, t, mur=TERRE):
    """(x, y) : le milieu du pied ; t : la largeur."""
    def f(g, k):
        u = t * k; X, Y = u * .7, u * 1.15; ombre(g, X + u * .06, Y, u * 1.1, u * .3)
        pygame.draw.rect(g, NOIR, (X - u * .4 - k, Y - u * .42, u * .8 + 2 * k, u * .44), border_radius=int(u * .1)); pygame.draw.rect(g, mur, (X - u * .4, Y - u * .42, u * .8, u * .42), border_radius=int(u * .1)); pygame.draw.rect(g, NOIR, (X - u * .1, Y - u * .27, u * .2, u * .27), border_top_left_radius=int(u * .08), border_top_right_radius=int(u * .08))
        T = [(X, Y - u * 1.02), (X + u * .58, Y - u * .3), (X, Y - u * .22), (X - u * .58, Y - u * .3)]; pygame.draw.polygon(g, CHAUME, T); pygame.draw.polygon(g, CHAUME2, [T[0], T[1], T[2]])
        for a in (-.4, -.2, 0, .2, .4): pygame.draw.line(g, (140, 100, 46), T[0], (X + a * u, Y - u * (.24 + abs(a) * .1)), max(1, int(.8 * k)))
        pygame.draw.lines(g, NOIR, True, T, int(1.6 * k))
    forme(s, x - t * .7, y - t * 1.15, t * 1.4, t * 1.35, f)
def grenier(s, x, y, t):
    def f(g, k):
        u = t * k; X, Y = u * .7, u * 1.4; ombre(g, X + u * .06, Y, u * 1.05, u * .28)
        for a in (-.3, .3, 0): pygame.draw.line(g, BOIS2, (X + a * u, Y), (X + a * u, Y - u * .3), int(u * .09))
        B = [(X - u * .4, Y - u * .3), (X + u * .4, Y - u * .3), (X + u * .34, Y - u * .85), (X - u * .34, Y - u * .85)]; pygame.draw.polygon(g, BOIS, B)
        for q in (.42, .54, .66, .78): pygame.draw.line(g, BOIS2, (X - u * .38, Y - u * q), (X + u * .38, Y - u * q), int(1.2 * k))
        pygame.draw.lines(g, NOIR, True, B, int(1.6 * k)); pygame.draw.rect(g, NOIR, (X - u * .1, Y - u * .66, u * .2, u * .26))
        T = [(X, Y - u * 1.36), (X + u * .54, Y - u * .8), (X - u * .54, Y - u * .8)]; pygame.draw.polygon(g, CHAUME, T); pygame.draw.polygon(g, CHAUME2, [T[0], T[1], (X, Y - u * .8)]); pygame.draw.lines(g, NOIR, True, T, int(1.6 * k))
    forme(s, x - t * .7, y - t * 1.4, t * 1.4, t * 1.6, f)
def longue(s, x, y, w, h, mur=BOIS, lances=False):
    def f(g, k):
        W_, H_ = w * k, h * k; X, Y = W_ * .1, H_ * 1.3; ombre(g, X + W_ / 2, Y, W_ * 1.1, H_ * .4)
        pygame.draw.rect(g, mur, (X, Y - H_ * .5, W_, H_ * .5)); pygame.draw.rect(g, NOIR, (X, Y - H_ * .5, W_, H_ * .5), int(1.6 * k)); pygame.draw.rect(g, NOIR, (X + W_ * .42, Y - H_ * .4, W_ * .16, H_ * .4))
        T = [(X - W_ * .07, Y - H_ * .45), (X + W_ * .1, Y - H_ * 1.05), (X + W_ * .9, Y - H_ * 1.05), (X + W_ * 1.07, Y - H_ * .45)]; pygame.draw.polygon(g, CHAUME, T); pygame.draw.polygon(g, CHAUME2, [((a + b) / 2, (c + d) / 2) for (a, c), (b, d) in ((T[0], T[1]), (T[3], T[2]))] + [T[3], T[0]]); pygame.draw.lines(g, NOIR, True, T, int(1.6 * k))
        if lances:
            for a in (.16, .24, .76, .84): pygame.draw.line(g, NOIR, (X + W_ * a, Y), (X + W_ * a, Y - H_ * .85), int(2 * k)); pygame.draw.polygon(g, (150, 150, 150), [(X + W_ * a - 3 * k, Y - H_ * .82), (X + W_ * a + 3 * k, Y - H_ * .82), (X + W_ * a, Y - H_ * 1.02)])
    forme(s, x - w * .6, y - h * 1.3, w * 1.2, h * 1.55, f)
def pieux(s, cx, cy, rx, ry, devant, h=26, porte=(1.25, 1.5)):
    def f(g, k):
        n = 108; L = sorted(((cy + ry * math.sin(i * 2 * math.pi / n), cx + rx * math.cos(i * 2 * math.pi / n), i * 2 * math.pi / n) for i in range(n)))
        for y, x, a in L:
            if (math.sin(a) >= -.02) != devant or porte[0] < a < porte[1]: continue
            X, Y, w = x * k, y * k, 9 * k; Pt = [(X - w / 2, Y), (X - w / 2, Y - h * k * .8), (X, Y - h * k), (X + w / 2, Y - h * k * .8), (X + w / 2, Y)]; pygame.draw.polygon(g, BOIS if int(a * 50) % 2 else (136, 96, 58), Pt); pygame.draw.lines(g, NOIR, True, Pt, max(1, int(1.1 * k)))
    forme(s, 0, 0, W, H, f, 2)
def arbre(s, x, y, t):
    def f(g, k):
        u = t * k; ombre(g, u * .75, u * 1.3, u * .9, u * .25); pygame.draw.line(g, BOIS2, (u * .7, u * 1.3), (u * .7, u * .8), int(u * .12))
        for dx, dy, r in ((-.2, .75, .3), (.22, .72, .32), (0, .45, .38)): pygame.draw.circle(g, (38, 92, 56), (u * (.7 + dx), u * dy), u * r)
        for dx, dy, r in ((-.24, .68, .18), (-.04, .36, .24)): pygame.draw.circle(g, (62, 124, 74), (u * (.7 + dx), u * dy), u * r)
    forme(s, x - t * .7, y - t * 1.3, t * 1.5, t * 1.5, f)
def pirogue(s, x, y, w, ang=0):
    def f(g, k):
        u = w * k; pygame.draw.polygon(g, BOIS2, [(0, u * .3), (u * .14, u * .44), (u * .86, u * .44), (u, u * .3), (u * .8, u * .36), (u * .2, u * .36)]); pygame.draw.circle(g, NOIR, (u * .45, u * .14), u * .07); pygame.draw.polygon(g, (190, 90, 50), [(u * .38, u * .36), (u * .52, u * .36), (u * .48, u * .2), (u * .42, u * .2)]); pygame.draw.line(g, NOIR, (u * .5, u * .24), (u * .82, u * .02), int(1.4 * k))
    im = lisse(w, w * .5, f); im = pygame.transform.rotate(im, ang); poser(s, im, x - im.get_width() / 2, y - im.get_height() / 2)
# --- les etiquettes ----------------------------------------------------------------------------
def trait_vers(s, a, b):
    """Le fil qui relie l'etiquette a la chose, un rond au bout."""
    def f(g, k):
        for c, e in ((ENCRE, 5), (PAPIER, 2.4)): pygame.draw.line(g, c, (a[0] * k, a[1] * k), (b[0] * k, b[1] * k), int(e * k)); pygame.draw.circle(g, c, (b[0] * k, b[1] * k), (4 + e / 2) * k)
    forme(s, 0, 0, W, H, f, 2)
def etiquette(s, x, y, w, nom, nombre, verbe=None, vers=None, ic=None, col=ENCRE, plein=False, lb=None):
    """Un lieu : son nom, son nombre, son geste."""
    h = 66
    if vers: trait_vers(s, (x if vers[0] < x else x + w if vers[0] > x + w else vers[0], y + h / 2 if vers[0] < x or vers[0] > x + w else y if vers[1] < y else y + h), vers)
    boite(s, x, y, w, h, PAPIER, None, 8, ombre=True); X = x + 14
    if ic: icone(s, ic, 28, ENCRE, X, y + 19); X += 40
    mot(s, nom, "x", 21, ENCRE, X, y + 28)
    if isinstance(nombre, str): nombre = ((nombre, "b", 19, col),)
    suite(s, X, y + 52, *nombre)
    if verbe: lb = lb or larg(verbe, "b", 18) + 26; bouton(s, x + w - lb - 12, y + 14, lb, 38, verbe, plein, k=18)
def bande_temps(s, x, y, date, vitesse):
    w = 148 + 22 + 60 + 5 * 34 + 40 + larg(date, "x", 21) + larg(", en pause", "r", 20) + 14; boite(s, x, y, w, 56, PAPIER, None, 8, ombre=True); X = mot(s, date, "x", 21, ENCRE, x + 16, y + 35); X = mot(s, ", en pause", "r", 20, GRIS, X, y + 35); temps(s, X + 20, y + 8, vitesse); return x + w
def croix_fermer(s, x, y, t=34): boite(s, x, y, t, t, BLANC, ENCRE, 6); croix(s, x + 9, y + 9, t - 18, ENCRE); CLICS.append((x, y, t, t, "x"))
def village():
    s = fond("lieu_village"); cx, cy, rx, ry = 742, 368, 284, 172
    riviere(s, [(1160, -300), (1150, -240), (1107, -106), (1165, 80), (1059, 310), (963, 550), (867, 742), (723, 966), (650, 1050)], 32)
    for x, y, t in ((474, 660, 50), (536, 690, 44), (430, 706, 46), (498, 742, 52), (566, 752, 42), (590, 676, 38)): arbre(s, x, y, t)
    pirogue(s, 1146, 40, 74); pirogue(s, 1146, 196, 74)
    forme(s, 0, 0, W, H, lambda g, k: (pygame.draw.ellipse(g, (196, 164, 112), ((cx - rx) * k, (cy - ry) * k, 2 * rx * k, 2 * ry * k)), pygame.draw.ellipse(g, (210, 180, 128), ((cx - rx * .92) * k, (cy - ry * .9) * k, 2 * rx * .92 * k, 2 * ry * .88 * k))), 2)
    pieux(s, cx, cy, rx, ry, False, 32)
    for x, y, t in ((628, 266, 56), (706, 256, 56), (690, 326, 56), (778, 372, 56)): hutte(s, x, y, t)
    hutte(s, 850, 296, 80, (240, 222, 186)); longue(s, 954, 338, 70, 44, lances=True)
    for x, y in ((522, 338), (586, 362), (530, 414)): grenier(s, x, y, 58)
    longue(s, 884, 414, 68, 42, (150, 110, 70)); longue(s, 826, 474, 68, 42, (150, 110, 70))
    for x, y, t in ((686, 440, 56), (738, 498, 56)): hutte(s, x, y, t)
    def lot(g, k):
        for i in range(20):
            a = i * math.pi / 10; pygame.draw.line(g, BLANC, ((42 + 38 * math.cos(a)) * k, (24 + 20 * math.sin(a)) * k), ((42 + 38 * math.cos(a + .18)) * k, (24 + 20 * math.sin(a + .18)) * k), int(3.4 * k))
        pygame.draw.line(g, BLANC, (30 * k, 24 * k), (54 * k, 24 * k), 5 * k); pygame.draw.line(g, BLANC, (42 * k, 12 * k), (42 * k, 36 * k), 5 * k)
    forme(s, 586, 452, 84, 48, lot); pieux(s, cx, cy, rx, ry, True, 32, (1.02, 1.22))
    # le grenier : la fiche ouverte
    x, y, w, h = 20, 88, 412, 440; trait_vers(s, (x + w, 316), (512, 316)); boite(s, x, y, w, h, PAPIER, None, 8, ombre=True); X = x + 20
    mot(s, "Le grenier", "x", 26, ENCRE, X, y + 38); croix_fermer(s, x + w - 50, y + 14)
    X2 = mot(s, "1439", "x", 60, ENCRE, X - 2, y + 104); mot(s, "vivres", "r", 19, GRIS, X, y + 126); X2 += 18; mot(s, "−112 par semaine", "x", 25, ROUGE, X2, y + 78); mot(s, "vide dans 14 semaines", "b", 21, ENCRE, X2, y + 104)
    mot(s, "On mange 200, on gâte 1. La pêche", "r", 20, ENCRE, X, y + 160); mot(s, "rapporte 57, la cueillette 32.", "r", 20, ENCRE, X, y + 184)
    suite(s, X, y + 214, ("Récolte dans 22 semaines, ", "r", 20, ENCRE), ("trop tard :", "b", 20, ROUGE)); mot(s, "70 personnes mourront ou partiront.", "b", 20, ROUGE, X, y + 238)
    Y = y + 254
    for v, a, b, col, plein in (("Manger moins", "0 perdu", "moitié moins de naissances", VERT, True), ("Pêcher plus", "18 perdus", "les bûcherons vont pêcher", ROUGE, False), ("Arrêter les achats", "32 perdus", "on les paie en grain", ROUGE, False)):
        bouton(s, X, Y + 8, 162, 42, v, plein, k=18); mot(s, a, "x", 21, col, X + 176, Y + 26); mot(s, b, "r", 18, GRIS, X + 176, Y + 47); Y += 60
    # les autres lieux : nom, nombre, geste
    etiquette(s, 462, 88, 346, "Les 6 huttes", (("Une fièvre, ", "b", 19, ROUGE), ("reste 10 semaines", "r", 19, ENCRE)), "Répondre", (700, 212))
    etiquette(s, 826, 88, 272, "Lidi, le chef", (("stabilité 81, ", "r", 19, ENCRE), ("bonne", "b", 19, VERT)), "Familles", (852, 226))
    R, LR = 1190, 326
    etiquette(s, R, 88, LR, "La rivière", "+57 vivres par semaine", "Pêcher plus", (1164, 121), None, VERT, lb=112)
    etiquette(s, R, 222, LR, "La palissade", "niveau 3 sur 3", "Guerriers", (1014, 306))
    etiquette(s, R, 356, LR, "Les 2 ateliers", "10 bûcherons", "Métiers", (904, 396))
    etiquette(s, R, 540, LR, "Les 8 champs", (("+6070 ", "b", 19, VERT), ("dans 22 semaines", "r", 19, ENCRE)), "Voir", (1100, 573))
    etiquette(s, 20, 552, 300, "Le chantier", "rien en cours", "Bâtir", (612, 488))
    etiquette(s, 20, 672, 300, "Les bois", "+32 vivres par semaine", None, (424, 700), None, VERT)
    etiquette(s, 632, 782, 384, "Les Lilimae, vos voisins", (("Une alliance ? ", "b", 19, ROUGE), ("reste 10 semaines", "r", 19, ENCRE)), "Répondre")
    # le temps, le titre, les menus
    bande_temps(s, 20, 14, "Printemps, an 48", 1)
    w = 326; x = W - 20 - w; boite(s, x, 14, w, 56, PAPIER, None, 8, ombre=True); X = mot(s, "Ilsen", "x", 28, ENCRE, x + 14, 52); mot(s, "200 habitants", "r", 19, ENCRE, X + 10, 51); bouton(s, W - 20 - 114, 22, 106, 40, "Fermer", dessin=croix)
    menus(s, W - 20 - 6 * 80, H - 74, 80); verifier(s, "lieu_village")
def carte():
    s = fond("lieu_carte"); L = LIEUX["lieu_carte"]; nx, ny = L["Nera"]; ax, ay = L["Ilta"]; ox, oy = 600, 430; sx, sy = 900, 750
    # ou il peut aller : trois chemins, trois endroits
    pointille(s, [(nx - 14, ny + 16), (ox + 14, oy - 13)], ACCENT); pointille(s, [(nx + 14, ny + 14), (ax - 22, ay - 20)], ACCENT); pointille(s, courbe([(nx + 2, ny + 22), (752, 470), (816, 640), (sx - 14, sy - 16)], 20), ACCENT)
    for x, y in ((ox, oy), (sx, sy)): boite(s, x - 19, y - 19, 38, 38, ACCENT, PAPIER, 19, 3); icone(s, "pas", 24, BLANC, x - 12, y - 12)
    def but(x, y, nom, marche, g, hiver, w=276):
        boite(s, x, y, w, 62, PAPIER, None, 8, ombre=True); suite(s, x + 14, y + 26, (nom, "x", 20, ENCRE), (f" : {marche} de marche", "r", 19, ENCRE)); suite(s, x + 14, y + 50, (f"{signe(g)} par semaine", "b", 19, ton(g)), (", l'hiver ", "r", 19, ENCRE), (signe(hiver), "b", 19, ton(hiver)))
    but(ox - 138, oy + 28, "À l'ouest", "1 semaine", 7, -11); but(sx + 28, sy - 34, "Au sud", "2 semaines", 10, -38)
    # les siens
    anneau(s, nx, ny, 16, BLANC); mot(s, "Nera", "x", 22, ENCRE, nx + 26, ny - 2, halo=PAPIER)
    for nom, n in (("Tadita", 48), ("Emaemae", 31), ("Arare", 60), ("Illi", 57)):
        x, y = L[nom]; X = mot(s, nom, "x", 21, ENCRE, x + 18, y + 7, halo=PAPIER); mot(s, f"{n} personnes", "m", 19, ENCRE, X + 7, y + 7, halo=PAPIER)
    # le troupeau
    boite(s, 640, 84, 262, 62, PAPIER, None, 8, ombre=True); icone(s, "troupeau", 38, ENCRE, 652, 96); mot(s, "Un grand troupeau", "x", 20, ENCRE, 702, 110); mot(s, "part dans 3 semaines", "r", 19, ENCRE, 702, 134); trait_vers(s, (690, 146), (690, 236))
    # Anmae : un probleme, une question
    x, y = ax + 30, ay - 78; w = 372; boite(s, x, y, w, 170, PAPIER, None, 8, ombre=True); suite(s, x + 14, y + 29, ("Village d'Anmae", "x", 21, ENCRE), ("  116 habitants", "r", 19, ENCRE)); suite(s, x + 14, y + 57, ("2767", "x", 22, ENCRE), (" vivres  ", "r", 19, ENCRE), ("−64 par semaine", "b", 20, ROUGE)); mot(s, "vide dans 43 semaines, 6 avant la récolte", "r", 19, ENCRE, x + 14, y + 82); pygame.draw.line(s, TRAIT, (x + 14, y + 96), (x + w - 14, y + 96)); mot(s, "Manger les semences ?", "b", 19, ENCRE, x + 14, y + 125); mot(s, "reste 16 semaines", "r", 19, ENCRE, x + 14, y + 150); bouton(s, x + w - 118, y + 112, 104, 40, "Répondre", k=18)
    mot(s, "Vivre au village : 2 semaines de marche", "b", 19, ENCRE, 832, 372, halo=PAPIER)
    # la fiche, a cote de lui
    x, y, w, h = 208, 84, 420, 312; trait_vers(s, (x + w, 292), (nx - 19, ny - 6)); boite(s, x, y, w, h, PAPIER, None, 8, ombre=True); X = x + 18
    suite(s, X, y + 38, ("Nera", "x", 28, ENCRE), ("  50 personnes", "r", 20, ENCRE)); bouton(s, x + w - 176, y + 12, 116, 36, "Autres gestes", k=17); croix_fermer(s, x + w - 48, y + 13)
    X2 = mot(s, "1150", "x", 52, ENCRE, X - 2, y + 98); X2 = mot(s, "vivres", "r", 20, ENCRE, X2 + 8, y + 98); fleche(s, X2 + 20, y + 81, 17, VERT, True); mot(s, "+9 par semaine", "x", 26, VERT, X2 + 44, y + 98)
    mot(s, "Ils ramassent 59 et mangent 50. Réserve pleine :", "r", 19, ENCRE, X, y + 126); mot(s, "elle suffit pour l'hiver, à −16 par semaine.", "r", 19, ENCRE, X, y + 149); Y = y + 154
    for v, a, b, col, plein in (("Déplacer", "choisissez un endroit", "à l'ouest, au sud, ailleurs", ENCRE, False), ("Donner 923 vivres", "+923 pour Anmae", "assez jusqu'à la récolte", VERT, True), ("Chasser le troupeau", "rien à gagner", "la réserve est déjà pleine", GRIS, False)):
        bouton(s, X, Y + 7, 178, 38, v, plein, k=18); mot(s, a, "x", 19, col, X + 190, Y + 23); mot(s, b, "r", 17, GRIS, X + 190, Y + 42); Y += 51
    souris(s, ox + 10, oy + 4)
    bande_temps(s, 20, 14, "Automne, an 20", 3)
    w = 494; x = W - 20 - w; boite(s, x, 14, w, 56, PAPIER, None, 8, ombre=True); suite(s, x + 16, 49, ("Mon peuple", "x", 21, ENCRE), ("   362 ", "b", 20, ENCRE), ("personnes", "r", 20, GRIS), ("   8425 ", "b", 20, ENCRE), ("vivres, ", "r", 20, GRIS), ("−64 par semaine", "b", 20, ROUGE))
    menus(s, W - 20 - 6 * 80, H - 74, 80); verifier(s, "lieu_carte")
if __name__ == "__main__":
    for n in sys.argv[1:] or ("village", "carte"): globals()[n]()
