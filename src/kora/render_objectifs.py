"""LA COLONNE DE GAUCHE : ce qui attend le joueur (2026-11-19).

UNE LIGNE PAR CHOSE (2026-12-20, le joueur : « les pop up prennent trop de
place... on dirait un site couvert de pub ») : tout se lit d'un coup d'oeil,
le detail vient au survol ou au clic. De haut en bas : LE CHEMIN DU PREMIER
VILLAGE (objectifs.chemin), replie (« 1/4 · Savoir camper » ; un clic le
deplie, son etat reste d'une partie a l'autre : reglages.json,
FOLD_PREF), puis les ALERTES (objectifs.alertes : une faim, un siege, un clan
qui part... la plus grave d'abord, MAX_ALERTS au plus, chacune un clic vers ou
agir), puis les cartes a decider (render_panels.draw_event_cards : le nom, les
semaines qui restent ; rouge a la derniere). Le chemin en haut
(2026-12-08, le testeur : sous les alertes, il sautait de haut en bas a
chaque alerte qui venait ou partait) : rien au-dessus de lui ne change
pendant que le temps passe ; ce qui vient et part (les alertes, les
evenements) est dessous.

Les rectangles cliquables : r.alert_hits [(rect, action)] (l'action est un
choix de panneau : Play.side_click, partie_ecrans.py) et r.goal_hits
{"toggle": rect, "tech:<id>": rect, "act:<action>": rect} (une etape qui
est un savoir ouvre l'arbre ; une etape qui montre quelque chose, la terre a
cultiver ou la bande qui fondera, mene la camera : 2026-12-04). Toute etape
survolee a sa bulle (_step_tip : ses details en entier, ce que fait le clic).

RIEN DE COUPE SANS RECOURS (2026-12-02, le testeur : "20 sem. près de
céréales ou de racines…", une alerte coupee) : les details du chemin vont a
la ligne (DETAIL_ROWS lignes au plus, la fiche grandit d'autant) ; une alerte
survolee montre son texte entier et son detail ("tip" : la prevision des
vivres, ce qu'on peut y faire), a cote de la colonne.
"""

from __future__ import annotations

import math

import pygame

from src.kora import fenetres, objectifs, render_panels, situations, theme
from src.kora.layout import COL_W, COL_X, HUD_HEIGHT, StackHold
from src.kora.theme import C

# Le texte d'une alerte : de son icone a gauche (COL_X + 36) jusqu'au bord
# droit (2026-12-20 : plus d'oeil a droite, le survol dit qu'elle se clique).
ALERT_TEXT_W = COL_W - 46
ALERT_H = 28
# Le chemin du premier village, plie ou non, garde d'une partie a l'autre
# (reglages.json ; plie par defaut).
FOLD_PREF = "chemin_plie"
# Deplie, il est plus large que la colonne : le titre de ses etapes tient en
# entier (le testeur 1 de la 0.37 : « Huttes et campeme… », « une terre à
# culti… »).
GOAL_W = 296
TONE_COLOR = {"danger": C.mauvais, "alerte": C.alerte, "info": C.braise}
# Les lignes d'une bulle des vivres (objectifs.food_rows) : leur ton.
ROW_TONES = {"mauvais": C.mauvais, "alerte": C.alerte, "bon": C.bon, "info": C.lin, "conseil": C.savoir}


def food_tip_rows(rows) -> list:
    """Les lignes d'une bulle des vivres (objectifs.food_rows) pour
    theme.tooltip : le ton en couleur ; la rangee des nombres en pastilles
    (objectifs.ChipRow, role "pastilles")."""
    return [(text, ROW_TONES.get(tone, C.lin), "pastilles" if tone == "pastilles" else "mini") for text, tone in rows]


# La largeur d'une bulle des vivres : ses pastilles sur une ligne (la
# reserve, l'hiver, le manque : 411 px pour "reserve 200/686", "hiver 12
# sem.", "-189 vivres, 20 morts"), chaque ligne sur une ligne.
FOOD_TIP_W = 470


def has_chips(rows) -> bool:
    """Une bulle a une rangee de pastilles (food_tip_rows) : elle se lit
    d'un coup d'oeil, sans les definitions du lexique a la suite."""
    return any(len(row) > 2 and row[2] == "pastilles" for row in rows)


def _hover(rect, r=None) -> bool:
    mx, my = pygame.mouse.get_pos()
    if r is not None and fenetres.under(r, mx, my):
        # Une fenetre deplacee posee sur la colonne (fenetres.py) : ce qu'elle
        # cache ne s'allume pas et ne montre pas sa bulle a travers.
        return False
    if fenetres.still_box(mx, my) is not None:
        # La partie (ou une chose) ouverte sous la souris immobile : rien ne
        # s'allume avant qu'elle bouge (fenetres.hold_still ; tour 8 quater).
        return False
    return rect[0] <= mx <= rect[0] + rect[2] and rect[1] <= my <= rect[1] + rect[3]


def column_top(r) -> int:
    """Le haut de la colonne : sous la barre (et ce qu'elle ecrit dessous :
    render.draw, "column_top"), sous la fiche du tutoriel."""
    y = getattr(r, "column_top", HUD_HEIGHT + 8)
    # La place de depart de la fiche, quand elle est au coin (pas rangee dans
    # un panneau) : deplacee, ou suivant un panneau deplace, elle ne tire pas
    # la colonne (fenetres.py, 2026-12-09).
    hits = getattr(r, "tuto_hits", None) or {}
    box = fenetres.home(r, hits.get("box")) if hits.get("corner", True) else None
    if box is not None:
        y = max(y, box[1] + box[3] + 10)
    return y


def draw_column(r, state, ui) -> None:
    """LA COLONNE DE GAUCHE, entiere : le chemin en haut, les alertes, les
    cartes d'evenement. ELLE NE BOUGE PAS SOUS LA SOURIS (2026-12-08,
    cinquieme tour, le testeur : une alerte partie, la carte dessous est
    montee de 47 px et le clic vise sur elle a donne une marche de quatre
    semaines) : tant que la souris y est, y etait il y a moins de
    layout.STACK_HOLD secondes, ou qu'un panneau ou une carte ouverte la
    cache, ce qui reste garde sa place (layout.StackHold : ce qui part laisse
    sa place vide, ce qui arrive va au bout). Ce qu'elle quitte, un clic sur
    la carte du monde ne le prend pas pour un ordre (Renderer.vacated, Play.ghost_click)."""
    top = column_top(r)
    hold = r.__dict__.get("_column_hold")
    if hold is None:
        hold = r.__dict__["_column_hold"] = StackHold()
    now = getattr(r, "ui_now", None)
    if now is None:
        now = pygame.time.get_ticks() / 1000.0
    hidden = _column_hidden(r, ui)
    held = hold.held(now, pygame.mouse.get_pos(), hidden=hidden)
    below = draw_goal(r, state, ui, top)
    floor = getattr(r, "left_floor", r.screen.get_height() - 60)
    alerts = objectifs.alertes(state)
    shown = alerts[: objectifs.MAX_ALERTS]
    items = [("goal", below - top)] + [(("alerte", a["key"]), ALERT_H + 4) for a in shown]
    if len(alerts) > len(shown) or below + len(shown) * (ALERT_H + 4) > floor:
        items.append((("alerte", "+"), 22))
    if len(items) > 1:
        # Entre les alertes et les cartes : 4 pixels de plus.
        key, step = items[-1]
        items[-1] = (key, step + 4)
    items += [(("carte", inst.uid), render_panels.CARD_STEP) for inst in render_panels.column_cards(state, ui)]
    placed = hold.place(items, held)
    steps = dict(items)

    def hidden_by(spots):
        return sum(1 for key, d in spots if key != "goal" and top + d + steps[key] > floor)

    if held and hidden_by(placed) > hidden_by(hold.place(items, False)):
        # Tenue, elle cacherait sous son plancher ce qui se voit resserree
        # (des places laissees vides, des cartes qui arrivent au bout) :
        # plutot que d'en cacher une, elle se resserre (comme les nouvelles,
        # render.draw_toasts).
        placed = hold.place(items, False)
    at = {key: top + d for key, d in placed}
    r.__dict__["_column_shown"] = {}
    draw_alerts(r, state, below, at=at)
    render_panels.draw_event_cards(r, state, ui, below, at=at)
    placed = r.__dict__.pop("_column_shown")
    if r.goal_box is not None:
        placed["goal"] = tuple(r.goal_box)
    hold.keep({key: (rect, at.get(key, top) - top) for key, rect in placed.items()}, now)


def _column_hidden(r, ui) -> bool:
    """La colonne est cachee : un panneau ou un grand ecran par-dessus (l'arbre
    des savoirs, Peuples), une carte d'evenement, une crise, la fondation
    ouverte. Le joueur ne la voit pas changer : elle se tient."""
    ui = ui or {}
    if any(ui.get(k) is not None for k in ("event_open", "situation_open", "found")):
        return True
    return any(p[0] < COL_X + COL_W and p[0] + p[2] > COL_X for p in r.panel_rects())


def _note_shown(r, key, rect) -> None:
    shown = r.__dict__.get("_column_shown")
    if shown is not None:
        shown[key] = rect


# La hauteur de la ligne « et N autres » (la police "mini").
LINE_H = 20


def draw_alerts(r, state, top: int | None = None, at: dict | None = None) -> int:
    """Les alertes, a partir de top (sous le chemin) ; rend le y sous elles.
    at : la place de chacune (draw_column : la colonne tenue sous la souris) ;
    sans lui, l'une sous l'autre."""
    # Une liste (2026-11-27) : deux alertes peuvent mener au meme endroit.
    r.alert_hits = []
    y = column_top(r) if top is None else top
    items = objectifs.alertes(state)
    if not items:
        return y
    t = pygame.time.get_ticks() / 1000.0
    shown = items[: objectifs.MAX_ALERTS]
    floor = getattr(r, "left_floor", r.screen.get_height() - 60)
    drawn = 0
    last = y
    for k, a in enumerate(shown):
        key = ("alerte", a["key"])
        if at is not None:
            if key not in at:
                continue
            y = at[key]
        if y + ALERT_H + 4 > floor:
            continue
        rect = (COL_X, y, COL_W, ALERT_H)
        col = TONE_COLOR.get(a["tone"], C.alerte)
        over = _hover(rect, r)
        if a["tone"] == "danger":
            theme.glow(r.screen, rect, col, 0.25 + 0.45 * theme.pulse(t + k * 0.3))
        theme.panel(r.screen, rect, "carte_survol" if over else "carte")
        # Le bord gauche a la couleur de la gravite ; une icone ; le texte.
        pygame.draw.rect(r.screen, col, (COL_X + 1, y + 3, 4, ALERT_H - 6), border_radius=2)
        r.screen.blit(theme.icon(a["icon"], 17, col), (COL_X + 12, y + (ALERT_H - 17) // 2))
        role = "petit_gras" if a["tone"] == "danger" else "petit"
        line = a["text"]
        if theme.font(role).size(line)[0] > ALERT_TEXT_W:
            # Un nom long : sans "Le clan de" (situations.short_who) ; la ligne
            # entiere dans la bulle.
            line = situations.short_who(line)
        theme.text(r.screen, line, role, C.os if over else theme._mix(col, C.os, 0.55), (COL_X + 36, y + 4), ALERT_TEXT_W)
        r.alert_hits.append((rect, a["action"]))
        _note_shown(r, key, rect)
        drawn += 1
        if over:
            cut = line != a["text"] or theme.font(role).size(line)[0] > ALERT_TEXT_W
            rows = ([(a["text"], col, "petit_gras")] if cut or a.get("tip") else []) + ([(a["tip"], C.lin)] if a.get("tip") else [])
            if a.get("rows"):
                # Les vivres d'une bande : les lignes courtes de la bulle de sa
                # fiche (objectifs.food_rows), une chose par ligne ; la
                # premiere, precedee de qui, est le titre (objectifs.alert_rows :
                # quatre lignes en tout).
                head, *rest = objectifs.alert_rows(a["rows"], a.get("who") or a["text"].split(" : ")[0])
                rows = [(head[0], col, "petit_gras")] + food_tip_rows(rest)
            if rows:
                tips = r.__dict__.setdefault("_alert_tip", [])
                tips[:] = [(rows, rect)]
        y += ALERT_H + 4
        last = y
    more = len(items) - drawn
    if more > 0 and (at is None or ("alerte", "+") in at):
        line = y if at is None else at[("alerte", "+")]
        # Sous le plancher, comme les alertes (2026-12-09, joue a 1280x720 :
        # le Journal ouvert range la fiche de la bande a gauche, et « et 2
        # autres alertes » s'ecrivait SUR elle) : la ligne remonte sous la
        # derniere alerte dessinee ; sans place, elle se tait.
        if line + LINE_H > floor:
            line = last
        if line + LINE_H <= floor:
            # Son fond (2026-12-20, vu a l'image : du gris sur l'herbe ne se
            # lisait pas) ; la souris dessus les nomme.
            words = f"et {more} autre{'s' if more > 1 else ''}"
            chip = (COL_X, line, theme.font("mini").size(words)[0] + 24, LINE_H)
            theme.panel(r.screen, chip, "carte")
            theme.text(r.screen, words, "mini", C.lin, (COL_X + 12, line + 2))
            # Un clic mene a la premiere d'entre elles.
            r.alert_hits.append((chip, items[drawn]["action"]))
            if _hover(chip, r):
                r.__dict__.setdefault("_alert_tip", [])[:] = [([(a["text"], TONE_COLOR.get(a["tone"], C.alerte), "mini") for a in items[drawn:]], chip)]
            _note_shown(r, ("alerte", "+"), (COL_X, line, COL_W, LINE_H))
            y = line + LINE_H
    return y + 4


def draw_alert_tip(r) -> None:
    """La fiche de l'alerte survolee, a droite de la colonne (apres le reste
    de la colonne : rien ne la recouvre)."""
    tips = r.__dict__.get("_alert_tip") or []
    if not tips:
        return
    rows, rect = tips.pop()
    if not _hover(rect, r):
        return
    chips = has_chips(rows)
    # LA COLONNE SE LIT EN ENTIER (2026-12-12, tour 8 quater, le testeur A :
    # la bulle d'une alerte, tiree pres de la souris, couvrait les alertes du
    # dessous, la carte libre a droite) : elle ne couvre rien d'autre de la
    # colonne que ce qu'elle explique (theme.tooltip, whole).
    whole = r.column_box() if hasattr(r, "column_box") else None
    theme.tooltip(r.screen, rows, rect[0] + rect[2] + 8, rect[1], width=FOOD_TIP_W if chips else 380, avoid=rect, terms=False if chips else None, top=HUD_HEIGHT + 8, whole=whole)


DETAIL_ROWS = 3


def _detail_rows(f, details, width: int) -> list[tuple[str, bool, bool]]:
    """Les details de l'etape en cours, a la ligne : [(texte, ok, premiere
    ligne du detail)] ; DETAIL_ROWS lignes au plus par detail (la derniere
    finit par "…" si elle ne tient pas ; la bulle de l'etape dit tout)."""
    out = []
    for text, ok in details:
        lines = theme.wrap(f, text, width)
        if len(lines) > DETAIL_ROWS:
            lines = lines[: DETAIL_ROWS - 1] + [theme.fit(f, " ".join(lines[DETAIL_ROWS - 1:]), width)]
        for k, line in enumerate(lines):
            out.append((line, ok, k == 0))
    return out


def draw_goal(r, state, ui, top: int) -> int:
    """Le chemin du premier village, en haut de la colonne ; rend le y sous
    lui (les alertes, dessous). La fiche d'une etape ou d'une alerte survolee :
    draw_alert_tip, apres toute la colonne (render.draw)."""
    box = _draw_goal(r, state, ui, top)
    return top if box is None else box[1] + box[3] + 6


def _draw_goal(r, state, ui, top: int):
    r.goal_hits = {}
    r.goal_box = None
    goal = objectifs.chemin(state)
    if goal is None:
        return None
    folded = bool(ui.get("goal_folded", True)) if isinstance(ui, dict) else True
    wide = COL_W if folded else GOAL_W
    steps = goal["steps"]
    cur = goal["current"]
    f_line = theme.font("mini")
    # La hauteur : le titre, une ligne par etape, les details de l'etape en
    # cours (a la ligne : _detail_rows).
    details = steps[cur]["lines"][:4]
    detail_rows = _detail_rows(f_line, details, wide - 58)
    # Une etape defaite (objectifs._remember, 2026-12-08) dit sous son titre
    # ce qui l'a defaite, en une ligne qui se lit d'un coup d'oeil (2026-12-09,
    # sixieme tour) : l'icone, « À refaire », quelques mots ; sa bulle, le
    # detail et la date.
    lost_rows = {i: [s["lost"][0]] for i, s in enumerate(steps) if s.get("lost") and not s["done"]}
    h = ALERT_H if folded else 34 + 22 * len(steps) + 17 * (len(detail_rows) + sum(len(v) for v in lost_rows.values())) + 10
    # Le bas de la colonne : la fiche epinglee d'un lieu, sinon le bouton des cartes.
    floor = getattr(r, "left_floor", r.screen.get_height() - 60)
    if top + h > floor:
        # Pas la place (une petite fenetre) : replie.
        folded = True
        h, wide = ALERT_H, COL_W
        if top + h > floor:
            return None
    rect = (COL_X, top, wide, h)
    # Toute la fiche prend le clic (seul le titre agit) : rien ne passe a la carte.
    r.goal_box = rect
    theme.panel(r.screen, rect, "carte")
    head = (COL_X, top, wide, 30 if not folded else ALERT_H)
    r.goal_hits["toggle"] = head
    over = _hover(head, r)
    if folded:
        _folded_goal(r, goal, rect, over, bool(lost_rows.get(cur)))
        return rect
    r.screen.blit(theme.icon("village", 18, C.braise), (COL_X + 10, top + 7))
    theme.text(r.screen, goal["title"], "petit_gras", C.os if over else C.ocre_jaune, (COL_X + 34, top + 6), wide - 64)
    _fold_mark(r, top, False, over, wide)
    theme.dotted(r.screen, (COL_X + 10, top + 30), (COL_X + wide - 10, top + 30), C.ocre_sombre, 5)
    y = top + 36
    detail_h = 17 * len(detail_rows)
    for i, s in enumerate(steps):
        cx, cy = COL_X + 18, y + 9
        if s["done"]:
            pygame.draw.circle(r.screen, C.bon, (cx, cy), 7)
            pygame.draw.lines(r.screen, C.nuit, False, [(cx - 4, cy), (cx - 1, cy + 3), (cx + 4, cy - 3)], 2)
            col, role = C.cendre, "mini"
        elif i in lost_rows:
            pygame.draw.circle(r.screen, C.alerte, (cx, cy), 7, 2)
            col, role = C.alerte, "mini_gras"
        elif i == cur:
            pygame.draw.circle(r.screen, C.braise, (cx, cy), 7, 2)
            pygame.draw.circle(r.screen, C.braise, (cx, cy), 3)
            col, role = C.os, "mini_gras"
        else:
            pygame.draw.circle(r.screen, C.eteint, (cx, cy), 7, 1)
            col, role = C.lin, "mini"
        label = f"{i + 1}. {s['title']}"
        # L'etape en cours prend le clic sur son titre ET ses details.
        row = (COL_X + 8, y - 1, wide - 16, 21 + (detail_h if i == cur else 0) + 17 * len(lost_rows.get(i, ())))
        key = None
        if s.get("tech") and not s["done"]:
            # Une etape qui est un savoir : son clic ouvre l'arbre sur lui
            # (2026-12-03 : le savoir de l'objectif etait hors de l'ecran).
            key = f"tech:{s['tech']}"
        elif s.get("action") and not s["done"]:
            # Une etape qui montre quelque chose (2026-12-04, le testeur : les
            # etapes 3 et 4 ne reagissaient ni au clic ni au survol) : la
            # terre a cultiver, la bande qui fondera (objectifs.chemin).
            key = f"act:{s['action']}"
        if key is not None:
            r.goal_hits[key] = row
        if _hover(row, r) and not s["done"]:
            if key is not None:
                col = C.braise
            _step_tip(r, s, key, row)
        theme.text(r.screen, label, role, col, (COL_X + 32, y + 1), wide - 44)
        y += 22
        if i in lost_rows:
            _lost_row(r, lost_rows[i][0], COL_X + 32, y, wide - 44)
            y += 17
        if i == cur:
            for text, ok, first in detail_rows:
                if first:
                    pygame.draw.circle(r.screen, C.bon if ok else C.alerte, (COL_X + 38, y + 8), 2)
                r.screen.blit(f_line.render(text, True, C.lin if ok else C.os), (COL_X + 46, y))
                y += 17
    return rect


def _fold_mark(r, top: int, folded: bool, over: bool, wide: int = COL_W) -> None:
    """Le pli : une pointe (en bas : deplie ; a droite : replie)."""
    px, py = COL_X + wide - 16, top + 14
    tip = [(px - 5, py - 3), (px + 5, py - 3), (px, py + 3)] if not folded else [(px - 3, py - 5), (px - 3, py + 5), (px + 3, py)]
    pygame.draw.polygon(r.screen, C.braise if over else C.cendre, tip)


def _folded_goal(r, goal, rect, over: bool, lost: bool) -> None:
    """LE CHEMIN REPLIE, UNE LIGNE (2026-12-20 : deplie, 285 x 150 pixels de
    carte en permanence) : le rang de l'etape en cours et son nom ; orange si
    elle s'est defaite. Au survol, ses details (_step_tip)."""
    x, y, w, h = rect
    step = goal["steps"][goal["current"]]
    col = C.alerte if lost else C.ocre_jaune
    r.screen.blit(theme.icon("village", 17, C.braise if over else col), (x + 12, y + (h - 17) // 2))
    rank = f"{goal['current'] + 1}/{len(goal['steps'])}"
    f = theme.font("petit_gras")
    theme.text(r.screen, rank, "petit_gras", col, (x + 36, y + 4))
    at = x + 36 + f.size(rank)[0] + 8
    title, room = step["title"], x + w - 26 - at
    if theme.font("petit").size(title)[0] > room:
        # « Savoir camper (Huttes et campements) » : sans la parenthese ;
        # « Apprendre Premières semailles » : le savoir seul.
        title = title.split(" (")[0].removeprefix("Apprendre ")
    theme.text(r.screen, title, "petit", C.os if over else C.lin, (at, y + 4), room)
    _fold_mark(r, y, True, over)
    if over:
        _step_tip(r, step, "pli", rect)


def _step_tip(r, step, key, rect) -> None:
    """La bulle d'une etape survolee (dessinee par draw_alert_tip, a droite
    de la colonne) : son titre, ses details en entier, ce qu'elle demande,
    ce que fait le clic."""
    rows = [(step["title"], C.os, "petit_gras")]
    if step.get("lost"):
        rows.append((step["lost"][1], C.alerte, "mini"))
    rows += [(text, C.lin if ok else C.os, "mini") for text, ok in step["lines"]]
    if step.get("tip"):
        rows.append((step["tip"], C.cendre, "mini"))
    if key is not None and key.startswith("tech:"):
        rows.append(("Clic : l'arbre des savoirs, sur ce savoir", C.braise, "mini"))
    elif key == "pli":
        rows[0] = (f"Le chemin du premier village : {step['title']}", C.os, "petit_gras")
        rows.append(("Clic : toutes les étapes", C.braise, "mini"))
    elif key is not None and key.startswith("act:place:"):
        rows.append(("Clic : la carte y va, et la fiche du lieu s'épingle", C.braise, "mini"))
    elif key is not None:
        rows.append(("Clic : la carte va sur la bande, et la choisit", C.braise, "mini"))
    tips = r.__dict__.setdefault("_alert_tip", [])
    tips[:] = [(rows, rect)]


def alert_hit(r, mx: int, my: int):
    for (x, y, w, h), action in getattr(r, "alert_hits", None) or ():
        if x <= mx <= x + w and y <= my <= y + h:
            return action
    return None


def goal_hit(r, mx: int, my: int):
    """ "toggle" (le titre : plier, deplier), "tech:<id>" (une etape qui est
    un savoir : l'arbre s'ouvre dessus), "act:<action>" (une etape qui
    montre un lieu ou une bande : partie_carte la passe a alert_click), ou
    None."""
    for key, rect in (getattr(r, "goal_hits", None) or {}).items():
        if rect and rect[0] <= mx <= rect[0] + rect[2] and rect[1] <= my <= rect[1] + rect[3]:
            return key
    return None


def _lost_row(r, short: str, x: int, y: int, width: int) -> None:
    """La ligne d'une etape a refaire : une fleche qui tourne (a refaire),
    « À refaire » en gras, puis ce qui l'a defaite en quelques mots
    (objectifs._why_lost), coupe s'il ne tient pas ; la date est dans la
    bulle."""
    cx, cy = x + 6, y + 9
    pygame.draw.arc(r.screen, C.alerte, (cx - 6, cy - 6, 12, 12), 0.6, 5.6, 2)
    tip = (cx + 6 * math.cos(0.6), cy - 6 * math.sin(0.6))
    pygame.draw.polygon(r.screen, C.alerte, [(tip[0] - 4, tip[1] - 3), (tip[0] + 3, tip[1] - 4), (tip[0] + 1, tip[1] + 3)])
    tag = theme.font("mini_gras")
    r.screen.blit(tag.render("À refaire", True, C.alerte), (x + 17, y))
    if short:
        at = x + 17 + tag.size("À refaire")[0]
        theme.text(r.screen, f" · {short}", "mini", C.alerte, (at, y), x + width - at)
