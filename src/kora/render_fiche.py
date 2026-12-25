"""LE DESSIN DE LA FICHE DE LA BANDE (2026-12-20 ; sa demande : « faut pouvoir
deplacer », puis « les pop up et interface de description prennent trop de
place [...] on dirait un site couvert de pub tellement c'est surchargee » ;
elle faisait 570 x 335, 15 % de la carte, dont dix boutons la plupart
eteints et une phrase de mode d'emploi).

REPLIEE (par defaut) : le nom et les gens ; les jauges (les vivres, la
collecte ; l'attachement d'un clan seulement sous ATTACH_SHOWN) ; UNE ligne
quand quelque chose menace ou bloque, rien sinon ; les ordres en une rangee
de boutons a icone, chacun toujours a la meme place, l'impossible eteint ; au
bout, la pointe qui la deplie (la touche O).
DEPLIEE : le lieu, les notes des jauges, les gens, ce qu'ils font, le chef, la
prevision, les boutons avec leur nom.

SA PLACE EST CELLE QUE LE JOUEUR LUI DONNE (fenetres.py, cle « card ») : elle
s'attrape par son titre ; sa place et son pli se gardent dans reglages.json
(partie_ecrans.WindowDrag.card_save). Elle se dessine apres la colonne de
gauche : posee dessus, elle est dessus, et prend le clic avant elle
(partie_carte.MapInput._card_click).

SES BULLES : deux lignes au plus, a cote d'elle (theme.tooltip, whole) ; la
prevision entiere (quatre lignes) se lit depliee, sur sa ligne.

La mise en page est pure (layout.band_card_layout) ; ce qu'elle dit se prend
entre deux semaines (render.card_view, short).
"""

from __future__ import annotations

import time

import pygame

from src.kora import chiefs, familles, fenetres, francais, objectifs, orders, render_objectifs, sites, situations, theme
from src.kora.bands import unit_word
from src.kora.gamestate import shown_between_weeks
from src.kora.layout import (
    BAND_BUTTONS,
    CARD_HEAD_H,
    CARD_HOLD,
    CARD_LEFT_MIN,
    CARD_LINE_H,
    CARD_SLOT_H,
    HALT_LABEL,
    HUD_HEIGHT,
    MAP_BUTTON_H,
    _contains,
    _grow,
    band_card_box,
    band_card_height,
    band_card_hit,
    band_card_layout,
    can_halt,
    halt_hint,
    map_mode_hit,
    split_hint,
)
from src.kora.look import country_color
from src.kora.sim import band_count_line, band_summary
from src.kora.theme import C

KEY = "card"
BAND_ICONS = {
    "split": "scinder",
    "merge": "reunir",
    "next": "pas",
    "chief": "chef",
    "village": "hutte",
    "camp": "camp",
    "deposit": "deposer",
    "withdraw": "reprendre",
    "honor": "honorer",
    "army": "armee",
}
# Repliee, l'attachement d'un clan ne se montre que sous cette valeur (il
# n'est plus fidele), ou s'il part dans tant de mois (chiefs.clan_view).
ATTACH_SHOWN = chiefs.FAITHFUL
LEAVES_SHOWN = 36
# Ce qu'il faut a la colonne de gauche au-dessus de la fiche : le chemin du
# premier village, plie (render_objectifs._draw_goal), et une alerte.
COLUMN_MIN = 120
# La place fixe de la prevision (depliee) : deux lignes au plus.
SLOT_ROWS = 2
# Ce qu'une rangee de pastilles prend de plus qu'une ligne.
CHIP_EXTRA = 6
CHIP_ROW = CARD_LINE_H + CHIP_EXTRA
# La plus grande hauteur de la prevision (les pastilles et une ligne).
SLOT_FULL = CHIP_ROW + CARD_LINE_H
# La largeur d'une bulle de la fiche ; celle de la prevision (quatre lignes).
TIP_W = 360
TIP_ROWS = 2
# Le titre dit comment la deplacer apres tant de secondes de souris posee :
# la souris qui passe dessus pour aller aux boutons n'ouvre rien.
TITLE_REST = 0.45
MOVE_HINT = "Glisser : la déplacer"
HOME_HINT = "Double clic : la remettre à sa place"
# Comment on la commande (2026-12-20, le testeur 2 de la 0.37 : l'aide de
# l'ancienne fiche avait disparu).
ORDER_HINT = "Clic sur la carte : aller · clic droit sur un étranger : attaquer"
MORE_HINT = "  ·  Alt : détail"
FOLD_LABELS = {False: "Déplier [O]", True: "Replier [O]"}
OPEN_HINT = "Les gens, le chef, le lieu, la prévision."
FOLD_HINT = "Une petite fiche : les jauges et les ordres."
# La pastille d'une fiche : sa couleur selon son sens.
CHIP_COLORS = {"perte": C.mauvais, "gain": C.bon, "alerte": C.alerte, "conseil": C.savoir, "neutre": C.lin}
# CE QUE FAIT UN CLIC SUR LA PASTILLE DU CONSEIL (partie_carte.do_advice ;
# 2026-12-25 : elle ressemblait a un bouton, « Scinder : une moitié au repère »,
# et ne faisait que glisser la carte). Un conseil sans geste n'en a pas.
ADVICE_HINTS = {
    "scinder": "Clic : scinder ; la part qui s'en va marche au repère.",
    "lieu": "Clic : aller au repère.", "site": "Clic : y aller.",
    "arreter": "Clic : arrêter ici.", "reunir": "Clic : réunir.",
}


# --- les pastilles (la fiche de la bande, la fiche d'un lieu) --------------------------


def chip_rows(chips, width: int) -> list:
    """Des pastilles en rangees de `width` pixels au plus (une pastille trop
    large seule garde sa rangee : draw_chips la coupe)."""
    f = theme.font("mini_gras")
    rows, used = [[]], 0
    for chip_ in chips:
        # Comme draw_chips : le texte et 30 pixels (l'icone, les bords), 6
        # entre deux pastilles.
        need = f.size(chip_[1])[0] + 30 + (6 if rows[-1] else 0)
        if rows[-1] and used + need > width:
            rows.append([])
            used, need = 0, need - 6
        rows[-1].append(chip_)
        used += need
    return rows


def draw_chips(surf, chips, x: int, y: int, width: int) -> list:
    """Une rangee de pastilles (icone, texte, sens) ; la derniere qui ne
    tient pas est coupee (theme.fit), jamais perdue (sa bulle : la place
    fixe). Rend le rectangle de chacune ((x, y, l, h), ou None)."""
    f = theme.font("mini_gras")
    cx = x
    rects = []
    for icon, label, tone in chips:
        room = x + width - cx
        if room < 60:
            rects.append(None)
            continue
        need = f.size(label)[0] + 14 + 16
        if need > room:
            label = theme.fit(f, label, room - 30)
        cw = theme.chip(surf, cx, y, label, CHIP_COLORS.get(tone, C.lin), icon)
        rects.append((cx, y, cw, f.get_height() + 4))
        cx += cw + 6
    return rects


def fit_chips(chips, width: int) -> list:
    """Les pastilles qui tiennent ENTIERES sur une rangee de `width` pixels :
    d'abord sans les neutres (l'arrivee : la carte l'ecrit au bout du chemin),
    puis le conseil en un mot (« Scinder »), puis sans les pertes qui suivent
    la premiere ; sa bulle dit le reste."""
    chips = list(chips)
    if len(chip_rows(chips, width)) > 1:
        chips = [c for c in chips if c[2] != "neutre" or c[0] == "danger"] or chips[:1]
    if len(chip_rows(chips, width)) > 1:
        chips = [(c[0], c[1].split(" : ")[0], c[2]) if c[2] == "conseil" else c for c in chips]
    while len(chips) > 1 and len(chip_rows(chips, width)) > 1:
        # La derniere perte, sinon la derniere pastille.
        bad = [i for i, c in enumerate(chips) if c[2] != "conseil" and i > 0]
        del chips[bad[-1] if bad else -1]
    return chips


# --- ce qu'elle dit ---------------------------------------------------------------------


def title(state, band, info) -> str:
    """Le nom et le nombre de gens : « Clan de Diar · 47 personnes »."""
    lead = f" {francais.de(band.leader.name)}" if band.leader is not None else ""
    if info.get("army"):
        return f"Troupe{lead}  ·  {francais.nombre(info['population'], 'guerrier')}"
    return f"{'Clan' if info.get('clan') else 'Bande'}{lead}  ·  {francais.nombre(info['population'], 'personne')}"


def threat(state, band, info) -> dict | None:
    """CE QUI MENACE OU BLOQUE, en une ligne (repliee), ou None : un ordre
    impossible (le repli, un clan indocile), sinon la faim annoncee (les
    pastilles de objectifs.food_chips qui disent un mal, et le conseil) :
    {"text"} ou {"chips"}. Une faim lointaine se dit sans alarme (food_chips :
    « neutre ») et seulement depliee ; mais PAS CELLE D'UNE MARCHE (joue : la
    marche d'un clic, « −24 là-bas », et la fiche repliee ne disait rien) :
    elle se decide maintenant."""
    if info.get("retreating"):
        return {"text": f"En repli : pas d'ordre avant {info['retreat_weeks']} sem."}
    if not info.get("obeys", True):
        return {"text": f"Indocile : {info.get('win_back') or 'honorez-le'}."}
    view = objectifs.band_food(state, band)
    if view is None:
        return None
    told = view.get("chips") or ()
    leads = bool(band.path) and any(c[0] == "danger" for c in told)
    if view["tone"] not in ("mauvais", "alerte") and not leads:
        return None
    chips = [c for c in told if c[2] in ("perte", "alerte", "conseil") or c[0] == "danger"]
    if leads:
        return {"chips": chips}
    if not any(c[2] in ("perte", "alerte") for c in chips):
        # Le mal n'a pas de pastille a lui (a la limite, sans mort) : la note
        # de la jauge.
        chips.insert(0, ("vivres", view["note"], "perte" if view["tone"] == "mauvais" else "alerte"))
    return {"chips": chips}


def short(state, band) -> dict:
    """Ce que la fiche repliee dit de plus que les jauges (render.card_view),
    pris entre deux semaines comme elles : son titre, le lieu, ce qui menace."""
    def make():
        info = band_summary(state, band.id)
        return {
            "title": title(state, band, info),
            "place": f"{info['terrain_fr']}  ·  hiver {info['winter_weeks']} sem./an",
            "count": band_count_line(info),
            "site": info.get("site") or [],
            "families": familles.line(state, band),
            "threat": threat(state, band, info),
        }
    return shown_between_weeks(state, f"fiche courte:{band.id}", make)


# --- sa place et sa mise en page ----------------------------------------------------------


def _box(hits) -> tuple | None:
    box = (hits or {}).get("box")
    return tuple(box) if box and len(box) == 4 and box[2] > 0 else None


def _offset(r, box) -> tuple:
    """L'ecart de la fiche a cette image : celui que le joueur lui a donne
    (r.moved). Pendant le tutoriel, elle ne reste pas sous sa fiche : elle est
    a sa place de depart tant que la sienne est dessous (sa place gardee ne
    change pas)."""
    off = tuple((getattr(r, "moved", None) or {}).get(KEY) or (0, 0))
    if off == (0, 0) or getattr(r, "card_held", False):
        return off
    tuto = _box(getattr(r, "tuto_hits", None))
    if tuto is None or fenetres.home(r, tuto) != tuto:
        return off
    w, h = r.screen.get_size()
    dx, dy = fenetres.clamp(off, box, CARD_HEAD_H, w, h, fenetres.right_edge(r))
    return (0, 0) if theme.overlap((box[0] + dx, box[1] + dy, box[2], box[3]), tuto) else off


def _rows_of(r, text: str, font, width: int, rows: int) -> list:
    """theme.fit_wrap, garde (Renderer._memo)."""
    key = ("fiche", text, width, rows, font)
    got = r._wrap_memo.get(key)
    if got is None:
        got = theme.fit_wrap(font, text, width, rows)
        r._memo(key, got)
    return got


def plan(r, state, selected_id) -> dict | None:
    """La fiche de cette image, avant de la dessiner : ce qu'elle dit, sa mise
    en page (a sa place de depart) et son ecart ; None sans bande a vous
    choisie (un village a son ecran), ou sous un panneau qui la couvre. Pose
    r.band_hits (ou est la fiche : la colonne de gauche, la fiche epinglee
    d'un lieu se rangent autour)."""
    band = state.bands.get(selected_id) if selected_id is not None else None
    if band is None or band.tribe_id != state.viewer or band.village:
        r.band_hits = {}
        return None
    view = r.card_view(state, band)
    info, lines, _gauges, (slot_text, _col, _tip), chips = view
    said = short(state, band)
    w, h = r.screen.get_size()
    open_ = bool(getattr(r, "card_open", False))
    petit = theme.font("petit")
    inner = band_card_layout(w, h, open_=open_)["text"][2]
    rest, slot_rows, slot = [], [], 0
    if open_:
        # Le lieu est a droite du titre ; le compte des bandes, dans sa bulle.
        first = 3 + (1 if band_count_line(info) else 0)
        plain = first + int(info.get("extra_plain", 0))
        for i, line in enumerate(lines[first:], start=first):
            rest += [(row, i < plain) for row in _rows_of(r, line, petit, inner, 2)]
        slot_rows = _rows_of(r, slot_text, petit, inner, 1 if chips else SLOT_ROWS) if slot_text else []
        slot = (CHIP_ROW if chips else 0) + CARD_LINE_H * len(slot_rows)
    elif said["threat"] is not None:
        slot = CARD_SLOT_H
    start = band_card_layout(w, h, len(rest), open_=open_, slot=slot)["box"]
    off = _offset(r, start)
    # CONTRE LE HAUT DE L'ECRAN, SES BOUTONS NE BOUGENT PAS NON PLUS : ce qui
    # vient en plus se pose sous eux.
    tall = band_card_height(open_, len(rest), SLOT_FULL if open_ else CARD_SLOT_H)
    r.card_room = (start[0], start[1] + start[3] - tall, start[2], tall)
    below = start[1] + start[3] + off[1] - tall < HUD_HEIGHT
    side = getattr(r, "side_hits", None) or {}
    avoid = side.get("box")
    if getattr(r, "card_held", False) or fenetres.is_moved(r, f"panel:{side.get('panel')}"):
        # Le panneau deplace par le joueur, ou la fiche qu'il promene : elle
        # ne disparait pas sous sa main (2026-12-09, joue).
        avoid = None
    lay = band_card_layout(w, h, len(rest), None, open_, slot, below)
    dx, dy = fenetres.clamp(off, lay["box"], CARD_HEAD_H, w, h, fenetres.right_edge(r))
    if avoid and band_card_layout(w, h, len(rest), avoid, open_, slot, below, (dx, dy)).get("hidden"):
        # Le panneau ouvert prend la place : elle revient quand il se ferme.
        r.band_hits = {}
        return None
    r.band_hits = fenetres.shift(lay, dx, dy)
    return {"band": band, "view": view, "said": said, "lay": lay, "off": off, "open": open_, "rest": rest, "slot_rows": slot_rows, "below": below}


def floor(r) -> int:
    """Le bas de la colonne de gauche (render_objectifs) : au-dessus du bouton
    des cartes, et de la fiche de la bande posee sous elle (a sa place de
    depart, ou plus haut). Pas pendant qu'il la promene (la colonne se
    plierait au passage), ni posee si haut que le chemin, plie, n'y tient
    plus : la fiche est dessus."""
    low = r.screen.get_height() - MAP_BUTTON_H - 22
    box = _box(getattr(r, "band_hits", None))
    if box is not None and not getattr(r, "card_held", False) and box[0] < CARD_LEFT_MIN - 10 and box[1] - 8 >= render_objectifs.column_top(r) + COLUMN_MIN:
        return min(low, box[1] - 8)
    return low


def reach(r) -> tuple:
    """LA PLACE QUE LA FICHE PEUT PRENDRE (partie_ecrans.frame_obstacles :
    « Voir », Tab) : la sienne, et au-dessus la ligne qui viendrait si quelque
    chose menacait (sinon la bande posee contre son bord passerait dessous) ;
    pas encore ouverte : la ou elle s'ouvrira."""
    w, h = r.screen.get_size()
    open_ = bool(getattr(r, "card_open", False))
    box = _box(getattr(r, "band_hits", None))
    if box is not None:
        more = CARD_SLOT_H
        return (box[0], box[1] - more, box[2], box[3] + more)
    bh = band_card_height(open_, 4, SLOT_FULL if open_ else CARD_SLOT_H)
    start = band_card_box(w, h, bh, band_card_layout(w, h, open_=open_)["box"][2])
    dx, dy = fenetres.clamp(_offset(r, start), start, CARD_HEAD_H, w, h, fenetres.right_edge(r))
    return (start[0] + dx, start[1] + dy, start[2], start[3])


def _hit(r):
    """Ce que vise la souris dans la fiche (fenetres.place : son titre
    s'attrape). La liste des cartes, ouverte, est dessinee par-dessus."""
    def hit(x, y):
        if _under_menu(r, x, y):
            return "menu"
        return band_card_hit(r.band_hits, x, y)
    return hit


def _under_menu(r, x, y) -> bool:
    return bool(getattr(r, "mode_menu_open", False)) and map_mode_hit(getattr(r, "mode_hits", None), x, y) is not None


def _fresh(r, band_id: int, box: tuple) -> None:
    """La fiche ouverte sous la souris, ou une autre bande dans la fiche deja
    ouverte (Scinder, Suivante), ou la fiche depliee : ses boutons ont change
    de sens sous la souris ; r.card_fresh (l'instant, la boite) : un clic sur
    elle pendant partie_carte.FRESH_CARD ne donne pas d'ordre (le second clic
    d'un double clic par reflexe)."""
    now = getattr(r, "ui_now", None)
    if now is None:
        now = time.perf_counter()
    near = _contains(_grow(box, CARD_HOLD), *pygame.mouse.get_pos()) and not getattr(r, "camera_busy", False)
    sees = (band_id, bool(getattr(r, "card_open", False)))
    if getattr(r, "_card_seen", None) != sees:
        r._card_seen = sees
        r.card_fresh = (now, tuple(box)) if near else None


# --- son dessin -----------------------------------------------------------------------------


def draw(r, state, selected_id) -> None:
    """La fiche de l'unite choisie, a sa place (apres la colonne de gauche)."""
    r.card_tip = None
    got = plan(r, state, selected_id)
    if got is None:
        # Rouverte : une fiche neuve.
        r._card_seen = None
        return
    lay = fenetres.place(r, KEY, got["lay"], hit=_hit(r), bg=("card",), bar=CARD_HEAD_H, off=got["off"])
    r.band_hits = lay
    band = got["band"]
    _fresh(r, band.id, lay["box"])
    theme.panel(r.screen, lay["box"], "peau")
    mx, my = fenetres.pointer()
    if _under_menu(r, mx, my):
        mx, my = fenetres.FAR
    tips: list = []
    _head(r, state, got, lay, tips, mx, my)
    _bars(r, state, got, lay, tips)
    if got["open"]:
        x, y, w, _h = lay["text"]
        for i, (row, plain) in enumerate(got["rest"]):
            theme.text(r.screen, row, "petit", C.lin if plain else C.ocre_jaune, (x, y + CARD_LINE_H * i), w)
    _slot(r, state, got, lay, tips, mx, my)
    _buttons(r, state, got, lay, tips, mx, my)
    for rect, rows in tips:
        if rows and _contains(rect, mx, my):
            r.card_tip = (rows, rect)
            break


def _head(r, state, got, lay, tips, mx, my) -> None:
    """Le titre : le peuple (sa couleur), le nom, les gens ; depliee, le lieu a
    droite. Sa bulle (la souris posee) : les familles du pays a
    portee, le geste qui la deplace ; Alt : vos bandes aussi."""
    x, y, w, h = lay["head"]
    said = got["said"]
    pygame.draw.polygon(r.screen, country_color(state, got["band"].tribe_id), theme.chamfer((x + 10, y + 12, 4, 18), 1))
    room = w - 34
    if got["open"]:
        mini = theme.font("mini")
        left = room - theme.font("h3").size(said["title"])[0] - 14
        place = said["place"] if mini.size(said["place"])[0] <= left else said["place"].split("  ·  ")[0]
        pw = mini.size(place)[0]
        if pw <= left:
            theme.text(r.screen, place, "mini", C.cendre, (x + w - 14 - pw, y + 13), pw)
            room -= pw + 14
    if said["site"] and not got["open"]:
        # Un campement ici (ou une cache) : sa tente au bout du titre ; la
        # bulle dit sa reserve (« Ici : Campement... » se lit depliee).
        r.screen.blit(theme.icon(BAND_ICONS["camp"], 17, C.ocre_jaune), (x + w - 32, y + 12))
        room -= 26
    theme.text(r.screen, said["title"], "h3", C.os, (x + 20, y + 9), room)
    if getattr(r, "card_held", False) or not _contains((x, y, w, h), mx, my):
        r._card_rest = None
        return
    now = getattr(r, "ui_now", None)
    now = time.perf_counter() if now is None else now
    seen = getattr(r, "_card_rest", None)
    if seen is None or seen[0] != (mx, my):
        seen = r._card_rest = ((mx, my), now)
    if now - seen[1] >= TITLE_REST:
        move = HOME_HINT if fenetres.is_moved(r, KEY) else MOVE_HINT
        rows = [(said["count"], C.os, "mini")] if said["count"] else []
        if said["site"] and not got["open"]:
            rows.append((theme.fit(theme.font("mini"), "Ici : " + "  ·  ".join(said["site"]), TIP_W - 26), C.lin, "mini"))
        if said["families"]:
            # Les familles du pays (familles.py) : combien a portee, et ce qui
            # les retient.
            rows.insert(0, (theme.fit(theme.font("mini"), said["families"], TIP_W - 26), C.lin, "mini"))
        if not got["band"].village:
            rows.append((ORDER_HINT, C.lin, "mini"))
        # Deux lignes : ou elle est (sinon les familles a portee, sinon ses
        # gens), et comment la deplacer ; le reste, Alt tenu.
        if len(rows) > 1 and not theme.detail():
            here = [row for row in rows if row[0].startswith("Ici : ")]
            rows = here or rows[:1]
            move += MORE_HINT
        tips.append(((x, y, w, h), rows + [(move, C.lin, "mini")]))


def _bars(r, state, got, lay, tips) -> None:
    """LES JAUGES (render.band_gauges) et leur bulle : deux lignes."""
    band, open_ = got["band"], got["open"]
    gauges = got["view"][2]
    clan = next((g["clan"] for g in gauges if g.get("clan")), None)
    if not open_ and clan and clan["loyalty"] >= ATTACH_SHOWN and (clan["months"] is None or clan["months"] > LEAVES_SHOWN):
        gauges = [g for g in gauges if g["label"] != "Attachement"]
    x, y, w, h = lay["bars"]
    gap = 14
    # L'attachement est court (« fidèle ») : il laisse la place aux notes.
    small = 114 if len(gauges) > 2 else 0
    gw = (w - gap * (len(gauges) - 1) - small) // max(1, len(gauges) - (1 if small else 0))
    rects = []
    for g in gauges:
        width = small if small and g["label"] == "Attachement" else gw
        note = gauge_note(g["note"], width) if open_ else ""
        theme.gauge(r.screen, (x, y, width, h), g["frac"], g["label"], g["value"], g["color"], note, g.get("note_color"))
        if g.get("trend"):
            # LE SENS DU NOMBRE (bands.stock_sense, comme la bulle et la
            # barre) : une pointe qui monte (vert) ou descend (rouge).
            vw = theme.font("petit_gras").size(g["value"])[0]
            up = g["trend"] > 0
            theme._arrow(r.screen, x + width - vw - 11, y + 4, up, g.get("trend_color") or (C.bon if up else C.mauvais))
        for m in g.get("marks", ()):
            if isinstance(m, tuple):
                # L'hiver : ce que la reserve doit tenir pour le passer.
                at = x + min(width - 2, int(width * m[0]))
                pygame.draw.line(r.screen, m[1], (at, y + 15), (at, y + 31), 2)
            else:
                at = x + int(width * m)
                pygame.draw.line(r.screen, C.os, (at, y + 17), (at, y + 29), 1)
        rect = (x - 4, y - 4, width + 8, h + 4)
        rects.append(rect)
        tips.append((rect, _gauge_tip(band, g)))
        x += width + gap
    r.band_hits["gauges"] = rects


def gauge_note(note: str, width: int) -> str:
    """La note sous une jauge, jamais coupee : trop longue (« vide au
    printemps (52 sem.) » d'un clan, trois jauges), sans ses semaines, puis
    sans « de nouveau » ; la bulle de la jauge et la prevision les disent."""
    font = theme.font("mini")
    bare = note.replace(": encore", ":").split(" (")[0]
    return next((said for said in (note, bare) if font.size(said)[0] <= width), bare.removeprefix("de nouveau "))


def _gauge_tip(band, g) -> list:
    """La bulle d'une jauge : ce qui vient, et ses nombres (les deux
    premieres lignes de objectifs.food_rows) ; le pourquoi et le conseil sont
    sur la ligne de la prevision (depliee), et sur ce qui menace."""
    if g.get("rows"):
        return _food(g["rows"][:TIP_ROWS])
    if g["label"] == "Attachement":
        now, rule = chiefs_words(g["clan"])
        return [(now, C.os, "mini"), (rule, C.lin, "mini")]
    return _lines(g["tip"], C.lin) if g.get("tip") else []


def chiefs_words(clan: dict) -> tuple[str, str]:
    """L'attachement d'un clan (chiefs.clan_view), en deux lignes : ce qu'il
    fait, et quand il part ; et la regle."""
    now = "Il n'obéit plus à vos ordres" if clan["loyalty"] < chiefs.OBEY else "Il obéit à vos ordres"
    if clan["when"] and clan["loyalty"] >= chiefs.FAITHFUL and clan["months"]:
        now += f", mais son attachement baisse : il {clan['when']}"
    elif clan["when"]:
        now += f" ; il {clan['when']}"
    elif clan["loyalty"] >= chiefs.FAITHFUL:
        now += " et ne part pas"
    return now + ".", f"Sous {chiefs.FAITHFUL:.0f}, il prépare son départ ; sous {chiefs.OBEY:.0f}, il n'obéit plus."


def _food(rows) -> list:
    """Des lignes de objectifs.food_rows pour une bulle de TIP_W pixels : une
    rangee de nombres garde ceux qui tiennent sur une ligne."""
    out = []
    for text, tone in rows:
        if tone == "pastilles" and getattr(text, "chips", None):
            keep, used = [], 0
            for c in text.chips:
                used += theme.data_chip_w(c[1], c[2], c[0], arrow=theme._chip_point(c)) + 6
                if keep and used > TIP_W - 26:
                    break
                keep.append(c)
            text = objectifs.chip_row(keep)
            out += render_objectifs.food_tip_rows([(text, tone)])
        else:
            font = theme.font("mini")
            if font.size(text)[0] > TIP_W - 26 and theme.fit_wrap(font, text, TIP_W - 26, 1)[0].endswith("…"):
                # « 23 lieux autour d'elle : 3 aussi cueillis par... » : le nombre.
                text = text.split(" : ")[0]
            out += [(row,) + tuple(render_objectifs.food_tip_rows([(text, tone)])[0][1:]) for row in theme.fit_wrap(font, text, TIP_W - 26, 1)]
    return out


def _lines(text: str, col, rows: int = TIP_ROWS) -> list:
    """Un texte en deux lignes de bulle au plus (theme.fit_wrap)."""
    return [(row, col, "mini") for row in theme.fit_wrap(theme.font("mini"), text, TIP_W - 26, rows)]


def _slot(r, state, got, lay, tips, mx, my) -> None:
    """CE QUI MENACE OU BLOQUE (repliee : une ligne, rien sinon) ; la
    PREVISION des vivres (depliee) : ses pastilles, une ligne, et sa bulle
    entiere. La pastille du conseil : un clic, la camera va a son repere."""
    band, open_ = got["band"], got["open"]
    x, y, w, h = lay["row"]
    r.band_hits["advice"] = None
    r.band_hits["slot"] = (x - 4, y - 2, w + 8, h) if h > 0 else (0, 0, 0, 0)
    if h <= 0:
        return
    _info, _said, _gauges, (_text, slot_col, slot_tip), chips = got["view"]
    if open_:
        # Un ordre bloque se lit entier sur sa ligne : pas de bulle qui le redit.
        # Le titre (« Les vivres ») est deja sur la jauge : quatre lignes.
        tip = slot_tip if "text" not in (got["said"]["threat"] or {}) else []
        tip = tip[1:] if tip and tip[0][0] == "Les vivres" else tip
    else:
        said = got["said"]["threat"]
        chips = said.get("chips") or []
        if not chips:
            for row in _rows_of(r, said["text"], theme.font("petit"), w, 1):
                theme.text(r.screen, row, "petit", C.alerte, (x, y), w)
            return
        food = objectifs.band_food(state, band) or {}
        rows = food.get("rows") or []
        tip = _food(rows[2:4] or rows[:TIP_ROWS])
    if chips:
        chips = fit_chips(chips, w + 4)
        # (la pastille dit le premier conseil du plan : objectifs.food_view)
        advised = next(iter(situations.plan_of(state, band)), None)
        food = objectifs.band_food(state, band) or {}
        for (_icon, _label, tone), rect in zip(chips, draw_chips(r.screen, chips, x - 2, y + 1, w + 4)):
            if tone != "conseil" or rect is None:
                continue
            advice = render_objectifs.food_tip_rows(food.get("advice_rows") or [])
            act = ADVICE_HINTS.get(advised["kind"]) if advised is not None else None
            hint = [(act, C.cendre, "mini")] if act else []
            if not open_ and advice:
                # Repliee : ce que la pastille ne dit pas, le gain et le prix.
                gain = (advised or {}).get("gain")
                text = francais.maj(gain) + "." if gain else advice[0][0]
                advice = [(row[0],) + tuple(advice[0][1:]) for row in _lines(text, C.lin, TIP_ROWS)]
                # Deux lignes : le prix passe avant ce que fait le clic (elle en a l'air).
                hint = hint[: TIP_ROWS - len(advice)]
            if advice or hint:
                # Le conseil, a sa pastille : avant la bulle de la ligne.
                tips.insert(0, (rect, advice + hint))
            if act:
                r.band_hits["advice"] = (rect, advised)
                if _contains(rect, mx, my):
                    pygame.draw.rect(r.screen, C.savoir, rect, 1, border_radius=3)
        y += CHIP_ROW
    if open_:
        for row in got["slot_rows"]:
            theme.text(r.screen, row, "petit", slot_col, (x, y), w)
            y += CARD_LINE_H
    if tip:
        tips.append((r.band_hits["slot"], tip))


def _buttons(r, state, got, lay, tips, mx, my) -> None:
    """LES ORDRES : l'impossible eteint (sa bulle dit pourquoi), le village
    possible en avant, le moment de deposer allume, lever le camp a confirmer ;
    « Arrêter » toujours au bout, eteint quand rien ne marche."""
    band, open_ = got["band"], got["open"]
    why = dict(orders.band_actions(state, band.id))
    labels = dict(BAND_BUTTONS)
    labels.update(orders.labels(state, band.id))
    labels["halt"] = HALT_LABEL
    effects = orders.hints(state, band.id)
    word, fem = unit_word(state, band)
    effects["halt"] = halt_hint(word, fem)
    why["halt"] = "" if can_halt(state, band) else (got["said"]["threat"] or {}).get("text") if band.retreating else f"{francais.maj(word)} ne marche pas."
    for key, rect in lay["buttons"].items():
        on = not why.get(key, "?")
        hover = _contains(rect, mx, my)
        head, key_hint = split_hint(labels[key])
        # Le bouton "camp" d'une troupe ravage (ravage.py) : une torche.
        icon = "torche" if key == "camp" and band.kind == "armee" else BAND_ICONS.get(key)
        # Fonder le village, quand c'est possible : le but du debut, en avant.
        rank = "principal" if key == "village" and on and band.kind != "armee" else "second"
        armed = key == "camp" and getattr(r, "camp_armed", None) == band.id
        # LE MOMENT DE DEPOSER SE VOIT (objectifs.deposit_now ; 2026-12-11,
        # tour 8 bis) : le conseil dit Deposer et la reserve est pleine.
        ready = key == "deposit" and on and objectifs.deposit_now(state, band)
        effect = effects.get(key) or ""
        if armed:
            # LEVER LE CAMP SE CONFIRME (partie_carte.camp_lift) : le premier
            # appui l'arme, le second le leve.
            head, effect = "Confirmer ?", "Un second appui lève le camp : le campement disparaît."
        elif ready and not sites.granary_for(state, band):
            # Pres du village qui manquera, l'effet dit son grenier
            # (orders.hints, sites.granary_for ; 2026-12-21).
            effect = "La réserve est pleine : garde le reste pour l'hiver (le conseil)."
        theme.button(r.screen, rect, head if open_ else "", rank, on, hover and on, icon_key=icon, key_hint=key_hint if open_ else "", role="bouton_petit", active=armed or ready)
        if key == "halt" and not open_:
            _stop_sign(r.screen, rect, C.os if on else C.eteint)
        if hover:
            name = head + (f" [{key_hint}]" if key_hint else "")
            tips.append((rect, button_tip("" if open_ else name, effect if on else why.get(key, ""), on)))
    fold = lay["fold"]
    hover = _contains(fold, mx, my)
    head, key_hint = split_hint(FOLD_LABELS[open_])
    if open_:
        theme.button(r.screen, fold, head, "discret", True, hover, role="bouton_petit")
    else:
        theme.button(r.screen, fold, "", "second", True, hover)
    _chevron(r.screen, (fold[0] + (14 if open_ else fold[2] // 2), fold[1] + fold[3] // 2), not open_, C.braise if hover else C.lin)
    if hover:
        tips.append((fold, [(FOLD_LABELS[open_], C.os, "petit_gras"), (FOLD_HINT if open_ else OPEN_HINT, C.lin, "mini")]))


def button_tip(name: str, text: str, on: bool) -> list:
    """LA BULLE D'UN BOUTON : deux lignes au plus. Repliee : son nom et sa
    touche, puis l'effet, ou ce qui l'empeche ; un effet trop long pour une
    ligne suit son nom. Depliee (name vide : il est sur le bouton) : l'effet."""
    col = C.lin if on else C.alerte
    font = theme.font("mini")
    if not name:
        return _lines(text, col) if text else []
    head = [(name, C.os, "petit_gras")]
    if not text:
        return head
    if font.size(text)[0] <= TIP_W - 26:
        return head + [(text, col, "mini")]
    return _lines(f"{name} : {text[:1].lower()}{text[1:]}", col)


def _stop_sign(surf, rect, col) -> None:
    """« Arrêter » : un carre plein, au milieu du bouton."""
    s = 10
    pygame.draw.rect(surf, col, (rect[0] + (rect[2] - s) // 2, rect[1] + (rect[3] - s) // 2, s, s), border_radius=2)


def _chevron(surf, at, up: bool, col) -> None:
    """La pointe qui deplie (vers le haut) ou replie (vers le bas)."""
    x, y = at
    d = -3 if up else 3
    pygame.draw.lines(surf, col, False, [(x - 5, y - d), (x, y + d), (x + 5, y - d)], 2)


# --- ses bulles -----------------------------------------------------------------------------


def draw_tip(r) -> None:
    """La bulle de ce que la souris survole dans la fiche, par-dessus la carte
    et ses fiches, a cote de la fiche (theme.tooltip, whole : elle se lit en
    entier) ; jamais a travers une fenetre posee sur elle."""
    tip = getattr(r, "card_tip", None)
    if not tip or fenetres.covers(r, *pygame.mouse.get_pos(), after=KEY):
        return
    rows, rect = tip
    width = render_objectifs.FOOD_TIP_W if len(rows) > TIP_ROWS else TIP_W
    # Sous la barre du haut, meme quand la fiche est tout en haut.
    theme.tooltip(r.screen, rows, rect[0], max(HUD_HEIGHT + 8, rect[1] - 140), width, avoid=rect, terms=False, top=HUD_HEIGHT + 8, whole=_box(r.band_hits))
