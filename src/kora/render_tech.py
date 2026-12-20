"""Ecran des savoirs, dans l'esprit de Victoria 3.

Un seul arbre vertical, dessine sur une TOILE qu'on parcourt (voir
layout.tech_panel_layout / tech_world / clamp_cam) : tout n'est pas a
l'ecran ; on glisse a la souris (n'importe quel bouton) ou aux fleches, on
zoome a la molette (autour du curseur) ou aux boutons ; "Recentrer" revient
a la recherche en cours.
  - une banniere par age, avec son chiffre romain et le nom des colonnes ;
  - des cartes de savoir dont le detail suit le zoom : medaillon et nom ;
    puis l'etat (cout, semaines, ce qui manque) ; puis le premier effet ;
  - des liens en courbes douces qui passent dans les couloirs entre les
    cartes (tree_graph.geometry), jamais au travers : dores quand le chemin
    est connu, verts quand il mene a un savoir disponible ;
  - en tete, la recherche en cours ; en bas, la fiche du savoir choisi ;
  - au survol d'une carte, une bulle avec ses premiers effets ;
  - les GRANDS TOURNANTS (turning.py) : de larges cartes sur leur rangee,
    avec leur presence chez vous (une barre) et leur berceau ;
  - les savoirs TIRES (draws.py) : une pastille (leur chance, "?" avant le
    tirage du peuple) ; ABSENTS (ils ne viendront pas) : eteints et barres ;
  - les VOIES de l'age du bronze (tech.VOIES) : un onglet a la couleur
    de la voie (VOIE_COLORS), un "ou" entre les tournants de la fourche
    (_fork) ; l'autre voie FERMEE : eteinte, son etat le dit.
Aucune image : tout est dessine avec pygame (surfaces mises en cache).
"""

from __future__ import annotations

import math

import pygame
import pygame.gfxdraw

from src.kora import draws, fenetres, layout, learning, objectifs, render_numbers, tech, theme, tree_graph, turning
from src.kora.gamestate import shown_between_weeks
from src.kora.layout import TREE_GUTTER, TREE_PAD, TREE_ROW, TREE_TURN_ROW, cam_on, clamp_cam, set_tree_hidden, tech_panel_layout, to_screen  # noqa: F401
from src.kora.theme import C
from src.kora.theme import (  # noqa: F401
    _CACHE,
    _gradient_card,
    _lerp,
)

# La charte (theme.C) : ocre, os, lin, cendre.
GOLD = C.ocre_jaune
GOLD_DIM = C.bois_clair
GOLD_DEEP = C.bois
INK = C.os
SOFT = C.lin
NOTE = C.cendre
GOOD = C.bon
BAD = C.mauvais

STYLE = {
    "connu": {"top": (72, 54, 30), "bot": (48, 35, 21), "edge": C.ocre_jaune, "text": C.os, "icon": C.ocre_jaune},
    "en_cours": {"top": (92, 52, 26), "bot": (60, 33, 18), "edge": C.braise, "text": C.os, "icon": C.braise},
    "disponible": {"top": (32, 58, 54), "bot": (20, 38, 35), "edge": C.savoir, "text": C.os, "icon": C.savoir},
    "attente": {"top": (44, 34, 26), "bot": (31, 24, 19), "edge": C.bois_clair, "text": C.lin, "icon": C.cendre},
    "verrouille": {"top": (28, 22, 18), "bot": (21, 17, 13), "edge": (58, 46, 36), "text": C.cendre, "icon": (92, 80, 68)},
    "absent": {"top": (22, 18, 16), "bot": (17, 14, 12), "edge": (74, 48, 44), "text": (112, 96, 88), "icon": (80, 64, 58)},
    # D'une autre voie que la sienne (l'age du bronze : tech.VOIES).
    "ferme": {"top": (25, 21, 18), "bot": (18, 15, 13), "edge": (86, 72, 58), "text": (118, 104, 90), "icon": (86, 74, 62)},
}
STATE_LABEL = {
    "connu": "Connu",
    "en_cours": "En cours",
    "disponible": "Disponible",
    "attente": "Pas encore",
    "verrouille": "Verrouillé",
    "absent": "Ne viendra pas",
    "ferme": "Autre voie",
}
# La couleur de chaque voie (les cartes de l'age du bronze).
VOIE_COLORS = {"cite": C.terre_cuite, "steppe": C.ocre_jaune}
# (fond des rangees, haut et bas de la banniere, couleur de l'age) : l'ocre
# du feu pour l'age tribal, la terre cuite pour l'age des villages.
ERA_STYLE = (
    ((22, 17, 13), (66, 44, 26), (34, 25, 18), C.ocre_jaune),
    ((24, 16, 13), (80, 40, 28), (40, 22, 16), (226, 132, 96)),
    # L'age du bronze : le metal.
    ((21, 18, 14), (86, 62, 32), (42, 31, 19), (214, 156, 88)),
)
# Une icone par branche de l'arbre (game-icons, theme.ICON_FILES).
BRANCH_ICONS = (
    ("chasse", "baies", "cache", "peche", "froid", "camp", "feu", "gens", "tablette"),
    ("palissade", "ble", "grenier", "pieces", "boeuf", "hutte", "menhir", "commerce", "abaque"),
    ("hache", "riviere", "grenier", "mine", "troupeau", "village", "couronne", "route", "tablette"),
)
MEDAL_STATE = {"connu": "connu", "en_cours": "actif", "disponible": "normal", "attente": "normal", "verrouille": "eteint", "absent": "eteint", "ferme": "eteint"}
# Les grands tournants : leur or.
TURN_GOLD = (236, 196, 110)

ROMAN = ("I", "II", "III", "IV", "V", "VI")
# CE QU'EST UN AGE, au survol de sa banniere (2026-12-08, le testeur : « Age du
# bronze » ne disait rien) : une phrase par age (tech.ERAS), puis ou en est
# votre peuple (_era_words).
ERA_WORDS = (
    "Des bandes qui marchent avec les saisons : la chasse, la cueillette, le feu, les premiers campements.",
    "Les premiers villages : on sème, on garde le grain, on élève des bêtes ; les chefferies naissent.",
    "Le métal et la roue : deux voies, la cité ou la steppe, et une seule se prend.",
)
# La bulle de la recherche (la barre du haut, et dans l'arbre la carte du
# savoir en cours et la ligne « Recherche : ») : learning.research_lines.
RESEARCH_STYLE = {"titre": (C.os, "petit_gras"), "texte": (C.lin, "petit"), "note": (C.cendre, "mini"), "ok": (C.bon, "mini")}


def shown_study(state, tid: int, tech_id: str) -> tuple[float, int]:
    """(l'avancement, de 0 a 1 ; les semaines qui restent) d'un savoir, pris
    entre deux semaines (gamestate.shown_between_weeks ; 2026-12-10, tour 7 :
    tout nombre affiche suit la semaine montree, comme la date ; au milieu
    d'une semaine, l'etude a deja avance) : la barre du haut, l'onglet,
    l'arbre et sa bulle."""
    def make():
        t = tech.TECHS[tech_id]
        done = state.tribes[tid].progress.get(tech_id, 0.0) / t.cost if t.cost else 0.0
        return done, learning.weeks_left(state, tid, tech_id)
    return shown_between_weeks(state, f"etude:{tid}:{tech_id}", make)


def research_tip(state, click: bool = False) -> list:
    """Les lignes de la bulle de la recherche ; click : la barre du haut, ou
    un clic ouvre l'arbre. Prises entre deux semaines (shown_study)."""
    lines = shown_between_weeks(state, f"etude_bulle:{state.viewer}", lambda: learning.research_lines(state, state.viewer))
    rows = [(text, *RESEARCH_STYLE.get(kind, RESEARCH_STYLE["texte"])) for text, kind in lines]
    if not click:
        return rows
    # LA BARRE DU HAUT, EN BREF (2026-12-20) : ce qu'on etudie et quand il
    # vient, ou ce qu'on peut choisir ; la vitesse de la recherche et ses
    # raisons, Alt tenu.
    tribe = state.tribes.get(state.viewer)
    idle = tribe is None or tribe.learning not in tech.TECHS
    head, rest = rows[:2], rows[2:]
    if idle and (line := objectifs.next_line(state, state.viewer)):
        head = rows[:1] + [(line, *RESEARCH_STYLE["texte"])]
    return theme.more(head + [("Clic ou T : l'arbre des savoirs", C.braise, "mini")], rest)


def _era_words(state, era: int) -> list:
    """La bulle d'un age : ce qu'il est, ou en est votre peuple (ses savoirs
    connus de cet age, sans ceux d'une autre voie ni ceux qui ne viendront
    pas), combien de peuples y sont dans le monde."""
    name = tech.ERAS[era][0]
    tip = [(name, INK, "petit_gras")]
    if era < len(ERA_WORDS):
        tip.append((ERA_WORDS[era], C.lin, "mini"))
    tribe = state.tribes.get(state.viewer)
    if tribe is not None:
        age = tech.age_of(tribe)
        mine = [
            t for t in tech.TECHS.values()
            if tech.era_of(t) == era and not tech.closed(tribe, t) and not draws.absent(state, tribe.id, t.id)
        ]
        known = sum(1 for t in mine if t.id in tribe.knowledge)
        if age == era:
            where = "Votre peuple y est."
        elif age > era:
            where = "Votre peuple l'a dépassé."
        else:
            where = "Votre peuple n'y est pas encore : il y entre avec son premier savoir de cet âge."
        tip.append((f"{where} Savoirs connus : {known} sur {len(mine)}.", C.cendre, "mini"))
    n = learning.world_ages(state)[0][era]
    if n:
        tip.append((f"Dans le monde : {n} peuple{'s' if n > 1 else ''} à cet âge.", C.cendre, "mini"))
    return tip


def _fork_words(state) -> list:
    """La bulle du « ou » de la fourche de l'age du bronze (2026-12-08, le
    testeur : le « ou » ne disait rien) : les deux voies, ce que le choix
    ferme, celle que vous avez prise ou celle qui vous va."""
    tip = [("Ou : une seule des deux voies", INK, "petit_gras")]
    # Ce que le choix ferme d'abord : une bulle a six lignes (theme.TIP_ROWS),
    # le reste Alt tenu.
    tip.append(("Adopter le grand tournant de l'une ferme l'autre pour tout l'âge du bronze.", C.lin, "mini"))
    tribe = state.tribes.get(state.viewer)
    if tribe is not None:
        mine = tech.voie_of(tribe)
        if mine:
            tip.append((f"Vous avez pris {tech.VOIES[mine].name.lower()}.", C.cendre, "mini"))
        else:
            pref = learning.preferred_voie(state, tribe)
            tip.append((f"Vos anciens penchent pour {tech.VOIES[pref].name.lower()} : elle va à votre façon de vivre.", C.bon, "mini"))
    for v in tech.VOIES.values():
        tip.append((f"{v.name} : {v.about}", C.lin, "mini"))
    return tip



def _fonts(r):
    return theme.font("titre"), theme.font("h3"), theme.font_file("sc-bold", 18), theme.font_file("sans-bold", 15)


def _era_font(r, name: str, width: int):
    """Le plus grand titre d'age qui tient dans la marge (chaque mot entier)."""
    font = None
    for size in (19, 17, 15, 13):
        font = theme.font_file("sc-bold", size)
        if all(font.size(word)[0] <= width for word in name.split(" ")):
            return font
    return font


def _band(screen, rect, top, bot) -> None:
    x, y, w, h = rect
    for k in range(h):
        pygame.draw.line(screen, _lerp(top, bot, k / max(1, h - 1)), (x, y + k), (x + w - 1, y + k))


def _aacircle(screen, cx, cy, r, color, fill=None) -> None:
    if fill is not None:
        pygame.gfxdraw.filled_circle(screen, cx, cy, r, fill)
    pygame.gfxdraw.aacircle(screen, cx, cy, r, color)


def _wrap(font, text: str, width: int, named: bool = False) -> list[str]:
    """Les lignes d'un texte dans `width` pixels (jamais coupe a une espace
    insecable, avant un % ou une unite : theme.glue). named : mesure d'un
    nom de l'arbre, ses espaces elargies (_name_w)."""
    words = theme.glue(text.split(" "))
    lines: list[str] = []
    cur = ""
    for word in words:
        trial = f"{cur} {word}" if cur else word
        if cur and (_name_w(font, trial) if named else font.size(trial)[0]) > width:
            lines.append(cur)
            cur = word
        else:
            cur = trial
    if cur:
        lines.append(cur)
    return lines or [""]


def _fit(font, text: str, width: int) -> str:
    return theme.fit(font, text, width)


# L'ESPACE ENTRE DEUX MOTS D'UN NOM (2026-12-04, les testeurs : de loin, "les
# noms se collent") : l'espace de la police fait 1 pixel en 9, 2 en 13, et le
# nom resserre la reduisait encore ("Outilsde pierre", "Chasseà l'épieu"). Un
# nom de l'arbre (une carte, un palier, un age) se pose mot a mot, au moins
# NAME_GAP pixels entre deux mots (un quart de la hauteur des lettres) ; s'il
# faut le resserrer, seules les lettres se resserrent.
NAME_GAP = 3


def _gap(font) -> int:
    return max(NAME_GAP, font.size(" ")[0], round(font.get_height() * 0.25))


def _name_w(font, text: str) -> int:
    """La largeur d'un nom pose mot a mot (_gap entre deux mots)."""
    words = [w for w in text.split(" ") if w]
    return sum(font.size(w)[0] for w in words) + _gap(font) * max(0, len(words) - 1)


_NAMES: dict = {}


def _name_surface(font, text: str, color, width: int):
    """(surface, texte montre) d'une ligne de nom : mot a mot, l'espace
    elargie ; resserree (les lettres seules, jusqu'a 75 %) si elle depasse
    `width` ; sinon coupee ("…"). Gardee (bornee)."""
    key = (getattr(font, "token", None) or (font.get_height(), font.size("Mm")[0]), text, tuple(color), int(width))
    hit = _NAMES.get(key)
    if hit is not None:
        return hit
    words = [w for w in text.split(" ") if w]
    gap = _gap(font)
    imgs = [font.render(w, True, color) for w in words]
    letters = sum(i.get_width() for i in imgs)
    gaps = gap * max(0, len(imgs) - 1)
    shown = text
    scale = 1.0
    if width > 0 and letters + gaps > width:
        scale = (width - gaps) / max(1, letters)
        if scale < 0.75 or not _squeezable(font):
            # Trop long meme resserre : coupe, mot a mot, avec "…".
            shown = _fit(font, text, width)
            words = [w for w in shown.split(" ") if w]
            imgs = [font.render(w, True, color) for w in words]
            gaps = gap * max(0, len(imgs) - 1)
            letters = sum(i.get_width() for i in imgs)
            scale = min(1.0, max(0.75, (width - gaps) / max(1, letters))) if _squeezable(font) else 1.0
    h = font.get_height()
    out = pygame.Surface((max(1, int(sum(round(i.get_width() * scale) for i in imgs) + gaps)), h), pygame.SRCALPHA)
    x = 0
    for i in imgs:
        w = max(1, round(i.get_width() * scale))
        piece = i if w == i.get_width() else pygame.transform.smoothscale(i, (w, i.get_height()))
        out.blit(piece, (x, 0))
        x += w + gap
    if len(_NAMES) > 1500:
        _NAMES.clear()
    _NAMES[key] = (out, shown)
    return out, shown


def _blit_fit(screen, font, text: str, color, x: int, y: int, width: int, named: bool = False) -> int:
    """Une ligne qui tient dans `width` : un peu resserree s'il le faut (au
    plus 25 %), sinon coupee avec "…" (la souris dessus la dit entiere :
    theme.cut_at). named : un nom, pose mot a mot (_name_surface). Rend sa
    hauteur."""
    if named:
        surf, shown = _name_surface(font, text, color, width)
    else:
        surf, shown = font.render(text, True, color), text
        if surf.get_width() > width > 0:
            if surf.get_width() * 0.75 <= width and _squeezable(font):
                surf = pygame.transform.smoothscale(surf, (int(width), surf.get_height()))
            else:
                shown = _fit(font, text, width)
                surf = font.render(shown, True, color)
    screen.blit(surf, (x, y))
    rect = (x, y, surf.get_width(), surf.get_height())
    if _RECORD is not None:
        # La toile se peint a part : ses textes coupes se rejouent a chaque
        # image (draw).
        _RECORD.append((shown != text, rect, text))
    elif shown != text:
        theme.cut_at(screen, rect, text)
    else:
        theme.term_at(screen, rect, text)
    return surf.get_height()


def _line_h(font) -> int:
    """L'interligne d'un nom : la police a beaucoup d'air, on la serre."""
    return max(1, int(font.get_height() * 0.88))


# LA PLUS PETITE TAILLE D'UN NOM DE L'ARBRE (2026-12-09, sixieme tour, le
# testeur : « Le dan » pour « Le clan » ; mesure de l'encre des lettres
# voisines dans les noms des savoirs : la police reguliere s'y serre sous 11
# pixels (25 paires qui se touchent a 11, 66 a 10, 82 a 9), et a 9 pixels
# les deux lignes d'un nom se touchaient). Jamais plus petit : un nom qui ne
# tient pas a 11 pixels se coupe (« … » ; la souris dessus le dit entier).
TREE_MIN_PX = 11
# Sous cette taille, un nom ne se resserre plus en largeur (ses lettres se
# toucheraient) : il se coupe.
TREE_SQUEEZE_PX = 12


def SMALL_FONTS() -> list:
    """De loin, le nom d'une carte descend en taille plutot que d'etre coupe,
    jusqu'a TREE_MIN_PX."""
    return [theme.font_file("sans", size) for size in (13, 12, 11) if size >= TREE_MIN_PX]


def _squeezable(font) -> bool:
    """Un nom dans cette police peut-il se resserrer en largeur ?"""
    return getattr(font, "px", TREE_SQUEEZE_PX) >= TREE_SQUEEZE_PX


# Un mot trop long d'un nom de carte se resserre jusqu'a tant (85 %) plutot
# que de faire descendre tout le nom d'une taille (2026-12-03, le testeur :
# "Huttes et campements" ecrit plus petit que ses voisins, pour quelques
# pixels de "campements").
NAME_SQUEEZE = 0.85


# LA TAILLE DES NOMS A UN ZOOM : la plus grande police ou tiennent au moins
# tant (90 %) des noms de l'arbre ; tous les noms partent de celle-la, un nom
# qui n'y tient pas descend seul. De loin, sinon, un nom sur trois etait plus
# petit que ses voisins (2026-12-03, mesure : 57 cas sur 86 noms et 22 zooms).
ZOOM_FONT_SHARE = 0.9
_ZOOM_FONTS: dict = {}


def _zoom_fonts(fonts: list, width: int, height: int) -> list:
    """Les polices a essayer pour un nom de carte a ce zoom (largeur et
    hauteur du nom) : a partir de la plus grande ou tiennent ZOOM_FONT_SHARE
    des noms des savoirs (gardee par taille)."""
    # La cle : ce que sont les polices (jamais leur adresse en memoire).
    key = (tuple((f.get_height(), f.size("Mm")[0]) for f in fonts), width, height)
    start = _ZOOM_FONTS.get(key)
    if start is None:
        names = [t.name for t in tech.TECHS.values() if not t.turning]
        start = len(fonts) - 1
        for i, font in enumerate(fonts):
            fit = sum(1 for n in names if _fits(font, n, width, height))
            if fit >= ZOOM_FONT_SHARE * len(names):
                start = i
                break
        if len(_ZOOM_FONTS) > 256:
            _ZOOM_FONTS.clear()
        _ZOOM_FONTS[key] = start
    return fonts[start:]


def _fits(font, name: str, width: int, height: int) -> bool:
    parts = _wrap(font, name, width, True)
    squeeze = NAME_SQUEEZE if _squeezable(font) else 1.0
    return len(parts) <= 3 and len(parts) * _line_h(font) <= height and all(_name_w(font, p) * squeeze <= width for p in parts)


def _name_block(fonts, name: str, width: int, height: int):
    """(police, lignes) du nom d'une carte : la plus grande police ou il
    tient en trois lignes au plus (deux d'abord), dans la hauteur donnee et
    dans la largeur (un mot long resserre jusqu'a NAME_SQUEEZE : _blit_fit) ;
    sinon la plus petite (les lignes seront resserrees ou coupees). Une
    troisieme ligne plutot qu'une police plus petite : le nom reste a la
    taille de ses voisins (2026-12-03)."""
    for font in fonts:
        if _fits(font, name, width, height):
            return font, _wrap(font, name, width, True)
    font = fonts[-1]
    lines = max(1, min(2, height // max(1, _line_h(font))))
    parts = _wrap(font, name, width, True)
    if len(parts) > lines:
        parts = parts[: lines - 1] + [" ".join(parts[lines - 1:])]
    return font, parts


# --- medaillons : un dessin par branche --------------------------------------------


def _glyph(surf, era: int, col: int, color, s: int) -> None:
    """Dessin de la branche `col` (age `era`) dans une case de s x s."""
    c = s // 2
    w = max(2, s // 9)
    line = pygame.draw.line
    poly = pygame.draw.polygon
    if col == 0 and era == 0:  # epieux croises
        line(surf, color, (s * 0.2, s * 0.85), (s * 0.8, s * 0.2), w)
        line(surf, color, (s * 0.8, s * 0.85), (s * 0.2, s * 0.2), w)
        poly(surf, color, [(s * 0.8, s * 0.08), (s * 0.9, s * 0.28), (s * 0.68, s * 0.24)])
        poly(surf, color, [(s * 0.2, s * 0.08), (s * 0.1, s * 0.28), (s * 0.32, s * 0.24)])
    elif col == 0:  # bouclier
        poly(surf, color, [(s * 0.2, s * 0.18), (s * 0.8, s * 0.18), (s * 0.78, s * 0.55), (c, s * 0.9), (s * 0.22, s * 0.55)], w)
        line(surf, color, (c, s * 0.24), (c, s * 0.8), w)
    elif col == 1:  # epi de ble
        line(surf, color, (c, s * 0.92), (c, s * 0.18), w)
        for k in range(3):
            y = s * (0.3 + 0.18 * k)
            pygame.draw.ellipse(surf, color, (c - s * 0.3, y, s * 0.26, s * 0.14))
            pygame.draw.ellipse(surf, color, (c + s * 0.04, y, s * 0.26, s * 0.14))
        pygame.draw.ellipse(surf, color, (c - s * 0.08, s * 0.08, s * 0.16, s * 0.2))
        if era == 1:
            line(surf, color, (s * 0.12, s * 0.92), (s * 0.88, s * 0.92), w)
    elif col == 2:  # jarre / grenier
        if era == 0:
            pygame.draw.ellipse(surf, color, (s * 0.2, s * 0.32, s * 0.6, s * 0.58), w)
            pygame.draw.rect(surf, color, (s * 0.36, s * 0.14, s * 0.28, s * 0.2), w)
            line(surf, color, (s * 0.28, s * 0.14), (s * 0.72, s * 0.14), w)
        else:
            poly(surf, color, [(s * 0.15, s * 0.42), (c, s * 0.12), (s * 0.85, s * 0.42)], w)
            pygame.draw.rect(surf, color, (s * 0.24, s * 0.42, s * 0.52, s * 0.32), w)
            line(surf, color, (s * 0.3, s * 0.74), (s * 0.3, s * 0.92), w)
            line(surf, color, (s * 0.7, s * 0.74), (s * 0.7, s * 0.92), w)
    elif col == 3:  # poisson
        pygame.draw.ellipse(surf, color, (s * 0.12, s * 0.3, s * 0.56, s * 0.4))
        poly(surf, color, [(s * 0.62, c), (s * 0.92, s * 0.26), (s * 0.92, s * 0.74)])
        pygame.draw.circle(surf, (0, 0, 0, 0), (int(s * 0.28), int(s * 0.46)), max(1, s // 14))
    elif col == 4 and era == 0:  # flocon
        for k in range(3):
            a = math.pi / 3 * k
            dx, dy = math.cos(a) * s * 0.4, math.sin(a) * s * 0.4
            line(surf, color, (c - dx, c - dy), (c + dx, c + dy), w)
        pygame.draw.circle(surf, color, (c, c), max(2, s // 8))
    elif col == 4:  # tete de boeuf
        pygame.draw.ellipse(surf, color, (s * 0.3, s * 0.3, s * 0.4, s * 0.52))
        pygame.draw.arc(surf, color, (s * 0.02, s * 0.08, s * 0.4, s * 0.4), math.pi * 0.9, math.pi * 1.7, w)
        pygame.draw.arc(surf, color, (s * 0.58, s * 0.08, s * 0.4, s * 0.4), -math.pi * 0.7, math.pi * 0.1, w)
    elif col == 5 and era == 0:  # tente
        poly(surf, color, [(c, s * 0.1), (s * 0.1, s * 0.88), (s * 0.9, s * 0.88)], w)
        line(surf, color, (c, s * 0.1), (c, s * 0.88), w)
    elif col == 5:  # maison
        poly(surf, color, [(s * 0.1, s * 0.46), (c, s * 0.12), (s * 0.9, s * 0.46)])
        pygame.draw.rect(surf, color, (s * 0.2, s * 0.46, s * 0.6, s * 0.42), w)
        pygame.draw.rect(surf, color, (s * 0.44, s * 0.62, s * 0.14, s * 0.26))
    elif col == 6 and era == 0:  # flamme
        poly(surf, color, [(c, s * 0.08), (s * 0.78, s * 0.52), (s * 0.7, s * 0.8), (c, s * 0.92), (s * 0.3, s * 0.8), (s * 0.22, s * 0.52)])
    elif col == 6:  # pierres levees
        pygame.draw.rect(surf, color, (s * 0.16, s * 0.3, s * 0.2, s * 0.62), border_radius=2)
        pygame.draw.rect(surf, color, (s * 0.64, s * 0.3, s * 0.2, s * 0.62), border_radius=2)
        pygame.draw.rect(surf, color, (s * 0.08, s * 0.14, s * 0.84, s * 0.14), border_radius=2)
    elif col == 7 and era == 0:  # deux personnes
        for x0 in (0.32, 0.68):
            pygame.draw.circle(surf, color, (int(s * x0), int(s * 0.32)), max(2, s // 7))
            pygame.draw.arc(surf, color, (s * (x0 - 0.2), s * 0.5, s * 0.4, s * 0.5), 0, math.pi, w)
    else:  # echange : deux fleches
        line(surf, color, (s * 0.15, s * 0.35), (s * 0.85, s * 0.35), w)
        poly(surf, color, [(s * 0.85, s * 0.2), (s * 0.98, s * 0.35), (s * 0.85, s * 0.5)])
        line(surf, color, (s * 0.85, s * 0.68), (s * 0.15, s * 0.68), w)
        poly(surf, color, [(s * 0.15, s * 0.53), (s * 0.02, s * 0.68), (s * 0.15, s * 0.83)])


def medallion(era: int, col: int, state: str, radius: int) -> pygame.Surface:
    """Le medaillon d'une branche : son icone, la couleur de son etat."""
    icons = BRANCH_ICONS[min(era, len(BRANCH_ICONS) - 1)]
    ring = C.savoir if state == "disponible" else None
    return theme.medallion(icons[col % len(icons)], radius, MEDAL_STATE.get(state, "normal"), ring)


def prepare(width: int, height: int):
    """La premiere ouverture des Savoirs, faite d'avance (theme.prepare_step,
    pendant l'ecran titre) : le fond de l'ecran, la recherche en cours, la
    fiche du bas, les cartes et les medaillons a l'echelle 1 (la vue s'ouvre
    a cette echelle : focus_cam). Un `yield` entre deux surfaces."""
    frame = layout.tech_panel_frame(width, height, layout.TAB_W + 4)
    _bx, _by, bw, bh = frame["box"]
    for (w, h), top, bot, radius in (
        ((bw, bh), (41, 31, 24), (20, 15, 12), 8),
        (frame["current"][2:], (58, 44, 33), (37, 28, 22), 6),
        (frame["detail"][2:], (42, 32, 25), (26, 20, 15), 8),
    ):
        _gradient_card(w, h, top, bot, radius)
        yield
    for st in STYLE.values():
        _gradient_card(14, 12, st["top"], st["bot"], 3)
        for w, h in ((tree_graph.CARD_W, tree_graph.CARD_H), (tree_graph.TURN_W, tree_graph.TURN_H)):
            _gradient_card(w, h, st["top"], st["bot"], 6)
            yield
    for era in range(len(BRANCH_ICONS)):
        for col in range(len(BRANCH_ICONS[era])):
            for state in STYLE:
                medallion(era, col, state, 17)
            yield


theme.PREPARERS.append(prepare)


def _check(screen, cx, cy, color, r=6) -> None:
    _aacircle(screen, cx, cy, r, GOLD_DEEP, fill=GOLD)
    pygame.draw.lines(screen, (40, 30, 14), False, [(cx - 3, cy), (cx - 1, cy + 3), (cx + 3, cy - 3)], 2)


def _cross(screen, cx, cy, r=5) -> None:
    pygame.draw.line(screen, BAD, (cx - r, cy - r), (cx + r, cy + r), 2)
    pygame.draw.line(screen, BAD, (cx - r, cy + r), (cx + r, cy - r), 2)


def _tick(screen, cx, cy) -> None:
    pygame.draw.lines(screen, GOOD, False, [(cx - 5, cy), (cx - 1, cy + 4), (cx + 6, cy - 5)], 2)


def _lock(screen, cx, cy, color) -> None:
    pygame.draw.rect(screen, color, (cx - 5, cy - 1, 10, 8), border_radius=2)
    pygame.draw.arc(screen, color, (cx - 4, cy - 7, 8, 10), 0, math.pi, 2)


def _ornate_frame(screen, rect) -> None:
    """Le bord d'une fenetre de la charte : bois, fil d'ocre, encoches."""
    x, y, w, h = rect
    pygame.draw.polygon(screen, C.bois, theme.chamfer(rect, 10), 2)
    pygame.draw.polygon(screen, C.ocre_sombre, theme.chamfer((x + 5, y + 5, w - 10, h - 10), 7), 1)
    for cx, cy in ((x + 5, y + 5), (x + w - 6, y + 5), (x + 5, y + h - 6), (x + w - 6, y + h - 6)):
        pygame.draw.polygon(screen, C.ocre, [(cx, cy - 4), (cx + 4, cy), (cx, cy + 4), (cx - 4, cy)])



def _button(screen, font, rect, label: str, on: bool, hover: bool) -> None:
    """Le bouton principal de la charte (ocre plein)."""
    theme.button(screen, rect, label, "principal", on, hover, role="bouton" if rect[3] >= 30 else "bouton_petit")


# --- l'ecran --------------------------------------------------------------------------


def focus_cam(state, width: int, height: int, focus: str | None = None, aside: int = 0) -> tuple:
    """La vue posee sur `focus`, sinon sur le savoir que la fiche montre
    (learning.shown : la recherche en cours, sinon celui que l'objectif
    demande - 2026-12-03, le testeur : "Huttes et campements" hors de
    l'ecran a l'ouverture -, sinon un savoir disponible)."""
    set_tree_hidden(draws.hidden(state))
    lay = tech_panel_layout(width, height, aside=aside)
    if focus is None:
        focus = learning.shown(state, state.viewer, None, objectifs.goal_tech(state))
    # A cote de la fiche du tutoriel (aside), le bord gauche d'abord net :
    # un savoir coupe contre la fiche semble cache par elle (2026-12-10,
    # septieme tour, le testeur, a l'etape 7).
    return framed(cam_on(lay["view"], lay["world"], focus, 1.0), lay["view"], lay["world"], focus, left_first=aside > 0)


FRAME_ZOOMS = (1.0, 0.95, 0.9)


def framed(cam, view, world, focus: str | None, margin: float = 8.0, left_first: bool = False) -> tuple:
    """La vue d'ouverture qui coupe le moins de cartes au bord (2026-12-02,
    un testeur : « Chasse à l'épieu » a moitie hors du cadre a l'ouverture).
    La camera glisse de cote (les deux tiers d'une carte au plus) et, s'il
    le faut, recule un peu (FRAME_ZOOMS : 95 %, 90 %) ; le savoir vise reste
    entier. On garde la vue ou les bords gauche et droit coupent le moins de
    cartes des rangees entieres a l'ecran ; a egalite, la plus proche de
    100 %, celle qui montre le plus de cartes entieres, puis le plus petit
    deplacement. left_first : d'abord aucune carte coupee au bord gauche (la
    vue a cote de la fiche du tutoriel), puis le reste."""
    x0, _y0, z0 = cam
    nodes = list(world["nodes"].values())
    fx = world["nodes"].get(focus) if focus else None
    limit = tree_graph.CARD_W * 0.65
    best = None
    last_z = None
    for k, factor in enumerate(FRAME_ZOOMS):
        base = cam if k == 0 else clamp_cam(cam_on(view, world, focus, z0 * factor), view, world)
        x, y, z = base
        if last_z is not None and z >= last_z - 1e-9:
            break  # le zoom ne recule plus (le plus petit permis)
        last_z = z
        vw, vh = view[2] / z, view[3] / z
        rows = [n for n in nodes if n[1] >= y and n[1] + n[3] <= y + vh] or [n for n in nodes if n[1] < y + vh and n[1] + n[3] > y]
        right = world["size"][0] - vw
        cands = [x]
        for nx, _ny, nw, _nh in rows:
            cands += [nx - margin, nx + nw + margin, nx + nw + margin - vw, nx - margin - vw]
        for cand in cands:
            if cand != x and (abs(cand - x) > limit or cand < 0 or cand > right):
                continue
            if fx is not None and cand != x and (fx[0] < cand or fx[0] + fx[2] > cand + vw):
                continue
            cut = full = left = 0
            for nx, _ny, nw, _nh in rows:
                if nx >= cand and nx + nw <= cand + vw:
                    full += 1
                elif nx < cand + vw and nx + nw > cand:
                    cut += 1
                    left += nx < cand
            score = (left if left_first else 0, cut, k, -full, abs(cand - x), z, cand, y)
            if best is None or score < best:
                best = score
        if best[:2] == (0, 0):
            break
    return clamp_cam((best[6], best[7], best[5]), view, world)


def _status_line(state, tribe, tid: str, st: str) -> tuple[str, tuple]:
    """Une ligne sous le nom : ou en est ce savoir."""
    t = tech.TECHS[tid]
    if st == "absent":
        return draws.short_why(state, state.viewer, tid), STYLE["absent"]["text"]
    if st == "ferme":
        return f"Fermé : vous avez pris {tech.VOIES[tech.voie_of(tribe)].name.lower()}", STYLE["ferme"]["text"]
    if t.turning and st == "connu":
        return "Adopté", STYLE["connu"]["edge"]
    if t.turning and st == "attente":
        pres = turning.presence(tribe, tid)
        if not turning.born(state, tid) and pres <= 0:
            return "Pas encore découvert", STYLE["attente"]["text"]
        gain = turning.monthly_gain(state, state.viewer, tid)
        more = f" · +{gain:g}/mois" if gain > 0 else " · rien ne l'apporte"
        return f"Arrive chez vous : {pres:.0f} %{more}", STYLE["attente"]["text"]
    if t.turning and st == "disponible":
        first = "" if turning.born(state, tid) else " · le premier en sera le berceau"
        return f"Arrivé chez vous · à adopter · {t.cost} pts{first}", STYLE["disponible"]["edge"]
    if st == "connu":
        return "Connu", STYLE["connu"]["edge"]
    if st == "en_cours":
        frac, weeks = shown_study(state, state.viewer, tid)
        done = int(100 * frac) if t.cost else 100
        return f"{done} % · environ {weeks} sem.", STYLE["en_cours"]["edge"]
    if st == "disponible":
        return f"{t.cost} pts · environ {shown_study(state, state.viewer, tid)[1]} sem.", STYLE["disponible"]["edge"]
    if st == "verrouille":
        missing = tech.missing_prereqs(tribe, t)
        more = len(missing) - 2
        text = ("Il faut : " + ", ".join(m.name for m in missing[:2]) + (f" et {more} autre{'s' if more > 1 else ''}" if more > 0 else "")) if missing else "Verrouillé"
        kept = learning.kept_points(state, state.viewer, tid)
        if kept:
            text += f" · {kept} pts gardés"
        if t.turning and turning.presence(tribe, tid) > 0:
            text += f" · chez vous {turning.presence(tribe, tid):.0f} %"
        return text, STYLE["verrouille"]["text"]
    # Un voisin qui sait vous l'apprend (learning.cond_progress, eased).
    eased = bool(learning._neighbors_know(state, state.viewer, tid))
    for cond in t.conds:
        have, need, label = learning.cond_progress(state, tribe, cond, eased)
        if have < need:
            shown = learning.shown_progress(cond, have, need, label)
            return shown, STYLE["attente"]["text"]
    return "Pas encore", STYLE["attente"]["text"]


# LA MARGE DES PALIERS (2026-12-04, les testeurs, l'arbre de 22 a 27 % : "les
# etiquettes des paliers se chevauchent", des noms coupes en silence - "Aube
# du" pour "Aube du neolithique"). Le nom d'un palier et son cout se posaient
# dans une police fixe, deux lignes au plus, alors que la rangee et la marge
# rapetissent avec le zoom. Maintenant l'etiquette se mesure dans SA case (la
# marge, la hauteur de SA rangee) : la plus grande police ou tout tient, puis
# sans le cout, puis coupee ("…") ; jamais hors de sa rangee. De loin, la marge
# prend aussi le vide a gauche de l'arbre. Au survol : ce qu'est le palier.
GUTTER_FONTS = (16, 15, 13, 12, 11)
ERA_FONTS = (19, 17, 15, 13, 12, 11)


def _fit_label(fonts, name: str, extra: str, width: int, height: int):
    """(police, lignes du nom, lignes du cout) d'une etiquette dans width x
    height : la plus grande police ou le nom et le cout tiennent, sinon le
    nom seul ; sinon la plus petite, le nom coupe (sa derniere ligne finira
    par "…" : _blit_fit). Un mot se resserre au plus de 15 %."""
    for font in fonts:
        got = _label_at(font, name, extra, width, height)
        if got is not None:
            return (font,) + got
    font = fonts[-1]
    most = max(1, height // font.get_height())
    parts = _wrap(font, name, width, True)
    if len(parts) > most:
        parts = parts[: most - 1] + [" ".join(parts[most - 1:])]
    return font, parts, []


def _label_at(font, name: str, extra: str, width: int, height: int, need_extra: bool = False):
    """(lignes du nom, lignes du cout) a cette police, le cout s'il tient
    (need_extra : seulement avec lui), ou None."""
    parts = _wrap(font, name, width, True)
    if not all(_name_w(font, p) * NAME_SQUEEZE <= width for p in parts):
        return None
    lh = font.get_height()
    if extra:
        more = _wrap(font, extra, width, True)
        if lh * (len(parts) + len(more)) <= height and all(_name_w(font, p) * NAME_SQUEEZE <= width for p in more):
            return parts, more
    if need_extra and extra:
        return None
    return (parts, []) if lh * len(parts) <= height else None


_GUTTER_START: dict = {}


def _gutter_start(state, fonts, width: int, z: float, heights: dict) -> int:
    """UNE TAILLE PAR ZOOM pour les paliers (comme les noms des cartes) : la
    plus grande police ou tous les paliers tiennent avec leur cout, sinon
    ou tous les noms tiennent ; gardee par largeur et zoom."""
    key = (width, round(z, 4), tech.voie_of(state.tribes[state.viewer]) if state.viewer in state.tribes else "")
    hit = _GUTTER_START.get(key)
    if hit is not None:
        return hit
    labels = [(tech.TIER_NAMES[t], _tier_words(state, t)[0], int(heights[t] * z) - 4) for t in heights]
    start = None
    for need in (True, False):
        for i, font in enumerate(fonts):
            if all(_label_at(font, n, c, width, h, need) is not None for n, c, h in labels):
                start = i
                break
        if start is not None:
            break
    start = len(fonts) - 1 if start is None else start
    if len(_GUTTER_START) > 256:
        _GUTTER_START.clear()
    _GUTTER_START[key] = start
    return start


def _tier_words(state, tier) -> tuple[str, list]:
    """Le cout d'un palier en quelques mots (sous son nom), et sa bulle."""
    name = tech.TIER_NAMES[tier]
    era = next((e for e in tech.ERAS if tier in e[1]), tech.ERAS[0])[0]
    tip = [(name, INK, "petit_gras")]
    if tier in tech.TURNING_TIERS and any(t.voie for t in tech.TECHS.values() if t.tier == tier):
        mine = tech.voie_of(state.tribes[state.viewer]) if state.viewer in state.tribes else ""
        cost = f"vous : {tech.VOIES[mine].short.lower()}" if mine else "une voie à choisir"
        others = " ou ".join(v.name.lower() for v in tech.VOIES.values())
        tip.append((f"Le choix de l'{era.lower()} : {others}. En adopter une ferme l'autre pour tout l'âge.", C.lin, "mini"))
        if mine:
            tip.append((f"Vous avez pris {tech.VOIES[mine].name.lower()}.", C.cendre, "mini"))
    elif tier in tech.TURNING_TIERS:
        cost = "se répandent, s'adoptent"
        tip.append(("Les grands tournants ne s'apprennent pas : ils naissent chez un peuple et se répandent chez ses voisins. Quand l'un est arrivé chez vous, vous pouvez l'adopter.", C.lin, "mini"))
    elif tech.TIER_COST[tier]:
        cost = f"{tech.TIER_COST[tier]} pts"
        tip.append((f"Un palier de l'{era.lower()} : chaque savoir y coûte {tech.TIER_COST[tier]} points de recherche.", C.lin, "mini"))
    else:
        cost = "au départ"
        tip.append(("Ce que votre peuple sait dès le départ.", C.lin, "mini"))
    return cost, tip


def _gutter(r, state, lay, sx, sy, num_font) -> list:
    """Les noms des ages (dans leur banniere) et des paliers (dans la marge
    de gauche), chacun mesure dans sa case (_fit_label). Note ce qu'il a
    ecrit (lay["tiers"], lay["eras"] : les tests lisent l'ecran) ; rend les
    bulles [(rect, lignes)]."""
    screen = r.screen
    world, cam = lay["world"], lay["cam"]
    view = lay["view"]
    vx, vy, vw, vh = view
    z = cam[2]
    rows, heights = world["rows"], world["heights"]
    first = min(n[0] for n in world["nodes"].values()) if world["nodes"] else TREE_PAD + TREE_GUTTER
    # La marge glisse avec l'arbre ; a moitie sortie de la vue, ses noms se
    # serrent dans ce qu'il en reste (jamais un bout de mot coupe au bord).
    left = vx + 6 if sx(0) >= vx else max(vx + 6, sx(TREE_PAD) + 6)
    right = sx(first) - 6
    width = int(right - left)
    fonts = [theme.font_file("sans", s) for s in GUTTER_FONTS]
    if width > 16:
        fonts = fonts[_gutter_start(state, fonts, width, z, heights):]
    tips: list = []
    lay["tiers"], lay["eras"] = {}, {}
    for sec in world["sections"]:
        era = sec["era"]
        era_name, tiers, _branches = tech.ERAS[era]
        accent = ERA_STYLE[era % len(ERA_STYLE)][3]
        _hx, hy, _hw, hh = to_screen(cam, view, sec["head"])
        # Le medaillon de l'age tient dans sa banniere.
        rad = max(5, min(int(14 * min(1.2, z)), int(hh / 2) - 1))
        mcx, mcy = int(left + rad), int(hy + hh / 2)
        _aacircle(screen, mcx, mcy, rad, accent, fill=_lerp(accent, (0, 0, 0), 0.7))
        _aacircle(screen, mcx, mcy, max(3, rad - 3), _lerp(accent, (0, 0, 0), 0.4))
        # Le chiffre romain a empattements (2026-12-10, septieme tour, le
        # testeur : le « I » sans empattement, dans son cercle, se lisait
        # comme un « ! » : une alerte).
        nf = theme.font_file("sc-bold", 17 if rad >= 12 else max(9, 2 * rad - 1))
        num = nf.render(ROMAN[era], True, accent)
        screen.blit(num, (mcx - num.get_width() // 2, mcy - num.get_height() // 2))
        ex = int(left + 2 * rad + 8)
        room = int(right - ex)
        if room > 24 and hh > 9:
            efonts = [theme.font_file("sc-bold", s) for s in ERA_FONTS]
            font, parts, _ = _fit_label(efonts, era_name, "", room, int(hh) - 2)
            lh = font.get_height()
            ty = int(hy + (hh - lh * len(parts)) / 2)
            for part in parts:
                _blit_fit(screen, font, part, accent, ex, ty, room, True)
                ty += lh
            lay["eras"][era] = (font.get_height(), parts, (ex, int(hy), room, int(hh)))
        # Sa banniere, toute la largeur de la vue : la bulle de l'age.
        tips.append(((int(vx), int(hy), int(vw), int(hh)), lambda era=era: _era_words(state, era)))
        for tier in tiers:
            top = sy(rows[tier])
            tall = heights[tier] * z
            if top > vy + vh or top + tall < vy or width < 16:
                continue
            cost, tip = _tier_words(state, tier)
            box = (int(left), int(top) + 2, width, int(tall) - 4)
            font, parts, more = _fit_label(fonts, tech.TIER_NAMES[tier], cost, box[2], box[3])
            lh = font.get_height()
            ty = int(box[1] + (box[3] - lh * (len(parts) + len(more))) / 2)
            drawn = []
            for part in parts:
                _blit_fit(screen, font, part, (176, 172, 160), box[0], ty, box[2], True)
                drawn.append((box[0], ty, min(box[2], _name_w(font, part)), lh))
                ty += lh
            for part in more:
                _blit_fit(screen, font, part, _lerp(accent, (0, 0, 0), 0.25), box[0], ty, box[2], True)
                drawn.append((box[0], ty, min(box[2], _name_w(font, part)), lh))
                ty += lh
            lay["tiers"][tier] = {"font": lh, "name": parts, "cost": more, "box": box, "lines": drawn}
            tips.append((box, tip))
    return tips


def _tabs(r, lay, mx, my) -> None:
    for key, label in (("arbre", "L'arbre"), ("nombres", "Les nombres")):
        rect = lay["tabs"][key]
        hover = rect[0] <= mx <= rect[0] + rect[2] and rect[1] <= my <= rect[1] + rect[3]
        theme.button(r.screen, rect, label, "second", True, hover, icon_key="abaque" if key == "nombres" else "savoir", active=lay.get("tab", "arbre") == key)


def draw(r, state, lay: dict, pick: str | None, ui: dict | None = None) -> None:
    tribe = state.tribes.get(state.viewer)
    if tribe is None or lay is None:
        return
    screen = r.screen
    title_font, head_font, era_font, num_font = _fonts(r)
    bx, by, bw, bh = lay["box"]
    fenetres.backdrop(r, layout.backdrop_rect(*screen.get_size()))
    back = _gradient_card(bw, bh, (41, 31, 24), (20, 15, 12), 8)
    screen.blit(back, (bx, by))
    _ornate_frame(screen, (bx, by, bw, bh))
    mx, my = fenetres.pointer()
    world = lay["world"]
    fp = _fingerprint(state, tribe)
    states = _states(state, world, fp)
    _header(r, state, tribe, lay, states, title_font, head_font, pick)
    if lay.get("tabs"):
        _tabs(r, lay, mx, my)
    if lay.get("numbers") is not None:
        render_numbers.draw(r, state, lay, ui)
        _research_hover(r, state, lay, mx, my)
        return
    view, cam = lay["view"], lay["cam"]
    z = cam[2]
    vx, vy, vw, vh = view
    canvas = _canvas(r, state, tribe, lay, states, pick, fp, head_font, num_font)
    ox, oy = canvas["at"]
    screen.blit(canvas["surf"], (vx, vy), area=pygame.Rect(vx - ox, vy - oy, vw, vh))
    lay["names"], lay["fork"] = canvas["names"], canvas["fork"]
    screen.set_clip(view)
    # La marge (les noms des ages et des paliers) suit le bord de la vue :
    # a chaque image, par-dessus la toile (0,1 ms).
    gutter_tips = canvas["tips"] + _gutter(
        r, state, lay, lambda x: vx + (x - cam[0]) * z, lambda y: vy + (y - cam[1]) * z, num_font,
    )
    # Les textes coupes de la toile (et les mots du lexique) : la souris
    # dessus les dit (theme.cut_at), comme s'ils venaient d'etre poses.
    for cut, rect, text in canvas["cuts"]:
        if cut:
            theme.cut_at(screen, rect, text)
        else:
            theme.term_at(screen, rect, text)
    # Ce qui bouge : la lueur des savoirs disponibles et en cours (elle
    # respire), celle du savoir survole ou choisi, son bord.
    hovered = None
    if vx <= mx <= vx + vw and vy <= my <= vy + vh:
        for tid, rect in lay["nodes"].items():
            x, y, w, h = (int(v) for v in rect)
            if tid in lay["visible"] and x <= mx <= x + w and y <= my <= y + h:
                hovered = tid
    pulse = 0.5 + 0.5 * math.sin(pygame.time.get_ticks() / 380.0)
    for tid, rect in lay["nodes"].items():
        if tid not in lay["visible"]:
            continue
        st = states[tid]
        hover = tid == hovered
        if not (st in ("disponible", "en_cours") or hover or tid == pick):
            continue
        style = STYLE[st]
        x, y, w, h = (int(v) for v in rect)
        pad = max(3, int(6 * z))
        glow = pygame.Surface((w + 2 * pad, h + 2 * pad), pygame.SRCALPHA)
        alpha = int(40 + 50 * pulse) if st in ("disponible", "en_cours") else 70
        pygame.draw.rect(glow, style["edge"] + (alpha,), (0, 0, w + 2 * pad, h + 2 * pad), border_radius=10)
        screen.blit(glow, (x - pad, y - pad))
        # La carte par-dessus sa lueur (et l'onglet de sa voie, qui deborde).
        for area in [(x, y, w, h)] + canvas["over"].get(tid, []):
            screen.blit(canvas["surf"], area[:2], area=pygame.Rect(area[0] - ox, area[1] - oy, area[2], area[3]))
        if hover and tid != pick:
            pygame.draw.rect(screen, style["edge"], (x, y, w, h), 2, border_radius=6)
    screen.set_clip(None)
    pygame.draw.rect(screen, GOLD_DEEP, view, 1)
    _controls(r, lay, mx, my)
    sx0, sy0, _sw, sh0 = lay["strip"]
    zoom = f"zoom {int(round(100 * z))} %"
    hint = r.tiny.render(f"Glisser (n'importe quel bouton) : se déplacer  ·  molette : zoomer  ·  flèches, + et -  ·  {zoom}", True, NOTE)
    hx = sx0 + 4
    if lay.get("tabs"):
        t = lay["tabs"]["nombres"]
        hx = t[0] + t[2] + 14
    room = lay["zoom_out"][0] - 10 - hx
    if hint.get_width() > room:
        theme.text_at(screen, f"Glisser : se déplacer  ·  molette : zoomer  ·  {zoom}", r.tiny, NOTE, hx, sy0 + (sh0 - hint.get_height()) // 2, room)
    else:
        screen.blit(hint, (hx, sy0 + (sh0 - hint.get_height()) // 2))
    _detail(r, state, tribe, lay, pick, states, head_font)
    if hovered is not None and hovered != pick:
        _hover_tip(r, state, hovered, states[hovered], mx, my)
    elif hovered is None and vx <= mx < vx + vw and vy <= my < vy + vh:
        # La marge : ce qu'est le palier (ou l'age) sous la souris.
        for box, tip in gutter_tips:
            if box[0] <= mx < box[0] + box[2] and box[1] <= my < box[1] + box[3]:
                theme.tooltip(screen, tip() if callable(tip) else tip, mx + 16, my + 18, avoid=box)
                break
    _research_hover(r, state, lay, mx, my)


# LA TOILE EN MEMOIRE (2026-12-08, troisieme tour, un testeur : l'arbre
# ouvert, 43 a 50 ms par image, des pointes a 142 ms, sur une machine
# chargee ; seul, 12 ms, dont 9 pour l'arbre). Tout ce qui ne bouge pas d'une
# image a l'autre (le fond des ages, les liens, les noms des ages et des
# paliers, les cartes et leurs textes, la fourche) se dessine UNE fois sur une
# surface (_canvas) ; chaque image la pose, puis ce qui bouge (les lueurs
# qui respirent, la carte survolee). Elle se refait quand la vue bouge (la
# camera, le zoom, la taille), quand le savoir choisi change, et quand ce que
# montrent les cartes change (_fingerprint : la semaine, le savoir a
# l'etude, les savoirs connus et leurs points, le vecu, le prestige, les
# bandes...) ; et au plus tard toutes les CANVAS_FRAMES images (un oubli de
# l'empreinte ne dure pas). Ce que la toile a ecrit pour les tests et les
# bulles (lay["names"], ["tiers"], ["eras"], ["fork"], les textes coupes) est
# garde avec elle et rendu a chaque image.
# GLISSER L'ARBRE SANS LE REPEINDRE (2026-12-08, cinquieme tour, un testeur :
# en glissant lentement, 31 images sur 175 au-dela de 50 ms, jusqu'a 179 ms ;
# la camera etait dans la cle de la toile : chaque image d'un glisser la
# repeignait, 5 ms ici, le double sur une machine chargee). La toile deborde
# de la vue de CANVAS_MARGIN (une part de la vue, de chaque cote), peinte a
# un zoom donne ; tant que la vue reste dedans, chaque image la pose decalee
# (ce qu'elle a ecrit, decale de meme). Elle se repeint quand la vue en sort,
# quand le zoom ou ce qu'elle montre change. La marge des noms (_gutter) suit
# le bord de la vue : elle se dessine a chaque image.
CANVAS_FRAMES = 30
CANVAS_MARGIN = 0.4
_CANVAS: dict = {}
# Pendant qu'on peint la toile : les textes coupes qu'elle pose (theme.cut_at
# ne sait pas ou une surface a part sera posee).
_RECORD: list | None = None


def forget() -> None:
    """Oublie la toile et les etats (une partie chargee, un test)."""
    _CANVAS.clear()


def _fingerprint(state, tribe) -> tuple:
    """Ce que montrent les cartes de l'arbre, en bref : quand rien de cela
    ne change, la toile d'avant est la bonne."""
    me = state.viewer
    mine = [b for b in state.bands.values() if b.tribe_id == me and b.population > 0]
    practice = getattr(tribe, "practice", None) or {}
    return (
        state.tick_count, tribe.learning, len(tribe.knowledge), hash(frozenset(tribe.knowledge)),
        round(sum(tribe.progress.values()), 4), len(tribe.progress), tribe.prestige,
        len(practice), sum(practice.values()), len(getattr(tribe, "flags", None) or {}),
        len(mine), sum(b.population for b in mine), len(state.sites),
        len(getattr(tribe, "revealed", None) or ()), round(sum((getattr(tribe, "tournants", None) or {}).values()), 3),
        len(turning.births(state)), round(learning.learn_rate(state, me), 4),
    )


def _states(state, world, fp) -> dict:
    memo = _CANVAS.get("states")
    if memo is not None and memo[0] is state and memo[1] == fp:
        return memo[2]
    states = {tid: learning.status(state, state.viewer, tid) for tid in world["nodes"]}
    _CANVAS["states"] = (state, fp, states)
    return states


def _canvas(r, state, tribe, lay, states, pick, fp, head_font, num_font) -> dict:
    """La toile de cette image : {"surf", "at" (ou se pose son coin, a
    l'ecran), et ce qu'elle a ecrit, a l'ecran : "names", "fork", "cuts",
    "over", "tips"}."""
    screen = r.screen
    view, cam = lay["view"], lay["cam"]
    z = cam[2]
    # La taille de la vue, pas sa place : l'arbre deplace (fenetres.py,
    # 2026-12-09) garde sa toile, posee d'autant plus loin ; sinon il la
    # repeignait a chaque image du glisser.
    key = (fp, screen.get_size(), (view[2], view[3]), z, pick, tuple(states.values()), id(head_font), id(r.tiny), id(r.small))
    old = _CANVAS.get("toile")
    # Le filet (CANVAS_FRAMES) compte les images ou la vue est immobile :
    # pendant un glisser, on ne lit pas les cartes, et il repeignait la
    # toile entiere toutes les demi-secondes. De meme quand la fenetre de
    # l'arbre se deplace (fenetres.py) : la vue bouge, elle n'est pas immobile.
    seen = (tuple(cam), view[0], view[1])
    still = _CANVAS.get("seen_cam") == seen
    _CANVAS["seen_cam"] = seen
    age = _CANVAS.get("age", 0) + (1 if still else 0)
    if old is not None and old["state"] is state and old["key"] == key and age < CANVAS_FRAMES:
        vx, vy = old.get("view_at", (view[0], view[1]))
        at = (round(old["cam"][0] + view[0] - vx - (cam[0] - old["wcam"][0]) * z), round(old["cam"][1] + view[1] - vy - (cam[1] - old["wcam"][1]) * z))
        sw, sh = old["surf"].get_size()
        if at[0] <= view[0] and at[1] <= view[1] and at[0] + sw >= view[0] + view[2] and at[1] + sh >= view[1] + view[3]:
            _CANVAS["age"] = age
            return _placed(old, at, lay)
    canvas = _repaint(r, state, tribe, lay, states, pick, head_font, num_font, key, old)
    _CANVAS["toile"] = canvas
    _CANVAS["age"] = 0
    return _placed(canvas, canvas["cam"], lay)


def _repaint(r, state, tribe, lay, states, pick, head_font, num_font, key, old) -> dict:
    """Peint la toile : la vue et sa marge (CANVAS_MARGIN), sur sa propre
    surface (son coin : la vue elargie, a l'ecran, "cam" ; la camera de la
    vue d'alors : "wcam")."""
    screen = r.screen
    view, cam = lay["view"], lay["cam"]
    z = cam[2]
    mx, my = int(view[2] * CANVAS_MARGIN), int(view[3] * CANVAS_MARGIN)
    size = (view[2] + 2 * mx, view[3] + 2 * my)
    big = (0, 0, size[0], size[1])
    bcam = (cam[0] - mx / z, cam[1] - my / z, z)
    world = lay["world"]
    nodes = {tid: to_screen(bcam, big, rect) for tid, rect in world["nodes"].items()}
    bounds = pygame.Rect(big)
    visible = {}
    for tid, rect in nodes.items():
        c = pygame.Rect(*(int(v) for v in rect)).clip(bounds)
        if c.w > 0 and c.h > 0:
            visible[tid] = tuple(c)
    paint_lay = dict(lay, view=big, cam=bcam, nodes=nodes, visible=visible)
    surf = old["surf"] if old is not None and old["surf"].get_size() == size else pygame.Surface(size, 0, screen)
    global _RECORD
    cuts: list = []
    over: dict = {}
    _RECORD = cuts
    r.screen = surf
    try:
        tips = _paint(r, state, tribe, paint_lay, states, pick, head_font, num_font, over, gutter=False)
    finally:
        r.screen = screen
        _RECORD = None
    return {
        "state": state, "key": key, "surf": surf, "cuts": cuts, "over": over, "tips": tips,
        "names": paint_lay.get("names", {}), "fork": paint_lay.get("fork", []),
        "cam": (view[0] - mx, view[1] - my), "wcam": cam, "view_at": (view[0], view[1]),
    }


def _shift(rect, dx: int, dy: int) -> tuple:
    return (rect[0] + dx, rect[1] + dy, rect[2], rect[3])


def _meets(a, b) -> bool:
    return a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]


def _placed(canvas, at, lay) -> dict:
    """La toile posee son coin en `at` (a l'ecran) : ce qu'elle a ecrit,
    decale d'autant, ce qui touche la vue seulement (les noms : les savoirs
    que la vue montre, lay["visible"])."""
    dx, dy = at
    view = lay["view"]
    names = {tid: (fh, parts, _shift(rect, dx, dy)) for tid, (fh, parts, rect) in canvas["names"].items() if tid in lay["visible"]}
    fork = [_shift(rc, dx, dy) for rc in canvas["fork"] if _meets(_shift(rc, dx, dy), view)]
    cuts = [(cut, _shift(rc, dx, dy), text) for cut, rc, text in canvas["cuts"] if _meets(_shift(rc, dx, dy), view)]
    over = {tid: [_shift(a, dx, dy) for a in areas] for tid, areas in canvas["over"].items()}
    tips = [(_shift(box, dx, dy), tip) for box, tip in canvas["tips"] if _meets(_shift(box, dx, dy), view)]
    return {"surf": canvas["surf"], "at": at, "names": names, "fork": fork, "cuts": cuts, "over": over, "tips": tips}


def _paint(r, state, tribe, lay, states, pick, head_font, num_font, over, gutter: bool = True) -> list:
    """La toile : le fond des ages, les liens, la marge (gutter : la toile,
    elle, la laisse a draw), les cartes (sans leur lueur), la fourche ; sur
    r.screen (la surface de la toile, le temps de la peindre). Rend les
    bulles de la marge et de la fourche."""
    screen = r.screen
    world = lay["world"]
    view, cam = lay["view"], lay["cam"]
    z = cam[2]
    vx, vy, vw, vh = view
    screen.set_clip(view)
    pygame.draw.rect(screen, (20, 16, 12), view)
    cols, rows = world["cols"], world["rows"]

    def sx(x):
        return vx + (x - cam[0]) * z

    def sy(y):
        return vy + (y - cam[1]) * z

    # Ages : fond des rangees, bannieres, colonnes. Les bandes couvrent toute
    # la largeur de la vue (de loin, l'arbre est plus etroit qu'elle : ses
    # marges prennent la couleur de l'age, et les noms des paliers s'y posent).
    for sec in world["sections"]:
        era = sec["era"]
        tint, top, bot, accent = ERA_STYLE[era % len(ERA_STYLE)]
        body = [int(v) for v in to_screen(cam, view, sec["body"])]
        body[0], body[2] = vx, vw
        pygame.draw.rect(screen, tint, body)
        head = [int(v) for v in to_screen(cam, view, sec["head"])]
        head[0], head[2] = vx, vw
        if head[3] > 1:
            _band(screen, head, top, bot)
        pygame.draw.line(screen, _lerp(accent, (0, 0, 0), 0.25), (head[0], head[1]), (head[0] + head[2] - 1, head[1]), 2 if era else 1)
        for tier in tech.ERAS[era][1]:
            if tier in tech.TURNING_TIERS:
                # La rangee des grands tournants : un bandeau plus chaud.
                band = [int(v) for v in to_screen(cam, view, (0, rows[tier], sec["body"][2], world["heights"][tier]))]
                band[0], band[2] = vx, vw
                pygame.draw.rect(screen, _lerp(tint, (90, 62, 30), 0.35), band)
            ry = int(sy(rows[tier] + world["heights"][tier])) - 1
            pygame.draw.line(screen, _lerp(tint, (255, 255, 255), 0.06), (body[0] + 6, ry), (body[0] + body[2] - 6, ry))
        for i in range(len(cols)):
            x = int(sx(cols[i]))
            pygame.draw.line(screen, _lerp(tint, (255, 255, 255), 0.035), (x, body[1]), (x, body[1] + body[3]))
    nodes = lay["nodes"]
    # Le savoir montre : celui sous la souris, sinon celui qu'on a choisi ;
    # sa chaine (ce qu'il faut avant, ce qu'il ouvre) s'eclaire.
    _links(screen, world, states, cam, view, z)
    # Noms des ages et des paliers (par-dessus les liens).
    gutter_tips = _gutter(r, state, lay, sx, sy, num_font) if gutter else []
    # Cartes : le detail suit le zoom (leur lueur et le survol : draw, a
    # chaque image).
    lay["names"] = {}
    for tid, rect in nodes.items():
        if tid not in lay["visible"]:
            continue
        t = tech.TECHS[tid]
        st = states[tid]
        style = STYLE[st]
        x, y, w, h = (int(v) for v in rect)
        screen.blit(_gradient_card(w, h, style["top"], style["bot"], 6), (x, y))
        edge = (239, 228, 204) if tid == pick else style["edge"]
        pygame.draw.rect(screen, edge, (x, y, w, h), 2 if tid == pick else 1, border_radius=6)
        if t.turning:
            _turning_card(r, state, tribe, t, st, (x, y, w, h), z, pick, False, head_font)
            mark = _voie_mark(r, t, st, (x, y, w, h), z)
            if mark is not None:
                over[tid] = [mark]
            continue
        mark = _voie_mark(r, t, st, (x, y, w, h), z)
        if mark is not None:
            over[tid] = [mark]
        # Le medaillon a la taille de la carte (rien de loin : la place au nom) ;
        # a droite, la place de la coche ou du cadenas.
        icon = max(6, int(13 * min(1.2, z)))
        if z >= 0.55:
            rad = max(8, min(22, int(17 * z)))
            med = medallion(tech.era_of(t), t.branch, st, rad)
            screen.blit(med, (x + 5, y + h // 2 - med.get_height() // 2))
            tx = x + 2 * rad + 12
        else:
            tx = x + 5
        text_w = w - (tx - x) - icon - 6
        extra = []
        if z >= 0.8:
            text, color = _status_line(state, tribe, tid, st)
            extra.append((text, r.tiny, color))
        if z >= 1.05:
            first = tech.summary(t, tribe)
            if first:
                extra.append((first, r.tiny, (178, 205, 140) if st != "verrouille" else (130, 113, 96)))
        room = h - 4 - sum(f.get_height() for _t, f, _c in extra)
        # La plus grande police ou le nom tient (deux lignes au plus) : celle
        # qui convient a la taille de la carte a ce zoom.
        fonts = [f for f in (head_font, r.small, r.tiny) if _line_h(f) * 2 <= max(h - 4, 1) * 1.15 or f is r.tiny] + SMALL_FONTS()
        font, parts = _name_block(_zoom_fonts(fonts, text_w, room), t.name, text_w, room)
        # UNE CONDITION SE LIT EN ENTIER (2026-12-12, tour 8 quater, le
        # testeur B : « Pêche au harpon · 4 sem. en côte, vallée ou… ») : la
        # ligne sous le nom qui serait coupee passe a la ligne, si la carte a
        # la place sous le nom (le nom garde sa police et ses lignes : il
        # tient encore au-dessus, c'est tout ce qu'on demande ; « Salaison ·
        # 10 sem. près du sel, ou… », 1536 x 864, se coupait parce qu'on
        # redemandait au nom la police qu'il choisirait dans moins de place).
        wide = [(t_, f_, c_) for t_, f_, c_ in extra if f_.size(t_)[0] * 0.75 > text_w or (f_.size(t_)[0] > text_w and not _squeezable(f_))]
        if wide and parts:
            split = []
            for t_, f_, c_ in extra:
                split += [(p_, f_, c_) for p_ in (_wrap(f_, t_, text_w) if (t_, f_, c_) in wide else [t_])]
            room2 = h - 4 - sum(f_.get_height() for _t, f_, _c in split)
            squeeze = font.get_height() - _line_h(font)
            if room2 >= len(parts) * _line_h(font) + squeeze:
                extra = split
        # Ce que la carte a ecrit, et sa taille (les tests lisent l'ecran).
        lay.setdefault("names", {})[tid] = (font.get_height(), parts, (x, y, w, h))
        lines = [(p_, font, style["text"], _line_h(font), True) for p_ in parts] + [(t_, f_, c_, f_.get_height(), False) for t_, f_, c_ in extra]
        if extra and parts:
            # Sous le nom, une ligne : un peu d'air pour ses jambages (2026-12-02,
            # un testeur : le « p » et le « g » de « portage » touchaient
            # « Il faut : ... » ; le nom est serre a 88 % de sa hauteur).
            squeeze = font.get_height() - _line_h(font)
            lines.insert(len(parts), ("", None, None, squeeze - squeeze // 2 + 1, False))
        total = sum(row[3] for row in lines)
        ty = y + max(1, (h - total) // 2)
        for text, font_, color, lh, named in lines:
            if ty + lh > y + h:
                break
            if font_ is not None:
                _blit_fit(screen, font_, text, color, tx, ty - (font_.get_height() - lh) // 2, text_w, named)
            ty += lh
        done = shown_study(state, tribe.id, tid)[0] if st != "connu" else 1.0
        if st != "connu" and done > 0:
            bar = (tx, y + h - max(5, int(7 * z)), w - (tx - x) - 10, max(2, int(3 * z)))
            pygame.draw.rect(screen, (23, 18, 14), bar)
            pygame.draw.rect(screen, STYLE["en_cours"]["edge"] if st == "en_cours" else (143, 130, 115), (bar[0], bar[1], int(bar[2] * min(1.0, done)), bar[3]))
        if st == "connu":
            _check(screen, x + w - icon // 2 - 3, y + icon // 2 + 3, GOLD, r=max(3, icon // 2))
        elif st == "verrouille" and z >= 0.55:
            _lock(screen, x + w - 10, y + 10, style["edge"])
        elif st == "absent":
            pygame.draw.line(screen, (120, 70, 60), (x + 6, y + h - 6), (x + w - 6, y + 6), 1)
        if t.drawn and st != "connu":
            # En bas a droite : le nom reste lisible.
            _chance_pill(r, state, tribe, t, st, x + w, y + h - 20, z)
    gutter_tips = _fork(r, state, lay, nodes, lay["visible"], z) + gutter_tips
    screen.set_clip(None)
    return gutter_tips


def _research_hover(r, state, lay, mx, my) -> None:
    """La carte du savoir en cours et la ligne « Recherche : » : la bulle de
    la recherche au survol (les deux onglets)."""
    for key in ("current", "pace"):
        rect = lay.get(key)
        if rect and rect[0] <= mx < rect[0] + rect[2] and rect[1] <= my < rect[1] + rect[3]:
            rows = research_tip(state)
            if key == "current":
                # Rien a l'etude : le detail de sa ligne (idle_words) sous le
                # titre, ou mene le clic a la fin.
                tip = idle_tip(state)
                rows = rows[:1] + tip[:-1] + rows[1:] + tip[-1:]
            theme.tooltip(r.screen, rows, rect[0], rect[1] + rect[3] + 6, 400, avoid=rect)
            return


def _links(screen, world, states, cam, view, z) -> None:
    """Les liens de l'arbre (tree_graph.py) : dores (chemin connu), de la
    couleur du savoir quand ils menent a un savoir disponible ou en cours,
    sombres (pas encore), rouge sombre (vers un savoir absent)."""
    vx, vy, vw, vh = view
    x0, y0, _z = cam
    arrow = max(3, int(5 * min(1.3, z)))
    order = []
    for (pid, tid), pts in world["links"].items():
        known = states[pid] == "connu"
        child = states[tid]
        if known and child == "connu":
            rank, color, width = 1, (190, 156, 88), 2
        elif known and child in ("disponible", "en_cours"):
            rank, color, width = 1, STYLE[child]["edge"], 2
        elif child in ("absent", "ferme"):
            rank, color, width = 0, (72, 52, 46), 1
        else:
            rank, color, width = 0, (104, 84, 62), 1
        order.append((rank, pid, tid, pts, color, width))
    # Les chemins ouverts par-dessus les autres.
    for rank, _pid, _tid, pts, color, width in sorted(order, key=lambda o: (o[0], o[1], o[2])):
        sp = [(vx + (px - x0) * z, vy + (py - y0) * z) for px, py in pts]
        if max(p[1] for p in sp) < vy or min(p[1] for p in sp) > vy + vh:
            continue
        w = max(1, int(round(width * min(1.3, z))))
        if w > 1:
            pygame.draw.lines(screen, _lerp(color, (0, 0, 0), 0.6), False, sp, w + 2)
        pygame.draw.lines(screen, color, False, sp, w)
        end = sp[-1]
        pygame.draw.polygon(screen, color, [(end[0] - arrow, end[1] - arrow - 1), (end[0] + arrow, end[1] - arrow - 1), (end[0], end[1])])


def _chance_pill(r, state, tribe, t, st, right: int, top: int, z: float) -> None:
    """La pastille d'un savoir tire : sa chance (un "?" avant le tirage de
    votre peuple), "monde" s'il depend du monde, rien de lisible s'il est
    absent (la carte est barree)."""
    if z < 0.9:
        return
    if st == "absent":
        text, col = "absent", (150, 96, 84)
    elif t.chance < 1.0 and draws.revealed(tribe, t.id):
        text, col = "le sort a souri", C.bon
    elif t.chance < 1.0:
        text, col = f"{round(100 * t.chance)} % ?", (220, 190, 120)
    elif t.group:
        text, col = "né ici (unique)", C.bon
    else:
        text, col = "né dans ce monde", C.bon
    surf = r.tiny.render(text, True, col)
    pw = surf.get_width() + 10
    px = right - pw - (22 if st == "verrouille" else 6)
    pygame.draw.rect(r.screen, (24, 19, 15), (px, top + 3, pw, 15), border_radius=7)
    pygame.draw.rect(r.screen, _lerp(col, (0, 0, 0), 0.4), (px, top + 3, pw, 15), 1, border_radius=7)
    r.screen.blit(surf, (px + 5, top + 3))


def _voie_mark(r, t, st, rect, z):
    """La voie d'un savoir de l'age du bronze : un onglet a sa couleur, sur
    le bord haut de la carte (a gauche du cadenas : il ne cache aucun texte).
    Rend son rectangle (il deborde de la carte : la lueur ne le couvre pas)."""
    if not t.voie or z < 0.7:
        return None
    x, y, w, h = rect
    col = VOIE_COLORS.get(t.voie, C.lin)
    if st == "ferme":
        col = _lerp(col, (40, 34, 28), 0.6)
    text = tech.VOIES[t.voie].short
    surf = r.tiny.render(text, True, col)
    pw = surf.get_width() + 12
    px, py = x + w - pw - 26, y - 8
    pygame.draw.rect(r.screen, (22, 18, 14), (px, py, pw, 15), border_radius=7)
    pygame.draw.rect(r.screen, col, (px, py, pw, 15), 1, border_radius=7)
    r.screen.blit(surf, (px + 6, py))
    return (px, py, pw, 15)


def _fork(r, state, lay, nodes, visible, z) -> list:
    """La fourche de l'age du bronze : un "ou" entre les tournants des voies ;
    rend sa bulle [(rect, lignes)] (lay["fork"] : les tests lisent l'ecran)."""
    lay["fork"] = []
    entries = [v.tournant for v in tech.VOIES.values() if v.tournant in nodes and v.tournant in visible]
    if len(entries) < 2:
        return []
    rects = sorted((nodes[e] for e in entries), key=lambda rc: rc[0])
    tips = []
    for a, b in zip(rects, rects[1:]):
        cx = int((a[0] + a[2] + b[0]) / 2)
        cy = int(a[1] + a[3] / 2)
        rad = max(9, int(16 * min(1.2, z)))
        _aacircle(r.screen, cx, cy, rad, TURN_GOLD, fill=(48, 34, 18))
        font = r.small if z >= 0.8 else r.tiny
        surf = font.render("ou", True, TURN_GOLD)
        r.screen.blit(surf, (cx - surf.get_width() // 2, cy - surf.get_height() // 2 - 1))
        rect = (cx - rad, cy - rad, 2 * rad, 2 * rad)
        lay["fork"].append(rect)
        tips.append((rect, lambda: _fork_words(state)))
    return tips


def _turning_card(r, state, tribe, t, st, rect, z, pick, hover, head_font) -> None:
    """Une carte de grand tournant : un cadre double, son nom en grand, son
    etat, sa presence chez vous, son berceau, ce qu'il ouvre."""
    screen = r.screen
    x, y, w, h = rect
    gold = TURN_GOLD if st not in ("verrouille", "ferme") else (120, 100, 70)
    pygame.draw.rect(screen, _lerp(gold, (0, 0, 0), 0.45), (x + 3, y + 3, w - 6, h - 6), 1, border_radius=5)
    for cx_, cy_ in ((x + 6, y + 6), (x + w - 7, y + 6), (x + 6, y + h - 7), (x + w - 7, y + h - 7)):
        pygame.draw.circle(screen, gold, (cx_, cy_), max(2, int(3 * min(1.2, z))))
    icon = max(7, int(15 * min(1.2, z)))
    if z >= 0.5:
        rad = max(8, min(30, int(24 * z)))
        med = medallion(tech.era_of(t), t.branch, st, rad)
        screen.blit(med, (x + 10, y + h // 2 - med.get_height() // 2))
        tx = x + 2 * rad + 22
    else:
        # Apres les clous du cadre (de loin, ils mordaient la premiere lettre).
        tx = x + 7 + 2 * max(2, int(3 * min(1.2, z)))
    tw = w - (tx - x) - icon - 10
    bar_h = max(9, int(12 * z))
    head = []
    if z >= 0.6:
        head.append(("GRAND TOURNANT", r.tiny, _lerp(gold, (0, 0, 0), 0.2), r.tiny.get_height()))
    tail = []
    if z >= 0.7:
        text, color = _status_line(state, tribe, t.id, st)
        tail.append((text, r.tiny, color, r.tiny.get_height()))
    if z >= 0.95:
        if turning.born(state, t.id):
            line = f"{turning.born_text(state, state.viewer, t.id)} · {turning.adopted_text(state, t.id)}"
        else:
            # Des noms entiers, puis « et 2 autres » (theme.fit_list ; le
            # detail du savoir les donne tous).
            line = theme.fit_list(r.tiny, "Ouvre : ", [p.name for p in tech.pan_of(t.id)], tw)
        tail.append((line, r.tiny, NOTE, r.tiny.get_height()))
    big_fonts = [f for f in (head_font, r.small, r.tiny) if _line_h(f) * 2 <= h * 0.6 or f is r.tiny] + SMALL_FONTS()
    room = h - bar_h - 4 - sum(row[3] for row in head + tail)
    big, parts = _name_block(big_fonts, t.name, tw, max(_line_h(big_fonts[-1]), room))
    name_color = INK if st not in ("verrouille", "ferme") else STYLE[st]["text"]
    rows = [row + (False,) for row in head] + [(p_, big, name_color, _line_h(big), True) for p_ in parts] + [row + (False,) for row in tail]
    if tail and parts:
        # De l'air sous le nom serre (ses jambages touchaient la ligne suivante).
        squeeze = big.get_height() - _line_h(big)
        rows.insert(len(head) + len(parts), ("", None, None, squeeze - squeeze // 2 + 1, False))
    yy = y + max(2, (h - bar_h - sum(row[3] for row in rows)) // 2)
    for text, font, color, lh, named in rows:
        if yy + lh > y + h - bar_h + 2:
            break
        if font is not None:
            _blit_fit(screen, font, text, color, tx, yy - (font.get_height() - lh) // 2, tw, named)
        yy += lh
    # La presence chez vous (avant l'adoption), ou l'adoption en cours.
    if st in ("attente", "disponible", "en_cours", "verrouille"):
        done = shown_study(state, tribe.id, t.id)[0]
        if st == "en_cours" or done > 0:
            frac, col = done, STYLE["en_cours"]["edge"]
        else:
            frac, col = turning.presence(tribe, t.id) / 100.0, gold
        bar = (tx, y + h - max(9, int(12 * z)), tw, max(3, int(5 * z)))
        pygame.draw.rect(screen, (23, 18, 14), bar, border_radius=2)
        pygame.draw.rect(screen, col, (bar[0], bar[1], int(bar[2] * min(1.0, frac)), bar[3]), border_radius=2)
    if st == "connu":
        _check(screen, x + w - icon // 2 - 6, y + icon // 2 + 6, GOLD, r=max(3, icon // 2))
    elif st == "verrouille" and z >= 0.5:
        _lock(screen, x + w - 12, y + 12, STYLE["verrouille"]["edge"])


def _controls(r, lay, mx, my) -> None:
    for key, label in (("zoom_out", "-"), ("zoom_in", "+"), ("center", "Recentrer")):
        rect = lay[key]
        hover = rect[0] <= mx <= rect[0] + rect[2] and rect[1] <= my <= rect[1] + rect[3]
        _button(r.screen, r.small, rect, label, True, hover)


# LA LEGENDE DES CARTES (2026-12-04, les testeurs : "verrouille", "ne viendra
# pas", "autre voie" presque invisibles : chaque mot etait ecrit dans la
# couleur du BORD de sa carte, qui est sombre expres - 1,3 de contraste).
# Le mot se lit (theme.readable : sa teinte, eclaircie jusqu'a 4,5 de
# contraste sur l'en-tete) ; la pastille montre la carte, son bord et sa
# marque (le cadenas, le trait des absents) ; sur deux rangees si la place
# manque (une petite fenetre), jamais sous la recherche en cours.
LEGEND = ("connu", "en_cours", "disponible", "attente", "verrouille", "absent", "ferme")
LEGEND_BG = (41, 31, 24)


def _legend(r, lay, x0: int, x1: int, by: int) -> None:
    screen = r.screen
    font = r.tiny
    entries = []
    for key in LEGEND:
        label = STATE_LABEL[key].lower()
        entries.append((key, label, 22 + font.size(label)[0]))
    rows: list = [[]]
    used = 0
    for entry in entries:
        if rows[-1] and used + entry[2] > x1 - x0:
            rows.append([])
            used = 0
        rows[-1].append(entry)
        used += entry[2] + 12
    top = by + (17 if len(rows) == 1 else 8)
    drawn = []
    for k, row in enumerate(rows):
        lx, ly = x0, top + 16 * k
        for key, label, w in row:
            st = STYLE[key]
            screen.blit(_gradient_card(16, 12, st["top"], st["bot"], 3), (lx, ly + 2))
            edge = theme.readable(st["edge"], LEGEND_BG, 2.2)
            pygame.draw.rect(screen, edge, (lx, ly + 2, 16, 12), 1, border_radius=3)
            if key == "verrouille":
                pygame.draw.rect(screen, edge, (lx + 5, ly + 8, 6, 5))
                pygame.draw.arc(screen, edge, (lx + 6, ly + 4, 4, 8), 0, math.pi, 1)
            elif key == "absent":
                pygame.draw.line(screen, edge, (lx + 3, ly + 11), (lx + 13, ly + 4), 1)
            color = theme.readable(st["edge"], LEGEND_BG)
            theme.text(screen, label, font, color, (lx + 22, ly))
            drawn.append((key, label, (lx, ly, w, font.get_height()), color))
            lx += w + 12
    lay["legend"] = drawn


def _header(r, state, tribe, lay, states, title_font, head_font, pick: str | None = None) -> None:
    screen = r.screen
    bx, by, bw, bh = lay["box"]
    screen.blit(title_font.render("Savoirs", True, GOLD), (bx + 20, by + 10))
    rate = learning.learn_rate(state, state.viewer)
    pop = learning._learning_pop(state, state.viewer)
    pace = f"Recherche : {rate:.1f} pts par semaine  ·  {pop} personnes à l'écoute des anciens".replace(".", ",", 1)
    turns = [t for t in tech.turnings() if not tech.closed(tribe, t)]
    pace += f"  ·  grands tournants adoptés : {sum(1 for t in turns if t.id in tribe.knowledge)} / {len(turns)}"
    voie = tech.voie_of(tribe)
    if voie:
        pace += f"  ·  {tech.VOIES[voie].name}"
    room = lay["current"][0] - 12 - (bx + 22)
    pace_w = theme.text(screen, pace, r.tiny, NOTE, (bx + 22, by + 42), room)
    lay["pace"] = (bx + 22, by + 42, pace_w, r.tiny.get_height())
    _legend(r, lay, bx + 140, lay["current"][0] - 12, by)
    # Recherche en cours.
    cx, cy, cw, ch = lay["current"]
    card = _gradient_card(cw, ch, (58, 44, 33), (37, 28, 22), 6)
    screen.blit(card, (cx, cy))
    pygame.draw.rect(screen, GOLD_DIM, lay["current"], 1, border_radius=6)
    if tribe.learning:
        cur = tech.TECHS[tribe.learning]
        med = medallion(tech.era_of(cur), cur.branch, "en_cours", 16)
        screen.blit(med, (cx + 8, cy + ch // 2 - 17))
        done, weeks = shown_study(state, state.viewer, cur.id)
        info = f"{int(100 * done)} %  ·  encore environ {weeks} sem."
        # Le nom a gauche, l'avancement a droite : chacun entier s'ils
        # tiennent ensemble (2026-12-08, le testeur : « encore environ 29… »
        # coupe a 150 pixels, la carte a moitie vide) ; sinon, partages.
        avail = cw - 48 - 10 - 14
        name_w, info_w = head_font.size(cur.name)[0], r.tiny.size(info)[0]
        if name_w + info_w <= avail:
            name_room, info_room = name_w, info_w
        else:
            name_room = min(name_w, max(avail // 2, avail - info_w))
            info_room = avail - name_room
        shown_w = theme.text(screen, cur.name, head_font, INK, (cx + 48, cy + 4), name_room)
        lay["current_name"] = (cx + 48, cy + 4, shown_w, head_font.get_height())
        lay["current_info"] = theme.text_at(screen, info, r.tiny, STYLE["en_cours"]["edge"], cx + cw - 10, cy + 8, info_room, "right")
        bar = (cx + 48, cy + ch - 14, cw - 58, 6)
        pygame.draw.rect(screen, (18, 14, 11), bar, border_radius=3)
        pygame.draw.rect(screen, STYLE["en_cours"]["edge"], (bar[0], bar[1], int(bar[2] * min(1.0, done)), 6), border_radius=3)
    else:
        # Rien ne deborde de la carte (2026-12-04 : a 1024 de large, la
        # phrase passait son bord) : coupe, et la souris dessus la dit.
        theme.text(screen, "Aucun savoir en cours", head_font, (226, 196, 128), (cx + 14, cy + 4), cw - 24)
        # Ses cartes sont bleu-vert (STYLE["disponible"]), pas vertes (le testeur, 2026-12-03).
        theme.text(screen, idle_words(state, pick, r.tiny, cw - 24)[0], r.tiny, NOTE, (cx + 14, cy + 26), cw - 24)


def idle_words(state, pick: str | None, font=None, width: int = 0) -> tuple[str, str | None]:
    """RIEN A L'ETUDE : CE QU'ON PEUT CHOISIR, MEME HORS DE LA VUE (2026-12-12,
    tour 8 quater ; le testeur A, sa_partie an 1 : le clic sur l'etape du
    chemin ouvrait l'arbre sur « Huttes et campements », pas encore possible,
    et les deux savoirs possibles (Chasse a l'epieu, Peche au harpon) etaient
    hors de la vue : « aucun savoir n'est possible », croyait-il ; a l'an 6,
    l'arbre s'ouvrait sur « Peche au harpon », pas sur « Premieres
    semailles » que le chemin demande, sans dire pourquoi). La seconde ligne
    de la carte du haut, et ou mene son clic (Play : "tnext") :
      - rien de possible : le dire (chaque savoir dit ce qui lui manque) ;
      - le savoir montre n'est pas possible : les possibles, par leur nom, et
        le clic y mene (objectifs.next_techs : celui du chemin, puis ce qui
        y mene, puis les moins chers) ;
      - celui du chemin n'est pas encore possible : le dire ET quoi faire
        (2026-12-13, la non-regression de la 0.36.0 : « Le chemin : Premières
        semailles, pas encore possible. » disait pourquoi, plus quoi faire ;
        la 0.35.0 disait « Choisissez un savoir disponible (bord bleu-vert)
        puis Apprendre. ») : la plus longue de PATH_IDLE qui tient (« Premières
        semailles pas encore possible : choisissez un savoir bleu-vert. » a
        1536 de large), le detail dans la bulle (idle_tip) ;
      - sinon : choisir un savoir au bord bleu-vert.
    Le clic va toujours au possible suivant (un autre a chaque clic).
    font, width : la ligne tient dans sa carte, les noms entiers (theme.
    fit_list ; joue a 1536 de large : « ... (et 2 autres) · clic ici : y
    a… », coupee)."""
    tribe = state.tribes.get(state.viewer)
    if tribe is None:
        return "", None
    ready = objectifs.next_techs(state, state.viewer, n=len(tech.TECHS))
    if not ready:
        return "Rien n'est possible : chaque savoir dit ce qui lui manque.", None
    goal = objectifs.goal_tech(state)
    shown = learning.shown(state, state.viewer, pick, goal)
    go = ready[(ready.index(shown) + 1) % len(ready)] if shown in ready else ready[0]
    if shown not in ready:
        tail = " · clic : y aller"
        if font is not None and width > 0:
            names = [tech.TECHS[t].name for t in ready]
            return theme.fit_list(font, "Possibles : ", names, width - font.size(tail)[0]) + tail, go
        names = [tech.TECHS[t].name for t in ready[:2]]
        text = names[0] if len(names) == 1 else f"{names[0]}, {names[1]}"
        more = f" et {len(ready) - 2} autre{'s' if len(ready) > 3 else ''}" if len(ready) > 2 else ""
        return f"Possibles : {text}{more}{tail}", go
    if goal in tech.TECHS and goal not in ready:
        name = tech.TECHS[goal].name
        forms = [form.format(name=name) for form in PATH_IDLE]
        if font is not None and width > 0:
            return next((f for f in forms if font.size(f)[0] <= width), forms[-1]), go
        return forms[0], go
    return "Choisissez un savoir disponible (bord bleu-vert) puis Apprendre.", go


# Rien a l'etude, le savoir du chemin pas encore possible (idle_words) : la
# plus longue qui tient ; chacune dit pourquoi et quoi faire (les dernieres,
# sans le nom : la bulle le dit ; la plus courte tient dans la carte la plus
# etroite, layout.tech_panel_frame : 320 pixels).
PATH_IDLE = (
    "Le chemin, {name}, n'est pas encore possible : choisissez un savoir au bord bleu-vert, puis Apprendre.",
    "{name} pas encore possible : choisissez un savoir au bord bleu-vert, puis Apprendre.",
    "{name} pas encore possible : choisissez un savoir bleu-vert, puis Apprendre.",
    "{name} pas encore possible : choisissez un savoir bleu-vert.",
    "Le chemin pas encore possible : choisissez un savoir bleu-vert.",
    "Le chemin attend : choisissez un savoir bleu-vert.",
)


def idle_tip(state) -> list:
    """La bulle de la carte du haut, rien a l'etude, sous son titre : le
    savoir du chemin que la ligne nomme en court (idle_words), en entier,
    puis ou mene le clic (la derniere) ; [] quand un savoir est a l'etude ou
    que rien n'est possible. (La ligne d'apres, research_lines, dit deja « choisissez-en un
    [...] puis Apprendre ».)"""
    tribe = state.tribes.get(state.viewer)
    if tribe is None or tribe.learning in tech.TECHS:
        return []
    ready = objectifs.next_techs(state, state.viewer, n=len(tech.TECHS))
    if not ready:
        return []
    goal = objectifs.goal_tech(state)
    rows = []
    if goal in tech.TECHS and goal not in ready:
        rows.append((f"Le chemin du premier village demande {tech.TECHS[goal].name} : pas encore possible (survolez-le dans l'arbre : ce qui lui manque).", C.lin, "petit"))
    rows.append(("Clic ici : un savoir possible (un autre à chaque clic).", C.braise, "mini"))
    return rows


def _detail(r, state, tribe, lay, pick, states, head_font) -> None:
    screen = r.screen
    dx, dy, dw, dh = lay["detail"]
    shown = learning.shown(state, state.viewer, pick, objectifs.goal_tech(state))
    card = _gradient_card(dw, dh, (42, 32, 25), (26, 20, 15), 8)
    screen.blit(card, (dx, dy))
    pygame.draw.rect(screen, GOLD_DEEP, (dx, dy, dw, dh), 1, border_radius=8)
    if shown is None:
        screen.blit(r.small.render("Cliquez sur un savoir pour voir ce qu'il fait.", True, SOFT), (dx + 14, dy + 14))
        return
    t = tech.TECHS[shown]
    lay["detail_shown"] = shown
    st = states.get(shown) or learning.status(state, state.viewer, shown)
    style = STYLE[st]
    screen.blit(medallion(tech.era_of(t), t.branch, st, 17), (dx + 10, dy + 6))
    # Le titre, le sous-titre, puis le trait (2026-12-02, un testeur : le
    # trait a dy + 40 barrait le sous-titre, pose a dy + 28 sur 15 pixels).
    pill = r.tiny.render(STATE_LABEL[st], True, style["text"])
    pw = pill.get_width() + 18
    px = (lay["learn"][0] - pw - 12) if st != "connu" else dx + dw - pw - 12
    theme.text(screen, t.name, head_font, INK, (dx + 52, dy + 4), px - 12 - dx - 52)
    branch = tech.branches_of(t)[t.branch]
    sub = f"{tech.ERAS[tech.era_of(t)][0]}  ·  {tech.TIER_NAMES[t.tier]}  ·  {branch}"
    if t.turning:
        sub = f"{tech.ERAS[tech.era_of(t)][0]}  ·  Grand tournant"
    elif t.drawn:
        sub += "  ·  " + draws.chance_text(state, state.viewer, shown)
    if t.cost:
        sub += f"  ·  {t.cost} pts"
        if st in ("disponible", "en_cours"):
            sub += f" (environ {shown_study(state, state.viewer, shown)[1]} sem.)"
    theme.text(screen, sub, r.tiny, NOTE, (dx + 52, dy + 25), px - 12 - dx - 52)
    screen.blit(_gradient_card(pw, 20, style["top"], style["bot"], 10), (px, dy + 10))
    pygame.draw.rect(screen, style["edge"], (px, dy + 10, pw, 20), 1, border_radius=10)
    screen.blit(pill, (px + 9, dy + 13))
    pygame.draw.line(screen, GOLD_DEEP, (dx + 12, dy + 42), (dx + dw - 12, dy + 42))
    left, right = lay["detail_cols"]
    lines = learning.detail_lines(state, state.viewer, shown)
    what = [ln for ln in lines if ln[1] in ("texte", "effet")]
    need = []
    mode = None
    for text, style_key in lines:
        # Une section : une note qui annonce une liste (« Il faut... : »).
        if style_key == "note" and text.rstrip().endswith(":") and text != "Effets :":
            mode = "need"
            need.append((text, "section"))
            continue
        if style_key == "note" and text.startswith("Apprentissage"):
            continue
        if mode == "need" or (style_key == "ok" and text.startswith("Connu de")):
            if style_key in ("ok", "manque", "info"):
                need.append((text.strip(), style_key))
    _column(r, left, "CE QU'IL FAIT", what, lay)
    if st == "connu":
        done = "Votre peuple l'a adopté : son pan est ouvert." if t.turning else "Votre peuple sait déjà faire cela."
        _column(r, right, "SAVOIR ACQUIS", [(done, "ok")], lay)
    elif st == "absent":
        _column(r, right, "IL NE VIENDRA PAS", need, lay)
    elif st == "ferme":
        _column(r, right, "UNE AUTRE VOIE", need, lay)
    else:
        _column(r, right, "CE QU'IL DEMANDE", missing_first(need), lay)
    if st != "connu":
        mx, my = fenetres.pointer()
        rect = lay["learn"]
        on = st == "disponible"
        hover = on and rect[0] <= mx <= rect[0] + rect[2] and rect[1] <= my <= rect[1] + rect[3]
        # Le bouton dit l'etat de la carte (STATE_LABEL) : "Verrouille" sous
        # le badge "Verrouille", pas "Pas encore" (le testeur, 2026-12-03).
        label = {"disponible": "Adopter" if t.turning else "Apprendre", "en_cours": "En cours", "ferme": "Autre voie", "verrouille": "Verrouillé"}.get(st, "Jamais" if st == "absent" else "Pas encore")
        lay["learn_label"] = label
        _button(screen, head_font, rect, label, on, hover)


def missing_first(need: list) -> list:
    """Ce qu'un savoir demande, ce qui MANQUE d'abord (sous "Il manque"),
    puis ce qui est deja la : le blocage se voit toujours, meme si la
    colonne est courte."""
    # Une ligne et ses precisions (les lignes "info" qui la suivent).
    groups: list = []
    for t, k in need:
        if k == "section":
            continue
        if k == "info" and groups:
            groups[-1].append((t, k))
        else:
            groups.append([(t, k)])
    missing = [line for g in groups if g[0][1] == "manque" for line in g]
    if not missing:
        return need
    rest = [line for g in groups if g[0][1] != "manque" for line in g]
    return [("Il manque :", "section")] + missing + ([("Déjà là :", "section")] + rest if rest else [])


FICHE_BG = (34, 26, 20)  # le fond de la fiche d'un savoir


def _column(r, rect, title: str, rows: list, lay: dict | None = None) -> None:
    """Une colonne de la fiche. Ce qui ne tient pas se lit quand meme : la
    derniere ligne dit combien il en reste ("… et 2 autres lignes :
    survolez pour les lire") et la souris dessus les donne toutes
    (theme.cut_at). Avant (2026-12-04, les testeurs) : "... et 1 autre,
    deja la (une fenetre plus grande les montre)" - rien pour les lire, et
    "deja la" meme quand c'etaient des effets."""
    screen = r.screen
    x, y, w, h = rect
    screen.blit(r.tiny.render(title, True, GOLD), (x, y))
    colors = {"texte": SOFT, "effet": (178, 205, 140), "ok": GOOD, "manque": BAD, "info": SOFT}
    # Le plan : chaque ligne, sa place.
    plan = []
    yy = y + 18
    for i, (text, kind) in enumerate(rows):
        if kind == "section":
            plan.append((i, kind, text.rstrip(" :"), True, yy))
            yy += 16
            continue
        indent = 18 if kind in ("effet", "ok", "manque", "info") else 0
        for k, part in enumerate(_wrap(r.tiny, text.strip(), w - indent - 4)):
            plan.append((i, kind, part, k == 0, yy))
            yy += 16
        yy += 2
    bottom = y + h
    shown = plan
    if plan and plan[-1][4] + 15 > bottom:
        # Une ligne de moins, pour dire ce qui reste ; jamais un titre de
        # section seul en bas.
        shown = [row for row in plan if row[4] + 16 + 15 <= bottom]
        while shown and shown[-1][1] == "section":
            shown.pop()
    # Une rangee commencee mais pas finie compte dans ce qui reste.
    cut_rows = {row[0] for row in plan if row not in shown}
    for i, kind, part, first, ly in shown:
        if kind == "section":
            # « Il manque », « Déjà là » : lisibles sur la fiche (4,5).
            screen.blit(r.tiny.render(part, True, theme.readable(GOLD_DIM, FICHE_BG)), (x, ly))
            continue
        indent = 18 if kind in ("effet", "ok", "manque", "info") else 0
        if first and kind == "effet":
            pygame.draw.polygon(screen, (178, 205, 140), [(x + 4, ly + 3), (x + 10, ly + 7), (x + 4, ly + 11)])
        elif first and kind == "ok":
            _tick(screen, x + 7, ly + 7)
        elif first and kind == "manque":
            _cross(screen, x + 7, ly + 7, 4)
        img = r.tiny.render(part, True, colors.get(kind, SOFT))
        screen.blit(img, (x + indent, ly))
        # Un mot du jeu (« Stabilité de vos villages : +3 ») : sa definition
        # au survol (lexique).
        theme.term_at(screen, (x + indent, ly, img.get_width(), 16), rows[i][0])
    record = {"drawn": [row[2] for row in shown], "more": None, "rest": ""}
    if cut_rows:
        rest = [i for i in sorted(cut_rows) if rows[i][1] != "section"]
        # Le reste, avec ses titres de section (ce qui manque, ce qui est la).
        words = []
        section = None
        for i, (text, kind) in enumerate(rows):
            if kind == "section":
                section = text.rstrip(" :")
                continue
            if i in cut_rows:
                if section is not None:
                    words.append(section + " :")
                    section = None
                words.append(("  " if any(k == "section" for _t, k in rows) else "") + text.strip())
        n = len(rest)
        more = f"… et {n} autre{'s' if n > 1 else ''} ligne{'s' if n > 1 else ''} : survolez pour {'les' if n > 1 else 'la'} lire"
        ly = shown[-1][4] + 18 if shown else y + 18
        img = r.tiny.render(more, True, NOTE)
        screen.blit(img, (x, ly))
        rest_text = "\n".join(words)
        theme.cut_at(screen, (x, ly, max(img.get_width(), w), 16), rest_text)
        record.update(more=more, rest=rest_text, at=(x, ly, max(img.get_width(), w), 16))
    if lay is not None:
        lay.setdefault("columns", {})[title] = record


TIP_BG = (53, 41, 31)  # le haut de la bulle d'une carte de l'arbre


def _hover_tip(r, state, tid: str, st: str, mx: int, my: int) -> None:
    t = tech.TECHS[tid]
    tribe = state.tribes.get(state.viewer)
    lines = [(t.name, INK), (STATE_LABEL[st], STYLE[st]["edge"])]
    effects = tech.lines_for(tribe, t)
    lines += [("+ " + line, (178, 205, 140)) for line in effects[:3]]
    if len(effects) > 3:
        lines.append((f"... et {len(effects) - 3} autre{'s' if len(effects) > 4 else ''} : cliquez pour la fiche", NOTE))
    if t.prereqs:
        lines.append(("Il faut : " + ", ".join(tech.TECHS[p].name for p in t.prereqs), SOFT))
    gone = draws.hidden(state)
    after = [a for a in tech.pan_of(tid) if a.id not in gone]
    if after and not t.turning:
        lines.append(("Mène à : " + ", ".join(a.name for a in after), SOFT))
    if t.turning:
        lines.append(("Ouvre : " + ", ".join(p.name for p in tech.pan_of(t.id) if p.id not in gone), TURN_GOLD))
    if t.drawn:
        lines.append((draws.chance_text(state, state.viewer, tid), (220, 190, 120)))
        if st == "absent":
            lines.append((draws.why_absent(state, state.viewer, tid), STYLE["absent"]["text"]))
    if st == "ferme":
        lines.append((f"Fermé : vous avez pris {tech.VOIES[tech.voie_of(tribe)].name.lower()}, pour tout l'âge du bronze", STYLE["ferme"]["text"]))
    if t.voie and t.turning and st != "ferme" and tribe is not None and t.id not in tribe.knowledge:
        others = ", ".join(v.name.lower() for v in tech.VOIES.values() if v.id != t.voie)
        lines.append((f"Un choix pour tout l'âge : l'adopter vous ferme {others}", C.alerte))
    if st in ("attente", "verrouille"):
        # Ce qui manque, tout de suite (sans cliquer).
        missing = learning.missing_lines(state, state.viewer, tid)
        for text in missing[:4]:
            lines.append(("Il manque : " + text, BAD))
        if any(c.kind == "res" for c in t.conds) and any(" près " in m for m in missing):
            lines.append(("Où sont ces ressources : la carte des Ressources (touche R)", NOTE))
        if len(missing) > 4:
            lines.append((f"... et {len(missing) - 4} autres : cliquez pour la fiche", NOTE))
        elif not missing:
            lines.append(("Cliquez pour voir ce qu'il demande", NOTE))
    # Les mots du jeu qu'on ne devine pas (stabilité, renommée...) : leur
    # definition a la fin (lexique).
    lines += [(row[0], NOTE) for row in theme.with_terms(lines)[len(lines):]]
    # Une ligne trop longue revient a la ligne (jamais hors de l'ecran).
    sw, sh = r.screen.get_size()
    most = min(520, sw - 40)
    rows = [(part, color) for text, color in lines for part in _wrap(r.tiny, text, most - 20)]
    w = max(r.tiny.size(text)[0] for text, _c in rows) + 20
    h = 10 + 16 * len(rows)
    x = max(4, min(mx + 16, sw - w - 8))
    y = max(4, min(my + 18, sh - h - 8))
    card = _gradient_card(w, h, TIP_BG, (34, 25, 20), 6)
    r.screen.blit(card, (x, y))
    pygame.draw.rect(r.screen, GOLD_DIM, (x, y, w, h), 1, border_radius=6)
    yy = y + 6
    shown = []
    for text, color in rows:
        # Chaque ligne se lit (2026-12-04 : « Verrouillé » dans la couleur du
        # bord de sa carte, brun sur brun, ne se voyait pas) : 4,5 de contraste.
        color = theme.readable(color, TIP_BG)
        r.screen.blit(r.tiny.render(text, True, color), (x + 10, yy))
        shown.append((text, color))
        yy += 16
    r.tip_drawn = shown
    # Une bulle a la fois (theme.end_frame n'en pose pas une autre).
    theme.note_tip((x, y, w, h))
