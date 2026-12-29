"""La charte graphique « Feu et ocre » (docs/charte-graphique.txt), en code.

Tous les ecrans dessinent avec ces outils : couleurs (C), polices
embarquees (font), icones teintees (icon, medallion), fenetres en pierre
taillee (panel), boutons a trois rangs (button), barres (bar), pointilles
(dotted), titres soulignes au charbon (title), infobulles (tooltip).
Les surfaces sont gardees en cache (le jeu redessine 60 fois par seconde) :
les textes rendus (Police, _TEXTS : une surface PARTAGEE, a poser, jamais a
changer), les fonds des boutons et les lueurs (_BUTTONS), les panneaux et
cartes (_PANELS, _CACHE), les icones (_ICONS) ; toutes bornees. Ce qui coute
a la premiere fois (grains, lettres des polices, grandes surfaces des
ecrans : PREPARERS) se fait d'avance, par morceaux, pendant l'ecran titre
(prepare_step, appele par render_menu) (2026-12-02 : une image au repos
coutait 9 ms d'interface, 2,7 apres ; la premiere ouverture des Savoirs
100 ms).
"""

from __future__ import annotations

import math
import random
import sys
import time
from pathlib import Path

import pygame
from src.kora import lexique, theme


class C:
    """Les couleurs de la charte (section 2)."""

    nuit = (14, 11, 9)
    charbon = (23, 18, 14)
    cuir = (36, 27, 21)
    cuir_clair = (51, 39, 30)
    bois = (74, 55, 39)
    bois_clair = (104, 79, 56)
    pierre = (52, 46, 41)
    pierre_clair = (78, 70, 62)
    os = (239, 228, 204)
    lin = (205, 187, 156)
    # Le gris des textes secondaires et le rouge des alertes : eclaircis le
    # 2026-11-19 (au moins 4,5 de contraste sur tous les fonds, la pierre
    # comprise ; avant : 3,2 sur la pierre).
    cendre = (160, 147, 131)
    # Les boutons eteints : plus sombres que tout texte (on voit qu'ils dorment).
    eteint = (104, 94, 83)
    ocre = (200, 102, 47)
    ocre_sombre = (128, 62, 28)
    braise = (242, 160, 61)
    ocre_jaune = (217, 164, 65)
    terre_cuite = (185, 88, 58)
    bon = (157, 191, 110)
    mauvais = (232, 108, 84)
    alerte = (232, 150, 58)
    savoir = (95, 176, 166)
    froid = (143, 180, 214)


# --- les lettres ------------------------------------------------------------------

FONT_FILES = {
    "sc": "AlegreyaSC-Regular.ttf",
    "sc-medium": "AlegreyaSC-Medium.ttf",
    "sc-bold": "AlegreyaSC-Bold.ttf",
    "sc-black": "AlegreyaSC-ExtraBold.ttf",
    "sans": "AlegreyaSans-Regular.ttf",
    "sans-medium": "AlegreyaSans-Medium.ttf",
    "sans-bold": "AlegreyaSans-Bold.ttf",
    "sans-black": "AlegreyaSans-ExtraBold.ttf",
    "sans-italic": "AlegreyaSans-Italic.ttf",
    "sans-medium-italic": "AlegreyaSans-MediumItalic.ttf",
    # Les memes lettres, avec leurs chiffres DROITS (tous de la hauteur d'une
    # capitale) : les nombres de la carte (figures.etiquette).
    "chiffres": "KoraChiffres-Bold.ttf",
    "chiffres-gras": "KoraChiffres-ExtraBold.ttf",
}
# role -> (police, taille) : l'echelle de la charte (section 3).
ROLES = {
    "logo": ("sc-black", 96),
    "titre": ("sc-bold", 32),
    "h1": ("sc-bold", 26),
    "h2": ("sc-medium", 21),
    "h3": ("sans-bold", 18),
    "texte": ("sans", 18),
    "texte_gras": ("sans-bold", 18),
    "petit": ("sans", 16),
    "petit_gras": ("sans-bold", 16),
    # L information en petit : 15 pixels (2026-11-19 ; 14 avant, dur a lire).
    "mini": ("sans", 15),
    "mini_gras": ("sans-bold", 15),
    "recit": ("sans-italic", 18),
    "recit_petit": ("sans-italic", 15),
    "bouton": ("sans-medium", 16),
    "bouton_petit": ("sans-medium", 15),
    "chiffre": ("sans-bold", 19),
    "chiffre_grand": ("sans-black", 26),
    "etiquette": ("sc-medium", 14),
    # Le nom sous une pastille du rail : tous tiennent en entier ("Commerce").
    "onglet": ("sans-bold", 13),
}
_FONTS: dict = {}

# LA MEMOIRE DES TEXTES (2026-12-02 : 66 textes, toujours les memes, etaient
# recomposes lettre par lettre a chaque image, 4,4 ms sur 12). Une police du
# jeu (Police) garde ce qu'elle a deja ecrit : (police, texte, lissage,
# couleur, fond, largeur de coupe) -> la surface. Bornee par sa TAILLE (les
# pixels gardes) : au-dela, les plus anciennes s'en vont.
# UNE SURFACE DE TEXTE EST PARTAGEE : on la pose (blit), on ne la change
# jamais (ni set_alpha, ni fill, ni blit dessus, ni convert). Qui veut la
# changer en fait une copie (.copy()). tests/test_vitesse_interface.py le
# verifie sur tous les ecrans (TEXT_CHECK : l'empreinte de chaque surface).
_TEXTS: dict = {}
TEXT_PIXELS = 6_000_000
_text_area = [0]
TEXT_CHECK = False
_TEXT_SUMS: dict = {}
_font_tokens = [0]

# LES LETTRES QUI SE COLLENT (2026-12-09, sixieme tour, le testeur : dans
# l'arbre, « Le clan » se lisait « Le dan », a tous les zooms). La police
# grasse (Alegreya Sans Bold) colle le « c » au « l » a presque toutes les
# tailles (9 a 11, 13, 14, 16, 18, 19, 21, 22 pixels : mesure de l'encre,
# alpha >= 128, a un pixel pres) ; pygame n'a pas de reglage de l'espace
# entre les lettres. Une paire de cette liste, qui se lirait comme une autre
# lettre une fois collee (cl : d ; rn : m ; vv : w), recoit un pixel entre
# ses deux lettres, dans les polices ou elle se colle (_glued, mesure une
# fois par police) ; render et size le comptent tous les deux.
CONFUSABLE = ("cl", "rn", "vv")
_GLUED: dict = {}
_DILATE = None


def _glued(font, pair: str) -> bool:
    """Les deux lettres de `pair`, posees a leur place dans la paire, se
    touchent-elles (l'encre, a un pixel pres, en diagonale comprise) ?"""
    global _DILATE
    key = (font.token, pair)
    hit = _GLUED.get(key)
    if hit is None:
        if _DILATE is None:
            _DILATE = pygame.mask.Mask((3, 3), fill=True)
        a, b = pair
        white = (255, 255, 255)
        ma = pygame.mask.from_surface(pygame.font.Font.render(font, a, True, white), 128).convolve(_DILATE)
        mb = pygame.mask.from_surface(pygame.font.Font.render(font, b, True, white), 128)
        off = pygame.font.Font.size(font, pair)[0] - pygame.font.Font.size(font, b)[0]
        hit = ma.overlap(mb, (off + 1, 1)) is not None
        _GLUED[key] = hit
    return hit


def _cuts(font, text: str) -> list:
    """Ou un texte recoit un pixel : entre les deux lettres de chaque paire
    collee de CONFUSABLE (les index des secondes lettres)."""
    cuts = []
    for pair in CONFUSABLE:
        i = text.find(pair)
        while i >= 0:
            if not _glued(font, pair):
                break
            cuts.append(i + 1)
            i = text.find(pair, i + 1)
    return sorted(cuts)


def _surface_sum(surf) -> tuple:
    """L'empreinte d'une surface : ses pixels, sa transparence, sa cle."""
    return (hash(pygame.image.tobytes(surf, "RGBA")), surf.get_alpha(), surf.get_colorkey(), surf.get_size())


def _color_key(color):
    return color if type(color) is tuple or color is None or isinstance(color, str) else tuple(color)


class Police(pygame.font.Font):
    """Une police du jeu : la meme que pygame, qui garde ses textes rendus
    (render) et leurs mesures (size). Rend la MEME surface pour le meme
    texte : la poser, jamais la changer (voir _TEXTS)."""

    def __init__(self, *args) -> None:
        super().__init__(*args)
        _font_tokens[0] += 1
        self.token = _font_tokens[0]
        self.sizes: dict = {}
        # Sa taille en pixels (font_file ; 0 : inconnue).
        self.px = int(args[1]) if len(args) > 1 and isinstance(args[1], (int, float)) else 0

    def _spaced(self, text) -> list:
        """Les morceaux du texte, coupe entre les lettres qui se colleraient
        (_cuts) ; [] : d'un seul tenant."""
        if not isinstance(text, str) or not any(pair in text for pair in CONFUSABLE):
            return []
        cuts = _cuts(self, text)
        if not cuts:
            return []
        edges = [0] + cuts + [len(text)]
        return [text[a:b] for a, b in zip(edges, edges[1:])]

    def render(self, text, antialias, color, bgcolor=None, wraplength=0):
        key = (self.token, text, antialias, _color_key(color), _color_key(bgcolor), wraplength)
        hit = _TEXTS.get(key)
        if hit is not None:
            return hit
        pieces = self._spaced(text) if antialias and not wraplength else []
        if pieces:
            # Un pixel entre les lettres qui se colleraient (CONFUSABLE).
            parts = [super(Police, self).render(p, True, color, bgcolor) for p in pieces]
            surf = pygame.Surface((sum(p.get_width() for p in parts) + len(parts) - 1, max(p.get_height() for p in parts)), 0 if bgcolor is not None else pygame.SRCALPHA)
            if bgcolor is not None:
                surf.fill(bgcolor)
            x = 0
            for part in parts:
                surf.blit(part, (x, 0), special_flags=0 if bgcolor is not None else pygame.BLEND_RGBA_MAX)
                x += part.get_width() + 1
        else:
            surf = super().render(text, antialias, color, bgcolor, wraplength)
        w, h = surf.get_size()
        _text_area[0] += w * h
        if _text_area[0] > TEXT_PIXELS:
            _forget_texts()
        _TEXTS[key] = surf
        if TEXT_CHECK:
            _TEXT_SUMS[key] = _surface_sum(surf)
        return surf

    def size(self, text):
        hit = self.sizes.get(text)
        if hit is None:
            pieces = self._spaced(text)
            if pieces:
                hit = (sum(super(Police, self).size(p)[0] for p in pieces) + len(pieces) - 1, super().size(text)[1])
            else:
                hit = super().size(text)
            if len(self.sizes) > 4000:
                self.sizes.clear()
            self.sizes[text] = hit
        return hit


def monte(f, s: str) -> int:
    """UNE CAPITALE ACCENTUEE (« Étrangers adoptés ») depasse le haut de la police : tout le texte descend d'autant. Le poser de ce nombre de
    pixels plus haut le garde sur sa ligne (2026-12-29 : le trait d'un lien lui mangeait le bas)."""
    if not any(c in "ÀÂÄÇÉÈÊËÎÏÔÖÙÛÜ" for c in s):
        return 0
    return max(0, max(m[3] for m in f.metrics(s) if m) - f.get_ascent())


def _forget_texts() -> None:
    """Les plus anciens textes s'en vont, jusqu'aux deux tiers de la borne."""
    for key in list(_TEXTS):
        if _text_area[0] <= TEXT_PIXELS * 2 // 3:
            break
        w, h = _TEXTS.pop(key).get_size()
        _TEXT_SUMS.pop(key, None)
        _text_area[0] -= w * h


def changed_texts() -> list:
    """Les textes gardes qu'un appelant a changes depuis leur rendu (TEXT_CHECK)."""
    return [key for key, surf in _TEXTS.items() if key in _TEXT_SUMS and _surface_sum(surf) != _TEXT_SUMS[key]]


_DATA_DIR: list = []


def data_dir() -> Path:
    """data/ a cote du code, ou dans l'exe (PyInstaller). Cherche une fois
    (2026-12-02 : chaque police ou icone neuve refaisait le chemin, 0,4 ms)."""
    if _DATA_DIR:
        return _DATA_DIR[0]
    if getattr(sys, "frozen", False):
        base = Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
        if (base / "data").exists():
            found = base / "data"
        else:
            found = Path(sys.executable).resolve().parent / "_internal" / "data"
    else:
        found = Path(__file__).resolve().parents[2] / "data"
    _DATA_DIR.append(found)
    return found


def font_file(name: str, size: int):
    key = (name, size)
    hit = _FONTS.get(key)
    if hit is not None:
        return hit
    path = data_dir() / "fonts" / FONT_FILES.get(name, "AlegreyaSans-Regular.ttf")
    try:
        f = Police(str(path), size)
    except (OSError, FileNotFoundError, pygame.error):
        f = pygame.font.SysFont("georgia", size, bold="bold" in name or "black" in name, italic="italic" in name)
    _FONTS[key] = f
    return f


def font(role: str):
    name, size = ROLES.get(role, ROLES["texte"])
    return font_file(name, size)


def reset() -> None:
    """Apres un pygame.quit (les tests) : les polices et surfaces sont a refaire."""
    _FONTS.clear()
    _ICONS.clear()
    _PANELS.clear()
    _GRAIN.clear()
    _FIT.clear()
    _TEXTS.clear()
    _TEXT_SUMS.clear()
    _text_area[0] = 0
    _BUTTONS.clear()
    _STROKES.clear()
    _CACHE.clear()
    _PREP.clear()
    _WARM.clear()


# --- les icones -----------------------------------------------------------------------

# cle -> game-icons.net (auteur/nom) ; tools/recuperer_assets.py les range
# dans data/icons/<cle>.svg.
ICON_FILES = {
    # le temps
    "printemps": "lorc/sprout",
    "ete": "lorc/sun",
    "automne": "lorc/falling-leaf",
    "hiver": "lorc/snowflake-2",
    "pause": "guard13007/pause-button",
    "jouer": "guard13007/play-button",
    "vite": "delapouite/fast-forward-button",
    "sablier": "lorc/hourglass",
    # le peuple
    "prestige": "lorc/palm",
    "gens": "delapouite/meeple-group",
    "vivres": "lorc/meat",
    "savoir": "lorc/spiral-bloom",
    "chef": "lorc/two-feathers",
    "tribu": "lorc/totem-head",
    "peuples": "delapouite/shaking-hands",
    "journal": "lorc/scroll-unfurled",
    "armee": "lorc/spears",
    "commerce": "lorc/trade",
    "village": "delapouite/huts-village",
    "hutte": "delapouite/hut",
    "camp": "delapouite/tipi",
    "cache": "delapouite/basket",
    "grenier": "delapouite/granary",
    "palissade": "delapouite/palisade",
    "tour": "delapouite/watchtower",
    "feu": "lorc/campfire",
    "torche": "delapouite/primitive-torch",
    "homme": "delapouite/caveman",
    # les actions
    "scinder": "delapouite/split-arrows",
    "reunir": "delapouite/join",
    "pas": "skoll/footsteps",
    "honorer": "lorc/laurels",
    "deposer": "delapouite/basket",
    "reprendre": "lorc/meat",
    "fermer": "lorc/cross-mark",
    "voir": "delapouite/hunter-eyes",
    # la carte
    "relief": "lorc/mountains",
    "zones": "delapouite/flag-objective",
    "ressources": "lorc/wheat",
    "route": "delapouite/trail",
    # le journal et les choses du jeu
    "combat": "lorc/crossed-axes",
    "survie": "lorc/campfire",
    "decouverte": "lorc/spiral-bloom",
    "politique": "delapouite/shaking-hands",
    "danger": "lorc/broken-skull",
    "evenement": "delapouite/ceremonial-mask",
    "chasse": "lorc/stone-spear",
    "hache": "lorc/stone-axe",
    "arc": "delapouite/bow-arrow",
    "peche": "lorc/fishing-net",
    "pirogue": "delapouite/canoe",
    "ble": "lorc/wheat",
    "faucille": "delapouite/sickle",
    "poterie": "delapouite/painted-pottery",
    "troupeau": "skoll/goat",
    "boeuf": "delapouite/cow",
    "bison": "delapouite/bison",
    "mammouth": "delapouite/mammoth",
    "cerf": "caro-asercion/deer",
    "loup": "lorc/wolf-head",
    "baies": "delapouite/berry-bush",
    "champignon": "lorc/mushroom",
    "herbes": "delapouite/herbs-bundle",
    "dolmen": "delapouite/dolmen",
    "menhir": "delapouite/menhir",
    "totem": "delapouite/totem",
    "pierre": "lorc/rock",
    "eau": "lorc/drop",
    "riviere": "delapouite/river",
    "vagues": "lorc/waves",
    "montagne": "lorc/mountains",
    "sel": "lorc/salt-shaker",
    "collier": "delapouite/primitive-necklace",
    "balance": "lorc/scales",
    "carte_monde": "lorc/treasure-map",
    "boussole": "lorc/compass",
    # les situations
    "crise": "lorc/burning-embers",
    "conjoncture": "lorc/sands-of-time",
    "secheresse": "lorc/sun",
    "inondation": "delapouite/flood",
    "incendie": "lorc/wildfires",
    "froid": "lorc/snowflake-2",
    "epidemie": "lorc/vomiting",
    "famine": "lorc/wheat",
    "migration": "delapouite/bison",
    "volcan": "delapouite/smoking-volcano",
    "couronne": "lorc/laurel-crown",
    # les nombres et l'argent
    "abaque": "delapouite/abacus",
    "tablette": "lorc/stone-tablet",
    "pieces": "delapouite/two-coins",
    "tresor": "lorc/locked-chest",
    "mine": "lorc/mining",
}
_ICONS: dict = {}


def icon(key: str, size: int, color=None):
    """La silhouette `key` a la taille `size`, teinte `color` (os par defaut)."""
    color = tuple(color or C.os)
    ck = (key, size, color)
    hit = _ICONS.get(ck)
    if hit is not None:
        return hit
    base_key = (key, size, None)
    base = _ICONS.get(base_key)
    if base is None:
        path = data_dir() / "icons" / f"{key}.svg"
        base = None
        if path.exists():
            try:
                base = pygame.image.load_sized_svg(str(path), (size, size)).convert_alpha()
            except (pygame.error, AttributeError, ValueError):
                base = None
        if base is None:
            base = pygame.Surface((size, size), pygame.SRCALPHA)
            pygame.draw.circle(base, (255, 255, 255), (size // 2, size // 2), max(2, size // 3))
        _ICONS[base_key] = base
    out = base.copy()
    out.fill((*color, 0), special_flags=pygame.BLEND_RGBA_MAX)
    out.fill((*color, 255), special_flags=pygame.BLEND_RGBA_MIN)
    _ICONS[ck] = out
    return out


def medallion(key: str, radius: int, state: str = "normal", ring=None):
    """Une icone dans un disque de cuir cercle d'ocre. state : normal,
    actif (braise), connu (ocre jaune), eteint (cendre), danger."""
    ck = ("medaillon", key, radius, state, ring)
    hit = _ICONS.get(ck)
    if hit is not None:
        return hit
    d = radius * 2 + 4
    surf = pygame.Surface((d, d), pygame.SRCALPHA)
    cx = cy = d // 2
    fill = {"actif": (70, 42, 22), "connu": (62, 48, 26), "eteint": (34, 29, 25), "danger": (70, 26, 20)}.get(state, C.cuir)
    edge = ring or {"actif": C.braise, "connu": C.ocre_jaune, "eteint": C.bois, "danger": C.mauvais}.get(state, C.ocre)
    tint = {"actif": C.braise, "connu": C.ocre_jaune, "eteint": C.cendre, "danger": C.os}.get(state, C.os)
    pygame.draw.circle(surf, (0, 0, 0, 120), (cx, cy + 2), radius + 1)
    pygame.draw.circle(surf, fill, (cx, cy), radius)
    # Un leger halo interieur, plus clair en haut (la lumiere du feu).
    pygame.draw.circle(surf, (*_mix(fill, C.os, 0.08), 255), (cx, cy - radius // 5), int(radius * 0.72))
    pygame.draw.circle(surf, fill, (cx, cy + radius // 6), int(radius * 0.7))
    pygame.draw.circle(surf, edge, (cx, cy), radius, 2)
    pygame.draw.circle(surf, (*C.nuit, 160), (cx, cy), radius - 3, 1)
    size = int(radius * 1.25)
    ic = icon(key, size, tint)
    surf.blit(ic, (cx - size // 2, cy - size // 2))
    _ICONS[ck] = surf
    return surf


# --- les matieres : grain, pierre taillee ----------------------------------------------

_GRAIN: dict = {}
_PANELS: dict = {}
PANEL_CACHE = 400


def _mix(a, b, t: float):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def vgradient(w: int, h: int, top, bot):
    """Un degrade vertical opaque w x h, de top (en haut) a bot : une colonne
    d'un pixel, etiree (2026-12-02 : les memes pixels que h traits de
    pygame.draw.line, cinq a dix fois plus vite pour un grand panneau)."""
    col = pygame.Surface((1, h), pygame.SRCALPHA)
    for yy in range(h):
        col.set_at((0, yy), _mix(top, bot, yy / max(1, h - 1)))
    return pygame.transform.scale(col, (w, h))


def grain(strength: int = 18, size: int = 192):
    """Un carreau de grain (peau, pierre) : points clairs et sombres."""
    key = (strength, size)
    hit = _GRAIN.get(key)
    if hit is not None:
        return hit
    rng = random.Random(1789 + strength)
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    for _ in range(size * size // 6):
        x, y = rng.randrange(size), rng.randrange(size)
        if rng.random() < 0.5:
            surf.set_at((x, y), (255, 240, 210, rng.randint(2, strength)))
        else:
            surf.set_at((x, y), (0, 0, 0, rng.randint(4, strength + 10)))
    # Quelques fibres (la peau tannee) : de courts traits obliques.
    for _ in range(size // 3):
        x, y = rng.randrange(size), rng.randrange(size)
        ln = rng.randint(4, 12)
        a = rng.uniform(-0.5, 0.5)
        pygame.draw.line(surf, (0, 0, 0, strength // 2 + 4), (x, y), (x + int(ln * math.cos(a)), y + int(ln * math.sin(a))))
    _GRAIN[key] = surf
    return surf


def chamfer(rect, cut: int) -> list:
    """Le contour d'un rectangle aux coins coupes (pierre taillee)."""
    x, y, w, h = rect
    c = max(0, min(cut, w // 3, h // 3))
    return [(x + c, y), (x + w - 1 - c, y), (x + w - 1, y + c), (x + w - 1, y + h - 1 - c), (x + w - 1 - c, y + h - 1), (x + c, y + h - 1), (x, y + h - 1 - c), (x, y + c)]


PANEL_STYLE = {
    # kind : (fond haut, fond bas, bord, fil, coupe, grain, ombre)
    "peau": (C.charbon, (19, 15, 12), C.bois, C.ocre, 10, 16, True),
    # La pierre des grands ecrans : assombrie le 2026-11-19 (les contrastes).
    "pierre": ((46, 41, 36), (33, 29, 26), C.pierre_clair, C.ocre, 12, 26, True),
    "carte": (C.cuir, (30, 23, 18), C.bois, None, 6, 12, False),
    "carte_survol": (C.cuir_clair, (40, 31, 24), C.braise, None, 6, 12, False),
    "carte_choisie": ((66, 44, 26), (48, 32, 20), C.ocre, None, 6, 12, False),
    "creux": ((16, 12, 10), (20, 16, 13), (46, 36, 28), None, 5, 8, False),
    "bandeau": ((30, 23, 18), (20, 15, 12), C.bois, None, 0, 18, False),
    "infobulle": ((26, 20, 16), (20, 16, 12), C.bois_clair, None, 5, 10, True),
    "toast": ((28, 22, 17), (22, 17, 13), C.bois, None, 5, 10, True),
}


def panel_surface(w: int, h: int, kind: str = "peau"):
    key = (w, h, kind)
    hit = _PANELS.get(key)
    if hit is not None:
        return hit
    top, bot, edge, line, cut, gstrength, shadow = PANEL_STYLE.get(kind, PANEL_STYLE["peau"])
    pad = 6 if shadow else 0
    surf = pygame.Surface((w + pad * 2, h + pad * 2), pygame.SRCALPHA)
    body = (pad, pad, w, h)
    poly = chamfer(body, cut)
    if shadow:
        # L'ombre, tracee droit sur la surface encore vide (la poser par une
        # surface a part donnait les memes pixels, en deux fois plus de temps).
        pygame.draw.polygon(surf, (0, 0, 0, 90), [(px, py + 4) for px, py in chamfer((pad - 2, pad, w + 4, h + 2), cut + 2)])
    # Le fond : un degrade vertical, puis le grain, decoupes au contour.
    fill = vgradient(w, h, top, bot)
    g = grain(gstrength)
    gw, gh = g.get_size()
    for gx in range(0, w, gw):
        for gy in range(0, h, gh):
            fill.blit(g, (gx, gy))
    mask = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.polygon(mask, (255, 255, 255, 255), chamfer((0, 0, w, h), cut))
    fill.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    surf.blit(fill, (pad, pad))
    # Les bords : bois dehors, un fil d'ocre dedans, des encoches aux angles.
    pygame.draw.polygon(surf, edge, poly, 2 if kind in ("peau", "pierre") else 1)
    if kind == "pierre":
        # Gravure : clair en haut, sombre en bas.
        pygame.draw.line(surf, (*C.os, 40), (pad + cut + 2, pad + 3), (pad + w - cut - 3, pad + 3))
        pygame.draw.line(surf, (0, 0, 0, 110), (pad + cut + 2, pad + h - 4), (pad + w - cut - 3, pad + h - 4))
    if line is not None:
        inner = chamfer((pad + 5, pad + 5, w - 10, h - 10), max(2, cut - 3))
        ls = pygame.Surface(surf.get_size(), pygame.SRCALPHA)
        pygame.draw.polygon(ls, (*line, 120), inner, 1)
        surf.blit(ls, (0, 0))
        for cx, cy in ((pad + 5, pad + 5), (pad + w - 6, pad + 5), (pad + 5, pad + h - 6), (pad + w - 6, pad + h - 6)):
            pygame.draw.polygon(surf, line, [(cx, cy - 3), (cx + 3, cy), (cx, cy + 3), (cx - 3, cy)])
    if len(_PANELS) > PANEL_CACHE:
        _PANELS.clear()
    _PANELS[key] = surf
    return surf


def panel(surf, rect, kind: str = "peau") -> None:
    x, y, w, h = (int(v) for v in rect)
    if w <= 2 or h <= 2:
        return
    if _CUTS:
        at = _screen_rect(surf, (x, y, w, h))
        if at is not None:
            occlude(at)
    s = panel_surface(w, h, kind)
    pad = (s.get_width() - w) // 2
    surf.blit(s, (x - pad, y - pad))


def glow(surf, rect, color=None, strength: float = 1.0) -> None:
    """La lueur du feu autour d'un rectangle (ce qui est actif, urgent).
    Gardee par taille, couleur et force (_BUTTONS)."""
    color = color or C.braise
    x, y, w, h = (int(v) for v in rect)
    alphas = tuple(int(18 * strength * (7 - i) / 6) for i in range(6, 0, -1))
    key = ("lueur", w, h, tuple(color), alphas)
    g = _BUTTONS.get(key)
    if g is None:
        g = pygame.Surface((w + 24, h + 24), pygame.SRCALPHA)
        for i, a in zip(range(6, 0, -1), alphas):
            pygame.draw.rect(g, (*color, a), (12 - i * 2, 12 - i * 2, w + i * 4, h + i * 4), border_radius=6 + i)
        _keep_button(key, g)
    surf.blit(g, (x - 12, y - 12))


def pulse(t: float, period: float = 2.0) -> float:
    """0..1, lentement (ce qui attend une decision respire)."""
    return 0.5 + 0.5 * math.sin(t * 2 * math.pi / period)


# --- les traits ---------------------------------------------------------------------------


def dotted(surf, a, b, color=None, gap: int = 6, r: int = 1, skip=()) -> None:
    """Des points d'ocre, comme sur les parois ornees. skip : des rectangles
    ou ne poser aucun point (les jetons qu'une ligne de la carte traverse :
    elle passe dessous, render.draw_advice_marks)."""
    color = color or C.ocre_sombre
    (x0, y0), (x1, y1) = a, b
    n = max(1, int(math.hypot(x1 - x0, y1 - y0) // gap))
    for i in range(n + 1):
        t = i / n
        x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
        if skip and any(q[0] - 2 <= x <= q[0] + q[2] + 2 and q[1] - 2 <= y <= q[1] + q[3] + 2 for q in skip):
            continue
        pygame.draw.circle(surf, color, (int(x), int(y)), r)


_STROKES: dict = {}
STROKE_CACHE = 200


def _stroke_columns(w: int, thick: int):
    """Les colonnes du trait : (x, decalage du haut, hauteur, opacite)."""
    for i in range(w):
        t = i / max(1, w - 1)
        k = math.sin(math.pi * t) ** 0.6
        hh = max(1, int(thick * k + 0.3))
        yield i, -(hh // 2) + int(math.sin(i * 0.07) * 0.8), hh, int(80 + 175 * k)


def stroke(surf, x: int, y: int, w: int, color=None, thick: int = 3) -> None:
    """Un trait de charbon (ou d'ocre) qui s'effile aux deux bouts.

    Sur un fond opaque (l'ecran), le trait est fait une fois et garde
    (2026-12-02 : 340 petites surfaces par titre, 3 ms ; le titre de la
    creation du peuple en payait deux a chaque image) : les memes pixels,
    colonne par colonne. Sur une surface transparente, pose colonne par
    colonne comme avant (un pixel transparent du trait garde y changerait
    la couleur d'un pixel transparent du fond)."""
    color = tuple(color or C.ocre)
    if w <= 0:
        return
    if surf.get_flags() & pygame.SRCALPHA:
        for i, dy, hh, a in _stroke_columns(w, thick):
            s = pygame.Surface((1, hh), pygame.SRCALPHA)
            s.fill((*color, a))
            surf.blit(s, (x + i, y + dy))
        return
    key = (w, color, thick)
    img = _STROKES.get(key)
    if img is None:
        img = pygame.Surface((w, thick + 2), pygame.SRCALPHA)
        img.fill((0, 0, 0, 0))
        for i, dy, hh, a in _stroke_columns(w, thick):
            img.fill((*color, a), (i, thick // 2 + 1 + dy, 1, hh))
        if len(_STROKES) >= STROKE_CACHE:
            _STROKES.clear()
        _STROKES[key] = img
    surf.blit(img, (x, y - thick // 2 - 1))


# --- les textes -------------------------------------------------------------------------------


_FIT: dict = {}


# --- UN TEXTE COUPE SE LIT EN ENTIER DANS UNE BULLE (2026-12-04) ----------------------------
# Les testeurs : "et 1 autre, deja la (une fenetre plus grande les montre)",
# les sous-titres des decisions, des noms en "…" : coupes, et rien pour les
# lire. Tout texte coupe par fit (et pose par text, button, effect_chip, ou
# signale par cut_at) se note avec sa place a l'ecran ; a la fin de l'image
# (end_frame, juste avant l'affichage), la souris dessus ouvre une bulle qui
# le dit en entier. Ce qu'un panneau pose ensuite recouvre s'oublie
# (occlude : panel, backdrop, les voiles, les bulles).
# UN MOT DU JEU SE COMPREND (2026-12-04, le joueur : « Stabilité »,
# « renommée du chef ») : un texte pose qui contient un mot du lexique
# (lexique.WORDS) se note de meme ; la souris dessus donne sa definition. Une
# bulle qui contient le mot l'explique a sa fin (tooltip).
_FULL: dict = {}  # texte coupe (avec "…") -> le texte entier
_CUTS: list = []  # [(rect a l'ecran, texte entier ou "", mots du lexique)] de l'image en cours
_TERMS: dict = {}  # texte -> les mots du lexique qu'il contient (garde)
_FRAME = {"tip": None}  # la bulle deja dessinee dans l'image (une seule)
CUTS_MAX = 600


def _screen_rect(surf, rect):
    """rect sur `surf`, a l'ecran : surf est l'ecran ou un morceau de lui
    (subsurface) ; sinon None (une surface a part : on ne sait pas ou elle
    sera posee)."""
    screen = pygame.display.get_surface()
    if screen is None:
        return None
    if surf is screen:
        return tuple(int(v) for v in rect)
    try:
        parent = surf.get_abs_parent()
    except (AttributeError, pygame.error):
        return None
    if parent is not screen:
        return None
    ox, oy = surf.get_abs_offset()
    return (int(rect[0] + ox), int(rect[1] + oy), int(rect[2]), int(rect[3]))


def terms_in(s) -> tuple:
    """Les mots du lexique d'un texte (lexique.find, garde par texte)."""
    hit = _TERMS.get(s)
    if hit is None:
        hit = lexique.find(s)
        if len(_TERMS) > 4096:
            _TERMS.clear()
        _TERMS[s] = hit
    return hit


def term_at(surf, rect, s: str) -> None:
    """Un texte pose la (entier) : s'il contient un mot du lexique, la
    souris dessus le definit (end_frame)."""
    found = terms_in(s)
    if found:
        cut_at(surf, rect, "", found)


def define_rows(keys, role: str = "petit") -> list:
    """Les lignes d'une bulle qui definissent ces mots du lexique."""
    return [(lexique.define(k), C.lin, role) for k in keys]


def cut_at(surf, rect, full: str, terms: tuple | None = None) -> None:
    """Ce texte est coupe la ou il est pose (rect, sur surf) : la souris
    dessus le dira en entier (end_frame), avec la definition des mots du
    lexique qu'il contient (terms : ceux-la seulement, full peut etre vide)."""
    terms = terms_in(full) if terms is None else tuple(terms)
    if not full and not terms:
        return
    # Ce qui deborde de la zone de dessin (surf.set_clip : la vue de l'arbre)
    # ne se voit pas : seule la part visible se survole.
    seen = pygame.Rect(*(int(v) for v in rect)).clip(surf.get_clip())
    if seen.w <= 0 or seen.h <= 0:
        return
    at = _screen_rect(surf, tuple(seen))
    if at is None:
        return
    if len(_CUTS) >= CUTS_MAX:
        del _CUTS[: CUTS_MAX // 2]
    _CUTS.append((at, str(full or ""), terms))


def full_text(shown: str) -> str | None:
    """Le texte entier d'un texte coupe par fit (sinon None)."""
    return _FULL.get(shown) if shown.endswith("…") else None


def occlude(rect) -> None:
    """Ce qui est pose ici recouvre les textes coupes de dessous (plus de
    la moitie de leur aire) : ils ne s'expliquent plus."""
    if not _CUTS:
        return
    _CUTS[:] = [c for c in _CUTS if 2 * overlap(c[0], rect) < max(1, c[0][2] * c[0][3])]


def note_tip(rect) -> None:
    """Une bulle est dessinee dans cette image (une seule bulle a la fois :
    end_frame n'en ajoute pas)."""
    occlude(rect)
    _FRAME["tip"] = rect


def cuts() -> list:
    """Les textes coupes de l'image en cours (les tests lisent l'ecran)."""
    return list(_CUTS)


def end_frame(surf, mouse=None) -> tuple | None:
    """La fin d'une image, juste avant l'affichage : la souris sur un texte
    coupe (le dernier pose, celui du dessus), et pas d'autre bulle dans
    l'image -> la bulle du texte entier. Rend son rectangle ; puis l'image
    suivante repart de rien."""
    shown = None
    try:
        if _FRAME["tip"] is None and _CUTS:
            mx, my = mouse if mouse is not None else pygame.mouse.get_pos()
            for rect, full, terms in reversed(_CUTS):
                x, y, w, h = rect
                if x <= mx < x + w and y <= my < y + h:
                    rows = [(full, C.os)] if full else []
                    rows += define_rows(terms, "mini" if full else "petit")
                    shown = tooltip(surf, rows, x, y + h + 4, width=420, avoid=rect, terms=False, most=None)
                    break
        _draw_mouse_note(surf)
    finally:
        _CUTS.clear()
        _FRAME["tip"] = None
        _FRAME["seen"] = _FRAME.pop("tips", [])
        _FRAME["slabs"] = []
    _FRAME["last"] = shown
    return shown


# LA NOTE A LA SOURIS (2026-12-12, tour 8 quater ; le testeur A : « La carte
# s'est ouverte sous la souris : bougez-la un peu pour choisir. » arrivait en
# bas a droite, dans les nouvelles, a 500 pixels de la souris et de la carte :
# on pouvait ne pas la voir). Ce qui repond a un clic qui n'a rien fait se dit
# LA OU ON REGARDE : une petite dalle collee a la souris, par-dessus tout,
# qui part quand la souris s'eloigne (NOTE_GONE_PX) ou au bout de NOTE_LIFE
# secondes.
NOTE_LIFE = 3.0
NOTE_GONE_PX = 40
_NOTE: dict = {"text": None, "at": (0, 0), "t": 0.0}


def mouse_note(text: str, pos) -> None:
    """Dire `text` a la souris (pos : ou elle a clique)."""
    _NOTE["text"], _NOTE["at"], _NOTE["t"] = str(text), (int(pos[0]), int(pos[1])), pygame.time.get_ticks() / 1000.0


def mouse_note_shown() -> str | None:
    """Le texte de la note a la souris, si elle est a l'ecran (les tests)."""
    return _NOTE["text"]


def mouse_note_rect() -> tuple | None:
    """Ou la note a la souris a ete dessinee la derniere fois (les tests)."""
    return _NOTE.get("rect") if _NOTE["text"] else None


def _draw_mouse_note(surf) -> None:
    text = _NOTE["text"]
    if not text:
        return
    mx, my = pygame.mouse.get_pos()
    ax, ay = _NOTE["at"]
    if pygame.time.get_ticks() / 1000.0 - _NOTE["t"] > NOTE_LIFE or abs(mx - ax) + abs(my - ay) > NOTE_GONE_PX:
        _NOTE["text"] = None
        return
    f = font("petit_gras")
    tw, th = f.size(text)
    w, h = tw + 20, th + 10
    sw, sh = surf.get_size()
    # A droite et sous la pointe de la souris (le curseur fait 16 pixels) ;
    # au bord de l'ecran, de l'autre cote.
    x = ax + 18 if ax + 18 + w <= sw - 4 else ax - 8 - w
    y = ay + 20 if ay + 20 + h <= sh - 4 else ay - 8 - h
    panel(surf, (x, y, w, h), "infobulle")
    pygame.draw.rect(surf, C.braise, (x, y, w, h), 2, border_radius=6)
    surf.blit(f.render(text, True, C.os), (x + 10, y + 5))
    _NOTE["rect"] = (x, y, w, h)


def luminance(color) -> float:
    """La luminance relative d'une couleur (WCAG)."""
    out = []
    for v in color[:3]:
        c = v / 255.0
        out.append(c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * out[0] + 0.7152 * out[1] + 0.0722 * out[2]


def contrast(a, b) -> float:
    """Le contraste de deux couleurs (1 a 21) : un petit texte en veut 4,5."""
    la, lb = luminance(a), luminance(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def readable(color, bg, ratio: float = 4.5):
    """La couleur, eclaircie vers l'os juste assez pour se lire sur bg
    (le contraste `ratio`) : elle garde sa teinte (2026-12-04 : la legende
    de l'arbre ecrivait "verrouille" dans la couleur du bord de sa carte,
    1,3 de contraste)."""
    color = tuple(int(v) for v in color[:3])
    if contrast(color, bg) >= ratio:
        return color
    for k in range(1, 21):
        c = _mix(color, C.os, k / 20.0)
        if contrast(c, bg) >= ratio:
            return c
    return C.os


def fit(f, text: str, width: int) -> str:
    """Le texte coupe pour tenir dans width (avec "…"). Par moitie, et garde
    (2026-11-27 : l'arbre des savoirs tournait a 8 images/s, une ligne de 188
    lettres mesuree lettre par lettre a chaque image). Meme resultat
    qu'avant : la plus longue tete qui tient. Gardee par police (son numero,
    Police.token ; la police elle-meme sinon), jamais par id() : un id se
    reutilise apres la mort de l'objet (ajouter-un-systeme, section 4)."""
    key = (getattr(f, "token", None) or f, text, width)
    hit = _FIT.get(key)
    if hit is not None:
        if hit is not text and hit != text:
            _FULL[hit] = text
        return hit
    if f.size(text)[0] <= width:
        out = text
    else:
        lo, hi = 0, len(text)
        # La plus longue tete text[:n] telle que tete + "…" tienne.
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if f.size(text[:mid] + "…")[0] <= width:
                lo = mid
            else:
                hi = mid - 1
        out = text[:lo].rstrip() + "…"
    if len(_FIT) > 4000:
        _FIT.clear()
    _FIT[key] = out
    if out != text:
        if len(_FULL) > 4000:
            _FULL.clear()
        _FULL[out] = text
    return out


# Les espaces qu'on ne coupe pas (la typographie francaise : l'espace insecable) :
# avant % : ; ! ? » et une parenthese fermante, apres « ; entre un nombre et son unite.
# Sans elles, « +10 % » finissait avec son % seul sur la ligne suivante.
GLUE_BEFORE = ("%", "‰", ":", ";", "!", "?", "»", ")")
UNITS = frozenset((
    "an", "ans", "mois", "jour", "jours", "semaine", "semaines", "sem.", "lieue", "lieues",
    "sicle", "sicles", "pt", "pts", "km", "%)", "%,", "%.",
))


def glue(words: list[str]) -> list[str]:
    """Les mots a couper, les espaces insecables recollees : « +10 », « % »
    donnent « +10 % » (une seule piece, jamais coupee). Le texte ne change pas,
    seuls les endroits ou l'on peut couper."""
    out: list[str] = []
    for word in words:
        if out and word and (word.startswith(GLUE_BEFORE) or out[-1].endswith("«")
                             or (word.rstrip("),;") in UNITS and out[-1][-1:].isdigit())):
            out[-1] += " " + word
        else:
            out.append(word)
    return out


def wrap(f, text: str, width: int) -> list[str]:
    """Coupe un texte en lignes de `width` pixels au plus (aux espaces, jamais
    a une espace insecable : voir glue)."""
    out: list[str] = []
    for para in str(text).split("\n"):
        line = ""
        for word in glue(para.split(" ")):
            test = (line + " " + word).strip()
            if f.size(test)[0] <= width or not line:
                line = test
            else:
                out.append(line)
                line = word
        out.append(line)
    return out


def text(surf, s: str, role: str, color, pos, width: int | None = None, shadow: bool = False):
    """Un texte pose a pos ; width : coupe pour y tenir ("…"), et alors la
    souris dessus le dit en entier (cut_at). Un texte deja coupe par fit
    se reconnait de meme. Rend sa largeur."""
    f = font(role) if isinstance(role, str) else role
    full = None
    if width is not None:
        shown = fit(f, s, width)
        if shown != s:
            full = s
        s = shown
    elif s.endswith("…"):
        full = _FULL.get(s)
    img = f.render(s, True, color)
    if shadow:
        surf.blit(f.render(s, True, C.nuit), (pos[0] + 1, pos[1] + 2))
    surf.blit(img, pos)
    if full is not None:
        cut_at(surf, (pos[0], pos[1], img.get_width(), img.get_height()), full)
    elif terms_in(s):
        term_at(surf, (pos[0], pos[1], img.get_width(), img.get_height()), s)
    return img.get_width()


def text_at(surf, s: str, role, color, x: int, y: int, width: int, anchor: str = "left") -> tuple:
    """Un texte coupe a `width` ("…", lisible entier au survol : cut_at),
    pose a gauche de x, centre sur x ou fini a x (anchor : left, center,
    right). Rend son rectangle."""
    f = font(role) if isinstance(role, str) else role
    shown = fit(f, s, width)
    img = f.render(shown, True, color)
    w, h = img.get_size()
    left = x if anchor == "left" else (x - w // 2 if anchor == "center" else x - w)
    surf.blit(img, (left, y))
    if shown != s:
        cut_at(surf, (left, y, w, h), s)
    else:
        term_at(surf, (left, y, w, h), s)
    return (left, y, w, h)


def lines(surf, s: str, role, color, pos, width: int, most: int, step: int | None = None) -> list[str]:
    """Un texte en lignes de `width` pixels, `most` lignes au plus : s'il en
    faut plus, la derniere finit par "…" et la souris dessus dit tout (jamais
    des lignes perdues en silence). Rend les lignes posees."""
    f = font(role) if isinstance(role, str) else role
    step = step or f.get_height() + 6
    parts = wrap(f, s, width)
    if len(parts) > most:
        parts = parts[: most - 1] + [fit(f, " ".join(parts[most - 1:]), width)]
        if not parts[-1].endswith("…"):
            parts[-1] = fit(f, parts[-1] + " …", width)
    x, y = pos
    for k, part in enumerate(parts):
        img = f.render(part, True, color)
        surf.blit(img, (x, y + k * step))
    if parts and parts[-1].endswith("…"):
        cut_at(surf, (x, y, width, step * len(parts)), s)
    elif parts:
        term_at(surf, (x, y, max(f.size(p)[0] for p in parts), step * len(parts)), s)
    return parts


def rest(surf, items, x: int, y: int, width: int, role="mini", color=None) -> tuple:
    """Les lignes d'une liste qui n'ont pas la place : « … et N autres :
    survolez pour les lire », et la souris dessus les donne toutes
    (cut_at). Jamais une liste coupee en silence ([:3], un break). Rend le
    rectangle pose."""
    items = [str(t) for t in items]
    n = len(items)
    note = f"… et {n} autre{'s' if n > 1 else ''} : survolez pour {'les' if n > 1 else 'la'} lire"
    rect = text_at(surf, note, role, color or C.cendre, x, y, width)
    cut_at(surf, rect, "\n".join(items))
    return rect


def title(surf, s: str, x: int, y: int, role: str = "titre", color=None, underline: int | None = None) -> int:
    """Un titre en petites capitales, souligne d'un trait de charbon ocre."""
    f = font(role)
    img = f.render(s, True, color or C.os)
    surf.blit(f.render(s, True, C.nuit), (x + 1, y + 2))
    surf.blit(img, (x, y))
    w = underline if underline is not None else img.get_width() + 12
    if w:
        stroke(surf, x - 2, y + img.get_height() + 1, w, C.ocre, 3)
    return img.get_height() + 6


# --- les boutons --------------------------------------------------------------------------------


def button(surf, rect, label: str, rank: str = "second", on: bool = True, hover: bool = False, icon_key: str | None = None, key_hint: str = "", role: str | None = None, active: bool = False) -> None:
    """Trois rangs (section 4) : principal (ocre plein), second (cuir),
    discret (texte seul). on=False : desactive. active : choisi."""
    x, y, w, h = (int(v) for v in rect)
    role = role or ("bouton" if h >= 30 else "bouton_petit")
    f = font(role)
    if rank == "discret":
        col = C.braise if hover and on else (C.lin if on else C.eteint)
        tw = f.size(label)[0]
        surf.blit(f.render(label, True, col), (x + (w - tw) // 2, y + (h - f.get_height()) // 2))
        if hover and on:
            pygame.draw.line(surf, C.braise, (x + (w - tw) // 2, y + h - 3), (x + (w + tw) // 2, y + h - 3))
        return
    cut = 5 if h >= 26 else 4
    # Le fond se garde (_button_back) : degrade, bord et reflet tout faits.
    if not on:
        # Eteint (2026-11-19) : un creux sans relief, l'ecriture sombre ; on ne
        # le confond plus avec un ordre possible. Deux polygones, traces
        # droit (poses par une surface, les pixels transparents du dessous
        # changeraient de couleur).
        poly = chamfer((x, y, w, h), cut)
        pygame.draw.polygon(surf, (19, 15, 12), poly)
        pygame.draw.polygon(surf, (44, 36, 29), poly, 1)
        fg = C.eteint
    else:
        if rank == "principal":
            if hover:
                glow(surf, rect, C.braise, 0.9)
            kind, fg = "principal", C.nuit
        else:
            kind, fg = "second", C.os
        if w > 0 and h > 0:
            surf.blit(_button_back(w, h, cut, kind, hover, active), (x, y))
    cx = x + w // 2
    content = f.size(label)[0]
    isz = max(12, h - 10)
    hint_w = 0
    if key_hint:
        hf = font("mini")
        hint_w = hf.size(key_hint)[0] + 8
    # Ce qui ne tient pas dans le bouton (« Lever le camp », 2026-12-02 : l'icone
    # sortait du cadre) : le texte se resserre d'abord (15 % au plus) et
    # l'icone garde sa place (une rangee de boutons garde une meme allure) ;
    # sinon l'icone s'efface ; sinon le texte se coupe. La touche reste
    # toujours dedans. Un texte coupe se lit entier au survol (cut_at, end_frame).
    room = w - 2
    squeeze = 0
    whole = full_text(label) if label else None
    if icon_key and label and content + isz + 6 + hint_w > room:
        with_icon = room - isz - 6 - hint_w
        if content * 0.85 <= with_icon:
            squeeze = content = with_icon
        else:
            icon_key = None
    if not squeeze and content + hint_w > room and label:
        avail = room - 6 - hint_w
        if content * 0.85 <= avail:
            # Un peu trop long : le texte se resserre (15 % au plus).
            squeeze = content = avail
        else:
            whole = whole or label
            label = fit(f, label, max(0, avail))
            content = f.size(label)[0]
    if whole is not None and label != whole:
        cut_at(surf, (x, y, w, h), whole)
    if icon_key:
        content += isz + (6 if label else 0)
    left = cx - (content + hint_w) // 2
    if icon_key:
        surf.blit(icon(icon_key, isz, fg), (left, y + (h - isz) // 2))
        left += isz + (6 if label else 0)
    if label:
        img = f.render(label, True, fg)
        if squeeze:
            img = pygame.transform.smoothscale(img, (squeeze, img.get_height()))
        surf.blit(img, (left, y + (h - f.get_height()) // 2 - 1))
        left += squeeze or f.size(label)[0]
    if key_hint:
        hf = font("mini")
        surf.blit(hf.render(key_hint, True, C.nuit if rank == "principal" and on else (C.cendre if on else C.eteint)), (left + 6, y + (h - hf.get_height()) // 2))


def _vgrad_poly(surf, rect, poly, top, bot) -> None:
    x, y, w, h = rect
    surf.blit(_vgrad_surface(w, h, [(px - x, py - y) for px, py in poly], top, bot), (x, y))


def _vgrad_surface(w: int, h: int, poly, top, bot):
    """Le degrade vertical decoupe au contour poly (en coordonnees de la
    surface) : opaque dedans, transparent dehors."""
    tmp = vgradient(w, h, top, bot)
    mask = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.polygon(mask, (255, 255, 255, 255), poly)
    tmp.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    return tmp


# LA MEMOIRE DES BOUTONS (2026-12-02 : 18 boutons, 3 ms par image, leurs
# degrades traces ligne par ligne a chaque image). Le fond d'un bouton
# (degrade, bord, reflet) et les lueurs se gardent, a cle de tout ce qui
# change leur aspect (taille, rang, survol, choisi). Le fond n'a que des
# pixels opaques (pose tel quel) ou transparents (rien) : l'image est la
# meme au pixel pres qu'en dessinant chaque fois (la surface du dessous
# recoit deja un degrade pose ainsi). Le bouton eteint, lui, se trace
# toujours (ses deux polygones : poses par une surface, les pixels
# transparents du dessous changeraient de couleur). L'icone et le texte se
# posent par-dessus, comme avant. Bornee par sa taille (les pixels gardes).
_BUTTONS: dict = {}
BUTTON_PIXELS = 3_000_000
_button_area = [0]


def _keep_button(key, surf) -> None:
    w, h = surf.get_size()
    _button_area[0] += w * h
    if _button_area[0] > BUTTON_PIXELS:
        _BUTTONS.clear()
        _button_area[0] = w * h
    _BUTTONS[key] = surf


def _button_back(w: int, h: int, cut: int, kind: str, hover: bool, active: bool):
    """Le fond d'un bouton de theme.button (sans icone ni texte), garde."""
    if kind == "principal":
        active = False
    key = (w, h, cut, kind, hover, active)
    hit = _BUTTONS.get(key)
    if hit is not None:
        return hit
    poly = chamfer((0, 0, w, h), cut)
    if kind == "principal":
        top, bot = (_mix(C.ocre, C.braise, 0.55), C.ocre) if hover else (_mix(C.ocre, C.braise, 0.2), C.ocre_sombre)
        back = _vgrad_surface(w, h, poly, top, bot)
        pygame.draw.polygon(back, C.braise if hover else _mix(C.ocre, C.os, 0.25), poly, 1)
        pygame.draw.line(back, (*_mix(C.braise, C.os, 0.4),), (cut + 1, 1), (w - cut - 2, 1))
    else:
        top, bot = ((C.cuir_clair, C.cuir) if hover or active else ((44, 34, 26), (30, 23, 18)))
        if active:
            top, bot = (78, 52, 30), (52, 35, 21)
        back = _vgrad_surface(w, h, poly, top, bot)
        pygame.draw.polygon(back, C.braise if hover else (C.ocre if active else C.bois), poly, 1)
        pygame.draw.line(back, _mix(top, C.os, 0.12), (cut + 1, 1), (w - cut - 2, 1))
    _keep_button(key, back)
    return back


def icon_button(surf, rect, icon_key: str, on: bool = True, hover: bool = False, active: bool = False) -> None:
    """Un bouton carre a icone (actions de bande, controles du temps)."""
    button(surf, rect, "", "second", on, hover, icon_key=icon_key, active=active)


# --- barres, pastilles, infobulles ---------------------------------------------------------------


# LE RISQUE DE PERDRE UN CLAN (chiefs.risk, 0 a 3) : une couleur, partout la
# meme (sa jauge, l'onglet Tribu, son jeton).
RISK_COLORS = (C.bon, C.ocre_jaune, C.alerte, C.mauvais)


def bar(surf, rect, frac: float, color=None, back=None, marks=()) -> None:
    """Une rainure sombre remplie de pigment (attachement, stabilite...)."""
    x, y, w, h = (int(v) for v in rect)
    color = color or C.ocre
    pygame.draw.rect(surf, back or (12, 9, 7), (x, y, w, h), border_radius=2)
    pygame.draw.rect(surf, (60, 47, 36), (x, y, w, h), 1, border_radius=2)
    fw = int((w - 2) * max(0.0, min(1.0, frac)))
    if fw > 0:
        pygame.draw.rect(surf, color, (x + 1, y + 1, fw, h - 2), border_radius=2)
        pygame.draw.line(surf, _mix(color, C.os, 0.45), (x + 2, y + 1), (x + fw - 1, y + 1))
    for m in marks:
        mx = x + int(w * m)
        pygame.draw.line(surf, (0, 0, 0), (mx, y - 1), (mx, y + h))


def chip(surf, x: int, y: int, label: str, color=None, icon_key: str | None = None, role: str = "mini_gras") -> int:
    """Une petite etiquette (etat, bonus) ; rend sa largeur."""
    f = font(role)
    color = color or C.ocre
    w = f.size(label)[0] + 14 + (16 if icon_key else 0)
    h = f.get_height() + 4
    poly = chamfer((x, y, w, h), 3)
    pygame.draw.polygon(surf, _mix(C.charbon, color, 0.22), poly)
    pygame.draw.polygon(surf, color, poly, 1)
    tx = x + 7
    if icon_key:
        surf.blit(icon(icon_key, 13, color), (tx - 1, y + (h - 13) // 2))
        tx += 16
    surf.blit(f.render(label, True, _mix(color, C.os, 0.45)), (tx, y + 2))
    term_at(surf, (x, y, w, h), label)
    return w


def section(surf, label: str, x: int, y: int, w: int) -> int:
    """LE titre de section de tous les ecrans (2026-11-19, la critique : un
    seul style) : petites capitales ocre jaune, des points d'ocre dessous.
    Rend le y de la suite. Un titre ecrit tout en capitales est remis en
    petites capitales (sinon "CHAMPS" et "Batiments" ne se ressemblent pas)."""
    if label == label.upper():
        label = label[:1] + label[1:].lower()
    text(surf, label, "etiquette", C.ocre_jaune, (x, y - 1))
    dotted(surf, (x, y + 18), (x + w, y + 18), C.ocre_sombre, 5)
    return y + 24


# --- le sens des chiffres (2026-11-19) -----------------------------------------------------
# Un chiffre qui menace est rouge et marque d'une pointe en bas, un gain vert
# et pointe en haut, le reste neutre : la couleur ET la forme (jamais la
# couleur seule, pour qui voit mal les couleurs).
TONES = {
    "gain": C.bon,
    "perte": C.mauvais,
    "neutre": C.lin,
    "chance": C.ocre_jaune,
}


def tone_of(label: str, default: str = "neutre") -> str:
    """Le sens d'un texte d'effet quand on n'a que lui : "+3 ..." est un gain,
    "-2 ..." ou "−2 ..." une perte ; sinon `default`."""
    s = label.strip()
    if s.startswith("+"):
        return "gain"
    if s[:1] in ("-", "−") and s[1:2].strip()[:1].isdigit():
        return "perte"
    for word in (" -", " −"):
        i = s.find(word)
        if i >= 0 and s[i + 2:i + 3].isdigit():
            return "perte"
    return default


def _arrow(surf, x: int, y: int, up: bool, color) -> None:
    """Une petite pointe (le sens d'un chiffre, sans compter sur la couleur)."""
    if up:
        pts = [(x, y + 6), (x + 7, y + 6), (x + 3.5, y)]
    else:
        pts = [(x, y), (x + 7, y), (x + 3.5, y + 6)]
    pygame.draw.polygon(surf, color, pts)


def heading_arrow(surf, cx: float, cy: float, cap: int, color, size: int = 6) -> None:
    """UNE FLECHE VERS UN CAP (0 l'est, 1 le nord-est, 2 le nord... 7 le
    sud-est : points.heading8) : ou part une bande."""
    a = math.radians(45 * (cap % 8))
    dx, dy = math.cos(a), -math.sin(a)
    px, py = -dy, dx
    tip = (cx + dx * size, cy + dy * size)
    back = (cx - dx * size, cy - dy * size)
    pygame.draw.line(surf, color, back, (cx + dx * (size - 3), cy + dy * (size - 3)), 2)
    pygame.draw.polygon(surf, color, [tip, (cx + px * 4 - dx * 0, cy + py * 4 - dy * 0), (cx - px * 4, cy - py * 4)])


def _chip_marks(item, tone: str) -> tuple:
    """(icone, fleche, cap, largeur) d'une pastille : une pastille de donnees
    (events.Chip) dit son icone, le sens ou va son chiffre ("haut", "bas") et
    un cap ; une pastille simple, la pointe de son sens (gain en haut, perte en
    bas)."""
    icon_key = getattr(item, "icon", None)
    arrow = getattr(item, "arrow", None)
    cap = getattr(item, "cap", None)
    if arrow is None and getattr(item, "icon", None) is None and tone in ("gain", "perte"):
        arrow = "haut" if tone == "gain" else "bas"
    width = (16 if cap is not None else 0) + (17 if icon_key else 0) + (11 if arrow else 0)
    return icon_key, arrow, cap, width


def effect_chip(surf, x: int, y: int, label: str, tone: str = "neutre", role: str = "mini_gras", max_w: int | None = None, item=None) -> int:
    """Une pastille d'effet (cartes d'evenement, decisions) : teintee de son
    sens (vert : meilleur, rouge : pire), une pointe qui dit si le chiffre
    monte ou descend ; une pastille de donnees (item : events.Chip) a aussi
    son icone et son cap. Rend sa largeur."""
    f = font(role)
    color = TONES.get(tone, C.lin)
    icon_key, arrow, cap, mark = _chip_marks(item if item is not None else (label, tone), tone)
    whole = label
    if max_w is not None:
        label = fit(f, label, max(20, max_w - 14 - mark))
    w = f.size(label)[0] + 14 + mark
    h = f.get_height() + 5
    poly = chamfer((x, y, w, h), 3)
    pygame.draw.polygon(surf, _mix(C.charbon, color, 0.20 if tone != "neutre" else 0.10), poly)
    pygame.draw.polygon(surf, _mix(color, C.charbon, 0.15 if tone != "neutre" else 0.55), poly, 1)
    tx = x + 7
    if cap is not None:
        heading_arrow(surf, tx + 6, y + h / 2, cap, C.os)
        tx += 16
    if icon_key:
        surf.blit(icon(icon_key, 14, _mix(color, C.os, 0.3)), (tx, y + (h - 14) // 2))
        tx += 17
    if arrow:
        _arrow(surf, tx, y + (h - 6) // 2, arrow == "haut", color)
        tx += 11
    surf.blit(f.render(label, True, _mix(color, C.os, 0.30 if tone != "neutre" else 0.0)), (tx, y + 2))
    if label != whole:
        cut_at(surf, (x, y, w, h), whole)
    else:
        term_at(surf, (x, y, w, h), label)
    return w


# Les couleurs d'une pastille de donnees (data_chip) selon son sens.
DATA_TONES = {"gain": C.bon, "perte": C.mauvais, "alerte": C.alerte, "conseil": C.savoir, "neutre": C.lin}


def chip_arrow(tone: str, arrow: str | None = None) -> str | None:
    """LA POINTE D'UNE PASTILLE DE DONNEES : celle que la donnee porte
    ("haut", "bas"), jamais une pointe deduite de sa couleur (None, "" :
    aucune). UNE DONNEE, UNE POINTE (2026-12-11, tour 8, les testeurs : la
    meme reserve « ▲ » verte dans la bulle et « ▼ » rouge sur la fiche ;
    « ▼ 10 sem. (ici 12) » sur la carte « Un hiver terrible », « ▲ » dans
    sa bulle : la bulle dessinait la pointe de la couleur, la carte celle de
    la donnee). La couleur dit si c'est bien ; la pointe, ou va le nombre."""
    return arrow or None


def data_chip_w(label: str, tone: str = "neutre", icon_key: str | None = None, role: str = "mini_gras", arrow: str | None = None) -> int:
    """La largeur d'une pastille de donnees (data_chip)."""
    return font(role).size(label)[0] + 14 + (16 if icon_key else 0) + (11 if chip_arrow(tone, arrow) else 0)


def data_chip(surf, x: int, y: int, label: str, tone: str = "neutre", icon_key: str | None = None, role: str = "mini_gras", arrow: str | None = None) -> int:
    """UNE DONNEE, PAS UNE PHRASE (2026-12-09, tour 6 : la bulle des vivres
    etait un pave de sept lignes) : son icone, une pointe si elle monte ou
    descend (chip_arrow : celle de la donnee, sinon celle de son sens), son
    nombre ; teintee de son sens. Rend sa largeur."""
    f = font(role)
    color = DATA_TONES.get(tone, C.lin)
    w = data_chip_w(label, tone, icon_key, role, arrow)
    h = f.get_height() + 4
    poly = chamfer((x, y, w, h), 3)
    pygame.draw.polygon(surf, _mix(C.charbon, color, 0.22 if tone != "neutre" else 0.10), poly)
    pygame.draw.polygon(surf, color if tone != "neutre" else _mix(color, C.charbon, 0.45), poly, 1)
    tx = x + 7
    if icon_key:
        surf.blit(icon(icon_key, 13, color), (tx - 1, y + (h - 13) // 2))
        tx += 16
    point = chip_arrow(tone, arrow)
    if point:
        _arrow(surf, tx, y + (h - 6) // 2, point == "haut", color)
        tx += 11
    surf.blit(f.render(label, True, _mix(color, C.os, 0.45 if tone != "neutre" else 0.0)), (tx, y + 2))
    return w


def _effect_layout(chips, x: int, y: int, width: int, role: str, rows: int):
    """La place de chaque pastille d'une rangee (effect_row) : (poses
    [(pastille, x, y, largeur permise)], cadres des groupes [(x0, y, x1)],
    la pastille "+N..." ((x, y, texte, reste) ou None), lignes prises).
    LES CHANCES GROUPEES AVEC LEUR EFFET (2026-12-10, septieme tour, le
    testeur : « 50 % | rien de plus | 50 % | attachement -10 » se lisait
    mal) : une pastille de chance (sens "chance") ouvre un groupe, ses
    effets la suivent, serres, dans un cadre ; un groupe passe entier a la
    ligne s'il y tient."""
    f = font(role)
    h = f.get_height() + 5
    items = [c for c in chips if c and c[0]]
    groups = []
    for item in items:
        if item[1] == "chance" or not groups:
            groups.append([item])
        else:
            groups[-1].append(item)

    def w_of(item):
        return f.size(item[0])[0] + 14 + _chip_marks(item, item[1])[3]

    placed, frames = [], []
    cx, cy, line = x, y, 1
    done = 0
    for group in groups:
        framed = group[0][1] == "chance"
        pad, gap = (4, 3) if framed else (0, 5)
        gw = sum(w_of(it) for it in group) + gap * (len(group) - 1) + 2 * pad
        if cx > x and cx + gw > x + width and line < rows and gw <= width:
            cx, cy, line = x, cy + h + 4, line + 1
        start = cx
        cx += pad
        for item in group:
            need = w_of(item)
            if cx > x + pad and cx + need > x + width:
                if line >= rows:
                    if framed and cx - gap > start + pad:
                        frames.append((start, cy, cx - gap + pad))
                    left = [lab for lab, _t in items[done:]]
                    more = f"+{len(left)}…" if len(left) > 1 else "…"
                    return placed, frames, (cx, cy, more, " · ".join(left)), line
                if framed:
                    frames.append((start, cy, cx - gap + pad))
                cx, cy, line = x, cy + h + 4, line + 1
                start = cx
                cx += pad
            placed.append((item, cx, cy, x + width - cx))
            done += 1
            cx += min(need, x + width - cx) + gap
        if framed:
            frames.append((start, cy, cx - gap + pad))
        if framed:
            cx += pad - gap + 8
    return placed, frames, None, line


def effect_lines(chips, width: int, role: str = "mini_gras") -> int:
    """Combien de lignes prend une rangee de pastilles entiere."""
    return _effect_layout(chips, 0, 0, width, role, 99)[3]


def effect_row(surf, chips, x: int, y: int, width: int, role: str = "mini_gras", rows: int = 1) -> int:
    """Des pastilles a la suite (texte, sens) ; a la ligne s'il le faut,
    `rows` lignes au plus (la derniere pastille est coupee, jamais perdue en
    silence) ; les chances groupees avec leurs effets (_effect_layout). Rend
    la hauteur prise."""
    f = font(role)
    h = f.get_height() + 5
    placed, frames, more, lines = _effect_layout(chips, x, y, width, role, rows)
    for x0, fy, x1 in frames:
        poly = chamfer((x0, fy - 2, x1 - x0, h + 4), 4)
        pygame.draw.polygon(surf, _mix(C.charbon, C.ocre_jaune, 0.08), poly)
        pygame.draw.polygon(surf, _mix(C.ocre_jaune, C.charbon, 0.62), poly, 1)
    for item, cx, cy, room in placed:
        effect_chip(surf, cx, cy, item[0], item[1], role, max_w=room, item=item)
    if more is not None:
        mx_, my_, label, rest = more
        mw = effect_chip(surf, mx_, my_, label, "neutre", role)
        # Ce qui ne tient pas se lit au survol de la pastille "+N…".
        cut_at(surf, (mx_, my_, mw, h), rest)
    return lines * (h + 4)


def gauge(surf, rect, frac: float, label: str, value: str, color, note: str = "", note_color=None) -> None:
    """Une jauge nommee (la fiche d'une unite) : le nom au-dessus a gauche,
    la valeur a droite, la rainure remplie dessous ; une note sous la valeur."""
    x, y, w, h = (int(v) for v in rect)
    text(surf, label, "etiquette", C.cendre, (x, y))
    vf = font("petit_gras")
    vw = vf.size(value)[0]
    surf.blit(vf.render(value, True, color), (x + w - vw, y - 2))
    bar(surf, (x, y + 19, w, 9), frac, color)
    if note:
        text(surf, note, "mini", note_color or C.cendre, (x, y + 31), w)


def _chip_point(chip_) -> str | None:
    """La pointe que porte une pastille d'une rangee (icone, texte, sens[,
    pointe]) : la quatrieme valeur, sinon None (celle de son sens)."""
    return chip_[3] if len(chip_) > 3 else None


def _tip_rows(lines, width: int) -> list:
    """Les rangees d'une bulle (tooltip) : [(texte, couleur, police ou None,
    pastilles ou None)]."""
    rows = []
    for item in lines:
        txt, col = item[0], item[1]
        role = item[2] if len(item) > 2 else "petit"
        chips = getattr(txt, "chips", None) if role == "pastilles" else None
        if chips:
            # Une rangee de pastilles : (texte lu, couleur, None, pastilles).
            line, used = [], 0
            for chip_ in chips:
                cw = data_chip_w(chip_[1], chip_[2], chip_[0], arrow=_chip_point(chip_)) + 6
                # La rangee tient dans la bulle (ses bords : 13 px de chaque
                # cote), sans l'ecart apres la derniere pastille.
                if line and used + cw - 6 > width - 26:
                    rows.append((" · ".join(c[1] for c in line), col, None, line))
                    line, used = [], 0
                line.append(chip_)
                used += cw
            if line:
                rows.append((" · ".join(c[1] for c in line), col, None, line))
            continue
        f = font("mini" if role == "pastilles" else role)
        for part in wrap(f, txt, width - 24):
            rows.append((part, col, f, None))
    return rows


def _tip_row_h(row) -> int:
    return font("mini_gras").get_height() + 4 + 3 if row[3] else row[2].get_height() + 1


def _tip_row_w(row) -> int:
    if row[3]:
        return sum(data_chip_w(c[1], c[2], c[0], arrow=_chip_point(c)) + 6 for c in row[3]) - 6
    return row[2].size(row[0])[0]


def tip_size(lines, width: int = 360, terms: bool = True) -> tuple[int, int]:
    """La taille (largeur, hauteur) qu'aurait la bulle de ces lignes
    (tooltip, sans la dessiner) : pour choisir sa place avant (la fiche du
    moteur, F3, render.Renderer.draw_engine)."""
    rows = _tip_rows(with_terms(lines) if terms else lines, width)
    if not rows:
        return (0, 0)
    return (min(width, max(_tip_row_w(r) for r in rows) + 26), sum(_tip_row_h(r) for r in rows) + 14)


# UNE BULLE SE LIT D'UN COUP D'OEIL (2026-12-20, le joueur : « les pop up et
# interface de description prennent trop de place ») : TIP_ROWS lignes au plus.
# Les definitions du lexique s'en vont d'abord, puis les dernieres lignes (pas
# celle du clic, en orange) ; ALT TENU, tout revient (detail), et la derniere
# ligne le dit. Rien ne se perd.
TIP_ROWS = 6
MORE_ROW = "Alt : la suite"


def detail() -> bool:
    """Alt tenu : les bulles disent tout (la bulle du sol aussi)."""
    try:
        return bool(pygame.key.get_mods() & pygame.KMOD_ALT)
    except pygame.error:
        return False


def more(rows, extra) -> list:
    """Les lignes d'une bulle : l'essentiel ; extra, le detail, Alt tenu
    (sinon une ligne dit qu'il y en a un)."""
    extra = list(extra)
    if not extra:
        return list(rows)
    if detail():
        return list(rows) + extra
    return list(rows) + [(MORE_ROW, C.cendre, "mini")]


def _short_rows(lines, width: int, terms: bool, most: int | None) -> list:
    """Les rangees d'une bulle (_tip_rows), `most` au plus sans Alt."""
    rows = _tip_rows(with_terms(lines) if terms else lines, width)
    if most is None or len(rows) <= most or detail():
        return rows
    if any(item[0] == MORE_ROW for item in lines):
        return _tip_rows(lines, width)
    hint = _tip_rows([(MORE_ROW, C.cendre, "mini")], width)
    plain = _tip_rows(lines, width)
    if len(plain) <= most:
        # Ses lignes a elle tiennent toutes : seules les definitions s'en vont.
        # Six lignes justes : « Alt : la suite » ne prend pas la place de la
        # derniere, le geste a faire (2026-12-21, joue).
        return plain + hint if len(plain) < most else plain
    last = plain[-1:] if plain[-1][1] == C.braise else []
    kept = plain[: most - 1 - len(last)]
    said = kept[-1][0]
    if kept[-1][3] is None and said[-1:] not in ".!?…":
        # Une phrase coupee au milieu le montre.
        kept[-1] = (said.rstrip(" ,;:") + "…", *kept[-1][1:])
    return kept + last + hint


def tooltip(surf, lines, x: int, y: int, width: int = 360, avoid=None, near=None, shun=(), keep=(), top: int = 4, terms: bool | None = None, hard=(), whole=None, most: int | None = TIP_ROWS) -> tuple | None:
    """lines : [(texte, couleur)] ou [(texte, couleur, role)] ; le role
    "pastilles" : une rangee de donnees (texte.chips : [(icone, texte, sens[,
    pointe])],
    data_chip ; a la ligne si elle ne tient pas). avoid : un
    rectangle (le bouton survole) que la fiche ne doit jamais cacher.
    near : la souris (mx, my) d'une fiche de la carte : elle se place par
    place_near (jamais sur la souris ; ni sur keep, ni sur shun s'il y a
    mieux), x et y ne comptent plus. terms : la bulle finit par la
    definition des mots du lexique qu'elle contient (par defaut : oui, sauf
    pour une fiche de la carte, qui reste courte). whole : la dalle dont la
    chose fait partie (la fiche de la bande, la colonne de gauche) : la
    bulle se pose a cote d'elle, a la hauteur de la souris, et ne couvre
    rien d'elle s'il y a une place (_beside_whole). most : ses lignes au plus,
    sans Alt (TIP_ROWS ; None : toutes). Rend le rectangle dessine."""
    if terms is None:
        terms = near is None
    rows = _short_rows(lines, width, terms, most)
    if not rows:
        return
    if avoid is not None and tips_held(tuple(row[0] for row in rows)):
        # La souris n'a pas bouge depuis que l'ecran a change sous elle, ou
        # depuis le clic sur ce que la bulle redirait (hold_tips, same).
        return None
    _row_h, _row_w = _tip_row_h, _tip_row_w
    h = sum(_row_h(row) for row in rows) + 14
    w = min(width, max(_row_w(row) for row in rows) + 26)
    sw, sh = surf.get_size()
    if near is not None:
        x, y = place_near(w, h, near[0], near[1], sw, sh, shun, keep, top, hard, MAP_CARD_BOTTOM)
    else:
        x = max(4, min(x, sw - w - 4))
        y = max(4, min(y, sh - h - 4))
    if avoid is not None:
        x, y = _beside(avoid, w, h, sw, sh, x, y)
        # COLLEE A LA SOURIS (2026-12-10, septieme tour : des bulles a 230 et
        # 270 pixels, posees au bout d'une ligne large, la jauge, l'alerte de
        # la colonne, un filtre du journal) : la souris sur ce qu'elle
        # explique (avoid), une bulle posee loin d'elle se pose pres d'elle,
        # a cote de la chose, du cote ou elle tient.
        mx, my = pygame.mouse.get_pos()
        if near is None and _gap((x, y, w, h), mx, my) > NEAR_MOUSE and avoid[0] - 2 <= mx <= avoid[0] + avoid[2] + 2 and avoid[1] - 2 <= my <= avoid[1] + avoid[3] + 2:
            px, py = _beside(avoid, w, h, sw, sh, max(4, min(mx + 16, sw - w - 4)), max(4, min(my + 18, sh - h - 4)))
            if _gap((px, py, w, h), mx, my) < _gap((x, y, w, h), mx, my):
                x, y = px, py
            if _gap((x, y, w, h), mx, my) > NEAR_MOUSE:
                # Une chose grande (une etape du chemin de quatre lignes, la
                # souris a son haut : la bulle a 114 pixels, sous elle) : a
                # cote d'elle, rien n'est pres de la souris. La bulle se pose
                # a la souris (jamais dessus) et couvre un peu de la chose,
                # dont elle dit le detail (2026-12-10, joue).
                x, y = place_near(w, h, mx, my, sw, sh)
        # NI SUR UNE AUTRE DALLE NI SUR VOS BANDES, S'IL Y A UNE PLACE PRES DE LA
        # SOURIS (2026-12-12, tour 8 ter : la bulle « Fonder le village [V] »
        # couvrait la fiche de la bande, celle d'un bouton de vitesse la fiche
        # du moteur) : set_slabs, _off_slabs.
        x, y = _off_slabs((x, y, w, h), avoid, sw, sh, whole)
    if whole is not None and whole[2] > 0 and (y < top - 8 or overlap((x, y, w, h), whole) > (overlap((x, y, w, h), avoid) if avoid else 0)):
        # Elle couvre autre chose de la dalle que ce qu'elle explique, ou la
        # barre du haut (2026-12-20, joue : la fiche de la bande posee en
        # haut, la bulle de son titre etait sur la date).
        x, y = _beside_whole((x, y, w, h), whole, sw, sh, top)
    panel(surf, (x, y, w, h), "infobulle")
    pygame.draw.line(surf, C.braise, (x + 3, y + 6), (x + 3, y + h - 7), 2)
    yy = y + 7
    for row in rows:
        t, c, f, chips = row
        if chips:
            cx = x + 13
            for chip_ in chips:
                cx += data_chip(surf, cx, yy + 1, chip_[1], chip_[2], chip_[0], arrow=_chip_point(chip_)) + 6
        else:
            surf.blit(f.render(t, True, c), (x + 13, yy))
        yy += _row_h(row)
    note_tip((x, y, w, h))
    drawn = _FRAME.setdefault("tips", [])
    if len(drawn) >= 32:
        del drawn[:16]
    drawn.append(((x, y, w, h), [row[0] for row in rows]))
    return (x, y, w, h)


def fit_clauses(font, text: str, width: int) -> str:
    """Une phrase sur une ligne de `width` pixels : entiere si elle tient ;
    sinon sans ses dernieres precisions (apres la derniere virgule, ou entre
    parentheses), l'une apres l'autre, et un point ; coupee (fit) en
    dernier recours."""
    text = text.strip()
    while font.size(text)[0] > width:
        body = text.rstrip(" .")
        cut = max(_cut_at(body, mark) for mark in (", ", " (", " ; "))
        if cut <= 0:
            return fit(font, text, width)
        text = body[:cut].rstrip(" ,;:") + "."
    return text


def _cut_at(body: str, mark: str) -> int:
    """La derniere place de `mark` ou l'on peut couper cette phrase : hors
    d'une parenthese ouverte (-1 : aucune)."""
    cut = body.rfind(mark)
    while cut > 0 and body.count("(", 0, cut) > body.count(")", 0, cut):
        cut = body.rfind(mark, 0, cut)
    return cut


def fit_wrap(font, text: str, width: int, rows: int = 2) -> list[str]:
    """Une phrase en `rows` lignes de `width` pixels au plus (une bulle courte :
    2026-12-20) : entiere si elle tient ; sinon sans ses dernieres precisions
    (comme fit_clauses : une phrase, une proposition, une parenthese) ; la
    derniere ligne coupee (fit) en dernier recours."""
    text = text.strip()
    while True:
        lines = wrap(font, text, width)
        if len(lines) <= rows:
            return lines
        # (jamais dans une parenthese ouverte : 2026-12-25, le deuxieme joueur
        # neuf : « scindez-le en quatre (Scinder. »)
        body = text.rstrip(" .")
        cut = max(_cut_at(body, mark) for mark in (", ", " (", " ; ", ". "))
        if cut <= 0:
            return lines[: rows - 1] + [fit(font, " ".join(lines[rows - 1:]), width)]
        text = body[:cut].rstrip(" ,;:.") + "."


def fit_list(font, head: str, names: list, width: int) -> str:
    """UNE LISTE SUR UNE LIGNE QUI SE LIT (2026-12-12, tour 8 ter, le testeur
    B : « Ouvre : Pistes et repères, Récits autour du feu, P… » sur la carte
    du grand tournant) : head puis autant de noms entiers qu'il en tient,
    puis « et 2 autres » ; jamais un nom coupe (le premier seul trop long :
    fit, en dernier recours)."""
    names = [str(n) for n in names]

    def more(n: int) -> str:
        return f" et {n} autre{'s' if n > 1 else ''}" if n else ""

    shown: list = []
    for k, name in enumerate(names):
        rest = len(names) - k - 1
        if font.size(head + ", ".join(shown + [name]) + more(rest))[0] <= width:
            shown.append(name)
            continue
        if not shown:
            return fit(font, head + name + more(rest), width)
        return head + ", ".join(shown) + more(len(names) - len(shown))
    return head + ", ".join(shown)


_STILL: dict = {"at": None, "px": 6, "same": None}


def hold_tips(pos, px: int = 6, same=None) -> None:
    """UNE SOURIS QUI N'A RIEN VISE (2026-12-12, tour 8 ter) : la partie
    s'ouvre sous elle (app.play). Tant qu'elle n'a pas bouge de px pixels
    depuis pos, aucune bulle d'une chose survolee (tooltip, avoid) ne s'ouvre
    (tips_held) ; elle bouge : c'est fini. same (tour 8 quater, un clic :
    Play._on_event) : seulement les bulles qui rediraient ce qui etait a
    l'ecran au clic (leurs lignes, tips_seen) ; une bulle qui dit autre chose
    (le repere d'une bande, choisie par ce clic : « Clic ou Tab : y aller »)
    s'ouvre."""
    _STILL["at"], _STILL["px"] = (tuple(pos) if pos is not None else None), px
    _STILL["same"] = None if same is None else {tuple(k) for k in same}


def tips_held(key=None) -> bool:
    """Les bulles attendent-elles que la souris bouge (hold_tips) ? key :
    les lignes de la bulle qui voudrait s'ouvrir."""
    at = _STILL["at"]
    if at is None:
        return False
    mx, my = pygame.mouse.get_pos()
    if abs(mx - at[0]) + abs(my - at[1]) > _STILL["px"]:
        _STILL["at"] = None
        return False
    same = _STILL.get("same")
    if same is not None and key is not None and tuple(key) not in same:
        return False
    return True


def set_slabs(rects) -> None:
    """LES DALLES DE L'IMAGE (2026-12-12, tour 8 ter, les deux testeurs : une
    bulle ou un bandeau se posait sur ce qu'il fallait lire a cote, la fiche
    de la bande, la fiche du moteur, une ligne du chemin, la bande choisie) :
    ce qui se lit a l'ecran (la fiche de la bande, la colonne de gauche, les
    nouvelles, les panneaux, la fiche du moteur) et vos bandes, poses par
    render.Renderer en debut d'image (ceux de l'image d'avant). Une bulle
    posee a cote de ce qu'elle explique (tooltip, avoid) ne s'y pose pas s'il
    y a une place pres de la souris (_off_slabs) ; end_frame les oublie."""
    _FRAME["slabs"] = [tuple(int(v) for v in r) for r in rects if r and len(r) == 4 and r[2] > 0 and r[3] > 0]


def slabs() -> list:
    """Les dalles de l'image en cours (set_slabs)."""
    return list(_FRAME.get("slabs") or ())


def _holds(slab, rect) -> bool:
    """La dalle porte ce rectangle (son milieu est dedans) : c'est la
    sienne (une ligne de la colonne, un bouton de la fiche)."""
    cx, cy = rect[0] + rect[2] / 2, rect[1] + rect[3] / 2
    return slab[0] <= cx <= slab[0] + slab[2] and slab[1] <= cy <= slab[1] + slab[3]


def free_spot(boxes, owner=None, others=None):
    """LA PREMIERE PLACE LIBRE parmi des places voulues (dans l'ordre) : celle
    qui ne couvre aucune dalle de l'image (set_slabs ; sauf owner, la dalle a
    qui elle appartient, et ce qui la contient) ; aucune : celle qui en
    couvre le moins (la premiere a egalite). Rend (rectangle, couvert)."""
    pool = list(others) if others is not None else slabs()
    if owner is not None:
        pool = [r for r in pool if not _holds(r, owner) and tuple(r) != tuple(owner)]
    best = None
    for i, box in enumerate(boxes):
        hidden = sum(overlap(box, r) for r in pool)
        if not hidden:
            return box, 0
        if best is None or hidden < best[0]:
            best = (hidden, box)
    return (best[1], best[0]) if best else (None, 0)


def _beside_whole(box, whole, sw: int, sh: int, top: int) -> tuple[int, int]:
    """UNE DALLE SE LIT EN ENTIER (2026-12-12, tour 8 quater, les deux
    testeurs : la bulle de la jauge des vivres posee sur le titre de la fiche
    (« Bande · 40 personnes ») ; la bulle d'une alerte sur les alertes du
    dessous, la carte libre a droite). La bulle d'une chose de la dalle
    `whole` (la fiche, la colonne) se pose hors d'elle : a sa droite ou a sa
    gauche a la hauteur de la souris, au-dessus ou dessous a son aplomb ; la
    place libre (sans autre dalle) la plus pres de la souris ; aucune hors de
    l'ecran : la place d'origine."""
    x, y, w, h = box
    mx, my = pygame.mouse.get_pos()
    wx, wy, ww, wh = whole
    level = max(top, min(my - 12, sh - h - 4))
    plumb = max(4, min(mx - w // 2, sw - w - 4))
    others = [r for r in slabs() if not _holds(whole, r)]
    best = None
    for px, py in ((wx + ww + 8, level), (wx - w - 8, level), (plumb, wy - h - 8), (plumb, wy + wh + 8)):
        if px < 4 or px + w > sw - 4 or py < top or py + h > sh - 4:
            continue
        cand = (px, py, w, h)
        if overlap(cand, whole):
            continue
        hidden = sum(overlap(cand, r) for r in others)
        score = (hidden > 0, _gap(cand, mx, my), hidden)
        if best is None or score < best[0]:
            best = (score, px, py)
    return (best[1], best[2]) if best is not None else (x, y)


def _off_slabs(box, avoid, sw: int, sh: int, whole=None) -> tuple[int, int]:
    """Une bulle posee a cote de ce qu'elle explique (avoid) qui couvre une
    dalle de l'image (set_slabs : une autre que celle qui porte avoid, ou
    une de vos bandes) : une autre place a cote d'avoid (a droite, a gauche,
    au-dessus, dessous, glissee le long de lui), PRES DE LA SOURIS (NEAR_MOUSE)
    et libre, la plus pres de la souris ; sans place libre, celle qui en
    couvre le moins (moins que la place d'origine). Aucune : l'origine."""
    x, y, w, h = box
    pool = [r for r in slabs() if not _holds(r, avoid)]
    first = sum(overlap(box, r) for r in pool)
    if not pool or not first:
        return x, y
    mx, my = pygame.mouse.get_pos()
    ax, ay, aw, ah = avoid
    spots = []
    for k in range(0, h + 1, 12):
        for yy in (my - k, my - h + k):
            spots += [(ax + aw + 8, yy), (ax - w - 8, yy)]
    for k in range(0, w + 1, 12):
        for xx in (mx - k, mx - w + k):
            spots += [(xx, ay - h - 8), (xx, ay + ah + 8)]
    best = None
    for px, py in spots:
        if px < 4 or py < 4 or px + w > sw - 4 or py + h > sh - 4:
            continue
        cand = (px, py, w, h)
        if overlap(cand, avoid) or (px <= mx < px + w and py <= my < py + h):
            continue
        if whole is not None and overlap(cand, whole) > overlap(cand, avoid):
            continue
        gap = _gap(cand, mx, my)
        # A COTE DE LA CHOSE, A LA HAUTEUR DE LA SOURIS (2026-12-12, tour 8
        # quater, le testeur B : la bulle d'une alerte, tiree pres de la
        # souris, se posait sur les alertes du dessous, la carte libre a
        # droite) : juste a droite ou a gauche de ce qu'elle explique, a la
        # hauteur de la souris posee dessus, elle est pres de ce qu'on
        # regarde, meme si la chose est large (une ligne de la colonne).
        level = py <= my <= py + h and ax <= mx <= ax + aw and px in (ax + aw + 8, ax - w - 8)
        if gap > NEAR_MOUSE and not level:
            continue
        # Libre d'abord ; sinon celle qui en couvre le moins (moins que la
        # place d'origine), la plus pres de la souris.
        hidden = sum(overlap(cand, r) for r in pool)
        if hidden >= first:
            continue
        score = (hidden, gap, abs(px - x) + abs(py - y))
        if best is None or score < best[0]:
            best = (score, px, py)
    return (best[1], best[2]) if best is not None else (x, y)


def tips_seen() -> list:
    """Les bulles de la derniere image affichee : [(rectangle, lignes)]
    (les tests lisent ce que la souris a fait ouvrir)."""
    return list(_FRAME.get("seen", []))


def with_terms(lines) -> list:
    """Les lignes d'une bulle, suivies de la definition des mots du lexique
    qu'elles contiennent (deux au plus ; pas une definition deja la)."""
    lines = list(lines)
    found: list = []
    for item in lines:
        for k in terms_in(item[0]):
            if k not in found:
                found.append(k)
    if not found:
        return lines
    have = " ".join(str(item[0]) for item in lines)
    # D'un coup d'oeil (lexique.brief : une ligne chacune ; 2026-12-10,
    # septieme tour) ; la definition entiere au survol du mot (cut_at).
    extra = [(lexique.brief(k), C.cendre, "mini") for k in found[:2]]
    extra = [row for row in extra if row[0] not in have]
    return lines + extra if extra else lines


def overlap(a, b) -> int:
    """L'aire commune de deux rectangles (x, y, w, h) ; 0 s'ils ne se touchent pas."""
    if not a or not b:
        return 0
    w = min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])
    h = min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])
    return w * h if w > 0 and h > 0 else 0


def place_near(w: int, h: int, mx: int, my: int, sw: int, sh: int, shun=(), keep=(), top: int = 4, hard=(), bottom: int = 4) -> tuple[int, int]:
    """LA PLACE D'UNE FICHE PRES DE LA SOURIS (2026-12-03, les testeurs : la
    fiche d'une case passait par-dessus le panneau de la bande et cachait sa
    colonne Attachement ; apres un glisser, la fiche "Eau" s'ouvrait juste
    sur la bande). Quatre places autour de la souris (a droite et dessous,
    a gauche et dessous, a droite et dessus, a gauche et dessus), chacune
    gardee dans l'ecran ; la fiche ne couvre JAMAIS la souris ; puis celle
    qui cache le moins ce qu'on regarde (keep : vos bandes), puis le moins
    des panneaux (shun), puis la premiere.

    hard (2026-12-08, troisieme tour, un testeur : la fiche d'un lieu
    recouvrait la fiche de la bande, quatre fois en dix minutes, et la fiche
    du tutoriel) : ce qu'elle ne couvre JAMAIS s'il existe une place libre,
    avant meme vos bandes (une bande cachee un instant se voit encore ; la
    fiche de la bande cachee ne se lit plus). Pour en trouver une, des places
    de plus : au-dessus, a gauche et a droite de chacun de ces rectangles,
    pres de la souris. bottom : l'air garde au bas de l'ecran (elle le
    touchait).

    COLLEE A LA SOURIS (2026-12-10, septieme tour, le testeur : avec la
    carte des ressources, la fiche d'un lieu s'ouvrait a 500 pixels de la
    souris, chassee par la legende ; la fiche « Eau » en bas a gauche, la
    souris en bas a droite) : une place a plus de NEAR_MOUSE pixels de la
    souris ne se prend que si aucune n'est plus pres ; pres de la souris,
    elle cache plutot un peu d'un panneau ou d'une bande. Deux places de
    plus : centree sous la souris et au-dessus."""
    gx, gy = 18, 20
    # La souris SUR une bande (un rectangle de keep la contient) : toutes les
    # places pres de la souris la touchaient, et "garder la bande" passait
    # avant "eviter les panneaux" : la fiche couvrait la fiche de la bande ou
    # le chemin du premier village (2026-12-03, le testeur). Les places se
    # prennent alors a cote de ce rectangle : a droite, a gauche, dessous,
    # dessus.
    x0, y0, x1, y1 = mx, my, mx, my
    for r in keep:
        if r and r[0] <= mx < r[0] + r[2] and r[1] <= my < r[1] + r[3]:
            x0, y0 = min(x0, r[0]), min(y0, r[1])
            x1, y1 = max(x1, r[0] + r[2]), max(y1, r[1] + r[3])
    right, left = max(mx + gx, x1 + 6), min(mx - w - gx, x0 - w - 6)
    below, above = max(my + gy, y1 + 6), min(my - h - gy, y0 - h - 6)
    spots = [(right, my + gy), (left, my + gy), (right, my - h - gy), (left, my - h - gy), (mx - w // 2, below), (mx - w // 2, above)]
    hard = [r for r in hard if r and len(r) == 4 and r[2] > 0]
    for r in hard:
        spots += [
            (right, r[1] - h - 8), (left, r[1] - h - 8),
            (r[0] + r[2] + 8, my + gy), (r[0] + r[2] + 8, my - h - gy),
            (r[0] - w - 8, my + gy), (r[0] - w - 8, my - h - gy),
        ]
    # JAMAIS SUR VOS BANDES NI SUR LA FICHE, S'IL Y A UNE PLACE (2026-12-11,
    # tour 8 bis, les deux testeurs : apres un clic, la bulle du lieu couvrait
    # la bande choisie, ou la moitie de sa fiche et ses boutons ; « pres de
    # la souris » passait avant « pas sur la bande »). Des places de plus, a
    # cote de chaque bande et de chaque fiche pres de la souris ; puis, dans
    # l'ordre : une place pres de la souris qui ne couvre ni bande ni fiche,
    # une place libre un peu plus loin (FREE_REACH), une place pres qui en
    # couvre le moins, le reste. Ce qu'on regarde, c'est ce qui touche la
    # souris (look) : une bande ou une fiche plus loin, une place pres peut
    # en cacher un peu (le septieme tour : sinon la fiche part loin).
    near_keep = [r for r in keep if r and _gap(r, mx, my) < FREE_REACH]
    look = [r for r in list(keep) + list(hard) if r and _gap(r, mx, my) <= NEAR_MOUSE]
    for r in near_keep + hard:
        spots += [
            (r[0] + r[2] + 6, min(my + gy, r[1])), (r[0] - w - 6, min(my + gy, r[1])),
            (mx - w // 2, r[1] + r[3] + 6), (mx - w // 2, r[1] - h - 6),
            (mx + gx, r[1] + r[3] + 6), (mx - w - gx, r[1] + r[3] + 6),
            (mx + gx, r[1] - h - 6), (mx - w - gx, r[1] - h - 6),
        ]
    best = None
    for i, (x, y) in enumerate(spots):
        x = max(4, min(x, sw - w - 4))
        y = max(top, min(y, sh - h - bottom))
        box = (x, y, w, h)
        on_mouse = x <= mx < x + w and y <= my < y + h
        gap = _gap(box, mx, my)
        hide_hard = sum(overlap(box, r) for r in hard)
        hide_keep = sum(overlap(box, r) for r in keep)
        free = not hide_hard and not hide_keep
        seen = not any(overlap(box, r) for r in look)
        tier = 0 if seen and gap <= NEAR_MOUSE else (1 if free and gap <= FREE_REACH else (2 if gap <= NEAR_MOUSE else 3))
        score = (on_mouse, tier, hide_hard, hide_keep, sum(overlap(box, r) for r in shun), i)
        if best is None or score < best[0]:
            best = (score, x, y)
    return best[1], best[2]


# Une place libre (ni bande ni fiche) se prend jusqu'a tant de pixels de la
# souris avant une place pres d'elle qui en couvre (place_near).
FREE_REACH = 220


# L'air garde sous une fiche de la carte, au bas de l'ecran (2026-12-08 : elle
# touchait le bord).
MAP_CARD_BOTTOM = 12
# Une bulle s'ouvre a moins de tant de pixels de la souris (place_near,
# _beside ; 2026-12-10, septieme tour : des bulles a 500 pixels).
NEAR_MOUSE = 64


def _gap(box, mx: int, my: int) -> float:
    """La distance de la souris au rectangle (0 dedans)."""
    x, y, w, h = box
    return math.hypot(max(x - mx, mx - x - w, 0), max(y - my, my - y - h, 0))


def _beside(rect, w: int, h: int, sw: int, sh: int, x: int, y: int) -> tuple[int, int]:
    """Une place pour une fiche w x h qui ne recouvre pas rect : la ou elle
    etait (x, y : pres de la souris) si elle ne le touche pas, sinon a
    gauche, a droite, au-dessus ou au-dessous du rectangle : celle qui tient
    dans l'ecran LA PLUS PRES de (x, y). Au-dessus et dessous, a l'abscisse
    voulue ; a gauche et a droite, a la hauteur voulue (2026-12-10, septieme
    tour, le testeur : la bulle d'un age de l'arbre, une banniere de toute la
    largeur, s'ouvrait en haut a droite, la souris en haut a gauche : elle
    s'alignait sur le bord droit du rectangle)."""
    ax, ay, aw, ah = rect

    def clear(px, py):
        return px + w <= ax or px >= ax + aw or py + h <= ay or py >= ay + ah

    if clear(x, y):
        return x, y
    cx = max(4, min(x, sw - w - 4))
    cy = max(4, min(y, sh - h - 4))
    tries = ((ax - w - 8, cy), (ax + aw + 8, cy), (cx, ay - h - 8), (cx, ay + ah + 8))
    ok = [(px, py) for px, py in tries if 4 <= px and px + w <= sw - 4 and 4 <= py and py + h <= sh - 4 and clear(px, py)]
    if not ok:
        return x, y
    # La plus proche du point voulu (la souris, a peu pres) : le bord de la
    # bulle, pas son coin (au-dessus d'une banniere, son coin est loin, son
    # bord tout pres).
    return min(ok, key=lambda p: _gap((p[0], p[1], w, h), x, y))


def backdrop(surf, rect) -> None:
    """Le fond de nuit sous un grand ecran (layout.backdrop_rect ; 2026-12-02,
    un testeur : une bande de carte restait visible entre la barre du haut et
    la fenetre des savoirs, et dans ses marges)."""
    surf.fill(C.nuit, rect)
    occlude(rect)


def flat_veil(surf, rgba: tuple) -> None:
    """Un voile uni sur tout l'ecran (la fenetre de creation du peuple, le
    salon) : fait une fois par taille d'ecran, pas a chaque image (1536 x 864
    pixels a allouer et remplir coutaient chaque fois)."""
    w, h = surf.get_size()
    _CUTS.clear()  # ce qui est dessous ne se lit plus
    key = ("voile uni", w, h, tuple(rgba))
    v = _PANELS.get(key)
    if v is None:
        v = pygame.Surface((w, h), pygame.SRCALPHA)
        v.fill(rgba)
        _PANELS[key] = v
    surf.blit(v, (0, 0))


def veil(surf, alpha: int = 150) -> None:
    """La penombre derriere une fenetre solennelle : un voile uni, plus
    sombre vers les bords (vignettage doux, sans cadre visible)."""
    w, h = surf.get_size()
    _CUTS.clear()  # ce qui est dessous ne se lit plus
    key = ("voile", w, h, alpha)
    v = _PANELS.get(key)
    if v is None:
        small = pygame.Surface((32, 18), pygame.SRCALPHA)
        for yy in range(18):
            for xx in range(32):
                dx, dy = (xx - 15.5) / 16, (yy - 8.5) / 9
                d = min(1.0, (dx * dx + dy * dy) ** 0.5)
                small.set_at((xx, yy), (*C.nuit, int(alpha + (235 - alpha) * d * d * 0.6)))
        v = pygame.transform.smoothscale(small, (w, h))
        _PANELS[key] = v
    surf.blit(v, (0, 0))


_CACHE: dict = {}


def _lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def _gradient_card(w: int, h: int, top, bot, radius: int) -> pygame.Surface:
    """Une carte en pierre taillee (theme.chamfer), degrade et grain."""
    key = ("card", w, h, top, bot, radius)
    hit = _CACHE.get(key)
    if hit is not None:
        return hit
    surf = vgradient(w, h, top, bot)
    g = theme.grain(12)
    for gx in range(0, w, g.get_width()):
        for gy in range(0, h, g.get_height()):
            surf.blit(g, (gx, gy))
    mask = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.polygon(mask, (255, 255, 255, 255), theme.chamfer((0, 0, w, h), max(3, min(radius, 10))))
    surf.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    if len(_CACHE) > 400:
        _CACHE.clear()
    _CACHE[key] = surf
    return surf


# --- la preparation (2026-12-02) -------------------------------------------------------------
# La premiere ouverture d'un ecran payait tout ce qui se fait une fois : les
# grains (5 ms chacun), les lettres d'une police neuve (une police froide met
# 1,5 ms a ecrire un nom, une police chaude 0,3), les grandes surfaces (le
# fond des Savoirs, 8 ms). Pendant l'ecran titre, qui attend le joueur,
# prepare_step en fait un peu a chaque image (3 ms au plus) ; ce qui n'est
# pas pret a temps se fait comme avant, a la premiere fois.

# Les polices des ecrans en plus des roles (render_tech, render, render_menu).
PREPARE_FONTS = (
    ("sans", 13), ("sans", 12), ("sans", 11), ("sans", 10), ("sans", 9),
    ("sc-bold", 22), ("sc-bold", 19), ("sc-bold", 18), ("sc-bold", 17), ("sc-bold", 15), ("sc-bold", 13),
    ("sans-bold", 15), ("sans-italic", 17),
)
# Les lettres du jeu (le francais accentue, les chiffres, la ponctuation).
LETTERS = (
    "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
    " .,;:!?'’\"«»()[]/+-–—−·…%×÷=<>~&*#½→‹›"
    "àâäçèéêëîïôöùûüÿœæÀÂÄÇÈÉÊËÎÏÔÖÙÛÜŒÆ"
)
# Les grandes surfaces des ecrans : des fonctions (largeur, hauteur) -> un
# generateur (un `yield` entre deux surfaces), inscrites par leur module
# (render_tech.prepare, render_panels.prepare).
PREPARERS: list = []
_PREP: dict = {}
_WARM: set = set()


def _prepare_tasks(size):
    # Les grains des panneaux, et celui des cartes (_gradient_card).
    for strength in sorted({style[5] for style in PANEL_STYLE.values()} | {12}):
        grain(strength)
        yield
    fonts = sorted({ROLES[role] for role in ROLES if role != "logo"} | set(PREPARE_FONTS))
    for name, pt in fonts:
        if (name, pt) in _WARM:
            continue
        f = font_file(name, pt)
        yield
        for i in range(0, len(LETTERS), 24):
            # Hors de la memoire des textes : on ne garde que les lettres.
            pygame.font.Font.render(f, LETTERS[i:i + 24], True, C.os)
            yield
        _WARM.add((name, pt))
    for prepare in PREPARERS:
        yield from prepare(*size)


def prepare_step(size, budget: float = 0.003) -> bool:
    """Un peu de la preparation (budget secondes au plus) pour un ecran de
    taille size ; True quand tout est pret."""
    size = tuple(size)
    if _PREP.get("done") == size:
        return True
    if _PREP.get("size") != size:
        _PREP.update(size=size, steps=_prepare_tasks(size), done=None)
    steps = _PREP["steps"]
    end = time.perf_counter() + budget
    while True:
        try:
            next(steps)
        except StopIteration:
            _PREP.update(done=size, steps=None)
            return True
        if time.perf_counter() >= end:
            return False
