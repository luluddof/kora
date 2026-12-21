"""L'ONGLET DECISIONS, un grand ecran (touche D ; la maquette A, "le
registre", qu'il a choisie le 2026-11-10) ; decisions.py en donne le
contenu.
  - en haut, les filtres : toutes, possibles, il manque, en repos ;
  - a gauche, LA LISTE par familles (les vivres, le peuple et ses chefs, le
    sacre, les voisins, les grands desseins) : chaque decision, son icone,
    ce qui manque, son etat (Possible, Il manque 2, En repos : 3 ans) ;
  - a droite, LA FICHE de la decision choisie : son texte, CE QU'IL FAUT
    (coche ou croix, avec les chiffres du peuple), la CIBLE (un village, une
    route, un peuple : les fleches pour changer), CE QUE CA COUTE, CE QUE CA
    FAIT, le bouton Decider.
La mise en page est faite au dessin (r.decisions_hits) ; decisions_hit la
lit. Le contenu (_rows) se garde sur la partie et se refait chaque semaine
de jeu, quelques decisions par image (ROWS_BUDGET : 20 ms d'un bloc a l'an
48, a chaque semaine, a la vitesse 5, 2026-12-02) ; tout de suite quand la
cible change ou qu'un ordre s'applique (Play.issue l'oublie : forget_rows).
Tout changement passe par commands.py ("decide").
"""

from __future__ import annotations

import re

import time

import pygame

from src.kora import decisions, fenetres, places, sites, theme
from src.kora.gamestate import shown_tick
from src.kora.layout import HUD_HEIGHT
from src.kora.log import season_fr
from src.kora.render_tech import GOLD, INK, NOTE, SOFT
from src.kora.render_village import _fonts, _frame, _hover, _section, _tip
from src.kora.theme import C

LIST_W = 470
FILTERS = (("toutes", "Toutes"), ("possible", "Possibles"), ("manque", "Il manque"), ("repos", "En repos"))
COLORS = {"possible": C.bon, "manque": C.cendre, "repos": C.ocre}


def decisions_hit(lay: dict, mx: int, my: int):
    if not lay:
        return None
    if _hover(lay["close"], mx, my):
        return "dclose"
    for key, rect in lay.get("buttons", {}).items():
        if _hover(rect, mx, my):
            return key
    if _hover(lay["box"], mx, my):
        return "panel"
    return None


def _box(width: int, height: int) -> tuple:
    bx = 12
    by = HUD_HEIGHT + 6
    return (bx, by, max(760, width - 66 - 24), max(480, height - HUD_HEIGHT - 14))


def target_of(state, ui, did: str):
    """La cible choisie pour cette decision (ui["dec_target"]), ou la
    premiere possible."""
    want = (ui.get("dec_target") or {}).get(did)
    return decisions.pick_target(state, state.viewer, did, want)


def cycle_target(state, ui, did: str, step: int) -> None:
    """Les fleches de la cible : la suivante, la precedente."""
    options = decisions.targets_of(state, state.viewer, did)
    if not options:
        return
    now = target_of(state, ui, did)
    i = options.index(now) if now in options else 0
    ui.setdefault("dec_target", {})[did] = options[(i + step) % len(options)]


# Le calcul des fiches permis par image, quand une semaine les a vieillies
# (les fiches d'avant restent a l'ecran le temps de les refaire).
ROWS_BUDGET = 0.003


def _row(state, ui, me: int, did: str) -> dict:
    """La fiche d'une decision : etat, conditions, cout, effets, cible."""
    d = decisions.DECISIONS[did]
    target = target_of(state, ui, did)
    status, label = decisions.status(state, me, did, target)
    targets = decisions.targets_of(state, me, did) if d.targets is not None else []
    return {
        "status": status,
        "label": label,
        "needs": decisions.needs(state, me, did, target),
        "cost": d.cost(state, me, target),
        "effects": d.effects(state, me, target),
        "target": target,
        "targets": len(targets),
        "index": targets.index(target) + 1 if target in targets else 0,
        "target_name": d.target_name(state, me, target) if d.target_name is not None and target is not None else "",
    }


def forget_rows(state, did: str | None = None) -> None:
    """Un ordre vient de s'appliquer (Play.issue) : les fiches se refont,
    celle de la decision prise (did) tout de suite (prise en pause, elle
    passe "En repos" a l'image suivante, son bouton s'eteint), les autres
    dans les images qui suivent (ROWS_BUDGET)."""
    box = state.__dict__.get("_decisions_rows")
    if box is None:
        return
    box["todo"] = list(decisions.DECISIONS)
    if did is not None:
        box["rows"].pop(did, None)


def _rows(r, state, ui) -> dict:
    """did -> la fiche (_row). Elles se gardent SUR LA PARTIE (une memoire
    partagee se range sur son objet) ; la semaine suivante, elles se refont
    quelques-unes par image (ROWS_BUDGET) ; une fiche qui manque (le peuple
    vu qui change, une cible changee) se fait tout de suite."""
    me = state.viewer
    chosen = dict(ui.get("dec_target") or {})
    box = state.__dict__.get("_decisions_rows")
    if box is None or box["me"] != me:
        box = {"me": me, "chosen": chosen, "week": shown_tick(state), "rows": {}, "todo": list(decisions.DECISIONS)}
        state.__dict__["_decisions_rows"] = box
    if box["chosen"] != chosen:
        # Une cible changee (les fleches) : sa fiche, tout de suite.
        for did in set(box["chosen"]) | set(chosen):
            if box["chosen"].get(did) != chosen.get(did):
                box["rows"].pop(did, None)
        box["chosen"] = chosen
    # La semaine FINIE (shown_tick) : refaites au milieu d'un pas, les fiches
    # gardaient une moitie de semaine jusqu'a la suivante (2026-12-21).
    if box["week"] != shown_tick(state):
        box["week"] = shown_tick(state)
        box["todo"] = list(decisions.DECISIONS)
    rows, todo = box["rows"], box["todo"]
    start = time.perf_counter()
    for did in decisions.DECISIONS:
        if did not in rows:
            rows[did] = _row(state, ui, me, did)
            if did in todo:
                todo.remove(did)
    while todo and time.perf_counter() - start < ROWS_BUDGET:
        did = todo.pop(0)
        rows[did] = _row(state, ui, me, did)
    return rows


def decisions_ready(r, state, ui) -> bool:
    """L'onglet vient avec le premier village, ou une decision possible ou
    deja prise (en repos) ; ouvert, il reste (2026-12-02 : le bouton
    disparaissait sous l'ecran ouvert quand plus rien n'etait possible).
    VENU, IL RESTE (2026-12-04, le testeur : apres une famine a 0 vivre,
    plus rien n'etait possible, le cout etant une condition, et le bouton
    disparaissait au moment ou l'on cherchait la grande chasse) : l'ecran
    dit alors ce qui manque. Le souvenir se garde sur la partie (une memoire
    d'affichage, hors de la sauvegarde)."""
    if ui.get("decisions_open") or sites.of_tribe(state, state.viewer, "village"):
        return True
    seen = state.__dict__.setdefault("_decisions_tab_seen", set())
    if state.viewer in seen:
        return True
    if any(row["status"] in ("possible", "repos") for row in _rows(r, state, ui).values()):
        seen.add(state.viewer)
        return True
    return False


def decisions_alert(r, state, ui) -> bool:
    """L'onglet respire : la soudure est la (rationner, acheter, piller...)."""
    rows = _rows(r, state, ui)
    return rows["rationner"]["status"] == "possible"


def possible_count(r, state, ui) -> int:
    return sum(1 for row in _rows(r, state, ui).values() if row["status"] == "possible")


def _pill(surf, x, y, text, color, right=False) -> int:
    """Une pastille d'etat (pierre taillee), alignee a droite si right."""
    f = theme.font("mini_gras")
    w = f.size(text)[0] + 14
    h = f.get_height() + 4
    if right:
        x -= w
    poly = theme.chamfer((x, y, w, h), 3)
    pygame.draw.polygon(surf, theme._mix(C.charbon, color, 0.22), poly)
    pygame.draw.polygon(surf, color, poly, 1)
    surf.blit(f.render(text, True, theme._mix(color, C.os, 0.35)), (x + 7, y + 2))
    return w


def _mark(surf, x, y, ok: bool) -> None:
    """Une coche verte, ou une croix rouge (les glyphes ne s'affichent pas)."""
    if ok:
        pygame.draw.lines(surf, C.bon, False, [(x - 5, y), (x - 1, y + 4), (x + 6, y - 4)], 2)
    else:
        pygame.draw.line(surf, C.mauvais, (x - 4, y - 4), (x + 4, y + 4), 2)
        pygame.draw.line(surf, C.mauvais, (x + 4, y - 4), (x - 4, y + 4), 2)


def _shown(rows: dict, flt: str, keep: str | None = None) -> list:
    """Les decisions du filtre ; celle qu'on vient de prendre (keep) reste
    la, choisie, meme si elle sort du filtre : sinon la suivante se
    choisissait seule, son bouton Decider sous la souris, et un double-clic
    prenait deux decisions (2026-12-03, le testeur)."""
    return [did for did in decisions.DECISIONS if flt == "toutes" or rows[did]["status"] == flt or did == keep]


def draw_decisions(r, state, ui) -> None:
    me = state.viewer
    tribe = state.tribes.get(me)
    if tribe is None:
        r.decisions_hits = {}
        return
    screen = r.screen
    w, h = screen.get_size()
    box = fenetres.place(r, "screen:decisions", {"box": _box(w, h)}, hit=lambda x, y: decisions_hit(r.decisions_hits, x, y))["box"]
    bx, by, bw, bh = box
    close = (bx + bw - 24 - 136, by + 16, 136, 28)
    lay = {"box": box, "close": close, "buttons": {}}
    r.decisions_hits = lay
    mx, my = fenetres.pointer()
    title_font, _head = _fonts(r)
    _frame(r, box)
    rows = _rows(r, state, ui)
    pygame.draw.rect(screen, C.ocre_jaune, (bx + 22, by + 18, 6, 34), border_radius=2)
    screen.blit(title_font.render("Décisions", True, GOLD), (bx + 36, by + 12))
    homes = sites.of_tribe(state, me, "village")
    where = f" · {places.name(homes[0])}" if homes else ""
    # L'annee et la saison de la BARRE (2026-12-08, quatrieme tour : "an 6,
    # hiver", celle du calendrier, quand la barre et la fiche disaient
    # "Automne" ; la saison montree est celle du lieu : Renderer.hud_season).
    shown = (getattr(r, "hud_hits", None) or {}).get("date_shown")
    year, season = (shown[0], shown[2]) if shown else (state.clock.year, r.hud_season(state)[0])
    sub = f"{tribe.name}{where} · an {year}, {season_fr(season).lower()} · prestige {tribe.prestige}  ·  [D]"
    theme.text(screen, sub, "mini", NOTE, (bx + 38, by + 42))
    theme.button(screen, close, "Fermer [Échap]", "second", True, _hover(close, mx, my))
    tips: list = []
    # --- les filtres -------------------------------------------------------------------
    flt = ui.get("dec_filter", "toutes")
    counts = {k: sum(1 for row in rows.values() if row["status"] == k) for k in ("possible", "manque", "repos")}
    fx = bx + 260
    for key, label in FILTERS:
        text = f"{label} ({len(rows) if key == 'toutes' else counts[key]})"
        fw = theme.font("mini_gras").size(text)[0] + 26
        rect = (fx, by + 18, fw, 28)
        if fx + fw > close[0] - 12:
            break
        lay["buttons"][f"dfilt:{key}"] = rect
        theme.button(screen, rect, text, "principal" if key == flt else "second", True, _hover(rect, mx, my), role="mini_gras")
        fx += fw + 8
    # --- a gauche : la liste par familles ------------------------------------------------
    shown = _shown(rows, flt, ui.get("dec_keep"))
    pick = ui.get("dec_pick")
    if pick not in shown:
        pick = next((d for d in shown if rows[d]["status"] == "possible"), shown[0] if shown else None)
        ui["dec_pick"] = pick
    lx, ly = bx + 22, by + 78
    lh = by + bh - 16 - ly
    theme.panel(screen, (lx, ly, LIST_W, lh), "infobulle")
    families = [f for f in decisions.FAMILIES if any(decisions.DECISIONS[d].family == f for d in shown)]
    # Les rangees se serrent si la fenetre est basse.
    row_h = max(30, min(48, (lh - 16 - 24 * len(families)) // max(1, len(shown))))
    sub_line = row_h >= 40
    y = ly + 10
    if not shown:
        theme.text(screen, "Aucune décision ici.", "petit", NOTE, (lx + 16, y + 4))
    for fam in families:
        theme.section(screen, fam, lx + 16, y, LIST_W - 32)
        y += 24
        for did in shown:
            d = decisions.DECISIONS[did]
            if d.family != fam:
                continue
            row = rows[did]
            rect = (lx + 8, y, LIST_W - 16, row_h - 4)
            lay["buttons"][f"dpick:{did}"] = rect
            if did == pick:
                theme.panel(screen, rect, "carte_choisie")
            elif _hover(rect, mx, my):
                theme.panel(screen, rect, "carte_survol")
            on = row["status"] == "possible"
            rad = 15 if sub_line else 11
            screen.blit(theme.medallion(d.icon, rad, "actif" if on else "eteint"), (lx + 16, y + (row_h - 4) // 2 - rad - 2))
            pill_w = theme.font("mini_gras").size(row["label"])[0] + 14
            name_w = LIST_W - 74 - pill_w - 20
            theme.text(screen, d.name, "petit_gras", C.os if on else C.lin, (lx + 58, y + (4 if sub_line else (row_h - 26) // 2)), name_w)
            line = ""
            if sub_line:
                # Les conditions qui manquent, separees par un point median
                # (elles ont leurs propres virgules : "Du gibier dans 3
                # lieux au moins, a moins de 6 lieues").
                missing = [c for c, ok in row["needs"] if not ok]
                line = needs_line(theme.font("mini"), missing, LIST_W - 90) if missing else (row["target_name"] or (row["effects"][0] if row["effects"] else ""))
                theme.text(screen, line, "mini", C.cendre, (lx + 58, y + 24), LIST_W - 90)
            _pill(screen, lx + LIST_W - 20, y + (4 if sub_line else (row_h - 24) // 2), row["label"], COLORS[row["status"]], right=True)
            # Ce que la rangee a dessine (les tests lisent l'ecran, pas l'etat).
            lay.setdefault("list", {})[did] = (row["label"], line)
            y += row_h
    # --- a droite : la fiche ---------------------------------------------------------------
    dx = lx + LIST_W + 18
    dw = bx + bw - 22 - dx
    if pick is not None:
        _detail(r, state, ui, pick, rows[pick], (dx, ly, dw, lh), lay, mx, my, tips)
    for tip in tips:
        _tip(r, *tip)


def needs_line(font, missing: list, room: int) -> str:
    """CE QUI MANQUE, SUR UNE LIGNE QUI SE LIT (2026-12-11, tour 8 bis, les
    deux testeurs : « Un village à prendre à moins de 15 l… », « Prestige 80
    a… ») : les conditions sans leurs parentheses, autant qu'il en tient,
    puis « et 2 autres » ; une condition trop longue seule perd ses
    dernieres precisions (theme.fit_clauses). Le detail est dans la fiche
    de droite (Ce qu'il faut)."""
    parts = [re.sub(r" \([^)]*\)", "", c).strip() for c in missing]

    def more(n: int) -> str:
        return f" · et {n} autre{'s' if n > 1 else ''}" if n else ""

    shown: list = []
    for k, part in enumerate(parts):
        if font.size(" · ".join(shown + [part]) + more(len(parts) - k - 1))[0] <= room:
            shown.append(part)
            continue
        if not shown:
            tail = more(len(parts) - 1)
            return theme.fit_clauses(font, part, room - font.size(tail)[0]).rstrip(".") + tail
        return " · ".join(shown) + more(len(parts) - len(shown))
    return " · ".join(shown)


def _rest(screen, items, x, y, width, lay, key) -> None:
    """Les lignes qui n'ont pas la place : « … et N autres : survolez », et la
    souris dessus les donne toutes (theme.cut_at). Jamais perdues en silence."""
    full = [("✓ " if ok else "✗ ") + t if key == "needs_more" else t for t, ok in items]
    rect = theme.rest(screen, full, x, y + 2, width)
    lay[key] = {"rest": [t for t, _ok in items], "rect": rect}


def _detail(r, state, ui, did, row, rect, lay, mx, my, tips) -> None:
    screen = r.screen
    d = decisions.DECISIONS[did]
    x, y, w, h = rect
    theme.panel(screen, rect, "carte")
    on = row["status"] == "possible"
    screen.blit(theme.medallion(d.icon, 26, "actif" if on else "normal"), (x + 18, y + 16))
    shown = theme.fit(theme.font("h2"), d.name, w - 110)
    theme.title(screen, shown, x + 84, y + 18, "h2")
    if shown != d.name:
        theme.cut_at(screen, (x + 84, y + 18, w - 110, theme.font("h2").get_height()), d.name)
    _pill(screen, x + 86, y + 54, row["label"], COLORS[row["status"]])
    yy = y + 88
    bottom = y + h - 64
    # CHAQUE TEXTE SE LIT EN ENTIER, OU UNE BULLE LE DONNE (2026-12-04) : plus
    # de lignes perdues en silence ([:2], [:3], un break) ; ce qui ne tient
    # pas finit par "…" et la souris dessus le dit (theme.lines, theme.cut_at).
    room = max(1, (bottom - 160 - yy) // 22)
    yy += 22 * len(theme.lines(screen, d.text, "petit", C.lin, (x + 22, yy), w - 44, max(2, room), 22))
    yy += 12
    theme.section(screen, "CE QU'IL FAUT", x + 22, yy, w - 44)
    yy += 24
    drawn = lay.setdefault("drawn", [])
    for k, (cond, ok) in enumerate(row["needs"]):
        if yy > bottom - 60:
            _rest(screen, row["needs"][k:], x + 48, yy, w - 70, lay, "needs_more")
            yy += 22
            break
        _mark(screen, x + 32, yy + 9, ok)
        for line in theme.lines(screen, cond, "petit", C.lin if ok else C.cendre, (x + 48, yy), w - 70, 2, 22):
            drawn.append((line, ok))
            yy += 22
        yy += 4
    # La cible : un village, une route, un peuple.
    if d.targets is not None:
        yy += 8
        theme.section(screen, "LA CIBLE", x + 22, yy, w - 44)
        yy += 24
        if row["targets"]:
            prev = (x + 22, yy, 30, 26)
            nxt = (x + w - 52, yy, 30, 26)
            lay["buttons"][f"dtarget:{did}:-1"] = prev
            lay["buttons"][f"dtarget:{did}:1"] = nxt
            theme.button(screen, prev, "‹", "second", row["targets"] > 1, _hover(prev, mx, my), role="bouton_petit")
            theme.button(screen, nxt, "›", "second", row["targets"] > 1, _hover(nxt, mx, my), role="bouton_petit")
            label = f"{row['target_name']}  ({row['index']}/{row['targets']})"
            theme.text(screen, label, "petit_gras", INK, (x + 62, yy + 3), w - 124)
            if _hover(prev, mx, my) or _hover(nxt, mx, my):
                tips.append(([("Changer de cible", SOFT)], mx, my, nxt))
        else:
            theme.text(screen, "Aucune cible possible pour l'instant.", "petit", C.cendre, (x + 22, yy + 3))
        yy += 36
    yy += 6
    theme.section(screen, "CE QUE ÇA COÛTE", x + 22, yy, w - 44)
    yy += 22
    # Ce que ca coute : une pointe rouge (2026-11-19 : le meme sens que les
    # pastilles des evenements ; "rien" reste neutre).
    free = not row["cost"] or row["cost"].lower().startswith(("rien", "aucun", "gratuit"))
    if not free:
        theme._arrow(screen, x + 24, yy + 7, False, C.mauvais)
    lay["cost_drawn"] = theme.lines(screen, row["cost"], "petit", C.lin, (x + 36, yy), w - 56, 3, 22)
    yy += 22 * len(lay["cost_drawn"])
    yy += 12
    theme.section(screen, "CE QUE ÇA FAIT", x + 22, yy, w - 44)
    yy += 24
    for k, e in enumerate(row["effects"]):
        if yy > bottom - 24:
            _rest(screen, [(t, True) for t in row["effects"][k:]], x + 36, yy - 2, w - 58, lay, "effects_more")
            break
        # Un gain : pointe verte ; une perte ("Relation -10...") ou un
        # risque (decisions.RISK) : pointe rouge.
        tone = "perte" if e.startswith(decisions.RISK) else theme.tone_of(e, "gain")
        lay.setdefault("effects_drawn", []).append((e, tone))
        theme._arrow(screen, x + 24, yy + 7, tone == "gain", theme.TONES[tone])
        # Deux lignes s'il y a la place (une phrase longue se lit sans
        # survol) ; sinon coupee, et la souris dessus la dit.
        room = 2 if yy + 22 * 2 <= bottom - 24 else 1
        yy += 22 * len(theme.lines(screen, e, "petit", C.os if tone == "gain" else C.lin, (x + 36, yy), w - 58, room, 22)) + 2
    if d.repose_years and yy < bottom - 20:
        yy += 6
        theme.text(screen, f"Ensuite, on ne la reprend pas avant {d.repose_years} an{'s' if d.repose_years > 1 else ''}.", "mini", NOTE, (x + 22, yy), w - 44)
        yy += 20
    if yy < bottom - 4:
        theme.text(screen, "Les autres peuples prennent aussi leurs décisions, quand elles leur vont.", "mini", C.cendre, (x + 22, yy), w - 44)
    btn = (x + w - 230, y + h - 54, 208, 36)
    lay["buttons"][f"ddecide:{did}"] = btn
    theme.button(screen, btn, "Décider" if on else row["label"], "principal" if on else "second", on, _hover(btn, mx, my))
    if not on and _hover(btn, mx, my):
        missing = [(c, SOFT) for c, ok in row["needs"] if not ok]
        if missing:
            tips.append(([("Il manque :", INK)] + missing, mx, my, btn))
