"""L'INTERFACE CLAIRE : des feuilles de papier fin posees sur le pays (on devine la carte dessous), de l'encre bleu nuit,
une seule couleur d'action (la braise). Le grave a sa couleur ET sa forme (un fanion rouge a pointe)."""
import math, pygame
from gens import mel, clair, fonce, Toile, Z, lettres, police as _police
ENCRE, ENCRE2, CREME, BRAISE, ROUGE, OCRE, VERT = (38, 46, 64), (84, 88, 102), (252, 247, 236), (184, 70, 28), (184, 46, 42), (142, 86, 8), (64, 112, 50)
# le bord de la feuille dit l'age : le lin (tribus), la terre (villages), le bronze
BORDS = {"Âge tribal": ((255, 255, 252), 5), "Néolithique": ((255, 255, 252), 5), "Âge du bronze": ((196, 132, 66), 7)}
BORD = [(255, 255, 252), 5]
def rrect(size, r, c):
    s = pygame.Surface((size[0] * 4, size[1] * 4), pygame.SRCALPHA); pygame.draw.rect(s, c, s.get_rect(), border_radius=int(r * 4)); return pygame.transform.smoothscale(s, size)
def forme(size, pts, c):
    s = pygame.Surface((size[0] * 4, size[1] * 4), pygame.SRCALPHA); pygame.draw.polygon(s, c, [(x * 4, y * 4) for x, y in pts]); return pygame.transform.smoothscale(s, size)
def pose(surf, rect, masque, teinte=CREME, voile=.90, ombre=70):
    """La feuille : la carte floue dessous, un voile creme, un bord clair, une ombre douce."""
    x, y, w, h = map(int, rect); b = 9; o = pygame.Surface((w + 4 * b, h + 4 * b), pygame.SRCALPHA); m = masque.copy(); m.fill((30, 38, 66, 0), special_flags=pygame.BLEND_RGBA_MIN); m.fill((30, 38, 66, 0), special_flags=pygame.BLEND_RGBA_MAX)
    n = masque.copy(); n.fill((0, 0, 0, 255), special_flags=pygame.BLEND_RGBA_MIN); n.fill((30, 38, 66, 0), special_flags=pygame.BLEND_RGBA_ADD); o.blit(n, (2 * b, 2 * b)); o = pygame.transform.smoothscale(pygame.transform.smoothscale(o, (o.get_width() // 6, o.get_height() // 6)), o.get_size()); o.set_alpha(ombre); surf.blit(o, (x - 2 * b, y - 2 * b + 4))
    r = pygame.Rect(x, y, w, h).clip(surf.get_rect()); f = pygame.Surface((w, h)); f.fill(teinte); f.blit(surf.subsurface(r), (r.x - x, r.y - y)); f = pygame.transform.smoothscale(pygame.transform.smoothscale(f, (max(1, w // 14), max(1, h // 14))), (w, h)); v = pygame.Surface((w, h)); v.fill(teinte); v.set_alpha(int(255 * voile)); f.blit(v, (0, 0))
    g = pygame.Surface((w, h), pygame.SRCALPHA); g.blit(f, (0, 0)); g.blit(masque, (0, 0), special_flags=pygame.BLEND_RGBA_MULT); surf.blit(g, (x, y))
def feuille(surf, rect, r=11, teinte=CREME, voile=.90, bord=True):
    x, y, w, h = map(int, rect); pose(surf, rect, rrect((w, h), r, (255, 255, 255, 255)), teinte, voile)
    if bord:
        s = pygame.Surface((w * 4, h * 4), pygame.SRCALPHA); pygame.draw.rect(s, (*BORD[0], 225), s.get_rect(), BORD[1], border_radius=r * 4); surf.blit(pygame.transform.smoothscale(s, (w, h)), (x, y))
class Ecran:
    def __init__(self, surf, theme): self.s, self.t = surf, theme
    def f(self, nom, taille): return _police(self.t, nom, taille)
    def large(self, nom, taille, s): return lettres(self.f(nom, taille), s, ENCRE).get_width()
    def txt(self, s, x, y, nom="sans-medium", taille=16, c=ENCRE, a="g"):
        i = lettres(self.f(nom, taille), s, c); w, h = i.get_size(); self.s.blit(i, (round(x - (w if a == "d" else w / 2 if a == "c" else 0)), round(y - h / 2))); return w
    def ico(self, k, cx, cy, n, c=ENCRE): self.s.blit(self.t.icon(k, n, c), (round(cx - n / 2), round(cy - n / 2)))
    def disque(self, x, y, r, c, bord=None):
        t = Toile(2 * r + 6, 2 * r + 6); t.rond(0, 0, r, c)
        if bord: t.rond(0, 0, r, bord); t.rond(0, 0, r - 1.4, c)
        t.poser(self.s, x, y)
    def jauge(self, x, y, w, h, q, c, fond=(218, 208, 188), marque=None):
        self.s.blit(rrect((w, h), h / 2, (*fond, 255)), (x, y)); k = max(h, int(w * min(1, q))); self.s.blit(rrect((k, h), h / 2, (*c, 255)), (x, y))
        if marque is not None: pygame.draw.rect(self.s, ENCRE, (int(x + w * marque) - 1, y - 3, 2, h + 6))
    def tendance(self, x, y, sens, c): self.s.blit(forme((10, 8), [(5, 0), (10, 8), (0, 8)] if sens > 0 else [(0, 0), (10, 0), (5, 8)], (*c, 255)), (round(x), round(y - 4)))
    # --- la roue de l'annee, et l'heure de l'age au milieu
    def roue(self, cx, cy, semaine, saison, heure, R=33):
        t = Toile(2 * R + 16, 2 * R + 16); t.rond(0, 1.5, R + 3, (40, 48, 80), 70); t.rond(0, 0, R + 2.5, CREME); cs = ((128, 188, 92), (240, 196, 72), (222, 118, 50), (150, 188, 230))
        for i in range(52):
            a0, a1 = math.tau * (i / 52 - .25), math.tau * ((i + 1.02) / 52 - .25); c = cs[i // 13]; c = c if i // 13 == (semaine - 1) // 13 else mel(c, CREME, .28); t.poly([(R * math.cos(a0), R * math.sin(a0)), (R * math.cos(a1), R * math.sin(a1)), ((R - 6) * math.cos(a1), (R - 6) * math.sin(a1)), ((R - 6) * math.cos(a0), (R - 6) * math.sin(a0))], c)
        r = R - 8; nuits = ((250, 214, 196), (200, 226, 236), (252, 196, 128)); ciel = nuits[0] if heure < .25 else nuits[1] if heure < .65 else nuits[2]; m = Toile(2 * R + 16, 2 * R + 16); m.rond(0, 0, r, ciel)
        a = math.pi * (1 - heure) ; sx, sy = r * .78 * math.cos(a) * -1, -r * .74 * math.sin(a) + r * .12; sx = r * .74 * (1 - 2 * heure); m.rond(sx, sy, 7.4, clair((255, 214, 110), .3), 120); m.rond(sx, sy, 5, (255, 236, 160) if heure < .65 else (255, 170, 84))
        sol = {"PRINTEMPS": ((150, 198, 104), (104, 164, 88)), "ETE": ((224, 206, 112), (150, 176, 92)), "AUTOMNE": ((230, 178, 92), (196, 120, 58)), "HIVER": ((246, 246, 244), (196, 212, 234))}[saison]; ar = {"PRINTEMPS": ((90, 158, 84), (166, 212, 112)), "ETE": ((64, 126, 80), (132, 178, 90)), "AUTOMNE": ((186, 82, 40), (240, 160, 70)), "HIVER": ((128, 134, 158), (250, 250, 248))}[saison]
        m.poly([(-30, 6), (-14, 1), (2, 5), (18, 0), (30, 4), (30, 30), (-30, 30)], sol[1]); m.poly([(-30, 12), (-8, 8), (12, 12), (30, 9), (30, 30), (-30, 30)], sol[0]); m.trait((6, 12), (6, 3), (92, 64, 58), 2.2); m.rond(6, -1, 7.4, ar[0]); m.rond(7.6, -2.6, 5, ar[1])
        k = Toile(2 * R + 16, 2 * R + 16); k.rond(0, 0, r, (255, 255, 255)); m.s.blit(k.s, (0, 0), special_flags=pygame.BLEND_RGBA_MIN); t.s.blit(m.s, (0, 0))
        a = math.tau * ((semaine - .5) / 52 - .25); u = (math.cos(a), math.sin(a)); n = (-u[1], u[0]); t.poly([(u[0] * (R - 9) , u[1] * (R - 9)), (u[0] * (R + 4) + n[0] * 4, u[1] * (R + 4) + n[1] * 4), (u[0] * (R + 4) - n[0] * 4, u[1] * (R + 4) - n[1] * 4)], ENCRE); t.poser(self.s, cx, cy)
    def haut(self, d):
        BORD[:] = BORDS[d["age"]]; s = self.s; w0 = max(self.large("sc-bold", 25, d["saison"]) + self.large("sans-bold", 15, d["age"]) + 26, 190); feuille(s, (36, 12, 62 + w0, 56), 14); self.roue(47, 41, d["semaine"], d["cle"], d["heure"])
        w = self.txt(d["saison"], 90, 29, "sc-bold", 25); self.txt(d["age"], 90 + w + 12, 31, "sans-bold", 15, BRAISE); self.txt(f"an {d['an']}  ·  semaine {d['semaine']}", 90, 53, "sans-medium", 16, ENCRE2)
        x = 612; feuille(s, (x, 12, 312, 46), 23); self.disque(x + 25, 35, 17, BRAISE); s.blit(forme((16, 18), [(2, 0), (16, 9), (2, 18)], (255, 250, 238, 255)), (x + 19, 26))
        for i in range(5):
            cx = x + 66 + i * 31; on = i + 1 == d["vitesse"]
            if on: self.disque(cx, 35, 13.5, ENCRE)
            self.txt(str(i + 1), cx, 35, "sans-bold", 17, CREME if on else ENCRE2, "c")
        self.txt("En pause", x + 218, 35, "sans-bold", 16, BRAISE)
        # ce que le peuple a : l'icone, le nombre, ou ca va
        res = d["res"]; cell = 92 if len(res) < 4 else 86; W = cell * len(res) + 16; x = 1524 - W; feuille(s, (x, 12, W, 56), 14)
        for i, (k, n, nom, sens) in enumerate(res):
            cx = x + 12 + i * cell; self.ico(k, cx + 13, 32, 25, mel(ENCRE, BRAISE, .25)); w = self.txt(n, cx + 31, 30, "sans-black", 20)
            if sens: self.tendance(cx + 34 + w, 30, sens, VERT if sens > 0 else ROUGE)
            self.txt(nom, cx + 31, 53, "sans-medium", 14, ENCRE2)
        X = x - 12
        if d.get("savoir"):
            nom, q = d["savoir"]; W = 178; feuille(s, (X - W, 12, W, 56), 14); self.ico("savoir", X - W + 24, 40, 28, (38, 118, 112)); self.txt(nom, X - W + 46, 31, "sans-bold", 16); self.jauge(X - W + 46, 48, W - 62, 7, q, (56, 146, 136))
        else:
            W = 186; pose(s, (X - W, 12, W, 46), rrect((W, 46), 14, (255, 255, 255, 255)), BRAISE, .94); self.ico("savoir", X - W + 24, 35, 26, (255, 246, 228)); self.txt("Choisir un savoir", X - W + 44, 35, "sans-bold", 16, (255, 248, 234))
    def rail(self, onglets, actif=None):
        h = 57; x, y = 1454, 96; feuille(self.s, (x, y, 70, h * len(onglets) + 8), 14)
        for i, (k, nom, etat) in enumerate(onglets):
            cy = y + 4 + h * i
            if i: pygame.draw.line(self.s, (222, 212, 192), (x + 17, cy), (x + 53, cy))
            c = BRAISE if etat else ENCRE; self.ico(k, x + 35, cy + 23, 26, c); self.txt(nom, x + 35, cy + 46, "sans-bold", 14, c, "c")
            if etat: self.disque(x + 54, cy + 11, 5, BRAISE, CREME)
    def alertes(self, l, y=88):
        for k, nom, reste, grave in l:
            w = self.large("sans-bold", 16, nom) + 54 + (self.large("sans-bold", 15, reste) + 16 if reste else 0); w = max(w, 216); h = 32
            if grave == 2:   # le grave : rouge, et une pointe qui montre la carte
                pose(self.s, (12, y, w + 16, h), forme((w + 16, h), [(0, 0), (w, 0), (w + 16, h / 2), (w, h), (0, h)], (255, 255, 255, 255)), ROUGE, .95); c, c2 = (255, 250, 240), (255, 226, 208)
            else: feuille(self.s, (12, y, w, h), 9); c, c2 = ENCRE, OCRE
            if grave == 1: self.s.blit(rrect((5, h - 10), 2, (*OCRE, 255)), (17, y + 5))
            self.ico(k, 37, y + h / 2, 21, c if grave == 2 else OCRE if grave else ENCRE2); self.txt(nom, 54, y + h / 2, "sans-bold", 16, c)
            if reste: self.txt(reste, 12 + w - 10, y + h / 2, "sans-bold", 15, c2, "d")
            y += h + 7
        return y
    def fiche(self, d, theme_carte=None):
        """La fiche de ce qui est choisi : un petit tableau, deux jauges, les ordres."""
        x, y, w, h = 12, d.get("y", 676), 404, d.get("h", 128); feuille(self.s, (x, y, w, h), 14); c = d["couleur"]; self.s.blit(rrect((6, 26), 3, (*c, 255)), (x + 14, y + 12)); n = self.txt(d["nom"], x + 28, y + 25, "sc-bold", 22); self.txt(d["gens"], x + 38 + n, y + 26, "sans-bold", 17, ENCRE2)
        j = d["jauges"]; k = (w - 28 - 16 * (len(j) - 1)) // len(j)
        for i, (nom, val, q, col, marque) in enumerate(j):
            X = x + 14 + i * (k + 16); self.txt(nom, X, y + 53, "sans-medium", 15, ENCRE2); self.txt(val, X + k, y + 53, "sans-black", 17, fonce(col, .25), "d"); self.jauge(X, y + 64, k, 8, q, col, marque=marque)
        o = d["ordres"]; p = (w - 24) / len(o)
        for i, (ic, on) in enumerate(o):
            cx = x + 12 + p * (i + .5); cy = y + h - 24
            if on: self.s.blit(rrect((32, 32), 9, (255, 255, 250, 235)), (cx - 16, cy - 16)); t = pygame.Surface((128, 128), pygame.SRCALPHA); pygame.draw.rect(t, (*mel(CREME, ENCRE, .30), 255), t.get_rect(), 5, border_radius=36); self.s.blit(pygame.transform.smoothscale(t, (32, 32)), (cx - 16, cy - 16))
            self.ico(ic, cx, cy, 21, ENCRE if on else mel(CREME, ENCRE, .30))
    def influence(self):
        feuille(self.s, (12, 814, 126, 38), 12); self.ico("zones", 34, 833, 21); self.txt("Influence", 52, 833, "sans-bold", 16)
def nom_peuple(surf, theme, s, x, y, c, taille=21, alpha=255, police="sc-bold", espace=True):
    """Le nom d'un peuple, comme sur une carte : encre a sa couleur, un halo clair."""
    f = _police(theme, police, taille); s = " ".join(s.upper()) if espace else s; e = lettres(f, s, c); w, h = e.get_size(); t = pygame.Surface((w + 24, h + 24), pygame.SRCALPHA); b = lettres(f, s, (255, 250, 234))
    for dx in range(-3, 4):
        for dy in range(-3, 4):
            if dx * dx + dy * dy <= 10: t.blit(b, (12 + dx, 12 + dy))
    k = pygame.transform.smoothscale(pygame.transform.smoothscale(t, (t.get_width() // 2, t.get_height() // 2)), t.get_size()); k.set_alpha(215); surf.blit(k, (round(x - w / 2 - 12), round(y - h / 2 - 12))); e = e.copy(); e.set_alpha(alpha); surf.blit(e, (round(x - w / 2), round(y - h / 2)))
