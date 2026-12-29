"""L'onglet LES NOMBRES de l'ecran des savoirs (numbers.py).

A gauche, la BASE de la civilisation : quatre cartes (dix, douze, vingt,
soixante), leur avantage, le bouton pour la choisir (deux clics : le choix
est definitif, ou presque : une reforme coute cher) ; dessous, les
CALCULATEURS (equipes, points par mois, gages).
A droite, les OPERATIONS que la civilisation connait (+ au depart, puis
celles que trouvent les calculateurs), leur effet ; la numeration de
position viendra a un autre age.
"""

from __future__ import annotations

import pygame

from src.kora import francais
from src.kora import fenetres, learning, money, numbers, tech, theme
from src.kora.theme import C, _gradient_card
# La mise en page de l'onglet (pure) : layout.py.
from src.kora.layout import numbers_items as items, page_layout  # noqa: F401

GREEN = (178, 205, 140)


def _hover(rect, mx, my) -> bool:
    x, y, w, h = rect
    return x <= mx <= x + w and y <= my <= y + h


def _card(screen, rect, top, bot, edge) -> None:
    x, y, w, h = (int(v) for v in rect)
    screen.blit(_gradient_card(w, h, top, bot, 6), (x, y))
    pygame.draw.rect(screen, edge, (x, y, w, h), 1, border_radius=6)


def draw(r, state, lay: dict, ui: dict | None) -> None:
    ui = ui if ui is not None else {}
    screen = r.screen
    tid = state.viewer
    data = numbers.page(state, tid)
    if not data:
        return
    page = lay["numbers"]
    mx, my = fenetres.pointer()
    tips = []
    lx, ly, lw, _lh = page["left"]
    rx, ry, rw, _rh = page["right"]
    # --- la base ---------------------------------------------------------------
    theme.title(screen, "La base des nombres", lx, ly, "h2", C.ocre_jaune, 0)
    if not data["numbers"]:
        sub = f"{learning.il_faut(state, 'nombres', tid)} (âge des villages) pour choisir sa base."
    elif not data["base"]:
        sub = "Choisissez-la une fois pour toutes : la changer plus tard est une lourde réforme."
    elif data["reform_weeks"]:
        sub = f"Réforme en cours : encore {francais.nombre(data['reform_weeks'], 'semaine')} sans l'avantage de la base."
    else:
        sub = f"Changer : une réforme ({numbers.REFORM_PRESTIGE} de prestige, trois ans sans l'avantage, une fois tous les 30 ans)."
    theme.text(screen, sub, "mini", C.cendre, (lx, ly + 30), lw)
    # La base est une LOI : elle se choisit dans l'ecran du pays (Pays, Lois).
    cards = [page["bases"][b]["card"] for b in numbers.BASE_ORDER]
    x0, y0 = cards[0][0], cards[0][1]
    x1 = max(c[0] + c[2] for c in cards)
    y1 = max(c[1] + c[3] for c in cards)
    card = (x0, y0, x1 - x0, y1 - y0)
    base = data["base"]
    edge = C.ocre_jaune if base else C.bois
    _card(screen, card, (52, 40, 26) if base else (36, 28, 22), (36, 27, 18) if base else (26, 20, 16), edge)
    btn = page["bases"][numbers.BASE_ORDER[0]]["btn"]
    if base:
        big = theme.font("chiffre_grand").render(str(base), True, edge)
        screen.blit(big, (x0 + 14, y0 + 12))
        tx = x0 + 24 + big.get_width()
        name, about, _eff = numbers.BASES[base]
        theme.text(screen, f"Votre base : {name.lower()}", "petit_gras", C.os, (tx, y0 + 10), btn[0] - tx - 10)
        yy = y0 + 32
        theme.text(screen, about, "mini", C.lin, (tx, yy), card[2] - (tx - x0) - 12)
        yy += 18
        for line in tech.lines_for(state.tribes.get(state.viewer), tech.math_effect(f"base:{base}")):
            theme.text(screen, line, "mini", GREEN, (tx, yy), card[2] - (tx - x0) - 12)
            yy += 16
    else:
        tx = x0 + 14
        theme.text(screen, "Pas encore de base", "petit_gras", C.os, (tx, y0 + 10), btn[0] - tx - 10)
        yy = y0 + 32
        # Chaque base entiere, a la ligne s'il le faut (2026-12-08, le
        # testeur : « Grain perdu au grenier (rats… » coupe, la carte vide
        # dessous) ; a cote du bouton, la place jusqu'a lui.
        page["base_lines"] = []
        for b in numbers.BASE_ORDER:
            name, _about, _eff = numbers.BASES[b]
            eff = " · ".join(tech.lines_for(state.tribes.get(state.viewer), tech.math_effect(f"base:{b}")))
            room = (btn[0] - tx - 10) if yy < btn[1] + btn[3] else card[2] - 28
            parts = theme.lines(screen, f"{name} : {eff}", "mini", C.lin, (tx, yy), room, 3, 17)
            page["base_lines"].append((b, parts, (tx, yy, room, 17 * len(parts))))
            yy += 17 * len(parts) + 2
    theme.text(screen, "La base des nombres est une loi du pays : elle se choisit, ou se réforme, dans l'écran Pays, onglet Lois [N].", "mini", C.cendre, (x0 + 14, y1 - 22), card[2] - 28)
    hover = _hover(btn, mx, my)
    on = bool(data["numbers"])
    theme.button(screen, btn, "Pays : les lois [N]", "principal" if on and not base else "second", on, hover and on)
    # --- les calculateurs ------------------------------------------------------
    cx, cy, cw, ch = page["calc"]
    _card(screen, page["calc"], (40, 31, 24), (28, 21, 16), C.bois)
    screen.blit(theme.icon("abaque", 34, C.ocre_jaune), (cx + 12, cy + 12))
    tx = cx + 58
    theme.text(screen, "Les calculateurs", "petit_gras", C.os, (tx, cy + 8), cw - 70)
    if not data["numbers"]:
        rows = [(f"Un métier du village. {learning.il_faut(state, 'nombres', tid)}.", C.cendre)]
    else:
        n, pts = data["teams"], data["points"]
        rows = [
            (f"{n} équipe{'s' if n > 1 else ''} au travail · {_num(pts)} points de calcul par mois", C.lin if n else C.alerte),
            ("Mettez-les au travail dans un village (page Métiers)." if not n else "Ils cherchent la prochaine opération.", C.cendre),
        ]
        paid = money.wage_mult(state, tid, "calcul")
        if paid > 1.0:
            rows.append(("Gages payés : +25 % de points", C.bon))
        elif paid < 1.0:
            rows.append(("Gages promis et pas payés : -10 % de points", C.mauvais))
        elif money.has_money(state, tid):
            rows.append(("Payer leurs gages (Trésor) : +25 % de points", C.cendre))
        if data["goal"]:
            rows.append((f"Prochaine opération : {_num(data['progress'])} / {data['goal']} points", C.ocre_jaune))
    yy = cy + 32
    for text, col in rows:
        if yy + 16 > cy + ch:
            break
        theme.text(screen, text, "mini", col, (tx, yy), cw - 70)
        yy += 17
    # --- les operations --------------------------------------------------------
    theme.title(screen, "Les opérations de la civilisation", rx, ry, "h2", C.ocre_jaune, 0)
    known = sum(1 for o in data["ops"] if o["state"] == "connue")
    theme.text(screen, f"{known} sur {len(data['ops'])} connues · les calculateurs trouvent les suivantes", "mini", C.cendre, (rx, ry + 30), rw)
    for op in data["ops"]:
        rect = page["ops"][op["id"]]
        st = op["state"]
        if st == "connue":
            top, bot, edge, sign_c = (72, 54, 30), (48, 35, 21), C.ocre_jaune, C.ocre_jaune
        elif st == "en_cours":
            top, bot, edge, sign_c = (92, 52, 26), (60, 33, 18), C.braise, C.braise
        else:
            top, bot, edge, sign_c = (30, 24, 19), (22, 17, 13), (66, 52, 40), C.cendre
        _card(screen, rect, top, bot, edge)
        x, y, w, h = rect
        sign = theme.font("chiffre_grand").render(op["sign"], True, sign_c)
        screen.blit(sign, (x + 24 - sign.get_width() // 2, y + (h - sign.get_height()) // 2))
        tx = x + 52
        status = {"connue": "Connue", "en_cours": "En cours", "a_trouver": "À trouver"}[st]
        if st == "en_cours" and op["cost"]:
            status += f" · {_num(data['progress'])}/{op['cost']} points"
        elif st == "a_trouver" and op["cost"]:
            status += f" · {op['cost']} points"
        stw = theme.font("mini").size(status)[0]
        theme.text(screen, status, "mini", edge if st != "a_trouver" else C.cendre, (x + w - stw - 10, y + 6))
        theme.text(screen, op["name"], "petit_gras", C.os if st != "a_trouver" else C.lin, (tx, y + 4), w - 72 - stw)
        eff = tech.lines_for(state.tribes.get(state.viewer), tech.math_effect(op["effect"]))
        yy = y + 24
        if h >= 66:
            theme.text(screen, op["text"], "mini", C.lin if st != "a_trouver" else C.cendre, (tx, yy), w - 62)
            yy += 17
        theme.text(screen, " · ".join(eff), "mini", GREEN if st == "connue" else (130, 140, 110), (tx, yy), w - 62)
        if st == "en_cours" and op["cost"]:
            theme.bar(screen, (tx, y + h - 8, w - 62, 4), data["progress"] / op["cost"], C.braise)
        if _hover(rect, mx, my):
            tips.append(([(f"{op['name']} ({op['sign']})", C.os, "petit_gras"), (op["text"], C.lin)] + [(e, GREEN) for e in eff], rect))
    x, y, w, h = page["later"]
    _card(screen, page["later"], (26, 21, 17), (20, 16, 12), (58, 46, 36))
    sign = theme.font("chiffre_grand").render("0", True, (92, 80, 68))
    screen.blit(sign, (x + 24 - sign.get_width() // 2, y + (h - sign.get_height()) // 2))
    theme.text(screen, "Numération de position", "petit_gras", C.cendre, (x + 52, y + 4), w - 62)
    theme.text(screen, "Un autre âge : le chiffre vaut selon sa place, et le zéro.", "mini", (110, 98, 84), (x + 52, y + 24), w - 62)
    for lines, avoid in tips:
        theme.tooltip(screen, lines, mx + 14, my + 16, 380, avoid=avoid)


def _num(v: float) -> str:
    return f"{v:.1f}".replace(".", ",") if v < 10 else f"{v:.0f}"
