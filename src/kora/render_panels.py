"""Panneaux Tribu (chef, clans, attachement) et Peuples (diplomatie),
cartes d'evenements.

Les rectangles cliquables sont enregistres pendant le dessin dans
layout["items"] (comme les lignes du journal) ; app.py lit side_hit.
"""

from __future__ import annotations

import pygame

from src.kora import fenetres, francais
from src.kora import (
    points,
    chiefs,
    diplo,
    diplo as _diplo,
    events,
    goods,
    influence,
    learning,
    money,
    places,
    sites,
    tech,
    theme,
    villages as _v,
    villages,
)
from src.kora.peoples import civ_of, color_of
from src.kora.bands import civ_band_cap, civ_band_count, max_bands_of, tribe_band_count

from src.kora.theme import C
from src.kora.gamestate import shown_tick
from src.kora.render_batiments import shown_works
from src.kora.layout import (  # noqa: F401
    panel_box,
    side_layout,
)
from src.kora.layout import COL_W, COL_X, HUD_HEIGHT
from src.kora.globe import hex_to_globe_screen
from src.kora import batiments
from src.kora import guerre
from src.kora.objectifs import WAR_NEWS, chip_row, treasury_alert, village_tips, wars_alert  # noqa: F401

# L'icone d'un evenement : un mot de son nom, sinon son humeur.
EVENT_WORDS = (
    ("fievre", "epidemie"), ("mal", "epidemie"), ("loup", "loup"), ("ours", "danger"), ("hiver", "froid"),
    ("neige", "froid"), ("froid", "froid"), ("feu", "feu"), ("incendie", "incendie"), ("crue", "inondation"),
    ("seche", "secheresse"), ("chasse", "chasse"), ("gibier", "cerf"), ("troupeau", "troupeau"), ("bison", "bison"),
    ("mammouth", "mammouth"), ("peche", "peche"), ("poisson", "peche"), ("baie", "baies"), ("champignon", "champignon"),
    ("herbe", "herbes"), ("semence", "ble"), ("recolte", "ble"), ("grenier", "grenier"), ("village", "village"),
    ("offre", "peuples"), ("tribut", "balance"), ("contact", "peuples"), ("etranger", "peuples"), ("mariage", "couronne"),
    ("chef", "chef"), ("succession", "chef"), ("clan", "tribu"), ("cache", "cache"), ("camp", "camp"),
    ("esprit", "totem"), ("reve", "totem"), ("ancetre", "dolmen"), ("pierre", "menhir"), ("colporteur", "commerce"),
    ("marchand", "commerce"), ("porteur", "route"), ("route", "route"), ("raid", "combat"), ("guerre", "combat"),
)
MOOD_ICONS = {"chance": "collier", "danger": "danger", "esprit": "totem", "peuple": "peuples", "neutre": "feu"}
MOOD_STATE = {"danger": "danger", "chance": "connu", "esprit": "actif"}


def event_icon(ev) -> str:
    name = ev.id.lower()
    for word, key in EVENT_WORDS:
        if word in name:
            return key
    return MOOD_ICONS.get(ev.mood, "evenement")

# Les couleurs viennent de la charte (theme.C, docs/charte-graphique.txt).
BG = C.charbon
EDGE = C.bois
TEXT = C.os
SOFT = C.lin
NOTE = C.cendre
GOLD = C.ocre_jaune
GOOD = C.bon
BAD = C.mauvais
WARN = C.alerte


def _fonts(r):
    return theme.font("h1"), theme.font("h3")


def _box(r, rect, fill=None, edge=None, radius=8, width=1):
    """Une fenetre (peau) si on ne dit rien ; une carte sinon (un fond plus
    sombre que le cuir : un creux)."""
    if fill is None:
        theme.panel(r.screen, rect, "peau")
    elif sum(fill) < 60:
        theme.panel(r.screen, rect, "creux")
    else:
        theme.panel(r.screen, rect, "carte_choisie" if edge in (GOLD, C.ocre) else "carte")


def _text(r, font, text, color, x, y):
    # Par theme.text : un texte coupe (r._fit) se lit entier au survol.
    return theme.text(r.screen, text, font, color, (x, y))


def _button(r, rect, label, on=True, active=False, font=None):
    mx, my = fenetres.pointer()
    hover = on and rect[0] <= mx <= rect[0] + rect[2] and rect[1] <= my <= rect[1] + rect[3]
    role = "bouton_petit" if rect[3] < 30 else "bouton"
    f = theme.font(role)
    theme.button(r.screen, rect, theme.fit(f, label, rect[2] - 10), "second", on, hover, active=active, role=role)
    return hover


def _hover(rect) -> bool:
    mx, my = fenetres.pointer()
    return rect[0] <= mx <= rect[0] + rect[2] and rect[1] <= my <= rect[1] + rect[3]


_hover_at = _hover


def _tooltip(r, lines, x, y, avoid=None):
    """Petite fiche au survol : (texte, couleur) ; avoid : le bouton qu'elle
    ne doit pas cacher."""
    if lines:
        theme.tooltip(r.screen, lines, x, y, avoid=avoid)


def _signed(v: float) -> str:
    v = round(v)
    return f"+{v}" if v > 0 else str(v)


def _loyalty_bar(r, x, y, w, value, tint):
    theme.bar(r.screen, (x, y, w, 9), max(0.0, min(100.0, value)) / 100.0, tint, marks=(chiefs.OBEY / 100.0, chiefs.FAITHFUL / 100.0))


# La regle, au bas de l'onglet : UNE ECHELLE, avant comme apres le premier
# village (2026-12-21, le troisieme testeur : « sous 20, le clan peut partir »
# avant, « sous 60, il prepare son depart » apres, deux echelles pour une
# jauge) ; avant le village, ce qui vaut maintenant d'abord, et le chef court
# encore les clans.
# Pas « à 60 et plus, il ne part pas » (2026-12-21, le deuxieme testeur : a cote
# de « attachement 65 : il part dans 9 mois », deux verites qui se contredisent :
# l'attachement baisse). Ce qui se passe SOUS chaque borne ; le reste, le but
# vers lequel il va, est a la ligne du clan.
RULE_SETTLED = (
    f"L'attachement change chaque mois · sous {chiefs.FAITHFUL:.0f}, un clan prépare son départ · "
    f"sous {chiefs.OBEY:.0f}, il n'obéit plus."
)
RULE = (
    f"Sous {chiefs.OBEY:.0f}, un clan n'obéit plus · sous {chiefs.FAITHFUL:.0f}, dès votre premier village, il prépare "
    f"son départ · chef à {francais.lieues(chiefs.VISIT_RANGE)} : +{chiefs.VISIT_GAIN:.0f}/mois."
)


def clan_trend(state, band) -> tuple[str, dict]:
    """La ligne d'un clan dans l'onglet Tribu : OU IL VA A LA LONGUE
    (chiefs.target_later), dans quel sens, et quand il part : « Clan d'Ilta :
    attachement 65, baisse vers 30 ; il part dans 9 mois » (2026-12-21, le
    troisieme testeur : « 97, monte vers 100 ; il part dans environ 12 ans » :
    le but d'aujourd'hui taisait la raison qui grandit) ; et clan_view."""
    who = band.leader.name if band.leader is not None else f"bande {band.id}"
    target = chiefs.target_later(state, band)
    clan = chiefs.clan_view(state, band)
    way = "baisse vers" if target < clan["loyalty"] - 0.5 else "monte vers" if target > clan["loyalty"] + 0.5 else "reste à"
    head = f"Clan {francais.de(who)} : attachement {clan['loyalty']:.0f}, {way} {target:.0f}"
    if clan["when"]:
        head += f" ; il {clan['when']}"
    return head, clan


def tribe_alert(state) -> bool:
    """L'onglet Tribu s'allume quand un clan n'obeit plus ; l'onglet des
    villages, quand un village est agite."""
    if not has_nomads(state):
        return any(
            villages.stability(state, s) < villages.UNREST
            for s in state.sites.values()
            if s.kind == "village" and s.tribe_id == state.viewer and places.band_of(state, s) is not None
        )
    return any(
        b.tribe_id == state.viewer and b.kind != "armee" and not chiefs.is_chief_band(state, b) and chiefs.clan_view(state, b)["risk"] >= 2
        for b in state.bands.values()
    )


def has_nomads(state) -> bool:
    """Le peuple a encore des clans nomades (ni village, ni troupe)."""
    return any(
        b.tribe_id == state.viewer and b.population > 0 and not b.village and b.kind != "armee"
        for b in state.bands.values()
    )


def tribe_tab_label(state) -> str:
    """Plus de nomades : l'onglet Tribu devient celui des villages."""
    if has_nomads(state):
        return "Tribu"
    n = len(sites.of_tribe(state, state.viewer, "village"))
    if n == 0:
        return "Tribu"
    return "Village" if n == 1 else "Villages"


# --- Tribu ------------------------------------------------------------------------


def start_bonus_text(state, tribe) -> str:
    """Les bonus de depart encore actifs, et le temps qu'il leur reste."""
    if not getattr(tribe, "start_bonuses", None):
        return ""
    left = max(0, tribe.start_bonus_until - shown_tick(state))
    years = left // 52
    if years >= 1:
        when = f"encore {years} an{'s' if years > 1 else ''}"
    else:
        when = f"encore {max(1, left)} semaine{'s' if left > 1 else ''}"
    names = ", ".join(tech.START_BONUSES[b].name for b in tribe.start_bonuses if b in tech.START_BONUSES)
    return f"Bonus de départ : {names} ({when})"


def _start_bonus_chip(r, state, tribe, right: int, y: int, ui) -> None:
    text = start_bonus_text(state, tribe)
    if not text:
        return
    w = r.tiny.size(text)[0]
    rect = (right - w, y, w, 14)
    _text(r, r.tiny, text, GOLD, rect[0], y)
    if _hover(rect):
        lines = []
        for bid in tribe.start_bonuses:
            bonus = tech.START_BONUSES.get(bid)
            if bonus is None:
                continue
            lines.append((bonus.name, GOLD))
            lines.extend((f"  {line}", SOFT) for line in tech.start_bonus_lines_for(tribe, bonus))
        lines.append((f"Choisis à la création du peuple, ils durent {tech.START_BONUS_YEARS} ans.", NOTE))
        ui.setdefault("_tips", []).append((lines, rect[0] - 120, y + 18))


def prepare(width: int, height: int):
    """Les fenetres de cote (Tribu, Peuples, Journal), faites d'avance
    (theme.prepare_step, pendant l'ecran titre) : la plus grande, 1 450 x
    786, coutait 7 a 14 ms a sa premiere ouverture. Un `yield` par fenetre."""
    for panel in ("tribu", "peuples", "journal"):
        _x, _y, bw, bh = side_layout(width, height, panel=panel)["box"]
        if bw > 2 and bh > 2:
            theme.panel_surface(bw, bh, "peau")
        yield


theme.PREPARERS.append(prepare)


def tribe_height(state) -> int | None:
    """La hauteur de ce que montre Tribu (layout.panel_box, content_h ;
    2026-12-10, septieme tour : un seul clan dans une fenetre de 660 pixels) :
    l'en-tete et le chef (154), une ligne par clan (26), puis le pourquoi du
    clan choisi (140), ou, seul, ses deux lignes (60). None : les villages
    (draw_villages), a leur taille habituelle."""
    if tribe_tab_label(state) != "Tribu" or state.tribes.get(state.viewer) is None:
        return None
    n = sum(1 for b in state.bands.values() if b.tribe_id == state.viewer and b.population > 0)
    return 154 + 26 * max(1, n) + 12 + (140 if n > 1 else 60)


def draw_tribe(r, state, layout, ui) -> None:
    title_font, head_font = _fonts(r)
    items = layout["items"]
    bx, by, bw, bh = layout["box"]
    tribe = state.tribes.get(state.viewer)
    if tribe is None:
        return
    if tribe_tab_label(state) != "Tribu":
        draw_villages(r, state, layout, ui)
        return
    _box(r, (bx, by, bw, bh))
    color = color_of(tribe)
    pygame.draw.rect(r.screen, color, (bx, by + 10, 5, 44), border_radius=2)
    _text(r, title_font, tribe.name, TEXT, bx + 18, by + 10)
    bands = sorted(
        (b for b in state.bands.values() if b.tribe_id == state.viewer and b.population > 0),
        key=lambda b: (not chiefs.is_chief_band(state, b), b.id),
    )
    pop = sum(b.population for b in bands)
    know = tech.bonuses(tribe)
    camps = len(sites.of_tribe(state, state.viewer, "camp"))
    caches = len(sites.of_tribe(state, state.viewer, "cache"))
    civ = civ_of(state, tribe)
    # Le compte des bandes en mots (2026-12-04, le testeur : "2/8 bandes" se
    # lisait "la bande 2 sur 8") ; la ligne ne deborde jamais du panneau.
    stats = (
        f"Prestige {tribe.prestige}  ·  {pop} personnes  ·  {francais.nombre(tribe_band_count(state, state.viewer), 'bande')}, {max_bands_of(state, state.viewer)} au plus"
        + f" (civilisation : {civ_band_count(state, civ)} sur {civ_band_cap(state, civ)})"
        + f"  ·  campements {camps}/{know.camps}  ·  caches {caches}/{know.caches}"
    )
    _text(r, r.tiny, r._fit(r.tiny, stats, bw - 36), NOTE, bx + 18, by + 40)
    # Le chef.
    y = by + 64
    heart = chiefs.chief_band(state, state.viewer)
    _box(r, (bx + 12, y, bw - 24, 62), fill=(32, 24, 19), edge=(60, 56, 44), radius=6)
    if heart is not None and heart.leader is not None:
        _draw_crown(r.screen, bx + 30, y + 16)
        lead = heart.leader
        _text(r, head_font, f"{lead.name}, chef de la tribu ({chiefs.age(state, lead)} ans)", TEXT, bx + 44, y + 6)
        effects = []
        names = []
        for t in lead.traits:
            trait = chiefs.TRAITS.get(t)
            if trait is None:
                continue
            names.append(trait.name)
            for line in chiefs.trait_lines(trait):
                # La bande du chef est toujours fidele : "Son clan" ne compte pas.
                if line.startswith("Son clan"):
                    continue
                line = line.replace("Chef de la tribu : ", "")
                if line not in effects:
                    effects.append(line)
        line = " · ".join(names) if names else "Sans trait particulier"
        _text(r, r.tiny, line, GOLD, bx + 44, y + 28)
        if effects:
            _text(r, r.tiny, r._fit(r.tiny, "  ;  ".join(effects), bw - 80), SOFT, bx + 44, y + 44)
    heir_band = next((b for b in bands if b.leader is not None and b.leader.pid == tribe.heir), None)
    heir = f"Héritier : {heir_band.leader.name} (clan de {heir_band.population})" if heir_band else "Héritier : aucun (son clan d'abord)"
    hw = r.tiny.size(heir)[0]
    _text(r, r.tiny, heir, NOTE, bx + bw - 24 - hw, y + 8)
    reach = know.chief_reach
    reach_line = f"Emprise du chef : {francais.lieues(reach)}"
    _text(r, r.tiny, reach_line, NOTE, bx + bw - 24 - r.tiny.size(reach_line)[0], y + 24)
    if tribe.settled_at >= 0:
        years = max(0, shown_tick(state) - tribe.settled_at) // 52
        since = f"depuis {years} an{'s' if years > 1 else ''}" if years else "depuis cette année"
        settled = f"Peuple fixé {since} : les clans nomades s'éloignent"
        _text(r, r.tiny, settled, WARN, bx + bw - 24 - r.tiny.size(settled)[0], by + 16)
    _start_bonus_chip(r, state, tribe, bx + bw - 24, by + (2 if tribe.settled_at >= 0 else 16), ui)
    # Les clans.
    y += 72
    cols = {"clan": bx + 20, "gens": bx + 206, "att": bx + 250, "dist": bx + 424, "act": bx + bw - 12 - 184}
    for key, label in (("clan", "Clan"), ("gens", "Gens"), ("att", "Attachement"), ("dist", "Distance")):
        _text(r, r.tiny, label, NOTE, cols[key], y)
    y += 18
    pick = ui.get("tribe_pick")
    row_h = 26
    # Sous les clans : le pourquoi du clan choisi (140), ou, seul, ses deux
    # lignes (60 : tribe_height).
    bottom_rows = by + bh - (150 if len(bands) > 1 else 70)
    for band in bands:
        if y + row_h > bottom_rows:
            _text(r, r.tiny, f"... et {len(bands) - bands.index(band)} autres clans", NOTE, cols["clan"], y + 4)
            y += row_h
            break
        row = (bx + 12, y, bw - 24, row_h - 2)
        chosen = band.id == pick
        if chosen or _hover(row):
            pygame.draw.rect(r.screen, (45, 34, 26) if not chosen else (62, 47, 34), row, border_radius=4)
        items[f"tribe_row:{band.id}"] = row
        is_heart = chiefs.is_chief_band(state, band)
        pygame.draw.circle(r.screen, color, (cols["clan"] + 5, y + 12), 5)
        name = band.leader.name if band.leader is not None else f"Bande {band.id}"
        if band.village:
            site = _v.site_of(state, band)
            place = _v.name(site) if site is not None else "village"
            label = f"{place} ({name}, chef)" if is_heart else f"Village {francais.de(place)}"
        elif band.kind == "armee":
            label = f"Troupe {francais.de(name)}"
        else:
            label = f"{name} (chef)" if is_heart else f"Clan {francais.de(name)}"
        _text(r, r.small, r._fit(r.small, label, 176), TEXT, cols["clan"] + 16, y + 4)
        _text(r, r.small, str(r.shown_count(state, band)), SOFT, cols["gens"], y + 4)
        if is_heart:
            _text(r, r.tiny, "cœur de la tribu", GOLD, cols["att"], y + 6)
        else:
            # Une barre, un mot, une couleur : le vrai risque (chiefs.risk) ;
            # et le delai s'il part.
            clan = chiefs.clan_view(state, band)
            tint = theme.RISK_COLORS[clan["risk"]]
            _loyalty_bar(r, cols["att"], y + 9, 40, clan["loyalty"], tint)
            said = f"{clan['loyalty']:.0f} {clan['word']}" + (f" · {clan['short']}" if clan["short"] else "")
            _text(r, r.tiny, said, tint, cols["att"] + 45, y + 5)
            if heart is not None:
                d = points.lieux(state.world, band, heart)
                _text(r, r.tiny, francais.lieues(d, "ici"), WARN if d > reach else SOFT, cols["dist"], y + 5)
        ax = cols["act"]
        see = (ax, y + 2, 44, 20)
        items[f"tribe_see:{band.id}"] = see
        _button(r, see, "Voir")
        honor = (ax + 50, y + 2, 64, 20)
        why = chiefs.can_honor(state, band.id)
        items[f"tribe_honor:{band.id}"] = honor
        _button(r, honor, "Honorer", on=not why)
        if _hover(honor):
            # Ce qu'il fera vraiment (chiefs.honor_text) : la bulle de la fiche.
            tip = [(why, WARN)] if why else [(chiefs.honor_text(state, band), SOFT)]
            # A gauche du bouton : les onglets de droite couvrent la bulle.
            ui.setdefault("_tips", []).append((tip, honor[0] - 260, honor[1] + 24))
        heir_rect = (ax + 120, y + 2, 64, 20)
        can_heir = not is_heart and band.leader is not None and tribe.heir != band.leader.pid
        items[f"tribe_heir:{band.id}"] = heir_rect
        _button(r, heir_rect, "Héritier", on=can_heir)
        y += row_h
    # Pourquoi (clan choisi).
    band = state.bands.get(pick) if pick is not None else None
    # LE DETAIL PARLE DE LA LIGNE SURLIGNEE (2026-12-12, tour 8 quater, le
    # testeur B : la bande du chef choisie, sa ligne surlignee, et le detail
    # disait « Clan de Maeeta : attachement 80 ») : la bande du chef choisie,
    # le detail dit la sienne (le coeur de la tribu, sans attachement).
    chief_pick = band is not None and band.tribe_id == state.viewer and chiefs.is_chief_band(state, band)
    chief_band = band if chief_pick else None
    if band is None or band.tribe_id != state.viewer or chiefs.is_chief_band(state, band):
        band = next((b for b in bands if not chiefs.is_chief_band(state, b)), None)
    # Un seul clan : ses deux lignes sous la table (la fenetre a leur taille :
    # tribe_height) ; sinon le pourquoi du clan choisi, en bas.
    dy = by + bh - 140 if band is not None else y + 12
    pygame.draw.line(r.screen, (72, 53, 38), (bx + 14, dy), (bx + bw - 14, dy))
    if band is not None and chief_band is not None:
        who = chief_band.leader.name if chief_band.leader is not None else "du chef"
        others = [b for b in bands if not chiefs.is_chief_band(state, b)]
        _text(r, r.small, r._fit(r.small, f"Bande {francais.de(who)} (chef) : le cœur de la tribu, sans attachement à tenir", bw - 36), TEXT, bx + 18, dy + 8)
        _text(r, r.tiny, r._fit(r.tiny, "Les autres clans s'attachent à elle : " + " · ".join(
            f"Clan {francais.de(b.leader.name) if b.leader is not None else str(b.id)} {b.loyalty:.0f}" for b in others), bw - 36), SOFT, bx + 18, dy + 32)
        _text(r, r.tiny, r._fit(r.tiny, "Le détail d'un clan : choisissez-le (Voir, ou sur la carte).", bw - 36), NOTE, bx + 18, dy + 50)
        _text(r, r.tiny, r._fit(r.tiny, RULE if tribe.settled_at < 0 else RULE_SETTLED, bw - 36), NOTE, bx + 18, by + bh - 20)
        for tip in ui.pop("_tips", []):
            _tooltip(r, *tip)
        return
    if band is None:
        _text(r, r.small, "Un seul clan : la tribu suit son chef.", SOFT, bx + 18, dy + 10)
        _text(r, r.tiny, "Quand vous scindez, chaque nouveau clan a son chef de bande et son attachement.", NOTE, bx + 18, dy + 32)
        for tip in ui.pop("_tips", []):
            _tooltip(r, *tip)
        return
    head, clan = clan_trend(state, band)
    _text(r, r.small, r._fit(r.small, head, bw - 130), theme.RISK_COLORS[clan["risk"]] if clan["risk"] >= 2 else TEXT, bx + 18, dy + 8)
    if band.leader is not None and band.leader.traits:
        tr = " · ".join(chiefs.TRAITS[t].name for t in band.leader.traits if t in chiefs.TRAITS)
        tw = r.tiny.size(tr)[0]
        _text(r, r.tiny, tr, GOLD, bx + bw - 20 - tw, dy + 10)
    parts = sorted(chiefs.loyalty_parts(state, band), key=lambda it: -abs(it[1]))
    parts = [p for p in parts if p[0] != "Base"]
    col_w = (bw - 36) // 2
    shown = 8 if band.notables else 10
    top = dy + 32
    for i, (label, value) in enumerate(parts[:shown]):
        cx = bx + 18 + (i % 2) * col_w
        cy = top + (i // 2) * 16
        _text(r, r.tiny, f"{_signed(value):>4}", GOOD if value > 0 else BAD, cx, cy)
        _text(r, r.tiny, r._fit(r.tiny, label, col_w - 44), SOFT, cx + 36, cy)
    if band.notables:
        # Les anciens (chefs des clans reunis) : on peut leur confier le clan.
        ny = dy + 32 + 4 * 16 + 2
        _text(r, r.tiny, "Anciens :", GOLD, bx + 18, ny + 3)
        nx = bx + 90
        for person in band.notables:
            label = f"{person.name} ({chiefs.age(state, person)} ans)"
            bwid = r.tiny.size(label)[0] + 16
            rect = (nx, ny, bwid, 20)
            items[f"promote:{band.id}:{person.pid}"] = rect
            _button(r, rect, label)
            if _hover(rect):
                traits = ", ".join(chiefs.TRAITS[t].name for t in person.traits if t in chiefs.TRAITS) or "sans trait"
                ui.setdefault("_tips", []).append(
                    ([(f"Lui confier le clan ({traits}, renommée {person.renown})", SOFT)], rect[0], rect[1] + 24)
                )
            nx += bwid + 6
    _text(r, r.tiny, r._fit(r.tiny, RULE if tribe.settled_at < 0 else RULE_SETTLED, bw - 36), NOTE, bx + 18, by + bh - 20)
    for tip in ui.pop("_tips", []):
        _tooltip(r, *tip)


# --- Villages (plus de nomades) --------------------------------------------------


def _chief_card(r, state, tribe, rect, head_font) -> None:
    """Le chef du peuple : nom, age, traits et leurs effets."""
    x, y, w, h = rect
    _box(r, rect, fill=(32, 24, 19), edge=(60, 56, 44), radius=6)
    heart = chiefs.chief_band(state, tribe.id)
    if heart is None or heart.leader is None:
        _text(r, r.small, "Pas de chef.", SOFT, x + 14, y + 8)
        return
    _draw_crown(r.screen, x + 18, y + 16)
    lead = heart.leader
    where = ""
    if heart.village:
        site = places.site_of(state, heart)
        where = f", gouverne {places.name(site)}" if site is not None else ""
    _text(r, head_font, r._fit(head_font, f"{lead.name}, chef du peuple ({chiefs.age(state, lead)} ans){where}", w - 44), TEXT, x + 32, y + 6)
    names, effects = [], []
    for t in lead.traits:
        trait = chiefs.TRAITS.get(t)
        if trait is None:
            continue
        names.append(trait.name)
        for line in chiefs.trait_lines(trait):
            if line.startswith("Son clan"):
                continue
            line = line.replace("Chef de la tribu : ", "")
            if line not in effects:
                effects.append(line)
    _text(r, r.tiny, " · ".join(names) if names else "Sans trait particulier", GOLD, x + 32, y + 28)
    if effects:
        _text(r, r.tiny, r._fit(r.tiny, "  ;  ".join(effects), w - 44), SOFT, x + 32, y + 44)


def draw_villages(r, state, layout, ui) -> None:
    """Le peuple n'a plus de nomades : ses villages, leur stabilite, leurs
    greniers, leurs metiers ; la reserve du peuple et ses echanges."""
    title_font, head_font = _fonts(r)
    items = layout["items"]
    bx, by, bw, bh = layout["box"]
    tribe = state.tribes[state.viewer]
    _box(r, (bx, by, bw, bh))
    color = color_of(tribe)
    pygame.draw.rect(r.screen, color, (bx, by + 10, 5, 44), border_radius=2)
    homes = [
        (s, places.band_of(state, s))
        for s in sorted(state.sites.values(), key=lambda s: s.id)
        if s.kind == "village" and s.tribe_id == state.viewer and places.band_of(state, s) is not None
    ]
    _text(r, title_font, f"Les villages {francais.du_peuple(tribe.name)}", TEXT, bx + 18, by + 10)
    pop = sum(b.population for b in state.bands.values() if b.tribe_id == state.viewer and b.population > 0)
    troops = sum(b.population for b in state.bands.values() if b.tribe_id == state.viewer and b.kind == "armee")
    know = tech.bonuses(tribe)
    stats = f"Prestige {tribe.prestige}  ·  {francais.nombre(pop, 'personne')}  ·  villages {len(homes)}/{know.villages}  ·  {troops} sous les armes"
    _text(r, r.tiny, stats, NOTE, bx + 18, by + 40)
    _start_bonus_chip(r, state, tribe, bx + bw - 24, by + 16, ui)
    y = by + 60
    _chief_card(r, state, tribe, (bx + 12, y, bw - 24, 62), head_font)
    y += 72
    # Le bas (la reserve du peuple, ses echanges) se mesure d'abord : la liste
    # des villages prend ce qui reste (2026-11-19 : avant, le bas debordait
    # et s'ecrivait sur lui-meme).
    good_rows = -(-len(goods.GOODS) // 2)
    dy = by + bh - 100 - good_rows * 18
    cols = {"nom": bx + 20, "gens": bx + 222, "stab": bx + 268, "grenier": bx + 436, "act": bx + bw - 12 - 110}
    for key, label in (("nom", "Village"), ("gens", "Gens"), ("stab", "Stabilité"), ("grenier", "Grenier au plus bas")):
        _text(r, r.tiny, label, NOTE, cols[key], y)
    y += 20
    bottom = dy - 8
    # Peu de villages : des lignes plus hautes, qui disent la recolte a venir.
    row_h = max(42, min(124, (bottom - y) // max(1, len(homes))))
    for site, band in homes:
        if y + row_h > bottom:
            _text(r, r.tiny, "... et d'autres villages", NOTE, cols["nom"], y + 4)
            break
        row = (bx + 12, y, bw - 24, row_h - 4)
        if _hover(row):
            pygame.draw.rect(r.screen, (45, 34, 26), row, border_radius=4)
        items[f"vil_row:{site.id}"] = row
        is_heart = chiefs.is_chief_band(state, band)
        # L'icone a sa place, le nom a cote (avant : l'icone couvrait la
        # premiere lettre).
        r.draw_village_icon(site, cols["nom"] + 10, y + 12, color, 5)
        label = places.name(site) + (" (le chef)" if is_heart else "")
        _text(r, r.small, r._fit(r.small, label, cols["gens"] - cols["nom"] - 40), TEXT, cols["nom"] + 30, y + 3)
        _text(r, r.small, str(r.shown_count(state, band)), SOFT, cols["gens"], y + 3)
        stab = villages.stability(state, site, band)
        tint = GOOD if stab >= 50 else WARN if stab >= villages.UNREST else BAD
        _loyalty_bar(r, cols["stab"], y + 9, 80, stab, tint)
        _text(r, r.tiny, f"{stab:.0f} {villages.stability_word(stab)}", tint, cols["stab"] + 86, y + 5)
        # Le CREUX avant la recolte (villages.food_low, 2026-11-27) : le point
        # le plus bas du grenier, celui ou l'on meurt de faim. LA SEULE VERITE
        # DU GRENIER (2026-12-21, le troisieme testeur) : la colonne la dit, pas
        # les semaines du jour (« 9 sem. » en rouge, « il manquera 2 sem. »).
        left, margin = villages.food_low(state, site, band)
        grain = f"{round(margin)} sem.".replace("-", "−") + (" · disette" if margin < 0 and row_h < 58 else "")
        _text(r, r.tiny, r._fit(r.tiny, grain, cols["act"] - cols["grenier"] - 6), BAD if margin < 0 else WARN if margin < 4 else GOOD, cols["grenier"], y + 5)
        # Seconde ligne : rang, metiers, chantier.
        crafts = ", ".join(f"{goods.CRAFTS[c].name.lower()} {n}" for c, n in sorted(goods.teams(site).items()) if n)
        job = shown_works(state, site)
        work = f"chantier : {batiments.BUILDINGS[job[0]].name.lower()} ({job[1]} sem.)" if job else "pas de chantier"
        second = f"{places.rank_name(band.population)}  ·  {crafts or 'aucun métier'}  ·  {work}"
        _text(r, r.tiny, r._fit(r.tiny, second, cols["act"] - cols["nom"] - 40), NOTE, cols["nom"] + 30, y + 21)
        if row_h >= 96:
            # Peu de villages, de la place : ce qui fait sa stabilite, en
            # pastilles (ce qui la porte en vert, ce qui la mine en rouge).
            parts = sorted(villages.stability_parts(state, site, band), key=lambda it: -abs(it[1]))
            chips = [(f"{_signed(v)} {label.lower()}", "gain" if v > 0 else "perte") for label, v in parts if round(v) != 0 and label != "Base"][:6]
            if chips:
                _text(r, r.tiny, "Stabilité :", NOTE, cols["nom"] + 30, y + 60)
                theme.effect_row(r.screen, chips, cols["nom"] + 104, y + 58, bw - 24 - 104 - 30, "mini", rows=2)
        if row_h >= 58:
            # Troisieme ligne : ce que le grain deviendra (la consequence,
            # pas le chiffre seul).
            when = "dès maintenant" if left <= 0 else f"dans {left} sem."
            if margin < 0:
                # Les seuls gestes possibles (objectifs.village_tips).
                tips = [tip.split(" (")[0] for tip in village_tips(state, band.tribe_id)]
                act = (" ou ".join(tips) + ", sinon ") if tips else ""
                fut = f"Au plus bas ({when}), le grain manquera {max(1, round(-margin))} sem. : {act}des gens mourront de faim."
                col = BAD
            elif margin < 4:
                fut = f"Au plus bas ({when}), il restera {round(margin)} sem. de grain : c'est juste."
                col = WARN
            else:
                fut = f"D'ici la récolte, le grain ne descendra pas sous {round(margin)} sem."
                col = SOFT
            _text(r, r.tiny, r._fit(r.tiny, fut, cols["act"] - cols["nom"] - 40), col, cols["nom"] + 30, y + 38)
        see = (cols["act"], y + 7, 44, 22)
        items[f"vil_see:{site.id}"] = see
        _button(r, see, "Voir")
        opn = (cols["act"] + 50, y + 7, 58, 22)
        items[f"vil_open:{site.id}"] = opn
        _button(r, opn, "Ouvrir")
        y += row_h
    # En bas : la reserve du peuple et les echanges.
    pygame.draw.line(r.screen, (72, 53, 38), (bx + 14, dy), (bx + bw - 14, dy))
    gy = theme.section(r.screen, "Réserve du peuple", bx + 18, dy + 8, bw - 36)
    need = goods.need(state, state.viewer)
    col_w = (bw - 36) // 2
    for i, good in enumerate(goods.GOODS):
        cx = bx + 18 + (i % 2) * col_w
        cy = gy + (i // 2) * 18
        have = goods.stock(state, state.viewer, good)
        ok = goods.supplied(state, state.viewer, good)
        made = goods.made(state, state.viewer, good)
        made_s = f"{made:.1f}".replace(".", ",")
        # Un point plein : pourvu ; un rond vide : en manque.
        if ok:
            pygame.draw.circle(r.screen, GOOD, (cx + 4, cy + 9), 4)
        else:
            pygame.draw.circle(r.screen, NOTE, (cx + 4, cy + 9), 4, 1)
        name = f"{goods.GOOD_NAMES[good]}"
        _text(r, r.tiny, r._fit(r.tiny, name, col_w - 150), TEXT if ok else SOFT, cx + 14, cy)
        count = f"{have:.0f}" + (f"  +{made_s}/sem." if made else "")
        cw = r.tiny.size(count)[0]
        _text(r, r.tiny, count, GOOD if made else SOFT, cx + col_w - 30 - cw - 70, cy)
        _text(r, r.tiny, "pourvu" if ok else "en manque", GOOD if ok else NOTE, cx + col_w - 30 - 64, cy)
    partners = [o for o in sorted(state.tribes) if o != state.viewer and _diplo.has_pact(state, state.viewer, o, "commerce")]
    ty = by + bh - 62
    if partners:
        names = ", ".join(state.tribes[o].name for o in partners[:4]) + ("..." if len(partners) > 4 else "")
        text = f"Accords commerciaux : {names}. Détail dans l'écran d'un village (Métiers et échanges)."
    else:
        text = f"Aucun accord commercial : proposez-en un dans Peuples (il faut {learning.nom_exige(state, 'echanges', state.viewer)})."
    _text(r, r.tiny, r._fit(r.tiny, text, bw - 36), SOFT, bx + 18, ty)
    _text(r, r.tiny, r._fit(r.tiny, f"Besoin : {need:.1f} de chaque bien par semaine (tous vos villages). Métiers : écran du village.".replace(".", ",", 1), bw - 36), NOTE, bx + 18, ty + 18)
    tip = "Plus de nomades : le peuple vit dans ses villages."
    _text(r, r.tiny, r._fit(r.tiny, tip, bw - 36), NOTE, bx + 18, by + bh - 24)
    for tip in ui.pop("_tips", []):
        _tooltip(r, *tip)


# --- Peuples : render_peuples.py (le conseil des peuples, 2026-10-18) ---------------------


# --- evenements -------------------------------------------------------------------------


def column_cards(state, ui) -> list:
    """Les cartes "A decider" de la colonne (5 au plus) ; en multijoueur, une
    carte repondue attend que l'hote applique la reponse : elle n'y est plus."""
    answered = ui.get("answered", ()) if isinstance(ui, dict) else ()
    return [p for p in events.pending(state, state.viewer) if p.uid not in answered][:5]


# Une carte a decider : une ligne (2026-12-20 ; avant, deux lignes et un
# medaillon, 48 pixels) ; et d'une carte a l'autre.
CARD_H = 28
CARD_STEP = CARD_H + 4
# LE TEMPS NE S'ARRETE PLUS POUR ELLE (2026-12-20) : elle se voit du coin de
# l'oeil quand elle arrive (CARD_NEW_S secondes, la carte entiere s'allume),
# et quand elle va se decider sans lui : orange sous CARD_SOON semaines,
# rouge sous CARD_RED (a la vitesse 5, dix semaines par seconde : sa derniere
# semaine seule durait un dixieme de seconde).
CARD_SOON = 26
CARD_RED = 13
CARD_NEW_S = 3.0
# UNE CARTE GRAVE NE RESSEMBLE PAS A UNE PETITE (2026-12-20, le testeur 3 de
# la 0.37 : il a manque deux alliances parmi « Une belle veine » et « Des
# mariages » ; et une petite carte en rouge passait pour urgente). Grave : un
# danger (Event.mood), ou ce qui lie deux peuples ; son fond est teinte tout
# le temps, elle s'allume deux fois plus longtemps en arrivant, et elle seule
# devient rouge a la fin (une petite : orange).
GRAVE_CARDS = (
    "offre_alliance", "offre_paix_blanche", "offre_treve", "offre_protection", "offre_confederation", "mariage_propose",
    "succession", "fourche",
)


def card_grave(ev) -> bool:
    return ev.mood == "danger" or ev.id in GRAVE_CARDS


def draw_event_cards(r, state, ui, top: int | None = None, at: dict | None = None) -> int:
    """Cartes "A decider" a gauche (voir events.py) ; rien s'il n'y en a pas.
    UNE LIGNE (2026-12-20) : le nom, les semaines qui restent ; elles
    respirent (elles attendent une decision) ; allumee en arrivant, orange
    puis ROUGE a la fin (CARD_NEW_S, CARD_SOON, CARD_RED) : le temps ne
    s'arrete plus seul, c'est ici qu'elle se voit. Un clic (ou E) l'ouvre. top : sous les alertes
    (render_objectifs) ; rend le y sous la derniere carte. at : la place de
    chacune (render_objectifs.draw_column : la colonne tenue sous la souris)."""
    r.event_hits = {}
    x, y = COL_X, top if top is not None else HUD_HEIGHT + 8
    w = COL_W
    # La fiche du tutoriel, ouverte, est en haut a gauche : les cartes passent dessous.
    hits = getattr(r, "tuto_hits", None) or {}
    box = fenetres.home(r, hits.get("box")) if hits.get("corner", True) else None
    if box is not None:
        y = max(y, box[1] + box[3] + 10)
    pending = column_cards(state, ui)
    if not pending:
        return y
    t = pygame.time.get_ticks() / 1000.0
    # Le bas de la colonne (la fiche epinglee, la fiche d'unite rangee a gauche).
    floor = getattr(r, "left_floor", r.screen.get_height() - 60)
    seen_at = r.__dict__.setdefault("_cards_seen_at", {})
    for uid in [u for u in seen_at if all(u != p.uid for p in pending)]:
        del seen_at[uid]
    for k, inst in enumerate(pending):
        ev = events.EVENTS.get(inst.event_id)
        if ev is None:
            continue
        key = ("carte", inst.uid)
        if at is not None:
            if key not in at:
                continue
            y = at[key]
        if y + CARD_H > floor:
            if at is None:
                break
            continue
        # La semaine MONTREE (gamestate.shown_tick ; 2026-12-10, tour 7, le
        # testeur : « encore 16 sem. » puis 15 juste apres la reprise, la date
        # restee a la semaine 29).
        left = max(0, inst.deadline - shown_tick(state))
        rect = (x, y, w, CARD_H)
        r.event_hits[inst.uid] = rect
        shown = r.__dict__.get("_column_shown")
        if shown is not None:
            shown[key] = rect
        last = left <= CARD_RED
        grave = card_grave(ev)
        news = max(0.0, 1.0 - (t - seen_at.setdefault(inst.uid, t)) / (CARD_NEW_S * (2.0 if grave else 1.0)))
        soon = left <= CARD_SOON
        last = last and grave
        col = C.mauvais if last else C.alerte if soon else C.braise if grave else C.ocre_jaune
        over = _hover(rect)
        theme.glow(r.screen, rect, col, (0.5 if last else 0.2) + 0.5 * theme.pulse(t + k * 0.4))
        theme.panel(r.screen, rect, "carte_survol" if over else "carte")
        if last or news > 0 or grave:
            # La carte entiere s'allume, pas un mot de plus.
            tint = theme._mix(C.nuit, C.mauvais, 0.45) if last else theme._mix(C.nuit, C.braise, max(0.3 if grave else 0.1, 0.1 + 0.6 * news))
            pygame.draw.polygon(r.screen, tint, theme.chamfer((x + 2, y + 2, w - 4, CARD_H - 4), 3))
        pygame.draw.rect(r.screen, col, (x + 1, y + 3, 4, CARD_H - 6), border_radius=2)
        r.screen.blit(theme.icon(event_icon(ev), 17, C.os if last else col), (x + 12, y + (CARD_H - 17) // 2))
        words = deadline_text(left, short=True)
        f = theme.font("mini_gras" if last else "mini")
        if card_last(left) and theme.font("petit_gras").size(ev.title)[0] > w - 54 - f.size(words)[0]:
            # Son nom en entier d'abord ; le rouge dit deja que c'est la fin.
            words = "1 sem."
        dw = f.size(words)[0]
        theme.text(r.screen, words, "mini_gras" if last else "mini", C.os if last else C.alerte if soon else C.cendre, (x + w - 10 - dw, y + 5))
        theme.text(r.screen, ev.title, "petit_gras" if grave else "petit", C.os, (x + 36, y + 4), w - 36 - 18 - dw)
        if over:
            # LEQUEL, et quand (2026-12-21 : « un choix se fera d'office »).
            label = office_said(r, state, inst)
            office = f"D'office {deadline_text(left)} : {label}." if label else f"Sans réponse, un choix se fera d'office {deadline_text(left)}."
            rows = [(ev.title, C.os, "petit_gras"), (office, C.lin, "mini"), ("Clic ou E : décider", C.braise, "mini")]
            r.__dict__.setdefault("_alert_tip", [])[:] = [(rows, rect)]
        y += CARD_STEP
    return y


def card_last(left: int) -> bool:
    """La derniere semaine d'une carte (left : events, deadline - la semaine
    montree) : a la fin de celle-ci, le choix se fait d'office."""
    return left <= 1


def deadline_text(left: int, short: bool = False) -> str:
    """Le temps qu'il reste pour repondre a un evenement : a 0, le choix par
    defaut se fait a la fin de cette semaine (events : deadline <= tick)."""
    if short:
        return "dernière semaine" if card_last(left) else f"{left} sem."
    if left <= 0:
        return "cette semaine"
    return f"dans {left} semaine{'s' if left > 1 else ''}"


# Une ligne de pastilles de plus dans un choix de carte : tant de pixels.
OPTION_LINE = 23

# Le haut du titre d'une carte dans sa boite (sa barre s'attrape jusque sous
# lui : fenetres.title_bar).
EVENT_TITLE_Y = 20


def event_modal_layout(width: int, height: int, n_options: int, text_lines: int = 4, see: bool = False, lines=None) -> dict:
    """La carte d'un evenement. lines : les lignes de pastilles de chaque
    choix (1 ou 2 : event_chip_lines) ; un choix lisible en entier prend sa
    seconde ligne (2026-12-10, septieme tour, le testeur : des choix coupes
    par « ... »)."""
    bw = min(760, width - 80)
    body = max(2, text_lines)
    lines = list(lines or [1] * n_options) + [1] * max(0, n_options - len(lines or ()))
    heights = [56 + OPTION_LINE * (max(1, n) - 1) for n in lines[:n_options]]
    bh = min(height - 70, max(140, 70 + 22 * body + 32) + sum(hh + 8 for hh in heights) + 18)
    bx = (width - bw) // 2
    by = max(56, (height - bh) // 2)
    options = {}
    oy = by + bh - 18 - sum(hh + 8 for hh in heights)
    for i, hh in enumerate(heights):
        options[i] = (bx + 28, oy, bw - 56, hh)
        oy += hh + 8
    close = (bx + bw - 124, by + 18, 100, 26)
    # « Voir » : ou se passe la carte (events.place_of), a cote de Plus tard.
    see_rect = (close[0] - 8 - 88, by + 18, 88, 26) if see else None
    return {"box": (bx, by, bw, bh), "options": options, "close": close, "see": see_rect}


def modal_hit(lay: dict, mx: int, my: int):
    """Ce que vise la souris dans la carte ouverte : "close", "see", un
    choix (son rang), "box" (le fond) ou None."""
    def inside(rect):
        return rect is not None and rect[0] <= mx <= rect[0] + rect[2] and rect[1] <= my <= rect[1] + rect[3]

    for key in ("close", "see"):
        if inside(lay.get(key)):
            return key
    for i, rect in lay.get("options", {}).items():
        if inside(rect):
            return i
    return "box" if inside(lay.get("box")) else None


def _event_key(state, inst) -> tuple:
    """Ce qui, change, refait la lecture d'une carte (_event_reading)."""
    tribe = state.tribes.get(state.viewer)
    return (
        inst.uid, state.step, state.tick_count, state.day, len(state.bands), len(state.sites),
        tuple((b.id, b.position, b.fu, b.fv, b.population, b.stock, len(b.path)) for b in state.bands.values() if b.tribe_id == state.viewer),
        (len(tribe.knowledge), tribe.learning, tribe.prestige) if tribe is not None else None,
    )


def event_reading_ready(r, state, inst) -> bool:
    """La lecture de cette carte est-elle faite et a jour (la fenetre
    l'ouvrira sans rien chercher) ? (Play._card_reading_frame la fait
    d'avance, en morceaux.)"""
    memo = getattr(r, "_event_reading", None)
    return memo is not None and memo[0] == _event_key(state, inst)


def _event_reading(r, state, inst) -> tuple[list, int]:
    """Les options d'une carte et le choix fait d'office, lus une fois tant
    que rien ne change (le lieu du soleil, events.warm_target, coute : 30 a
    300 ms) : le pas de la partie, ce que la bande et le peuple sont. Le
    joueur relance le temps par-dessus elle : la dalle garde la lecture
    qu'elle a (Renderer.card_held : Play._frame_body), tant que les memes choix
    se prennent (events.locks ; 2026-12-21 : elle nommait le choix 1, les
    vivres avaient fondu, et le jeu faisait le 2)."""
    key = _event_key(state, inst)
    memo = getattr(r, "_event_reading", None)
    held = memo is not None and getattr(r, "card_held", False) and memo[0][0] == inst.uid
    if memo is None or (memo[0] != key and not (held and memo[3] == events.locks(state, inst))):
        # Les choix et le choix d'office d'une meme lecture (les lieux promis
        # ne se cherchent qu'une fois : events.read_with).
        opts, marches, k = events.read_with({}, _read_card, state, inst)
        memo = r._event_reading = (key, opts, k, events.locks(state, inst), marches, state.tick_count)
    elif memo[0] != key and len(memo) > 5 and memo[5] != state.tick_count:
        # Tenue, la lecture garde ses pastilles ; LE CHOIX D'OFFICE, LUI, SUIT
        # LA SITUATION chaque semaine (2026-12-21 : il depend des vivres, que
        # events.locks ne voit pas), avec les marches de la lecture.
        k = events.default_index(state, inst, memo[1], memo[4])
        memo = r._event_reading = (*memo[:2], k, memo[3], memo[4], state.tick_count)
    return memo[1], memo[2]


def _read_card(state, inst) -> tuple:
    opts = events.options_for(state, inst)
    marches = events.office_marches(state, inst)
    return opts, marches, events.default_index(state, inst, opts, marches)


def office_said(r, state, inst) -> str:
    """Ce que cette carte ferait d'office maintenant (events.default_index) :
    « Rites de guérison » ; "" : le savoir couterait un chemin (une marche
    promise), ou il n'y a rien a choisir. Lu une fois tant que rien ne change."""
    key = _event_key(state, inst)
    memo = r.__dict__.get("_office_said")
    if memo is None or memo[0] != key:
        seen = getattr(r, "_event_reading", None)
        if seen is not None and seen[0] == key:
            opts, k = seen[1], seen[2]
        elif events.reading_heavy(state, inst):
            opts, k = [], 0
        else:
            opts = events.light_options(state, inst)
            k = events.default_index(state, inst, opts)
        memo = r.__dict__["_office_said"] = (key, opts[k]["label"] if k < len(opts) and not opts[k]["blocked"] else "")
    return memo[1]


def option_chips(opt) -> list:
    """Les pastilles d'un choix de carte : son pourquoi s'il est sans objet
    ou bloque (blocked_chips), sinon ses effets (chips)."""
    if opt.get("blocked"):
        return opt.get("blocked_chips") or [(opt["blocked"], "perte")]
    return opt.get("chips") or [(opt["summary"], "neutre")]


def event_chip_lines(opts, bw: int) -> list:
    """Les lignes de pastilles de chaque choix (1 ou 2 : la place d'une carte
    reste bornee ; au-dela, « +N... » et le reste dans la bulle)."""
    return [min(2, theme.effect_lines(option_chips(opt), bw - 56 - 60)) for opt in opts]


# Les lignes d'un detail de choix qui disent ce que les pastilles ne
# disent pas (events.details) : ce qui manque aujourd'hui, ce qui change les
# chances, les suites. (« Sans effet aujourd'hui (...) » : sa pastille le
# dit deja, « sans effet : ... ».)
CAVEATS = ("Moins que promis", "Cela pourrait", "    ")


def option_tip(opt, shown: bool = False) -> list:
    """LA BULLE D'UN CHOIX DIT CE QUE LA CARTE NE DIT PAS (2026-12-10,
    septieme tour : six a sept lignes de phrases au « Grand troupeau » ;
    2026-12-11, huitieme tour, le testeur A : encore 5 a 6 lignes, le nom et
    les pastilles recopies de la carte, la bulle cachait le choix suivant).
    shown : le nom et toutes les pastilles sont lisibles sur la carte (ni
    coupees ni « +N... ») ; alors la bulle n'a que ce qui manque
    aujourd'hui, ce qui change les chances, les suites ; rien a ajouter :
    pas de bulle ([]). Sinon, comme avant : le nom, les pastilles (une
    rangee par issue, sa chance en tete), puis ces lignes courtes."""
    rows = [] if shown else [(opt["label"], C.os, "petit_gras")]
    if opt.get("blocked") and not (shown and opt.get("blocked_chips")):
        rows.append((opt["blocked"], C.lin, "mini"))
    groups: list = []
    for chip in option_chips(opt) if not opt.get("blocked") and not shown else ():
        if chip[1] == "chance" or not groups:
            groups.append([])
        groups[-1].append(chip)
    for group in groups:
        # LA POINTE QUE LA CARTE DESSINE (theme._chip_marks : celle que porte
        # la donnee, events.Chip.arrow), jamais celle de son sens a la place
        # (2026-12-11, tour 8 : « ▼ 10 sem. » sur la carte, « ▲ » ici).
        rows.append((chip_row([(getattr(c, "icon", None), c[0], c[1] if c[1] in ("gain", "perte") else "neutre", theme._chip_marks(c, c[1])[1] or "") for c in group]), C.lin, "pastilles"))
    for line in opt.get("details") or ():
        if not line.startswith(CAVEATS):
            continue
        if line.startswith("Moins que promis") and "(" in line:
            # Le pourquoi seul : le nombre est dans la pastille (« → +3 »).
            line = "Moins que promis : " + line[line.index("(") + 1:].rstrip(".").rstrip(")").split(" : ")[0] + "."
        elif line.startswith("Cela pourrait"):
            line = "Des suites possibles."
        if any(row[0] == line.strip() for row in rows):
            continue  # deux effets bornes : le pourquoi une fois
        rows.append((line.strip(), C.cendre, "mini"))
    if len(rows) == 1 and not shown:
        rows += [(line, C.lin, "mini") for line in opt.get("details") or ()]
    if shown:
        # Les mots du lexique que la carte montre (« renommee du chef ») : leur
        # sens, d'un coup d'oeil (joue : la bulle de « Le chef tranche »
        # disparaissait avec ses pastilles, et le sens de « renommee » avec).
        said = " ".join([opt["label"]] + [str(c[0]) for c in option_chips(opt)])
        rows += [row for row in theme.with_terms([(said, C.lin, "mini")])[1:] if row not in rows]
    return rows


def option_shown(opt, rect) -> bool:
    """Le nom et les pastilles d'un choix tiennent sur sa carte (rect, la
    place que draw_event_modal leur donne) : rien de coupe, pas de « +N... »."""
    f = theme.font("texte_gras")
    rows = max(1, (rect[3] - 56) // OPTION_LINE + 1)
    return f.size(opt["label"])[0] <= rect[2] - 60 and theme.effect_lines(option_chips(opt), rect[2] - 60) <= rows


def draw_event_modal(r, state, ui) -> None:
    """La dalle d'un evenement : son illustration dans un grand medaillon,
    le recit en italique, les choix en larges cartes (detail au survol)."""
    uid = ui.get("event_open")
    inst = events.find(state, uid)
    if inst is None:
        return
    ev = events.EVENTS.get(inst.event_id)
    if ev is None:
        return
    w, h = r.screen.get_size()
    theme.veil(r.screen, 150)
    opts, k = _event_reading(r, state, inst)
    text = events.text_for(state, inst)
    bw = min(760, w - 80)
    f = theme.font("recit")
    lines = theme.wrap(f, text, bw - 170)
    # La bande dont parle la carte, nommee (events.who_line : il y en a
    # plusieurs, et le recit ne dit pas laquelle).
    named = events.who_line(state, inst)
    who = [named] if named else []
    band, where = events.place_of(state, inst)
    lay = event_modal_layout(w, h, len(opts), len(lines) + len(who), see=where is not None, lines=event_chip_lines(opts, bw))
    lay = fenetres.place(r, f"event:{uid}", lay, hit=lambda x, y: modal_hit(lay, x, y), bg=("box",), bar=fenetres.title_bar(EVENT_TITLE_Y))
    r.event_hits = {"modal": lay}
    bx, by, bw, bh = lay["box"]
    # OUVERTE SEULE SOUS UNE SOURIS IMMOBILE (ui["event_still"], Play.
    # event_still_click ; 2026-12-12, tour 8 ter) : rien ne s'allume sous
    # elle tant qu'elle n'a pas bouge, comme rien n'y prend le clic (ce qu'on
    # voit est ce qu'on clique).
    still = ui.get("event_still") is not None
    if still:
        # Ni la bulle d'un mot ou d'un texte coupe sous elle (theme.end_frame :
        # « Attachement : ce qui tient un clan... » s'ouvrait sur le choix 1,
        # la souris n'ayant pas bouge ; joue le 2026-12-12 en 1920x1080).
        theme.hold_tips(ui["event_still"])

    def _hover(rect) -> bool:
        return not still and _hover_at(rect)

    theme.panel(r.screen, lay["box"], "pierre")
    r.screen.blit(theme.medallion(event_icon(ev), 46, MOOD_STATE.get(ev.mood, "normal")), (bx + 22, by + 22))
    theme.title(r.screen, ev.title, bx + 134, by + EVENT_TITLE_Y, "h1")
    mx, my = fenetres.pointer()
    theme.button(r.screen, lay["close"], "Plus tard", "second", True, _hover(lay["close"]))
    see_tip = None
    if lay["see"] is not None:
        theme.button(r.screen, lay["see"], "Voir", "second", True, _hover(lay["see"]), "voir")
        if _hover(lay["see"]):
            # Son nom a elle (pas `who`, les lignes de la bande : 2026-12-11,
            # joue, la souris sur « Voir » ecrivait le nom lettre par lettre,
            # une par ligne, jusque sous la carte).
            seen = events.names(state, inst)["band"] if band is not None else "le lieu"
            see_tip = [
                (f"Voir où : la caméra va sur {seen}.", C.os, "petit_gras"),
                ("La carte attend à gauche ; E ou un clic la rouvre." + (" Le temps reste arrêté." if state.clock.paused else ""), C.lin),
            ]
    yy = by + 66
    for line in lines:
        r.screen.blit(f.render(line, True, C.os), (bx + 134, yy))
        yy += 22
    for line in who:
        # Le jeton de la bande (sa couleur, la couronne du chef), son nom et
        # son nombre : une ligne (2026-12-09, sixieme tour).
        _who_row(r, state, band, line, bx + 134, yy)
        yy += 22
    yy += 8
    left = max(0, inst.deadline - shown_tick(state))
    # Lequel (events.default_index), pas "le choix par defaut" (2026-12-03,
    # le testeur : il ne savait pas ce qui serait fait). Les mots de la bulle
    # de l'alerte ; elle tient sur sa ligne (2026-12-21, joue : « ... sera
    # fait d'offi... »).
    said = f"le choix {k + 1} ({opts[k]['label']})" if k < len(opts) else "un choix"
    lay["deadline"] = f"D'office {deadline_text(left)} : {said}."
    theme.text(r.screen, lay["deadline"], "mini", C.ocre_jaune if left <= 0 else C.cendre, (bx + 134, yy), bw - 160)
    # LA LIGNE DU DELAI SE LIT (2026-12-12, tour 8 ter, le testeur B : la
    # bulle du choix « Grand troupeau » couvrait « Sans réponse dans 16
    # semaines… ») : une bulle d'un choix ne s'y pose pas s'il y a une place.
    mini = theme.font("mini")
    lay["deadline_rect"] = (bx + 134, yy, min(bw - 160, mini.size(lay["deadline"])[0]), mini.get_linesize())
    tips = []
    for i, opt in enumerate(opts):
        rect = lay["options"][i]
        on = not opt["blocked"]
        hover = on and _hover(rect)
        if hover:
            theme.glow(r.screen, rect, C.braise, 0.6)
        theme.panel(r.screen, rect, "carte_survol" if hover else ("carte" if on else "creux"))
        theme.text(r.screen, f"{i + 1}.", "h2", C.ocre if on else C.cendre, (rect[0] + 14, rect[1] + 12))
        theme.text(r.screen, opt["label"], "texte_gras", C.os if on else C.cendre, (rect[0] + 46, rect[1] + 7), rect[2] - 60)
        # Les effets en pastilles (2026-11-19) : un gain en vert, une perte
        # en rouge, chacun sa pointe ; les chances groupees avec leur effet ;
        # bloque ou sans objet, son pourquoi en pastilles (2026-12-10) ; deux
        # lignes s'il le faut (event_chip_lines) ; le detail au survol.
        theme.effect_row(r.screen, option_chips(opt), rect[0] + 46, rect[1] + 30, rect[2] - 60, rows=max(1, (rect[3] - 56) // OPTION_LINE + 1))
        if _hover(rect) and (opt["details"] or opt["blocked"]):
            # Collee a la souris (2026-12-10, septieme tour, la regle des
            # bulles : elle s'ouvrait a droite de la fenetre, a 340 pixels de
            # la souris), du cote ou elle tient (theme.place_near) ; ce que
            # la carte ne dit pas (option_tip, huitieme tour), et pas sur les
            # autres choix s'il y a mieux (shun).
            rows = option_tip(opt, option_shown(opt, rect))
            if rows:
                # JAMAIS SUR SON PROPRE CHOIX (2026-12-11, tour 8 bis, le
                # testeur A : la bulle du choix 1 s'ouvrait sur sa seconde
                # ligne de pastilles et cachait « 1 à 2 morts ») : les choix
                # sont des places qu'elle ne couvre pas s'il y en a une libre.
                tips.append((rows, [lay["options"][j] for j in range(len(opts))] + [lay["deadline_rect"]]))
    aim = next((opt.get("aim") for i, opt in enumerate(opts) if opt.get("aim") and not opt["blocked"] and _hover(lay["options"][i])), None)
    if aim is not None:
        _mark_aim(r, state, aim, lay["box"])
    for rows, others in tips:
        mx, my = fenetres.pointer()
        theme.tooltip(r.screen, rows, mx, my, 380, near=(mx, my), hard=others, terms=True)
    if see_tip is not None:
        theme.tooltip(r.screen, see_tip, lay["see"][0], lay["see"][1] + lay["see"][3] + 6, 340, avoid=lay["see"])


# --- Armee ------------------------------------------------------------------------------
# L'onglet apparait avec le premier village : on y leve une compagnie par
# village (type, taille) et l'on suit toutes ses troupes.


def commerce_ready(state) -> bool:
    """L'onglet Commerce vient avec le premier village."""
    return bool(sites.of_tribe(state, state.viewer, "village"))




def commerce_alert(state) -> bool:
    """L'onglet s'allume quand une route du joueur, ouverte par lui, ne porte
    plus rien."""
    return any(r.by == state.viewer and r.idle >= 2 for r in goods.routes_of(state, state.viewer))


def wars_ready(state) -> bool:
    """L'onglet des guerres : avec la diplomatie (on declare la guerre), ou
    des qu'on est en guerre."""
    return guerre.diplomatic(state, state.viewer) or bool(guerre.wars_of(state, state.viewer))


def army_ready(state) -> bool:
    tribe = state.tribes.get(state.viewer)
    if tribe is None:
        return False
    if sites.of_tribe(state, state.viewer, "village"):
        return True
    return any(b.tribe_id == state.viewer and b.kind == "armee" for b in state.bands.values())


def _draw_crown(surf: pygame.Surface, cx: int, cy: int) -> None:
    gold = (236, 196, 80)
    pts = [(cx - 6, cy + 3), (cx - 6, cy - 3), (cx - 3, cy), (cx, cy - 5), (cx + 3, cy), (cx + 6, cy - 3), (cx + 6, cy + 3)]
    pygame.draw.polygon(surf, gold, pts)
    pygame.draw.polygon(surf, (90, 64, 20), pts, 1)


def _who_row(r, state, band, label: str, x: int, y: int) -> None:
    """La bande dont parle une carte, sur une ligne : son jeton (la couleur de
    son peuple, la couronne de la bande du chef), puis « Bande du chef Ilta
    · 47 » (events.who_line), l'icone des gens devant le nombre."""
    f = theme.font("petit_gras")
    cy = y + 11
    if band is not None:
        color = r._people_color(state, band.tribe_id)
        pygame.draw.circle(r.screen, (0, 0, 0), (x + 7, cy + 1), 7)
        pygame.draw.circle(r.screen, color, (x + 7, cy), 6)
        pygame.draw.circle(r.screen, C.nuit, (x + 7, cy), 7, 1)
        if chiefs.is_chief_band(state, band):
            pygame.draw.polygon(r.screen, C.ocre_jaune, [(x + 2, cy - 9), (x + 4, cy - 13), (x + 7, cy - 10), (x + 10, cy - 13), (x + 12, cy - 9)])
        x += 20
    name, _sep, count = label.rpartition(" · ")
    name = name or label
    r.screen.blit(f.render(name, True, C.ocre_jaune), (x, y + 1))
    x += f.size(name)[0] + 10
    if count:
        r.screen.blit(theme.icon("gens", 15, C.lin), (x, cy - 8))
        r.screen.blit(f.render(count, True, C.os), (x + 18, y + 1))


def _mark_aim(r, state, aim: dict, box) -> None:
    """LE LIEU PROMIS, SUR LA CARTE (2026-12-09, sixieme tour, le joueur :
    montrer plutot que dire) : au survol d'une option qui fait marcher une
    bande (events.march_aim), un trait de points de la bande au lieu et un
    anneau qui respire sur le lieu, avec ses semaines de marche, par-dessus
    le voile ; le lieu sous la dalle ou hors de vue : une pointe au bord de la
    dalle, vers lui."""
    r.aim_tag = r.aim_arrow = None
    view = getattr(r, "globe_view", None)
    if view is None:
        return
    yaw, pitch, roll, gcx, gcy, focal, dist = view
    s = r.screen
    sw, sh = s.get_size()
    to = hex_to_globe_screen(aim["hex"], state.world, yaw, pitch, roll, gcx, gcy, focal, dist)
    band = state.bands.get(aim.get("band"))
    start = hex_to_globe_screen(band.position, state.world, yaw, pitch, roll, gcx, gcy, focal, dist) if band is not None else None
    bx, by, bw, bh = box
    beat = theme.pulse(pygame.time.get_ticks() / 1000.0, 1.6)
    label = f"{aim['walk']} sem."
    f = theme.font("petit_gras")

    # CE QUI CACHE LE LIEU (2026-12-11, tour 8 bis, le testeur B : le but du
    # choix 2 dessine SUR la fiche de la bande) : la dalle de la carte, et
    # aussi la fiche de la bande, la fiche du tutoriel, les nouvelles ; sous
    # l'une d'elles, la pointe se pose a son bord.
    covers = [tuple(box)]
    for extra in ((getattr(r, "band_hits", None) or {}).get("box"), (getattr(r, "tuto_hits", None) or {}).get("box")):
        if extra and len(extra) == 4 and extra[2] > 0:
            covers.append(tuple(extra))
    covers += [tuple(t[0]) for t in (getattr(r, "toast_rects", None) or ()) if t and t[0]]

    def under(p):
        return next((c for c in covers if c[0] - 6 <= p[0] <= c[0] + c[2] + 6 and c[1] - 6 <= p[1] <= c[1] + c[3] + 6), None)

    def inside(p):
        return under(p) is not None

    seen = to is not None and 0 <= to[0] <= sw and HUD_HEIGHT <= to[1] <= sh and not inside(to)
    if seen:
        if start is not None:
            # Les points du chemin, sauf sous la dalle (on la lit encore).
            n = max(1, int(((to[0] - start[0]) ** 2 + (to[1] - start[1]) ** 2) ** 0.5 // 8))
            for k in range(n + 1):
                p = (start[0] + (to[0] - start[0]) * k / n, start[1] + (to[1] - start[1]) * k / n)
                if not inside(p) and HUD_HEIGHT <= p[1] <= sh:
                    pygame.draw.circle(s, C.nuit, (int(p[0]), int(p[1])), 3)
                    pygame.draw.circle(s, C.os, (int(p[0]), int(p[1])), 2)
        x, y = int(to[0]), int(to[1])
        pygame.draw.circle(s, C.nuit, (x, y), 9)
        pygame.draw.circle(s, C.braise, (x, y), 8 + int(3 * beat), 2)
        # Pres du bord haut (le testeur A : « 7 sem. » colle a la barre) :
        # les semaines sous l'anneau.
        r._outlined_text(f, label, C.os, x, y - 20 if y - 30 > HUD_HEIGHT else y + 22)
        return
    # Hors de vue (sous la dalle, hors de l'ecran) : la pointe au bord de la
    # dalle, du cote du lieu ; derriere la planete : rien (le cap le dit).
    goal = to
    if goal is None:
        return
    cx, cy = bx + bw / 2, by + bh / 2
    if inside(goal):
        bx, by, bw, bh = under(goal)
        # SOUS LA DALLE (2026-12-11, huitieme tour, le testeur A : la pointe
        # collee au bord haut, vers le haut, « a peine visible ») : elle se
        # pose au bord le plus proche du lieu, en face de lui, et le montre
        # en entrant sous la dalle ; « sous la fiche » le dit.
        gaps = {(0, 1): goal[1] - by, (0, -1): by + bh - goal[1], (1, 0): goal[0] - bx, (-1, 0): bx + bw - goal[0]}
        # Un bord qui donne hors de l'ecran (la fiche de la bande touche le
        # bas et la gauche) ne se prend pas.
        room = {(0, 1): by - 24 >= HUD_HEIGHT + 14, (0, -1): by + bh + 24 <= sh - 14, (1, 0): bx - 24 >= 14, (-1, 0): bx + bw + 24 <= sw - 14}
        gaps = {k: v for k, v in gaps.items() if room[k]} or gaps
        ux, uy = min(gaps, key=gaps.get)
        px = goal[0] if ux == 0 else (bx - 24 if ux > 0 else bx + bw + 24)
        py = goal[1] if uy == 0 else (by - 24 if uy > 0 else by + bh + 24)
        label = f"{label} · sous la fiche"
    else:
        dx, dy = goal[0] - cx, goal[1] - cy
        n = max(1e-6, (dx * dx + dy * dy) ** 0.5)
        ux, uy = dx / n, dy / n
        t = min((bw / 2 + 14) / max(1e-6, abs(ux)), (bh / 2 + 14) / max(1e-6, abs(uy)))
        px, py = cx + ux * t, cy + uy * t
    px, py = max(14, min(sw - 14, px)), max(HUD_HEIGHT + 14, min(sh - 14, py))
    # Une fleche fine (sa hampe, sa pointe) : un triangle presque equilateral
    # ne disait pas de quel cote il pointait (joue : vers le nord-ouest, il
    # semblait montrer l'est).
    side = (-uy * 5, ux * 5)
    tip = (px + ux * 10, py + uy * 10)
    pygame.draw.line(s, C.nuit, (px - ux * 16, py - uy * 16), (px - ux * 2, py - uy * 2), 5)
    pygame.draw.line(s, C.braise, (px - ux * 15, py - uy * 15), (px - ux * 2, py - uy * 2), 3)
    head = [tip, (px - ux * 4 + side[0], py - uy * 4 + side[1]), (px - ux * 4 - side[0], py - uy * 4 - side[1])]
    pygame.draw.polygon(s, C.nuit, head, 2)
    pygame.draw.polygon(s, C.braise, head)
    # Les semaines au-dela de la pointe, loin de la dalle (derriere elle, elles
    # mordaient son cadre) ; sur un fond sombre (le testeur A : sur la carte
    # claire, a peine visible), qui ne couvre jamais la fleche. Sous la
    # dalle : de l'autre cote de la hampe.
    lw, lh = f.size(label)[0] + 12, f.get_height() + 6
    ends = (tip, head[1], head[2], (px - ux * 16, py - uy * 16))
    x0, y0 = min(p[0] for p in ends) - 3, min(p[1] for p in ends) - 3
    arrow = pygame.Rect(int(x0), int(y0), int(max(p[0] for p in ends) + 3 - x0), int(max(p[1] for p in ends) + 3 - y0))

    def tag_at(d, wx, wy):
        x = max(8, min(sw - lw - 8, px + wx * d - lw / 2))
        y = max(HUD_HEIGHT + 4, min(sh - lh - 4, py + wy * d - lh / 2))
        return pygame.Rect(int(x), int(y), lw, lh)

    way = (-ux, -uy) if inside(goal) else (ux, uy)
    tag = next((t for d in range(12, 200, 2) if not (t := tag_at(d, *way)).colliderect(arrow)), None)
    if tag is None:  # au bord de l'ecran : a cote de la fleche
        tag = next((t for d in range(12, 200, 2) if not (t := tag_at(d, -uy, ux)).colliderect(arrow)), tag_at(30, *way))
    pygame.draw.rect(s, C.nuit, tag, border_radius=5)
    pygame.draw.rect(s, C.braise, tag, 1, border_radius=5)
    r._outlined_text(f, label, C.os, tag.centerx, tag.centery)
    r.aim_tag, r.aim_arrow = tuple(tag), tuple(arrow)
