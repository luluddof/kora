"""LE DESSIN DU TUTORIEL (tutoriel.py) : sa fiche en haut a gauche, sous la
barre du haut (les cartes d'evenements passent dessous) ; ce que l'etape
concerne s'eclaire (un onglet, le bouton du temps, celui des cartes). Le
tutoriel se lance de l'ecran titre (render_menu : Tutoriel) ; dans la
partie, plus de bouton (2026-10-23 : "il doit etre dans l'ecran titre et
pas dans le jeu", il cachait le bas des ecrans) : F1 rouvre la fiche.

tuto_layout / tuto_hit sont purs (testables sans fenetre) ; draw dessine
avec la charte (theme.py). La fiche dessinee reste sur le renderer :
r.tuto_hits.

LA FICHE NE CACHE PAS CE QU'ELLE MONTRE (2026-12-08, troisieme tour, un
testeur : dans l'arbre, elle couvrait le titre, la legende, "L'arbre" et
"Les nombres" ; dans Peuples, le seul texte du panneau). card_spot : un
grand panneau ouvert a son en-tete en haut a gauche ; la fiche descend en
bas de la toile de l'arbre (la toile se deplace, l'en-tete non) ou en bas a
gauche de Peuples. Sa croix a sa bulle ; un premier clic demande, un second
ferme (tutoriel.ask_close).

UN DOUBLE CLIC NE SAUTE PAS D'ETAPE (2026-12-08, cinquieme tour, le
testeur : « Passer » venait a la place exacte du « Suivant » de l'etape
d'avant). D'abord, Passer avait sa place au milieu ; le 2026-12-11
(huitieme tour, le testeur B : « Passer », au milieu, devenait « Suivant »,
a droite, le geste fait : le bouton qu'on clique d'etape en etape changeait
de place), une place a droite, « Suivant » ou « Passer » ; le second clic
d'un double clic (moins de partie_carte.FRESH_CARD secondes apres le
premier) n'avancait pas. DEPUIS LE 2026-12-13 (la non-regression de la
0.36.0 : le joueur clique « Suivant », puis reclique au meme endroit
quelques secondes plus tard, par l'habitude que les etapes a lire lui
donnent : « Passer », venu a cette place, sautait le geste sans qu'il soit
fait) : LE BOUTON QU'ON CLIQUE D'ETAPE EN ETAPE EST TOUJOURS « Suivant », A
DROITE ; une etape a geste le montre ETEINT jusqu'a « C'est fait » (un clic
dessus le dit a la souris : partie_ecrans.ScreenClicks.tuto_click) ;
« Passer », un autre bouton, se pose au milieu (« skip »), jamais a la
place de Suivant. UNE FENETRE QUE
LE JOUEUR A DEPLACEE pres de la fiche ne la replie pas (guarded) : elle
garde sa forme, ses boutons leur place.
"""

from __future__ import annotations

import pygame

from src.kora import fenetres, theme, tutoriel
from src.kora.layout import HUD_HEIGHT, PEOPLES_MIN, TAB_W
from src.kora.theme import C

CARD_W = 410
PAD = 14
# Les boutons du bas : Precedent (a gauche), Passer (au milieu, une etape a
# geste), Suivant (a droite, toujours a la meme place).
PREV_W = 112
SKIP_W = 110
NEXT_W = 136
HEAD = 46
FOOT = 48
# La fiche plus etroite a cote de Peuples (sa colonne) ; plus etroite que
# ASIDE_MIN, son titre se couperait : elle devient un bandeau (STRIP_H).
ASIDE_MIN = 300
STRIP_H = 46
# La question de la croix (todo_text).
CLOSING = "Fermer le tutoriel ? Un second clic sur la croix. F1 rouvrira le tutoriel à cette étape."
_BODY: dict = {}


def fixed_body(card_w: int) -> int:
    """LA FICHE GARDE SA TAILLE D'ETAPE EN ETAPE (2026-12-10, septieme tour,
    le testeur : « Suivant » passait de y=205 a 188, 212, 178, 222, 195, et
    un joueur qui clique vite le rate ; la colonne du chemin, dessous, montait
    et descendait) : la hauteur de texte de l'etape la plus longue (son
    texte, puis la plus longue de ses lignes a faire : le geste, ce qu'on
    regarde, « C'est fait », la question de la croix). Ses boutons restent
    a la meme place d'une etape a l'autre."""
    f_text, f_todo = theme.font("petit"), theme.font("petit_gras")
    key = (card_w, f_text.get_height(), f_todo.get_height())
    if key not in _BODY:
        inner = card_w - 2 * PAD
        best = 0
        for step in tutoriel.STEPS:
            n = len(theme.wrap(f_text, step.text, inner))
            todos = [f"À faire : {step.todo}" if step.todo else "", step.look or "", "C'est fait ! Puis Suivant.", CLOSING]
            m = max(len(theme.wrap(f_todo, t, inner)) for t in todos if t)
            best = max(best, n * (f_text.get_height() + 1) + 10 + m * (f_todo.get_height() + 1))
        _BODY[key] = best
    return _BODY[key]


def tuto_layout(width: int, height: int, body_h: int, first: bool, at=None, gesture: bool = False, card_w: int | None = None) -> dict:
    """La fiche : sa boite, son texte (body), ses boutons. at : sa place
    (card_spot), sinon en haut a gauche sous la barre. gesture : un geste
    est attendu : « Passer » (skip) au milieu, jamais a la place de Suivant,
    qui reste a droite (eteint jusqu'au geste fait ; 2026-12-13). Trop
    etroite pour trois boutons (a cote de Peuples), Passer prend la place de
    Precedent. card_w : sa largeur (a cote de Peuples)."""
    h = HEAD + body_h + FOOT
    w = card_w or min(CARD_W, width - 24)
    x, y = 12, HUD_HEIGHT + 8
    if at is not None:
        x = max(4, min(int(at[0]), width - w - 4))
        y = max(HUD_HEIGHT + 4, min(int(at[1]), height - h - 4))
    by = y + h - FOOT + 6
    # Suivant, toujours a la meme place.
    nxt = (x + w - PAD - NEXT_W, by, NEXT_W, 32)
    prev = None if first else (x + PAD, by, PREV_W, 32)
    skip = None
    if gesture:
        # Au milieu, entre la place de Precedent et Suivant (la meme a
        # chaque etape, Precedent la ou pas).
        left = x + PAD + PREV_W
        room = nxt[0] - left
        if room >= SKIP_W + 12:
            skip = (left + (room - SKIP_W) // 2, by, SKIP_W, 32)
        else:
            skip, prev = (x + PAD, by, PREV_W, 32), None
    return {
        "box": (x, y, w, h),
        "body": (x + PAD, y + HEAD, w - 2 * PAD, body_h),
        "close": (x + w - 36, y + 10, 26, 26),
        "next": nxt,
        "skip": skip,
        "prev": prev,
    }


def strip_layout(width: int, first: bool, gesture: bool = False) -> dict:
    """La fiche en bandeau, en haut a gauche, au-dessus de Peuples quand
    Peuples n'aurait pas sa largeur a cote d'elle (panel_strip) : la
    boussole, le titre, ce qu'il y a a faire sur une ligne (body), puis
    Precedent, Passer, Suivant et la croix ; Passer n'est jamais a la place
    de Suivant (un double clic ne saute pas d'etape)."""
    x, y = 12, HUD_HEIGHT + 8
    w = width - (TAB_W + 4) - 8 - x
    close = (x + w - 36, y + 10, 26, 26)
    nxt = (close[0] - 10 - 136, y + 7, 136, 32)
    mid = (nxt[0] - 10 - 110, y + 7, 110, 32)
    prev = (mid[0] - 10 - 112, y + 7, 112, 32)
    return {
        "box": (x, y, w, STRIP_H),
        "body": (x + 52, y + 4, prev[0] - 12 - (x + 52), STRIP_H - 8),
        "close": close,
        "next": nxt,
        "skip": mid if gesture else None,
        "prev": None if first else prev,
        "strip": True,
    }


def _inside(rect, mx: int, my: int) -> bool:
    return rect is not None and rect[0] <= mx <= rect[0] + rect[2] and rect[1] <= my <= rect[1] + rect[3]


def tuto_hit(lay: dict, mx: int, my: int):
    """"close", "next", "skip" (Passer), "prev", "card" (la fiche, sans
    bouton) ou None."""
    if not lay:
        return None
    for key in ("close", "next", "skip", "prev"):
        if _inside(lay.get(key), mx, my):
            return key
    return "card" if _inside(lay.get("box"), mx, my) else None


def aside_width(ui, width: int) -> int:
    """La colonne que l'arbre laisse a la fiche du tutoriel ouverte, a gauche
    de sa toile (layout.tech_panel_frame) ; 0 sans tutoriel."""
    if not tutoriel.is_open(ui) or ui.get("tech_tab", "arbre") == "nombres":
        return 0
    return min(CARD_W, width - 24) + 12


def panel_aside(ui, width: int, panel: str | None) -> int:
    """La colonne qu'un grand panneau laisse a la fiche du tutoriel ouverte
    (0 sans tutoriel) : l'arbre (a gauche de sa toile : aside_width), Peuples
    (le panneau commence a droite de la fiche, qui reste a sa place
    habituelle, en haut a gauche : 2026-12-09, sixieme tour, le testeur :
    elle sautait en bas a gauche, et il fallait la chercher ; un ami du
    joueur : elle cachait la fenetre des peuples). Peuples garde sa largeur
    lisible (layout.PEOPLES_MIN) : la fiche s'y fait plus etroite ; trop
    etroite (ASIDE_MIN), pas de colonne, elle passe en bandeau
    (panel_strip)."""
    if panel == "savoirs":
        return aside_width(ui, width)
    if panel == "peuples" and tutoriel.is_open(ui):
        card_w = min(CARD_W, width - (TAB_W + 4) - 8 - 12 - 12 - PEOPLES_MIN)
        return card_w + 12 if card_w >= ASIDE_MIN else 0
    return 0


def panel_strip(ui, width: int, panel: str | None) -> int:
    """La hauteur que Peuples laisse, au-dessus de lui, au bandeau du
    tutoriel (strip_layout) quand il n'a pas la place d'une colonne a cote
    (panel_aside : 0) ; 0 sinon."""
    if panel == "peuples" and tutoriel.is_open(ui) and not panel_aside(ui, width, panel):
        return STRIP_H + 4
    return 0


def card_spot(r, width: int, height: int, card_w: int, card_h: int):
    """La place de la fiche quand un grand panneau ouvert a son en-tete en
    haut a gauche : l'arbre (dans sa colonne a gauche de la toile, aside :
    la toile n'est jamais dessous ; la page des nombres : en bas a droite).
    Peuples lui laisse sa colonne (panel_aside) : None, en haut a gauche,
    comme d'habitude."""
    side = getattr(r, "side_hits", None) or {}
    panel, box = side.get("panel"), side.get("box")
    if not panel or not box or box[2] <= 0:
        return None
    if panel == "savoirs":
        tech = side.get("tech") or {}
        view, aside = tech.get("view"), tech.get("aside")
        if tech.get("numbers") is None and aside:
            return (aside[0], aside[1])
        if tech.get("numbers") is None and view:
            return (view[0] + 10, view[1] + view[3] - card_h - 10)
        return (box[0] + box[2] - card_w - 16, box[1] + box[3] - card_h - 14)
    return None


CLOSE_TIP = (
    ("Fermer le tutoriel", C.os, "petit_gras"),
    ("Un second clic ferme le tutoriel ; F1 rouvre le tutoriel à cette étape.", C.lin),
)


def _target_rect(r, target: str):
    if target.startswith("tab:"):
        return (getattr(r, "side_hits", {}) or {}).get("tabs", {}).get(target[4:])
    if target == "hud:pause":
        return (getattr(r, "hud_hits", {}) or {}).get("pause")
    if target == "carte":
        return (getattr(r, "mode_hits", {}) or {}).get("button")
    return None


def _light(screen, rect, beat: float) -> None:
    """Ce que l'etape concerne : une lueur de braise et un liseré qui respire."""
    theme.glow(screen, rect, C.braise, 1.6 + 1.6 * beat)
    x, y, w, h = (int(v) for v in rect)
    ring = pygame.Surface((w + 12, h + 12), pygame.SRCALPHA)
    pygame.draw.rect(ring, (*C.braise, int(120 + 135 * beat)), (0, 0, w + 12, h + 12), 3, border_radius=8)
    screen.blit(ring, (x - 6, y - 6))


def guarded(r) -> list:
    """Ce que la fiche du tutoriel ne couvre jamais (2026-12-09, un ami du
    joueur : « la boite du tutoriel cache la fenetre des peuples ») : la
    fenetre ouverte (l'arbre : sa toile et ses onglets), la fiche de la bande
    choisie, le bouton des cartes et sa liste ouverte, les onglets, la barre
    du temps. Les rectangles de cette image (la fiche se dessine apres
    eux)."""
    out = []
    side = getattr(r, "side_hits", None) or {}
    panel = side.get("panel")
    if panel and fenetres.is_moved(r, f"panel:{panel}"):
        # UNE FENETRE QUE LE JOUEUR A DEPLACEE (2026-12-11, huitieme tour, le
        # testeur B : Peuples posee pres d'elle, la fiche se repliait, son
        # texte coupe, Suivant sautait de 84 pixels, la colonne montait) :
        # elle ne replie pas la fiche ; le joueur la pose ou il veut.
        panel = None
    if panel == "savoirs":
        tech = side.get("tech") or {}
        if tech.get("view"):
            out.append(tech["view"])
        out.extend((tech.get("tabs") or {}).values())
    elif panel and side.get("box") and side["box"][2] > 0:
        out.append(side["box"])
    out.extend((side.get("tabs") or {}).values())
    band = getattr(r, "band_hits", None) or {}
    if band.get("box") and not fenetres.is_moved(r, "card"):
        out.append(band["box"])
    mode = getattr(r, "mode_hits", None) or {}
    if mode.get("button"):
        out.append(mode["button"])
    out.extend((mode.get("items") or {}).values())
    hud = getattr(r, "hud_hits", None) or {}
    if hud.get("pause"):
        out.append(hud["pause"])
    out.extend((hud.get("speeds") or {}).values())
    return out


def todo_text(ui) -> str:
    """Ce que la fiche ecrit sous son texte : la question de la croix, le
    geste a faire, « C'est fait », ce qu'on regarde ("" : rien)."""
    step = tutoriel.current(ui)
    if step is None:
        return ""
    mode = tutoriel.doing(ui)
    if tutoriel.closing(ui):
        return CLOSING
    if mode == "geste":
        return f"À faire : {step.todo}"
    if mode == "fait":
        return "C'est fait ! Puis Suivant."
    if mode == "vu":
        return step.look
    return ""


def _movable(r, lay: dict, where: str) -> dict:
    """La fiche se deplace a la souris par sa barre (fenetres.py) ; d'une
    etape a l'autre elle reste ou on l'a posee, et repart de sa place de
    depart quand celle-ci change (where : le coin, l'arbre, le bandeau) ou
    qu'on la rouvre. corner : la colonne de gauche se range sous sa place
    de depart (render_objectifs.column_top)."""
    lay = fenetres.place(r, f"tuto:{where}", lay, hit=lambda x, y: tuto_hit(r.tuto_hits, x, y), bg=("card",))
    lay["corner"] = where in ("coin", "bandeau")
    return lay


def draw(r, state, ui) -> None:
    step = tutoriel.current(ui)
    if step is None:
        r.tuto_hits = {}
        return
    screen = r.screen
    w, h = screen.get_size()
    g = ui["tuto"]
    idx = min(g.get("step", 0), len(tutoriel.STEPS) - 1)
    last = idx == len(tutoriel.STEPS) - 1
    mode = tutoriel.doing(ui)
    f_text, f_todo = theme.font("petit"), theme.font("petit_gras")
    side = getattr(r, "side_hits", None) or {}
    # Peuples sans peuple connu est une petite fenetre contre les onglets
    # (layout.panel_box, empty) : la fiche reste a sa place habituelle.
    panel = None if side.get("compact") else side.get("panel")
    if panel_strip(ui, w, panel):
        _draw_strip(r, step, ui, idx, last, mode)
        return
    aside = panel_aside(ui, w, panel) if panel == "peuples" else 0
    card_w = aside - 12 if aside else min(CARD_W, w - 24)
    inner = card_w - 2 * PAD
    lines = theme.wrap(f_text, step.text, inner)
    todo = todo_text(ui)
    asking = tutoriel.closing(ui)
    todo_lines = theme.wrap(f_todo, todo, inner) if todo else []
    gesture = mode == "geste" and not last
    mx, my = pygame.mouse.get_pos()

    def placed(rows, fixed=True):
        body = len(rows) * (f_text.get_height() + 1) + (10 + len(todo_lines) * (f_todo.get_height() + 1) if todo_lines else 0)
        if fixed:
            # La taille de l'etape la plus longue (fixed_body) : Suivant et la
            # colonne de dessous ne bougent pas d'une etape a l'autre.
            body = max(body, fixed_body(min(CARD_W, w - 24)))
        return tuto_layout(w, h, body, idx == 0, card_spot(r, w, h, card_w, HEAD + body + FOOT), gesture=gesture, card_w=card_w)

    lay = placed(lines)
    # Entiere, elle couvrirait une chose de l'ecran (guarded) : elle se fait
    # petite (le debut de son texte, « ... », ce qu'il y a a faire, ses
    # boutons ; son texte entier dans sa bulle, au survol).
    # Sous la souris, elle garde sa forme (ses boutons ne bougent pas sous
    # le clic).
    held = getattr(r, "_tuto_form", None)
    if held is not None and held[0] == idx and _inside(held[2], mx, my):
        small = held[1]
    else:
        small = any(theme.overlap(lay["box"], g) for g in guarded(r))
    full = lines
    if small:
        lines = [theme.fit(f_text, step.text, inner)]
        lay = placed(lines, fixed=False)
    # Ses deux places de depart (la, ou rangee dans l'arbre) ; la souris l'en
    # deplace (_movable).
    where = "coin" if card_spot(r, w, h, card_w, lay["box"][3]) is None else panel
    lay = _movable(r, lay, where)
    # Sous une fenetre posee dessus (une carte d'evenement deplacee), rien
    # ne s'allume (fenetres.pointer).
    mx, my = fenetres.pointer()
    r._tuto_form = (idx, small, lay["box"])
    r.tuto_hits = lay
    t = pygame.time.get_ticks() / 1000.0
    target = _target_rect(r, step.target)
    if target is not None:
        _light(screen, target, theme.pulse(t, 1.4))
    x, y, bw, _bh = lay["box"]
    theme.panel(screen, lay["box"], "pierre")
    screen.blit(theme.medallion("boussole", 16, "actif"), (x + 10, y + 8))
    theme.text(screen, step.title, "h3", C.os, (x + 52, y + 13), bw - 140)
    count = f"{idx + 1} / {len(tutoriel.STEPS)}"
    cf = theme.font("mini")
    screen.blit(cf.render(count, True, C.lin), (x + bw - 44 - cf.size(count)[0], y + 17))
    theme.button(screen, lay["close"], "", "principal" if asking else "second", hover=_inside(lay["close"], mx, my), icon_key="fermer")
    bx, yy = lay["body"][0], lay["body"][1]
    for line in lines:
        screen.blit(f_text.render(line, True, C.os), (bx, yy))
        yy += f_text.get_height() + 1
    if todo_lines:
        # Ce qu'il y a a faire, au bas du texte, juste au-dessus des boutons :
        # a la meme place d'une etape a l'autre (fixed_body).
        yy = max(yy + 10, lay["body"][1] + lay["body"][3] - len(todo_lines) * (f_todo.get_height() + 1))
        color = C.alerte if asking else (C.bon if mode in ("fait", "vu") else C.ocre_jaune)
        for line in todo_lines:
            screen.blit(f_todo.render(line, True, color), (bx, yy))
            yy += f_todo.get_height() + 1
    if lay["prev"] is not None:
        theme.button(screen, lay["prev"], "Précédent", "discret", hover=_inside(lay["prev"], mx, my))
    _draw_steps(screen, lay, last, mode, mx, my)
    if _inside(lay["close"], mx, my):
        theme.tooltip(screen, list(CLOSE_TIP), lay["close"][0], lay["close"][1] + lay["close"][3] + 6, 320, avoid=lay["box"])
    elif small and tuto_hit(lay, mx, my) == "card":
        theme.tooltip(screen, [(step.title, C.os, "petit_gras"), (" ".join(full), C.lin)], x, y + lay["box"][3] + 6, 400, avoid=lay["box"], most=None)


def _draw_steps(screen, lay: dict, last: bool, mode: str, mx: int, my: int) -> None:
    """Suivant (ou Terminer) a droite, ETEINT tant que le geste de l'etape
    n'est pas fait ; Passer, au milieu, quand un geste est attendu."""
    waits = mode == "geste" and not last
    label = "Terminer" if last else "Suivant"
    theme.button(screen, lay["next"], label, "principal", on=not waits, hover=_inside(lay["next"], mx, my))
    if lay.get("skip") is not None:
        theme.button(screen, lay["skip"], "Passer", "second", hover=_inside(lay["skip"], mx, my))


def _draw_strip(r, step, ui, idx: int, last: bool, mode: str) -> None:
    """La fiche en bandeau (strip_layout) : la boussole, le titre et son
    rang, ce qu'il y a a faire sur une ligne, les boutons ; le texte de
    l'etape dans sa bulle, au survol."""
    screen = r.screen
    w, _h = screen.get_size()
    asking = tutoriel.closing(ui)
    lay = _movable(r, strip_layout(w, idx == 0, gesture=mode == "geste" and not last), "bandeau")
    r.tuto_hits = lay
    r._tuto_form = (idx, True, lay["box"])
    target = _target_rect(r, step.target)
    if target is not None:
        _light(screen, target, theme.pulse(pygame.time.get_ticks() / 1000.0, 1.4))
    x, y, bw, bh = lay["box"]
    theme.panel(screen, lay["box"], "pierre")
    screen.blit(theme.medallion("boussole", 16, "actif"), (x + 10, y + 7))
    bx, by, body_w, _ = lay["body"]
    title = theme.font("h3")
    shown = theme.fit(title, step.title, max(60, body_w // 2))
    screen.blit(title.render(shown, True, C.os), (bx, y + 12))
    tx = bx + title.size(shown)[0] + 10
    cf = theme.font("mini")
    count = f"{idx + 1} / {len(tutoriel.STEPS)}"
    screen.blit(cf.render(count, True, C.lin), (tx, y + 17))
    tx += cf.size(count)[0] + 14
    todo = todo_text(ui) or step.text
    f_todo = theme.font("petit_gras")
    color = C.alerte if asking else (C.bon if mode in ("fait", "vu") else C.ocre_jaune)
    room = bx + body_w - tx
    if room > 40:
        screen.blit(f_todo.render(theme.fit(f_todo, todo, room), True, color), (tx, y + 14))
    mx, my = fenetres.pointer()
    theme.button(screen, lay["close"], "", "principal" if asking else "second", hover=_inside(lay["close"], mx, my), icon_key="fermer")
    if lay["prev"] is not None:
        theme.button(screen, lay["prev"], "Précédent", "discret", hover=_inside(lay["prev"], mx, my))
    _draw_steps(screen, lay, last, mode, mx, my)
    if _inside(lay["close"], mx, my):
        theme.tooltip(screen, list(CLOSE_TIP), lay["close"][0], lay["close"][1] + lay["close"][3] + 6, 320, avoid=lay["box"])
    elif tuto_hit(lay, mx, my) == "card":
        rows = [(step.title, C.os, "petit_gras"), (step.text, C.lin)]
        if todo_text(ui):
            rows.append((todo_text(ui), color))
        theme.tooltip(screen, rows, x, y + bh + 6, 420, avoid=lay["box"], most=None)
