"""Les ecrans d'avant la partie (dans le style des autres fenetres : cadre
dore, cartes en degrade) :
  - le MENU DE DEMARRAGE, sur la planete qui tourne : Continuer (la partie
    sauvegardee, resumee), Nouvelle partie, Multijoueur, Quitter ;
  - la CREATION DE LA TRIBU : son nom (ecrit, ou tire au hasard), sa
    couleur, et START_BONUS_PICKS bonus de depart choisis dans le pool
    (tech.START_BONUSES), actifs START_BONUS_YEARS ans. En multijoueur, le
    meme ecran (mode "host" ou "join" : l'adresse de l'hote en plus) ;
  - le MULTIJOUEUR : son menu (heberger, rejoindre, reprendre), le SALON
    (les quatre places, prets, discussion) et, en partie, le bandeau des
    joueurs et la discussion (draw_mp_overlay).
Les *_layout et *_hit sont purs (tests) ; draw_* dessinent.
"""

from __future__ import annotations

import math

import numpy as np
import pygame

from src.kora import __version__, cloche, fenetres, globe, net, planets, reel, session, tech, theme
from src.kora.render_tech import (
    GOLD,
    GOLD_DEEP,
    GOLD_DIM,
    INK,
    NOTE,
    SOFT,
    _button,
    _fit,
    _fonts,
    medallion,
)
from src.kora.theme import C, _gradient_card
from src.kora.render_village import _frame, _hover, _plain_button
from src.kora.gamestate import human_dead
from src.kora.peoples import CULTURES, make_name
from src.kora.globe_draw import Planet
from src.kora.layout import HUD_HEIGHT

# Couleurs proposees au joueur (le bleu et le vert sont ceux des grands peuples IA).
PALETTE = (
    (220, 70, 70),
    (230, 140, 50),
    (225, 190, 70),
    (190, 120, 70),
    (225, 110, 170),
    (160, 100, 210),
    (60, 190, 190),
    (225, 225, 215),
    (150, 95, 60),
    (170, 40, 60),
)
NAME_MAX = 20
# Recul de la camera sur la planete du menu, et son decalage vers la droite.
TITLE_ZOOM = 0.34
TITLE_SHIFT = 0.17
# L'icone de chaque bonus de depart (theme.ICON_FILES).
BONUS_ICONS = {
    "bonus:aurochs": "bison", "bonus:bois": "baies", "bonus:rivages": "peche", "bonus:froid": "froid",
    "bonus:prevoyants": "cache", "bonus:fertiles": "gens", "bonus:guerriers": "hache", "bonus:eclaireurs": "voir",
    "bonus:conteurs": "feu", "bonus:rassembleur": "chef", "bonus:diplomates": "peuples", "bonus:campeurs": "camp",
}
TITLE_ITEMS = (
    ("continuer", "Continuer"),
    ("nouvelle", "Nouvelle partie"),
    ("tutoriel", "Tutoriel"),
    ("charger", "Charger une partie"),
    ("multijoueur", "Multijoueur"),
    ("reglages", "Réglages"),
    ("quitter", "Quitter"),
)


def _big_font(r, size: int):
    """Les petites capitales de la charte (titres du menu)."""
    return theme.font_file("sc-bold", size)


# --- menu de demarrage -----------------------------------------------------------


def title_layout(width: int, height: int) -> dict:
    x = max(40, int(width * 0.07))
    top = max(160, int(height * 0.36))
    bw = 360
    buttons = {}
    y = top
    for key, _label in TITLE_ITEMS:
        h = 58 if key == "continuer" else 46
        buttons[key] = (x, y, bw, h)
        y += h + 12
    return {"buttons": buttons, "title": (x, max(40, int(height * 0.12))), "panel": (0, 0, x + bw + 60, height)}


def title_hit(lay: dict, mx: int, my: int, can_continue: bool = True, can_load: bool = True):
    for key, rect in lay["buttons"].items():
        if _hover(rect, mx, my):
            if key == "continuer" and not can_continue:
                return None
            if key == "charger" and not can_load:
                return None
            return key
    return None


# LA PLANETE DU MENU ATTEND SOUS UNE FENETRE (2026-12-02, un testeur : la
# creation du peuple a 40 ms par image, immobile). Sous la fenetre de
# creation du peuple ou du salon (un voile sombre, une grande fenetre), la
# planete ne tourne plus : son image est reprise telle quelle (4 ms au lieu
# de 37). Fenetre fermee, elle repart d'ou elle etait (pas de saut).
_SPIN = {"last": None, "paused": 0.0, "covered": None}


def _title_yaw(t: float) -> float:
    last, covered = _SPIN["last"], _SPIN["covered"]
    if last is not None and covered is not None and covered >= last and t > last:
        _SPIN["paused"] += t - last
    if last is not None and t < last:
        _SPIN["paused"] = 0.0  # un autre menu, une autre horloge : on repart
    _SPIN["last"] = t
    return 0.8 + (t - _SPIN["paused"]) * 0.03


def cover_title(t: float) -> None:
    """Une fenetre couvre le menu a l'image `t` : la planete attend."""
    _SPIN["covered"] = t


def draw_title_backdrop(r, scene, t: float) -> None:
    """Le fond du menu : la planete qui tourne, la nuit a gauche. Pendant que
    le menu attend le joueur, la partie se prepare un peu a chaque image
    (theme.prepare_step : polices, grains, grandes surfaces des ecrans ;
    3 ms au plus) : leur premiere ouverture ne la paie plus."""
    screen = r.screen
    w, h = screen.get_size()
    theme.prepare_step((w, h))
    yaw = _title_yaw(t)
    # La planete du menu a son propre calque, tout eclaire : celui de la
    # partie (et son brouillard) n'est pas touche.
    mode, planet = r.map_mode, r._planet
    r.map_mode = "relief"
    r._planet = title_planet(r, scene.world)
    r._layer_key = getattr(r, "_title_key", None)
    r._draw_sphere(scene, yaw, 0.35, TITLE_ZOOM)
    r._title_key = r._layer_key
    r.map_mode, r._planet = mode, planet
    r._layer_key = None
    shift = title_shift(w, h)
    screen.scroll(shift, 0)
    screen.fill(C.nuit, (0, 0, shift, h))
    # La nuit a gauche, sous le menu ; une chaleur de feu en bas.
    key = ("title_veil", w, h)
    veil = theme._PANELS.get(key)
    if veil is None:
        veil = title_veil(w, h)
        theme._PANELS[key] = veil
    screen.blit(veil, (0, 0))


def title_shift(w: int, h: int) -> int:
    """Le decalage de la planete du menu vers la droite : au milieu de la place
    laissee a droite de la colonne du menu (jamais moins qu'avant sur un grand
    ecran), mais entiere dans la fenetre (une petite fenetre la coupait)."""
    col = title_layout(w, h)["panel"][2]
    _cx, _cy, focal, dist = globe.view_params(TITLE_ZOOM, w, h, HUD_HEIGHT)
    radius = focal / math.sqrt(max(1e-6, dist * dist - 1.0))
    room = int(w / 2 - radius - 12)
    return max(0, min(max(int(w * TITLE_SHIFT), col // 2), room))


def _fade(n: int, solid: float, end: float):
    """1 jusqu'a `solid`, 0 a partir de `end`, une pente douce entre les deux
    (smoothstep : ni marche ni angle) ; un tableau de n valeurs."""
    x = np.arange(n, dtype=np.float64)
    s = np.clip((end - x) / max(1.0, end - solid), 0.0, 1.0)
    return s * s * (3.0 - 2.0 * s)


def title_veil(w: int, h: int) -> pygame.Surface:
    """LE VOILE DU MENU SANS BORD NET (2026-12-04, le joueur : un bord
    vertical franc dans une petite fenetre). Avant : une nuit sur 780 px et une
    chaleur sur 700 px, en pixels fixes, et la chaleur dessinee PAR-DESSUS la
    nuit la remplacait (pygame.draw ne melange pas) : un rectangle clair a
    bord droit sur la planete des que la fenetre est petite. Maintenant les
    deux se melangent (la chaleur sur la nuit), et leur largeur suit la
    colonne du menu : pleines sous le menu, elles s'eteignent en pente douce
    sur un quart d'ecran au-dela. Pas de bord ni en largeur ni en hauteur."""
    col = title_layout(w, h)["panel"][2]
    solid = col * 0.55
    end = float(min(w, col + max(220, int(w * 0.2))))
    width = max(1, int(end))
    gx = _fade(width, solid, end)                       # la largeur
    band = min(260, h // 2)
    y = np.arange(h, dtype=np.float64)
    gy = np.clip((y - (h - band)) / band, 0.0, 1.0)
    gy = gy * gy * (3.0 - 2.0 * gy)                     # la hauteur (chaleur)
    a_night = (225.0 * gx)[:, None] * np.ones((1, h))
    a_warm = 60.0 * gx[:, None] * gy[None, :]
    # La chaleur SUR la nuit (melange « par-dessus », comme un blit).
    keep = a_night * (1.0 - a_warm / 255.0)
    alpha = a_warm + keep
    safe = np.where(alpha > 0, alpha, 1.0)
    veil = pygame.Surface((width, h), pygame.SRCALPHA)
    rgb = pygame.surfarray.pixels3d(veil)
    for i, (night, warm) in enumerate(zip(C.nuit, C.ocre_sombre)):
        rgb[:, :, i] = np.clip((warm * a_warm + night * keep) / safe, 0, 255).astype(np.uint8)
    del rgb
    al = pygame.surfarray.pixels_alpha(veil)
    al[:, :] = np.clip(np.rint(alpha), 0, 255).astype(np.uint8)
    del al
    return veil


def message_box(w: int, h: int) -> tuple:
    """La place du message sous les boutons du menu (draw_title)."""
    x, y, _bw, bh = title_layout(w, h)["buttons"]["quitter"]
    return (x, y + bh + 16, 560, 22)


def draw_title(r, scene, save_info: dict | None, t: float, message: str = "", saves: int = 0) -> None:
    """Le menu de demarrage. `scene` : un objet avec .world (la planete),
    dessinee sans brouillard et qui tourne lentement."""
    draw_title_backdrop(r, scene, t)
    screen = r.screen
    w, h = screen.get_size()
    lay = title_layout(w, h)
    r.title_hits = lay
    tx, ty = lay["title"]
    lh = _logo(screen, tx, ty - 8, t)
    theme.text(screen, "Du feu aux premiers villages", "recit", C.lin, (tx + 6, ty + lh - 6))
    theme.stroke(screen, tx + 2, ty + lh + 26, 340, C.ocre, 3)
    mx, my = pygame.mouse.get_pos()
    for key_, label in TITLE_ITEMS:
        rect = lay["buttons"][key_]
        on = (key_ != "continuer" or save_info is not None) and (key_ != "charger" or saves > 0)
        hover = on and _hover(rect, mx, my)
        x, y, bw, bh = rect
        if key_ == "continuer":
            theme.button(screen, rect, "", "principal", on, hover)
            lab = theme.font_file("sc-bold", 22)
            img = lab.render(label, True, C.nuit if on else C.cendre)
            screen.blit(img, (x + (bw - img.get_width()) // 2, y + 6))
            if save_info is not None:
                info = f"{save_info['name']}  ·  an {save_info['year']}  ·  {save_info['population']} personnes"
                if save_info.get("villages"):
                    info += f"  ·  {save_info['villages']} village{'s' if save_info['villages'] > 1 else ''}"
                if save_info.get("dead"):
                    info += "  ·  peuple disparu"
            else:
                info = "Aucune partie sauvegardée"
            theme.text(screen, theme.fit(theme.font("mini_gras"), info, bw - 20), "mini_gras", (58, 26, 10) if on else C.cendre, (x + (bw - theme.font("mini_gras").size(theme.fit(theme.font("mini_gras"), info, bw - 20))[0]) // 2, y + bh - 21))
        elif key_ == "quitter":
            theme.button(screen, rect, label, "discret", True, hover, role="h3")
        elif key_ == "charger" and saves:
            theme.button(screen, rect, f"{label} ({saves})", "second", on, hover, role="h3")
        elif key_ == "tutoriel":
            # Le tutoriel se lance d'ici (dans la partie, plus de bouton : F1).
            theme.button(screen, rect, label, "second", on, hover, icon_key="boussole", role="h3")
        else:
            theme.button(screen, rect, label, "second", on, hover, role="h3")
    if message:
        x, y, bw, _bh = message_box(w, h)
        theme.text(screen, message, "petit_gras", C.alerte, (x, y), bw)
    theme.text(screen, f"version {__version__}", "mini", C.cendre, (14, h - 24))
    theme.text(screen, "Icônes : game-icons.net (CC BY 3.0) · Polices : Alegreya (OFL)", "mini", (92, 80, 68), (w - 420, h - 24))


# --- les reglages ----------------------------------------------------------------
# Une fenetre (menu de demarrage et menu de la partie) : le volume de la
# musique (curseur, - et +), la musique coupee ou non, "Ecouter" pour
# l'essayer ; les arrets du temps que le joueur demande (partie.Settings.
# pauses), TOUS A NON PAR DEFAUT (2026-12-20 : il tient le temps ; partie.
# PAUSE_DEFAULT). Les reglages vont dans reglages.json (persist.save_prefs).
VOLUME_STEP = 0.1
# Les arrets qu'il peut demander : (le clic, la sorte, quand le temps
# s'arrete, le detail en une ligne : ce que « Oui » fait, rien d'autre). Une
# carte : son arrivee (partie.PAUSE_GROUP_WEEKS les groupe), et sa derniere
# semaine, ou elle s'ouvre (partie.Play._week_pauses). La faim
# arrete le temps a son annonce (geste ou non, depuis le tour 8 quater), de
# nouveau si elle s'aggrave beaucoup, et aux premiers morts de CHAQUE bande,
# une fois par faim (2026-12-12, le testeur de non-regression 2 : « un geste
# qui sauve » ne disait plus vrai, et « les premiers morts » d'une bande
# nommee avec une autre ne l'arretaient pas ; partie.Play._hunger_warning,
# HUNGER_TOLD_BEFORE) ; ou une semaine avant, si un arret vient alors (une
# carte, la faim d'une autre) : il les dit, « premiers morts dans 1 sem. ».
PAUSE_ROWS = (
    ("pause_decision", "decision", "Une carte attend votre choix", "À son arrivée, puis à sa dernière semaine, où elle s'ouvre."),
    ("pause_famine", "famine", "La faim menace une bande", "Annonce, aggravation, premiers morts de chaque bande (ou 1 sem. avant)."),
    # 2026-12-11, tour 8 (partie.SCREEN_WORDS) : l'arbre, les grands écrans.
    # Chaque ligne tient sur sa ligne (tour 8 bis, le testeur A : les deux
    # premieres etaient coupees, et la bulle du texte coupe cachait le bouton
    # du dessous ; tests/test_ce_qu_on_voit).
    ("pause_ecran", "ecran", "Vous ouvrez un grand écran", "Savoirs, Décisions, Pays... : le fermer relance le temps."),
    # 2026-12-12, tour 8 ter (partie.PAUSE_PREFS « recherche ») : un savoir
    # fini ou devenu possible, rien a l'etude.
    ("pause_recherche", "recherche", "Rien n'est à l'étude", "Un savoir fini ou à portée : en choisir un relance le temps."),
)

PAUSE_FOOT = "À non, vous seul arrêtez le temps (Espace). Sans effet à plusieurs."
# Le monde realiste (reel.moves) : l'eau et les nuages de l'inconnu.
MOVES_LABEL = "L'eau et les nuages de la carte bougent"


def settings_layout(width: int, height: int, recherche: bool = True) -> dict:
    """recherche : la ligne « Rien n'est à l'étude » ; non, l'arbre pousse tout seul (arbre.py) et le reste remonte."""
    moins = 0 if recherche else 55
    bw, bh = 520, 622 - moins
    bx, by = (width - bw) // 2, max(8, (height - bh) // 2)
    track = (bx + 40, by + 128, bw - 80 - 120, 14)
    minus = (track[0] + track[2] + 16, by + 118, 44, 34)
    plus = (minus[0] + 52, by + 118, 44, 34)
    toggle = (bx + 40, by + 176, 210, 36)
    listen = (bx + bw - 40 - 210, by + 176, 210, 36)
    pause_decision = (bx + bw - 40 - 130, by + 256, 130, 34)
    pause_famine = (bx + bw - 40 - 130, by + 311, 130, 34)
    pause_ecran = (bx + bw - 40 - 130, by + 366, 130, 34)
    pause_recherche = {"pause_recherche": (bx + bw - 40 - 130, by + 421, 130, 34)} if recherche else {}
    monde = (bx + bw - 40 - 130, by + 508 - moins, 130, 34)
    close = (bx + (bw - 180) // 2, by + bh - 56, 180, 38)
    return {"box": (bx, by, bw, bh), "track": track, "minus": minus, "plus": plus, "toggle": toggle, "listen": listen,
            "pause_decision": pause_decision, "pause_famine": pause_famine, "pause_ecran": pause_ecran,
            **pause_recherche, "foot": (bx + 30, by + 480 - moins), "monde": monde, "close": close}


def settings_hit(lay: dict, mx: int, my: int):
    if not lay:
        return None
    for key in ("minus", "plus", "toggle", "listen", "pause_decision", "pause_famine", "pause_ecran", "pause_recherche", "monde", "close"):
        if key in lay and _hover(lay[key], mx, my):
            return key
    x, y, w, h = lay["track"]
    if x - 6 <= mx <= x + w + 6 and y - 10 <= my <= y + h + 10:
        return "track"
    if _hover(lay["box"], mx, my):
        return "panel"
    return "dehors"


def settings_value(lay: dict, mx: int) -> float:
    """Le volume sous la souris, sur le curseur (par pas de 5 %)."""
    x, _y, w, _h = lay["track"]
    v = max(0.0, min(1.0, (mx - x) / max(1, w)))
    return round(v * 20) / 20


def draw_settings(r, volume: float, on: bool, listening: bool, pauses: dict | None = None, recherche: bool = True) -> None:
    screen = r.screen
    w, h = screen.get_size()
    lay = settings_layout(w, h, recherche)
    r.settings_hits = lay
    theme.veil(screen, 150)
    bx, by, bw, bh = lay["box"]
    theme.panel(screen, lay["box"], "pierre")
    theme.text(screen, "Réglages", "h1", C.ocre_jaune, (bx + 30, by + 18))
    theme.text(screen, "La musique de guerre : elle ne joue que quand vous êtes en guerre.", "petit", C.lin, (bx + 30, by + 66), bw - 60)
    # Ouverte sous la souris immobile (Settings.show) : rien ne s'allume
    # avant qu'elle bouge (fenetres.pointer ; 2026-12-12, tour 8 quater).
    mx, my = fenetres.pointer()
    x, y, tw, th = lay["track"]
    theme.text(screen, f"Volume de la musique : {round(volume * 100)} %" + ("" if on else " (coupée)"), "petit_gras", C.os if on else C.cendre, (x, y - 26))
    theme.bar(screen, lay["track"], volume, C.ocre if on else C.cendre)
    knob = (x + int(tw * volume), y + th // 2)
    pygame.draw.circle(screen, C.braise if on else C.cendre, knob, 10)
    pygame.draw.circle(screen, C.nuit, knob, 10, 2)
    theme.button(screen, lay["minus"], "-", "second", True, _hover(lay["minus"], mx, my))
    theme.button(screen, lay["plus"], "+", "second", True, _hover(lay["plus"], mx, my))
    theme.button(screen, lay["toggle"], "Couper la musique" if on else "Remettre la musique", "second", True, _hover(lay["toggle"], mx, my))
    theme.button(screen, lay["listen"], "Arrêter l'écoute" if listening else "Écouter", "second", on, on and _hover(lay["listen"], mx, my))
    # Les arrets qu'il peut demander (partie.Play._week_done) : une ligne
    # chacun, son bouton dit ce qui est choisi ; un clic change.
    pauses = pauses or {}
    theme.text(screen, "Arrêter le temps tout seul quand (non par défaut) :", "petit_gras", C.os, (bx + 30, by + 228))
    for key, kind, label, always in PAUSE_ROWS:
        if key not in lay:
            continue
        rect = lay[key]
        yes = bool(pauses.get(kind))
        theme.text(screen, label, "petit", C.lin if yes else C.cendre, (bx + 40, rect[1] + 8), rect[0] - bx - 52)
        theme.button(screen, rect, "Oui" if yes else "Non", "principal" if yes else "second", True, _hover(rect, mx, my))
        theme.text(screen, always, "mini", C.cendre, (bx + 40, rect[1] + rect[3] + 3), bw - 80)
    theme.text(screen, PAUSE_FOOT, "mini", C.cendre, lay["foot"], bw - 60)
    if reel.on():
        yes = reel.moves()
        theme.text(screen, MOVES_LABEL, "petit_gras", C.os, (bx + 30, lay["monde"][1] + 8), lay["monde"][0] - bx - 42)
        theme.button(screen, lay["monde"], "Oui" if yes else "Non", "principal" if yes else "second", True, _hover(lay["monde"], mx, my))
    theme.button(screen, lay["close"], "Fermer [Échap]", "second", True, _hover(lay["close"], mx, my))


# --- charger une partie ----------------------------------------------------------
# Toutes les sauvegardes (persist.list_saves), la plus recente d'abord : le
# peuple, l'annee, les gens, la date ; Jouer ; Supprimer (un second clic
# confirme : la sauvegarde va a la corbeille).
LOAD_ROW = 64
LOAD_W = 760
_MONTHS = ("janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc.")


def saved_when(when: float) -> str:
    """'le 9 oct. à 20:15' (l'heure de la machine)."""
    import time as _time

    t = _time.localtime(when)
    return f"le {t.tm_mday} {_MONTHS[t.tm_mon - 1]} {t.tm_year} à {t.tm_hour:02d}:{t.tm_min:02d}"


def load_layout(width: int, height: int, n: int, scroll: int = 0) -> dict:
    # A gauche, comme le menu de demarrage, sur un panneau de pierre.
    bx = max(40, int(width * 0.07))
    bw = min(LOAD_W, width - bx - 60)
    by = max(40, int(height * 0.10))
    list_top = by + 96
    fits = max(1, (height - 120 - list_top) // (LOAD_ROW + 8))
    scroll = max(0, min(scroll, max(0, n - fits)))
    rows = []
    for i in range(scroll, min(n, scroll + fits)):
        y = list_top + (i - scroll) * (LOAD_ROW + 8)
        row = (bx, y, bw, LOAD_ROW)
        rows.append({
            "index": i,
            "row": row,
            "play": (bx + bw - 14 - 120, y + (LOAD_ROW - 34) // 2, 120, 34),
            "trash": (bx + bw - 14 - 120 - 10 - 120, y + (LOAD_ROW - 34) // 2, 120, 34),
        })
    back = (bx, height - 96, 200, 40)
    return {"box": (bx, by, bw, height - by - 40), "rows": rows, "back": back, "scroll": scroll, "fits": fits, "list": (bx, list_top, bw, fits * (LOAD_ROW + 8))}


def load_hit(lay: dict, mx: int, my: int, saves: list):
    if not lay:
        return None
    if _hover(lay["back"], mx, my):
        return "retour"
    for row in lay["rows"]:
        if row["index"] >= len(saves):
            continue
        if _hover(row["trash"], mx, my):
            return f"suppr:{row['index']}"
        if _hover(row["play"], mx, my) and saves[row["index"]]["info"] is not None:
            return f"jouer:{row['index']}"
    return None


def draw_load(r, scene, saves: list, t: float, scroll: int = 0, confirm: int | None = None, message: str = "") -> None:
    """La page des sauvegardes, sur la planete du menu."""
    draw_title_backdrop(r, scene, t)
    screen = r.screen
    w, h = screen.get_size()
    lay = load_layout(w, h, len(saves), scroll)
    r.load_hits = lay
    bx, by, bw, _bh = lay["box"]
    theme.panel(screen, (bx - 24, by - 24, bw + 48, h - by - 16), "pierre")
    theme.text(screen, "Charger une partie", "h1", C.ocre_jaune, (bx, by))
    theme.text(screen, "La plus récente d'abord. Supprimer : la sauvegarde va à la corbeille (un dossier à côté).", "petit", C.lin, (bx, by + 44), bw)
    mx, my = pygame.mouse.get_pos()
    if not saves:
        theme.text(screen, "Aucune partie sauvegardée.", "petit", C.cendre, (bx, by + 100))
    for row in lay["rows"]:
        s = saves[row["index"]]
        x, y, rw, rh = row["row"]
        theme.panel(screen, row["row"], "carte")
        info = s["info"]
        if info is not None:
            color = info.get("color") or (200, 200, 200)
            pygame.draw.rect(screen, color, (x + 12, y + 12, 8, rh - 24), border_radius=3)
            head = info["name"] + ("  ·  peuple disparu" if info.get("dead") else "")
            theme.text(screen, head, "h3", C.os, (x + 32, y + 8))
            line = f"an {info['year']}  ·  {info['population']} personnes"
            if info.get("villages"):
                line += f"  ·  {info['villages']} village{'s' if info['villages'] > 1 else ''}"
            line += f"  ·  sauvée {saved_when(s['time'])}"
            if info.get("game_version"):
                line += f"  ·  version {info['game_version']}"
            theme.text(screen, theme.fit(theme.font("mini"), line, rw - 300), "mini", C.lin, (x + 32, y + 38))
            theme.button(screen, row["play"], "Jouer", "principal", True, _hover(row["play"], mx, my))
        else:
            theme.text(screen, s["path"].name, "h3", C.cendre, (x + 32, y + 8))
            theme.text(screen, f"Ne se lit pas (autre version du jeu ?)  ·  {saved_when(s['time'])}", "mini", C.cendre, (x + 32, y + 38))
        sure = confirm == row["index"]
        theme.button(screen, row["trash"], "Confirmer ?" if sure else "Supprimer", "second", True, _hover(row["trash"], mx, my))
    if len(saves) > lay["fits"]:
        lx, ly, lw, lh = lay["list"]
        track = (lx + lw + 8, ly, 5, lh - 8)
        pygame.draw.rect(screen, C.cuir, track, border_radius=2)
        th = max(18, int(track[3] * lay["fits"] / len(saves)))
        ty = track[1] + int((track[3] - th) * lay["scroll"] / max(1, len(saves) - lay["fits"]))
        pygame.draw.rect(screen, C.ocre_jaune, (track[0], ty, 5, th), border_radius=2)
    theme.button(screen, lay["back"], "Retour [Échap]", "second", True, _hover(lay["back"], mx, my))
    if message:
        theme.text(screen, message, "petit_gras", C.alerte, (lay["back"][0] + 220, lay["back"][1] + 10), bw - 240)


# --- creation de la tribu -----------------------------------------------------------


def setup_layout(width: int, height: int) -> dict:
    bw = min(1180, width - 40)
    bh = min(720, height - 30)
    bx = (width - bw) // 2
    by = (height - bh) // 2
    name = (bx + 30, by + 112, 320, 36)
    randomize = (name[0] + name[2] + 10, name[1] + 3, 120, 30)
    colors = []
    cx = randomize[0] + randomize[2] + 40
    for i in range(len(PALETTE)):
        colors.append((cx + i * 38, name[1] + 2, 30, 30))
    cols, rows = 4, 3
    top = by + 204
    gap = 12
    card_w = (bw - 60 - (cols - 1) * gap) // cols
    card_h = max(88, min(128, (by + bh - 90 - top - (rows - 1) * gap) // rows))
    cards = {}
    for i, bid in enumerate(tech.START_BONUSES):
        c, rr = i % cols, i // cols
        cards[bid] = (bx + 30 + c * (card_w + gap), top + rr * (card_h + gap), card_w, card_h)
    start = (bx + bw - 30 - 260, by + bh - 62, 260, 42)
    back = (start[0] - 16 - 160, start[1] + 4, 160, 34)
    # Rejoindre une partie : l'adresse de l'hote, en bas a gauche.
    address = (bx + 30, start[1] + 6, min(330, back[0] - bx - 60), 32)
    # La planete (0.20) : < vignette, nom, continents > ; en bas a gauche.
    planet = (bx + 30, start[1] - 6, min(430, back[0] - bx - 60), 52)
    px, py, pw, ph = planet
    planet_prev = (px, py + 11, 30, 30)
    planet_next = (px + pw - 30, py + 11, 30, 30)
    return {
        "box": (bx, by, bw, bh), "name": name, "random": randomize, "colors": colors, "cards": cards, "start": start, "back": back, "address": address,
        "planet": planet, "planet_prev": planet_prev, "planet_next": planet_next,
    }


def setup_hit(lay: dict, mx: int, my: int, mode: str = "solo"):
    for key in ("start", "back", "random", "name"):
        if _hover(lay[key], mx, my):
            return key
    if mode == "join" and _hover(lay["address"], mx, my):
        return "address"
    if mode != "join":
        for key in ("planet_prev", "planet_next"):
            if _hover(lay[key], mx, my):
                return key
    for i, rect in enumerate(lay["colors"]):
        if _hover(rect, mx, my):
            return f"color:{i}"
    for bid, rect in lay["cards"].items():
        if _hover(rect, mx, my):
            return f"bonus:{bid}"
    return None


START_LABEL = {"solo": "Commencer la partie", "host": "Ouvrir le salon", "join": "Rejoindre"}


def draw_setup(r, setup: dict, t: float, save_info: dict | None, hint: str = "") -> None:
    """setup : {"name", "color", "bonuses" (liste), "typing" (False, True :
    le nom, "address" : l'adresse), "mode" (solo, host, join), "address"}."""
    title_font, head_font, _era, _num = _fonts(r)
    screen = r.screen
    w, h = screen.get_size()
    lay = setup_layout(w, h)
    r.setup_hits = lay
    mx, my = pygame.mouse.get_pos()
    theme.flat_veil(screen, (6, 8, 12, 170))
    cover_title(t)
    _frame(r, lay["box"])
    bx, by, bw, bh = lay["box"]
    theme.title(screen, "Votre peuple", bx + 30, by + 18, "titre")
    theme.text(screen, "On vient de maîtriser le feu. Nommez votre peuple, donnez-lui sa couleur et ses forces de départ.", "recit_petit", C.lin, (bx + 32, by + 62))
    # Le nom.
    theme.text(screen, "Nom du peuple", "etiquette", C.ocre_jaune, (lay["name"][0], lay["name"][1] - 20))
    nx, ny, nw, nh = lay["name"]
    mode = setup.get("mode", "solo")
    typing = setup.get("typing") is True
    screen.blit(_gradient_card(nw, nh, (29, 22, 17), (20, 16, 12), 6), (nx, ny))
    pygame.draw.rect(screen, GOLD if typing else GOLD_DEEP, lay["name"], 2 if typing else 1, border_radius=6)
    text = setup.get("name", "")
    caret = "|" if typing and int(t * 2) % 2 == 0 else ""
    screen.blit(head_font.render(text + caret, True, INK), (nx + 10, ny + (nh - head_font.get_height()) // 2))
    _button(screen, r.small, lay["random"], "Au hasard", True, _hover(lay["random"], mx, my))
    # La couleur.
    theme.text(screen, "Couleur", "etiquette", C.ocre_jaune, (lay["colors"][0][0], lay["name"][1] - 20))
    for i, rect in enumerate(lay["colors"]):
        color = PALETTE[i]
        chosen = tuple(setup.get("color", ())) == color
        cx, cy, cw, ch = rect
        pygame.draw.rect(screen, color, rect, border_radius=5)
        pygame.draw.rect(screen, (239, 228, 204) if chosen else (38, 29, 22), rect, 3 if chosen else 1, border_radius=5)
    # Les bonus.
    picks = list(setup.get("bonuses", []))
    head = f"BONUS DE DÉPART  ·  choisissez-en {tech.START_BONUS_PICKS} ({len(picks)}/{tech.START_BONUS_PICKS})  ·  ils durent {tech.START_BONUS_YEARS} ans, puis s'éteignent"
    first = min(r_[1] for r_ in lay["cards"].values())
    screen.blit(r.tiny.render(head, True, GOLD), (bx + 30, first - 22))
    pygame.draw.line(screen, GOLD_DEEP, (bx + 30, first - 6), (bx + bw - 30, first - 6))
    for bid, rect in lay["cards"].items():
        bonus = tech.START_BONUSES[bid]
        chosen = bid in picks
        x, y, cw, ch = rect
        hover = _hover(rect, mx, my)
        top, bot = ((86, 70, 38), (54, 43, 24)) if chosen else (((67, 50, 36), (39, 30, 23)) if hover else ((52, 40, 30), (34, 25, 20)))
        screen.blit(_gradient_card(cw, ch, top, bot, 7), (x, y))
        pygame.draw.rect(screen, GOLD if chosen else (GOLD_DEEP if hover else (95, 72, 51)), rect, 2 if chosen else 1, border_radius=7)
        med = theme.medallion(BONUS_ICONS.get(bid, "feu"), 16, "connu" if chosen else "normal")
        screen.blit(med, (x + 6, y + 6))
        theme.text(screen, bonus.name, r.small, INK, (x + 46, y + 9), cw - 52)
        yy = y + 30
        yy += 15 * len(theme.lines(screen, bonus.about, r.tiny, SOFT, (x + 46, yy), cw - 54, 2, 15))
        yy += 3
        effects = tech.start_bonus_lines(bonus)
        for k_line, line in enumerate(effects):
            room = (y + ch - 4 - yy) // 15
            if room < 1:
                # Ce qui n'a pas la place se lit au survol de la carte.
                theme.cut_at(screen, rect, "\n".join(effects))
                break
            pygame.draw.polygon(screen, (178, 205, 140), [(x + 12, yy + 3), (x + 18, yy + 7), (x + 12, yy + 11)])
            yy += 15 * len(theme.lines(screen, line, r.tiny, (178, 205, 140), (x + 24, yy), cw - 30, min(3, room), 15))
        if chosen:
            pygame.draw.circle(screen, GOLD, (x + cw - 14, y + 14), 8)
            pygame.draw.lines(screen, (40, 30, 14), False, [(x + cw - 18, y + 14), (x + cw - 15, y + 17), (x + cw - 10, y + 11)], 2)
    if mode != "join":
        _draw_planet_pick(r, lay, setup.get("planet", planets.RANDOM), mx, my)
    # En bas : resume (ou l'adresse de l'hote), avertissement, boutons.
    sx, sy = lay["planet"][0] + lay["planet"][2] + 16, lay["start"][1] + 4
    if mode == "join":
        ax, ay, aw, ah = lay["address"]
        on = setup.get("typing") == "address"
        screen.blit(r.tiny.render("ADRESSE DE L'HÔTE (il la voit dans son salon)", True, GOLD_DIM), (ax, ay - 16))
        screen.blit(_gradient_card(aw, ah, (29, 22, 17), (20, 16, 12), 6), (ax, ay))
        pygame.draw.rect(screen, GOLD if on else GOLD_DEEP, lay["address"], 2 if on else 1, border_radius=6)
        addr = setup.get("address", "")
        shown = addr + ("|" if on and int(t * 2) % 2 == 0 else "")
        if not addr and not on:
            screen.blit(r.small.render("ex. 192.168.1.20", True, (130, 113, 96)), (ax + 10, ay + 8))
        else:
            theme.text(screen, shown, r.small, INK, (ax + 10, ay + 8), aw - 16)
        # Une image gardee par le mode debug ne montre pas cette adresse.
        cloche.cacher(lay["address"])
        if hint:
            theme.text(screen, hint, r.tiny, (236, 170, 90), (ax + aw + 14, ay + 9), lay["back"][0] - ax - aw - 30)
    else:
        # Le resume (le nom, les bonus) : sur deux ou trois lignes s'il le faut,
        # coupe entre deux bonus, jamais au milieu d'un nom (« Prévo… » sinon).
        width = lay["back"][0] - sx - 20
        names = [tech.START_BONUSES[b].name for b in picks] or ["aucun bonus choisi"]
        lines = [f"{text or '?'}  ·  {names[0]}"]
        if r.small.size(lines[0])[0] > width:
            lines = [text or "?", names[0]]
        for name in names[1:]:
            if r.small.size(f"{lines[-1]}, {name}")[0] <= width:
                lines[-1] += ", " + name
            else:
                lines[-1] += ","
                lines.append(name)
        mid = lay["back"][1] + lay["back"][3] // 2
        ly = mid - (len(lines) * 18 - 2) // 2
        for line in lines:
            theme.text(screen, line, r.small, INK, (sx, ly), width)
            ly += 18
        # La note (la partie mise de cote, un refus) : au-dessus des boutons, a
        # droite, ou elle a la place de tenir en entier.
        note = hint
        if not note and mode == "host":
            note = "Vos amis choisiront leur peuple de leur côté, dans le salon."
        elif not note and save_info is not None:
            note = f"Votre partie en cours ({save_info['name']}, an {save_info['year']}) sera mise de côté, pas effacée."
        if note:
            color = (236, 170, 90) if hint else NOTE
            right = lay["start"][0] + lay["start"][2]
            theme.text_at(screen, note, r.tiny, color, right, lay["planet"][1] - 18, right - sx, "right")
    ready = setup_ready(setup)
    _plain_button(r, lay["back"], "Retour", _hover(lay["back"], mx, my))
    _button(screen, head_font, lay["start"], START_LABEL.get(mode, "Commencer la partie"), ready, ready and _hover(lay["start"], mx, my))


def _planet_thumb(r, pid: str):
    cache = r.__dict__.setdefault("_planet_thumbs", {})
    if pid not in cache:
        path = planets.thumbnail_path(pid)
        try:
            cache[pid] = pygame.image.load(str(path)).convert() if path else None
        except (pygame.error, OSError):
            cache[pid] = None
    return cache[pid]


def planet_lines(pid: str) -> tuple[str, str]:
    """Le nom d'une planete et ce qu'on en sait (continents, sols)."""
    if pid == planets.RANDOM:
        return "Une planète au hasard", f"parmi les {len(planets.ids())} planètes du jeu : la surprise"
    row = planets.info(pid) or {}
    parts = []
    if row.get("continents"):
        parts.append(f"{row['continents']} continents")
    if row.get("traits"):
        parts.append(str(row["traits"]))
    return str(row.get("name", pid)), "  ·  ".join(parts)


def _draw_planet_pick(r, lay, pid: str, mx: int, my: int) -> None:
    screen = r.screen
    px, py, pw, ph = lay["planet"]
    theme.text(screen, "PLANÈTE", "etiquette", C.ocre_jaune, (px, py - 18))
    screen.blit(_gradient_card(pw, ph, (40, 31, 24), (26, 20, 16), 8), (px, py))
    pygame.draw.rect(screen, GOLD_DEEP, lay["planet"], 1, border_radius=8)
    for key, arrow in (("planet_prev", "<"), ("planet_next", ">")):
        _button(screen, r.small, lay[key], arrow, True, _hover(lay[key], mx, my))
    tx, ty, tw, th = px + 38, py + 4, 88, 44
    thumb = _planet_thumb(r, pid) if pid != planets.RANDOM else None
    if thumb is not None:
        screen.blit(pygame.transform.smoothscale(thumb, (tw, th)), (tx, ty))
    else:
        pygame.draw.rect(screen, (24, 34, 54), (tx, ty, tw, th), border_radius=4)
        mark = r.small.render("?", True, GOLD)
        screen.blit(mark, (tx + (tw - mark.get_width()) // 2, ty + (th - mark.get_height()) // 2))
    pygame.draw.rect(screen, (95, 72, 51), (tx, ty, tw, th), 1, border_radius=4)
    name, more = planet_lines(pid)
    room = pw - (tx + tw + 12 - px) - 40
    theme.text(screen, name, r.small, INK, (tx + tw + 12, py + 7), room)
    theme.text(screen, more, r.tiny, SOFT, (tx + tw + 12, py + 29), room)


def random_name(rng, taken=()) -> str:
    return make_name(rng, CULTURES["joueur"], taken)


# Le tutoriel (menu : Tutoriel) : une partie neuve sur une planete et une
# graine connues (un bon depart : une vallee, une riviere), sans bonus.
TUTO_PLANET = "aurane"
TUTO_SEED = 7


def tuto_setup(rng) -> dict:
    return {"name": random_name(rng), "color": PALETTE[0], "bonuses": [], "planet": TUTO_PLANET, "seed": TUTO_SEED}


def new_setup(rng) -> dict:
    return {"name": "Kora", "color": PALETTE[0], "bonuses": [], "typing": False, "planet": planets.RANDOM}


def planet_choices() -> list[str]:
    """Le choix du menu : au hasard, puis chaque planete livree."""
    return [planets.RANDOM] + planets.ids()


def setup_click(setup: dict, hit: str, rng) -> str:
    """Un clic dans l'ecran de creation ; rend un message (vide si rien a dire)."""
    setup["typing"] = True if hit == "name" else ("address" if hit == "address" else False)
    if hit in ("planet_prev", "planet_next"):
        choices = planet_choices()
        here = setup.get("planet", planets.RANDOM)
        i = choices.index(here) if here in choices else 0
        setup["planet"] = choices[(i + (1 if hit == "planet_next" else -1)) % len(choices)]
    elif hit == "random":
        setup["name"] = random_name(rng)
    elif hit.startswith("color:"):
        setup["color"] = PALETTE[int(hit.split(":")[1])]
    elif hit.startswith("bonus:"):
        bid = hit[len("bonus:"):]
        picks = setup.setdefault("bonuses", [])
        if bid in picks:
            picks.remove(bid)
        elif len(picks) >= tech.START_BONUS_PICKS:
            return f"Déjà {tech.START_BONUS_PICKS} bonus : retirez-en un d'abord."
        else:
            picks.append(bid)
    return ""


ADDRESS_MAX = 64


def setup_key(setup: dict, event) -> None:
    """Frappe au clavier dans le nom du peuple (ou l'adresse de l'hote)."""
    if not setup.get("typing"):
        return
    if setup.get("typing") == "address":
        addr = setup.get("address", "")
        if event.key == pygame.K_BACKSPACE:
            setup["address"] = addr[:-1]
        elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_TAB):
            setup["typing"] = False
        else:
            ch = getattr(event, "unicode", "")
            if ch and (ch.isalnum() or ch in ".:-_[]") and len(addr) < ADDRESS_MAX:
                setup["address"] = addr + ch
        return
    name = setup.get("name", "")
    if event.key == pygame.K_BACKSPACE:
        setup["name"] = name[:-1]
    elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_TAB):
        setup["typing"] = False
    else:
        ch = getattr(event, "unicode", "")
        if ch and (ch.isalpha() or ch in " -'") and len(name) < NAME_MAX:
            setup["name"] = (name + ch)[:NAME_MAX]


def setup_missing(setup: dict) -> str:
    if not setup.get("name", "").strip():
        return "Donnez un nom à votre peuple."
    if setup.get("mode") == "join" and not setup.get("address", "").strip():
        return "Écrivez l'adresse de l'hôte."
    n = len(setup.get("bonuses", []))
    if n < tech.START_BONUS_PICKS:
        return f"Choisissez encore {tech.START_BONUS_PICKS - n} bonus de départ."
    return ""


def setup_for_game(setup: dict) -> dict:
    """Ce que sim.new_game(setup=...) recoit."""
    return {"name": setup["name"].strip(), "color": tuple(setup["color"]), "bonuses": list(setup["bonuses"]), "planet": setup.get("planet", planets.RANDOM)}


def setup_ready(setup: dict) -> bool:
    if setup.get("mode") == "join" and not setup.get("address", "").strip():
        return False
    return bool(setup.get("name", "").strip()) and len(setup.get("bonuses", [])) == tech.START_BONUS_PICKS


class TitleScene:
    """Ce que _draw_sphere lit pour peindre la planete du menu : le monde,
    sans brouillard (aucune vue de joueur)."""

    def __init__(self, world):
        self.world = world
        self.vision = None
        self.sites = {}
        self.bands = {}
        self.tribes = {}


def title_planet(r, world):
    """La planete du menu, toute eclairee (pas de brouillard), gardee a part."""
    planet = getattr(r, "_title_planet", None)
    if planet is None or planet.world is not world:
        planet = Planet(world)
        planet.fog[:] = 2
        planet.fog_gen += 1
        planet.zones_on = False
        r._title_planet = planet
        r._title_key = None
    return planet


# --- le multijoueur : son menu -------------------------------------------------------------------

MP_ITEMS = (
    ("heberger", "Héberger une partie", "Vos amis vous rejoignent ; vous tenez le temps."),
    ("rejoindre", "Rejoindre une partie", "L'adresse de l'hôte suffit."),
    ("reprendre", "Reprendre la partie à plusieurs", "La dernière partie que vous avez hébergée."),
    ("retour", "Retour", ""),
)


def mp_menu_layout(width: int, height: int) -> dict:
    lay = title_layout(width, height)
    x, top = lay["buttons"]["continuer"][0], lay["buttons"]["continuer"][1]
    buttons = {}
    y = top
    for key, _label, _about in MP_ITEMS:
        h = 40 if key == "retour" else 58
        buttons[key] = (x, y, 380, h)
        y += h + 12
    return {"buttons": buttons, "title": lay["title"], "help": (x, y + 6)}


def mp_menu_hit(lay: dict, mx: int, my: int, can_resume: bool = True):
    for key, rect in lay["buttons"].items():
        if _hover(rect, mx, my):
            if key == "reprendre" and not can_resume:
                return None
            return key
    return None


MP_HELP = (
    "Même maison (même box) : l'hôte donne l'adresse affichée dans son salon.",
    "Par Internet : un réseau privé commun (Radmin VPN, ZeroTier, Tailscale),",
    "ou l'hôte ouvre le port 45170 (TCP) de sa box vers son PC.",
    "Tout le monde doit avoir la même version de Kora.",
)


def draw_mp_menu(r, scene, resume_info: dict | None, t: float, message: str = "") -> None:
    draw_title(r, scene, None, t, "")
    screen = r.screen
    w, h = screen.get_size()
    lay = mp_menu_layout(w, h)
    r.mp_menu_hits = lay
    # Le menu du titre s'efface derriere celui du multijoueur.
    veil = pygame.Surface((440, h), pygame.SRCALPHA)
    veil.fill((6, 8, 12, 245))
    x0 = lay["buttons"]["heberger"][0] - 10
    screen.blit(veil, (x0, lay["buttons"]["heberger"][1] - 60))
    screen.blit(_big_font(r, 26).render("Partie à plusieurs", True, GOLD), (x0 + 10, lay["buttons"]["heberger"][1] - 48))
    mx, my = pygame.mouse.get_pos()
    for key, label, about in MP_ITEMS:
        rect = lay["buttons"][key]
        on = key != "reprendre" or resume_info is not None
        hover = on and _hover(rect, mx, my)
        if key == "retour":
            _plain_button(r, rect, label, hover)
            continue
        x, y, bw, bh = rect
        _button(screen, _big_font(r, 19), rect, "", on, hover)
        lab = _big_font(r, 19).render(label, True, (28, 20, 8) if hover else INK if on else (143, 130, 114))
        screen.blit(lab, (x + (bw - lab.get_width()) // 2, y + 7))
        sub = about
        if key == "reprendre":
            sub = f"{resume_info['name']}  ·  an {resume_info['year']}" if resume_info else "Aucune partie à plusieurs sauvegardée"
        theme.text_at(screen, sub, r.tiny, (40, 30, 14) if hover else NOTE, x + bw // 2, y + bh - 17, bw - 16, "center")
    hx, hy = lay["help"]
    for i, line in enumerate(MP_HELP):
        screen.blit(r.tiny.render(line, True, SOFT if i else (200, 196, 180)), (hx, hy + i * 16))
    if message:
        theme.text(screen, message, r.small, (236, 170, 90), (hx, hy + len(MP_HELP) * 16 + 10), 520)


# --- le salon ------------------------------------------------------------------------------------


def lobby_layout(width: int, height: int) -> dict:
    bw = min(1100, width - 40)
    bh = min(680, height - 30)
    bx = (width - bw) // 2
    by = (height - bh) // 2
    gap = 12
    seat_w = (bw - 60 - 3 * gap) // 4
    seats = {tid: (bx + 30 + i * (seat_w + gap), by + 118, seat_w, 220) for i, tid in enumerate((1, 2, 3, 4))}
    chat = (bx + 30, by + 118 + 220 + 24, bw - 60, bh - 118 - 220 - 24 - 80)
    chat_input = (chat[0], chat[1] + chat[3] - 30, chat[2], 30)
    go = (bx + bw - 30 - 260, by + bh - 62, 260, 42)
    back = (go[0] - 16 - 180, go[1] + 4, 180, 34)
    ready = (back[0] - 16 - 200, go[1] + 4, 200, 34)
    return {"box": (bx, by, bw, bh), "seats": seats, "chat": chat, "chat_input": chat_input, "go": go, "back": back, "ready": ready}


def lobby_hit(lay: dict, mx: int, my: int, role: str):
    for key in ("go", "back", "ready", "chat_input"):
        if key == "go" and role != "host":
            continue
        if key == "ready" and role == "host":
            continue
        if _hover(lay[key], mx, my):
            return key
    for tid, rect in lay["seats"].items():
        if _hover(rect, mx, my):
            return f"seat:{tid}"
    return None


def _addresses(mp) -> tuple[str, str]:
    """L'adresse a donner (celle du reseau principal) et les autres."""
    ips = net.local_addresses()
    port = getattr(mp, "port", net.PORT)
    suffix = "" if port == net.PORT else f":{port}"
    return ips[0] + suffix, ", ".join(ip + suffix for ip in ips[1:4])


def draw_lobby(r, mp, t: float, chat_text, hint: str = "", status: str = "") -> None:
    """Le salon : les quatre places (vallee, steppe, foret, cote), qui est
    pret, la discussion. mp : session.HostSession ou ClientSession."""
    title_font, head_font, _era, _num = _fonts(r)
    screen = r.screen
    w, h = screen.get_size()
    lay = lobby_layout(w, h)
    r.lobby_hits = lay
    mx, my = pygame.mouse.get_pos()
    theme.flat_veil(screen, (6, 8, 12, 175))
    cover_title(t)
    _frame(r, lay["box"])
    bx, by, bw, bh = lay["box"]
    host = mp.role == "host"
    resume = bool(getattr(mp, "resume", None))
    pid = getattr(mp, "planet", "") if not host else (getattr(mp.resume.world, "planet", "") if mp.resume is not None else mp.setup.get("planet", planets.RANDOM))
    title = "Le salon" + ("  ·  reprise de la partie" if resume else "") + (f"  ·  {planet_lines(pid)[0]}" if pid else "")
    screen.blit(title_font.render(title, True, GOLD), (bx + 30, by + 22))
    if host:
        main, others = _addresses(mp)
        line1 = f"Donnez à vos amis cette adresse : {main}" + (f"   (autres cartes réseau de ce PC : {others})" if others else "")
        line2 = "Par Internet : un réseau privé commun (Radmin VPN, ZeroTier, Tailscale : son adresse à lui) ou le port 45170 ouvert sur votre box."
    else:
        line1 = status or "Vous êtes dans le salon. L'hôte lancera la partie quand tout le monde sera prêt."
        line2 = "Cliquez sur une place libre pour changer de pays de départ." if not resume else "Vous retrouvez votre peuple ; l'hôte lance quand tout le monde est la."
    theme.text(screen, line1, r.small, INK, (bx + 32, by + 58), bw - 60)
    if host:
        # Les adresses de ce PC : jamais sur une image du mode debug.
        cloche.cacher((bx + 32, by + 56, bw - 60, 22))
    theme.text(screen, line2, r.tiny, NOTE, (bx + 32, by + 80), bw - 60)
    me = mp.me
    for tid, rect in lay["seats"].items():
        seat = mp.seats.get(tid)
        x, y, cw, ch = rect
        mine = tid == me
        free = seat is None
        hover = _hover(rect, mx, my) and free and not host and not resume
        top, bot = ((62, 54, 34), (40, 34, 22)) if mine else (((67, 50, 36), (39, 30, 23)) if hover else ((47, 36, 28), (31, 23, 18)))
        screen.blit(_gradient_card(cw, ch, top, bot, 8), (x, y))
        pygame.draw.rect(screen, GOLD if mine else (GOLD_DEEP if hover else (95, 72, 51)), rect, 2 if mine else 1, border_radius=8)
        screen.blit(head_font.render(session.SLOTS[tid], True, GOLD if mine else INK), (x + 12, y + 10))
        yy = y + 36
        yy += 15 * len(theme.lines(screen, session.SLOT_NOTE[tid], r.tiny, NOTE, (x + 12, yy), cw - 24, 2, 15))
        yy += 8
        pygame.draw.line(screen, (70, 64, 50), (x + 12, yy), (x + cw - 12, yy))
        yy += 10
        if free:
            screen.blit(r.small.render("Place libre", True, SOFT), (x + 12, yy))
            yy += 20
            note = "Un peuple de l'IA y vivra." if host or resume else "Cliquez pour la prendre."
            screen.blit(r.tiny.render(note, True, NOTE), (x + 12, yy))
            continue
        pygame.draw.circle(screen, tuple(seat.color), (x + 20, yy + 9), 7)
        pygame.draw.circle(screen, (20, 20, 20), (x + 20, yy + 9), 7, 1)
        label = seat.name + ("  (vous)" if mine else "")
        theme.text(screen, label, r.small, INK, (x + 34, yy + 1), cw - 44)
        yy += 24
        role = "L'hôte" if seat.host else ("Absent" if not seat.present else ("Prêt" if seat.ready else "Se prépare..."))
        tint = GOLD if seat.host else ((167, 152, 130) if not seat.present else ((157, 191, 110) if seat.ready else (236, 170, 90)))
        screen.blit(r.tiny.render(role, True, tint), (x + 12, yy))
        yy += 18
        for bid in seat.bonuses:
            bonus = tech.START_BONUSES.get(bid)
            if bonus is None:
                continue
            theme.text(screen, "+ " + bonus.name, r.tiny, (178, 205, 140), (x + 12, yy), cw - 24)
            yy += 16
    # La discussion.
    cx, cy, cw, chh = lay["chat"]
    screen.blit(r.tiny.render("DISCUSSION  ·  Entrée pour écrire", True, GOLD_DIM), (cx, cy - 16))
    screen.blit(_gradient_card(cw, chh, (27, 20, 16), (20, 16, 12), 6), (cx, cy))
    pygame.draw.rect(screen, (80, 60, 42), lay["chat"], 1, border_radius=6)
    rows = max(1, (chh - 40) // 16)
    for i, msg in enumerate(mp.chat[-rows:]):
        who = r.tiny.render(msg["from"] + " :", True, GOLD)
        screen.blit(who, (cx + 10, cy + 8 + i * 16))
        theme.text(screen, msg["text"], r.tiny, INK, (cx + 16 + who.get_width(), cy + 8 + i * 16), cw - who.get_width() - 30)
    ix, iy, iw, ih = lay["chat_input"]
    on = chat_text is not None
    pygame.draw.rect(screen, (37, 28, 22), lay["chat_input"], border_radius=5)
    pygame.draw.rect(screen, GOLD if on else (95, 72, 51), lay["chat_input"], 1, border_radius=5)
    shown = (chat_text + ("|" if int(t * 2) % 2 == 0 else "")) if on else "Écrire un message..."
    theme.text(screen, shown, r.small, INK if on else (130, 113, 96), (ix + 8, iy + 7), iw - 16)
    # En bas.
    if hint:
        theme.text(screen, hint, r.tiny, (236, 170, 90), (bx + 30, lay["go"][1] + 14), lay["ready"][0] - bx - 60)
    _plain_button(r, lay["back"], "Quitter le salon" if not host else "Fermer le salon", _hover(lay["back"], mx, my))
    if host:
        why = mp.can_start()
        _button(screen, head_font, lay["go"], "Lancer la partie", not why, not why and _hover(lay["go"], mx, my))
        if why and not hint:
            theme.text(screen, why, r.tiny, NOTE, (bx + 30, lay["go"][1] + 14), lay["back"][0] - bx - 60)
    else:
        mine = mp.seats.get(me) if me is not None else None
        ready = bool(mine and mine.ready)
        _button(screen, r.small, lay["ready"], "Pas prêt" if ready else "Je suis prêt", True, _hover(lay["ready"], mx, my))


# --- en partie : le bandeau des joueurs, la discussion -------------------------------------------------

CHAT_SHOWN = 24.0


def draw_mp_overlay(r, mp, state, chat_text) -> None:
    import time as _time

    screen = r.screen
    w, h = screen.get_size()
    chips = []
    for tid, seat in sorted(mp.seats.items()):
        tribe = state.tribes.get(tid)
        name = tribe.name if tribe is not None else seat.name
        note = ""
        if not seat.present:
            note = " (absent)"
        elif human_dead(state, tid):
            note = " (disparu)"
        chips.append((tuple(tribe.color) if tribe is not None else tuple(seat.color), name + (" (vous)" if tid == state.viewer else "") + note, seat.present))
    wait = getattr(mp, "waiting_for", "")
    parts = [r.tiny.size(text)[0] + 22 for _c, text, _p in chips]
    total = sum(parts) + 16 + (r.tiny.size(f"on attend : {wait}")[0] + 20 if wait else 0)
    x = (w - total) // 2
    y = HUD_HEIGHT + 4
    pygame.draw.rect(screen, (20, 16, 12), (x, y, total, 20), border_radius=6)
    pygame.draw.rect(screen, (70, 64, 50), (x, y, total, 20), 1, border_radius=6)
    x += 8
    for (color, text, present), pw in zip(chips, parts):
        pygame.draw.circle(screen, color if present else (112, 89, 68), (x + 6, y + 10), 5)
        screen.blit(r.tiny.render(text, True, INK if present else (143, 130, 115)), (x + 15, y + 3))
        x += pw
    if wait:
        screen.blit(r.tiny.render(f"on attend : {wait}", True, (236, 170, 90)), (x + 4, y + 3))
    # La discussion, en bas a gauche.
    now = _time.time()
    lines = [m for m in mp.chat if chat_text is not None or now - m["at"] < CHAT_SHOWN][-6:]
    bx, bw = 12, min(460, w // 2)
    by = h - 36 - len(lines) * 16
    for i, msg in enumerate(lines):
        who = r.tiny.render(msg["from"] + " :", True, GOLD)
        tx = bx + 8 + who.get_width() + 6
        text = r.tiny.render(_fit(r.tiny, msg["text"], bw - tx), True, INK)
        back = pygame.Surface((who.get_width() + text.get_width() + 22, 16), pygame.SRCALPHA)
        back.fill((10, 12, 16, 170))
        screen.blit(back, (bx, by + i * 16))
        screen.blit(who, (bx + 6, by + i * 16 + 1))
        screen.blit(text, (tx, by + i * 16 + 1))
        if text.get_width() < r.tiny.size(msg["text"])[0]:
            theme.cut_at(screen, (tx, by + i * 16 + 1, text.get_width(), 16), msg["text"])
    if chat_text is not None:
        rect = (bx, h - 32, bw, 24)
        pygame.draw.rect(screen, (29, 22, 17), rect, border_radius=5)
        pygame.draw.rect(screen, GOLD, rect, 1, border_radius=5)
        caret = "|" if int(now * 2) % 2 == 0 else ""
        theme.text(screen, "> " + chat_text + caret, r.small, INK, (bx + 8, h - 28), bw - 16)
        hint = r.tiny.render("Entrée : envoyer  ·  Échap : annuler", True, NOTE)
        screen.blit(hint, (bx + 2, by - 16))
    elif not lines:
        hint = r.tiny.render("Entrée : écrire aux autres joueurs", True, (138, 123, 108))
        screen.blit(hint, (bx, h - 20))


def _logo(screen, x: int, y: int, t: float) -> int:
    """Le logo : KORA grave dans l'ocre, une lueur de feu qui respire."""
    f = theme.font("logo")
    img = f.render("KORA", True, C.ocre)
    glow = pygame.Surface((img.get_width() + 80, img.get_height() + 60), pygame.SRCALPHA)
    k = 0.6 + 0.4 * theme.pulse(t, 3.0)
    for i in range(10, 0, -1):
        pygame.draw.ellipse(glow, (*C.braise, int(7 * k * (11 - i))), (40 - i * 4, 30 - i * 3, img.get_width() + i * 8, img.get_height() + i * 6))
    screen.blit(glow, (x - 40, y - 30))
    screen.blit(f.render("KORA", True, C.nuit), (x + 3, y + 4))
    screen.blit(img, (x, y))
    # Le haut des lettres, eclaire par le feu.
    hi = f.render("KORA", True, C.braise)
    top = pygame.Surface(hi.get_size(), pygame.SRCALPHA)
    top.blit(hi, (0, 0))
    mask = pygame.Surface(hi.get_size(), pygame.SRCALPHA)
    for yy in range(hi.get_height()):
        a = int(160 * max(0.0, 1.0 - yy / (hi.get_height() * 0.55)))
        pygame.draw.line(mask, (255, 255, 255, a), (0, yy), (hi.get_width(), yy))
    top.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    screen.blit(top, (x, y))
    return img.get_height()
