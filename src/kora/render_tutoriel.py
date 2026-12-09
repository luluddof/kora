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
d'avant). Le bouton qui avance a deux places : Suivant (le geste fait, ou
une etape a lire) a droite ; Passer (sauter un geste pas fait), plus discret,
au milieu du pied de la fiche. Quelle que soit la hauteur de la fiche, l'un
n'est jamais sous l'autre.
"""

from __future__ import annotations

import pygame

from src.kora import theme, tutoriel
from src.kora.layout import HUD_HEIGHT
from src.kora.theme import C

CARD_W = 410
PAD = 14
HEAD = 46
FOOT = 48


def tuto_layout(width: int, height: int, body_h: int, first: bool, at=None, gesture: bool = False) -> dict:
    """La fiche : sa boite, son texte (body), ses boutons. at : sa place
    (card_spot), sinon en haut a gauche sous la barre. gesture : un geste
    est attendu, le bouton qui avance est « Passer », au milieu (jamais a la
    place de Suivant, a droite)."""
    h = HEAD + body_h + FOOT
    w = min(CARD_W, width - 24)
    x, y = 12, HUD_HEIGHT + 8
    if at is not None:
        x = max(4, min(int(at[0]), width - w - 4))
        y = max(HUD_HEIGHT + 4, min(int(at[1]), height - h - 4))
    by = y + h - FOOT + 6
    nxt = (x + w - PAD - 136, by, 136, 32)
    if gesture:
        nxt = (x + PAD + 112 + 12, by, max(60, min(110, nxt[0] - 12 - (x + PAD + 124))), 32)
    return {
        "box": (x, y, w, h),
        "body": (x + PAD, y + HEAD, w - 2 * PAD, body_h),
        "close": (x + w - 36, y + 10, 26, 26),
        "next": nxt,
        "prev": None if first else (x + PAD, by, 112, 32),
    }


def _inside(rect, mx: int, my: int) -> bool:
    return rect is not None and rect[0] <= mx <= rect[0] + rect[2] and rect[1] <= my <= rect[1] + rect[3]


def tuto_hit(lay: dict, mx: int, my: int):
    """"close", "next", "prev", "card" (la fiche, sans bouton) ou None."""
    if not lay:
        return None
    for key in ("close", "next", "prev"):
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
    elle sautait en bas a gauche, et il fallait la chercher)."""
    if panel == "savoirs":
        return aside_width(ui, width)
    if panel == "peuples" and tutoriel.is_open(ui):
        return min(CARD_W, width - 24) + 12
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


def todo_text(ui) -> str:
    """Ce que la fiche ecrit sous son texte : la question de la croix, le
    geste a faire, « C'est fait », ce qu'on regarde ("" : rien)."""
    step = tutoriel.current(ui)
    if step is None:
        return ""
    mode = tutoriel.doing(ui)
    if tutoriel.closing(ui):
        return "Fermer le tutoriel ? Un second clic sur la croix. F1 rouvrira le tutoriel à cette étape."
    if mode == "geste":
        return f"À faire : {step.todo}"
    if mode == "fait":
        return "C'est fait ! Puis Suivant."
    if mode == "vu":
        return step.look
    return ""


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
    inner = min(CARD_W, w - 24) - 2 * PAD
    lines = theme.wrap(f_text, step.text, inner)
    todo = todo_text(ui)
    asking = tutoriel.closing(ui)
    todo_lines = theme.wrap(f_todo, todo, inner) if todo else []
    body_h = len(lines) * (f_text.get_height() + 1) + (10 + len(todo_lines) * (f_todo.get_height() + 1) if todo_lines else 0)
    card_h = HEAD + body_h + FOOT
    lay = tuto_layout(w, h, body_h, idx == 0, card_spot(r, w, h, min(CARD_W, w - 24), card_h), gesture=mode == "geste" and not last)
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
    mx, my = pygame.mouse.get_pos()
    theme.button(screen, lay["close"], "", "principal" if asking else "second", hover=_inside(lay["close"], mx, my), icon_key="fermer")
    bx, yy = lay["body"][0], lay["body"][1]
    for line in lines:
        screen.blit(f_text.render(line, True, C.os), (bx, yy))
        yy += f_text.get_height() + 1
    if todo_lines:
        yy += 10
        color = C.alerte if asking else (C.bon if mode in ("fait", "vu") else C.ocre_jaune)
        for line in todo_lines:
            screen.blit(f_todo.render(line, True, color), (bx, yy))
            yy += f_todo.get_height() + 1
    if lay["prev"] is not None:
        theme.button(screen, lay["prev"], "Précédent", "discret", hover=_inside(lay["prev"], mx, my))
    label = "Terminer" if last else ("Suivant" if mode != "geste" else "Passer")
    rank = "principal" if mode != "geste" else "second"
    theme.button(screen, lay["next"], label, rank, hover=_inside(lay["next"], mx, my))
    if _inside(lay["close"], mx, my):
        theme.tooltip(screen, list(CLOSE_TIP), lay["close"][0], lay["close"][1] + lay["close"][3] + 6, 320, avoid=lay["box"])
