"""LES MISES EN PAGE de l'interface : ou est chaque chose a l'ecran.

Des fonctions PURES (rectangles, cases visees par la souris) : la barre du
haut, les onglets et panneaux lateraux, l'arbre des savoirs (sa toile et sa
camera), les cartes de bande, les nouvelles, la projection de la carte. Le
dessin est ailleurs (render.py, render_*.py) ; les tests s'en servent sans
fenetre. Le plus bas des modules de l'interface : il n'importe que la
simulation et theme.py.
"""

from __future__ import annotations

import math

from src.kora import glisse, numbers, points, rive, tech, tree_graph
from src.kora.globe import DIST_FAR, FOCUS_ZOOM, hex_to_globe_screen, limb_radius, point_to_globe_screen, zoom_from_dist
from src.kora.log import FILTER_ALL, LogKind
from src.kora.types import Hex, OrderKind
from src.kora.vision import enemy_band_visible
from src.kora.world import axial_to_offset


def page_layout(area) -> dict:
    """area : la place sous la barre des onglets (toile + fiche)."""
    x0, y0, w, h = area
    lw = int(w * 0.48)
    left = (x0, y0, lw, h)
    right = (x0 + lw + 16, y0, w - lw - 16, h)
    top = y0 + 52
    calc_h = 118
    card_h = max(52, min(96, (h - (top - y0) - calc_h - 14) // 4 - 8))
    bases = {}
    for i, base in enumerate(numbers.BASE_ORDER):
        cy = top + i * (card_h + 8)
        card = (x0, cy, lw, card_h)
        btn = (x0 + lw - 12 - 150, cy + (card_h - 28) // 2, 150, 28)
        bases[base] = {"card": card, "btn": btn}
    calc = (x0, top + 4 * (card_h + 8) + 6, lw, calc_h)
    rows = len(numbers.OPS) + 1
    row_top = y0 + 52
    row_h = max(48, min(86, (h - (row_top - y0) - 8) // rows - 6))
    ops = {}
    for i, op in enumerate(numbers.OPS):
        ops[op[0]] = (right[0], row_top + i * (row_h + 6), right[2], row_h)
    later = (right[0], row_top + len(numbers.OPS) * (row_h + 6), right[2], row_h)
    return {"left": left, "right": right, "bases": bases, "calc": calc, "ops": ops, "later": later}


def numbers_items(lay: dict) -> dict:
    """Le bouton de l'onglet des nombres : la base se choisit dans Pays, Lois."""
    return {"nlaws": lay["bases"][10]["btn"]}


# La largeur ou Peuples se lit (2026-12-09, mesure : a 858 pixels, « En
# guerre » passe sous « Votre force » et les quatre colonnes des actions se
# coupent ; a 938, tout se lit).
PEOPLES_MIN = 930
# Peuples sans aucun peuple connu : sa taille (panel_box, empty).
PEOPLES_EMPTY = (480, 150)
# Le Journal vide : la hauteur de sa ligne « rien encore » (side_layout).
JOURNAL_EMPTY_H = 44


def panel_box(width: int, height: int, panel: str, tab_w: int = 66, aside: int = 0, strip: int = 0, empty: bool = False, content_h: int | None = None) -> tuple:
    top = HUD_HEIGHT + 12
    if panel == "peuples" and empty:
        # UNE FENETRE A LA TAILLE DE CE QU'ELLE MONTRE (2026-12-10, septieme
        # tour, le testeur : Peuples prenait tout l'ecran pour deux lignes,
        # « Vous ne connaissez encore aucun autre peuple ») : aucun peuple
        # connu, une petite fenetre contre les onglets, comme Tribu ; la carte
        # reste visible.
        bw, bh = PEOPLES_EMPTY
        return (width - tab_w - bw - 8, top, bw, bh)
    if panel == "peuples":
        # Le conseil des peuples (2026-10-18) : toute la largeur, comme le
        # village ; moins la colonne de la fiche du tutoriel ouverte (aside),
        # ou sous son bandeau (strip) quand la colonne ne laisserait pas a
        # Peuples sa largeur (render_tutoriel.panel_aside, panel_strip : la
        # fiche reste en haut a gauche et ne cache rien, 2026-12-09).
        left = 12 + aside
        top += strip
        return (left, top, max(760 - aside, width - tab_w - 8 - left), max(420, height - top - 14))
    if panel == "tribu":
        bw = max(540, min(680, width - tab_w - 24))
    else:
        bw = max(600, min(880, width - tab_w - 24))
    bh = max(420, min(660, height - top - 14))
    if panel == "tribu" and content_h:
        # A la taille de ce qu'elle montre (2026-12-10, septieme tour : un
        # seul clan dans 660 pixels de haut) : content_h, la hauteur de ses
        # lignes (render_panels.tribe_height).
        bh = min(bh, max(240, content_h))
    return (width - tab_w - bw - 8, top, bw, bh)


# LE CONSEIL DES PEUPLES (render_peuples.py) : des filtres, la liste qui
# defile (molette, barre a glisser, clic dans sa rainure), la fiche (un
# en-tete, trois cartes, les savoirs) et les actions en quatre familles.
PEOPLE_FILTERS = (("tous", "Tous"), ("cordiaux", "Cordiaux"), ("mefiants", "Méfiants"), ("hostiles", "Hostiles"), ("guerre", "En guerre"))
PEOPLE_ROW = 54


def peoples_layout(box: tuple, vivant: bool = False) -> dict:
    """vivant : l'arbre pousse tout seul ; « Comment ils vivent » (render_peuples) prend deux lignes de plus, une dans une petite fenetre."""
    bx, by, bw, bh = box
    filters = {key: (bx + 200 + i * 112, by + 22, 104, 26) for i, (key, _l) in enumerate(PEOPLE_FILTERS)}
    lw = 300 if bw >= 1300 else 262
    lx, ly = bx + 16, by + 66
    lh = by + bh - 14 - ly
    visible = max(1, (lh + 4) // PEOPLE_ROW)
    track = (lx + lw + 4, ly, 8, visible * PEOPLE_ROW - 4)
    fx = lx + lw + 22
    fw = bx + bw - 16 - fx
    short = bh < 700
    head = (fx, ly, fw, 92 if short else 100)
    cards_y = head[1] + head[3] + 12
    card_h = 118 if short else 150
    cw3 = (fw - 24) // 3
    cards = [(fx + i * (cw3 + 12), cards_y, cw3, card_h) for i in range(3)]
    know_y = cards_y + card_h + 10
    know_h = 26 if not vivant else 48 if short else 68
    acts_y = know_y + know_h + 6
    gw = (fw - 36) // 4
    cols = [(fx + i * (gw + 12), acts_y, gw, by + bh - 14 - acts_y) for i in range(4)]
    return {
        "box": box, "filters": filters, "list": (lx, ly, lw, lh), "visible": visible, "track": track,
        "head": head, "cards": cards, "know": (fx, know_y, fw, know_h), "cols": cols,
    }


def people_rows(lay: dict, n: int, top: int) -> list:
    """[(index, rectangle)] : les lignes de la liste qu'on voit, a partir de top."""
    lx, ly, lw, _lh = lay["list"]
    top = clamp_people_top(lay, n, top)
    return [(i, (lx, ly + (i - top) * PEOPLE_ROW, lw, PEOPLE_ROW - 4)) for i in range(top, min(n, top + lay["visible"]))]


def clamp_people_top(lay: dict, n: int, top: int) -> int:
    return max(0, min(int(top), n - lay["visible"]))


def people_thumb(lay: dict, n: int, top: int):
    """La poignee de la barre de defilement (None : tout tient)."""
    if n <= lay["visible"]:
        return None
    x, y, w, h = lay["track"]
    th = max(24, int(h * lay["visible"] / n))
    span = max(1, n - lay["visible"])
    ty = y + int((h - th) * clamp_people_top(lay, n, top) / span)
    return (x - 2, ty, w + 4, th)


def people_top_at(lay: dict, n: int, thumb_y: float) -> int:
    """La premiere ligne pour une poignee tiree jusqu'a thumb_y (son haut)."""
    thumb = people_thumb(lay, n, 0)
    if thumb is None:
        return 0
    _x, y, _w, h = lay["track"]
    room = max(1, h - thumb[3])
    return clamp_people_top(lay, n, round((thumb_y - y) / room * (n - lay["visible"])))


# Le rail des onglets (a droite) : une pastille par onglet, icone et nom.
TAB_W = 62


TAB_H = 54


def split_hint(label: str) -> tuple:
    """ "Scinder [S]" -> ("Scinder", "S")."""
    if label.endswith("]") and "[" in label:
        head, _sep, key = label[:-1].rpartition("[")
        return head.strip(), key.strip()
    return label, ""


HEX_SIZE = 8


MIN_ZOOM = 0.10


MAX_ZOOM = 4.8


OVERVIEW_HEX_PX = 3.2


HUD_HEIGHT = 52


# Au-dela de ce recul de camera, les chiffres des bandes deviennent du bruit.
LABEL_DIST = 1.9


JOURNAL_COLS = 38


def wrap_text(text: str, cols: int) -> list[str]:
    words = text.split(" ")
    lines: list[str] = []
    cur = ""
    for word in words:
        if cur and len(cur) + 1 + len(word) > cols:
            lines.append(cur)
            cur = word
        else:
            cur = f"{cur} {word}" if cur else word
    if cur:
        lines.append(cur)
    return lines or [""]


_SQUARE = 22


_GAP = 5


def hud_layout(width: int) -> dict:
    """Le bandeau du haut : la saison a gauche, le temps au centre, le peuple
    a droite. Rectangles cliquables : pause, vitesses, bandeau (le dessin y
    ajoute l'etiquette "En pause", pause_tag, DANS la barre a droite des
    vitesses, le bord droit du temps, time_end, et ce qu'il a montre, shown)."""
    cy = (HUD_HEIGHT - 34) // 2
    pause_x = max(300, width // 2 - 110)
    pause = (pause_x, cy, 34, 34)
    speeds = {}
    x = pause_x + 34 + 10
    for n in range(1, 6):
        speeds[n] = (x, cy + 4, 26, 26)
        x += 26 + 4
    return {"pause": pause, "speeds": speeds, "bar": (0, 0, width, HUD_HEIGHT)}


def _contains(rect: tuple[int, int, int, int], mx: int, my: int) -> bool:
    x, y, w, h = rect
    return x <= mx <= x + w and y <= my <= y + h


def _grow(rect, m: int) -> tuple:
    """Le rectangle agrandi de m pixels de chaque cote."""
    x, y, w, h = rect
    return (x - m, y - m, w + 2 * m, h + 2 * m)


def hud_hit(layout: dict, mx: int, my: int):
    # L'etiquette de la pause (render.Renderer._draw_pause_tag) : venue
    # seule, elle mene a sa cause ; sinon elle relance le temps, comme le
    # bouton (partie.Play.pause_tag_click).
    if "pause_tag" in layout and _contains(layout["pause_tag"], mx, my):
        return "pause_tag"
    if _contains(layout["pause"], mx, my):
        return "pause"
    if "age" in layout and _contains(layout["age"], mx, my):
        return "age"
    if "savoir" in layout and _contains(layout["savoir"], mx, my):
        return "savoir"
    # La saison de la bande (render.Renderer.hud_season) : la camera y va.
    if "season" in layout and _contains(layout["season"], mx, my):
        return "season"
    for key, rect in layout.get("accounts", {}).items():
        if _contains(rect, mx, my):
            return ("account", key)
    for n, rect in layout["speeds"].items():
        if _contains(rect, mx, my):
            return ("speed", n)
    if _contains(layout["bar"], mx, my):
        return "bar"
    return None


MENU_ITEMS = (
    # "Retour à la partie" (2026-12-08, quatrieme tour : "Reprendre" ne
    # relancait pas le temps arrete, et le promettait) : le menu se ferme,
    # le temps garde son etat ; la barre dit comment le relancer.
    ("reprendre", "Retour à la partie"),
    ("sauvegarder", "Sauvegarder"),
    ("copie", "Sauvegarder une copie"),
    ("reglages", "Réglages"),
    ("principal", "Menu principal"),
    ("quitter", "Quitter"),
)


def menu_layout(width: int, height: int) -> dict:
    n = len(MENU_ITEMS)
    box_w, box_h = 320, 104 + n * 48
    bx = (width - box_w) // 2
    by = (height - box_h) // 2
    items = {}
    y = by + 84
    for key, _label in MENU_ITEMS:
        items[key] = (bx + 30, y, box_w - 60, 38)
        y += 48
    return {"box": (bx, by, box_w, box_h), "items": items}


def menu_hit(layout: dict, mx: int, my: int):
    for key, rect in layout["items"].items():
        if _contains(rect, mx, my):
            return key
    return None


def fight_panel_layout(width: int, height: int, n_lines: int) -> dict:
    bw = 290
    bh = 22 + 24 + 18 * max(0, n_lines - 1) + 12
    bx, by = 12, HUD_HEIGHT + 12
    close = (bx + bw - 80, by + 8, 66, 22)
    return {"box": (bx, by, bw, bh), "close": close}


def fight_panel_hit(layout: dict, mx: int, my: int):
    if not layout:
        return None
    if _contains(layout["close"], mx, my):
        return "close"
    if _contains(layout["box"], mx, my):
        return "panel"
    return None


# LA FICHE DE LA BANDE EST PETITE, ET SE DEPLIE (2026-12-20, sa demande : « les
# interfaces de description prennent trop de place [...] on dirait un site
# couvert de pub » ; elle faisait 570 x 335, 15 % de la carte). REPLIEE (par
# defaut) : le nom, les gens, les jauges, une rangee de boutons a icone ; une
# ligne de plus quand quelque chose menace ou bloque. DEPLIEE (la pointe au
# bout de ses boutons, la touche O) : les gens, le chef, le lieu, la prevision,
# les boutons avec leur nom. Le dessin : render_fiche.py.
BAND_CARD_W = 400
BAND_CARD_OPEN_W = 470


BAND_BUTTONS = (
    ("split", "Scinder [S]"),
    ("merge", "Réunir [F]"),
    ("next", "Suivante"),
    ("chief", "Chef ici"),
    ("village", "Village [V]"),
    ("camp", "Camper [C]"),
    ("deposit", "Déposer [K]"),
    ("withdraw", "Reprendre"),
    ("honor", "Honorer [H]"),
    ("army", "Troupe [L]"),
)


# Les colonnes des boutons de la fiche depliee : la place que demande, dans
# chaque colonne, son plus long libelle (icone et touche comprises), quelle que
# soit la bande : « Détacher [S] », « Lever le camp [C] », « Dissoudre [L] »...
# (2026-12-02 : a 95 pixels chacun, une icone s'effacait ici et pas a cote ;
# une rangee garde une meme allure). tests/test_fiche_de_la_bande.py verifie
# que chaque libelle tient, icone comprise.
BAND_COLUMNS = (105, 124, 95, 97)


# Arreter une marche (2026-12-08, cinquieme tour) : le bouton de la fiche
# (render_fiche.py), sa touche, sa bulle ; jamais un
# simple clic sur la bande (2026-12-12, tour 8 ter : il defaisait sans le dire
# la marche qui la sauvait ; partie_carte.click_map).
# Ses mots disent ce qu'est l'unite (2026-12-09, sixieme tour : "la bande"
# se disait d'un clan) : bands.unit_word donne "le clan", "la bande" ou "la
# troupe" ; HALT_HINT est celui de la bande du chef. DEPUIS LE 2026-12-20, il
# est toujours la, au bout des ordres, eteint quand rien ne marche.
HALT_LABEL = "Arrêter [Q]"


def halt_hint(word: str = "la bande", fem: bool = True) -> str:
    return f"{word[:1].upper()}{word[1:]} reste là où {'elle' if fem else 'il'} est."


HALT_HINT = halt_hint()


def can_halt(state, band) -> bool:
    """La marche de cette bande peut s'arreter (le bouton "Arrêter [Q]" de sa
    fiche, la touche Q : partie_carte.halt_band) : une
    bande du joueur qui marche, ni en repli, ni rentrant au village, ni un
    village."""
    return (
        band is not None
        and bool(band.path)
        and band.tribe_id == state.viewer
        and not band.retreating
        and not band.homebound
        and not band.village
    )


def _overlap(a, b) -> bool:
    return a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]


def card_covers(box, pawn, more: int = 0) -> bool:
    """Le jeton (x, y, rayon a l'ecran) est-il sous la fiche ou a moins de
    CARD_CLEAR pixels de son bord (son nombre, a droite, compte) ? more : une
    marge de plus."""
    if not box or box[2] <= 0 or pawn is None:
        return False
    x, y, r = pawn
    m = r + CARD_CLEAR + more
    return box[0] - m - 26 <= x <= box[0] + box[2] + m and box[1] - m <= y <= box[1] + box[3] + m


def pawn_rect(pawn) -> tuple:
    """Le jeton (x, y, rayon) et son nombre, a sa droite : un rectangle."""
    x, y, r = pawn
    return (int(x - r - 3), int(y - r - 3), int(2 * r + 32), int(2 * r + 6))


def card_hides(box, pawn=None, things=()) -> list:
    """CE QUE LA FICHE CACHE DE SA CHOSE (2026-12-11, huitieme tour) : les
    rectangles du jeton (pawn : x, y, rayon), du but du chemin et du repere
    du conseil, avec leurs etiquettes (things), qui touchent sa boite. La
    fiche ne bouge pas pour eux : elle s'efface (render.draw_band_card)."""
    if not box or box[2] <= 0:
        return []
    out = [pawn_rect(pawn)] if pawn is not None and card_covers(box, pawn) else []
    return out + [tuple(r) for r in things if r and _overlap(box, r)]


CARD_PAD = 10
CARD_HEAD_H = 34  # le titre : la barre qui s'attrape (fenetres.py)
CARD_BARS_H = 30  # les jauges repliees : le nom, le nombre, la rainure
CARD_NOTES_H = 52  # depliees : leur note dessous
CARD_LINE_H = 18
CARD_SLOT_H = 24  # la ligne de ce qui menace ou bloque (repliee)
CARD_BTN = 28
CARD_BTN_STEP = 32  # une rangee de boutons, depliee
CARD_FOOT = 8
CARD_FOLD_W = 23  # la pointe, au bout des boutons (repliee)


def band_card_box(width: int, height: int, bh: int, bw: int = BAND_CARD_W) -> tuple:
    """LA PLACE DE DEPART DE LA FICHE (2026-12-11, huitieme tour) : en bas a
    gauche, au-dessus du bouton des cartes (sa boite se lit : map_mode_layout) ;
    son bas ne bouge pas (ses boutons non plus), sa hauteur suit ses lignes.
    Le joueur la pose ou il veut (2026-12-20 : fenetres.py, cle « card ») ;
    sa place est gardee comme un ecart a celle-ci."""
    button = map_mode_layout(width, height)["button"]
    return (button[0], button[1] - 8 - bh, bw, bh)


def band_card_height(open_: bool = False, n_lines: int = 0, slot: int = 0) -> int:
    """La hauteur de la fiche. n_lines : les lignes de texte (depliee) ; slot :
    la hauteur de ce qui menace (0 : rien)."""
    if not open_:
        return CARD_HEAD_H + CARD_BARS_H + slot + 8 + CARD_BTN + CARD_FOOT
    return CARD_HEAD_H + CARD_NOTES_H + CARD_LINE_H * n_lines + slot + 6 + 2 * CARD_BTN_STEP + CARD_BTN + CARD_FOOT


def band_card_layout(width: int, height: int, n_lines: int = 0, avoid=None, open_: bool = False, slot: int = 0, below: bool = False, at=(0, 0)) -> dict:
    """La fiche de l'unite choisie, a sa place de depart (band_card_box).
    SES BOUTONS NE BOUGENT JAMAIS (2026-12-11, huitieme tour ; les deux
    testeurs et le joueur : « les boutons toujours au meme endroit » ; apres
    « Scinder », elle sautait, et le second clic par reflexe tombait sur la
    carte) : son bas est fixe, ce qui vient en plus (n_lines, slot) la fait
    grandir vers le haut. below : contre le haut de l'ecran, ce qui menace
    (la prevision, depliee) se pose sous les boutons, qui restent a leur place.
    Repliee : une rangee, chaque ordre toujours a la meme place, « Arrêter »
    au bout, puis la pointe qui la deplie ("fold"). Depliee : trois rangees de
    quatre, la pointe au meme bout, sous la meme souris.
    avoid : le panneau ouvert, a sa place de depart ; s'il couvre plus de la
    moitie de la fiche posee a l'ecart `at` (l'arbre, Peuples en grand), elle
    se cache ("hidden") et revient quand il se ferme ; s'il n'en couvre qu'un
    coin (un petit ecran), elle reste dessous, a sa place.
    Rend "box", "buttons" (les ordres et "halt"), "fold", "head" (le titre),
    "bars" (les jauges), "text" (les lignes), "row" (ce qui menace)."""
    bw = BAND_CARD_OPEN_W if open_ else BAND_CARD_W
    bh = band_card_height(open_, n_lines, slot)
    bx, by, bw, bh = band_card_box(width, height, bh, bw)
    if below:
        by += slot
    seen = (bx + at[0], by + at[1], bw, bh)
    if avoid and avoid[2] > 0 and _overlap(seen, avoid):
        ox = min(seen[0] + bw, avoid[0] + avoid[2]) - max(seen[0], avoid[0])
        oy = min(seen[1] + bh, avoid[1] + avoid[3]) - max(seen[1], avoid[1])
        if ox * oy * 2 > bw * bh:
            return {"box": (0, 0, 0, 0), "buttons": {}, "hidden": True}
    inner = (bx + CARD_PAD + 4, bw - 2 * CARD_PAD - 8)
    lay = {"box": (bx, by, bw, bh), "head": (bx, by, bw, CARD_HEAD_H), "buttons": {}}
    y = by + CARD_HEAD_H
    keys = [key for key, _label in BAND_BUTTONS] + ["halt"]
    if not open_:
        lay["bars"] = (inner[0], y + 2, inner[1], CARD_BARS_H)
        lay["text"] = (inner[0], y + CARD_BARS_H, inner[1], 0)
        y += CARD_BARS_H
        row = (inner[0], y + 2, inner[1], max(0, slot - 2))
        if not below:
            y += slot
        y += 8
        if below:
            row = (inner[0], y + CARD_BTN + 4, inner[1], max(0, slot - 2))
        lay["row"] = row
        gap = 3
        room = bw - 2 * CARD_PAD - CARD_FOLD_W - 8
        w = (room - gap * (len(keys) - 1)) // len(keys)
        for i, key in enumerate(keys):
            lay["buttons"][key] = (bx + CARD_PAD + i * (w + gap), y, w, CARD_BTN)
        lay["fold"] = (bx + bw - CARD_PAD - CARD_FOLD_W, y, CARD_FOLD_W, CARD_BTN)
        return lay
    lay["bars"] = (inner[0], y + 2, inner[1], CARD_NOTES_H)
    y += CARD_NOTES_H
    lay["text"] = (inner[0], y, inner[1], CARD_LINE_H * n_lines)
    y += CARD_LINE_H * n_lines
    if below:
        lay["row"] = (inner[0], y + 6 + 2 * CARD_BTN_STEP + CARD_BTN + 4, inner[1], slot)
    else:
        lay["row"] = (inner[0], y, inner[1], slot)
        y += slot
    y += 6
    gap = 6
    room = bw - 2 * CARD_PAD - gap * (len(BAND_COLUMNS) - 1)
    total = sum(BAND_COLUMNS)
    edges = [room * sum(BAND_COLUMNS[:c]) // total for c in range(len(BAND_COLUMNS) + 1)]
    for i, key in enumerate(keys + ["fold"]):
        col, line = i % len(BAND_COLUMNS), i // len(BAND_COLUMNS)
        rect = (bx + CARD_PAD + edges[col] + col * gap, y + line * CARD_BTN_STEP, edges[col + 1] - edges[col], CARD_BTN)
        if key == "fold":
            lay["fold"] = rect
        else:
            lay["buttons"][key] = rect
    return lay


MAP_MODES = (
    ("relief", "Relief"),
    ("zones", "Influence [Z]"),
    ("suzerains", "Suzerains [U]"),
    ("tournants", "Tournants [I]"),
    ("ressources", "Ressources [R]"),
    ("commerce", "Commerce [X]"),
)


# La fiche de la bande ne la cache pas (band_card_layout) : le jeton a au
# moins tant de pixels de son bord.
CARD_CLEAR = 8
# Sa place la plus a gauche en bas : a droite de la colonne de gauche
# (COL_X + COL_W, plus bas), qu'elle ne coupe pas.
CARD_LEFT_MIN = 306
# La souris sur la fiche ou a tant de pixels d'elle : elle reste pleine, meme
# si sa chose passe dessous (on allait cliquer un de ses ordres).
CARD_HOLD = 40
# VOS CHOSES SOUS UNE DALLE ONT UN ONGLET A SON BORD (2026-12-12, tour 8
# quater ; les deux testeurs : les fenetres rondes percees dans la fiche de la
# bande pour montrer ce qui etait dessous, depuis le 2026-12-11, cachaient son
# texte, « 2 anciens », « hiver ici », la puce « Arrêter ici [Q] », et la
# moitie du bouton « Arrêter Q » : un clic sur sa moitie cachee allait a la
# carte et n'arretait pas la marche ; dans une nouvelle, « querelle »). Une
# dalle posee sur la carte (la fiche, une nouvelle, la colonne de gauche) se
# lit en entier et ses boutons restent des boutons ; vos bandes, le but de la
# marche et le repere du conseil dessous ont chacun un ONGLET hors de la
# dalle, sur son bord le plus proche (under_tabs), sa pointe vers eux ; un
# clic y mene la camera (et choisit la bande), jamais un ordre. Comme un
# signe hors de l'ecran (render.Renderer._advice_edge).
UNDER_TAB_GAP = 10  # entre la dalle et l'onglet : sa pointe
UNDER_TAB_STEP = 8
# Glisse le long du bord de tant de pixels au plus (de chaque cote).
UNDER_TAB_REACH = 240


def _under_tab_at(slab, side: str, c: float, tw: int, th: int) -> tuple:
    """L'onglet de taille (tw, th) sur le bord `side` de la dalle, centre en
    c le long de ce bord (sans depasser la dalle)."""
    sx, sy, sw, sh = slab
    if side in ("haut", "bas"):
        x = int(max(sx, min(sx + sw - tw, c - tw / 2)))
        y = sy - th - UNDER_TAB_GAP if side == "haut" else sy + sh + UNDER_TAB_GAP
        return (x, int(y), tw, th)
    y = int(max(sy, min(sy + sh - th, c - th / 2)))
    x = sx - tw - UNDER_TAB_GAP if side == "gauche" else sx + sw + UNDER_TAB_GAP
    return (int(x), y, tw, th)


def under_tabs(slabs, things, area, avoid=()) -> list:
    """LES ONGLETS DE CE QUI EST SOUS UNE DALLE. slabs : les dalles (x, y, w,
    h) ; things : [(cle, (x, y) son milieu a l'ecran, (largeur, hauteur) de
    son onglet)], dans l'ordre d'importance ; area : (x0, y0, x1, y1), ou un
    onglet peut aller ; avoid : ce qu'il ne couvre pas (les panneaux, vos
    bandes vues, les reperes). Pour chaque chose dont le milieu est sous une
    dalle : son onglet sur le bord de la dalle le plus proche d'elle dont le
    dehors est libre (ni hors de area, ni sur une dalle, ni sur avoid, ni sur
    un autre onglet), glisse le long de ce bord s'il le faut ; aucun s'il n'y
    a nulle part la place. Rend [(cle, rect, cote, dalle)]."""
    slabs = [tuple(int(v) for v in s) for s in slabs if s and len(s) == 4 and s[2] > 0 and s[3] > 0]
    taken = [tuple(r) for r in avoid if r and len(r) == 4]
    out = []
    x0, y0, x1, y1 = area
    for key, (cx, cy), (tw, th) in things:
        slab = next((s for s in slabs if s[0] <= cx <= s[0] + s[2] and s[1] <= cy <= s[1] + s[3]), None)
        if slab is None:
            continue
        sx, sy, sw, sh = slab
        sides = sorted(((cy - sy, 0, "haut"), (sy + sh - cy, 1, "bas"), (cx - sx, 2, "gauche"), (sx + sw - cx, 3, "droite")))
        found = None
        for _d, _k, side in sides:
            along, span = (cx, sw) if side in ("haut", "bas") else (cy, sh)
            for k in range(int(min(span, UNDER_TAB_REACH) // UNDER_TAB_STEP) + 1):
                for sign in ((1,) if k == 0 else (1, -1)):
                    rect = _under_tab_at(slab, side, along + sign * k * UNDER_TAB_STEP, tw, th)
                    if rect[0] < x0 or rect[1] < y0 or rect[0] + rect[2] > x1 or rect[1] + rect[3] > y1:
                        continue
                    # La pointe aussi (entre l'onglet et la dalle) : libre.
                    reach = _grow_toward(rect, side)
                    if any(_overlap(reach, s) for s in slabs) or any(_overlap(reach, t) for t in taken):
                        continue
                    found = (rect, side)
                    break
                if found:
                    break
            if found:
                break
        if found is None:
            continue
        out.append((key, found[0], found[1], slab))
        taken.append(_grow_toward(found[0], found[1]))
    return out


def _grow_toward(rect, side: str) -> tuple:
    """L'onglet et sa pointe (UNDER_TAB_GAP - 2 pixels vers la dalle)."""
    x, y, w, h = rect
    g = UNDER_TAB_GAP - 2
    if side == "haut":
        return (x, y, w, h + g)
    if side == "bas":
        return (x, y - g, w, h + g)
    if side == "gauche":
        return (x, y, w + g, h)
    return (x - g, y, w + g, h)


# Petit (2026-12-20 : 270 x 34 pour deux mots) : l'icone et le nom de la carte ;
# sa liste, plus large, au clic.
MAP_BUTTON_W = 128
MAP_BUTTON_H = 30
MAP_LIST_W = 190
MAP_ITEM_H = 32
# Les legendes des modes de carte : en haut a droite, sous la barre.
MAP_LEGEND_W = 620


def map_mode_layout(width: int, height: int, open_: bool = False, panel=None) -> dict:
    """Le bouton des modes de carte, en bas a gauche de l'ecran ; ouvert, la
    liste des modes se deroule au-dessus de lui. "legend" : la place des
    legendes (en haut a droite, a gauche des onglets ; et a gauche du panneau
    ouvert `panel`, le journal par exemple : 2026-12-02, un testeur, la
    colonne de droite de la legende des ressources passait dessous). Sa
    largeur peut tomber a 0 : pas de place, pas de legende."""
    button = (12, height - MAP_BUTTON_H - 12, MAP_BUTTON_W, MAP_BUTTON_H)
    items = {}
    if open_:
        y = button[1] - 6 - len(MAP_MODES) * MAP_ITEM_H
        for key, _label in MAP_MODES:
            items[key] = (12, y, MAP_LIST_W, MAP_ITEM_H - 2)
            y += MAP_ITEM_H
    right = width - TAB_W - 14
    if panel is not None and panel[2] > 0:
        right = min(right, panel[0] - 12)
    lw = max(0, min(MAP_LEGEND_W, right - 12))
    return {"button": button, "items": items, "legend": (right - lw, HUD_HEIGHT + 8, lw)}


def map_mode_hit(layout: dict, mx: int, my: int):
    """Un mode de la liste ouverte, "menu" (le bouton), ou None."""
    if not layout:
        return None
    for key, rect in layout.get("items", {}).items():
        if _contains(rect, mx, my):
            return key
    if _contains(layout["button"], mx, my):
        return "menu"
    return None


TOAST_W = 360
# La colonne de gauche (render_objectifs, les cartes a decider de
# render_panels) : sa place, sa largeur.
COL_X = 10
COL_W = 272


# Sous un panneau de cote ouvert (Tribu, le journal), la place des nouvelles
# s'il en reste au moins tant (une nouvelle de deux lignes).
TOAST_UNDER_MIN = 60


def _beside_card(top: int, bottom: int, card) -> tuple[int, int]:
    """La fiche de la bande posee par le joueur dans la colonne des nouvelles
    (2026-12-20) : elles prennent le plus grand des deux cotes, au-dessus
    d'elle ou dessous."""
    above, below = min(bottom, card[1] - 10), max(top, card[1] + card[3] + 10)
    return (top, above) if above - top >= bottom - below else (below, bottom)


def toast_box(width: int, height: int, panel=None, card=None) -> tuple[int, int, int, int]:
    """Le bloc des nouvelles, en bas a droite : a gauche des onglets (et du
    panneau ouvert), a droite de la carte de bande (au-dessus d'elle si la
    place manque), sous le bandeau des situations. Les nouvelles s'y
    empilent depuis le bas.
    UN PANNEAU DE COTE OUVERT (2026-12-08, cinquieme tour, le testeur : Tribu
    ou le journal ouvert, les nouvelles passaient sur la carte, pres de la
    bande, et sous le bord du panneau) : elles vont SOUS le panneau, dans le
    coin en bas a droite, s'il y reste TOAST_UNDER_MIN pixels ; sinon a sa
    droite, s'il a ete deplace et laisse la place (fenetres.py, 2026-12-09 :
    a sa place de depart, il touche le rail) ; sinon AU-DESSUS de lui, s'il
    a ete descendu et laisse la place (2026-12-10, tour 7, le testeur : le
    journal descendu couvrait le coin, la nouvelle « L'automne commence »
    flottait a sa gauche, au milieu de la carte) ; sinon a sa gauche, comme
    avant."""
    right = width - TAB_W - 14
    if panel is not None and panel[2] > 0 and panel[0] > width * 0.3:
        top = panel[1] + panel[3] + 10
        if height - 14 - top >= TOAST_UNDER_MIN:
            bw = min(TOAST_W, panel[2])
            under = (panel[0] + panel[2] - bw, top, bw, height - 14 - top)
            # Pas sous la fiche de la bande (2026-12-09, joue : le journal
            # glisse au-dessus d'elle, les nouvelles allaient dessous et la
            # fiche les cachait) : alors a sa droite ou a sa gauche.
            if not (card is not None and card[2] and under[0] < card[0] + card[2] and under[0] + bw > card[0] and card[1] < under[1] + under[3]):
                return under
    if panel is not None and panel[2] > 0 and right - (panel[0] + panel[2] + 12) >= 220:
        bw = min(TOAST_W, right - (panel[0] + panel[2] + 12))
        top, bottom = HUD_HEIGHT + 104, height - 14
        if card is not None and card[2] and right - bw < card[0] + card[2] and right > card[0]:
            top, bottom = _beside_card(top, bottom, card)
        return (right - bw, top, bw, max(0, bottom - top))
    if panel is not None and panel[2] > 0 and panel[0] > width * 0.3:
        top, bottom = HUD_HEIGHT + 104, panel[1] - 10
        if bottom - top >= TOAST_UNDER_MIN:
            bw = min(TOAST_W, panel[2])
            above = (panel[0] + panel[2] - bw, top, bw, bottom - top)
            if not (card is not None and card[2] and above[0] < card[0] + card[2] and above[0] + bw > card[0] and card[1] < bottom):
                return above
    if panel is not None:
        right = min(right, panel[0] - 12)
    # La fiche de la bande a une place (band_card_box, huitieme tour).
    card_right = band_card_box(width, height, 0)[0] + BAND_CARD_W
    bw = max(220, min(TOAST_W, right - card_right - 12))
    top = HUD_HEIGHT + 104
    bottom = height - 14
    x = right - bw
    if x < 0:
        # Un panneau qui prend l'ecran : pas de place (render.draw_toasts :
        # les nouvelles attendent qu'il se ferme).
        return (0, 0, 0, 0)
    if card is not None and card[2] and x < card[0] + card[2] and x + bw > card[0]:
        top, bottom = _beside_card(top, bottom, card)
    return (x, top, bw, max(0, bottom - top))


# UNE PILE NE BOUGE PAS SOUS LA SOURIS (2026-12-08, cinquieme tour, le
# testeur : une alerte partie, la carte d'evenement dessous est montee de
# 47 px ; le clic vise sur elle est tombe sur la carte du monde, une marche
# de quatre semaines ; de meme dans les nouvelles). La colonne de gauche et
# les nouvelles (StackHold) ne se resserrent pas tant que la souris est
# dessus, ou y etait il y a moins de STACK_HOLD secondes, ou qu'elles sont
# cachees (un panneau, une carte ouverte par-dessus : le joueur ne les voit
# pas changer) ; ce qui part y laisse sa place vide.
STACK_HOLD = 1.5
# Un clic sur la carte du monde la ou une chose de la pile se tenait il y a
# moins de STACK_MOVED secondes (partie, ou la pile resserree) ne donne pas
# d'ordre (Play.ghost_click).
STACK_MOVED = 1.5


class StackHold:
    """La memoire d'une pile (la colonne de gauche, les nouvelles) d'une image
    a l'autre : ou etait chaque chose (where : cle -> (rect, distance au bord
    d'ou la pile part)), la boite de la pile (box), la derniere fois que la
    souris y etait (seen), ce que la pile a quitte (moved : [(instant, rect)]).
    anchor : le bord d'ou la pile part ("top" : la colonne ; "bottom" : les
    nouvelles). La boite va jusqu'a lui : une place laissee vide entre lui et
    ce qui reste est encore la pile (2026-12-08, cinquieme tour, en jouant :
    la souris sur la place vide d'une nouvelle partie, en bas, la pile se
    resserrait 1,5 s plus tard et la nouvelle du dessus descendait sous elle)."""

    def __init__(self, anchor: str = "top") -> None:
        self.anchor = anchor
        self.where: dict = {}
        self.box = None
        self.seen = -1e9
        self.moved: list = []

    def held(self, now: float, mouse, hidden: bool = False) -> bool:
        """La pile se tient : la souris y est (ou y etait il y a moins de
        STACK_HOLD secondes), ou elle est cachee."""
        if hidden or (self.box is not None and _contains(self.box, *mouse)):
            self.seen = now
        return now - self.seen < STACK_HOLD

    def place(self, items: list, held: bool) -> list:
        """items : [(cle, pas)] dans l'ordre voulu (pas : sa hauteur et
        l'espace apres elle). Rend [(cle, distance au bord)] dans l'ordre ou
        les poser. Tenue, une chose deja la ne se rapproche jamais du bord
        (sa place d'avant, ou plus loin si ce qui la precede a grandi), dans
        l'ordre d'avant ; ce qui arrive va au bout. Sinon, l'une apres l'autre."""
        out, d = [], 0
        if held:
            kept = sorted((it for it in items if it[0] in self.where), key=lambda it: self.where[it[0]][1])
            items = kept + [it for it in items if it[0] not in self.where]
        for key, step in items:
            if held and key in self.where:
                d = max(d, self.where[key][1])
            out.append((key, d))
            d += step
        return out

    def keep(self, shown: dict, now: float) -> None:
        """Ce qui est pose a cette image (cle -> (rect, distance)) : ce qui est
        parti ou a bouge laisse son ancien rectangle (moved) ; la boite de la
        pile, de ce qui est pose."""
        for key, (rect, _d) in self.where.items():
            here = shown.get(key)
            if here is None or tuple(here[0]) != tuple(rect):
                self.moved.append((now, rect))
        self.moved = [(t, rect) for t, rect in self.moved if now - t <= STACK_MOVED]
        self.where = dict(shown)
        rects = [rect for rect, _d in shown.values() if rect[2] > 0 and rect[3] > 0]
        # Chacune aussi a sa place la plus proche du bord (distance 0) : la
        # boite couvre les places laissees vides jusqu'au bord.
        sign = 1 if self.anchor == "bottom" else -1
        rects += [(r[0], r[1] + sign * int(d), r[2], r[3]) for r, d in shown.values() if r[2] > 0 and r[3] > 0]
        if not rects:
            self.box = None
            return
        x0, y0 = min(r[0] for r in rects), min(r[1] for r in rects)
        x1, y1 = max(r[0] + r[2] for r in rects), max(r[1] + r[3] for r in rects)
        self.box = (x0, y0, x1 - x0, y1 - y0)

    def vacated(self, now: float) -> list:
        """Les rectangles quittes il y a moins de STACK_MOVED secondes."""
        return [rect for t, rect in self.moved if now - t <= STACK_MOVED]


def toast_hit(hits: list, mx: int, my: int):
    for rect, toast in hits:
        if _contains(rect, mx, my):
            return toast
    return None


def band_card_hit(layout: dict, mx: int, my: int):
    if not layout:
        return None
    for key, rect in layout["buttons"].items():
        if _contains(rect, mx, my):
            return key
    if _contains(layout.get("fold") or (0, 0, -1, -1), mx, my):
        return "fold"
    if _contains(layout["box"], mx, my):
        return "card"
    return None


FILTER_CHIPS = (
    ("filter_tous", "Tous", 48),
    ("filter_combat", "Combats", 70),
    ("filter_survie", "Survie", 58),
    ("filter_saison", "Saisons", 66),
    ("filter_decouverte", "Découverte", 86),
    ("filter_politique", "Peuples", 64),
)


SORT_CHIPS = (
    ("sort_recent", "Plus récent", 100),
    ("sort_ancien", "Plus ancien", 100),
)


FILTER_BY_HIT = {
    "filter_tous": FILTER_ALL,
    "filter_combat": LogKind.COMBAT.value,
    "filter_survie": LogKind.SURVIE.value,
    "filter_saison": LogKind.SAISON.value,
    "filter_decouverte": LogKind.DECOUVERTE.value,
    "filter_politique": LogKind.POLITIQUE.value,
}


TECH_HEADER_H = 66


TECH_DETAIL_H = 176


# L'arbre des savoirs a la Victoria 3 : une TOILE qu'on parcourt a la souris
# (glisser) et qu'on zoome (molette, boutons) ; tout n'est pas a l'ecran.
# Geometrie de la toile a l'echelle 1 (render_tech la dessine).
TREE_PAD = 24


TREE_GUTTER = 170


TREE_COL = 250


TREE_ROW = 118


TREE_NODE_W = 214


TREE_NODE_H = 82


TREE_COLHEAD = 58


TREE_BAND = 62


# La rangee des grands tournants (turning.py) : plus haute, des cartes larges.
TREE_TURN_ROW = 136


TREE_TURN_H = 108


TREE_ZOOM_MAX = 1.6


# Un cran de molette dans l'arbre des savoirs (2026-12-03, le testeur : "tres
# lent") : 1,3, dix crans de tout l'arbre (12 %) au plus pres (160 %) ;
# 18 a 1,15. La meme regle que la carte (globe.ZOOM_NOTCH).
TREE_ZOOM_STEP = 1.3


# Anciens noms (d'autres modules les lisent encore).
TECH_ROW_H = TREE_ROW


TECH_GUTTER = TREE_GUTTER


_TREE: dict = {}
# Les toiles deja placees, par ensemble de savoirs caches (draws.hidden) ; la
# partie en cours dit lesquels (set_tree_hidden, a chaque image).
_TREES: dict = {}
_HIDDEN: frozenset = frozenset()


def set_tree_hidden(hidden: frozenset) -> None:
    """Les savoirs que l'arbre ne montre pas dans la partie en cours (le
    dessin le dit a chaque image). Un ensemble encore jamais vu (une partie
    qui commence, un sort qui tombe) : son arbre se place AUSSITOT, avec la
    premiere image de la partie (2026-12-02 : la premiere ouverture des
    Savoirs le placait, 20 ms de plus sur cette image) ; ensuite, plus jamais
    (tech_world le garde)."""
    global _HIDDEN
    _HIDDEN = frozenset(hidden)
    if _HIDDEN not in _TREES:
        tech_world()


def tech_world() -> dict:
    """La toile de l'arbre, a l'echelle 1 : place comme un GRAPHE
    (tree_graph.py : une couche par palier, l'ordre qui croise le moins,
    chacun sous ce dont il depend, la place laissee aux liens), une
    banniere par age ; la marge de gauche nomme les paliers."""
    hit = _TREES.get(_HIDDEN)
    if hit is not None:
        return hit
    geo = tree_graph.geometry(TREE_PAD + TREE_GUTTER, TREE_PAD, {0: TREE_COLHEAD, **{era: TREE_BAND for era in range(1, len(tech.ERAS))}}, _HIDDEN)
    width, height = geo["size"]
    tree: dict = {} if _HIDDEN else _TREE
    _TREES[_HIDDEN] = tree
    tree.update({
        "size": (width, height + TREE_PAD),
        "cols": [],
        "col_w": TREE_COL,
        "rows": geo["rows"],
        "heights": geo["heights"],
        "sections": geo["sections"],
        "nodes": geo["nodes"],
        "links": geo["links"],
    })
    return tree



def tree_scale_y(world, z: float) -> float:
    """L'echelle en hauteur de la toile. L'arbre qui pousse (render_arbre, "etire") tient toujours en hauteur : de loin, seul le temps se resserre."""
    return max(1.0, z) if world.get("etire") else z


def tree_zoom_min(view, world) -> float:
    """Tout l'arbre tient dans la vue."""
    ww, wh = world["size"]
    if world.get("etire"):
        return min(1.0, view[2] / ww)
    return max(0.12, min(view[2] / ww, view[3] / wh))


def clamp_cam(cam, view, world) -> tuple:
    """Camera (x, y, zoom) : x, y = point de la toile au coin haut-gauche de
    la vue. On ne sort pas de la toile ; plus petite que la vue, elle est
    centree."""
    x, y, z = cam
    z = max(tree_zoom_min(view, world), min(world.get("zoom_max", TREE_ZOOM_MAX), z))
    ww, wh = world["size"]
    vw, vh = view[2] / z, view[3] / tree_scale_y(world, z)
    x = (ww - vw) / 2 if vw >= ww else max(0.0, min(ww - vw, x))
    y = (wh - vh) / 2 if vh >= wh else max(0.0, min(wh - vh, y))
    return (x, y, z)


def cam_on(view, world, tid: str | None, z: float = 1.0) -> tuple:
    """Camera centree sur un savoir (ou le haut de l'arbre)."""
    if tid in world["nodes"]:
        nx, ny, nw, nh = world["nodes"][tid]
        cx, cy = nx + nw / 2, ny + nh / 2
    else:
        cx, cy = world["size"][0] / 2, 0.0
    return clamp_cam((cx - view[2] / (2 * z), cy - view[3] / (2 * z), z), view, world)


def zoom_at(cam, view, world, mx: float, my: float, factor: float) -> tuple:
    """Zoomer autour du curseur : le point de la toile sous la souris reste
    sous la souris."""
    x, y, z = cam
    wx = x + (mx - view[0]) / z
    wy = y + (my - view[1]) / tree_scale_y(world, z)
    nz = max(tree_zoom_min(view, world), min(world.get("zoom_max", TREE_ZOOM_MAX), z * factor))
    return clamp_cam((wx - (mx - view[0]) / nz, wy - (my - view[1]) / tree_scale_y(world, nz), nz), view, world)


def pan(cam, view, world, dx: float, dy: float) -> tuple:
    """Glisser la toile de (dx, dy) pixels."""
    x, y, z = cam
    return clamp_cam((x - dx / z, y - dy / tree_scale_y(world, z), z), view, world)


def to_screen(cam, view, rect) -> tuple:
    x, y, z = cam
    rx, ry, rw, rh = rect
    return (view[0] + (rx - x) * z, view[1] + (ry - y) * z, rw * z, rh * z)


def _clip(a, b):
    x0, y0 = max(a[0], b[0]), max(a[1], b[1])
    x1, y1 = min(a[0] + a[2], b[0] + b[2]), min(a[1] + a[3], b[1] + b[3])
    if x1 <= x0 or y1 <= y0:
        return None
    return (int(x0), int(y0), int(x1 - x0), int(y1 - y0))


def backdrop_rect(width: int, height: int) -> tuple:
    """Sous un grand ecran (savoirs, peuples, village, commerce, tresor, pays,
    guerres, decisions) : de la barre du haut au bas de l'ecran, du bord
    gauche a la colonne des onglets. Rempli de nuit (theme.backdrop) : la
    carte ne se voit plus en bande entre la barre et la fenetre."""
    return (0, HUD_HEIGHT, max(0, width - TAB_W - 4), max(0, height - HUD_HEIGHT))


def tech_panel_frame(width: int, height: int, tab_w: int = 66, aside: int = 0) -> dict:
    """Le cadre de l'ecran des savoirs, sans l'arbre : la boite, la barre, la
    vue, la fiche du bas, la recherche en cours (tech_panel_layout ; et la
    preparation de ses grandes surfaces, render_tech.prepare).
    aside : une colonne a gauche de la toile, a part (la fiche du tutoriel,
    2026-12-08, cinquieme tour : posee sur la toile, elle en cachait le bas a
    gauche, que la toile bornee ne pouvait pas sortir de dessous) ; la vue
    commence a sa droite."""
    bw = max(640, width - tab_w - 16)
    bh = max(440, height - HUD_HEIGHT - 14)
    bx = width - tab_w - bw - 8
    by = HUD_HEIGHT + 6
    detail_h = min(TECH_DETAIL_H, max(120, bh // 3))
    detail_top = by + bh - 12 - detail_h
    # Une barre au-dessus de la toile : l'aide a gauche, zoom et Recentrer a droite.
    strip = (bx + 10, by + TECH_HEADER_H - 4, bw - 20, 28)
    top = strip[1] + strip[3] + 2
    # La recherche en cours, en haut a droite : plus etroite dans une petite
    # fenetre (2026-12-04 : a 1024 de large, la legende passait dessous).
    cur_w = max(320, min(460, int(bw * 0.4)))
    return {
        "box": (bx, by, bw, bh),
        "strip": strip,
        "top": top,
        "view": (bx + 10 + aside, top, bw - 20 - aside, detail_top - 8 - top),
        "aside": (bx + 10, top, aside - 10, detail_top - 8 - top) if aside > 0 else None,
        "detail_top": detail_top,
        "detail": (bx + 14, detail_top, bw - 28, detail_h),
        "current": (bx + bw - 14 - cur_w, by + 10, cur_w, 46),
    }


def tech_panel_layout(width: int, height: int, tab_w: int = 66, era: int = 0, cam=None, tab: str = "arbre", aside: int = 0) -> dict:
    """Ecran des savoirs (a la Victoria 3) : en tete la recherche en cours,
    au milieu la VUE sur la toile de l'arbre (camera `cam` : glisser pour se
    deplacer, molette pour zoomer ; boutons dans la barre du haut), en
    bas la fiche du savoir choisi et le bouton Apprendre.
    `era` ne sert plus (ancien decoupage en pages). aside : la colonne de la
    fiche du tutoriel (tech_panel_frame), l'arbre seulement."""
    frame = tech_panel_frame(width, height, tab_w, aside if tab != "nombres" else 0)
    bx, by, bw, bh = frame["box"]
    detail_top, detail_h = frame["detail_top"], frame["detail"][3]
    strip, top, view = frame["strip"], frame["top"], frame["view"]
    world = tech_world()
    cam = clamp_cam(cam, view, world) if cam is not None else cam_on(view, world, None)
    nodes = {tid: to_screen(cam, view, rect) for tid, rect in world["nodes"].items()}
    visible = {}
    for tid, rect in nodes.items():
        c = _clip(rect, view)
        if c is not None:
            visible[tid] = c
    bxs = strip[0] + strip[2]
    center = (bxs - 96, strip[1] + 2, 96, 24)
    zoom_in = (center[0] - 6 - 28, strip[1] + 2, 28, 24)
    zoom_out = (zoom_in[0] - 4 - 28, strip[1] + 2, 28, 24)
    half = (bw - 40) // 2
    detail, current = frame["detail"], frame["current"]
    learn = (bx + bw - 14 - 12 - 170, detail_top + 7, 170, 28)
    # Deux onglets dans la barre : l'arbre, les nombres (render_numbers.py).
    tabs = {
        "arbre": (strip[0] + 2, strip[1] + 2, 96, 24),
        "nombres": (strip[0] + 2 + 96 + 6, strip[1] + 2, 124, 24),
    }
    numbers = None
    if tab == "nombres":
        numbers = page_layout((bx + 14, top + 6, bw - 28, by + bh - 12 - top - 6))
    return {
        "tab": tab,
        "tabs": tabs,
        "numbers": numbers,
        "box": (bx, by, bw, bh),
        "view": view,
        "aside": frame["aside"],
        "cam": cam,
        "world": world,
        "nodes": nodes,
        "visible": visible,
        "strip": strip,
        "zoom_in": zoom_in,
        "zoom_out": zoom_out,
        "center": center,
        "detail": detail,
        "detail_cols": (
            (bx + 24, detail_top + 46, half - 10, detail_h - 52),
            (bx + 26 + half, detail_top + 46, half - 20, detail_h - 52),
        ),
        "learn": learn,
        "current": current,
        "pages": {},
    }


SIDE_TABS = (
    ("savoirs", "Savoirs"),
    ("tribu", "Tribu"),
    ("peuples", "Peuples"),
    ("journal", "Journal"),
)


# L'onglet Commerce vient avec le premier village (il ouvre l'ecran du
# commerce, render_trade.py).
COMMERCE_TAB = ("commerce", "Commerce")


# L'onglet Tresor vient avec l'argent (Valeurs d'echange : render_treasury.py).
TREASURY_TAB = ("tresor", "Trésor")


# Le pays et ses lois (render_country.py) : avec la premiere loi possible.
COUNTRY_TAB = ("pays", "Pays")


# L'ARMEE ET LES GUERRES, un seul grand ecran (render_wars.py) : l'onglet
# vient avec le premier village (lever des troupes), ou la diplomatie, ou
# une guerre ; il prend la place de l'ancien onglet Armee.
WARS_TAB = ("guerres", "Guerre")


# LES DECISIONS (render_decisions.py) : avec le premier village, ou une
# decision possible.
DECISIONS_TAB = ("decisions", "Décisions")


def side_tabs(army: bool = False, commerce: bool = False, treasury: bool = False, country: bool = False, wars: bool = False, decide: bool = False) -> tuple:
    return (
        SIDE_TABS
        + ((DECISIONS_TAB,) if decide else ())
        + ((WARS_TAB,) if army or wars else ())
        + ((COMMERCE_TAB,) if commerce else ())
        + ((TREASURY_TAB,) if treasury else ())
        + ((COUNTRY_TAB,) if country else ())
    )


def side_layout(width: int, height: int, panel: str | None = None, era: int = 0, army: bool = False, commerce: bool = False, tech_cam=None, tech_tab: str = "arbre", treasury: bool = False, country: bool = False, wars: bool = False, decide: bool = False, tech_aside: int = 0, peoples_aside: int = 0, peoples_strip: int = 0, peoples_empty: bool = False, content_h: int | None = None, tree: dict | None = None) -> dict:
    """Les onglets de droite et le panneau ouvert. tree : les Savoirs quand
    l'arbre pousse tout seul, deja places (render_arbre.panneau) ; un seul
    ordre s'y donne (« enc:METIER »), aucun « learn ». content_h : la hauteur de
    ce que montre Tribu ou le Journal (la fenetre a sa taille, jamais plus
    grande que d'habitude ; 2026-12-10, septieme tour, le testeur : des
    fenetres presque vides)."""
    tab_w, gap = TAB_W, 6
    tab_x = width - tab_w - 4
    top = HUD_HEIGHT + 44
    shown = side_tabs(army, commerce, treasury, country, wars, decide)
    n = len(shown)
    tab_h = max(54, min(TAB_H, (height - top - 8 - gap * (n - 1)) // n))
    tabs = {key: (tab_x, top + i * (tab_h + gap), tab_w, tab_h) for i, (key, _l) in enumerate(shown)}
    tab_d = tabs["savoirs"]
    tab_j = tabs["journal"]
    items: dict = {}
    box = (0, 0, 0, 0)
    tech_panel = None
    priority: tuple = ()
    rail = tab_w + 4
    if panel == "savoirs" and tree is not None:
        tech_panel = tree
        box = tree["box"]
        priority = ("ttab:arbre", "ttab:nombres", "arbre_fiche", "arbre_moi")
        for key, rect in tree["tabs"].items():
            items["ttab:" + key] = rect
        items.update(tree["retours"])  # l'arbre d'un autre peuple : revenir
        if tree["numbers"] is not None:
            items.update(numbers_items(tree["numbers"]))
        else:
            items["tview"] = tree["view"]
            for key in ("zoom_in", "zoom_out", "center"):
                items["t" + key] = tree[key]
            for cle, rect in tree["rangees"].items():
                items["metier:" + cle] = rect
            for usage, rect in tree["feux"].items():
                items["enc:" + usage] = rect
            priority += ("tzoom_in", "tzoom_out", "tcenter")
    elif panel == "savoirs":
        tech_panel = tech_panel_layout(width, height, rail, era, tech_cam, tech_tab, tech_aside)
        box = tech_panel["box"]
        for key, rect in tech_panel["tabs"].items():
            items["ttab:" + key] = rect
        if tech_panel["numbers"] is not None:
            items.update(numbers_items(tech_panel["numbers"]))
            priority = ("ttab:arbre", "ttab:nombres")
        else:
            # Seuls les savoirs dans la vue se cliquent (la toile deborde).
            for tid, rect in tech_panel["visible"].items():
                items[f"tech:{tid}"] = rect
            items["learn"] = tech_panel["learn"]
            items["tview"] = tech_panel["view"]
            # La carte du haut (la recherche) mene a ce qu'elle nomme
            # (render_tech.idle_words ; 2026-12-12).
            items["tnext"] = tech_panel["current"]
            for key in ("zoom_in", "zoom_out", "center"):
                items["t" + key] = tech_panel[key]
            priority = ("tzoom_in", "tzoom_out", "tcenter", "ttab:arbre", "ttab:nombres")
    elif panel in ("tribu", "peuples"):
        box = panel_box(width, height, panel, rail, peoples_aside if panel == "peuples" else 0, peoples_strip if panel == "peuples" else 0, panel == "peuples" and peoples_empty, content_h if panel == "tribu" else None)
    elif panel == "journal":
        box_w = 340
        box_h = min(560, max(300, height - HUD_HEIGHT - 28))
        bx = width - rail - box_w - 8
        by = HUD_HEIGHT + 14
        if by + box_h > height - 12:
            box_h = max(240, height - by - 12)
        box = (bx, by, box_w, box_h)
        x = bx + 16
        y = by + 54
        row_right = bx + box_w - 16
        for key, _label, cw in FILTER_CHIPS:
            if x + cw > row_right:
                x = bx + 16
                y += 30
            items[key] = (x, y, cw, 24)
            x += cw + 6
        y += 32
        x = bx + 16
        for key, _label, cw in SORT_CHIPS:
            items[key] = (x, y, cw, 24)
            x += cw + 8
        if content_h is not None:
            # Ses lignes commencent sous le tri (render.draw_journal : + 36).
            box_h = min(box_h, max(y + 36 - by + JOURNAL_EMPTY_H, y + 36 - by + content_h + 12))
            box = (bx, by, box_w, box_h)
    return {
        "box": box,
        "tab": tab_d,
        "tab_savoirs": tab_d,
        "tab_journal": tab_j,
        "tabs": tabs,
        "items": items,
        "priority": priority,
        "panel": panel,
        "tech": tech_panel,
        # Peuples sans peuple connu : la petite fenetre (panel_box, empty).
        "compact": panel == "peuples" and peoples_empty,
    }


def side_hit(layout: dict, mx: int, my: int):
    for key, rect in layout.get("tabs", {}).items():
        if _contains(rect, mx, my):
            return f"tab_{key}"
    if _contains(layout["tab_savoirs"], mx, my):
        return "tab_savoirs"
    if _contains(layout["tab_journal"], mx, my):
        return "tab_journal"
    # Les commandes posees sur la toile des savoirs passent avant.
    for key in layout.get("priority", ()):
        rect = layout["items"].get(key)
        if rect is not None and _contains(rect, mx, my):
            return key
    # Un bouton dans une rangee : le plus petit cadre sous la souris gagne.
    best, best_area = None, None
    for key, rect in layout["items"].items():
        if _contains(rect, mx, my):
            area = rect[2] * rect[3]
            if best_area is None or area < best_area:
                best, best_area = key, area
    if best is not None:
        return best
    box = layout["box"]
    if layout.get("panel") and box[2] > 0 and _contains(box, mx, my):
        return "panel"
    return None


def col_pixel_width(zoom: float) -> float:
    return HEX_SIZE * zoom * math.sqrt(3)


def row_pixel_height(zoom: float) -> float:
    return HEX_SIZE * zoom * 1.5


def world_pixel_size(world, zoom: float) -> tuple[float, float]:
    return col_pixel_width(zoom) * world.width, row_pixel_height(zoom) * world.height


def min_zoom_for(world, screen_w: int, screen_h: int) -> float:
    """Le zoom le plus loin : la ou la camera cesse de reculer (avant,
    0,11 : sept crans de molette ne faisaient plus rien au plus loin)."""
    return zoom_from_dist(DIST_FAR)


def zoom_scale(world) -> float:
    """Une planete plus large (0.20 : 1536 cases) a des cases plus petites
    a l'ecran pour une meme distance : le zoom de pres va plus loin, pour les
    memes cases a l'ecran (globe.dist_from_zoom : la distance suit zoom^1,45)."""
    return (world.width / 768) ** 0.69 if world.width > 768 else 1.0


def max_zoom_for(world) -> float:
    return MAX_ZOOM * zoom_scale(world)


def focus_zoom_for(world) -> float:
    return FOCUS_ZOOM * zoom_scale(world)


def terrain_draw_mode(zoom: float) -> str:
    return "sphere"


def wrap_camera(world, camera_x: float, camera_y: float, zoom: float, screen_w: int, screen_h: int):
    wpw, wph = world_pixel_size(world, zoom)
    if world.wrap_x and wpw > screen_w:
        camera_x %= wpw
        if camera_x < 0:
            camera_x += wpw
    elif wpw <= screen_w:
        camera_x = (wpw - screen_w) / 2.0
    if wph <= screen_h:
        camera_y = (wph - screen_h) / 2.0
    else:
        camera_y = max(0.0, min(camera_y, wph - screen_h))
    return camera_x, camera_y


def offset_to_pixel(
    col: int, row: int, camera_x: float, camera_y: float, zoom: float
) -> tuple[float, float]:
    size = HEX_SIZE * zoom
    x = size * math.sqrt(3) * (col + 0.5 * (row & 1)) - camera_x
    y = size * 1.5 * row - camera_y
    return x, y


def hex_to_pixel(
    h: Hex, camera_x: float, camera_y: float, zoom: float
) -> tuple[float, float]:
    col, row = axial_to_offset(h)
    return offset_to_pixel(col, row, camera_x, camera_y, zoom)


SWORD_LIFT = 18


STACK_SHIFT = 20


def band_radius(population: int, dist: float) -> int:
    # Taille fixe (le monde est grand) : seul le zoom la change, pas le nombre
    # de gens (il s'affiche a cote).
    return max(4, min(9, int(4 + 1.2 / max(0.2, dist - 1.0))))


def shown_on_map(state, band) -> bool:
    """Une unite que le joueur voit sur la carte : vivante, a lui, ou sous
    ses yeux (entre deux semaines ; au milieu : glisse.shown_ids)."""
    if band.population <= 0:
        return False
    return band.tribe_id == state.viewer or enemy_band_visible(state, band, state.viewer)


def remember_week(state) -> None:
    """LA SEMAINE MONTREE (Play._week_done, d'un coup avec la date et les
    nombres ; 2026-12-10, tour 6 ter) : les unites qu'elle laisse voir, leurs
    glissements (glisse.observe) et leurs pointes de marche (shown_heading),
    meme si aucune image ne se dessine entre deux semaines (a la vitesse 5,
    elles se suivent)."""
    seen = []
    heads = state.__dict__["_shown_heads"] = {}
    for band in sorted(state.bands.values(), key=lambda b: b.id):
        if shown_on_map(state, band):
            seen.append(band.id)
            head = band_heading(state, band)
            heads[band.id] = None if head is None else (head[0], head[1], band.position)
        glisse.observe(state, band)
    glisse.keep_shown(state, seen)


def band_screen_positions(state, yaw, pitch, roll, gcx, gcy, focal, dist) -> dict:
    # Bandes visibles par le joueur -> (x, y, rayon) a l'ecran. Plusieurs
    # bandes sur la meme case sont decalees pour rester cliquables une a une.
    out: dict = {}
    stack: dict = {}
    # AU MILIEU D'UNE SEMAINE (glisse.held ; 2026-12-10, tour 6 ter) : les
    # unites de la semaine montree, la ou elle les avait mises ; une unite
    # morte ou entree dans la vue au milieu du pas attend la semaine montree
    # (la pause defait la semaine : elle reapparaissait, ou disparaissait).
    held = glisse.held(state)
    then = glisse.shown_ids(state) if held else None
    seen = []
    case = rive.case_px(state.world, focal, dist)
    vrais, secs, poses, tailles = {}, {}, {}, {}
    for band in sorted(state.bands.values(), key=lambda b: b.id):
        if then is not None:
            if band.id not in then:
                continue
        elif not shown_on_map(state, band):
            continue
        seen.append(band.id)
        # Le glissement (glisse.py) : une unite qui vient de bouger glisse le
        # long de son chemin au lieu de sauter de case en case.
        glisse.observe(state, band)
        # Son point (points.py) : n'importe ou, plus le centre d'une case.
        moving, still = glisse.spot(state, band)
        # Un camp, un village, au bord de l'eau et pas dedans (rive.py, le
        # style reel ; rien dans l'ancien).
        part, rc, rr = rive.suivre(state, band.id, moving[0], moving[1], still and (bool(band.village) or shown_heading(state, band) is None))
        point = moving
        if part > 0.0:
            dc, dr = rive.ecart(state, rc, rr, rive.rayon(bool(band.village), band.population, dist), case, dist)
            moving = (moving[0] + dc * part, moving[1] + dr * part)
        pos = point_to_globe_screen(moving[0], moving[1], state.world, yaw, pitch, roll, gcx, gcy, focal, dist)
        if pos is None:
            continue
        # Le decalage des unites d'un meme lieu : le lieu et le point de la
        # semaine montree, comme le jeton (glisse.shown_stack).
        # Une unite qui part d'un lieu partage glisse d'ou elle etait
        # dessinee, son decalage s'effacant (glisse.lift).
        where, piles = glisse.shown_stack(state, band)
        k = stack.get(where, 0) if still and piles else 0
        stack[where] = k + 1
        if still:
            glisse.note_stack(state, band, k)
        else:
            k = glisse.lift(state, band)
        radius = band_radius(band.population, dist)
        shift = max(STACK_SHIFT, radius * 1.3)
        out[band.id] = (pos[0] + k * shift, pos[1] + k * shift * 0.45, radius)
        base = pos if point is moving else point_to_globe_screen(point[0], point[1], state.world, yaw, pitch, roll, gcx, gcy, focal, dist)
        vrais[band.id], secs[band.id] = (base or pos)[:2], (pos[0], pos[1], radius)
        poses[band.id] = 1.0 if band.village else part
        taille = rive.rayon(bool(band.village), band.population, dist) if dist < rive.POINTS else radius + 4.0
        tailles[band.id] = -taille if band.village else taille
    if not held:
        glisse.keep_shown(state, seen)
    spread = spread_tokens(out, dist <= LABEL_DIST)
    if rive.actif(state):
        # Le style reel : ce qui est pose se range du cote ou il est vraiment ;
        # ce qui marche garde sa place, et glisse vers l'autre en s'arretant.
        rangs = rive.ecarter(vrais, secs, poses, tailles)
        for bid, (x, y, radius) in spread.items():
            q, (gx, gy, _r) = poses[bid], rangs[bid]
            spread[bid] = (x + (gx - x) * q, y + (gy - y) * q, radius)
    # SUR LE DISQUE, OU PAS DU TOUT (2026-12-08, deuxieme tour : au bord de la
    # planete, le jeton, sa couronne et son nombre flottaient a moitie dans
    # le vide) : un jeton qui deborde du disque (son point a l'horizon, ou
    # ecarte par spread_tokens) n'est ni dessine ni cliquable ; la bande a
    # retrouver a son repere au bord (render.Renderer._draw_finder).
    rim = focal * limb_radius(dist) - 1.0
    return {k: v for k, v in spread.items() if math.hypot(v[0] - gcx, v[1] - gcy) + v[2] <= rim}


# Deux jetons voisins (et leurs nombres, ecrits a droite) ne se chevauchent pas
# (2026-12-02, le testeur) : un nombre fait au plus TOKEN_LABEL_W pixels de
# large, TOKEN_LABEL_H de haut.
TOKEN_LABEL_W = 30
TOKEN_LABEL_H = 14
# DEUX JETONS VOISINS SE SEPARENT D'UN VIDE QUI SE VOIT (2026-12-10, tour 7,
# le testeur : les deux moities d'une scission, deux ronds colles, "il faut
# viser juste") : TOKEN_GAP pixels entre leurs bords.
TOKEN_GAP = 10


def spread_tokens(spots: dict, labels: bool = True) -> dict:
    """Ecarte en hauteur les jetons trop proches (et leurs nombres, s'ils
    s'ecrivent : labels) : celui du dessous descend, celui du dessus monte,
    de la moitie de ce qui manque chacun ; quelques passes (six : avec le
    vide de TOKEN_GAP, trois ne suffisaient plus a trois jetons serres). Le
    dessin et les clics lisent les memes places (band_screen_positions)."""
    if len(spots) < 2 or len(spots) > 300:
        return spots
    lw, lh = (TOKEN_LABEL_W, TOKEN_LABEL_H) if labels else (0, 0)
    pos = {k: [v[0], v[1], v[2]] for k, v in spots.items()}
    keys = sorted(pos, key=lambda k: (pos[k][1], k))
    for _ in range(6):
        moved = False
        for i, a in enumerate(keys):
            ax, ay, ar = pos[a]
            for b in keys[i + 1:]:
                bx, by, br = pos[b]
                if by - ay > ar + br + max(lh, TOKEN_GAP) + 4:
                    break
                if abs(bx - ax) >= ar + br + lw:
                    continue
                need = max(ar + br + TOKEN_GAP, lh)
                gap = abs(by - ay)
                if gap < need:
                    half = (need - gap) / 2.0
                    up, down = (a, b) if (ay, a) <= (by, b) else (b, a)
                    pos[up][1] -= half
                    pos[down][1] += half
                    ay = pos[a][1]
                    moved = True
        if not moved:
            break
        keys.sort(key=lambda k: (pos[k][1], k))
    return {k: (v[0], v[1], v[2]) for k, v in pos.items()}


# Le signe de la marche : il vise une case un peu plus loin sur le chemin
# (la direction reste nette, meme de loin).
HEADING_LOOKAHEAD = 2


_NO_HEAD = object()


def shown_heading(state, band):
    """(la case vers laquelle la bande marche, le genre de sa marche, sa
    case) de la semaine montree, ou None (band_heading) : au milieu d'une
    semaine (glisse.held ; 2026-12-10, tour 6 ter), celui que la semaine
    montree avait (la bande arrivee au milieu du pas perdait sa pointe, qui
    revenait a la pause) ; entre deux semaines, le sien, retenu."""
    memo = state.__dict__.setdefault("_shown_heads", {})
    if glisse.held(state):
        hit = memo.get(band.id, _NO_HEAD)
        if hit is not _NO_HEAD:
            return hit
    head = band_heading(state, band)
    memo[band.id] = None if head is None else (head[0], head[1], band.position)
    return memo[band.id]


def band_heading(state, band):
    """(la case vers laquelle la bande marche, le genre de sa marche), ou
    None si elle ne bouge pas : un chemin en cours, ou un ordre de marche
    (en pause, il n'a pas encore de chemin). Genre : "repli" (vaincue, elle
    se replie a pied), "retour" (une troupe dissoute qui rentre au village),
    "marche" sinon. Un village ne marche pas."""
    if band.village or band.population <= 0:
        return None
    kind = "repli" if band.retreating else ("retour" if getattr(band, "homebound", False) else "marche")
    if band.path:
        return band.path[min(len(band.path) - 1, HEADING_LOOKAHEAD)], kind
    order = band.order
    if order.kind is OrderKind.GOTO and order.target_hex is not None and order.target_hex != band.position:
        return order.target_hex, kind
    if order.kind is OrderKind.MARCH_TO_BAND:
        other = state.bands.get(order.target_band_id)
        if other is not None and other.position != band.position:
            return other.position, kind
    return None


def fight_mark_screen_pos(
    mark, world, globe_yaw, globe_pitch, globe_roll, gcx, gcy, focal, dist
):
    # A son point (la ou la bataille s'est livree), ou au centre de son lieu.
    col, row = points.to_colrow(*points.where(world, mark)) if getattr(mark, "u", -1) >= 0 else (None, None)
    if col is None:
        pos = hex_to_globe_screen(mark.hex, world, globe_yaw, globe_pitch, globe_roll, gcx, gcy, focal, dist)
    else:
        pos = point_to_globe_screen(col, row, world, globe_yaw, globe_pitch, globe_roll, gcx, gcy, focal, dist)
    if pos is None:
        return None
    return (pos[0], pos[1] - SWORD_LIFT)


def hex_screen_positions(h: Hex, camera_x: float, camera_y: float, zoom: float, world):
    col, row = axial_to_offset(h)
    shifts = (0,)
    if world.wrap_x:
        shifts = (-world.width, 0, world.width)
    return [
        offset_to_pixel(col + dc, row, camera_x, camera_y, zoom) for dc in shifts
    ]


def _cube_round(q: float, r: float) -> Hex:
    s = -q - r
    rq, rr, rs = round(q), round(r), round(s)
    q_diff, r_diff, s_diff = abs(rq - q), abs(rr - r), abs(rs - s)
    if q_diff > r_diff and q_diff > s_diff:
        rq = -rr - rs
    elif r_diff > s_diff:
        rr = -rq - rs
    return Hex(int(rq), int(rr))


def pixel_to_hex(
    x: float,
    y: float,
    camera_x: float,
    camera_y: float,
    zoom: float,
    world,
) -> Hex | None:
    size = HEX_SIZE * zoom
    if size <= 0:
        return None
    px = x + camera_x
    py = y + camera_y
    r = py / (size * 1.5)
    q = px / (size * math.sqrt(3)) - r / 2.0
    h = _cube_round(q, r)
    return world.canonicalize(h)


def _hex_corners(cx: float, cy: float, zoom: float) -> list[tuple[float, float]]:
    size = HEX_SIZE * zoom
    pts = []
    for i in range(6):
        angle = math.radians(60 * i - 30)
        pts.append((cx + size * math.cos(angle), cy + size * math.sin(angle)))
    return pts
