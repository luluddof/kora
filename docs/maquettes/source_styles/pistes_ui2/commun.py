"""Ce que les quatre images ont en commun : la barre du haut, les boutons, les etiquettes, la carte adoucie."""
from dessin import *
LIEUX = json.loads((ICI / "places.json").read_text(encoding="utf-8"))
class Image(Toile):
    """Une toile, et les mots qu'on posera dessus a la fin."""
    def __init__(s, fond=None): super().__init__(W, H, fond); s.apres = []
    def mot(s, *a, **k): s.apres.append(lambda im: mot(im, *a, **k))
    def phrase(s, *a, **k): s.apres.append(lambda im: phrase(im, *a, **k))
    def para(s, txt, st, h, col, x, y, w, pas=None): s.apres.append(lambda im: para(im, txt, st, h, col, x, y, w, pas)); return y + len(lignes(txt, st, h, w)) * (pas or round(h * 1.25))
    def icone(s, *a): s.apres.append(lambda im: icone(im, *a))
    def finir(s, nom):
        im = s.rendre().convert(); [f(im) for f in s.apres]; SORTIE.mkdir(parents=True, exist_ok=True); pygame.image.save(im, str(SORTIE / f"{nom}.png")); verifier(nom)
def carte(nom, voile=.2):
    im = pygame.image.load(str(ICI / f"carte_{nom}.png")).convert(); v = pygame.Surface(im.get_size()); v.fill(PAPIER); v.set_alpha(int(255 * voile)); im.blit(v, (0, 0)); return im
def bouton(t, x, y, w, h, txt, genre="plein", taille=18, col=None):
    """plein : encre ; accent : on attend votre reponse ; vide : un simple contour."""
    fond = {"plein": ENCRE, "accent": ACCENT, "vide": BLANC}[genre]; t.boite(fond, (x, y, w, h), 7, ENCRE if genre == "vide" else None, 1.4)
    t.mot(txt, "g", taille, col or (ENCRE if genre == "vide" else (255, 250, 240)), x + w / 2, y + h / 2 + taille * .33, "c")
def lecture(t, x, y, w, h, col=(255, 250, 240)):
    """Le triangle de lecture, connu de tous."""
    t.poly(col, [(x - w / 2, y - h / 2), (x + w / 2, y), (x - w / 2, y + h / 2)])
def croix(t, x, y, r, col=ENCRE): t.trait(col, [(x - r, y - r), (x + r, y + r)], 2.4); t.trait(col, [(x - r, y + r), (x + r, y - r)], 2.4)
def barre(t, titre, sous, saison, semaine, vitesse, droite, fermer=False, note=""):
    """La barre du haut : ou l'on est ; le temps ; ce qu'on possede."""
    t.boite((20, 14, 8), (0, 60, W, 9), 1, a=30); t.poly(PAPIER, [(0, 0), (W, 0), (W, 64), (0, 64)]); t.trait(FILET, [(0, 64), (W, 64)], 1.4)
    t.mot(titre, "t", 38, ENCRE, 26, 45); x = 26 + larg(titre, "t", 38) + 18; t.mot(sous, "g", 21, ENCRE, x, 30 if note else 43)
    if note: t.mot(note, "n", 17, GRIS, x, 51)
    x = 424; t.mot(saison, "g", 21, ENCRE, x, 30); t.mot(semaine, "n", 17, GRIS, x, 51)
    x = 596; t.boite(ENCRE, (x, 11, 206, 42), 8); lecture(t, x + 22, 32, 15, 18); t.mot("Relancer le temps", "g", 19, (255, 250, 240), x + 40, 38)
    x = 818; t.mot("en pause", "g", 18, GRIS, x, 38); x += 84; t.mot("vitesse", "n", 18, GRIS, x, 38); x += 62
    for i in range(1, 6):
        on = i == vitesse; t.boite(ENCRE if on else BLANC, (x, 17, 28, 30), 6, None if on else (178, 166, 146), 1.2); t.mot(str(i), "g", 18, (255, 250, 240) if on else ENCRE, x + 14, 38, "c"); x += 33
    x = W - 24
    if fermer: t.boite(BLANC, (x - 116, 11, 116, 42), 8, ENCRE, 1.5); croix(t, x - 96, 32, 6); t.mot("Fermer", "g", 19, ENCRE, x - 80, 38); x -= 140
    for nb, nom in reversed(droite): t.mot(nom, "n", 18, GRIS, x, 42, "d"); x -= larg(nom, "n", 18) + 6; t.mot(nb, "g", 26, ENCRE, x, 42, "d"); x -= larg(nb, "g", 26) + 24
def etiquette(t, x, y, titre, nombre=None, note=None, col=ENCRE, ancre="c", suite=False, vers=None):
    """Le nom d'un lieu, son nombre, une note : (x, y) le milieu du haut. suite : on peut y entrer."""
    w1 = larg(titre, "g", 19) + (18 if suite else 0); w2 = (larg(nombre, "k", 21) if nombre else 0) + (larg(note, "n", 17) + (6 if nombre else 0) if note else 0); w = max(w1, w2) + 22; h = 30 if not (nombre or note) else 52
    x = x - (w / 2 if ancre == "c" else w if ancre == "d" else 0)
    if vers: t.poly(PAPIER, [(vers[0], vers[1]), (vers[0] - 9, y + (h if vers[1] > y else 0) + (-1 if vers[1] > y else 1)), (vers[0] + 9, y + (h if vers[1] > y else 0) + (-1 if vers[1] > y else 1))])
    carton(t, (x, y, w, h), 8); t.mot(titre, "g", 19, ENCRE, x + 11, y + 21)
    if suite: cx, cy = x + 11 + larg(titre, "g", 19) + 10, y + 15.5; t.trait(ENCRE, [(cx - 2.5, cy - 5), (cx + 2.5, cy), (cx - 2.5, cy + 5)], 2.2)
    X = x + 11
    if nombre: t.mot(nombre, "k", 21, col, X, y + 43); X += larg(nombre, "k", 21) + 6
    if note: t.mot(note, "n", 17, ENCRE, X, y + 42)
    return x, y, w, h
RUBRIQUES = (("savoir", "Savoirs"), ("peuples", "Voisins"), ("couronne", "Décisions"), ("combat", "Guerre"), ("commerce", "Échanges"), ("journal", "Journal"))
def rubriques(t, x=None, y=804, gauche=True):
    """Les autres pages du jeu : une icone avec son nom, toujours."""
    w = 0; pas = []
    for ic, n in RUBRIQUES: pas.append((w, ic, n)); w += 34 + larg(n, "g", 18) + 20
    x = x if x is not None else W - 22 - w; carton(t, (x, y, w, 44), 10)
    for i, (dx, ic, n) in enumerate(pas):
        t.icone(ic, 22, ENCRE, x + dx + 12, y + 11); t.mot(n, "g", 18, ENCRE, x + dx + 39, y + 28)
        if i: t.trait(FILET, [(x + dx, y + 9), (x + dx, y + 35)], 1.3)
    t.boite(ACCENT, (x - 178, y, 168, 44), 10); t.mot("Choisir un savoir", "g", 18, (255, 250, 240), x - 94, y + 28, "c"); return x, w
def pointilles(t, pts, e=4, col=ENCRE, pas=7):
    """Un trajet : des tirets reguliers."""
    c = courbe(pts, n=60); acc = 0; on = True; cour = [c[0]]
    for p, q in zip(c, c[1:]):
        acc += math.hypot(q[0] - p[0], q[1] - p[1])
        if on: cour.append(q)
        if acc > (pas * 1.5 if on else pas * 1.1):
            if on: t.trait((255, 252, 245), cour, e + 3.4); t.trait(col, cour, e)
            on = not on; acc = 0; cour = [q]
def curseur(t, x, y, s=1.0):
    """La fleche de la souris."""
    f = [(0, 0), (0, 21), (5, 16.4), (8.6, 24), (12.4, 22.2), (9, 15), (15.6, 14.6)]; P = [(x + a * s, y + b * s) for a, b in f]; t.poly((20, 14, 8), [(a + 2, b + 2) for a, b in P], a=70); t.poly((255, 255, 255), P, (20, 18, 16), 1.8)
