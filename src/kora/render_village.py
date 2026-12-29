"""Fenetres du village et des batailles, dans le style de l'ecran des
savoirs (cadre dore, cartes en degrade, graphes) :
  - "Fonder un village" : le lieu, ce qui change, le serment (un choix) ;
  - l'ecran du village : tuiles, terres (petite carte, recoltes), batiments,
    guerriers ;
  - le rapport de bataille : les deux camps, le moral passe par passe.
Les *_layout sont des fonctions pures (tests) ; le reste dessine.
"""

from __future__ import annotations

import math

import pygame
import pygame.gfxdraw

from src.kora import annees, arbre_lu, fenetres, francais, learning
from src.kora import (
    points,
    render_batiments,
    battle,
    chiefdom,
    decisions,
    diplo,
    familles,
    goods,
    grain,
    numbers,
    objectifs,
    places,
    population as _pop,
    population,
    production,
    tech,
    theme,
    units,
    units as _units,
    villages,
)
from src.kora.look import country_color
from src.kora.peoples import color_of
from src.kora.layout import HUD_HEIGHT, backdrop_rect, fight_panel_hit
from src.kora.render_tech import (
    BAD,
    GOLD,
    GOLD_DEEP,
    GOLD_DIM,
    GOOD,
    INK,
    NOTE,
    SOFT,
    _aacircle,
    _button,
    _check,
    _cross,
    _fit,
    _tick,
    _wrap,
)
from src.kora.theme import C, _gradient_card, _lerp
from src.kora.battle import band_force
from src.kora.bands import stock_max
from src.kora import troupes
from src.kora import batiments
from src.kora.render_batiments import shown_works
from src.kora import ravage, siege

WARN = C.alerte
CARD = {
    "bati": ((86, 70, 38), (54, 43, 24), (217, 164, 65), (239, 228, 204)),
    "chantier": ((86, 50, 26), (58, 32, 18), (242, 160, 61), (239, 228, 204)),
    "possible": ((30, 58, 54), (20, 40, 37), (157, 191, 110), (239, 228, 204)),
    "attente": ((55, 42, 31), (39, 30, 23), (120, 101, 81), (208, 191, 161)),
    "verrouille": ((37, 28, 21), (27, 21, 16), (80, 60, 42), (134, 119, 103)),
}
STATUS_LABEL = {"bati": "Bâti", "chantier": "En chantier", "possible": "Possible", "attente": "Pas encore", "verrouille": "Verrouillé"}


def _fonts(r):
    return theme.font("h1"), theme.font("h3")


def _hover(rect, mx, my) -> bool:
    x, y, w, h = rect
    return x <= mx <= x + w and y <= my <= y + h


def _dim(r) -> None:
    theme.veil(r.screen, 150)


def _frame(r, rect) -> None:
    """Les fenetres solennelles (village, fondation, bataille) : la pierre."""
    theme.panel(r.screen, rect, "pierre")


def _plain_button(r, rect, label: str, hover: bool, font=None) -> None:
    """Bouton second de la charte (annuler, fermer)."""
    theme.button(r.screen, rect, label, "second", True, hover, role="bouton" if rect[3] >= 30 else "bouton_petit")


def _section(r, x, y, w, title) -> int:
    """Un titre de section : celui de la charte (theme.section)."""
    return theme.section(r.screen, title, x, y, w)


# --- dessins : batiments et serments ---------------------------------------------------


def glyph(surf, key: str, color, s: int) -> None:
    c = s // 2
    w = max(2, s // 10)
    line = pygame.draw.line
    poly = pygame.draw.polygon
    if key in ("palissade", "pieux"):
        for k in range(5):
            x = s * (0.14 + 0.18 * k)
            poly(surf, color, [(x - s * 0.06, s * 0.9), (x - s * 0.06, s * 0.3), (x, s * 0.14), (x + s * 0.06, s * 0.3), (x + s * 0.06, s * 0.9)])
        line(surf, color, (s * 0.06, s * 0.55), (s * 0.94, s * 0.55), w)
    elif key == "grenier":
        poly(surf, color, [(s * 0.14, s * 0.42), (c, s * 0.1), (s * 0.86, s * 0.42)])
        pygame.draw.rect(surf, color, (s * 0.24, s * 0.42, s * 0.52, s * 0.3), w)
        for x in (0.3, 0.5, 0.7):
            line(surf, color, (s * x, s * 0.72), (s * x, s * 0.92), w)
    elif key == "puits":
        pygame.draw.ellipse(surf, color, (s * 0.18, s * 0.5, s * 0.64, s * 0.36), w)
        line(surf, color, (s * 0.24, s * 0.66), (s * 0.24, s * 0.2), w)
        line(surf, color, (s * 0.76, s * 0.66), (s * 0.76, s * 0.2), w)
        line(surf, color, (s * 0.16, s * 0.2), (s * 0.84, s * 0.2), w)
        line(surf, color, (c, s * 0.2), (c, s * 0.46), 1)
    elif key == "maison_longue":
        poly(surf, color, [(s * 0.06, s * 0.52), (s * 0.28, s * 0.22), (s * 0.72, s * 0.22), (s * 0.94, s * 0.52)])
        pygame.draw.rect(surf, color, (s * 0.12, s * 0.52, s * 0.76, s * 0.34), w)
        pygame.draw.rect(surf, color, (s * 0.44, s * 0.64, s * 0.12, s * 0.22))
    elif key == "enclos":
        for x in (0.12, 0.37, 0.63, 0.88):
            line(surf, color, (s * x, s * 0.3), (s * x, s * 0.88), w)
        line(surf, color, (s * 0.08, s * 0.45), (s * 0.92, s * 0.45), w)
        line(surf, color, (s * 0.08, s * 0.7), (s * 0.92, s * 0.7), w)
    elif key == "guerriers":
        line(surf, color, (s * 0.18, s * 0.9), (s * 0.78, s * 0.1), w)
        poly(surf, color, [(s * 0.78, s * 0.04), (s * 0.9, s * 0.2), (s * 0.7, s * 0.18)])
        poly(surf, color, [(s * 0.26, s * 0.32), (s * 0.7, s * 0.32), (s * 0.68, s * 0.62), (s * 0.48, s * 0.86), (s * 0.28, s * 0.62)], w)
    elif key == "tour":
        pygame.draw.rect(surf, color, (s * 0.34, s * 0.3, s * 0.32, s * 0.6), w)
        poly(surf, color, [(s * 0.24, s * 0.3), (c, s * 0.06), (s * 0.76, s * 0.3)])
        line(surf, color, (s * 0.34, s * 0.9), (s * 0.18, s * 0.96), w)
        line(surf, color, (s * 0.66, s * 0.9), (s * 0.82, s * 0.96), w)
    elif key == "autel":
        pygame.draw.rect(surf, color, (s * 0.16, s * 0.6, s * 0.68, s * 0.14))
        pygame.draw.rect(surf, color, (s * 0.24, s * 0.74, s * 0.12, s * 0.18))
        pygame.draw.rect(surf, color, (s * 0.64, s * 0.74, s * 0.12, s * 0.18))
        poly(surf, color, [(c, s * 0.1), (s * 0.66, s * 0.38), (s * 0.6, s * 0.56), (s * 0.4, s * 0.56), (s * 0.34, s * 0.38)])
    elif key == "pierre":
        poly(surf, color, [(s * 0.36, s * 0.92), (s * 0.32, s * 0.2), (c, s * 0.06), (s * 0.66, s * 0.22), (s * 0.64, s * 0.92)])
        line(surf, color, (s * 0.12, s * 0.92), (s * 0.88, s * 0.92), w)
    elif key == "champs":
        line(surf, color, (c, s * 0.92), (c, s * 0.18), w)
        for k in range(3):
            y = s * (0.3 + 0.18 * k)
            pygame.draw.ellipse(surf, color, (c - s * 0.3, y, s * 0.26, s * 0.14))
            pygame.draw.ellipse(surf, color, (c + s * 0.04, y, s * 0.26, s * 0.14))
    elif key == "feu":
        poly(surf, color, [(c, s * 0.06), (s * 0.78, s * 0.5), (s * 0.7, s * 0.78), (c, s * 0.9), (s * 0.3, s * 0.78), (s * 0.22, s * 0.5)])
    elif key == "potiers":
        poly(surf, color, [(s * 0.36, s * 0.1), (s * 0.64, s * 0.1), (s * 0.58, s * 0.26), (s * 0.8, s * 0.5), (s * 0.66, s * 0.9), (s * 0.34, s * 0.9), (s * 0.2, s * 0.5), (s * 0.42, s * 0.26)])
    elif key == "sauniers":
        for x0, y0 in ((0.3, 0.62), (0.55, 0.5), (0.72, 0.68)):
            poly(surf, color, [(s * x0, s * (y0 - 0.26)), (s * (x0 + 0.14), s * y0), (s * x0, s * (y0 + 0.26)), (s * (x0 - 0.14), s * y0)])
    elif key == "tisserands":
        pygame.draw.circle(surf, color, (c, int(s * 0.44)), int(s * 0.3), w)
        line(surf, color, (s * 0.26, s * 0.3), (s * 0.74, s * 0.58), 1)
        line(surf, color, (s * 0.24, s * 0.46), (s * 0.76, s * 0.42), 1)
        line(surf, color, (c, s * 0.74), (c, s * 0.94), w)
    elif key == "tailleurs":
        line(surf, color, (s * 0.24, s * 0.92), (s * 0.66, s * 0.2), w + 1)
        poly(surf, color, [(s * 0.52, s * 0.08), (s * 0.9, s * 0.2), (s * 0.84, s * 0.46), (s * 0.58, s * 0.34)])
    elif key == "pecheurs":
        pygame.draw.ellipse(surf, color, (s * 0.1, s * 0.34, s * 0.6, s * 0.32))
        poly(surf, color, [(s * 0.66, s * 0.5), (s * 0.92, s * 0.3), (s * 0.92, s * 0.7)])
    elif key == "pelletiers":
        # Une peau tendue.
        poly(surf, color, [(s * 0.3, s * 0.1), (s * 0.7, s * 0.1), (s * 0.66, s * 0.3), (s * 0.9, s * 0.4), (s * 0.72, s * 0.56), (s * 0.8, s * 0.9),
                           (c, s * 0.76), (s * 0.2, s * 0.9), (s * 0.28, s * 0.56), (s * 0.1, s * 0.4), (s * 0.34, s * 0.3)])
    elif key == "atelier":
        # Un marteau et un pot.
        line(surf, color, (s * 0.16, s * 0.86), (s * 0.5, s * 0.42), w + 1)
        pygame.draw.rect(surf, color, (s * 0.4, s * 0.16, s * 0.3, s * 0.2))
        pygame.draw.ellipse(surf, color, (s * 0.56, s * 0.52, s * 0.32, s * 0.36), w)
    elif key == "place":
        # Deux paniers sous un auvent.
        poly(surf, color, [(s * 0.08, s * 0.4), (c, s * 0.12), (s * 0.92, s * 0.4)])
        pygame.draw.rect(surf, color, (s * 0.16, s * 0.56, s * 0.26, s * 0.3), w)
        pygame.draw.rect(surf, color, (s * 0.58, s * 0.56, s * 0.26, s * 0.3), w)
    elif key == "monument":
        # Un dolmen : deux pierres debout, une table, un tertre.
        pygame.draw.rect(surf, color, (s * 0.24, s * 0.36, s * 0.14, s * 0.46))
        pygame.draw.rect(surf, color, (s * 0.62, s * 0.36, s * 0.14, s * 0.46))
        poly(surf, color, [(s * 0.12, s * 0.36), (s * 0.18, s * 0.2), (s * 0.84, s * 0.16), (s * 0.9, s * 0.32)])
        line(surf, color, (s * 0.06, s * 0.9), (s * 0.94, s * 0.9), w)
    elif key == "calculateurs":
        # Un boulier : un cadre, trois tiges, des perles.
        pygame.draw.rect(surf, color, (s * 0.1, s * 0.14, s * 0.8, s * 0.72), w)
        for k, beads in enumerate((2, 3, 1)):
            y = s * (0.32 + 0.18 * k)
            line(surf, color, (s * 0.14, y), (s * 0.86, y), 1)
            for b in range(beads):
                pygame.draw.circle(surf, color, (int(s * (0.24 + 0.14 * b)), int(y)), max(2, s // 12))
    elif key == "mineurs":
        # Un pic et un lingot.
        line(surf, color, (s * 0.18, s * 0.88), (s * 0.6, s * 0.3), w + 1)
        pygame.draw.arc(surf, color, (s * 0.3, s * 0.06, s * 0.6, s * 0.5), math.pi * 0.15, math.pi * 0.95, w + 1)
        poly(surf, color, [(s * 0.56, s * 0.9), (s * 0.66, s * 0.7), (s * 0.94, s * 0.7), (s * 0.94, s * 0.9)])
    elif key == "bucherons":
        # Une hache plantee dans une bille de bois.
        pygame.draw.rect(surf, color, (s * 0.1, s * 0.62, s * 0.8, s * 0.24), w)
        line(surf, color, (s * 0.3, s * 0.62), (s * 0.62, s * 0.12), w + 1)
        poly(surf, color, [(s * 0.5, s * 0.1), (s * 0.78, s * 0.16), (s * 0.7, s * 0.36), (s * 0.56, s * 0.3)])
    elif key == "teinturiers":
        # Un pot et une main peinte.
        pygame.draw.ellipse(surf, color, (s * 0.12, s * 0.5, s * 0.36, s * 0.4), w)
        for k in range(4):
            x = s * (0.56 + 0.09 * k)
            line(surf, color, (x, s * 0.5), (x, s * 0.16 + 0.03 * s * abs(k - 1.5)), w)
        pygame.draw.ellipse(surf, color, (s * 0.52, s * 0.46, s * 0.4, s * 0.36))
    elif key == "obsidiennes":
        # Une lame noire, longue et fine.
        poly(surf, color, [(s * 0.2, s * 0.86), (s * 0.66, s * 0.12), (s * 0.8, s * 0.2), (s * 0.34, s * 0.9)])
        line(surf, color, (s * 0.14, s * 0.92), (s * 0.3, s * 0.82), w + 1)
    elif key == "ambriers":
        # Un collier de perles.
        pygame.draw.arc(surf, color, (s * 0.14, s * 0.06, s * 0.72, s * 0.72), math.pi * 1.1, math.pi * 1.9, w)
        for k in range(5):
            a = math.pi * (1.15 + 0.175 * k)
            pygame.draw.circle(surf, color, (int(c + s * 0.36 * math.cos(a)), int(s * 0.42 - s * 0.36 * math.sin(a))), max(2, s // 10))
    elif key == "fondeurs":
        # Un marteau sur une enclume de pierre.
        poly(surf, color, [(s * 0.12, s * 0.7), (s * 0.88, s * 0.7), (s * 0.76, s * 0.9), (s * 0.24, s * 0.9)])
        line(surf, color, (s * 0.3, s * 0.12), (s * 0.62, s * 0.56), w + 1)
        pygame.draw.rect(surf, color, (s * 0.16, s * 0.08, s * 0.3, s * 0.16))
    else:
        pygame.draw.circle(surf, color, (c, c), s // 3, w)


def medal(key: str, edge, fill, radius: int) -> pygame.Surface:
    d = radius * 2 + 2
    surf = pygame.Surface((d, d), pygame.SRCALPHA)
    pygame.gfxdraw.filled_circle(surf, radius, radius, radius, _lerp(fill, (0, 0, 0), 0.35) + (255,))
    pygame.gfxdraw.aacircle(surf, radius, radius, radius, edge + (255,))
    s = int(radius * 1.2)
    icon = pygame.Surface((s, s), pygame.SRCALPHA)
    glyph(icon, key, edge + (255,), s)
    surf.blit(icon, (radius - s // 2 + 1, radius - s // 2 + 1))
    return surf


# --- fonder un village -----------------------------------------------------------------


def found_layout(width: int, height: int) -> dict:
    bw = min(940, width - 60)
    bh = min(600, height - HUD_HEIGHT - 30)
    bx = (width - bw) // 2
    by = HUD_HEIGHT + max(10, (height - HUD_HEIGHT - bh) // 2)
    left_w = int(bw * 0.40)
    right_x = bx + 24 + left_w + 18
    right_w = bx + bw - 24 - right_x
    top = by + 108
    card_w = (right_w - 12) // 2
    card_h = 150
    oaths = {}
    for i, oid in enumerate(villages.OATH_ORDER):
        col, row = i % 2, i // 2
        oaths[oid] = (right_x + col * (card_w + 12), top + 24 + row * (card_h + 10), card_w, card_h)
    ok = (bx + bw - 24 - 250, by + bh - 52, 250, 34)
    cancel = (ok[0] - 12 - 160, by + bh - 52, 160, 34)
    return {
        "box": (bx, by, bw, bh),
        "left": (bx + 24, top, left_w, bh - (top - by) - 70),
        "right": (right_x, top, right_w, 24 + 2 * (card_h + 10)),
        "oaths": oaths,
        "ok": ok,
        "cancel": cancel,
    }


def found_hit(lay: dict, mx: int, my: int):
    if not lay:
        return None
    for oid, rect in lay["oaths"].items():
        if _hover(rect, mx, my):
            return f"oath:{oid}"
    if _hover(lay["ok"], mx, my):
        return "found_ok"
    if _hover(lay["cancel"], mx, my):
        return "found_cancel"
    if _hover(lay["box"], mx, my):
        return "panel"
    return None


def draw_found(r, state, ui) -> None:
    band = state.bands.get(ui.get("found"))
    if band is None:
        r.found_hits = {}
        return
    w, h = r.screen.get_size()
    lay = found_layout(w, h)
    lay = fenetres.place(r, f"found:{band.id}", lay, hit=lambda x, y: found_hit(r.found_hits, x, y), bar=fenetres.title_bar(16))
    r.found_hits = lay
    title_font, head_font = _fonts(r)
    info = villages.found_preview(state, band.id)
    _dim(r)
    _frame(r, lay["box"])
    bx, by, bw, bh = lay["box"]
    screen = r.screen
    mx, my = fenetres.pointer()
    screen.blit(title_font.render("Fonder un village", True, GOLD), (bx + 24, by + 16))
    screen.blit(r.small.render("Un tournant : votre peuple cesse d'errer. On ne revient pas en arrière sans tout perdre.", True, SOFT), (bx + 26, by + 50))
    name_s = head_font.render(f"{info['name']}", True, INK)
    screen.blit(r.tiny.render("NOM DU VILLAGE", True, GOLD_DIM), (bx + 26, by + 76))
    screen.blit(name_s, (bx + 140, by + 72))
    count = f"Villages : {info['villages']}/{info['villages_max']}  ·  {info['population']} personnes s'installent"
    cs = r.tiny.render(count, True, NOTE)
    screen.blit(cs, (bx + bw - 26 - cs.get_width(), by + 78))
    # A gauche : le lieu, ce qui change.
    x, y, lw, lh = lay["left"]
    y = _section(r, x, y, lw, "LE LIEU")
    rows = [
        (f"Champs : {info['fields']} sur les {info['fields_max']} voulus  ·  fertilité {100 * info['fertility']:.0f} %", SOFT),
        (
            ("Première récolte : l'an prochain" if info["next_year"] else "Première récolte : cette année")
            + f", dans environ {info['harvest_in']} sem. : environ {info['harvest']:.0f} vivres"
            + (" (semailles d'été, tardives : moitié moins)" if info["late_sow"] else "" if info["sow_now"] else " (rien n'est semé avant le printemps)")
            + f"  ·  semences {100 * info['seed_ratio']:.0f} %",
            SOFT,
        ),
    ]
    if info["resources"]:
        rows.append(("Autour : " + ", ".join(info["resources"]), SOFT))
    for text, color in rows:
        for part in _wrap(r.tiny, text, lw):
            screen.blit(r.tiny.render(part, True, color), (x, y))
            y += 16
    for risk in info["risks"]:
        for k, part in enumerate(_wrap(r.tiny, risk, lw - 16)):
            if k == 0:
                _cross(screen, x + 5, y + 7, 3)
            screen.blit(r.tiny.render(part, True, WARN), (x + 14, y))
            y += 16
    y += 8
    y = _section(r, x, y, lw, "CE QUI CHANGE")
    gains = [
        "Des champs sur les meilleures terres alentour, semés au printemps",
        f"Un grenier : {villages.STORE_WEEKS} semaines de réserve de plus",
        # La regle elle-meme (2026-12-22, joue : « x1,4 », le nombre d'avant
        # les ages).
        f"Plus de naissances (x{population.BIRTHS_VILLAGE / population.BIRTHS_NOMAD:.1f})".replace(".", ","),
        "Des bâtiments à construire au village",
        "Des guerriers à lever : les premières armées",
    ]
    costs = [
        "Le village ne marche plus : il se défend sur place",
        "Le grain attire les pillards",
        # Ce qu'on perd vraiment en se fixant (2026-12-21, le testeur : rien ne
        # disait que les clans partiraient) ; seul clan : les fievres.
        "Vos clans nomades s'éloigneront, puis partiront" if info["clans"] else "Les fièvres guettent les gros villages",
    ]
    for text in gains:
        for k, part in enumerate(_wrap(r.tiny, text, lw - 16)):
            if k == 0:
                _tick(screen, x + 6, y + 7)
            screen.blit(r.tiny.render(part, True, (178, 205, 140)), (x + 16, y))
            y += 16
    for text in costs:
        for k, part in enumerate(_wrap(r.tiny, text, lw - 16)):
            if k == 0:
                _cross(screen, x + 6, y + 7, 3)
            screen.blit(r.tiny.render(part, True, (226, 160, 140)), (x + 16, y))
            y += 16
    # A droite : le serment.
    rx, ry, rw, _rh = lay["right"]
    _section(r, rx, ry, rw, "LE SERMENT DE FONDATION  ·  un choix pour toujours")
    pick = ui.get("found_oath")
    for oid, rect in lay["oaths"].items():
        oath = villages.OATHS[oid]
        cx, cy, cw, ch = rect
        on = oid == pick
        hover = _hover(rect, mx, my)
        top, bot, edge, text_c = CARD["bati" if on else ("possible" if hover else "attente")]
        if on:
            glow = pygame.Surface((cw + 12, ch + 12), pygame.SRCALPHA)
            pygame.draw.rect(glow, edge + (70,), (0, 0, cw + 12, ch + 12), border_radius=10)
            screen.blit(glow, (cx - 6, cy - 6))
        screen.blit(_gradient_card(cw, ch, top, bot, 6), (cx, cy))
        pygame.draw.rect(screen, (239, 228, 204) if on else edge, rect, 2 if on or hover else 1, border_radius=6)
        screen.blit(medal(oid, edge, top, 15), (cx + 8, cy + 8))
        theme.text(screen, oath.name, r.small, text_c, (cx + 46, cy + 14), cw - 56)
        yy = cy + 40
        yy += 16 * len(theme.lines(screen, oath.text, r.tiny, SOFT, (cx + 10, yy), cw - 18, 3, 16))
        yy += 4
        for eff in oath.lines:
            pygame.draw.polygon(screen, (178, 205, 140), [(cx + 12, yy + 3), (cx + 18, yy + 7), (cx + 12, yy + 11)])
            yy += 16 * len(theme.lines(screen, eff, r.tiny, (178, 205, 140), (cx + 22, yy), cw - 32, 2, 16))
        if on:
            _check(screen, cx + cw - 10, cy + 10, GOLD)
    # Le premier village : un age commence.
    by2 = lay["right"][1] + lay["right"][3] + 6
    if info["first"]:
        band_rect = (rx, by2, rw, 50)
        screen.blit(_gradient_card(rw, 50, (70, 52, 26), (40, 30, 16), 6), (rx, by2))
        pygame.draw.rect(screen, GOLD, band_rect, 1, border_radius=6)
        screen.blit(r.small.render("PREMIER VILLAGE : l'âge des villages commence", True, GOLD), (rx + 12, by2 + 6))
        comes = info["chief_comes"]
        said = f"{comes[0]} vient y gouverner ; {comes[1]} mènera son ancienne bande" if comes else "vos villages pourront lever des troupes"
        theme.text(screen, f"+{villages.FIRST_VILLAGE_PRESTIGE} prestige  ·  {said}", r.tiny, INK, (rx + 12, by2 + 28), rw - 24)
    # Boutons.
    ok_on = pick in villages.OATHS
    _button(screen, head_font, lay["ok"], _fit(head_font, f"Fonder {info['name']}", lay["ok"][2] - 16), ok_on, ok_on and _hover(lay["ok"], mx, my))
    _plain_button(r, lay["cancel"], "Pas maintenant", _hover(lay["cancel"], mx, my))
    if not ok_on:
        hint = r.tiny.render("Choisissez d'abord le serment du village.", True, WARN)
        screen.blit(hint, (lay["cancel"][0] - hint.get_width() - 14, lay["ok"][1] + 10))


# --- l'ecran du village -----------------------------------------------------------------


PAGES = (("village", "Le village"), ("batiments", "Les bâtiments"), ("metiers", "Métiers et échanges"), ("chef", "Le chef et les familles"))
CHARGE_ORDER = ("grenier", "guerre", "echanges", "rites", "metiers")


def village_layout(width: int, height: int, n_armies: int = 0, page: str = "village") -> dict:
    bx = 12
    by = HUD_HEIGHT + 6
    bw = max(760, width - 66 - 24)
    bh = max(480, height - HUD_HEIGHT - 14)
    close = (bx + bw - 24 - 136, by + 16, 136, 28)
    # Onglets de l'ecran : le village, ses metiers et ses echanges.
    pages = {}
    px = bx + 24
    for key, _label in PAGES:
        pw = 150 if key in ("village", "batiments") else 210
        pages[key] = (px, by + 60, pw, 26)
        px += pw + 8
    tiles_y = by + 94
    n = 7
    tw = (bw - 48 - (n - 1) * 10) // n
    tiles = [(bx + 24 + i * (tw + 10), tiles_y, tw, 56) for i in range(n)]
    body_y = tiles_y + 56 + 14
    body_h = by + bh - 14 - body_y
    inner = bw - 48
    lw = int(inner * 0.29)
    mw = int(inner * 0.45)
    rw = inner - lw - mw - 32
    left = (bx + 24, body_y, lw, body_h)
    mid = (left[0] + lw + 16, body_y, mw, body_h)
    right = (mid[0] + mw + 16, body_y, rw, body_h)
    # La page du village : au milieu, ce qu'il a et ce que cela fait ; les
    # batiments ont leur page (render_batiments : la page Les batiments).
    today = (mid[0], body_y + 24, mw, body_h - 24 - 44)
    bgoto = (mid[0], body_y + body_h - 34, 260, 30)
    bpage = render_batiments.page_layout((bx + 24, body_y, inner, body_h))
    # Guerriers : la milice du village (une case par role : on ne choisit
    # pas), la taille de la levee, puis les troupes.
    type_w = (rw - 8) // 2
    types = {}
    for i, role in enumerate(_units.ROLES):
        types[role] = (right[0] + (i % 2) * (type_w + 8), body_y + 52 + (i // 2) * 28, type_w, 24)
    chip_w = (rw - 2 * 8) // 3
    chips = {key: (right[0] + i * (chip_w + 8), body_y + 118, chip_w, 24) for i, (key, _s, _l) in enumerate(troupes.LEVIES)}
    raise_ = (right[0], body_y + 190, rw, 30)
    rows = []
    y = raise_[1] + 84
    bw3 = (rw - 16 - 2 * 6) // 3
    for i in range(max(0, n_armies)):
        by3 = y + 38
        rows.append(
            {
                "row": (right[0], y, rw, 64),
                "see": (right[0] + 8, by3, bw3, 20),
                "reequip": (right[0] + 8 + bw3 + 6, by3, bw3, 20),
                "recall": (right[0] + 8 + 2 * (bw3 + 6), by3, bw3, 20),
            }
        )
        y += 70
    # Les champs en chiffres (la petite carte des terres est retiree : elle ne
    # montrait pas les vraies terres), puis le graphe des recoltes.
    mini = (left[0], body_y + 24, lw, 104)
    gy = mini[1] + mini[3] + 30
    graph = (left[0], gy, lw, max(80, body_y + body_h - gy - 26))
    # Page des metiers : une carte par metier a gauche ; reserve, bras et
    # echanges a droite.
    craft_w = int(inner * 0.58)
    crafts = {}
    # Treize metiers (0.20) : une colonne si les cartes restent lisibles,
    # sinon deux ; en petite fenetre, des cartes basses (une ligne de nom,
    # une d'etat).
    n_crafts = len(goods.CRAFT_ORDER)
    cols = 1 if (body_h - 24) // n_crafts >= 52 else 2
    per_col = -(-n_crafts // cols)
    gap = 6 if (body_h - 24) // per_col >= 54 else 4
    row_h = max(38, min(96, (body_h - 24) // per_col - gap))
    col_w = (craft_w - 8 * (cols - 1)) // cols
    for i, cid in enumerate(goods.CRAFT_ORDER):
        rx = bx + 24 + (i // per_col) * (col_w + 8)
        ry = body_y + 24 + (i % per_col) * (row_h + gap)
        by_ = ry + (10 if row_h >= 48 else (row_h - 22) // 2)
        plus = (rx + col_w - 12 - 26, by_, 26, 22)
        minus = (plus[0] - 8 - 44 - 8 - 26, by_, 26, 22)
        crafts[cid] = {"card": (rx, ry, col_w, row_h), "minus": minus, "plus": plus}
    stores = (bx + 24 + craft_w + 16, body_y, inner - craft_w - 16, body_h)
    trade_btn = (stores[0], stores[1] + stores[3] - 30, stores[2], 28)
    # Page du chef : le grenier et la levee a gauche, les familles a droite.
    chef_left = (bx + 24, body_y, int(inner * 0.38), body_h)
    chef_right = (chef_left[0] + chef_left[2] + 24, body_y, inner - chef_left[2] - 24, body_h)
    rates = {}
    for i, rate in enumerate((0, 10, 20, 30)):
        rates[rate] = (chef_left[0] + i * 70, body_y + 52, 62, 26)
    feast = (chef_left[0], body_y + 176, 240, 30)
    fam_h = max(84, min(110, (body_h - 30) // 4 - 8))
    fams = []
    for i in range(4):
        fy = body_y + 26 + i * (fam_h + 8)
        card = (chef_right[0], fy, chef_right[2], fam_h)
        cw = (chef_right[2] - 28 - 5 * 6) // 6
        charges = {c: (chef_right[0] + 14 + k * (cw + 6), fy + fam_h - 32, cw, 24) for k, c in enumerate(("",) + CHARGE_ORDER)}
        fams.append({"card": card, "charges": charges})
    return {
        "chef_left": chef_left,
        "chef_right": chef_right,
        "rates": rates,
        "feast": feast,
        "fams": fams,
        "trade_btn": trade_btn,
        "page": page,
        "pages": pages,
        "crafts": crafts,
        "stores": stores,
        "box": (bx, by, bw, bh),
        "close": close,
        "tiles": tiles,
        "left": left,
        "mid": mid,
        "right": right,
        "today": today,
        "bgoto": bgoto,
        "bpage": bpage,
        "chips": chips,
        "types": types,
        "raise": raise_,
        "armies": rows,
        "mini": mini,
        "graph": graph,
    }


def village_hit(lay: dict, mx: int, my: int, armies: list | None = None):
    if not lay:
        return None
    if _hover(lay["close"], mx, my):
        return "vclose"
    if lay.get("grain") and _hover(lay["tiles"][1], mx, my):
        # La tuile du grenier : acheter du grain, quand il se peut
        # (granary_view : jamais un clic qui ne mene qu'a un refus).
        return "vgrain"
    for key, rect in lay.get("pages", {}).items():
        if _hover(rect, mx, my):
            return f"vpage:{key}"
    if lay.get("page") == "chef":
        for rate, rect in lay["rates"].items():
            if _hover(rect, mx, my):
                return f"crate:{rate}"
        if _hover(lay["feast"], mx, my):
            return "cfeast"
        for i, fam in enumerate(lay["fams"]):
            for charge, rect in fam["charges"].items():
                if _hover(rect, mx, my):
                    return f"ccharge:{i}:{charge}"
        return "panel" if _hover(lay["box"], mx, my) else None
    if lay.get("page") == "batiments":
        hit = render_batiments.page_hit(lay["bpage"], mx, my)
        if hit is not None:
            return hit
        return "panel" if _hover(lay["box"], mx, my) else None
    if lay.get("page") == "metiers":
        if _hover(lay["trade_btn"], mx, my):
            return "vtrade"
        for cid, rects in lay["crafts"].items():
            if _hover(rects["minus"], mx, my):
                return f"vteam-:{cid}"
            if _hover(rects["plus"], mx, my):
                return f"vteam+:{cid}"
        return "panel" if _hover(lay["box"], mx, my) else None
    if _hover(lay["bgoto"], mx, my):
        return "vpage:batiments"
    for key, rect in lay["chips"].items():
        if _hover(rect, mx, my):
            return f"levy:{key}"
    if _hover(lay["raise"], mx, my):
        return "vraise"
    for i, row in enumerate(lay["armies"]):
        if armies is None or i >= len(armies):
            break
        if _hover(row["see"], mx, my):
            return f"vsee:{armies[i]}"
        if _hover(row["reequip"], mx, my):
            return f"vreequip:{armies[i]}"
        if _hover(row["recall"], mx, my):
            return f"vrecall:{armies[i]}"
    if _hover(lay["box"], mx, my):
        return "panel"
    return None


def _tile(r, rect, label, value, sub, color=INK) -> None:
    x, y, w, h = rect
    r.screen.blit(_gradient_card(w, h, (56, 43, 32), (35, 26, 20), 6), (x, y))
    pygame.draw.rect(r.screen, GOLD_DEEP, rect, 1, border_radius=6)
    r.screen.blit(r.tiny.render(label, True, GOLD_DIM), (x + 10, y + 5))
    theme.text(r.screen, value, r.font, color, (x + 10, y + 19), w - 18)
    if sub:
        theme.text(r.screen, sub, r.tiny, NOTE, (x + 10, y + 39), w - 18)


def draw_village(r, state, ui) -> None:
    site = state.sites.get(ui.get("village_open"))
    band = places.band_of(state, site) if site is not None and site.kind == "village" else None
    if band is None:
        r.village_hits = {}
        return
    armies = troupes.armies_of(state, site)
    w, h = r.screen.get_size()
    page = ui.get("village_page") or "village"
    lay = village_layout(w, h, len(armies), page)
    lay = fenetres.place(r, "screen:village", lay, hit=lambda x, y: village_hit(r.village_hits, x, y, r.village_armies))
    r.village_hits = lay
    r.village_armies = [a.id for a in armies]
    title_font, head_font = _fonts(r)
    screen = r.screen
    mx, my = fenetres.pointer()
    fenetres.backdrop(r, backdrop_rect(*r.screen.get_size()))
    _frame(r, lay["box"])
    bx, by, bw, bh = lay["box"]
    tribe = state.tribes[band.tribe_id]
    color = color_of(tribe)
    pygame.draw.rect(screen, color, (bx + 22, by + 18, 6, 34), border_radius=2)
    screen.blit(title_font.render(places.name(site), True, GOLD), (bx + 36, by + 12))
    oath = villages.OATHS.get(places.oath_of(site))
    sub = f"{places.rank_name(band.population)} {francais.du_peuple(tribe.name)}  ·  fondé en l'an {site.founded or '?'}"
    sub += f"  ·  serment : {oath.name}" if oath else "  ·  sans serment"
    screen.blit(r.tiny.render(sub, True, NOTE), (bx + 38, by + 42))
    _plain_button(r, lay["close"], "Fermer [Échap]", _hover(lay["close"], mx, my))
    # Tuiles.
    cap = stock_max(band, state)
    store = granary_view(state, site, band)
    crop = villages.expected_harvest(state, site, band)
    # L'annee de la region (annees) : la recolte attendue la compte, sa tuile
    # la dit a la place du sol.
    year = annees.kind(state, site.hex)
    crop_sub = (
        f"{len(site.data.fields)} champs · sol {100 * villages.soil_avg(site):.0f} %" if year == annees.ORDINAIRE
        else f"{annees.WORDS[year]} : {annees.percent(annees.CROP[year])}"
    )
    step, left = villages.next_step(state, site)
    warriors = sum(a.population for a in armies)
    defense = villages.defense_mult(state, band)
    lay["grain"] = store["buy"]
    tiles = (
        ("HABITANTS", f"{band.population}", f"logés {batiments.housing(site)} · terrain {batiments.used_space(site)}/{batiments.space(state, site)}", BAD if batiments.crowding(state, site, band) else INK),
        ("GRENIER", f"{band.stock:.0f} / {cap:.0f}", store["sub"], store["color"]),
        ("SEMENCES", f"{site.data.seed:.0f}", f"{step.split(' ')[0]} dans {left} sem.", INK),
        ("RÉCOLTE ATTENDUE", f"{crop:.0f}" if site.data.fields else "-", crop_sub, BAD if year == annees.TERRIBLE else WARN if year == annees.MAIGRE else INK),
        ("DÉFENSE", f"x{defense:.2f}".replace(".", ","), f"force {band_force(state, band):.0f} · {len(villages.defense_parts(state, band))} abri(s)", INK),
        ("GUERRIERS", f"{warriors}", f"troupes {troupes.companies_of(state, site)}/{troupes.army_cap(state, site)}", INK),
    )
    stab = villages.stability(state, site, band)
    tiles = tiles + (
        ("STABILITÉ", f"{stab:.0f}", villages.stability_word(stab), GOOD if stab >= 50 else WARN if stab >= villages.UNREST else BAD),
    )
    for rect, (label, value, sub_t, col) in zip(lay["tiles"], tiles):
        _tile(r, rect, label, value, sub_t, col)
    grain_rect = lay["tiles"][1]
    if store["buy"]:
        pygame.draw.rect(screen, GOLD, grain_rect, 2, border_radius=6)
    if _hover(grain_rect, mx, my):
        ui.setdefault("_vtips", []).append((store["rows"], mx, my))
    if _hover(lay["tiles"][0], mx, my):
        # Les familles du pays (familles.py) : combien a portee, et ce qui les
        # retient de rejoindre le village.
        rows = [(francais.nombre(band.population, "habitant"), INK)]
        for said in (familles.line(state, band), villages.fever_line(state, site, band)):
            if said:
                rows.append((said, SOFT))
        ui.setdefault("_vtips", []).append((rows, mx, my))
    stab_rect = lay["tiles"][-1]
    if _hover(stab_rect, mx, my):
        rows = [(f"Stabilité {stab:.0f} : {villages.stability_word(stab)}", INK)]
        for label, v in villages.stability_parts(state, site, band):
            if label != "Base":
                rows.append((f"{'+' if v >= 0 else ''}{v:.0f}  {label}", GOOD if v >= 0 else BAD))
        rows.append(("Stable : il grandit et se bat mieux. Sous 30 : des familles partent.", NOTE))
        ui.setdefault("_vtips", []).append((rows, mx, my))
    for key, label in PAGES:
        rect = lay["pages"][key]
        _page_tab(r, rect, label, key == page, _hover(rect, mx, my))
    if page == "metiers":
        _draw_crafts(r, state, site, band, lay, ui, head_font, mx, my)
        for tip in ui.pop("_vtips", []):
            _tip(r, *tip)
        return
    if page == "chef":
        _draw_chef(r, state, site, band, lay, ui, mx, my)
        for tip in ui.pop("_vtips", []):
            _tip(r, *tip)
        return
    if page == "batiments":
        tips = []
        render_batiments.draw_page(r, state, site, band, lay, ui, tips)
        for rows, tx, ty, avoid in tips:
            theme.tooltip(screen, rows, tx, ty, 380, avoid=avoid)
        for tip in ui.pop("_vtips", []):
            _tip(r, *tip)
        return
    _draw_lands(r, state, site, band, lay)
    _draw_buildings(r, state, site, band, lay, ui, head_font, mx, my)
    _draw_warriors(r, state, site, band, armies, lay, ui, mx, my)


RATE_TEXT = {
    0: "Rien pour le chef : les familles sont contentes, le grenier reste vide.",
    10: "La coutume : un peu pour les temps durs.",
    20: "Le chef s'enrichit : prestige et guerriers mieux nourris ; la stabilité baisse, les familles grondent.",
    30: "L'accaparement : beaucoup de prestige, mais la révolte guette.",
}


def _draw_chef(r, state, site, band, lay, ui, mx, my) -> None:
    """La chefferie (chiefdom.py) : le prelevement et le grenier du chef, la
    fete, les gens du village, les tributaires ; les familles et leurs
    charges."""
    tid = band.tribe_id
    tribe = state.tribes[tid]
    lx, ly, lw, lh = lay["chef_left"]
    yy = _section(r, lx, ly, lw, "LE GRENIER DU CHEF")
    theme.text(r.screen, "Ce que le chef prélève sur chaque récolte :", "mini", C.lin, (lx, yy), lw)
    for rate, rect in lay["rates"].items():
        on = tribe.levy_rate == rate
        theme.button(r.screen, rect, f"{rate} %", "principal" if on else "second", True, _hover(rect, mx, my) and not on, active=on)
        if _hover(rect, mx, my):
            ui.setdefault("_vtips", []).append(([(f"Prélever {rate} %", INK), (RATE_TEXT[rate], SOFT)], mx, my, rect))
    yy = lay["rates"][0][1] + 36
    theme.text(r.screen, f"{tribe.granary:.0f} vivres au grenier du chef", "h3", C.os, (lx, yy), lw)
    yy += 26
    for line in ("Il nourrit les villages en disette, paie les vivres des troupes", "levées et le grand monument, et les fêtes."):
        theme.text(r.screen, line, "mini", C.cendre, (lx, yy), lw)
        yy += 16
    why = chiefdom.feast_block(state, tid)
    cost = chiefdom.feast_cost(state, tid)
    theme.button(r.screen, lay["feast"], f"Donner une fête ({cost:.0f} vivres)", "principal", not why, not why and _hover(lay["feast"], mx, my), "feu")
    if _hover(lay["feast"], mx, my):
        rows = [("Une grande fête", INK), (f"Stabilité +{chiefdom.FEAST_STABILITY} pendant un an, prestige +{chiefdom.FEAST_PRESTIGE}, les familles +15.", GOOD)]
        if why:
            rows.append((why, WARN))
        ui.setdefault("_vtips", []).append((rows, mx, my, lay["feast"]))
    yy = lay["feast"][1] + 44
    yy = _section(r, lx, yy, lw, "LES GENS DU VILLAGE")
    for line in population.lines(band):
        theme.text(r.screen, line, "petit", C.lin, (lx, yy), lw)
        yy += 19
    for line in villages.occupation_lines(state, band):
        yy += 16 * len(theme.lines(r.screen, "Qui fait quoi : " + line, "mini", C.ocre_jaune, (lx, yy), lw, 3, 16))
    theme.text(r.screen, "Seule une part des hommes valides part en guerre.", "mini", C.cendre, (lx, yy), lw)
    yy += 26
    yy = _section(r, lx, yy, lw, "TRIBUTAIRES")
    lord = chiefdom.overlord_of(state, tid)
    vs = chiefdom.vassals_of(state, tid)
    if lord:
        theme.text(r.screen, f"Vous payez tribut aux {state.tribes[lord].name}.", "petit", C.alerte, (lx, yy), lw)
        yy += 19
    for v in vs:
        if v not in state.tribes:
            continue
        u = chiefdom.unrest(state, v, tid)
        word = "soumis" if u < 25 else "ils grondent" if u < chiefdom.REVOLT_UNREST else "prêts à se révolter"
        theme.text(r.screen, f"Les {state.tribes[v].name} : {word}", "petit", C.lin if u < 25 else C.alerte, (lx, yy), lw - 90)
        theme.bar(r.screen, (lx + lw - 80, yy + 6, 80, 7), u / 100.0, C.alerte if u >= 25 else C.bon)
        yy += 19
    if not lord and not vs:
        hint = "Aucun. Prenez un village ennemi (il est à vous : soumettez-le) ou proposez votre protection à un voisin faible (Peuples)."
        yy += 16 * len(theme.lines(r.screen, hint, "mini", C.cendre, (lx, yy), lw, 3, 16))
    rx, ry, rw, rh = lay["chef_right"]
    _section(r, rx, ry, rw, "LES FAMILLES QUI COMPTENT")
    fams = list(tribe.families or [])
    if not fams:
        theme.text(r.screen, "Les familles se font un nom au premier mois du village.", "petit", C.cendre, (rx, ry + 30), rw)
    for i, fam in enumerate(fams[:4]):
        rects = lay["fams"][i]
        cx, cy, cw, ch = rects["card"]
        theme.panel(r.screen, rects["card"], "carte")
        theme.text(r.screen, f"La famille {fam['name']}", "h3", C.os, (cx + 14, cy + 6), cw // 2)
        theme.text(r.screen, chiefdom.TRAITS.get(fam["trait"], fam["trait"]), "mini", C.ocre_jaune, (cx + 14, cy + 30), cw // 2)
        word = chiefdom.favour_word(fam["favour"])
        col = GOOD if fam["favour"] >= 45 else WARN if fam["favour"] >= 25 else BAD
        theme.text(r.screen, f"Faveur : {fam['favour']:.0f} ({word})", "mini", col, (cx + cw // 2, cy + 8), cw // 2 - 14)
        theme.bar(r.screen, (cx + cw // 2, cy + 28, cw // 2 - 20, 7), fam["favour"] / 100.0, col)
        for charge, rect in rects["charges"].items():
            on = fam.get("charge", "") == charge
            label = "Aucune" if not charge else chiefdom.CHARGES[charge]
            match = bool(charge) and chiefdom.CHARGE_TRAIT[charge] == fam["trait"]
            theme.button(r.screen, rect, label, "principal" if on else "second", True, _hover(rect, mx, my) and not on, role="mini", active=on)
            if match and not on:
                pygame.draw.circle(r.screen, C.bon, (rect[0] + rect[2] - 6, rect[1] + 6), 3)
            if _hover(rect, mx, my) and charge:
                rows = [(chiefdom.CHARGES[charge], INK), (chiefdom.CHARGE_TEXT[charge], SOFT)]
                if match:
                    rows.append(("Leur trait va avec cette charge : effet doublé.", GOOD))
                owner = chiefdom.holder(state, tid, charge)
                if owner is not None and owner["id"] != fam["id"]:
                    rows.append((f"La famille {owner['name']} la tient : elle la perdra (faveur -10).", WARN))
                ui.setdefault("_vtips", []).append((rows, mx, my, rect))


def _page_tab(r, rect, label: str, active: bool, hover: bool) -> None:
    x, y, w, h = rect
    top = (74, 62, 36) if active else (65, 49, 35) if hover else (47, 36, 28)
    r.screen.blit(_gradient_card(w, h, top, (32, 24, 19), 6), (x, y))
    pygame.draw.rect(r.screen, GOLD if active else GOLD_DEEP, rect, 1, border_radius=6)
    if active:
        pygame.draw.line(r.screen, GOLD, (x + 8, y + h - 2), (x + w - 8, y + h - 2), 2)
    theme.text_at(r.screen, label, r.small, INK if active else SOFT, x + w // 2, y + (h - r.small.get_height()) // 2, w - 12, "center")


CRAFT_CARD = {
    "actif": ((70, 60, 34), (44, 38, 24), (217, 164, 65), (239, 228, 204)),
    "possible": ((30, 58, 54), (20, 40, 37), (157, 191, 110), (239, 228, 204)),
    "absent": ((55, 42, 31), (39, 30, 23), (120, 101, 81), (208, 191, 161)),
    "verrouille": ((37, 28, 21), (27, 21, 16), (80, 60, 42), (134, 119, 103)),
}


def numbers_mult(state, tid: int) -> float:
    """Ce qu'une equipe de calculateurs rapporte en points (numbers.points)."""
    tribe = state.tribes.get(tid)
    return numbers.TEAM_POINTS * (tech.bonuses(tribe).learn if tribe is not None else 1.0)


def _draw_crafts(r, state, site, band, lay, ui, head_font, mx, my) -> None:
    screen = r.screen
    first = lay["crafts"][goods.CRAFT_ORDER[0]]["card"]
    last = lay["crafts"][goods.CRAFT_ORDER[-1]]["card"]
    x0, cw = first[0], last[0] + last[2] - first[0]
    y0 = lay["stores"][1]
    busy = goods.workers(site, band)
    _section(r, x0, y0, cw, f"MÉTIERS  ·  équipes {goods.total_teams(site)}/{goods.team_cap(band)} (une pour {goods.TEAM_ADULTS} adultes, {goods.TEAM} gens chacune)")
    for cid in goods.CRAFT_ORDER:
        craft = goods.CRAFTS[cid]
        rects = lay["crafts"][cid]
        cx, cy, cw_, ch = rects["card"]
        st = goods.craft_status(state, site, cid)
        top, bot, edge, text_c = CRAFT_CARD[st]
        screen.blit(_gradient_card(cw_, ch, top, bot, 6), (cx, cy))
        pygame.draw.rect(screen, edge, rects["card"], 1, border_radius=6)
        compact = ch < 48
        screen.blit(medal(cid, edge, top, 13 if compact else 17), (cx + 8 if not compact else cx + 10, cy + ch // 2 - (14 if compact else 18)))
        right = rects["minus"][0] - 12
        n = goods.teams_of(site, cid)
        what = ""
        if n:
            out = goods.output(state, site, cid)
            if craft.special == "calcul":
                what = f"+{_num(out * numbers_mult(state, site.tribe_id))} points de calcul / mois"
            elif craft.special == "argent":
                what = f"+{_num(out)} sicles / sem."
            else:
                what = f"+{out:.0f} vivres / sem." if craft.food else f"+{_num(out)} {craft.good_name.lower()} / sem."
            skill = production.of(state, site.tribe_id, production.craft_kind(cid))
            if skill > 1.005 and not craft.special:
                what += f"  (savoir-faire +{round(100 * (skill - 1))} %)"
        name_w = right - cx - 52
        if compact and what:
            ws = theme.text_at(screen, what, r.tiny, GOLD, right, cy + 4, max(60, name_w // 2), "right")
            name_w -= ws[2] + 8
        theme.text(screen, craft.name, head_font, text_c, (cx + 50, cy + (6 if ch >= 74 else 2)), name_w)
        count, best = goods.deposits(state, site, cid)
        if st == "verrouille":
            info, tint = learning.il_faut(state, craft.needs, site.tribe_id), BAD
        elif st == "absent":
            info, tint = goods.absent_text(cid), NOTE
        elif craft.special == "calcul":
            info, tint = "Des gens qui comptent : il n'y faut que du monde · hommes et femmes", SOFT
        else:
            src = goods.wild_source(state, site, cid) or "vos troupeaux"
            word = "riche" if best >= 0.7 else "correct" if best >= 0.55 else "maigre"
            info = f"{src.capitalize()} : {count} gisement{'s' if count > 1 else ''}, {word} · {_pop.SEX_WORD[_pop.CRAFT_SEX.get(cid, '')]}"
            tint = SOFT
        # Ce qu'il faut savoir faire prend toute la largeur ; ce que l'on produit ne couvre plus la phrase du metier (le joueur neuf, 2026-12-29).
        haut, bas = (info, tint), (craft.text, NOTE)
        if st == "verrouille" and ch >= 74:
            haut, bas = bas, haut
        theme.text(screen, haut[0], r.tiny, haut[1], (cx + 50, cy + (28 if ch >= 74 else 20)), right - cx - 52)
        eff = " · ".join(craft.lines)
        green = (178, 205, 140) if st != "verrouille" else (130, 113, 96)
        if ch >= 74:
            theme.text(screen, bas[0], r.tiny, bas[1], (cx + 50, cy + 44), cw_ - 62 - (r.tiny.size(what)[0] + 12 if what else 0))
            theme.text(screen, eff, r.tiny, green, (cx + 50, cy + min(ch - 16, 60)), cw_ - 62)
        elif not compact:
            # Petite fenetre : les effets seulement.
            theme.text(screen, eff, r.tiny, green, (cx + 50, cy + ch - 16), cw_ - 62)
        top_n = goods.max_teams(state, site, cid)
        why = goods.add_block(state, site, cid)
        _button(screen, r.small, rects["minus"], "-", n > 0, n > 0 and _hover(rects["minus"], mx, my))
        _button(screen, r.small, rects["plus"], "+", not why, not why and _hover(rects["plus"], mx, my))
        mid_x = rects["minus"][0] + rects["minus"][2] + 8
        ls = r.small.render(f"{n}/{top_n}", True, INK if n else SOFT)
        screen.blit(ls, (mid_x + (44 - ls.get_width()) // 2, rects["minus"][1] + 2))
        if what and not compact:
            ws = r.tiny.render(what, True, GOLD)
            screen.blit(ws, (rects["plus"][0] + rects["plus"][2] - ws.get_width(), rects["plus"][1] + 26))
        if why and _hover(rects["plus"], mx, my):
            ui.setdefault("_vtips", []).append(([(why, WARN)], mx, my))
    # A droite : la reserve du peuple, les bras, les echanges.
    sx, sy, sw, sh = lay["stores"]
    yy = _section(r, sx, sy, sw, "RÉSERVE DU PEUPLE (tous ses villages)")
    tid = band.tribe_id
    need = goods.need(state, tid)
    # Les biens se serrent pour laisser leur place aux echanges : la phrase s'ecrivait sur le bouton « Routes commerciales » (le joueur neuf, 2026-12-29).
    pas = max(33, min(40, (sh - 300) // max(1, len(goods.GOODS))))
    nom_w = 12 + max(r.small.size(goods.GOOD_NAMES[g])[0] for g in goods.GOODS)
    for good in goods.GOODS:
        have = goods.stock(state, tid, good)
        made = goods.made(state, tid, good)
        ok = goods.supplied(state, tid, good)
        screen.blit(r.small.render(goods.GOOD_NAMES[good], True, INK if have > 0 or made > 0 else SOFT), (sx, yy))
        ts = r.tiny.render(f"{have:.0f} / {goods.CAP:.0f}", True, SOFT)
        screen.blit(ts, (sx + sw - ts.get_width(), yy + 3))
        bar = (sx + nom_w, yy + 7, max(20, sw - nom_w - ts.get_width() - 12), 6)
        pygame.draw.rect(screen, (20, 16, 12), bar, border_radius=3)
        pygame.draw.rect(screen, GOLD if ok else (90, 80, 60), (bar[0], bar[1], int(bar[2] * min(1.0, have / goods.CAP)), bar[3]), border_radius=3)
        text = f"fait {_num(made)} · mange {_num(need)} par semaine · " + ("pourvu : l'effet joue" if ok else "en manque")
        theme.text(screen, text, r.tiny, GOOD if ok else NOTE, (sx, yy + (20 if pas >= 38 else 17)), sw)
        yy += pas
    yy = _section(r, sx, yy + 4, sw, "BRAS")
    hands = villages.field_hands_mult(site, band)
    occ = villages.occupation_lines(state, band)
    rows = [
        ((occ[0] if occ else f"{busy} aux métiers"), SOFT),
        ("Assez de bras pour toute la moisson" if hands >= 1 else f"Moisson rentrée à {100 * hands:.0f} % : il manque des bras", SOFT if hands >= 1 else WARN),
        (f"Collecte du village : x{goods.forage_mult(site, band):.2f} (les gens de métier chassent moins)".replace(".", ","), SOFT),
    ]
    for text, color in rows:
        theme.text(screen, text, r.tiny, color, (sx, yy), sw)
        yy += 16
    # Le rythme (production.py) : il monte quand il faut produire plus. Pas « savoir-faire : debutants » : l'arbre fete au meme moment les
    # maitres du lancer (le joueur neuf, 2026-12-29 : « un TROISIEME systeme »).
    yy = _section(r, sx, yy + 8, sw, "RYTHME DE TRAVAIL  ·  il monte quand il faut produire plus")
    for name_, eff, why in production.lines(state, tid):
        pct = round(100 * (eff - 1.0))
        col = GOLD if pct > 0 else SOFT
        label = f"{name_} : +{pct} %" if pct > 0 else f"{name_} : rythme ordinaire"
        lw_ = r.tiny.size(label)[0]
        theme.text(screen, label, r.tiny, col, (sx, yy), sw)
        if why:
            warn = "déborde" in why
            theme.text(screen, "  ·  " + why, r.tiny, WARN if warn else GOOD, (sx + lw_, yy), sw - lw_)
        yy += 16
    yy = _section(r, sx, yy + 8, sw, "ÉCHANGES")
    _button(screen, r.small, lay["trade_btn"], "Routes commerciales [M]", True, _hover(lay["trade_btn"], mx, my))
    partners = [o for o in sorted(state.tribes) if o != tid and diplo.has_pact(state, tid, o, "commerce")]
    if not partners:
        hint = (
            "Aucun accord commercial. Proposez-en un dans Peuples [P] : vos surplus partiront chez eux, "
            "leurs biens viendront chez vous, le solde se paie en vivres."
        )
        if not tech.bonuses(state.tribes[tid]).commerce:
            hint = f"{learning.il_faut(state, 'echanges', tid)}, pour conclure des accords commerciaux (Peuples [P])."
        place = min(4, (lay["trade_btn"][1] - 2 - yy) // 16)
        if place > 0:
            theme.lines(screen, hint, r.tiny, NOTE, (sx, yy), sw, place, 16)
        elif _hover(lay["trade_btn"], mx, my):
            ui.setdefault("_vtips", []).append(([(hint, NOTE)], mx, my))
        return
    for other in partners:
        if yy + 30 > sy + sh - 34:
            break
        o = state.tribes[other]
        pygame.draw.circle(screen, country_color(state, other), (sx + 6, yy + 8), 5)
        far = goods.trade_distance(state, tid, other) > goods.trade_range(state, tid, other)
        theme.text(screen, o.name, r.small, INK, (sx + 18, yy), sw - 20)
        done = goods.summary(state, tid, other)
        text = "trop loin de vos villages" if far else (done or "rien ce mois-ci")
        theme.text(screen, text, r.tiny, GOLD if done and not far else NOTE, (sx + 18, yy + 17), sw - 18)
        yy += 36


def _draw_lands(r, state, site, band, lay) -> None:
    screen = r.screen
    x, y, w, _h = lay["left"]
    _section(r, x, y, w, "CHAMPS")
    mx_, my_, mw, _mh = lay["mini"]
    fields = site.data.fields
    good = sum(
        1 for h in state.world.hexes_in_radius(site.hex, villages.FIELD_RADIUS)
        if villages.fertility(state, site.tribe_id, h) > 0.1
    )
    soil = villages.soil_avg(site)
    step, left = villages.next_step(state, site)
    rows = [
        (f"{len(fields)} champ{'s' if len(fields) > 1 else ''} semé{'s' if len(fields) > 1 else ''} (1 pour {villages.FIELD_WORKERS} habitants) · {good} bonnes terres", INK),
        (f"Sol des champs : {100 * soil:.0f} %" + (" (laisser reposer la terre le refait)" if soil < 0.95 else ""), GOOD if soil >= 0.7 else WARN if soil < 0.45 else SOFT),
        (f"Semences au grenier : {site.data.seed:.0f}", SOFT),
        (f"Prochaine étape : {step} (dans environ {left} sem.)", SOFT),
    ]
    yy = my_
    for text, col in rows:
        theme.text(screen, text, r.small, col, (mx_, yy), mw)
        yy += 24
    # Recoltes : barres des dernieres annees.
    gx, gy, gw, gh = lay["graph"]
    _section(r, gx, gy - 24, gw, "Récoltes des dernières années")
    screen.blit(_gradient_card(gw, gh, (30, 23, 18), (20, 16, 12), 6), (gx, gy))
    history = site.data.history
    need = villages.crop_needed(state, site, band)
    top = max([c for _y, c in history] + [need, 100])
    base_y = gy + gh - 18
    for k in range(1, 4):
        yy = int(base_y - (gh - 30) * k / 3)
        pygame.draw.line(screen, (50, 38, 29), (gx + 30, yy), (gx + gw - 8, yy))
        screen.blit(r.tiny.render(f"{top * k / 3:.0f}", True, (124, 105, 86)), (gx + 2, yy - 7))
    if not history:
        screen.blit(r.tiny.render("Pas encore de récolte.", True, NOTE), (gx + 36, gy + gh // 2 - 7))
        return
    n = len(history)
    slot = (gw - 44) / villages.HISTORY
    for i, (year, crop) in enumerate(history):
        bh_ = int((gh - 30) * crop / top)
        x0 = int(gx + 34 + (villages.HISTORY - n + i) * slot)
        bar = (x0 + 3, base_y - bh_, int(slot) - 6, bh_)
        last = i == n - 1
        pygame.draw.rect(screen, (217, 164, 65) if last else (150, 126, 72), bar, border_radius=2)
        lab = r.tiny.render(f"{year}", True, NOTE)
        screen.blit(lab, (x0 + (int(slot) - lab.get_width()) // 2, base_y + 3))
    # La recolte qu'il faut, la chasse et la cueillette deja comptees.
    eat_y = int(base_y - (gh - 30) * min(1.0, need / top))
    pygame.draw.line(screen, (200, 110, 90), (gx + 30, eat_y), (gx + gw - 8, eat_y), 1)
    tag = r.tiny.render("ce qu'il faut, avec la chasse et la cueillette", True, (200, 110, 90))
    at = (gx + gw - 10 - tag.get_width(), max(gy + 2, eat_y - 17))
    # Un fond : rouge sur la barre jaune, il ne se lisait pas.
    pygame.draw.rect(screen, (24, 18, 14), (at[0] - 4, at[1] - 1, tag.get_width() + 8, tag.get_height() + 2), border_radius=3)
    screen.blit(tag, at)


def _draw_buildings(r, state, site, band, lay, ui, head_font, mx, my) -> None:
    """La page du village, au milieu : ce qu'il a bati (medaillons et
    niveaux), ce que cela fait, le chantier ; les batiments eux-memes ont
    leur page (render_batiments)."""
    screen = r.screen
    x, y, w, _h = lay["mid"]
    used, room = batiments.used_space(site), batiments.space(state, site)
    _section(r, x, y, w, f"BÂTIMENTS  ·  terrain {used}/{room}  ·  logés {band.population}/{batiments.housing(site)}")
    tx, ty, tw, th = lay["today"]
    built = [b for b in batiments.BUILD_ORDER if places.level(site, b) > 0]
    per = max(1, tw // 64)
    for i, bid in enumerate(built):
        cx = tx + (i % per) * 64 + 26
        cy = ty + 6 + (i // per) * 62 + 22
        screen.blit(theme.medallion(batiments.BUILDINGS[bid].icon, 20, "connu"), (cx - 22, cy - 22))
        n = places.level(site, bid)
        f = theme.font("mini_gras")
        label = str(n)
        bw_ = max(18, f.size(label)[0] + 8)
        pygame.draw.rect(screen, C.nuit, (cx + 18 - bw_ // 2, cy + 10, bw_, 18), border_radius=9)
        pygame.draw.rect(screen, C.ocre_jaune, (cx + 18 - bw_ // 2, cy + 10, bw_, 18), 1, border_radius=9)
        screen.blit(f.render(label, True, C.os), (cx + 18 - f.size(label)[0] // 2, cy + 11))
        if _hover((cx - 22, cy - 22, 44, 44), mx, my):
            rows = [(f"{batiments.building_name(site, bid)} · niveau {n}", INK)] + [(f"  {line}", GOOD) for line in batiments.effect_lines(bid, n)]
            ui.setdefault("_vtips", []).append((rows, mx, my))
    rows_n = -(-len(built) // per) if built else 0
    job = shown_works(state, site)
    jy = ty + 6 + rows_n * 62 + 4
    if job:
        name_ = batiments.title_of(job[0], places.level(site, job[0]) + 1)
        more = f" · {len(site.data.queue)} en file" if site.data.queue else ""
        theme.text(screen, f"Chantier : {name_} (encore {job[1]} sem.){more}", r.tiny, C.braise, (tx, jy), tw)
    else:
        screen.blit(r.tiny.render("Aucun chantier en cours", True, NOTE), (tx, jy))
    _today(r, state, site, band, (tx, jy + 26, tw, ty + th - jy - 26), ui, mx, my)
    _button(screen, r.small, lay["bgoto"], "Les bâtiments  ›", True, _hover(lay["bgoto"], mx, my))


# Ce qui reste du grenier au plus bas, en dessous duquel c'est « juste »
# (la meme limite que la liste des villages, render_panels).
GRANARY_SAFE = 4.0


def _quote(state, site) -> dict:
    """grain.quote, gardee tant que rien ne change (objectifs._memo) : 3 ms sur
    une vieille partie, jamais a chaque image."""
    tribe = state.tribes[site.tribe_id]
    stamp = objectifs._base_stamp(state, tribe) + (round(tribe.money, 2), site.id)
    return objectifs._memo(state, f"grain:{site.id}", stamp, lambda: grain.quote(state, site.tribe_id, site.id))


def granary_view(state, site, band) -> dict:
    """LE GRENIER : UNE SEULE VERITE, DITE A UN SEUL ENDROIT (2026-12-21, le
    troisieme testeur : « 0 / 4982 · Disette » et plus bas « Grenier : 53
    semaines de réserve », la taille du grenier ; « 12 semaines de vivres »,
    ceux du jour, et « 56 semaines de réserve »). La verite est le CREUX
    d'avant la recolte (villages.food_low) : celle que le jeu prend pour
    decider (l'alerte, Rationner, les naissances, l'achat). La tuile le dit
    ({"sub", "color"}) ; sa bulle ("rows") dit le jour, ce qu'il tient, ce
    qui gate ; le clic ("buy") n'existe que si le grain s'achete (la decision
    meme) : jamais « clic, acheter du grain » a un peuple sans tresor."""
    at, low = villages.food_low(state, site, band)
    famine = band.famine_in_period
    short = max(1, round(-low))
    if famine:
        sub = f"famine : il manque {short} sem." if low < 0 else "famine ce mois-ci"
    elif low <= -0.5:
        sub = f"au plus bas : manque {short} sem."
    elif low < 0.5:
        sub = "au plus bas : tout juste"
    else:
        sub = f"au plus bas : {round(low)} sem. de vivres"
    color = BAD if famine or low < 0 else WARN if low < GRANARY_SAFE else GOOD
    q = _quote(state, site)
    buy = not q["why"] and decisions.grain_possible(state, site.tribe_id)
    when = "dès maintenant" if at <= 0 else f"dans {at} sem."
    rot = francais.decimal(100 * villages.GRAIN_ROT * villages.rot_mult(state, site), 2)
    rows = [
        ("Le grenier", INK),
        (f"Au plus bas ({when}), {villages.weeks_left(low)}.", color),
        (f"Aujourd'hui {band.stock:.0f} vivres ; plein, il en tient {stock_max(band, state):.0f}.", SOFT),
        (f"Le grain gâte : {rot} % par semaine.", SOFT),
    ]
    if decisions.rationing(state, site.tribe_id):
        rows.insert(2, ("On rationne : chacun mange moins.", SOFT))
    if buy:
        seller = state.tribes.get(q["seller"])
        price = francais.decimal(q["sicles"])
        rows.append((f"Clic : acheter {q['vivres']:.0f} vivres aux {seller.name if seller else '?'} pour {price} sicles (plus cher que le marché).", GOOD))
    return {"sub": sub, "color": color, "buy": buy, "rows": rows}


# La cause de la croissance que la ligne dit (growth_line) : a partir de tant de
# % par an.
GROWTH_SAID = 0.5


def growth_line(state, band) -> str:
    """LA LIGNE DE LA CROISSANCE ET SA CAUSE LA PLUS LOURDE (2026-12-21, le
    troisieme testeur : « −0,6 % », « −2,3 % », « +1,3 % » d'une visite a
    l'autre, sans savoir pourquoi ; la bulle existait, il ne l'a pas vue).
    La cause vient de la regle meme (villages.growth_causes) ; les autres,
    dans la bulle."""
    tribe = state.tribes[band.tribe_id]

    def make() -> str:
        text = _growth_text(villages.year_growth(state, band))
        causes = villages.growth_causes(state, band)["causes"]
        if causes and abs(causes[0][0]) >= GROWTH_SAID:
            value, why = causes[0]
            text += f" · surtout {francais.signe(value).replace('-', '−')} % : {why}"
        return text

    return objectifs._memo(state, f"croissance:{band.id}", objectifs._base_stamp(state, tribe), make)


def _growth_text(year: float) -> str:
    """ "Croissance : environ 1,8 % par an sans famine" : a la virgule, la
    regle du jeu (villages.year_growth) ; un village qui perd des gens le
    dit."""
    if abs(year) < 0.05:
        return "Croissance : aucune, sans famine"
    return f"Croissance : environ {francais.decimal(year).replace('-', '−')} % par an sans famine"


def growth_rows(state, band) -> list:
    """LA BULLE DE LA CROISSANCE (2026-12-21) : les naissances et les morts
    d'un an, les causes par ordre de poids (en % par an), et un geste
    (villages.growth_causes : la regle meme des naissances)."""
    why = villages.growth_causes(state, band)
    born, dying = round(why["born"]), round(why["dying"])
    rows = [(f"En un an, sans famine : {francais.nombre(born, 'naissance')}, {francais.nombre(dying, 'mort')}", INK)]
    rows += [(f"{francais.signe(value).replace('-', '−')} % : {text}", GOOD if value > 0 else BAD) for value, text in why["causes"]]
    if why["do"]:
        rows.append((f"Pour grandir : {why['do']}.", NOTE))
    return rows


def yield_rows(state, site) -> list:
    """LA BULLE DE LA RECOLTE : ce que chaque cause y met ; le reste (un siege, une guerre), s'il y en a un, sur sa ligne."""
    tout, vu, rows = villages.yield_mult(state, site), 1.0, []
    for dit, m in villages.yield_parts(state, site):
        vu *= m
        if abs(m - 1.0) >= 0.005:
            rows.append((f"x{m:.2f}".replace(".", ",") + f" : {dit}", GOOD if m > 1.0 else BAD))
    if abs(tout / max(vu, 1e-9) - 1.0) >= 0.005:
        rows.append((f"x{tout / max(vu, 1e-9):.2f}".replace(".", ",") + " : le siège", BAD))
    return [(f"Un champ donne {tout:.2f}".replace(".", ",") + " fois ce que donne un premier champ", INK)] + rows


def today_rows(state, site, band) -> list:
    """Les lignes du « village aujourd'hui » : [(texte, couleur)]. La guerre
    d'abord (assiege, ses champs ravages, son troupeau vole). NI LA STABILITE
    (sa tuile), NI LE GRENIER (la sienne : granary_view) : une chose a un seul
    endroit (2026-12-21, le troisieme testeur : « Grenier : 53 semaines de
    réserve » sous « 0 / 4982 · Disette »)."""
    parts = villages.defense_parts(state, band)
    rows = [(line, WARN) for line in siege.lines(state, site) + ravage.lines(state, site)]
    rows += [
        (growth_line(state, band), SOFT),
        (f"Récolte : x{villages.yield_mult(state, site):.2f}".replace(".", ",") + f"  ·  vivres x{villages.food_mult(state, band):.2f}".replace(".", ","), SOFT),
        ("Défense : " + (", ".join(f"{lab} x{m:.2f}".replace(".", ",") for lab, m in parts) if parts else "aucune"), SOFT),
        (f"Troupes : {troupes.army_cap(state, site)} au plus", SOFT),
    ]
    if dons := arbre_lu.au_village(state, band.tribe_id):
        rows.append((f"Vos inventions, ici : {dons}", SOFT))
    oath = villages.OATHS.get(places.oath_of(site))
    if oath is not None:
        rows.append((f"Serment : {oath.name}", GOLD_DIM))
    return rows


def _today(r, state, site, band, rect, ui=None, mx=-1, my=-1) -> None:
    """Ce que le village a deja : ses effets, en un coup d'oeil (today_rows)."""
    screen = r.screen
    x, y, w, h = rect
    _section(r, x, y - 2, w, "Le village aujourd'hui")
    rows = today_rows(state, site, band)
    yy = y + 20
    for k, (text, color) in enumerate(rows):
        room = (y + h - yy) // 16
        if room < 1:
            # Ce qui n'a pas la place se lit au survol de la derniere ligne.
            theme.cut_at(screen, (x, yy - 18, w, 18), "\n".join(t for t, _c in rows[k:]))
            return
        top = yy
        yy += 16 * len(theme.lines(screen, text, r.tiny, color, (x, yy), w, min(2, room), 16)) + 2
        if ui is not None and text.startswith("Croissance") and _hover((x, top, w, yy - top), mx, my):
            ui.setdefault("_vtips", []).append((growth_rows(state, band), mx, my))
        if ui is not None and text.startswith("Récolte") and _hover((x, top, w, yy - top), mx, my):
            ui.setdefault("_vtips", []).append((yield_rows(state, site), mx, my))


def _draw_warriors(r, state, site, band, armies, lay, ui, mx, my) -> None:
    screen = r.screen
    x, y, w, _h = lay["right"]
    tribe = state.tribes[band.tribe_id]
    _section(r, x, y, w, f"GUERRIERS  ·  troupes {troupes.companies_of(state, site)}/{troupes.army_cap(state, site)}")
    text = "La milice : chacun se bat comme il vit (on ne choisit pas). Une levée prend la même part de chacun."
    if arme := arbre_lu.arme(state, band.tribe_id):  # l'arbre pousse tout seul : ce que ces hommes ont de mieux
        text = f"Leur meilleure arme : {arme}."
    yy = y + 22
    yy += 15 * len(theme.lines(screen, text, r.tiny, SOFT, (x, yy), w, 2, 15))
    # La milice du village : les levables de chaque categorie.
    pool = dict((u.role, n) for u, n in troupes.split_by(troupes.militia(state, band), troupes.levy_size(band, 1.0, state)))
    away = troupes.men_away(state, site)
    origin = {
        "melee": "Les gens des champs et des métiers, et des chasseurs",
        "tir": "La moitié des chasseurs, un sur cinq aux champs et aux métiers",
        "garde": "Un sur quatre aux champs et aux métiers (un sur trois avec la Maison des guerriers)",
        "eclaireurs": "Un chasseur sur cinq",
    }
    for rl, rect in lay["types"].items():
        u = units.best(tribe, rl)
        if u is None:
            first = units.ages_of(rl)[0]
            _chip_off(r, rect, f"{units.ROLE_LABEL[rl]} : verrouillé")
            if _hover(rect, mx, my):
                need = learning.il_faut(state, first.needs, band.tribe_id) if first.needs else "Il faut connaître ?"
                ui.setdefault("_vtips", []).append(([(first.name, INK), (need, BAD)], mx, my))
            continue
        n_r = pool.get(rl, 0)
        pygame.draw.rect(screen, (40, 32, 25), rect, border_radius=3)
        pygame.draw.rect(screen, GOLD_DEEP if n_r else (80, 60, 42), rect, 1, border_radius=3)
        theme.text_at(screen, f"{n_r} {u.short or u.name}", r.tiny, INK if n_r else NOTE, rect[0] + rect[2] // 2, rect[1] + (rect[3] - r.tiny.get_height()) // 2, rect[2] - 8, "center")
        if _hover(rect, mx, my):
            tip = [(u.name, INK), (origin[rl], SOFT), (u.text, SOFT), (_stats(u), (178, 205, 140))]
            if away.get(rl):
                tip.append((f"Déjà sous les armes : {away[rl]}", NOTE))
            later = [v.name for v in units.ages_of(rl) if v.era > u.era]
            if later:
                tip.append(("Plus tard : " + ", ".join(later), NOTE))
            ui.setdefault("_vtips", []).append((tip, mx, my))
    key = ui.get("levy") or "troupe"
    share = troupes.LEVY_SHARE.get(key, troupes.LEVY_SHARE["troupe"])
    short = {"poignee": "Poignée", "troupe": "Troupe", "masse": "Masse"}
    for k, rect in lay["chips"].items():
        n = troupes.levy_size(band, troupes.LEVY_SHARE[k], state)
        r._draw_chip(rect, _fit(r.tiny, f"{short.get(k, k)} {n}", rect[2] - 6), k == key)
    plan = troupes.levy_plan(state, band, share)
    n = sum(c for _u, c in plan)
    ly = lay["chips"][key][1] + 30
    info = [
        (" · ".join(f"{c} {u.short.lower() if u.short else u.name.lower()}" for u, c in plan) or "Personne à lever", INK),
        (f"{min(band.stock, troupes.ARMY_SUPPLY_WEEKS * n):.0f} vivres emportés · {band.population - n} restent", NOTE),
    ]
    for t, c in info:
        theme.text(screen, t, r.tiny, c, (x, ly), w)
        ly += 15
    why = troupes.army_block(state, band.id, share)
    on = not why
    _button(screen, r.small, lay["raise"], "Lever la compagnie [L]", on, on and _hover(lay["raise"], mx, my))
    if why:
        theme.lines(screen, why, r.tiny, WARN, (x, lay["raise"][1] + 33), w, 2, 15)
    top = lay["raise"][1] + 70
    _section(r, x, top - 10, w, "Troupes du village")
    if not armies:
        screen.blit(r.tiny.render("Aucune troupe levée.", True, NOTE), (x, top + 14))
    for army, row in zip(armies, lay["armies"]):
        rx, ry, rw, rh = row["row"]
        screen.blit(_gradient_card(rw, rh, (40, 34, 30), (26, 22, 20), 6), (rx, ry))
        pygame.draw.rect(screen, GOLD_DEEP, row["row"], 1, border_radius=6)
        lead = army.leader.name if army.leader else "?"
        d = points.lieux(state.world, site, army)
        where = "au village" if d <= troupes.ARMY_HOME else francais.a_lieues(d)
        if army.homebound:
            where = f"rentre ({d} c.)"
        head = f"{army.population} guerriers · {lead} · {where}"
        theme.text(screen, head, r.tiny, INK, (rx + 8, ry + 4), rw - 14)
        comp = " · ".join(f"{men} {units.UNITS[t].short if t in units.UNITS else t}" for t, men, _h in units.normalize(army))
        theme.text(screen, comp, r.tiny, SOFT, (rx + 8, ry + 20), rw - 14)
        _button(screen, r.tiny, row["see"], "Voir", True, _hover(row["see"], mx, my))
        re_on = not troupes.reequip_block(state, army.id)
        _button(screen, r.tiny, row["reequip"], "Rééquiper", re_on, re_on and _hover(row["reequip"], mx, my))
        if _hover(row["reequip"], mx, my):
            why_re = troupes.reequip_block(state, army.id) or f"{units.REEQUIP_COST:.0f} vivres par homme : les armes de l'âge"
            ui.setdefault("_vtips", []).append(([(why_re, WARN if not re_on else SOFT)], mx, my))
        home = d <= troupes.ARMY_HOME and not army.homebound
        label = "Libérer" if home else "Dissoudre"
        on_d = not troupes.dissolve_block(state, army.id)
        _button(screen, r.tiny, row["recall"], label, on_d, on_d and _hover(row["recall"], mx, my))
    for tip in ui.pop("_vtips", []):
        _tip(r, *tip)


def _stats(u) -> str:
    parts = [f"attaque {_num(u.attack)}", f"tenue {_num(u.defense)}"]
    if u.ranged:
        parts.append(f"tir {_num(u.ranged)}")
    if u.pursuit != 1.0:
        parts.append(f"poursuite {_num(u.pursuit)}")
    if u.morale:
        parts.append(f"moral +{u.morale:.0f}")
    if u.forest != 1.0:
        parts.append(f"forêt x{_num(u.forest)}")
    return " · ".join(parts)


def _num(v: float) -> str:
    return f"{v:.2f}".rstrip("0").rstrip(".").replace(".", ",")


def _chip_off(r, rect, label: str) -> None:
    x, y, w, h = rect
    pygame.draw.rect(r.screen, (36, 27, 21), rect, border_radius=3)
    pygame.draw.rect(r.screen, (80, 60, 42), rect, 1, border_radius=3)
    theme.text_at(r.screen, label, r.tiny, (130, 113, 96), x + w // 2, y + (h - r.tiny.get_height()) // 2, w - 6, "center")


def _tip(r, lines, mx, my, avoid=None) -> None:
    """La fiche au survol (charte : theme.tooltip) ; avoid : le bouton
    survole, qu'elle ne cache jamais."""
    if lines:
        theme.tooltip(r.screen, lines, mx + 16, my + 18, 360, avoid=avoid)


# --- le rapport de bataille ----------------------------------------------------------------


def battle_layout(width: int, height: int) -> dict:
    bw = min(820, width - 60)
    bh = min(420, height - HUD_HEIGHT - 30)
    bx = max(12, (width - bw) // 2 - 16)
    by = HUD_HEIGHT + 14
    close = (bx + bw - 24 - 100, by + 16, 100, 28)
    side_w = int((bw - 48) * 0.33)
    left = (bx + 24, by + 104, side_w, bh - 104 - 50)
    right = (bx + bw - 24 - side_w, by + 104, side_w, bh - 104 - 50)
    graph = (left[0] + side_w + 18, by + 118, right[0] - 18 - (left[0] + side_w + 18), bh - 118 - 64)
    return {"box": (bx, by, bw, bh), "close": close, "left": left, "right": right, "graph": graph}


def _side(r, state, rect, side: dict, won: bool, attacker: bool) -> None:
    screen = r.screen
    x, y, w, h = rect
    tribe = state.tribes.get(side["tribe"])
    color = color_of(tribe) if tribe is not None else (167, 152, 130)
    screen.blit(_gradient_card(w, h, (45, 34, 26), (28, 22, 17), 6), (x, y))
    pygame.draw.rect(screen, _lerp(color, (0, 0, 0), 0.3), rect, 1, border_radius=6)
    pygame.draw.rect(screen, color, (x, y, w, 6), border_top_left_radius=6, border_top_right_radius=6)
    who = "Vous" if side["tribe"] == state.viewer else side["name"]
    role = "ATTAQUANT" if attacker else "DÉFENSEUR"
    screen.blit(r.tiny.render(role, True, GOLD_DIM), (x + 10, y + 12))
    tag = r.tiny.render("VAINQUEUR" if won else "VAINCU", True, GOOD if won else BAD)
    screen.blit(tag, (x + w - 10 - tag.get_width(), y + 12))
    theme.text(screen, who, r.font, INK, (x + 10, y + 28), w - 20)
    kind = {"troupe": "Troupe", "village": "Village", "clan": "Clan"}.get(side["kind"], "Bande")
    lead = f" · {side['leader']}" if side.get("leader") else ""
    theme.text(screen, kind + lead, r.tiny, NOTE, (x + 10, y + 48), w - 20)
    yy = y + 68
    general = side.get("general") or ["", 0]
    rows = [
        (f"Combattants : {side['fighters']} -> {side['fighters_left']}", SOFT),
        (f"Gens : {side['pop']} -> {side['left']}", SOFT),
        (f"Morts : {side.get('killed', side['lost'])}  ·  blessés : {side.get('wounded', 0)}"
         + (f"  ·  {side['fled']} ont fui" if side.get("fled") else "")
         + (f"  ·  {side['pursuit']} perdus dans la fuite" if side.get("pursuit") else ""), BAD if side["lost"] else SOFT),
        (f"Général : {general[0]} (compétence {general[1]})" if general[0] else "Sans général", SOFT),
        (f"Puissance : {side['power']:.0f}".replace(".", ","), SOFT),
    ]
    for text, color_ in rows:
        theme.text(screen, text, r.tiny, color_, (x + 10, yy), w - 20)
        yy += 16
    for name, men, left in side.get("units", [])[:4]:
        theme.text(screen, f"  {name} : {men} -> {left}", r.tiny, (200, 190, 160), (x + 10, yy), w - 20)
        yy += 16
    yy += 4
    for text, sign in side.get("mods", [])[:8]:
        if yy + 14 > y + h - 4:
            break
        c = (178, 205, 140) if sign == "+" else (226, 160, 140)
        theme.text(screen, text, r.tiny, c, (x + 10, yy), w - 20)
        yy += 16


def draw_battle(r, state, mark) -> None:
    rep = mark.report if mark is not None else None
    if rep is None:
        return
    w, h = r.screen.get_size()
    lay = battle_layout(w, h)
    lay = fenetres.place(r, f"fight:{id(mark)}", lay, hit=lambda x, y: fight_panel_hit(r.fight_hits, x, y))
    r.fight_hits = lay
    title_font, head_font = _fonts(r)
    screen = r.screen
    mx, my = fenetres.pointer()
    _frame(r, lay["box"])
    bx, by, bw, bh = lay["box"]
    place = rep.get("place", "")
    screen.blit(title_font.render(f"Bataille {place}".strip(), True, GOLD), (bx + 24, by + 12))
    days = rep.get("days", rep.get("rounds", 0))
    screen.blit(r.tiny.render(f"An {mark.year}  ·  semaine {mark.week}  ·  {days} jour{'s' if days > 1 else ''} de bataille", True, NOTE), (bx + 26, by + 44))
    _plain_button(r, lay["close"], "Fermer", _hover(lay["close"], mx, my))
    att, dfd = rep["attacker"], rep["defender"]
    att_won = rep["winner"] == "attacker"
    mine_won = (att["tribe"] if att_won else dfd["tribe"]) == state.viewer
    mine_in = state.viewer in (att["tribe"], dfd["tribe"])
    # Bandeau de l'issue.
    bar = (bx + 24, by + 64, bw - 48, 30)
    if rep.get("wiped"):
        top, bot = ((40, 70, 40), (40, 30, 23)) if mine_won else ((110, 36, 30), (70, 22, 18))
    elif not mine_in:
        top, bot = (52, 48, 40), (34, 30, 26)
    else:
        top, bot = ((30, 58, 54), (20, 40, 37)) if mine_won else ((90, 40, 32), (56, 26, 20))
    screen.blit(_gradient_card(bar[2], bar[3], top, bot, 6), (bar[0], bar[1]))
    pygame.draw.rect(screen, GOLD_DIM, bar, 1, border_radius=6)
    head = rep.get("headline", "")
    if rep.get("wiped"):
        head = head.upper()
    theme.text_at(screen, head, head_font, INK, bar[0] + bar[2] // 2, bar[1] + (bar[3] - head_font.get_height()) // 2, bar[2] - 20, "center")
    _side(r, state, lay["left"], att, att_won, True)
    _side(r, state, lay["right"], dfd, not att_won, False)
    _graph(r, state, lay["graph"], rep)
    foot = [f"Butin : {rep.get('loot', 0)} vivres"]
    if rep.get("encircled"):
        foot.append("encerclés, sans chemin de repli")
    if rep.get("building"):
        foot.append(f"bâtiment perdu : {rep['building']}")
    fs = r.tiny.render("  ·  ".join(foot), True, SOFT)
    screen.blit(fs, (bx + (bw - fs.get_width()) // 2, by + bh - 34))


def _graph(r, state, rect, rep) -> None:
    """Le moral jour apres jour (deux courbes), les pertes en barres."""
    screen = r.screen
    x, y, w, h = rect
    screen.blit(r.tiny.render("MORAL ET PERTES, JOUR APRÈS JOUR", True, GOLD), (x, y - 16))
    screen.blit(_gradient_card(w, h, (30, 23, 18), (20, 16, 12), 6), (x, y))
    att, dfd = rep["attacker"], rep["defender"]
    ma, md = att["morale"], dfd["morale"]
    n = max(len(ma), len(md))
    top = max(100.0, max(ma + md))
    bottom = min(0.0, min(ma + md))
    span = max(1.0, top - bottom)
    inner = (x + 26, y + 8, w - 34, h - 36)
    ix, iy, iw, ih = inner

    def py(v):
        return iy + ih - (v - bottom) / span * ih

    for level in (0, 25, 50, 75, 100):
        if bottom <= level <= top:
            yy = int(py(level))
            col = (120, 60, 50) if level == battle.ROUT else (50, 38, 29)
            pygame.draw.line(screen, col, (ix, yy), (ix + iw, yy))
            screen.blit(r.tiny.render(str(level), True, (124, 105, 86)), (x + 3, yy - 7))
    rout = r.tiny.render("déroute", True, (160, 80, 66))
    screen.blit(rout, (ix + iw - rout.get_width(), int(py(battle.ROUT)) + 1))
    step = iw / max(1, n - 1)
    # Pertes par passe (barres), sous les courbes.
    hits_a, hits_d = att["hits"], dfd["hits"]
    most = max(hits_a + hits_d + [1.0])
    for i in range(1, n):
        cx = ix + step * i
        for k, (hits, side) in enumerate(((hits_a, att), (hits_d, dfd))):
            if i - 1 >= len(hits):
                continue
            tribe = state.tribes.get(side["tribe"])
            col = _lerp(color_of(tribe) if tribe else (167, 152, 130), (0, 0, 0), 0.45)
            bh_ = int(28 * hits[i - 1] / most)
            pygame.draw.rect(screen, col, (int(cx - 9 + k * 9), iy + ih - bh_, 8, bh_))
    for side, vals in ((att, ma), (dfd, md)):
        tribe = state.tribes.get(side["tribe"])
        col = color_of(tribe) if tribe else (219, 204, 176)
        pts = [(ix + step * i, py(v)) for i, v in enumerate(vals)]
        if len(pts) == 1:
            pts.append((ix + step, pts[0][1]))
        pygame.draw.lines(screen, _lerp(col, (0, 0, 0), 0.5), False, pts, 4)
        pygame.draw.lines(screen, col, False, pts, 2)
        for p in pts[: len(vals)]:
            _aacircle(screen, int(p[0]), int(p[1]), 3, col, fill=col)
    for i in range(n):
        lab = r.tiny.render("départ" if i == 0 else str(i), True, NOTE)
        screen.blit(lab, (int(ix + step * i - lab.get_width() / 2), iy + ih + 6))
