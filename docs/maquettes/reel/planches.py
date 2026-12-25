"""LA PLANCHE DES FIGURES (planche.jpg), dessinee par le code du jeu (src/kora/figures.py) : toutes, a
leur taille, sur quatre sols, puis deux fois plus grandes. usage : python planches.py
Les vues de la carte (pays_gens, foule, guerre...) : vues_du_jeu.py, par le vrai jeu."""
import math, os, sys
from pathlib import Path
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parents[2]))
import numpy as np, pygame
pygame.init(); pygame.display.set_mode((1536, 864))
from src.kora import figures as F, theme
from src.kora.theme import C
NOUS, VERT, BLEU, OCRE, VIOLET = (220, 70, 70), (60, 190, 190), (86, 122, 214), (224, 176, 64), (160, 96, 190)
def garder(s, nom): pygame.image.save(s, str(ICI / nom)); print(nom)
def image(a): return pygame.surfarray.make_surface(np.clip(a, 0, 255).astype(np.uint8).transpose(1, 0, 2))
def planche():
    """Toutes les figures, a leur taille et agrandies deux fois, sur quatre sols pris du terrain du croquis."""
    W, H = 1960, 2150; s = pygame.Surface((W, H)); rng = np.random.default_rng(4)
    def nappe(h, w, pas):
        q = pygame.surfarray.make_surface((rng.random((w // pas + 3, h // pas + 3, 1)) * 255).repeat(3, 2).astype(np.uint8)); return pygame.surfarray.array_red(pygame.transform.smoothscale(q, ((w // pas + 3) * pas, (h // pas + 3) * pas))).T[:h, :w].astype(np.float32) / 255 - .5
    def fond(x, y, w, h, genre, z=1):
        """Un sol sobre, a la couleur du terrain du croquis, eclaire du nord-ouest."""
        r = sum(nappe(h, w, p * z) * p * .055 for p in (3, 9, 26, 70)); t = nappe(h, w, 60 * z) + .6 * nappe(h, w, 17 * z)
        a, b = {"sable": ((196, 168, 114), (222, 196, 142)), "herbe": ((104, 124, 66), (136, 150, 86)), "foret sombre": ((38, 56, 34), (62, 84, 46)), "neige": ((222, 228, 236), (244, 246, 248))}[genre]
        if genre == "foret sombre":
            for _ in range(int(w * h / (26 * z * z))):
                cx, cy, q = rng.integers(0, w), rng.integers(0, h), rng.uniform(2.6, 5.2) * z; y0, y1, x0, x1 = max(0, int(cy - q)), min(h, int(cy + q) + 1), max(0, int(cx - q)), min(w, int(cx + q) + 1)
                yy, xx = np.mgrid[y0:y1, x0:x1]; r[y0:y1, x0:x1] = np.maximum(r[y0:y1, x0:x1], 1.1 + rng.random() + np.sqrt(np.maximum(0, q * q - (yy - cy) ** 2 - (xx - cx) ** 2)) / z * .8)
        gy, gx = np.gradient(r); lum = np.clip(1 + (gx + gy) * .30 * z ** .5, .45, 1.5); c = np.array(a) + (np.array(b) - np.array(a)) * np.clip(.5 + t, 0, 1)[..., None]
        s.blit(image(c * lum[..., None]), (x, y))
    U = F.Unite; ligne = [
        ("en marche, 31", U(0, 0, NOUS, gens=31, cap=0)), ("48", U(0, 0, NOUS, gens=48, cap=1)), ("90", U(0, 0, NOUS, gens=90, cap=4)), ("la bande du chef", U(0, 0, NOUS, gens=64, cap=7, chef=True)),
        ("campe, 30", U(0, 0, NOUS, gens=30)), ("50", U(0, 0, NOUS, gens=50)), ("90, le chef", U(0, 0, NOUS, gens=90, chef=True)), ("troupe", U(0, 0, NOUS, "armee", 40, cap=1)), ("troupe hostile", U(0, 0, VERT, "armee", 35, cap=3, mien=False, hostile=True)),
        ("campement", U(0, 0, NOUS, "campement")), ("cache", U(0, 0, NOUS, "cache"))]
    def V(n, c=NOUS, plan=0, **k): return U(0, 0, c, "village", n, plan=plan, mien=c == NOUS, **k)
    lieux = [("hameau", V(45)), ("village", V(116, plan=1)), ("village", V(116, OCRE, 2)), ("village", V(116, VIOLET, 3)), ("palissade", V(120, BLEU, 2, mur=1)), ("gros, double", V(210, plan=3, mur=2)), ("tres gros, fosse", V(340, VERT, 0, mur=3)),
             ("ville du bronze", V(420, OCRE, mur=1, ville=True)), ("on y met le feu", V(116, plan=2, feu=True)), ("souvenir", V(90, BLEU, 1, mur=1, voile=1.0))]
    sols = ("sable", "herbe", "foret sombre", "neige")
    petit = theme.font_file("sans-bold", 15); y = 0
    def ecrit(t, x, y):
        for d in ((-1, 0), (1, 0), (0, -1), (0, 1)): s.blit(petit.render(t, True, (20, 16, 12)), (x + d[0], y + d[1]))
        s.blit(petit.render(t, True, (250, 244, 230)), (x, y))
    for nom in sols:
        fond(0, y, W, 250, nom)
        x = 70
        for (t, u) in ligne:
            F.nouvelle_image(); u.neige = 4 * (nom == "neige"); u.x, u.y = x, y + 62; F.dessiner(s, u, 1.1, 9, 2.0)
            if u.cap is not None: a = u.cap * math.pi / 4; F.chevrons(s, u.x, u.pied(1), F.rayon(u.nom()), math.cos(a), math.sin(a) * F.APLAT, C.os)
            if u.genre not in ("campement", "cache"):
                img = F.etiquette(str(u.gens), u.couleur, u.mien, u.chef, "", False, u.hostile); w, h = F.taille_etiquette(img); F.poser_etiquette(s, img, x - w // 2, y + 102)
            x += 118
        x = 90
        for (t, u) in lieux:
            F.nouvelle_image(); u.neige = 4 * (nom == "neige"); u.x, u.y = x, y + 178; F.dessiner(s, u, 1.1, 9, 2.0); x += 142
        F.nouvelle_image(); F.signe(s, 1400, y + 26, "famine"); F.signe(s, 1430, y + 30, "disette"); F.signe(s, 1460, y + 30, "feu"); F.point(s, 1400, y + 70, 5, NOUS); F.point(s, 1425, y + 70, 5, NOUS, "village"); F.point(s, 1450, y + 70, 5, BLEU, "bande", False); F.point(s, 1475, y + 70, 5, VERT, "armee", False, True)
        F.dessiner(s, U(1560, y + 60, NOUS, gens=50, choisi=True), 1.1, 9, 2.0); F.dessiner(s, U(1680, y + 60, OCRE, gens=50, mien=False, hostile=True, cap=3), 1.1, 9, 2.0); F.dessiner(s, U(1800, y + 60, NOUS, gens=50, danger=3), 1.1, 9, 2.0)
        for i, (n, q) in enumerate((("Nera", U(0, 0, NOUS, gens=50, choisi=True)), ("Emaemae", U(0, 0, BLEU, gens=231, mien=False)), ("Anmae", U(0, 0, NOUS, gens=116, chef=True)), ("Tae", U(0, 0, VERT, gens=35, mien=False, hostile=True)))):
            F.poser_etiquette(s, F.etiquette(str(q.gens), q.couleur, q.mien, q.chef, n, q.choisi, q.hostile), 1500 + 118 * i, y + 180)
        ecrit(nom, 6, y + 4); y += 250
    # agrandies deux fois : la meme image cuite, a sa pleine taille
    x, y0, haut, rangs = 20, y + 10, 0, []
    for t, u in ligne + lieux[:8]:
        w, h = F.fiches()[u.nom()]["taille"]
        if x + w + 10 > W: rangs.append(haut + 24); x = 20; haut = 0
        x += w + 14; haut = max(haut, h)
    rangs.append(haut + 24); h0 = y
    for h, g in zip(rangs, ("sable", "herbe", "sable", "herbe")): fond(0, h0, W, h + (10 if h0 == y else 0), g, 3); h0 += h + (10 if h0 == y else 0)
    x, haut = 20, 0
    for t, u in ligne + lieux[:8]:
        nom = u.nom(); f = F.fiches()[nom]; w, h = f["taille"]; k = 1.0
        if x + w + 10 > W: x = 20; y0 += haut + 24; haut = 0
        F.nouvelle_image(); F.poser(s, nom, x + f["pied"][0], y0 + f["pied"][1], u.couleur, f["zoom"]); ecrit(t, x + 4, y0 + h - 4); x += w + 14; haut = max(haut, h)
    garder(s.subsurface((0, 0, W, min(H, h0))), "planche.jpg")
if __name__ == "__main__":
    planche()
