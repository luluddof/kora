"""LES GENS ET LES LIEUX DE LA CARTE, en figures (le style reel, 2026-12-22).

Sa demande : « un style plus realiste pour simuler un vrai monde ». Une bande
etait une bille, un village un carre : ce sont de petites scenes, vues de
trois quarts haut, eclairees du nord-ouest comme la carte. Elles sont cuites
une fois par un petit moteur 3D (tools/cuire_figures.py, qui les decrit) et
livrees dans data/figures : une image de base, et la lumiere que recoivent
les etoffes du peuple, que ce module multiplie par sa couleur.

Ici : la mise a la couleur et a la taille (sprite, gardee en memoire), ce que
chaque unite montre (figure_bande, figure_village : le plan d'un village est
le sien pour toujours, plan_de), l'eloignement (niveaux : la figure, puis une
figure plus simple, puis un point, en fondu ; noms_a : de pres, les noms), le
lisere au sol (lisere), la marche (chevrons ; quatre instants du pas, choisis
par la distance parcourue : render_gens._pas), les signes graves (signe), la
fumee (fumee), le nombre et le nom (etiquette), ce qu'une figure couvre
(emprise pour les plaques, touche pour la souris). render_gens.py les pose ;
les places sont celles de layout.band_screen_positions.

KORA_STYLE=ancien garde les jetons d'avant (actif).
"""

from __future__ import annotations

import json
import math
import os
import random
from collections import OrderedDict

import numpy as np
import pygame

from src.kora import rive, theme
from src.kora.theme import C

STYLE = os.environ.get("KORA_STYLE", "reel")
# La camera des figures : un cercle au sol est une ellipse, plus basse de tant.
APLAT = 0.67
# Le pied d'une figure est un peu sous le point de la bande : son milieu
# tombe dessus (les clics visent le point).
PIED = {"bande": 9, "village": 6}


def actif() -> bool:
    return STYLE != "ancien"


# Le recul de la camera a cette image (Renderer.draw le dit) : les lieux
# dessines un par un (render._draw_camp) prennent la meme echelle.
recul = 1.1
# La neige sur ces lieux (render.draw_sites la dit avant chacun ; 0 a NEIGES).
NEIGES = 4
neige = 0


# --- les images cuites -----------------------------------------------------------------------------
class _Garde(OrderedDict):
    """Une memoire bornee : la plus vieille image s'en va."""

    def __init__(self, most: int):
        super().__init__()
        self.most = most

    def tiens(self, key, faire):
        if key in self:
            self.move_to_end(key)
            return self[key]
        v = self[key] = faire()
        while len(self) > self.most:
            self.popitem(last=False)
        return v


# LE ZOOM NE FIGE PAS : a chaque cran, chaque figure est a refaire a sa
# nouvelle taille. Une image de l'ecran n'en refait que NEUVES ; les autres
# gardent leur voisine d'un ou deux crans (l'ecart ne se voit pas) et se
# refont aux images d'apres. DES GENS QUI APPARAISSENT TOUS ENSEMBLE (la
# camera saute ailleurs) : PREMIERES au plus par image ; les autres sont un
# point de couleur pendant quelques images (moins de 0,1 s). Un compte, pas un
# chronometre :
# le dessin reste le meme d'une machine a l'autre.
NEUVES = 3
PREMIERES = 5
_faites = 0


def nouvelle_image() -> None:
    """Au debut de chaque image (render_gens.pose) : le compte repart."""
    global _faites
    _faites = 0


def _proche(garde: _Garde, cles, faire):
    """L'image demandee (cles[0]), ou une voisine deja faite (un autre cran,
    un autre instant du pas) quand cette image de l'ecran en a assez refait ;
    None : rien encore, et le compte est plein."""
    global _faites
    if cles[0] not in garde:
        if _faites >= NEUVES:
            for c in cles[1:]:
                if c in garde:
                    return garde.tiens(c, faire)
            if _faites >= PREMIERES:
                return None
        _faites += 1
    return garde.tiens(cles[0], faire)


_FICHES: dict = {}
_CRUES = _Garde(400)
_SPRITES = _Garde(900)
_PETITS = _Garde(900)
_G = (np.arange(256) / 255.0) ** 2.2
_LIN = _G.astype(np.float32)
_COD = (np.clip(np.linspace(0, 1, 4096), 0, 1) ** (1 / 2.2) * 255 + 0.5).astype(np.uint8)


def oublier() -> None:
    for g in (_CRUES, _SPRITES, _PETITS):
        g.clear()


def _dossier():
    return theme.data_dir() / "figures"


def fiches() -> dict:
    if not _FICHES:
        _FICHES.update(json.loads((_dossier() / "index.json").read_text(encoding="utf-8")))
    return _FICHES


def _crue(nom: str) -> tuple:
    """(la base, alpha deja multiplie : une reduction ne borde pas les
    contours de noir ; la lumiere des etoffes, et ou la neige tient), a la
    taille de la cuisson."""

    def faire():
        s = pygame.image.load(str(_dossier() / f"{nom}.png"))
        w, h = s.get_width() // 2, s.get_height()
        return s.subsurface((0, 0, w, h)).premul_alpha(), s.subsurface((w, 0, w, h)).copy()

    return _CRUES.tiens(nom, faire)


def lire_tout() -> None:
    """Toutes les images cuites, d'avance (l'ecran de chargement)."""
    for nom in fiches():
        _crue(nom)


def teinture(couleur) -> tuple:
    """La couleur d'un peuple, telle qu'une etoffe teinte la porte : un peu
    moins vive que sur un ecran."""
    r, g, b = (float(c) for c in couleur[:3])
    y = 0.30 * r + 0.55 * g + 0.15 * b
    return tuple(max(0.0, min(255.0, (c + (y - c) * 0.14) * 0.97)) for c in (r, g, b))


def _pixels(s) -> np.ndarray:
    return np.frombuffer(pygame.image.tobytes(s, "RGBA"), np.uint8).reshape(s.get_height(), s.get_width(), 4)


def _droite(a: np.ndarray) -> pygame.Surface:
    """Un tableau premultiplie (flottants 0..255) en surface ordinaire."""
    al = np.clip(a[..., 3:], 0, 255)
    rgb = np.where(al > 0.5, a[..., :3] * 255.0 / np.maximum(al, 0.5), 0)
    out = np.concatenate([np.clip(rgb, 0, 255), al], -1).round().astype(np.uint8)
    s = pygame.image.frombuffer(out.tobytes(), (out.shape[1], out.shape[0]), "RGBA")
    return s.convert_alpha() if pygame.display.get_surface() else s.copy()


CRAN = 28


def sprite(nom: str, couleur, k: float = 1.0, voile: float = 0.0, neige: int = 0):
    """(l'image, son pied x, y) a l'echelle `k` de l'ecran, ou None (_proche) ;
    `voile` : un souvenir dans le brouillard, eteint d'autant ; `neige` (0 a
    NEIGES) : ce qu'il en est tombe sur les toits. Reduite d'abord, mise a la
    couleur du peuple ensuite (dix fois moins de pixels)."""
    cran = max(6, round(k * CRAN))
    couleur = tuple(int(c) for c in couleur[:3])

    def faire():
        f = fiches()[nom]
        base, lum = _crue(nom)
        r = cran / CRAN / f["zoom"]
        w, h = max(1, round(base.get_width() * r)), max(1, round(base.get_height() * r))
        if r < 1:
            base, lum = pygame.transform.smoothscale(base, (w, h)), pygame.transform.smoothscale(lum, (w, h))
        b, e = _pixels(base), _pixels(lum)
        a = np.maximum(b[..., 3:], 5) / np.float32(255.0)
        sol = np.minimum(b[..., :3] / a, 255.0).astype(np.uint8)
        t = np.array([_LIN[int(c)] * 2.0 for c in teinture(couleur)], np.float32)
        out = np.empty(b.shape, np.uint8)
        out[..., :3] = _COD[np.minimum((_LIN[sol] + _LIN[e[..., :3]] * t / a) * 4095.0, 4095.0).astype(np.int32)]
        out[..., 3] = b[..., 3]
        if neige:
            # Un manteau, dans la lumiere du toit qu'il couvre.
            m = e[..., 3:] * np.float32(0.86 * neige / NEIGES / 255.0)
            clair = out[..., :3].astype(np.float32) @ np.array([0.30, 0.55, 0.15], np.float32)
            blanc = np.clip(clair / 138.0, 0.46, 1.0)[..., None] * np.array([232, 238, 249], np.float32)
            out[..., :3] = (out[..., :3] * (1 - m) + blanc * m).astype(np.uint8)
        if voile:
            v = out.astype(np.float32)
            y = v[..., :3] @ np.array([0.30, 0.55, 0.15], np.float32)
            v[..., :3] = (v[..., :3] * (1 - 0.55 * voile) + y[..., None] * 0.55 * voile) * (1 - 0.26 * voile)
            v[..., 3] *= 1 - 0.22 * voile
            out = v.astype(np.uint8)
        s = pygame.image.frombuffer(out.tobytes(), (w, h), "RGBA")
        s = s.convert_alpha() if pygame.display.get_surface() else s.copy()
        return s, round(f["pied"][0] * w / f["taille"][0]), round(f["pied"][1] * h / f["taille"][1])

    cles = [(nom, couleur, c, voile, neige) for c in (cran, cran + 1, cran - 1, cran + 2, cran - 2, cran + 3, cran - 3)]
    if nom[0] in "mt":
        # Une marche : un autre instant du pas, plutot qu'un trou.
        cles += [(nom[:-1] + q, couleur, c, voile, neige) for q in PAS for c in (cran, cran + 1, cran - 1)]
    # La neige qui tombe ou qui fond : le degre d'avant, plutot qu'un point.
    cles += [(nom, couleur, cran, voile, n) for n in range(NEIGES + 1) if n != neige]
    return _proche(_SPRITES, cles, faire)


def poser(surf, nom: str, x: float, y: float, couleur, k: float = 1.0, alpha: int = 255, voile: float = 0.0, neige: int = 0) -> bool:
    """La figure, son pied en (x, y) ; False : pas encore prete."""
    vu = sprite(nom, couleur, k, voile, neige)
    if vu is None:
        return False
    img, ax, ay = vu
    if alpha < 255:
        img.set_alpha(alpha)
        surf.blit(img, (int(x) - ax, int(y) - ay))
        img.set_alpha(255)
    else:
        surf.blit(img, (int(x) - ax, int(y) - ay))
    return True


# --- l'eloignement ------------------------------------------------------------------------------------
def _pente(x: float, a: float, b: float) -> float:
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


# UN SEUL DESSIN A LA FOIS (2026-12-22, le testeur : "deux villages l'un sur
# l'autre, quatre ronds", au repos, entre deux tailles). Passe la borne, la
# figure change, en FONDU secondes, et plus rien ne reste de l'ancienne ; elle
# ne revient que MARGE plus loin (un zoom qui hesite ne clignote pas). Un
# village garde sa figure jusqu'au point : sa figure simple, un autre plan et
# plus large, l'ecrasait.
BORNES = {"bande": (1.225, rive.POINTS), "village": (rive.POINTS, rive.POINTS)}
MARGE = 0.012
FONDU = 0.16
_NIVEAUX: dict = {}


def niveaux(dist: float, village: bool = False) -> tuple:
    """Ce qui se dessine au recul `dist` : (la figure, la figure simple, le
    point), chacun (echelle, opacite 0..255)."""
    genre = "village" if village else "bande"
    now = pygame.time.get_ticks() / 1000.0
    ici, avant, quand, la = _NIVEAUX.get(genre, (-1, -1, -9.0, dist))
    pres, loin = BORNES[genre]
    veut = 0 if dist < pres else (1 if dist < loin else 2)
    if ici < 0 or abs(dist - la) > 0.15 or now < quand:
        # La premiere image, ou une vue tout autre : sans fondu.
        ici, avant, quand = veut, veut, now - 9.0
    elif veut != ici:
        borne = pres if 0 in (veut, ici) else loin
        if abs(dist - borne) > MARGE:
            ici, avant, quand = veut, ici, now
    _NIVEAUX[genre] = (ici, avant, quand, dist)
    u = _pente(now - quand, 0.0, FONDU)
    part = [0.0, 0.0, 0.0]
    part[avant] = 1.0 - u
    part[ici] = max(part[ici], u)
    a = [int(255 * p) for p in part]
    return (rive.echelle(dist), a[0]), (0.78 - 0.28 * _pente(dist, 1.17, 1.42), a[1]), (1.0, a[2])


# LES NOMS (l'auteur veut un ecran leger) : ceux des bandes partent d'abord,
# ceux des villages plus haut. Entre les deux bornes, rien ne change : un zoom
# qui hesite ne fait pas clignoter les noms.
NOMS = {"bande": (1.125, 1.145), "village": (1.24, 1.28)}


def noms_a(genre: str, dist: float, avant: bool) -> bool:
    """Les noms de ce genre se montrent-ils a ce recul ? (avant : ils se
    montraient.)"""
    pres, loin = NOMS[genre]
    return dist < (loin if avant else pres)


# --- quelle figure pour qui -----------------------------------------------------------------------------
# Les gens qu'il faut pour la figure d'une bande plus nombreuse, d'un village
# plus dense.
BANDES = (36, 56)
VILLAGES = (60, 140, 260)
VILLE_MIN = 160


def rang(n: int, seuils) -> int:
    return sum(n >= s for s in seuils)


_CAPS: dict = {}


def cap_de(cle, dx: float, dy: float) -> int:
    """Le cap d'une marche (0 : a droite, 2 : vers le bas), parmi huit ; il ne
    change que si la marche tourne pour de bon (un chemin en zigzag ne fait
    pas tourner les gens a chaque semaine)."""
    a = math.atan2(dy / APLAT, dx) / (math.pi / 4)
    vieux = _CAPS.get(cle)
    if vieux is not None and abs((a - vieux + 4) % 8 - 4) < 0.72:
        return vieux
    if len(_CAPS) > 4000:
        _CAPS.clear()
    _CAPS[cle] = int(round(a)) % 8
    return _CAPS[cle]


# Les quatre instants du pas, et les quatre plans d'un village (le dernier
# signe du nom d'une figure : tools/cuire_figures.py).
PAS = "abcd"
PLANS = "abcd"


def plan_de(site_id: int) -> int:
    """Le plan d'un village : le sien, pour toujours, meme quand il grandit
    (il garde ses maisons, il en a de nouvelles)."""
    return (int(site_id) * 2654435761 % 2**32 >> 13) % len(PLANS)


def figure_bande(n: int, cap=None, chef=False, simple=False, phase=0) -> str:
    t = 0 if simple else rang(n, BANDES)
    c = "chef" if chef else ""
    return f"camp{c}{t}" if cap is None else f"marche{c}{t}_{cap}{PAS[phase % 4]}"


def figure_troupe(cap=None, bronze=False, phase=0) -> str:
    return f"troupe{'bronze' if bronze else ''}_{1 if cap is None else cap}{PAS[phase % 4]}"


def figure_village(n: int, mur: int = 0, ville: bool = False, simple=False, plan=0) -> str:
    if ville and not simple:
        return f"ville_{min(1, mur)}"
    return f"village{0 if simple else rang(n, VILLAGES)}_{min(3, mur)}{PLANS[plan % 4]}"


# La demi-largeur du lisere au sol, a l'echelle 1 (pixels) ; celle d'un
# village est mesuree a la cuisson (sa fiche : "sol").
_RX = {"marche0": 19, "marche1": 24, "marche2": 30, "camp0": 25, "camp1": 30, "camp2": 36, "troupe": 25, "campement": 16, "cache": 11}


def rayon(nom: str, k: float = 1.0) -> int:
    """Le rayon du cercle au sol qui contient la figure."""
    sol = fiches()[nom].get("sol") if nom.startswith("vill") else None
    r = sol[2] + 2 if sol else _RX.get(nom.replace("chef", "").replace("bronze", "").split("_")[0], 24)
    return max(5, round(r * k))


def au_sol(nom: str, k: float = 1.0) -> tuple:
    """(la demi-largeur, la demi-profondeur) de ce que la figure couvre."""
    sol = fiches()[nom].get("sol") if nom.startswith("vill") else None
    if sol:
        return sol[0] * k, sol[1] * k
    r = rayon(nom, k)
    return r, r * APLAT


# --- les dessins fins (faits grands, reduits) --------------------------------------------------------------
Z = 6


def _fin(w: int, h: int, dessine, cle) -> pygame.Surface:
    """Un petit dessin net : fait Z fois plus grand, puis reduit."""

    def faire():
        g = pygame.Surface((w * Z, h * Z), pygame.SRCALPHA)
        dessine(g)
        a = _pixels(pygame.transform.smoothscale(g.premul_alpha(), (w, h))).astype(np.float32)
        # smoothscale tronque deux fois : 220 devient 218 (la couleur du
        # peuple est exacte, comme sur un jeton).
        return _droite(np.where(a > 0, np.minimum(a + 2, 255), 0))

    return _PETITS.tiens(cle, faire)


def _clair(c, t):
    return tuple(int(v + (255 - v) * t) for v in c[:3])


def _sombre(c, t):
    return tuple(int(v * t) for v in c[:3])


def lisere(surf, x: int, y: int, rx: int, couleur, mien=True, choisi=False, hostile=False, danger=0, alpha=255) -> None:
    """Le lisere au sol : un anneau couche dans l'herbe, a la couleur du
    peuple. Les votres : plein, borde de clair ; les autres : un trait fin.
    Hostile : rouge, et des dents ; choisi : un anneau de lumiere de plus ;
    danger (un clan qui se detache) : des tirets orange, puis rouges."""
    col = tuple(int(c) for c in couleur[:3])
    rx = int(rx)

    def faire():
        marge = 16
        w, h = 2 * (rx + marge), 2 * int(rx * APLAT + marge)
        X = (np.arange(w, dtype=np.float32) - (w - 1) / 2)[None, :]
        Y = (np.arange(h, dtype=np.float32) - (h - 1) / 2)[:, None] / APLAT
        rho = np.maximum(np.hypot(X, Y), 1e-3)
        # Un pixel de l'ecran, mesure le long du rayon du sol.
        pas = np.hypot(X / rho, Y / rho / APLAT)
        tour = np.arctan2(Y, X)
        out = np.zeros((h, w, 4), np.float32)

        def pose_(c, couvre, opacite=1.0):
            al = (couvre * opacite)[..., None]
            out[..., :3] = out[..., :3] * (1 - al) + np.array(c[:3], np.float32) * al
            out[..., 3:] = out[..., 3:] * (1 - al) + 255.0 * al

        def anneau(dehors, large, c, opacite=1.0, arcs=None):
            v = np.clip(np.minimum((dehors - rho) / pas + 0.5, 1) + np.minimum((rho - dehors + large) / pas - 0.5, 0), 0, 1)
            pose_(c, v if arcs is None else v * arcs, opacite)

        dedans = np.clip((rx - rho) / pas + 0.5, 0, 1)
        if choisi:
            pose_(C.braise, np.clip(1 - np.abs(rho - rx - 5.0) / 5.6, 0, 1), 0.42)
            pose_((255, 236, 190), dedans, 0.18)
        elif mien:
            pose_(col, dedans, 0.12)
        if hostile:
            anneau(rx + 1.4, 4.2, (20, 10, 8), 0.47)
            dent = np.abs((tour * 12 / (2 * math.pi)) % 1.0 - 0.5) * 2 * math.pi / 12 * rho
            demi = 3.3 * (1 - (rho - rx + 0.6) / 8.2)
            pose_((206, 42, 28), np.clip(demi - dent + 0.5, 0, 1) * (rho > rx - 0.6) * (demi > 0))
            anneau(rx + 0.6, 2.6, (206, 42, 28))
        else:
            anneau(rx + 1.0, 3.8 if mien else 3.2, (12, 10, 8), 0.31)
            anneau(rx, 1.9 if mien else 1.4, teinture(col))
        # Derriere les gens, l'anneau s'efface : il est au sol, pas sur l'ecran.
        out *= np.clip(0.80 + 0.45 * np.linspace(-1, 1, h, dtype=np.float32), 0.42, 1.0)[:, None, None]
        if choisi:
            anneau(rx + 6.0, 3.8, (20, 12, 6), 0.51)
            anneau(rx + 5.0, 2.0, (255, 240, 206))
        if danger:
            # Des tirets : la moitie de chaque douzieme de tour.
            u = np.abs((tour * 12 / (2 * math.pi)) % 1.0 - 0.25)
            u = np.minimum(u, 1 - u) * 2 * math.pi / 12 * rho
            demi = math.pi / 24 * rho
            anneau(rx + 5.4, 3.4, (20, 10, 8), 1.0, np.clip(demi + 0.9 - u + 0.5, 0, 1))
            anneau(rx + 4.8, 2.2, (236, 72, 52) if danger >= 3 else (242, 160, 61), 1.0, np.clip(demi - u + 0.5, 0, 1))
        return _droite(out)

    img = _proche(_PETITS, [("lisere", r, col, mien, choisi, hostile, danger) for r in (rx, rx + 1, rx - 1, rx + 2, rx - 2, rx + 3, rx - 3)], faire)
    if img is None:
        return
    img.set_alpha(alpha)
    surf.blit(img, (int(x) - img.get_width() // 2, int(y) - img.get_height() // 2))


def lueur(surf, x: int, y: int, rx: float, ry: float, couleur, alpha=255) -> None:
    """Le sol d'un village, a peine teinte de la couleur de son peuple, sans
    aucun bord : on voit a qui il est, il n'est pas pose sur un jeton."""
    col = tuple(int(c) for c in couleur[:3])
    rx, ry = int(rx * 1.35 / 4) * 4 + 8, int(ry * 1.45 / 4) * 4 + 8

    def faire():
        Y, X = np.mgrid[-ry:ry + 1, -rx:rx + 1].astype(np.float32)
        v = np.clip(1 - (X / rx) ** 2 - (Y / ry) ** 2, 0, 1)
        a = 74 * v ** 0.8
        q = np.concatenate([np.broadcast_to(np.array(teinture(col), np.float32), (*a.shape, 3)), a[..., None]], -1).round().astype(np.uint8)
        s = pygame.image.frombuffer(q.tobytes(), (q.shape[1], q.shape[0]), "RGBA")
        return s.convert_alpha() if pygame.display.get_surface() else s.copy()

    img = _proche(_PETITS, [("lueur", rx + 4 * i, ry + 4 * j, col) for i, j in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1))], faire)
    if img is None:
        return
    img.set_alpha(alpha)
    surf.blit(img, (int(x) - img.get_width() // 2, int(y) - img.get_height() // 2))


def chevrons(surf, x: int, y: int, rx: int, dx: float, dy: float, ton, e: float = 1.0) -> None:
    """Le signe de la marche : deux chevrons poses au sol, devant les gens."""
    n = math.hypot(dx, dy / APLAT)
    if n < 0.5:
        return
    pas = 48
    i = round(math.atan2(dy / APLAT, dx) / (2 * math.pi) * pas) % pas
    a = i * 2 * math.pi / pas
    c, s = math.cos(a), math.sin(a)
    ton = tuple(ton[:3])
    cote = 36
    # Le milieu des deux chevrons, devant le cercle au sol ; vers le haut de
    # l'ecran, plus loin : les gens, debout, les couvriraient.
    u0 = rx + 9 * e + max(0.0, -s) * rx * 0.85
    ox, oy = int(round(u0 * c)), int(round(u0 * s * APLAT))

    def dessine(g):
        m = cote * Z / 2

        def pt(u, v):
            return m + (u * c - v * s) * e * Z, m + (u * s + v * c) * e * APLAT * Z

        def tete(u, plus):
            q, L, l_ = 3.0 + 2 * plus, 6.6 + plus, 7.4 + plus
            return [pt(u + plus, 0), pt(u - L, l_), pt(u - L - q, l_), pt(u - q - plus * 0.4, 0), pt(u - L - q, -l_), pt(u - L, -l_)]

        for u in (0, 7):
            pygame.draw.polygon(g, (16, 12, 9, 215), tete(u, 1.5))
        for u in (0, 7):
            pygame.draw.polygon(g, ton, tete(u, 0))

    img = _fin(cote, cote, dessine, ("chevrons", i, ton, e))
    surf.blit(img, (int(x) + ox - cote // 2, int(y) + oy - cote // 2))


def _medaillon(g, r, fond, bord=C.nuit):
    m = g.get_width() / 2
    pygame.draw.circle(g, (0, 0, 0, 90), (m, m + 1.2 * Z), (r + 1.2) * Z)
    pygame.draw.circle(g, bord, (m, m), (r + 1.0) * Z)
    pygame.draw.circle(g, fond, (m, m), r * Z)
    pygame.draw.circle(g, _clair(fond, 0.35), (m, m), r * Z, int(0.8 * Z))


def signe(surf, x: int, y: int, genre: str) -> None:
    """Les signes graves, sur un petit medaillon : "famine" (rouge) et
    "disette" (ocre), un bol vide ; "feu", une flamme."""
    r = 9
    cote = 2 * r + 8

    def dessine(g):
        m = cote * Z / 2

        def p(*q):
            return [(m + a * Z, m + b * Z) for a, b in q]

        if genre == "feu":
            _medaillon(g, r, (150, 34, 22))
            pygame.draw.polygon(g, (255, 158, 48), p((0.3, -7), (2.2, -3.4), (4.6, -0.6), (4.9, 2.8), (2.6, 5.8), (-2.6, 5.8), (-4.9, 2.8), (-4.0, -0.8), (-2.2, 0.4), (-1.9, -3.4)))
            pygame.draw.polygon(g, (255, 236, 170), p((0.2, -1.4), (2.2, 2.0), (1.6, 5.0), (-1.6, 5.0), (-2.2, 2.4)))
            return
        _medaillon(g, r, (206, 48, 34) if genre == "famine" else (226, 158, 44))
        encre = (255, 246, 226) if genre == "famine" else (38, 24, 12)
        def ovale(x, y, a, b_):
            return p(*[(x + a * math.cos(q * math.pi / 16), y + b_ * math.sin(q * math.pi / 16)) for q in range(32)])

        flanc = [(6.4 * math.cos(q / 14 * math.pi), -1.8 + 7.2 * math.sin(q / 14 * math.pi)) for q in range(15)]
        pygame.draw.polygon(g, encre, p(*flanc))
        pygame.draw.polygon(g, encre, ovale(0, -1.8, 6.4, 2.9))
        pygame.draw.polygon(g, (96, 18, 12) if genre == "famine" else (206, 140, 40), ovale(0, -1.7, 5.0, 1.9))

    img = _fin(cote, cote, dessine, ("signe", genre))
    surf.blit(img, (int(x) - cote // 2, int(y) - cote // 2))


def point(surf, x: int, y: int, r: int, couleur, genre="bande", mien=True, hostile=False, alpha=255) -> None:
    """De tres loin : un point de couleur (un village : un carre ; une
    troupe : un losange). Les votres : borde de clair."""
    col = tuple(int(c) for c in couleur[:3])
    cote = 2 * r + 12

    def dessine(g):
        m = cote * Z / 2

        def f(e, c):
            q = (r + e) * Z
            if genre == "village":
                pygame.draw.rect(g, c, (m - q, m - q, 2 * q, 2 * q), border_radius=int(1.6 * Z))
            elif genre == "armee":
                pygame.draw.polygon(g, c, [(m, m - q * 1.3), (m + q * 1.3, m), (m, m + q * 1.3), (m - q * 1.3, m)])
            else:
                pygame.draw.circle(g, c, (m, m), q)

        f(2.4, (10, 8, 7, 120))
        if hostile:
            f(2.6, (214, 44, 30))
            f(1.0, (20, 10, 8))
        else:
            f(1.6, (246, 238, 220) if mien else (22, 18, 15))
        f(0.0, col)

    img = _fin(cote, cote, dessine, ("point", r, col, genre, mien, hostile))
    img.set_alpha(alpha)
    surf.blit(img, (int(x) - cote // 2, int(y) - cote // 2))


def _bouffee(r: int, ton, a: int) -> pygame.Surface:
    def faire():
        n = 2 * r + 3
        y, x = np.mgrid[0:n, 0:n] - (n - 1) / 2
        v = np.clip(1 - (x * x + y * y) / (r + 0.5) ** 2, 0, 1) ** 1.5 * a
        q = np.concatenate([np.broadcast_to(np.array(ton, np.float32), (n, n, 3)), v[..., None]], -1).round().astype(np.uint8)
        s = pygame.image.frombuffer(q.tobytes(), (n, n), "RGBA")
        return s.convert_alpha() if pygame.display.get_surface() else s.copy()

    return _PETITS.tiens(("bouffee", r, ton, a), faire)


def fumee(surf, x: float, y: float, t: float, k: float = 1.0, noire=False, graine=0) -> None:
    """Une fumee mince qui monte et derive vers la droite (le vent d'ouest) ;
    noire : celle d'un incendie, plus grosse."""
    n = 12 if noire else 13
    haut, gros = (46, 9.0) if noire else (34, 5.4)
    ton = (44, 38, 34) if noire else (214, 214, 212)
    for i in range(n):
        u = (i / n + t * 0.16 + graine * 0.37) % 1.0
        r = max(1, int(round((1.4 + gros * u) * k)))
        a = int((170 if noire else 165) * min(1.0, u * 5) * (1 - u) ** 1.1 / 6) * 6
        if a <= 0:
            continue
        px = x + k * (13 * u * u + 2.2 * math.sin(u * 7 + graine * 2.1 + t * 0.8) * u)
        s = _bouffee(r, ton, a)
        surf.blit(s, (int(px) - r - 1, int(y - haut * u * k) - r - 1))


# --- le nom et le nombre -----------------------------------------------------------------------------------
def _police(gras=True, taille=17):
    return theme.font_file("chiffres-gras" if gras else "chiffres", taille)


def _plaque(c) -> tuple:
    """(le fond, l'encre) d'un nombre pose sur la couleur d'un peuple : de
    l'encre noire sur une couleur claire, blanche sur une couleur sombre (un
    peu assombrie s'il le faut) ; la couleur reste celle du peuple."""
    c = [float(v) for v in c[:3]]

    def lum(q):
        return sum(k * (v / 255.0) ** 2.2 for k, v in zip((0.2126, 0.7152, 0.0722), q))

    if lum(c) > 0.30:
        return tuple(int(v) for v in c), (18, 13, 10)
    for _ in range(24):
        if 1.05 / (lum(c) + 0.05) >= 5.4:
            break
        c = [v * 0.95 for v in c]
    return tuple(int(v) for v in c), (255, 255, 255)


def etiquette(nombre: str, couleur, mien=True, chef=False, nom: str = "", choisi=False, hostile=False, ouvert: float = 1.0) -> pygame.Surface:
    """Le nombre (et le nom, s'il est donne) sur une petite plaque. Les votres :
    le nombre en blanc sur votre couleur ; les autres : sur une plaque sombre,
    un filet a leur couleur. Le chef du peuple : une couronne d'or. `ouvert`
    (0..1) : la part du nom deja depliee."""
    couleur = tuple(int(c) for c in couleur[:3])
    ouvert = round(max(0.0, min(1.0, ouvert)) * 6)
    if not ouvert:
        nom = ""
    if not nom:
        ouvert = 6

    def faire():
        gros, fin = _police(), _police(False)
        plein, encre = _plaque(couleur)
        t = gros.render(nombre, True, encre if mien else (250, 243, 228))
        n = fin.render(nom, True, (250, 243, 228)) if nom else None
        h = 20
        wc = 17 if chef else 0
        wn = round((n.get_width() + 12) * ouvert / 6) if n else 0
        wt = t.get_width() + 10 + wc
        w = wn + wt + (0 if mien else 3)
        g = pygame.Surface(((w + 8) * 4, (h + 8) * 4), pygame.SRCALPHA)

        def rect(x, y, ww, hh, c, r=3.5, coins=None):
            pygame.draw.rect(g, c, (int((x + 4) * 4), int((y + 3) * 4), int(ww * 4), int(hh * 4)), border_radius=int(r * 4), **(coins or {}))

        for i in range(4):
            rect(-0.6 * i, 1.2 - 0.6 * i, w + 1.2 * i, h + 1.2 * i, (0, 0, 0, 26), 3.5 + i)
        if choisi:
            rect(-2, -2, w + 4, h + 4, (255, 236, 196), 5.0)
        elif hostile:
            rect(-1.6, -1.6, w + 3.2, h + 3.2, (214, 44, 30), 4.6)
        fond = (24, 21, 19)
        rect(0, 0, w, h, (*fond, 255) if choisi or hostile else (*fond, 226))
        if mien:
            rect(wn, 0, wt, h, plein, 3.5, dict(border_top_left_radius=4 if wn else 14, border_bottom_left_radius=4 if wn else 14))
        else:
            rect(0, 0, 5, h, couleur, 3.5, dict(border_top_right_radius=0, border_bottom_right_radius=0))
        s = pygame.transform.smoothscale(g, (w + 8, h + 8))
        x = 4 + (0 if mien else 4)
        if n:
            n.set_alpha(int(255 * max(0, 2 * ouvert - 6) / 6))
            # Le nom et le nombre sur la meme ligne de pied.
            s.blit(n, (x + 6, 3 + (h - t.get_height()) // 2 + gros.get_ascent() - fin.get_ascent()), (0, 0, max(0, wn - 8), n.get_height()))
            x += wn
        if chef:
            s.blit(couronne(), (x + 3, 3 + 3))
            x += wc
        s.blit(t, (x + 5, 3 + (h - t.get_height()) // 2))
        return s.convert_alpha() if pygame.display.get_surface() else s

    return _PETITS.tiens(("etiquette", nombre, couleur, mien, chef, nom, choisi, hostile, ouvert), faire)


# Le bord flou de la plaque (son ombre), autour de son rectangle.
BORD = (4, 3, 4, 5)


def taille_etiquette(img) -> tuple:
    return img.get_width() - 8, img.get_height() - 8


def poser_etiquette(surf, img, x: int, y: int) -> None:
    """(x, y) : le coin haut gauche de la plaque, sans son ombre."""
    surf.blit(img, (int(x) - BORD[0], int(y) - BORD[1]))


def couronne() -> pygame.Surface:
    w, h = 15, 13

    def dessine(g):
        q = [(1.2, 11), (0.6, 3.4), (4.2, 6.6), (7.5, 1.2), (10.8, 6.6), (14.4, 3.4), (13.8, 11)]
        pygame.draw.polygon(g, (60, 34, 8), [((x - 7.5) * 1.10 * Z + 7.5 * Z, (y - 6.4) * 1.16 * Z + 6.6 * Z) for x, y in q])
        pygame.draw.polygon(g, (250, 204, 92), [(x * Z, y * Z) for x, y in q])
        pygame.draw.rect(g, (206, 146, 40), (1.6 * Z, 9.2 * Z, 11.8 * Z, 1.6 * Z))

    return _fin(w, h, dessine, ("couronne",))


# --- une unite entiere ----------------------------------------------------------------------------------------
class Unite:
    """Ce qu'il faut savoir d'une unite pour la dessiner (Renderer.draw)."""

    __slots__ = ("x", "y", "couleur", "genre", "gens", "cap", "chef", "mien", "choisi", "hostile", "danger", "mur", "ville", "bronze", "feu", "graine", "voile", "phase", "plan", "titre", "neige")

    def __init__(self, x, y, couleur, genre="bande", gens=40, cap=None, chef=False, mien=True, choisi=False, hostile=False, danger=0, mur=0, ville=False, bronze=False, feu=False, graine=0, voile=0.0, phase=0, plan=0, titre="", neige=0):
        self.x, self.y, self.couleur, self.genre, self.gens = x, y, couleur, genre, gens
        self.cap, self.chef, self.mien, self.choisi, self.hostile, self.danger = cap, chef, mien, choisi, hostile, danger
        self.mur, self.ville, self.bronze, self.feu, self.graine, self.voile = mur, ville, bronze, feu, graine, voile
        # L'instant du pas, le plan du village, le nom ecrit de pres, la neige
        # sur les toits.
        self.phase, self.plan, self.titre, self.neige = phase, plan, titre, neige

    def nom(self, simple=False) -> str:
        if self.genre == "village":
            return figure_village(self.gens, self.mur, self.ville, simple, self.plan)
        if self.genre == "armee":
            return figure_troupe(self.cap, self.bronze, self.phase)
        if self.genre in ("campement", "cache"):
            return self.genre
        return figure_bande(self.gens, self.cap, self.chef, simple, self.phase)

    def pied(self, k: float) -> int:
        return int(self.y + PIED.get("village" if self.genre == "village" else "bande", 6) * k)


def _corps(u: Unite, dist: float):
    """(le nom de la figure montree a ce recul, son echelle), ou None : un
    point."""
    (kp, ap), (ks, as_), _pt = niveaux(dist, u.genre == "village")
    if ap < 128 and as_ < 128:
        return None
    return (u.nom(False), kp) if ap >= 128 else (u.nom(True), ks)


def _hauteur(u: Unite, rx: float, k: float) -> float:
    """Ce qui depasse du sol, au-dessus du bord haut de son ellipse."""
    if u.genre == "village":
        return 9 * k
    return {"armee": 1.03, "bande": 0.78 if u.cap is not None else 0.48}.get(u.genre, 0.35) * rx


def emprise(u: Unite, dist: float, r: int) -> tuple:
    """Le rectangle de l'unite a l'ecran (son anneau compris, sans son ombre) :
    les etiquettes l'evitent."""
    corps = _corps(u, dist)
    if corps is None:
        return (int(u.x - r - 3), int(u.y - r - 3), 2 * r + 6, 2 * r + 6)
    nom, k = corps
    rx, ry = au_sol(nom, k)
    if u.genre == "village" and (u.choisi or u.hostile):
        rx = rayon(nom, k)
        ry = rx * APLAT
    y, haut = u.pied(k), ry + _hauteur(u, rx, k)
    return (int(u.x - rx - 1), int(y - haut), int(2 * rx + 2), int(haut + ry + 2))


def touche(u: Unite, dist: float, mx: float, my: float) -> bool:
    """La souris est-elle sur la figure ? Son ellipse au sol, montee jusqu'au
    haut de son corps (les tentes, les gens, les toits ; ni l'ombre, ni
    l'etendard). De loin (un point) : jamais, le rayon habituel suffit."""
    corps = _corps(u, dist)
    if corps is None:
        return False
    nom, k = corps
    rx, ry = au_sol(nom, k)
    dy = my - u.pied(k)
    if dy < 0:
        dy = min(0.0, dy + _hauteur(u, rx, k))
    return ((mx - u.x) / rx) ** 2 + (dy / ry) ** 2 <= 1.0


def dessiner(surf, u: Unite, dist: float, r: int, t: float = 0.0) -> None:
    """L'anneau au sol, la figure (ou le point, de loin), sa fumee, son feu."""
    plein, simple, loin = niveaux(dist, u.genre == "village")
    for (k, a), s in ((simple, True), (plein, False)):
        if a <= 0:
            continue
        nom = u.nom(s)
        y = u.pied(k)
        if u.genre == "village" and not (u.voile or u.choisi or u.hostile or u.danger):
            lueur(surf, u.x, y, *au_sol(nom, k), u.couleur, a if not u.neige else a * (NEIGES + 1 - u.neige) // (2 * NEIGES + 2))
        elif u.genre not in ("campement", "cache") and not u.voile:
            lisere(surf, u.x, y, rayon(nom, k), u.couleur, u.mien, u.choisi, u.hostile, u.danger, a)
        if not poser(surf, nom, u.x, y, u.couleur, k, a, u.voile, u.neige):
            point(surf, u.x, u.y, max(4, r - 1), u.couleur, u.genre, u.mien, u.hostile, a)
            continue
        foyer = fiches()[nom].get("feu")
        if foyer and a > 128 and not u.voile:
            if u.feu:
                for i, (fx, fy) in enumerate(((-0.52, -0.22), (0.44, -0.40), (0.08, 0.30))):
                    qx, qy = au_sol(nom, k)
                    flammes(surf, u.x + fx * qx, y + fy * qy - 5 * k, t, k, i)
                    fumee(surf, u.x + fx * qx, y + fy * qy - 11 * k, t, k, True, u.graine + i)
            else:
                fumee(surf, u.x + foyer[0] * k, y + foyer[1] * k, t, k, False, u.graine)
    k, a = loin
    if a > 0:
        point(surf, u.x, u.y, max(4, r - 1), u.couleur, u.genre, u.mien, u.hostile, a)


def flammes(surf, x: float, y: float, t: float, k: float = 1.0, graine=0) -> None:
    """Un toit qui brule : des langues de feu qui dansent."""
    i = int(t * 7 + graine * 1.7) % 4
    w = max(8, int(10 * k) * 2)
    h = w * 6 // 5

    def dessine(g):
        rng = random.Random(100 + i + 10 * graine)
        W, H = w * Z, h * Z
        for ton, e in (((196, 48, 16, 220), 1.0), ((248, 130, 30, 235), 0.72), ((255, 226, 130, 245), 0.42)):
            pts = [(W * (0.5 - 0.40 * e), H * 0.92)]
            n = 5
            for j in range(n):
                cx = W * (0.5 + 0.40 * e * (2 * (j + 0.5) / n - 1))
                top = H * (0.92 - e * (0.50 + 0.38 * rng.random()) * (1 - abs(2 * (j + 0.5) / n - 1) ** 2 * 0.6))
                pts += [(cx + W * 0.03 * (rng.random() - 0.3), top), (cx + W * 0.40 * e / n, H * (0.92 - e * 0.26))]
            # Le pied des flammes est rond : elles sortent du chaume.
            pts += [(W * (0.5 + 0.40 * e * math.cos(j * math.pi / 8)), H * (0.92 + 0.07 * e * math.sin(j * math.pi / 8))) for j in range(9)]
            q = pygame.Surface(g.get_size(), pygame.SRCALPHA)
            pygame.draw.polygon(q, ton, pts)
            g.blit(q, (0, 0))

    img = _fin(w, h, dessine, ("flammes", w, h, i, graine))
    surf.blit(img, (int(x) - w // 2, int(y) - int(h * 0.92)))
