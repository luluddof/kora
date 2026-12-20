"""LE DESSIN DE LA PARTIE (pygame) : Renderer, la planete et tout ce qui
se pose dessus, la barre du haut, les onglets lateraux, les fiches.

Renderer.draw dessine une image : la sphere (globe_draw.Planet, _draw_sphere :
un fond repeint seulement quand la vue ou la saison DANS LA VUE change, et
deux calques gardes chacun a part, le brouillard et les zones ; le mode
Commerce garde ses points, portees et routes par vue, _trade_view), les
modes de carte (relief, influence, suzerains, tournants,
ressources, commerce : draw_map_modes, le bouton "Carte" : draw_map_menu),
les lieux (draw_sites : campements, caches, villages en carres, champs ;
le brouillard montre la MEMOIRE du joueur), les bandes et leurs jetons, les
routes (draw_trade_routes), les combats (draw_fight_marks), le chemin
(draw_path), la barre du haut (draw_hud), les onglets et leurs panneaux
(draw_side), les nouvelles (draw_toasts), la fiche d'une case
(draw_inspect), le rapport de force avant l'attaque (draw_attack_preview).
Les mises en page sont PURES dans layout.py (testables sans fenetre) ; les
grands ecrans dans render_*.py (screens.py les ouvre et les dessine).
Tout dessin passe par theme.py (la charte) ; la couleur d'un peuple par
look.country_color ; ce qui se voit d'un joueur par state.viewer.
"""

from __future__ import annotations

import math
import re
import time

import numpy as np
import pygame

from src.kora.atlas import build_atlas_labels
from src.kora.clock import WEEKS_PER_SECOND, pace_shown, pace_text
from src.kora.globe import (
    camera_spin,
    camera_spun,
    hex_to_globe_screen,
    limb_radius,
    lonlat_under,
    offset_to_xyz,
    point_to_globe_screen,
    project_xyz,
    rotate_xyz,
    view_params,
    xyz_from_lonlat,
)
from src.kora.globe_draw import (
    FINE_SAMPLES,
    OVERLAY_SAMPLES,
    FOG_UNEXPLORED,
    QUICK_BAKE,
    QUICK_SAMPLES,
    Planet,
    hex_screen_px,
    reproject_plan,
)
from src.kora import fenetres, globe_gpu
from src.kora.log import FILTER_ALL, KIND_RULE, SEASON_FROM, SEASON_THE, GameLog, LogKind, group_repeats, log_span
from src.kora.places import site_of
from src.kora.path import travel_weeks
from src.kora.peoples import color_of
from src.kora.look import country_color
from src.kora import (
    francais,
    glisse,
    points,
    render_tutoriel,
    __version__,
    battle as _battle,
    chiefdom,
    chiefs,
    confed,
    diplo,
    draws,
    goods,
    guerre,
    laws,
    learning,
    look,
    money as _money,
    money,
    orders,
    places,
    render_battle,
    render_numbers,
    render_panels,
    render_peuples,
    render_situations,
    render_tech,
    render_village,
    screens,
    tech,
    turning,
    theme,
)
from src.kora.sim import band_count_line, band_hunger, band_lines, band_slot_order, band_summary, fight_lines, hex_inspect, hover_lines, inspect_lines
from src.kora.bands import costs_of, forecast_rev, provisions, provisions_steps, stock_sense, unit_word
from src.kora import situations as _situations
from src.kora import memory
from src.kora.gamestate import GameState, between, human_dead, log_of, shown_between_weeks, shown_tick
from src.kora.types import Hex, Season
from src.kora.vision import enemy_band_visible, is_explored, is_visible, vision_of
from src.kora.world import axial_to_offset, offset_to_axial
from src.kora.theme import C
from src.kora import resources
from src.kora import render_decisions
from src.kora import render_objectifs
from src.kora import objectifs as _objectifs
from src.kora.resources import COLORS, LABELS, NAMES
from src.kora.batiments import palisade_state
from src.kora.layout import panel_box
from src.kora.layout import (  # noqa: F401
    BAND_BUTTONS,
    BAND_CARD_W,
    BAND_HINT,
    BAND_ROW,
    CARD_HOLD,
    pawn_rect,
    CARD_LEFT_MIN,
    COMMERCE_TAB,
    under_tabs,
    UNDER_TAB_GAP,
    HALT_HINT,
    HALT_LABEL,
    HALT_SHORT_HINT,
    StackHold,
    halt_hint,
    halt_short_hint,
    can_halt,
    FILTER_BY_HIT,
    FILTER_CHIPS,
    HEX_SIZE,
    HUD_HEIGHT,
    JOURNAL_COLS,
    LABEL_DIST,
    MAP_MODES,
    MAX_ZOOM,
    MENU_ITEMS,
    MIN_ZOOM,
    OVERVIEW_HEX_PX,
    SIDE_TABS,
    SORT_CHIPS,
    STACK_SHIFT,
    SWORD_LIFT,
    TAB_H,
    TAB_W,
    TECH_DETAIL_H,
    TECH_GUTTER,
    TECH_HEADER_H,
    TECH_ROW_H,
    TOAST_W,
    TREASURY_TAB,
    TREE_BAND,
    TREE_COL,
    TREE_COLHEAD,
    TREE_GUTTER,
    TREE_NODE_H,
    TREE_NODE_W,
    TREE_PAD,
    TREE_ROW,
    TREE_ZOOM_MAX,
    TREE_ZOOM_STEP,
    _GAP,
    _SQUARE,
    _TREE,
    set_tree_hidden,
    _clip,
    _contains,
    _grow,
    _cube_round,
    _hex_corners,
    band_card_hit,
    band_card_layout,
    band_heading,
    band_radius,
    band_screen_positions,
    remember_week,
    shown_heading,
    cam_on,
    clamp_cam,
    col_pixel_width,
    fight_mark_screen_pos,
    fight_panel_hit,
    fight_panel_layout,
    hex_screen_positions,
    hex_to_pixel,
    hud_hit,
    hud_layout,
    map_mode_hit,
    map_mode_layout,
    MAP_BUTTON_H,
    MAP_LIST_W,
    menu_hit,
    menu_layout,
    min_zoom_for,
    offset_to_pixel,
    pan,
    pixel_to_hex,
    row_pixel_height,
    side_hit,
    side_layout,
    side_tabs,
    split_hint,
    tech_panel_layout,
    tech_world,
    terrain_draw_mode,
    to_screen,
    toast_box,
    toast_hit,
    tree_zoom_min,
    world_pixel_size,
    wrap_camera,
    wrap_text,
    zoom_at,
)
from src.kora.render_panels import (  # noqa: F401
    _draw_crown,
)

TAB_ICONS = {"savoirs": "savoir", "tribu": "tribu", "peuples": "peuples", "journal": "journal", "armee": "armee", "commerce": "commerce"}
SEASON_ICONS = {Season.PRINTEMPS: "printemps", Season.ETE: "ete", Season.AUTOMNE: "automne", Season.HIVER: "hiver"}
KIND_ICONS = {"combat": "combat", "survie": "survie", "saison": "printemps", "decouverte": "decouverte", "politique": "politique"}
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
MAP_MODE_ICONS = {"relief": "relief", "zones": "zones", "suzerains": "chef", "tournants": "savoir", "ressources": "ressources", "commerce": "commerce"}


SEASON_FR = {
    Season.PRINTEMPS: "Printemps",
    Season.ETE: "Été",
    Season.AUTOMNE: "Automne",
    Season.HIVER: "Hiver",
}



def _draw_camp(surf: pygame.Surface, cx: int, cy: int, color, size: int) -> None:
    pts = [(cx, cy - size), (cx - size, cy + size * 0.7), (cx + size, cy + size * 0.7)]
    pygame.draw.polygon(surf, color, pts)
    pygame.draw.polygon(surf, (24, 20, 16), pts, 1)
    pygame.draw.line(surf, (24, 20, 16), (cx, cy - size), (cx, cy + size * 0.7), 1)


def _draw_cache(surf: pygame.Surface, cx: int, cy: int, color, size: int) -> None:
    rect = (cx - size, cy - size // 2, size * 2, size + 1)
    pygame.draw.rect(surf, (150, 110, 70), rect, border_radius=2)
    pygame.draw.rect(surf, (40, 28, 18), rect, 1, border_radius=2)
    pygame.draw.circle(surf, color, (cx, cy), max(1, size // 2))


def _ring(surf: pygame.Surface, color, cx: int, cy: int, r: int, square: bool) -> None:
    """Anneau de selection ou d'alerte (carre autour d'un village) ; la
    selection (blanc) devient une lueur de braise."""
    if tuple(color[:3]) == (255, 255, 255):
        color = C.braise
        g = pygame.Surface((r * 2 + 16, r * 2 + 16), pygame.SRCALPHA)
        for i in range(4, 0, -1):
            pygame.draw.circle(g, (*C.braise, 26 * (5 - i)), (r + 8, r + 8), r + i * 2, 2)
        surf.blit(g, (cx - r - 8, cy - r - 8))
    if square:
        pygame.draw.polygon(surf, color, theme.chamfer((cx - r, cy - r, 2 * r, 2 * r), 3), 2)
    else:
        pygame.draw.circle(surf, color, (cx, cy), r, 2)


def _draw_troop(surf: pygame.Surface, cx: int, cy: int, color, size: int) -> None:
    s = size
    for dx in (-s // 2, s // 2):
        pygame.draw.line(surf, (60, 44, 28), (cx + dx - s // 3, cy + s), (cx + dx + s // 3, cy - s - 3), 2)
        tip = (cx + dx + s // 3, cy - s - 3)
        pygame.draw.polygon(surf, (220, 214, 200), [tip, (tip[0] - 3, tip[1] + 5), (tip[0] + 2, tip[1] + 5)])
    shield = [(cx - s, cy - s + 2), (cx + s, cy - s + 2), (cx + s - 1, cy + 2), (cx, cy + s + 2), (cx - s + 1, cy + 2)]
    pygame.draw.polygon(surf, color, shield)
    pygame.draw.polygon(surf, _darken(color, 0.4), shield, 2)
    pygame.draw.line(surf, _darken(color, 0.4), (cx, cy - s + 3), (cx, cy + s), 1)


def _draw_sword(surf: pygame.Surface, cx: int, cy: int, lit: bool) -> None:
    blade = (235, 230, 220) if lit else (210, 205, 195)
    guard = (200, 102, 47) if lit else (160, 120, 50)
    pygame.draw.line(surf, blade, (cx, cy - 11), (cx, cy + 7), 3)
    pygame.draw.line(surf, guard, (cx - 7, cy + 1), (cx + 7, cy + 1), 3)
    pygame.draw.circle(surf, guard, (cx, cy + 10), 3)


def _lighten(color, factor: float) -> tuple[int, int, int]:
    return tuple(int(c + (255 - c) * factor) for c in color[:3])


def _darken(color: tuple[int, int, int], factor: float) -> tuple[int, int, int]:
    return (
        int(color[0] * factor),
        int(color[1] * factor),
        int(color[2] * factor),
    )


# La fiche de survol d'une case : jamais plus large (les lignes longues vont
# a la ligne).
INSPECT_MAX_W = 360
# L'etiquette de la pause, dans la barre (Renderer._draw_pause_tag) : son
# ecart aux boutons de vitesse.
PAUSE_GAP = 10
# L'ARRET VENU SEUL SE VOIT DE PARTOUT (Renderer._draw_stop_frame) : son
# cadre bat deux fois pendant tant de secondes, puis reste, fin.
STOP_FLASH = 1.6
# Ce que la bulle de l'etiquette d'un arret dit des Reglages : le geste qui y
# mene la, sur l'etiquette (partie_carte.MapInput._on_click ; 2026-12-12).
# Court : la bulle tient en trois lignes (« ... Réglages des arrêts » en
# faisait quatre, a 2 pixels pres ; les Reglages s'ouvrent sur les arrets).
STOP_PREFS_HINT = "[Clic droit] Réglages"
# Le repere de la bande cachee (Renderer._draw_finder) : a tant de pixels
# hors du disque de la planete, a tant au moins des bords de la carte.
FINDER_OUT = 22
# Le mot du repere : la touche, puis ce qu'elle retrouve (Renderer.finder_label,
# finder_word : « votre bande », « votre clan », « votre troupe »).
FINDER_KEY = "Tab"
FINDER_LABEL = "votre bande"
FINDER_MARGIN = 30
# Sous une dalle, le repere glisse le long de son bord de tant de pixels au
# plus de chaque cote, par pas de FINDER_SLIDE_STEP (Renderer._finder_beside).
FINDER_SLIDE = 240
FINDER_SLIDE_STEP = 12


def finder_word(state, band) -> str:
    """Ce que le repere retrouve, avec le mot de la fiche et des ordres
    (bands.unit_word) : « votre bande » (celle du chef), « votre clan »,
    « votre troupe »."""
    return "votre " + unit_word(state, band)[0].split(" ", 1)[1]
# L'IMAGE QUI S'AFFINE (2026-12-02) : la camera au repos, l'image nette se
# fait par morceaux ; tant de secondes de calcul par image au plus (un
# morceau commence tant qu'on est en dessous), tant de points par morceau.
# Quand les images sont longues (la partie tourne vite : la simulation prend
# sa part de chaque image), l'affinage prend la meme part de l'image
# (REFINE_SHARE de sa duree) : il finit en un temps semblable, sans figer.
REFINE_BUDGET = 0.010
REFINE_SHARE = 0.25
REFINE_CHUNK = 60_000
# L'image nette en arriere-plan pendant un geste (Renderer._advance_ref) :
# peu de temps par image, de petits morceaux (l'image du geste reste fluide).
REF_BUDGET = 0.008
REF_CHUNK = 20_000
# Des images deja longues (la partie tourne vite) : la moitie.
REF_SLOW = 0.030
# Les trous de l'image qui suit la main (le neuf) prennent l'image rapide,
# a tant de points par pixel (au moins tant de points par trou).
QUICK_HOLE_DENSITY = 0.05
# ... et pas plus de tant de secondes pour tous les trous d'une image (un
# grand saut, Tab, les fleches : moins de points, l'image reste fluide).
HOLE_BUDGET = 0.006
# Le fondu de l'image du geste vers l'image nette : tant d'images.
FADE_FRAMES = 6
# Au repos, l'image nette faite, les tuiles autour de la vue se cuisent
# d'avance (Planet.prefetch_steps) : tant de secondes par image, pas quand
# l'image dure deja plus que PREFETCH_SLOW (la partie tourne vite).
PREFETCH_BUDGET = 0.004
PREFETCH_SLOW = 0.030
# La bulle du sol (et le rapport de force) vient quand la souris s'est posee
# tant de secondes (Renderer.hover_ready)...
HOVER_REST = 0.35
# ... posee : elle n'a pas bouge de plus de tant de pixels (une main tremble).
HOVER_STILL = 4
QUICK_HOLE_MIN = 600


# UNE VITESSE QUI NE TIENT PAS SON PAS (2026-12-11, tour 7 ; sim.PACE_WEEKS) :
# moins de SPEED_HELD de ce qu'elle veut, son bouton le montre (une jauge sous
# lui) et sa bulle dit ce qu'elle tient ici et pourquoi.
SPEED_HELD = 0.8


def _pace_text(rate: float) -> str:
    """Un pas en semaines par seconde, comme F3 le dit (Play.engine_rows) :
    "3,8", "1,5", "2". LE MEME NOMBRE, ECRIT PAREIL (2026-12-11, tour 8 bis ;
    les deux testeurs : F3 « 3,8 », la bulle du bouton « environ 5 » : elle
    arrondissait a l'unite au-dessus de 3) : clock.pace_text."""
    return pace_text(rate)



# Un point du chemin d'une bande reste a tant de pixels du bord des autres
# jetons (draw_path).
PATH_CLEAR = 8


class Renderer:
    def __init__(self, screen: pygame.Surface) -> None:
        self.screen = screen
        # Les lettres de la charte (theme.py : Alegreya, embarquees).
        self.font = theme.font("texte")
        self.small = theme.font("petit")
        self.tiny = theme.font("mini")
        self.atlas_font = theme.font_file("sc-bold", 22)
        self.atlas_small = theme.font_file("sans-italic", 17)
        self.hud_hits = hud_layout(screen.get_width())
        # Le repere de la bande cachee (_draw_finder) et sa fiche.
        self.finder = None
        self.finder_tip = None
        self.advice_edge_tip = None
        # La colonne de gauche (render_objectifs) : ses rectangles, son haut, son bas.
        self.alert_hits: list = []
        self.goal_hits: dict = {}
        self.goal_box = None
        self.cover: list = []
        self.column_top = HUD_HEIGHT + 8
        self.left_floor = screen.get_height() - 60
        self.menu_hits = menu_layout(screen.get_width(), screen.get_height())
        self.side_hits = side_layout(screen.get_width(), screen.get_height())
        self.decisions_hits = self.side_hits
        self.fight_hits: dict = {}
        self._atlas = None
        self._atlas_key = None
        self._planet: Planet | None = None
        # Une semaine defaite : ce qu'elle avait decouvert attend (week_undone).
        self._fog_undone = False
        self._layer: pygame.Surface | None = None
        # LA PLANETE PAR LA CARTE GRAPHIQUE (2026-12-03, globe_gpu) : nette a
        # chaque image, refaite quand la vue ou ce qu'elle montre change
        # (_gpu_key). None : pas encore essayee ; False : indisponible (le
        # dessin par le processeur, plus bas, prend le relais).
        self._gpu = None
        self._gpu_key = None
        # La cle du fond net (_base) : (vue, planet.base_key()) ; None : a refaire.
        self._layer_key = None
        self._dyn_key = None
        self._base = None
        self._base_tex = None
        # Les calques de la carte, chacun avec sa cle (Renderer._draw_sphere).
        self._fog_over = None
        self._fog_key = None
        self._zone_over = None
        self._zone_over_key = None
        self._under = None
        self._under_key = None
        # L'IMAGE QUI S'AFFINE (2026-12-02). camera_busy : le joueur tient ou
        # fait bouger la camera (Play le dit a chaque image) : l'image reste
        # rapide (douce, jamais en gros pixels). Au repos, l'image nette se
        # fait par morceaux (_job), au plus refine_budget secondes par image
        # (None : d'une traite). _shown : ce que montre le calque ("quick",
        # "fine", None : rien encore) ; _view_last : la planete et la vue
        # de la derniere image.
        self.camera_busy = False
        self.refine_budget = REFINE_BUDGET
        self._shown = None
        self._view_last = None
        self._quick_key = None
        self._job = None
        self._job_key = None
        self._sphere_at = None
        self._frame_period = 0.0
        # L'IMAGE QUI SUIT LA MAIN : la derniere image nette (sans rivieres
        # ni noms) et sa vue, reprojetees pendant un geste (_paint_moving) ;
        # les surfaces gardees de l'eclairage et du cadre de la planete.
        self._ref = None
        self._ref_job = None
        self._ref_job_key = None
        # La reference se fait pour la vue OU SERA la camera quand elle sera
        # finie (sa vitesse, la duree des references d'avant) : la camera qui
        # glisse la trouve devant elle, pas derriere.
        self._cam_track = None
        self._cam_vel = (0.0, 0.0, 0.0)
        self._ref_dur = 0.8
        self._ref_started = 0.0
        # Le calque montre-t-il l'image reprojetee (alors l'image nette, au
        # lacher, se compose hors de l'ecran et la remplace d'un fondu) ?
        self._repro = False
        # Le fondu de l'image d'avant vers l'image nette : (surface, images
        # restantes), ou None.
        self._fade = None
        # Le temps d'un point de l'image rapide des trous (mesure, lisse).
        self._hole_rate = 6e-7
        # Les tuiles cuites d'avance au repos : le calcul et sa vue.
        self._prefetch = None
        self._prefetch_key = None
        self._kept: dict = {}
        self._frame_key = None
        # Le bord de la planete repris de l'image nette (_ring_from) : ses
        # pixels, pour une vue.
        self._ring = None
        self._ring_key = None
        # La fiche de survol : placee (draw_inspect), dessinee par-dessus
        # (draw_hover) ; retenue pendant un geste, jusqu'a un repos de la souris.
        self._hover_card = None
        self._hover_mouse = None
        self._hover_since = 0.0
        # Le mode Commerce : sa geometrie par vue (_trade_view), les deux
        # villages de chaque route, les lignes de sa legende deja ecrites.
        self._trade_geo_key = None
        self._trade_geo: dict = {}
        self._trade_pairs: dict = {}
        self._legend_texts: dict = {}
        # La fiche de survol se redessine a chaque image, son texte change
        # rarement : ses lignes coupees et sa largeur, gardees (_wrapped).
        self._wrap_memo: dict = {}
        # Les dalles des nouvelles deja faites (draw_toasts), bornees.
        self._toast_memo: dict = {}
        self.band_hits: dict = {}
        self.toast_hits: list = []
        # "zones" (teinte des zones d'influence) ou "relief".
        self.map_mode = "zones"
        self.mode_hits: dict = {}
        # La liste des modes de carte (le bouton en bas a gauche) est ouverte.
        self.mode_menu_open = False
        # La carte des grands tournants : le tournant choisi, ses lignes.
        self.turning_pick: str | None = None
        self.turning_hits: dict = {}
        self.panel_hits: dict = {}
        self.event_hits: dict = {}
        # Le tutoriel (render_tutoriel.py) : sa fiche (le bouton est a l'ecran titre).
        self.tuto_hits: dict = {}
        # Le bandeau des situations (uid -> dalle) et leur fenetre.
        self.situation_hits: dict = {}
        self.situation_window: dict = {}
        # La bataille en cours du joueur (render_battle.py).
        self.battle_hits: dict = {}
        # Ecran du village, fenetre de fondation (render_village.py).
        self.village_hits: dict = {}
        self.village_armies: list = []
        self.found_hits: dict = {}
        # Ecran du commerce (render_trade.py).
        self.trade_hits: dict = {}
        self.treasury_hits: dict = {}
        self.country_hits: dict = {}
        self.wars_hits: dict = {}
        self.decisions_hits: dict = {}
        self.trade_partners: list = []
        self.trade_routes: list = []
        self.trade_candidates: list = []

    def _atlas_labels(self, world):
        key = (id(world), world.width, world.height, world.wrap_x)
        if self._atlas is None or self._atlas_key != key:
            self._atlas = build_atlas_labels(world)
            self._atlas_key = key
        return self._atlas

    def _outlined_text(self, font, text: str, color, cx: float, cy: float, target=None) -> None:
        target = self.screen if target is None else target
        shadow = (20, 18, 14)
        surf = font.render(text, True, color)
        x = int(cx - surf.get_width() / 2)
        y = int(cy - surf.get_height() / 2)
        outline = font.render(text, True, shadow)
        for ox, oy in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (1, 1)):
            target.blit(outline, (x + ox, y + oy))
        target.blit(surf, (x, y))

    def _planet_for(self, world) -> Planet:
        if self._planet is None or self._planet.world is not world:
            self._planet = Planet(world)
            self._layer_key = None
        return self._planet

    def _draw_sphere(self, state: GameState, yaw: float, pitch: float, zoom: float, roll: float = 0.0) -> None:
        # La planete est peinte dans un calque (_layer), recopie a chaque image.
        # LA CAMERA QUI BOUGE (ou que le joueur tient) : L'IMAGE QUI SUIT LA
        # MAIN (_paint_moving) - la derniere image nette reprojetee sur la vue
        # du moment, l'image rapide (Planet.quick_view) dans ses seuls trous ;
        # sans image nette de reference, l'image rapide partout. AU REPOS :
        # l'image nette se fait PAR MORCEAUX (_refine), quelques millisecondes
        # par image : hors de l'ecran apres l'image reprojetee (puis un fondu,
        # FADE_FRAMES images), bande par bande a l'ecran apres l'image rapide ;
        # jamais un bloc d'une demi-seconde (L'IMAGE QUI S'AFFINE, 2026-12-02).
        # La premiere image d'un monde, elle, est nette d'un coup.
        # L'image nette, elle, ne se refait que pour ce qui change sous les
        # yeux (LE GALOP) : le fond avec la vue, la saison DES RANGEES QU'IL
        # MONTRE, le mode de carte ; le brouillard et les zones chacun a part.
        now = time.perf_counter()
        last, self._sphere_at = self._sphere_at, now
        # La duree de l'image d'avant (bornee) : l'affinage en prend sa part.
        self._frame_period = 0.0 if last is None else min(0.2, now - last)
        planet = self._planet_for(state.world)
        sw, sh = self.screen.get_size()
        cx, cy, focal, dist = view_params(zoom, sw, sh, HUD_HEIGHT)
        planet.zones_on = self.map_mode in ("zones", "suzerains", "tournants")
        planet.realm_on = self.map_mode == "suzerains"
        planet.turn_pick = self.shown_turning(state) if self.map_mode == "tournants" else None
        planet.res_on = self.map_mode == "ressources"
        planet.res_hidden = resources.hidden_for(state.tribes.get(getattr(state, "viewer", None))) if getattr(state, "tribes", None) else frozenset()
        planet.trade_on = self.map_mode == "commerce"
        # AU MILIEU D'UNE SEMAINE (glisse.held ; 2026-12-10, tour 6 ter) : le
        # brouillard et les zones de la semaine montree (la pause defait la
        # semaine : la vue revenait en arriere) ; ils se prennent a la semaine
        # montree (week_shown). Apres une semaine defaite, ce qu'elle avait
        # decouvert attend qu'elle se refasse (planet.fog_grow, week_undone).
        planet.season_hold = glisse.held(state)
        if planet.season_hold:
            fog_gen = planet.fog_gen
        else:
            planet.fog_grow = not self._fog_undone
            fog_gen = planet.sync_fog(state)
            if planet.zones_on:
                planet.sync_zones(state)
        view_key = (sw, sh, yaw, pitch, roll, dist)
        fields_gen = planet.sync_fields(self._seen_fields(state))
        layer = self._layer
        if layer is None or layer.get_size() != (sw, sh):
            layer = self._layer = pygame.Surface((sw, sh))
            self._base = pygame.Surface((sw, sh))
            self._layer_key = None
            self._shown = None
        clip = pygame.Rect(0, HUD_HEIGHT, sw, sh - HUD_HEIGHT)
        here = (planet, view_key)
        gpu = self._gpu_globe()
        if gpu is not None and self._paint_gpu(gpu, layer, state, planet, yaw, pitch, roll, cx, cy, focal, dist, here, fog_gen, fields_gen):
            self._view_last = here
            self.screen.blit(layer, (0, 0))
            return
        moving = self._shown is None or self._view_last != here
        # Le calque montre-t-il un autre monde (le titre, avant la partie) ?
        other = self._view_last is None or self._view_last[0] is not planet
        self._view_last = here
        ref = self._ref
        if (self._shown != "fine" or other) and (ref is None or ref[0][0] is not planet or ref[0][2] != (sw, sh)):
            # LA PREMIERE IMAGE D'UN MONDE (le chargement, le titre, une autre
            # taille d'ecran) : nette d'un coup (quelques centaines de
            # millisecondes, une fois), jamais des pavés puis une coupure
            # nette / floue qui descend.
            self._job = None
            self._ref_job = None
            self._repro = True
            beat = time.perf_counter()
            for _ in self._refine(state, planet, yaw, pitch, roll, cx, cy, focal, dist, clip, view_key, fog_gen, fields_gen):
                if time.perf_counter() - beat > 0.2:
                    # La fenetre repond pendant ce temps (Windows ne la dit
                    # pas « figee ») ; les evenements attendent leur tour.
                    pygame.event.pump()
                    beat = time.perf_counter()
            self._fade = None
            self.screen.blit(layer, (0, 0))
            return
        if moving or (self.camera_busy and self._shown != "fine"):
            # La vue bouge, ou la main tient la camera : l'image qui suit la
            # main (la derniere image nette reprojetee ; l'image rapide dans
            # ses trous), refaite si la vue ou la partie a change ; jamais
            # l'affinage visible. En arriere-plan, l'image nette d'une vue
            # recente se prepare (_ref_job) : la reference se rapproche.
            self._job = None
            quick = (here, fog_gen, planet.zone_key(), fields_gen, planet.mode_key(), planet.season_gen())
            if moving or self._shown != "quick" or self._quick_key != quick:
                self._paint_moving(layer, state, planet, yaw, pitch, roll, cx, cy, focal, dist, clip)
                self._quick_key = quick
            self._shown = "quick"
            self._track_camera(now, (yaw, pitch, roll))
            self._advance_ref(state, planet, yaw, pitch, roll, cx, cy, focal, dist, clip)
            self.screen.blit(layer, (0, 0))
            return
        self._ref_job = None
        if self._job is not None and self._job_key != (here, planet.mode_key()):
            # Le mode de carte a change en route : l'affinage repart.
            self._job = None
        fresh = (
            self._shown == "fine"
            and self._layer_key == (view_key, planet.base_key())
            and self._fog_key == (here, fog_gen)
            and self._zone_over_key == (here, planet.zone_key(), fields_gen)
        )
        if not fresh and self._job is None:
            self._job = self._refine(state, planet, yaw, pitch, roll, cx, cy, focal, dist, clip, view_key, fog_gen, fields_gen)
            self._job_key = (here, planet.mode_key())
        if self._job is not None:
            self._advance(state, planet, yaw, pitch, roll, cx, cy, focal, dist)
        elif fresh:
            self._advance_prefetch(planet, yaw, pitch, roll, cx, cy, focal, dist, clip, here)
        self.screen.blit(layer, (0, 0))
        if self._fade is not None:
            # L'image nette vient de remplacer celle du geste : celle-ci
            # s'efface en quelques images (pas de saut).
            surf, left = self._fade
            surf.set_alpha(int(255 * left / (FADE_FRAMES + 1)))
            self.screen.blit(surf, (0, 0))
            self._fade = (surf, left - 1) if left > 1 else None

    def _gpu_globe(self):
        """La planete par la carte graphique (globe_gpu.shared), ou None."""
        if self._gpu is None:
            self._gpu = globe_gpu.shared() or False
        return self._gpu or None

    def _paint_gpu(self, gpu, layer, state, planet, yaw, pitch, roll, cx, cy, focal, dist, here, fog_gen, fields_gen) -> bool:
        """LA PLANETE PAR LA CARTE GRAPHIQUE : toute l'image nette d'un coup
        (quelques millisecondes), refaite seulement si la vue, le brouillard,
        les zones, les champs, le mode de carte ou la saison ont change ;
        puis le lisere, les rivieres et l'atlas par-dessus. False : la carte
        graphique a echoue (le processeur reprend, pour toute la partie)."""
        key = (here, cx, cy, focal, fog_gen, planet.zone_key(), fields_gen, planet.mode_key(), planet.season_gen())
        if key != self._gpu_key:
            try:
                gpu.draw(layer, planet, yaw, pitch, roll, cx, cy, focal, dist, HUD_HEIGHT)
            except Exception as exc:
                globe_gpu.REASON = f"{type(exc).__name__}: {exc}"
                self._gpu = False
                self._gpu_key = None
                self._shown = None
                return False
            self._limb_line(layer, cx, cy, focal, dist)
            planet.draw_rivers(layer, state, yaw, pitch, roll, cx, cy, focal, dist)
            if dist >= 1.72:
                self._draw_atlas_globe(layer, state, planet, yaw, pitch, roll, cx, cy, focal, dist)
            self._gpu_key = key
        self._job = None
        self._ref_job = None
        self._fade = None
        self._shown = "fine"
        return True

    def _advance(self, state, planet, yaw, pitch, roll, cx, cy, focal, dist) -> None:
        """Quelques morceaux de l'image nette, tant qu'on reste sous le budget
        de l'image ; les rivieres (et les noms de l'atlas) sur les bandes
        nettes qu'elle montre deja."""
        start = time.perf_counter()
        budget = self.refine_budget
        if budget is not None:
            budget = max(budget, REFINE_SHARE * self._frame_period)
        rects = []
        while self._job is not None:
            try:
                out = next(self._job)
            except StopIteration:
                self._job = None
                break
            if out is not None:
                rects.append(out)
            if budget is not None and time.perf_counter() - start >= budget:
                break
        if rects and self._job is not None:
            layer = self._layer
            layer.set_clip(rects[0].unionall(rects[1:]))
            planet.draw_rivers(layer, state, yaw, pitch, roll, cx, cy, focal, dist)
            if dist >= 1.72:
                self._draw_atlas_globe(layer, state, planet, yaw, pitch, roll, cx, cy, focal, dist)
            layer.set_clip(None)

    def _refine(self, state, planet, yaw, pitch, roll, cx, cy, focal, dist, clip, view_key, fog_gen, fields_gen):
        """L'IMAGE NETTE PAR MORCEAUX (un generateur : un yield entre deux
        morceaux) : ce qui est perime seulement - le brouillard de la vue, les
        zones, puis le fond, bande par bande, de la souris vers les bords
        (chaque bande nette se montre aussitot a la place de l'image rapide,
        avec ses calques). A la fin, l'image entiere se compose d'un coup, par
        les memes operations que toujours : la meme au pixel pres."""
        here = (planet, view_key)
        fog_key = (here, fog_gen)
        fog_over = self._fog_over
        if self._fog_key != fog_key:
            fog_over = yield from planet.fog_steps(state, yaw, pitch, roll, cx, cy, focal, dist, clip, OVERLAY_SAMPLES, REFINE_CHUNK)
            yield None
        zone_key = (here, planet.zone_key(), fields_gen)
        zone_over = self._zone_over
        if self._zone_over_key != zone_key:
            zone_over = yield from planet.zone_steps(state, yaw, pitch, roll, cx, cy, focal, dist, clip, OVERLAY_SAMPLES, REFINE_CHUNK)
            yield None
        seasons = planet.season_gen()
        painted = False
        if self._shown != "fine" or self._layer_key != (view_key, planet.base_key()):
            # Par bandes a l'ecran seulement apres l'image rapide seule ;
            # apres l'image reprojetee (deja nette, presque partout), hors de
            # l'ecran, puis d'un fondu.
            show = self._shown != "fine" and not self._repro
            my = pygame.mouse.get_pos()[1]
            first = my if clip.top <= my < clip.bottom else int(cy)
            fine = max(FINE_SAMPLES, clip.width * clip.height)
            steps = planet.texture_steps(state, yaw, pitch, roll, cx, cy, focal, dist, clip, fine, REFINE_CHUNK, first, show)
            while True:
                try:
                    band = next(steps)
                except StopIteration as done:
                    tex = done.value
                    break
                if band is not None:
                    self._show_band(band, fog_over, zone_over, cx, cy, focal, dist)
                    yield band[2]
                else:
                    yield None
            surf = tex[0] if tex is not None else None
            if surf is None or surf is not self._base_tex:
                yield None
                self._paint_base(self._base, tex, cx, cy, focal, dist)
                self._base_tex = surf
                painted = True
                yield None
            # La cle du fond peint : la saison des rangees qu'il montre (une
            # saison qui a change pendant l'affinage : il se recolore ensuite).
            self._layer_key = (view_key, planet.base_key() if planet.season_gen() == seasons else None)
        self._fog_over, self._fog_key = fog_over, fog_key
        self._zone_over, self._zone_over_key = zone_over, zone_key
        layer = self._layer
        sw, sh = layer.get_size()
        under = self._under
        if under is None or under.get_size() != (sw, sh):
            under = self._under = pygame.Surface((sw, sh))
            painted = True
        if painted or self._under_key != zone_key:
            # Le sol et les zones, gardes ensemble : le brouillard qui bouge
            # ne refait que sa multiplication par-dessus.
            under.blit(self._base, (0, 0))
            if zone_over is not None and zone_over[0] is not None:
                under.blit(zone_over[0], zone_over[1])
            self._under_key = zone_key
            # Hors de l'ecran jusqu'ici : la suite (ce qui se voit) d'un coup.
            yield None
        if self._shown != "fine" and self._repro:
            # L'image du geste, gardee pour le fondu vers l'image nette.
            old = self._kept_surface("fade", layer.get_size(), layer)
            old.blit(layer, (0, 0))
            self._fade = (old, FADE_FRAMES)
        layer.blit(under, (0, 0))
        if fog_over is not None:
            layer.blit(fog_over[0], fog_over[1], special_flags=pygame.BLEND_MULT)
        # La reference du prochain geste : cette image, sans rivieres ni noms
        # (eux se redessinent a chaque image du geste).
        ref = self._kept_surface("ref", layer.get_size(), layer)
        ref.blit(layer, (0, 0))
        self._keep_ref(planet, ref, (yaw, pitch, roll, cx, cy, focal, dist), clip)
        planet.draw_rivers(layer, state, yaw, pitch, roll, cx, cy, focal, dist)
        if dist >= 1.72:
            self._draw_atlas_globe(layer, state, planet, yaw, pitch, roll, cx, cy, focal, dist)
        self._shown = "fine"

    def _show_band(self, band, fog_over, zone_over, cx, cy, focal, dist) -> None:
        """Une bande nette du fond, avec ses calques nets, a la place de
        l'image rapide (le reste de l'image ne bouge pas)."""
        surf, pos, rect = band
        layer = self._layer
        layer.set_clip(rect)
        self._paint_background(layer, cx, cy, focal, dist)
        layer.blit(surf, pos)
        self._limb_line(layer, cx, cy, focal, dist)
        if zone_over is not None and zone_over[0] is not None:
            layer.blit(zone_over[0], zone_over[1])
        if fog_over is not None:
            layer.blit(fog_over[0], fog_over[1], special_flags=pygame.BLEND_MULT)
        layer.set_clip(None)

    def _paint_quick(self, layer, state, planet, yaw, pitch, roll, cx, cy, focal, dist, clip) -> None:
        """L'image de la camera qui bouge : le fond, la planete rapide et
        douce (sol, zones, brouillard melanges), les rivieres, l'atlas."""
        self._paint_background(layer, cx, cy, focal, dist)
        quick = planet.quick_view(state, yaw, pitch, roll, cx, cy, focal, dist, clip)
        if quick is not None:
            layer.blit(quick[0], quick[1])
        self._limb_line(layer, cx, cy, focal, dist)
        planet.draw_rivers(layer, state, yaw, pitch, roll, cx, cy, focal, dist)
        if dist >= 1.72:
            self._draw_atlas_globe(layer, state, planet, yaw, pitch, roll, cx, cy, focal, dist)

    def _kept_surface(self, name: str, size, like) -> pygame.Surface:
        """Une surface gardee (au format de `like`), refaite si sa taille
        change : pas d'allocation de la taille de l'ecran a chaque image."""
        surf = self._kept.get(name)
        if surf is None or surf.get_size() != tuple(size):
            surf = self._kept[name] = pygame.Surface(size, 0, like)
        return surf

    def _keep_ref(self, planet, surf, view, clip) -> None:
        """La reference des gestes : une image nette de la planete (sans
        rivieres ni noms), sa vue, son cadre ; valable pour cette planete, ce
        mode de carte et cette taille d'ecran."""
        self._ref = ((planet, planet.mode_key(), surf.get_size()), surf, view, clip.copy())

    def _paint_moving(self, layer, state, planet, yaw, pitch, roll, cx, cy, focal, dist, clip) -> None:
        """L'IMAGE QUI SUIT LA MAIN (2026-12-02) : la derniere image nette,
        reprojetee sur la vue du moment (globe_draw.reproject_plan : des blocs
        de pixels nets, decales comme la sphere le veut ; un zoom la remet
        d'abord a l'echelle ; la ou aucun bloc ne tient, pixel par pixel ;
        l'eclairage se corrige a part). Seuls les trous
        (ce que l'image nette n'avait pas : un bord neuf) prennent l'image
        rapide, calculee sur eux seuls. Sans reference (le premier geste, un
        autre mode de carte) : l'image rapide partout."""
        ref = self._ref
        self._fade = None
        if ref is None or ref[0] != (planet, planet.mode_key(), layer.get_size()):
            self._repro = False
            self._paint_quick(layer, state, planet, yaw, pitch, roll, cx, cy, focal, dist, clip)
            return
        self._repro = True
        _key, surf, old, old_clip = ref
        plan = reproject_plan(old, (yaw, pitch, roll, cx, cy, focal, dist), old_clip, clip)
        self._paint_background(layer, cx, cy, focal, dist)
        holes = plan["holes"] or ()
        # Les trous a l'image rapide, plus fine que celle de l'ecran entier
        # (QUICK_HOLE_DENSITY points par pixel), mais pas plus de points en
        # tout qu'elle (de grands trous : un geste rapide) ; les tuiles qui
        # leur manquent se cuisent QUICK_BAKE secondes pour toute l'image.
        # Et en HOLE_BUDGET secondes (le temps d'un point mesure aux images
        # d'avant) : un grand saut a moins de points.
        area = sum(h.width * h.height for h in holes)
        total = min(QUICK_SAMPLES, area * QUICK_HOLE_DENSITY, HOLE_BUDGET / self._hole_rate)
        share = total / max(1.0, area * QUICK_HOLE_DENSITY)
        start = time.perf_counter()
        planet.bake_deadline = start + QUICK_BAKE
        used = 0
        for hole in holes:
            samples = int(min(QUICK_SAMPLES, max(QUICK_HOLE_MIN, hole.width * hole.height * QUICK_HOLE_DENSITY * share)))
            used += samples
            quick = planet.quick_view(state, yaw, pitch, roll, cx, cy, focal, dist, hole, samples, hole=True)
            if quick is not None:
                layer.blit(quick[0], quick[1])
        planet.bake_deadline = None
        if used:
            rate = (time.perf_counter() - start) / used
            self._hole_rate = min(1e-4, max(1e-8, 0.7 * self._hole_rate + 0.3 * rate))
        src = surf
        if plan["scale"] is not None:
            rect, size = plan["scale"]
            src = self._kept_surface("ref_scaled", size, surf)
            pygame.transform.smoothscale(surf.subsurface(rect), size, src)
        seq = []
        for xs, ys, us, vs, ws, size in plan["blits"]:
            seq.extend(
                (src, (x, y), (u, v, w, size))
                for x, y, u, v, w in zip(xs.tolist(), ys.tolist(), us.tolist(), vs.tolist(), ws.tolist())
            )
        layer.blits(seq, doreturn=False)
        if plan["gather"]:
            # La ou aucun bloc ne tient : chaque pixel prend le sien.
            dst = pygame.surfarray.pixels2d(layer)
            pix = pygame.surfarray.pixels2d(surf)
            for x, y, u, v in plan["gather"]:
                dst[x, y] = pix[u, v]
            del dst, pix
        if plan["light"] is not None:
            self._relight(layer, plan["light"], plan["origin"], plan["step"])
        self._planet_frame(layer, cx, cy, focal, dist)
        self._limb_line(layer, cx, cy, focal, dist)
        if tuple(old[3:]) == (cx, cy, focal, dist):
            self._ring_from(layer, surf, cx, cy, focal, dist)
        planet.draw_rivers(layer, state, yaw, pitch, roll, cx, cy, focal, dist)
        if dist >= 1.72:
            self._draw_atlas_globe(layer, state, planet, yaw, pitch, roll, cx, cy, focal, dist)

    def _ring_from(self, layer, surf, cx, cy, focal, dist) -> None:
        """Le bord de la planete (quelques pixels de part et d'autre, avec son
        lisere) tel que l'image nette le montre : au meme zoom, il n'a pas
        bouge ; le brouillard l'y assombrit (le lisere vif de l'image rapide
        s'eteindrait au lacher)."""
        sw, sh = layer.get_size()
        key = (sw, sh, cx, cy, focal, dist)
        if self._ring_key != key:
            limb = focal / math.sqrt(max(1e-4, dist * dist - 1.0))
            xs, ys = [], []
            lo, hi = limb - 2.5, limb + 3.5
            for y in range(max(HUD_HEIGHT, int(cy - hi) - 1), min(sh, int(cy + hi) + 2)):
                d = y + 0.5 - cy
                if abs(d) > hi:
                    continue
                wo = math.sqrt(hi * hi - d * d)
                wi = math.sqrt(max(0.0, lo * lo - d * d))
                for a, b in ((cx - wo, cx - wi), (cx + wi, cx + wo)):
                    x0, x1 = max(0, math.ceil(a - 0.5)), min(sw - 1, math.floor(b - 0.5))
                    if x1 >= x0:
                        xs.append(np.arange(x0, x1 + 1, dtype=np.int32))
                        ys.append(np.full(x1 - x0 + 1, y, dtype=np.int32))
            self._ring = (np.concatenate(xs), np.concatenate(ys)) if xs else None
            self._ring_key = key
        if self._ring is not None:
            dst = pygame.surfarray.pixels2d(layer)
            dst[self._ring] = pygame.surfarray.pixels2d(surf)[self._ring]
            del dst

    def _relight(self, layer, ratio, origin, step) -> None:
        """L'eclairage de la vue du moment sur des pixels eclaires pour une
        autre : chaque pixel fois `ratio` (le rapport au point de la grille le
        plus proche). Une multiplication de pygame n'assombrit que : la
        part au-dela de 1 s'ajoute (le pixel fois ratio - 1), a part."""
        gh, gw = ratio.shape
        size = (gw * step, gh * step)
        neg = np.clip(np.rint(np.minimum(ratio, 1.0) * 256.0), 0, 255).astype(np.uint8)
        pos = np.clip(np.rint((np.maximum(ratio, 1.0) - 1.0) * 256.0), 0, 255).astype(np.uint8)
        area = pygame.Rect(origin, size)
        dark = self._gray("light_dark", neg, size, layer)
        if pos.any():
            more = self._gray("light_more", pos, size, layer)
            extra = self._kept_surface("light_extra", size, layer)
            extra.blit(layer, (0, 0), area)
            extra.blit(more, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
            layer.blit(dark, area.topleft, special_flags=pygame.BLEND_RGB_MULT)
            layer.blit(extra, area.topleft, special_flags=pygame.BLEND_RGB_ADD)
        else:
            layer.blit(dark, area.topleft, special_flags=pygame.BLEND_RGB_MULT)

    def _gray(self, name: str, values, size, like) -> pygame.Surface:
        """Une image grise (values : rangees x colonnes, 0..255) agrandie a
        `size` (chaque point sur son carre), dans des surfaces gardees."""
        gh, gw = values.shape
        small = self._kept_surface(name + "_small", (gw, gh), like)
        view = pygame.surfarray.pixels3d(small)
        view[...] = values.T[:, :, None]
        del view
        big = self._kept_surface(name, size, like)
        # Au plus proche (pas en douceur : quatre fois plus vite) : d'un point
        # de la grille au suivant, l'eclairage change de moins d'un pour cent.
        pygame.transform.scale(small, size, big)
        return big

    def _planet_frame(self, layer, cx, cy, focal, dist) -> None:
        """Hors de la planete (et sur son dernier pixel) : le fond, par-dessus
        les blocs de l'image qui suit la main (un bloc au bord deborde)."""
        sw, sh = layer.get_size()
        limb = focal / math.sqrt(max(1e-4, dist * dist - 1.0))
        corner = max(math.hypot(cx - x, cy - y) for x in (0, sw) for y in (HUD_HEIGHT, sh))
        if limb - 1.0 >= corner:
            return
        key = (sw, sh, cx, cy, focal, dist)
        frame = self._kept_surface("frame", (sw, sh), layer)
        if self._frame_key != key:
            self._paint_background(frame, cx, cy, focal, dist)
            pygame.draw.circle(frame, (255, 0, 255), (int(cx), int(cy)), max(0, int(limb - 1.0)))
            frame.set_colorkey((255, 0, 255))
            self._frame_key = key
        layer.blit(frame, (0, 0))

    def _advance_ref(self, state, planet, yaw, pitch, roll, cx, cy, focal, dist, clip) -> None:
        """Pendant que la camera bouge : l'image nette d'une vue recente se
        fait en arriere-plan, quelques millisecondes par image, sans rien
        changer a l'ecran ; finie, elle devient la reference des gestes (la
        planete du titre qui tourne sans fin, un long glisser, les fleches
        tenues : l'image reste nette)."""
        if self.refine_budget is None:
            return
        if self._ref_job is None or self._ref_job_key != (planet, planet.mode_key(), self.screen.get_size()):
            yaw, pitch, roll = self._ahead((yaw, pitch, roll), cx, cy, focal, dist)
            self._ref_job = self._ref_steps(state, planet, yaw, pitch, roll, cx, cy, focal, dist, clip)
            self._ref_job_key = (planet, planet.mode_key(), self.screen.get_size())
            self._ref_started = time.perf_counter()
        start = time.perf_counter()
        budget = REF_BUDGET if self._frame_period <= REF_SLOW else REF_BUDGET * 0.5
        while self._ref_job is not None:
            try:
                next(self._ref_job)
            except StopIteration:
                self._ref_job = None
                # La nouvelle reference se montre a l'image suivante.
                self._quick_key = None
                took = time.perf_counter() - self._ref_started
                self._ref_dur = min(3.0, max(0.1, 0.5 * self._ref_dur + 0.5 * took))
                break
            if time.perf_counter() - start >= budget:
                break

    def _ahead(self, cam, cx, cy, focal, dist) -> tuple[float, float, float]:
        """La vue ou sera la camera (yaw, pitch, roll) quand la reference
        commencee maintenant sera finie (sa vitesse de rotation fois la duree
        des references d'avant) ; le sol du centre de l'ecran n'y avance pas
        de plus d'une demi-largeur d'ecran (un elan qui ralentit, une main qui
        hesite)."""
        spin = self._cam_vel
        if not any(spin):
            return cam
        t = self._ref_dur
        ground = lonlat_under(0.0, 0.0, *cam, dist)
        if ground is not None:
            at = project_xyz(*rotate_xyz(*xyz_from_lonlat(*ground), *camera_spun(cam, spin, t)), cx, cy, focal, dist)
            shift = math.inf if at is None else math.hypot(at[0] - cx, at[1] - cy)
            limit = 0.5 * self.screen.get_width()
            if shift > limit:
                t *= limit / shift
        return camera_spun(cam, spin, t)

    def _track_camera(self, now: float, cam) -> None:
        """La vitesse de rotation de la camera (globe.camera_spin : un vecteur
        du repere de la camera, radians par seconde, lissee) ; nulle apres un
        arret."""
        last, self._cam_track = self._cam_track, (now, cam)
        if last is None or not 0.0 < now - last[0] < 0.25:
            self._cam_vel = (0.0, 0.0, 0.0)
            return
        spin = camera_spin(last[1], cam, now - last[0])
        self._cam_vel = tuple(0.6 * o + 0.4 * v for o, v in zip(self._cam_vel, spin))

    def _advance_prefetch(self, planet, yaw, pitch, roll, cx, cy, focal, dist, clip, here) -> None:
        """Au repos, l'image nette finie : quelques millisecondes de tuiles
        cuites d'avance autour de la vue (Planet.prefetch_steps) ; rien a
        l'ecran ne change."""
        if self.refine_budget is None or self._frame_period > PREFETCH_SLOW:
            return
        key = (here, planet.mode_key())
        if self._prefetch_key != key:
            # Le pas des trous de l'image qui suit la main.
            step = max(1, math.ceil(math.sqrt(1.0 / QUICK_HOLE_DENSITY)))
            self._prefetch = planet.prefetch_steps(yaw, pitch, roll, cx, cy, focal, dist, clip, step)
            self._prefetch_key = key
        start = time.perf_counter()
        while self._prefetch is not None and time.perf_counter() - start < PREFETCH_BUDGET:
            try:
                next(self._prefetch)
            except StopIteration:
                self._prefetch = None

    def _ref_steps(self, state, planet, yaw, pitch, roll, cx, cy, focal, dist, clip):
        """L'image nette de la vue (yaw, pitch, zoom) par petits morceaux,
        composee hors de l'ecran comme _refine la compose (le fond, les
        zones, le brouillard), puis gardee comme reference."""
        fog_over = yield from planet.fog_steps(state, yaw, pitch, roll, cx, cy, focal, dist, clip, OVERLAY_SAMPLES, REF_CHUNK)
        yield
        zone_over = yield from planet.zone_steps(state, yaw, pitch, roll, cx, cy, focal, dist, clip, OVERLAY_SAMPLES, REF_CHUNK)
        yield
        fine = max(FINE_SAMPLES, clip.width * clip.height)
        tex = yield from planet.texture_steps(state, yaw, pitch, roll, cx, cy, focal, dist, clip, fine, REF_CHUNK)
        yield
        size = self.screen.get_size()
        used = self._ref[1] if self._ref is not None else None
        name = "ref_b" if used is self._kept.get("ref") else "ref"
        out = self._kept_surface(name, size, self._layer)
        self._paint_base(out, tex, cx, cy, focal, dist)
        yield
        if zone_over is not None and zone_over[0] is not None:
            out.blit(zone_over[0], zone_over[1])
        if fog_over is not None:
            out.blit(fog_over[0], fog_over[1], special_flags=pygame.BLEND_MULT)
        self._keep_ref(planet, out, (yaw, pitch, roll, cx, cy, focal, dist), clip)

    def _seen_fields(self, state) -> list:
        """Les champs des villages que le joueur voit (les siens, ou il est
        alle ; ceux des autres sous ses yeux) : (colonne, rangee)."""
        out = []
        me = getattr(state, "viewer", None)
        if me is None or not hasattr(state, "sites"):
            return out
        for site in state.sites.values():
            if site.kind != "village" or not site.data.fields:
                continue
            mine = site.tribe_id == me
            if (is_explored(state, site.hex, me) if mine else is_visible(state, site.hex, me)):
                # Des champs ravages (ravage.py) palissent : la part qui reste.
                left = round(1.0 - 0.8 * site.data.ravaged, 2)
                out.extend((f[0], f[1], left) for f in site.data.fields)
        return out

    def _paint_base(self, target, tex, cx, cy, focal, dist) -> None:
        """Le fond : l'espace, l'ocean deviné au bord, les sols eclaires (tex :
        Planet.texture_steps, la surface et sa position, ou None)."""
        self._paint_background(target, cx, cy, focal, dist)
        if tex is not None:
            surf, pos = tex
            target.blit(surf, pos)
        self._limb_line(target, cx, cy, focal, dist)

    def _paint_background(self, target, cx, cy, focal, dist) -> None:
        """L'espace et, si la planete y tient, l'ocean deviné a son bord."""
        sw, sh = target.get_size()
        target.fill((14, 11, 9))
        limb = focal / math.sqrt(max(1e-4, dist * dist - 1.0))
        if limb < max(sw, sh) * 2.4:
            pygame.draw.circle(target, (70, 110, 150), (int(cx), int(cy)), int(limb + 6))
            pygame.draw.circle(target, FOG_UNEXPLORED, (int(cx), int(cy)), max(1, int(limb + 1)))

    def _limb_line(self, target, cx, cy, focal, dist) -> None:
        """Le fin liseré du bord de la planete, vue de loin."""
        sw, sh = target.get_size()
        limb = focal / math.sqrt(max(1e-4, dist * dist - 1.0))
        if limb < min(sw, sh) * 0.9:
            pygame.draw.circle(target, (170, 200, 230), (int(cx), int(cy)), int(limb + 1), 1)

    def shown_count(self, state: GameState, band) -> int:
        """Les gens d'une bande a l'ecran, entre deux semaines (shown_count :
        pour les panneaux qui n'importent pas ce module)."""
        return shown_count(state, band)

    def _band_marks(self, state: GameState) -> tuple[dict, set]:
        """Ce que disent les jetons au-dela de la marche : la FAIM de vos bandes
        (objectifs.hunger_alarm, une fois par semaine de jeu) et les peuples EN GUERRE
        avec vous (guerre.hostiles, deux fois par seconde : une guerre declaree
        en pause se voit aussitot)."""
        # Refaite quand la semaine change ou qu'un ordre change vos bandes (un
        # Reunir en pause : 2026-12-08, tour 5) ; au milieu d'une semaine,
        # celle d'entre deux semaines, comme la fiche et le nombre du jeton
        # (shown_people).
        mine = tuple((b.id, b.population, int(b.stock)) for b in state.bands.values() if b.tribe_id == state.viewer)
        # Et quand le plan d'hiver ou une prevision est refait (2026-12-12,
        # tour 8 ter, joue : au chargement, le jeton gardait l'alarme d'avant
        # le plan, la colonne l'avait deja retiree ; « gardez-la ici »).
        key = (id(state), state.tick_count, state.viewer, mine, _situations.plan_rev(state), forecast_rev(state))
        mid = state.__dict__.get("_mid_step") and getattr(self, "_hunger_key", None) is not None and self._hunger_key[0] == id(state)
        if not mid and getattr(self, "_hunger_key", None) != key:
            self._hunger_key = key
            self._hunger = {}
            for b in state.bands.values():
                if b.tribe_id == state.viewer:
                    # La faim d'aujourd'hui (sim.band_hunger : la bulle du lieu
                    # dit la meme), et LA FAIM QUI VA TUER (objectifs.
                    # hunger_alarm ; 2026-12-12, tour 8 ter : la fiche disait
                    # « −3 au printemps », le jeton rien) : la regle de la
                    # fiche, de la colonne, de la barre et de l'arret. Rouge :
                    # elle tue ; ocre : la reserve baisse, ou des morts prevues
                    # bientot.
                    now, alarm = band_hunger(state, b), _objectifs.hunger_alarm(state, b)
                    h = "famine" if now == "famine" or alarm == "tue" else "disette" if now or alarm else ""
                    if h:
                        self._hunger[b.id] = h
            # Les villages dont on ravage les champs, ou qu'on assiege (le
            # signe du feu ; le survol le dit en mots : sim._trouble_lines).
            self._burning = {
                s.data.band for s in state.sites.values()
                if s.kind == "village" and (s.data.ravage > 0 or s.data.siege > 0)
            }
        key2 = (id(state), state.tick_count, state.viewer, pygame.time.get_ticks() // 500)
        if getattr(self, "_hostile_key", None) != key2:
            self._hostile_key = key2
            self._hostile = guerre.hostiles(state, state.viewer)
        return self._hunger, self._hostile

    def _draw_atlas_globe(self, target, state, planet, yaw, pitch, roll, cx, cy, focal, dist) -> None:
        world = state.world
        for lab in self._atlas_labels(world):
            col = int(lab.col) % world.width
            row = max(0, min(world.height - 1, int(lab.row)))
            if not planet.explored_at(col, row):
                continue
            hx = offset_to_axial(col, row)
            pos = hex_to_globe_screen(hx, world, yaw, pitch, roll, cx, cy, focal, dist)
            if pos is None:
                continue
            font = self.atlas_font if lab.kind in ("land", "ice") else self.atlas_small
            color = (190, 220, 240) if lab.kind == "sea" else (255, 244, 214)
            self._outlined_text(font, lab.name, color, pos[0], pos[1], target)

    def draw(
        self,
        state: GameState,
        camera_x: float,
        camera_y: float,
        zoom: float,
        selected_id: int | None,
        menu_open: bool = False,
        globe_yaw: float = 0.0,
        globe_pitch: float = 0.0,
        side_panel: str | None = None,
        log_filter: str = FILTER_ALL,
        log_newest: bool = True,
        toasts: list | None = None,
        hover_info: dict | None = None,
        pin_info: dict | None = None,
        tech_pick: str | None = None,
        open_fight=None,
        ui: dict | None = None,
        globe_roll: float = 0.0,
    ) -> None:
        self.screen.fill((14, 11, 9))
        w, h = self.screen.get_size()
        # Les fenetres ouvertes a cette image, dans l'ordre du dessin
        # (fenetres.place : chacune a sa place ; fenetres.draw_grips : sa
        # poignee, juste apres elle).
        # Les fenetres de l'image d'avant : ce qui est dessine SOUS elles
        # (la colonne de gauche) ne s'allume pas a travers (fenetres.under).
        self.windows_before = getattr(self, "windows", None) or {}
        fenetres.frame_start(self)
        self.windows = {}
        self._gripped = set()
        # Ce que l'interface couvre de la carte cette image (covered) ; celle
        # d'avant, pour le repere de la bande (finder_covers).
        self._cover_before = getattr(self, "cover", [])
        self.cover = []
        # Ce qui se lit a l'ecran (l'image d'avant) : les bulles ne s'y posent
        # pas s'il y a une place (theme.set_slabs, frame_slabs).
        theme.set_slabs(self.frame_slabs())
        # L'arbre de cette partie : sans les savoirs que le sort a ecartes.
        set_tree_hidden(draws.hidden(state))
        self._draw_sphere(state, globe_yaw, globe_pitch, zoom, globe_roll)
        gcx, gcy, focal, dist = view_params(zoom, w, h, HUD_HEIGHT)
        # La vue de cette image (le lieu promis d'une carte se marque au
        # survol de son option : render_panels.draw_event_modal).
        self.globe_view = (globe_yaw, globe_pitch, globe_roll, gcx, gcy, focal, dist)
        if self.map_mode == "commerce":
            self.draw_trade_routes(state, globe_yaw, globe_pitch, globe_roll, gcx, gcy, focal, dist)
        self.draw_sites(state, globe_yaw, globe_pitch, globe_roll, gcx, gcy, focal, dist)
        if self.map_mode == "commerce":
            self.draw_trade_marks(state, globe_yaw, globe_pitch, globe_roll, gcx, gcy, focal, dist)
        spots = band_screen_positions(
            state, globe_yaw, globe_pitch, globe_roll, gcx, gcy, focal, dist
        )
        # Ou sont les jetons cette image (la fiche de la bande s'en ecarte :
        # draw_band_card).
        self.pawn_spots = spots
        tags = []
        # Les signes de la marche : dessines en dernier, par-dessus les chemins.
        heads = []
        hunger, hostile = self._band_marks(state)
        hungry = []
        fires = []
        # Vos unites a l'ecran (le jeton, la couronne, le nombre) : la fiche
        # d'une case ne s'y pose pas (draw_hover, theme.place_near).
        self.keep_rects = []
        # LA CHOSE DE LA FICHE (2026-12-10, septieme tour : le repere du
        # conseil et le but de la marche tombaient sous elle) : le bout du
        # chemin de la bande choisie et sa duree, le repere du conseil et son
        # etiquette (draw_path, draw_advice_marks), des points de la ligne qui
        # y mene ; draw_band_card ne les cache pas (band_card_layout).
        self.card_things = []
        self.card_line = []
        # Le but de la marche et le repere du conseil de la bande choisie, a
        # cette image : leur milieu a l'ecran et leur texte (draw_under_tabs :
        # sous une dalle, un onglet a son bord).
        self.my_marks = []
        # "3 semaines" au bout du chemin de la bande choisie, tel qu'il est
        # dessine ((rect, texte), ou None : _route_label_place).
        self.route_label = None
        # LES ETIQUETTES DE LA CARTE NE SE CHEVAUCHENT PAS (2026-12-09,
        # sixieme tour, le testeur : « 1 s50aine », « 2 s49naines » : la duree
        # d'une marche posee sur le nombre de la bande voisine). Chaque image,
        # les jetons d'abord, puis les etiquettes par ordre d'importance (les
        # nombres de vos bandes, ceux des autres, la duree du chemin, les noms
        # des peuples) : chacune prend la premiere de ses places qui ne touche
        # ni un jeton ni une etiquette deja posee (label_spot).
        self.label_board = []
        # Les etiquettes posees cette image ((texte, rect) : les tests).
        self.map_labels = []
        pawns = []
        # Vers ou marche chaque unite (la pointe et le chemin partent de ce
        # cote du jeton : son nombre se pose de l'autre).
        marching = {}
        for band_id, (bx, by, radius) in spots.items():
            band = state.bands[band_id]
            if bx < -40 or by < -40 or bx > w + 40 or by > h + 40:
                continue
            colr = self._people_color(state, band.tribe_id)
            ix, iy = int(bx), int(by)
            if band.tribe_id == state.viewer or band.id == selected_id:
                pad = radius + 8
                self.keep_rects.append((ix - pad, iy - pad - 8, 2 * pad + 28, 2 * pad + 8))
            pawns.append((band.id, (ix - radius - 2, iy - radius - 2 - (9 if chiefs.is_chief_band(state, band) else 0), 2 * radius + 4, 2 * radius + 4 + (9 if chiefs.is_chief_band(state, band) else 0))))
            if band.village:
                # Une bande installee se dessine en maisons : c'est un village.
                site = state.sites.get(band.village)
                if site is not None:
                    self.draw_village_icon(site, ix, iy, colr, max(6, radius + 2))
            elif band.kind == "armee":
                # Une troupe : un bouclier a la couleur du peuple, deux lances.
                _draw_troop(self.screen, ix, iy, colr, max(6, radius))
            else:
                _draw_token(self.screen, ix, iy, colr, radius)
            if band.tribe_id in hostile:
                # Un lisere rouge : un peuple en guerre avec vous (les neutres n'en ont pas).
                _draw_hostile(self.screen, ix, iy, radius + (4 if band.village else 3), band.village)
            if band.id in hunger:
                hungry.append((ix, iy, radius + (2 if band.village else 0), hunger[band.id]))
            if band.village and band.id in self._burning:
                fires.append((ix, iy, radius + 2))
            if band.tribe_id == state.viewer and not chiefs.is_chief_band(state, band):
                # Clan qui se detache : anneau orange (indocile), rouge (pret a partir).
                if band.loyalty < chiefs.LEAVE:
                    _ring(self.screen, (230, 70, 60), ix, iy, radius + 5, band.village)
                elif band.loyalty < chiefs.OBEY:
                    _ring(self.screen, (235, 160, 60), ix, iy, radius + 5, band.village)
            # Le signe de la marche de la semaine montree (shown_heading).
            heading = shown_heading(state, band)
            if heading is not None:
                # Le signe de la marche : une petite pointe au bord du jeton, vers ou va l'unite.
                to = hex_to_globe_screen(heading[0], state.world, globe_yaw, globe_pitch, globe_roll, gcx, gcy, focal, dist)
                if to is not None:
                    base = hex_to_globe_screen(heading[2], state.world, globe_yaw, globe_pitch, globe_roll, gcx, gcy, focal, dist)
                    if base is not None:
                        tone = {"repli": C.mauvais, "retour": C.lin}.get(heading[1], C.os)
                        heads.append((ix, iy, radius + (3 if band.kind == "armee" else 0), to[0] - base[0], to[1] - base[1], tone))
                        marching[band.id] = (to[0] - base[0], to[1] - base[1])
            if chiefs.is_chief_band(state, band):
                _draw_crown(self.screen, ix, iy - radius - (8 if band.village else 5))
            if selected_id == band.id:
                if radius <= 6:
                    # De loin, un jeton de quelques pixels se perd sur la
                    # planete : la bande choisie porte un cercle qui respire.
                    _draw_beacon(self.screen, ix, iy, radius)
                _ring(self.screen, (255, 255, 255), ix, iy, radius + (5 if band.village else 3), band.village)
            if dist <= LABEL_DIST:
                # Le nombre d'entre deux semaines, comme la fiche et la barre
                # (shown_people ; 2026-12-08, tour 5 : 65 sur le jeton, 75
                # sur la fiche, au milieu d'une semaine de famine).
                tags.append((str(shown_count(state, band)), bx, by, radius, band.id, band.tribe_id == state.viewer or band.id == selected_id))
        self.label_board = [rect for _bid, rect in pawns]
        # Les jetons et leurs nombres, a cette image (les fenetres des dalles :
        # _my_things ; le chemin ne se dessine pas sur eux : draw_path).
        self.pawn_boxes = dict(pawns)
        self.tag_rects = {}
        tags = self._place_tags(tags, pawns, marching)
        self.draw_fight_marks(state, globe_yaw, globe_pitch, zoom, open_fight, globe_roll)
        render_situations.draw_on_map(self, state, globe_yaw, globe_pitch, zoom, globe_roll)
        render_battle.draw_on_map(self, state, globe_yaw, globe_pitch, zoom, globe_roll)
        self.advice_edge = None
        self.advice_edge_tip = None
        if selected_id is not None and selected_id in state.bands:
            self.draw_path(
                state,
                state.bands[selected_id],
                camera_x,
                camera_y,
                zoom,
                globe_yaw,
                globe_pitch,
                globe_roll,
            )
            self.draw_advice_marks(state, state.bands[selected_id], spots, zoom, globe_yaw, globe_pitch, globe_roll)
        # Les noms des peuples apres le chemin : ils evitent sa duree.
        self.draw_polity_labels(state, globe_yaw, globe_pitch, globe_roll, gcx, gcy, focal, dist)
        for tag, cx_, cy_ in tags:
            self._outlined_text(self.tiny, tag, (250, 246, 232), cx_, cy_)
        for head in heads:
            _draw_heading(self.screen, *head)
        for mark in hungry:
            _draw_hunger(self.screen, *mark)
        for mark in fires:
            _draw_fire(self.screen, *mark)
        self._draw_finder(state, selected_id, spots, globe_yaw, globe_pitch, globe_roll, gcx, gcy, focal, dist)
        self.draw_hud(state, selected_id)
        self._legend_state = state
        extra_y = HUD_HEIGHT + 8
        if human_dead(state, state.viewer):
            extra_y += 22
        if state.last_error:
            extra_y += 18
        ui = ui or {}
        self.draw_map_modes(state)
        self.draw_toasts(toasts or [], extra_y)
        # Le bas de la colonne de gauche (render_objectifs) : le bouton des
        # cartes, puis la fiche de la bande (a sa place, en bas a gauche) ou
        # la fiche epinglee d'un lieu la remontent.
        self.left_floor = self.screen.get_height() - MAP_BUTTON_H - 22
        self.draw_band_card(state, selected_id)
        self.draw_inspect(hover_info, pin_info)
        # Avant l'attaque : la fiche du rapport de force, par-dessus tout ce
        # qui est pose sur la carte (draw_hover, la souris est sur la carte).
        self._attack_preview = ui.get("attack_preview") if ui is not None else None
        # La colonne de gauche (2026-11-19) : le chemin du premier village EN
        # HAUT (2026-12-08 : sous les alertes, il sautait a chaque alerte qui
        # venait ou partait), puis les alertes, les cartes d'evenement ; sous
        # les panneaux ouverts.
        self.column_top = extra_y
        # Elle ne bouge pas sous la souris (draw_column, 2026-12-08).
        render_objectifs.draw_column(self, state, ui)
        # Vos choses sous la fiche, une nouvelle, la colonne : un onglet au bord.
        self.draw_under_tabs(state, selected_id)
        render_objectifs.draw_alert_tip(self)
        if open_fight is None:
            # La dalle de bataille d'abord : les fiches du bandeau passent dessus.
            render_battle.draw(self, state)
            render_situations.draw_banner(self, state)
        else:
            self.situation_hits, self.battle_hits = {}, {}
        # Le rapport de bataille ouvert passe par-dessus les cartes et le bandeau.
        self.draw_fight_panel(open_fight, state)
        fenetres.draw_grips(self)
        self.draw_side(state, side_panel, log_filter, log_newest, tech_pick, ui)
        fenetres.draw_grips(self)
        # Le grand ecran ouvert : village, commerce ou tresor (screens.py).
        screens.draw(self, state, ui)
        fenetres.draw_grips(self)
        # Le tutoriel : le bouton Tuto (a cote du bouton Carte), puis sa fiche.
        render_tutoriel.draw(self, state, ui)
        fenetres.draw_grips(self)
        self.draw_hover()
        self.draw_card_tip()
        if ui.get("found") is not None:
            render_village.draw_found(self, state, ui)
            fenetres.draw_grips(self)
        else:
            self.found_hits = {}
        if ui.get("situation_open") is not None:
            render_situations.draw_window(self, state, ui)
            fenetres.draw_grips(self)
        else:
            self.situation_window = {}
            self.situation_open_uid = None
        if ui.get("event_open") is not None:
            render_panels.draw_event_modal(self, state, ui)
            fenetres.draw_grips(self)
        # Une fenetre qui n'a pas ete dessinee est fermee : rouverte, elle
        # reviendra a sa place de depart (fenetres.forget).
        fenetres.forget(self)
        # La liste des modes de carte, ouverte : par-dessus la carte et ses fiches.
        self.draw_map_menu()
        # Une fenetre par-dessus (une carte a decider, la fondation, une
        # crise) voile la barre et la carte : leurs bulles (les comptes,
        # l'age, la pause, le repere) ne passent pas dessus (2026-12-08,
        # quatrieme tour : la bulle de "Pause : une décision" restait sur la
        # carte que son clic venait d'ouvrir).
        veiled = ui.get("event_open") is not None or ui.get("found") is not None or ui.get("situation_open") is not None
        engine = getattr(self, "engine_rows", None)
        self.engine_box = None
        # F3 SE TAIT SOUS UNE FENETRE QUI ARRETE LE TEMPS (2026-12-11, tour 8
        # bis, les deux testeurs : F3 sur le titre de la decision choisie ; le
        # but d'un choix de carte coince sous elle) : le temps y est arrete,
        # elle n'a rien a dire. Le menu (Echap) aussi.
        big = menu_open or any((getattr(self, s.hits, None) or {}).get("box") for s in screens.SCREENS)
        if engine and not veiled and not big:
            # F3, sous les bulles de la barre (le bouton 5 : la sienne passait dessous).
            self.draw_engine(engine)
        if self.finder_tip is not None and not veiled:
            theme.tooltip(self.screen, self.finder_tip[0], self.finder_tip[1][0] + 30, self.finder_tip[1][1], 300, avoid=self.finder_tip[1])
        edge_tip = getattr(self, "advice_edge_tip", None) or getattr(self, "under_tab_tip", None)
        if edge_tip is not None and not veiled:
            theme.tooltip(self.screen, edge_tip[0], edge_tip[1][0] + 30, edge_tip[1][1], 320, avoid=edge_tip[1])
        if veiled:
            self.account_tip = self.journal_tip = None
        else:
            draw_age_tip(self, state)
        if menu_open:
            self.draw_menu()

    def covered(self, mx: int, my: int) -> bool:
        """L'interface est-elle sous la souris (2026-11-27, la revue : des
        clics traversaient la barre, la fiche de l'unite, la colonne de
        gauche, les nouvelles, les legendes et donnaient un ordre sur la
        carte) ? Tout ce qui est dessine par-dessus la carte : la barre du
        haut, les cartes et fiches, les nouvelles, les legendes, le bouton
        des cartes, la fiche du tutoriel. Les panneaux et grands ecrans ont
        leur propre test (side_hit, screens.under_mouse)."""
        if my < HUD_HEIGHT:
            return True

        def inside(rect) -> bool:
            return bool(rect) and rect[2] > 0 and rect[0] <= mx <= rect[0] + rect[2] and rect[1] <= my <= rect[1] + rect[3]

        return any(inside(r) for r in self.cover_rects())

    def cover_rects(self) -> list:
        """Les rectangles de l'interface posee sur la carte (covered) : la
        barre du haut mise a part, tout ce qui est dessine par-dessus la
        carte. La fiche d'une case les evite (draw_hover)."""
        rects = list(getattr(self, "cover", ()))
        rects.append((getattr(self, "band_hits", None) or {}).get("box"))
        rects.extend(rect for rect, _act in getattr(self, "alert_hits", ()) or ())
        rects.append(getattr(self, "goal_box", None))
        rects.extend(rect for key, rect in (getattr(self, "event_hits", None) or {}).items() if isinstance(key, int))
        rects.extend((getattr(self, "situation_hits", None) or {}).values())
        rects.append((getattr(self, "fight_hits", None) or {}).get("box"))
        rects.append((getattr(self, "battle_hits", None) or {}).get("box"))
        rects.append((getattr(self, "tuto_hits", None) or {}).get("box"))
        rects.append((getattr(self, "advice_edge", None) or (None,))[0])
        # La fiche du moteur (F3), en bas au milieu (draw_engine) : elle se lit.
        rects.append(getattr(self, "engine_box", None))
        modes = getattr(self, "mode_hits", None) or {}
        rects.append(modes.get("button"))
        rects.extend((modes.get("items") or {}).values())
        return [r for r in rects if r and len(r) == 4 and r[2] > 0]

    def finder_band(self, state, selected_id):
        """La bande que le repere montre : la bande choisie (du joueur), sinon
        celle du chef, sinon la premiere."""
        band = state.bands.get(selected_id) if selected_id is not None else None
        if band is not None and band.tribe_id == state.viewer and band.population > 0:
            return band
        mine = sorted((b for b in state.bands.values() if b.tribe_id == state.viewer and b.population > 0), key=lambda b: b.id)
        return next((b for b in mine if chiefs.is_chief_band(state, b)), mine[0] if mine else None)

    def _draw_finder(self, state, selected_id, spots, yaw, pitch, roll, gcx, gcy, focal, dist) -> None:
        """LE REPERE DE LA BANDE (2026-12-08, deuxieme tour : de tout loin, la
        bande passee derriere la planete, plus rien ne disait ou elle etait ;
        Tab la retrouvait sans que rien le dise). Quand la bande a retrouver
        (finder_band) n'est pas VUE (derriere la planete, au bord, hors de
        l'ecran, ou sous la fiche de la bande, la colonne, un panneau), un
        jeton a sa couleur se pose : au bord du disque (FINDER_OUT pixels
        dehors) ou de l'ecran, dans sa direction ; a cote de ce qui la cache,
        s'il y a la place. Une pointe montre ou elle est ; a l'oppose, la
        touche Tab (dessinee comme une touche du clavier) et "votre bande"
        (2026-12-08, cinquieme tour, le testeur : "Tab" seul se lisait comme le
        nom de la bande : finder_label). Il evite ce qui couvre la carte (finder_covers) en glissant le long du
        bord. Un clic (ou Tab) y va : partie_carte.find_band.
        self.finder : (son rectangle, la bande) ou None."""
        covers = self.finder_covers()
        self.finder, self.finder_tip = None, None
        band = self.finder_band(state, selected_id)
        if band is None:
            return
        self.finder_word = finder_word(state, band)
        w, h = self.screen.get_size()
        spot = spots.get(band.id)
        under = None
        if spot is not None and 0 <= spot[0] <= w and HUD_HEIGHT <= spot[1] <= h:
            # SOUS SA PROPRE FICHE AUSSI (2026-12-12, tour 8 quater : la fiche
            # n'a plus de fenetre percee ; la bande choisie n'y est que si
            # elle y a marche, la camera ne bougeant jamais seule) : son
            # repere, a cote de la fiche, la pointe vers elle.
            under = next((c for c in covers if _contains(c, spot[0], spot[1])), None)
            if under is None:
                return
            if any(_contains(c, spot[0], spot[1]) for c in self.panel_rects()):
                # Sous l'arbre, un ecran : on regarde le panneau, pas la carte.
                return
        place = glisse.spot(state, band)[0]
        x, y, z = rotate_xyz(*offset_to_xyz(place[0], place[1], state.world.width, state.world.height), yaw, pitch, roll)
        m = FINDER_MARGIN
        box = (m, HUD_HEIGHT + m, w - m, h - m)
        # Il evite aussi les jetons de vos bandes et la duree du chemin
        # (keep_rects, deja poses), sans les compter comme une cachette.
        avoid = covers + list(getattr(self, "keep_rects", ()) or ())

        half = max(16, self.finder_label_width() // 2 + 2)

        def shape(px, py, uy):
            # La pointe vers le bas : "Tab : votre bande" au-dessus ; sinon dessous.
            ix, iy = int(px), int(py)
            return (ix - half, iy - 40, 2 * half, 63) if uy > 0.5 else (ix - half, iy - 16, 2 * half, 46)

        def free(px, py, uy) -> bool:
            r = shape(px, py, uy)
            return not any(r[0] < c[0] + c[2] and c[0] < r[0] + r[2] and r[1] < c[1] + c[3] and c[1] < r[1] + r[3] for c in avoid)

        found = None
        if under is not None:
            # SOUS UNE DALLE (sa fiche, la colonne, une nouvelle), LE REPERE
            # EST CONTRE ELLE, PRES DE LA BANDE, ET SA POINTE LA MONTRE
            # (2026-12-13, la non-regression de la 0.36.0, partie_an6 : apres
            # « Arrêter », le repere de la bande cachee sous sa fiche sautait
            # au coin haut gauche de l'ecran, sa pointe vers le haut-gauche, a
            # 450 pixels d'elle). Il n'essayait que quatre places, une par
            # bord en face d'elle (celles de cote toujours sur la fiche : le
            # repere est plus large que l'ecart) ; l'arret posait le repere du
            # conseil et son « 2 sem. » sur la place du bas, l'onglet de
            # l'autre moitie tenait celle du haut : aucune, et il prenait la
            # place d'une bande HORS DE L'ECRAN (plus bas : au bord, dans sa
            # direction vue du milieu de la planete). Maintenant : chaque
            # bord, en glissant le long de lui (FINDER_SLIDE), la place libre
            # la plus proche de la bande, la pointe sur elle ; sinon une place
            # sur un jeton ou une etiquette de la carte (pas sur une dalle) ;
            # sinon rien. Jamais la place d'une bande hors de l'ecran.
            sx, sy = spot[0], spot[1]
            # Son etiquette (« Tab votre bande ») entiere dans l'ecran (joue,
            # 1920 x 1080 : la bande sous le coin gauche de la fiche, « Tab »
            # coupe au bord).
            half = self.finder_label_width() / 2 + 6
            found = self._finder_beside(under, (sx, sy), box, half, shape, (avoid, covers))
            if found is None:
                # Nulle part a cote (un grand panneau ouvert) : rien.
                return
        if found is None:
            base = math.atan2(-y, x) if math.hypot(x, y) > 1e-6 else math.pi / 2
            rim = focal * limb_radius(dist) + FINDER_OUT

            def at(angle):
                ux, uy = math.cos(angle), math.sin(angle)
                t = rim
                for d, lo, hi, c in ((ux, box[0], box[2], gcx), (uy, box[1], box[3], gcy)):
                    if d > 1e-9:
                        t = min(t, (hi - c) / d)
                    elif d < -1e-9:
                        t = min(t, (lo - c) / d)
                return gcx + ux * t, gcy + uy * t, ux, uy

            found = at(base)
            for k in range(1, 16):
                if free(found[0], found[1], found[3]):
                    break
                for sign in (1, -1):
                    cand = at(base + sign * k * math.radians(6))
                    if free(cand[0], cand[1], cand[3]):
                        found = cand
                        break
                else:
                    continue
                break
        px, py, ux, uy = found
        if under is None and not free(px, py, uy):
            # Nulle part ou le poser (un grand panneau ouvert) : rien.
            return
        ix, iy = int(px), int(py)
        colr = self._people_color(state, band.tribe_id)
        pygame.draw.circle(self.screen, C.nuit, (ix, iy), 13)
        _draw_token(self.screen, ix, iy, colr, 7)
        _ring(self.screen, (255, 255, 255), ix, iy, 10, False)
        # La pointe : vers ou est la bande.
        tip = (px + ux * 21, py + uy * 21)
        side = (-uy * 6, ux * 6)
        pygame.draw.polygon(self.screen, C.os, [tip, (px + ux * 13 + side[0], py + uy * 13 + side[1]), (px + ux * 13 - side[0], py + uy * 13 - side[1])])
        if chiefs.is_chief_band(state, band):
            _draw_crown(self.screen, ix, iy - 15)
        self.finder_label(px, py - 31 if uy > 0.5 else py + 21)
        rect = shape(px, py, uy)
        self.finder = (rect, band.id)
        self.cover.append(rect)
        mx, my = fenetres.pointer()
        if _contains(rect, mx, my):
            seen = project_xyz(x, y, z, gcx, gcy, focal, dist)
            if under is not None:
                where = "sous " + ("sa fiche" if under == (getattr(self, "band_hits", None) or {}).get("box") else "un panneau")
            elif seen is None:
                where = "derrière la planète"
            elif 0 <= seen[0] <= w and HUD_HEIGHT <= seen[1] <= h:
                where = "au bord de la planète"
            else:
                where = "hors de l'écran"
            who = band_who_fr(state, band)
            # Pas encore choisie, un clic la choisit sans bouger la camera
            # (partie_carte.finder_click, 2026-12-11, tour 8).
            how = "Clic ou Tab : y aller." if band.id == selected_id else "Clic : la choisir · Tab : y aller."
            self.finder_tip = ([(f"{who} est {where}", C.os, "petit_gras"), (how, C.lin, "mini")], rect)

    @staticmethod
    def _finder_beside(under, spot, box, half, shape, passes):
        """La place du repere d'une bande cachee sous une dalle `under` (son
        milieu a l'ecran : spot) : (x, y, ux, uy), la pointe (ux, uy) sur la
        bande, ou None. Les places : contre chaque bord de la dalle (au-dessus
        l'etiquette en haut, la pointe vers le bas ; dessous ; a gauche et a
        droite a la largeur du repere), glissees le long du bord de
        FINDER_SLIDE pixels au plus de chaque cote ; dans `box` (l'etiquette
        entiere a l'ecran). La plus proche de la bande qui ne touche rien de
        `passes[0]`, sinon de `passes[1]`, etc. (shape : le rectangle du
        repere)."""
        sx, sy = spot
        ux0, uy0, uw, uh = under
        lines = ((None, uy0 - 26), (None, uy0 + uh + 18), (ux0 - half - 4, None), (ux0 + uw + half + 4, None))
        steps = int(FINDER_SLIDE // FINDER_SLIDE_STEP)
        cands = []
        for fx, fy in lines:
            for k in range(-steps, steps + 1):
                px = fx if fx is not None else sx + k * FINDER_SLIDE_STEP
                py = fy if fy is not None else sy + k * FINDER_SLIDE_STEP
                if box[0] + half <= px <= box[2] - half and box[1] <= py <= box[3]:
                    cands.append((math.hypot(px - sx, py - sy), px, py))
        cands.sort()
        for avoid in passes:
            for d, px, py in cands:
                ux, uy = ((sx - px) / d, (sy - py) / d) if d > 1e-6 else (0.0, -1.0)
                r = shape(px, py, uy)
                if not any(r[0] < c[0] + c[2] and c[0] < r[0] + r[2] and r[1] < c[1] + c[3] and c[1] < r[1] + r[3] for c in avoid):
                    return px, py, ux, uy
        return None

    def finder_label_width(self) -> int:
        f = theme.font("mini_gras")
        return f.size(FINDER_KEY)[0] + 8 + 4 + f.size(getattr(self, "finder_word", FINDER_LABEL))[0]

    def finder_label(self, cx: float, cy: float) -> None:
        """Sous (ou sur) le repere : la touche Tab, dans un cadre de touche de
        clavier, puis "votre bande" (2026-12-08, cinquieme tour : "Tab" seul
        se lisait comme le nom de la bande) ; « votre clan », « votre troupe »
        pour un clan, une troupe (finder_word ; 2026-12-11, huitieme tour, le
        testeur B : « votre bande » pour le clan de Maeeta, quand ailleurs ce
        mot dit la bande du chef)."""
        f = theme.font("mini_gras")
        word = getattr(self, "finder_word", FINDER_LABEL)
        key_w = f.size(FINDER_KEY)[0] + 8
        h = f.get_height() + 2
        x = int(cx - self.finder_label_width() / 2)
        y = int(cy - h / 2)
        pygame.draw.rect(self.screen, C.nuit, (x, y, key_w, h), border_radius=3)
        pygame.draw.rect(self.screen, C.os, (x, y, key_w, h), 1, border_radius=3)
        self.screen.blit(f.render(FINDER_KEY, True, C.os), (x + 4, y + 1))
        text_w = f.size(word)[0]
        self._outlined_text(f, word, C.os, x + key_w + 4 + text_w / 2, cy)

    def column_box(self):
        """La colonne de gauche entiere (le chemin du premier village, les
        alertes, les cartes en attente) : un rectangle, ou None."""
        rects = [getattr(self, "goal_box", None)]
        rects.extend(rect for rect, _act in (getattr(self, "alert_hits", None) or ()))
        rects.extend(rect for key, rect in (getattr(self, "event_hits", None) or {}).items() if isinstance(key, int))
        rects = [r for r in rects if r and len(r) == 4 and r[2] > 0]
        if not rects:
            return None
        x0, y0 = min(r[0] for r in rects), min(r[1] for r in rects)
        x1, y1 = max(r[0] + r[2] for r in rects), max(r[1] + r[3] for r in rects)
        return (x0, y0, x1 - x0, y1 - y0)

    def under_slabs(self) -> list:
        """Les dalles posees sur la carte sous lesquelles une chose a vous a
        un onglet (draw_under_tabs) : [(rectangle, son nom)] ; la fiche de la
        bande, les nouvelles, la colonne de gauche, la fiche du tutoriel, F3."""
        out = []
        card = (getattr(self, "band_hits", None) or {}).get("box")
        if card and card[2] > 0:
            out.append((tuple(card), "la fiche"))
        for seen, _t, _l in getattr(self, "toast_rects", None) or ():
            out.append((tuple(seen), "une nouvelle"))
        column = [rect for rect, _a in (getattr(self, "alert_hits", None) or ())]
        column.append(getattr(self, "goal_box", None))
        column.extend(rect for key, rect in (getattr(self, "event_hits", None) or {}).items() if isinstance(key, int))
        out += [(tuple(c), "la colonne de gauche") for c in column if c and len(c) == 4 and c[2] > 0]
        tuto = (getattr(self, "tuto_hits", None) or {}).get("box")
        if tuto and tuto[2] > 0:
            out.append((tuple(tuto), "la fiche du tutoriel"))
        # Les fenetres ouvertes aussi (Tribu, le Journal, Peuples... ; le
        # testeur B : Tribu ouverte couvrait la bande du chef, rien ne le
        # disait) : leur onglet a leur bord, s'il y a la place (l'arbre, qui
        # couvre tout, n'en a pas).
        out += [(tuple(p), "la fenêtre") for p in self.panel_rects()]
        return out

    def draw_under_tabs(self, state, selected_id) -> None:
        """VOS CHOSES SOUS UNE DALLE ONT UN ONGLET A SON BORD (2026-12-12, tour 8
        quater ; layout.under_tabs ; les deux testeurs : les fenetres percees
        dans la fiche cachaient son texte et la moitie du bouton « Arrêter Q »).
        Vos bandes (sauf la bande choisie : son repere, _draw_finder), le bout
        de la marche et le repere du conseil dont le milieu est sous la fiche
        de la bande, une nouvelle ou la colonne de gauche : un onglet hors de
        la dalle, a son bord le plus proche, sa pointe vers eux ; il dit ce
        qu'il montre (le jeton et son nombre ; « Voir l'arrivée · 3 sem. » ;
        « Voir le repère · ½ · 4 sem. »). Un clic : la camera (et la bande
        choisie), jamais un ordre (partie_carte.MapInput._on_click).
        self.under_tabs : [(rectangle, genre, quoi)]."""
        self.under_tabs = []
        self.under_tab_tip = None
        spots = getattr(self, "pawn_spots", None) or {}
        slabs = self.under_slabs()
        if not slabs:
            return
        w, h = self.screen.get_size()
        panels = [tuple(p) for p in self.panel_rects()]
        font = theme.font("mini_gras")
        th = font.get_height() + 8
        things = []
        for bid in sorted(spots):
            band = state.bands.get(bid)
            if band is None or band.tribe_id != state.viewer or band.population <= 0 or bid == selected_id:
                continue
            x, y, _r = spots[bid]
            label = str(shown_count(state, band))
            things.append((("band", bid), (x, y), (34 + font.size(label)[0], th)))
        for k, mark in enumerate(getattr(self, "my_marks", None) or ()):
            head = "Voir l'arrivée · " if mark["kind"] == "goal" else "Voir le repère · "
            things.append(((mark["kind"], k), mark["at"], (font.size(head + mark["text"])[0] + 30, th)))
        if not things:
            return
        rail = fenetres.right_edge(self)
        area = (6, HUD_HEIGHT + 6, (rail if rail is not None else w) - 6, h - 6)
        avoid = panels + [tuple(r) for r in (getattr(self, "keep_rects", None) or ())]
        for extra in (getattr(self, "finder", None), getattr(self, "advice_edge", None)):
            if extra:
                avoid.append(tuple(extra[0]))
        modes = getattr(self, "mode_hits", None) or {}
        avoid += [r for r in [modes.get("button"), getattr(self, "pin_rect", None), getattr(self, "engine_box", None)] if r]
        placed = under_tabs([sl for sl, _n in slabs], things, area, avoid)
        names = {sl: name for sl, name in slabs}
        mx, my = fenetres.pointer()
        marks = getattr(self, "my_marks", None) or ()
        for (kind, what), rect, side, slab in placed:
            x, y, tw, th_ = rect
            where = names.get(tuple(slab), "la fiche")
            point = None
            if kind == "band":
                band = state.bands[what]
                colr = self._people_color(state, band.tribe_id)
                theme.panel(self.screen, rect, "infobulle")
                pygame.draw.rect(self.screen, colr, rect, 2, border_radius=6)
                _draw_token(self.screen, x + 15, y + th_ // 2, colr, 6)
                if chiefs.is_chief_band(state, band):
                    _draw_crown(self.screen, x + 15, y + th_ // 2 - 9)
                label = str(shown_count(state, band))
                self.screen.blit(font.render(label, True, C.os), (x + 26, y + (th_ - font.get_height()) // 2))
                point = spots[what][:2]
                edge = colr
                rows = [(f"{band_who_fr(state, band)} est sous {where}.", C.os, "petit_gras"),
                        ("Clic : la choisir ; la caméra la montre.", C.lin, "mini")]
                payload = what
            else:
                mark = marks[what]
                goal = mark["kind"] == "goal"
                edge = C.braise if goal else C.savoir
                head = "Voir l'arrivée · " if goal else "Voir le repère · "
                theme.panel(self.screen, rect, "infobulle")
                pygame.draw.rect(self.screen, edge, rect, 2, border_radius=6)
                if goal:
                    pygame.draw.circle(self.screen, C.braise, (x + 14, y + th_ // 2), 5, 2)
                else:
                    self.screen.blit(theme.icon("zones", 14, C.savoir), (x + 7, y + (th_ - 14) // 2))
                self.screen.blit(font.render(head + mark["text"], True, C.os), (x + 24, y + (th_ - font.get_height()) // 2))
                point = mark["at"]
                what_fr = "Le bout de la marche" if goal else "Le repère du conseil"
                how = "Clic : la caméra y va." if goal else "Clic : la caméra y va ; un clic sur le repère y mène la bande."
                rows = [(f"{what_fr} est sous {where}.", C.os, "petit_gras"), (how, C.lin, "mini")]
                payload = mark
            # La pointe, de l'onglet vers la chose (sous la dalle).
            gap = UNDER_TAB_GAP - 2
            if side in ("haut", "bas"):
                cx = max(x + 8, min(x + tw - 8, int(point[0])))
                base_y = y + th_ if side == "haut" else y
                tip_y = base_y + gap if side == "haut" else base_y - gap
                head_ = [(cx, tip_y), (cx - 6, base_y), (cx + 6, base_y)]
                grown = (x, min(y, tip_y), tw, th_ + gap)
            else:
                cy = max(y + 6, min(y + th_ - 6, int(point[1])))
                base_x = x + tw if side == "gauche" else x
                tip_x = base_x + gap if side == "gauche" else base_x - gap
                head_ = [(tip_x, cy), (base_x, cy - 6), (base_x, cy + 6)]
                grown = (min(x, tip_x), y, tw + gap, th_)
            pygame.draw.polygon(self.screen, edge, head_)
            pygame.draw.polygon(self.screen, C.nuit, head_, 1)
            self.under_tabs.append((grown, kind, payload))
            self.cover.append(grown)
            if _contains(grown, mx, my):
                self.under_tab_tip = (rows, grown)

    def frame_slabs(self) -> list:
        """LES DALLES DE L'IMAGE (theme.set_slabs ; 2026-12-12, tour 8 ter) :
        ce qui se lit sur la carte (finder_covers : la fiche de la bande, la
        colonne, les nouvelles, les panneaux, les onglets), la fiche du moteur
        (F3), vos bandes et leurs nombres (keep_rects) ; sans ce qu'un
        panneau ouvert cache (on ne le voit pas)."""
        panels = [tuple(int(v) for v in r) for r in self.panel_rects()]
        out = []
        for r in self.finder_covers() + list(getattr(self, "keep_rects", ()) or ()):
            if not r or len(r) != 4 or r[2] <= 0:
                continue
            r = tuple(int(v) for v in r)
            if r not in panels and any(p[0] <= r[0] and p[1] <= r[1] and r[0] + r[2] <= p[0] + p[2] and r[1] + r[3] <= p[1] + p[3] for p in panels):
                continue
            out.append(r)
        return out

    def finder_covers(self) -> list:
        """Ce que le repere de la bande evite (et ce sous quoi la bande n'est
        pas vue) : l'interface posee sur la carte (cover_rects : la fiche de la
        bande, la colonne de gauche...), les panneaux et les ecrans ouverts, et
        les onglets de droite, les legendes et nouvelles de l'image d'avant
        (elles se dessinent apres la carte), sans le repere lui-meme."""
        mine = self.finder[0] if getattr(self, "finder", None) else None
        side = getattr(self, "side_hits", None) or {}
        tabs = list((side.get("tabs") or {}).values()) + [r for r in (side.get("tab_savoirs"), side.get("tab_journal")) if r]
        before = list(getattr(self, "_cover_before", ()))
        return [r for r in self.cover_rects() + self.panel_rects() + tabs + before if r and len(r) == 4 and r != mine]

    def draw_band_card(self, state: GameState, selected_id: int | None) -> None:
        """La fiche de l'unite choisie (2026-11-19, la maquette "a jauges") :
        le nom, le lieu et la saison ; des JAUGES pour ce qui fait vivre ou
        mourir (les vivres, la collecte, l'attachement d'un clan), rouges
        quand ca menace, chacune avec sa bulle au survol ; les gens et ce
        qu'ils font ; LA PLACE FIXE (SLOT_ROWS lignes, band_slot : l'ordre
        bloque, sinon la prevision des vivres), toujours la, pour que la
        fiche ne grandisse pas quand la faim arrive (2026-12-04) ; les
        ordres (l'eteint s'efface, le village possible s'allume)."""
        self.card_tip = None
        band = state.bands.get(selected_id) if selected_id is not None else None
        if band is None or band.tribe_id != state.viewer or band.village:
            # Un village se gere dans son ecran (render_village.py).
            self.band_hits = {}
            # Rouverte : une fiche neuve.
            self._card_seen = None
            return
        info, lines, gauges, (slot_text, slot_col, slot_tip), chips = card_view(state, band)
        w, h = self.screen.get_size()
        # Tout se lit (2026-12-02, le testeur : « (1/8 ban… », « Bougez,
        # scindez, ou n… ») : le lieu passe sous le titre s'ils ne tiennent
        # pas ensemble ; une ligne trop longue passe a la ligne au lieu
        # d'etre coupee ; la place fixe coupee se lit dans sa bulle.
        bw = band_card_layout(w, h, 1)["box"][2] or 520
        place = lines[2]
        head_two = theme.font("h3").size(lines[0])[0] + 12 + theme.font("mini").size(place)[0] > bw - 48
        small = theme.font("petit")
        key = ("fiche de bande", tuple(lines[3:]), bw, small)
        rest = self._wrap_memo.get(key)
        if rest is None:
            rest = [(i, row) for i, line in enumerate(lines[3:], start=3) for row in theme.wrap(small, line, bw - 40)]
            self._memo(key, rest)
        key = ("place de la fiche", slot_text, bw, small)
        slot = self._wrap_memo.get(key)
        if slot is None:
            slot = theme.wrap(small, slot_text, bw - 40) if slot_text else []
            self._memo(key, slot)
        avoid = (self.side_hits or {}).get("box")
        if fenetres.is_moved(self, f"panel:{(self.side_hits or {}).get('panel')}"):
            # Le panneau deplace par le joueur (fenetres.py) : la fiche reste
            # a sa place (dessous s'il la couvre), elle ne saute pas ni ne
            # disparait pendant qu'il le promene (2026-12-09, joue).
            avoid = None
        # UNE PLACE, TOUJOURS LA MEME (2026-12-11, huitieme tour ; avant, six
        # places et des sauts : apres « Scinder », le second clic par reflexe
        # tombait sur la carte et envoyait la moitie du clan marcher six
        # semaines). En bas a gauche, au-dessus du bouton des cartes
        # (layout.band_card_layout) ; ses boutons ne bougent jamais.
        layout = band_card_layout(w, h, 1 + card_rest_rows(band, rest, h) + SLOT_ROWS, avoid, extra=GAUGE_H + CHIP_EXTRA + (16 if head_two else 0))
        if layout.get("hidden"):
            # Le panneau ouvert prend la place : la fiche revient quand il se ferme.
            self.band_hits = {}
            self._card_seen = None
            return
        self.band_hits = layout
        bx, by, bw, bh = layout["box"]
        # LA FICHE SE LIT EN ENTIER ET SES BOUTONS RESTENT DES BOUTONS
        # (2026-12-12, tour 8 quater ; les deux testeurs : les fenetres rondes
        # percees dans la fiche pour montrer vos bandes et le but dessous
        # cachaient « 2 anciens », « hiver ici », la puce « Arrêter ici [Q] » et
        # la moitie du bouton « Arrêter Q » : un clic sur sa moitie cachee
        # allait a la carte et n'arretait pas la marche). Plus de fenetre :
        # la fiche est pleine ; ce qui est a vous dessous a un ONGLET A SON
        # BORD (draw_under_tabs) ; la bande choisie, elle, n'y reste pas (la
        # camera la pose dans la place libre quand on la choisit :
        # partie.Play._chosen_band_free), et son repere (Tab) le dit si elle
        # y marche.
        self.card_fresh_update(band.id, layout["box"])
        # Ouverte sous la souris immobile : rien ne s'y allume ni ne s'y prend
        # avant qu'elle bouge (fenetres.drawn, hold_still).
        fenetres.drawn("card", layout["box"])
        self._band_card_body(state, band, layout, info, lines, gauges, slot_text, slot_col, slot_tip, chips, place, head_two, rest, slot, small)

    def card_fresh_update(self, band_id: int, box: tuple) -> None:
        """La fiche ouverte sous la souris, ou une autre bande dans la fiche
        deja ouverte (Scinder, Suivante) : ses boutons ont change de sens sous
        la souris ; self.card_fresh (l'instant, la boite) : un clic sur elle
        pendant partie_carte.FRESH_CARD ne donne pas d'ordre (le second clic
        d'un double clic par reflexe)."""
        now = getattr(self, "ui_now", None)
        if now is None:
            now = time.perf_counter()
        mouse = pygame.mouse.get_pos()
        near = _contains(_grow(box, CARD_HOLD), *mouse) and not getattr(self, "camera_busy", False)
        seen = getattr(self, "_card_seen", None)
        if seen is None or seen["band"] != band_id:
            self._card_seen = {"band": band_id}
            self.card_fresh = (now, tuple(box)) if near else None

    def _band_card_body(self, state, band, layout, info, lines, gauges, slot_text, slot_col, slot_tip, chips, place, head_two, rest, slot, small) -> None:
        """Le dessin de la fiche de la bande, a sa place (draw_band_card)."""
        bx, by, bw, bh = layout["box"]
        if bx < CARD_LEFT_MIN - 6:
            # La fiche, a gauche, sur la colonne (au-dessus du bouton des
            # cartes) : la colonne de gauche s'arrete au-dessus d'elle.
            self.left_floor = min(getattr(self, "left_floor", self.screen.get_height()), by - 8)
        theme.panel(self.screen, layout["box"], "peau")
        color = country_color(state, band.tribe_id)
        pygame.draw.polygon(self.screen, color, theme.chamfer((bx + 10, by + 14, 5, 26), 1))
        # Le titre, et le lieu a droite (le sol, la saison, l'hiver d'ici) ;
        # dessous s'ils ne tiennent pas sur une ligne.
        if head_two:
            theme.text(self.screen, lines[0], "h3", C.os, (bx + 24, by + 12), bw - 48)
            theme.text(self.screen, place, "mini", C.cendre, (bx + 24, by + 36), bw - 48)
            gy = by + 58
        else:
            pw = theme.font("mini").size(place)[0]
            theme.text(self.screen, lines[0], "h3", C.os, (bx + 24, by + 12), bw - 48 - pw - 12)
            theme.text(self.screen, place, "mini", C.cendre, (bx + bw - 18 - pw, by + 15), pw)
            gy = by + 42
        mx, my = fenetres.pointer()
        tips = []
        # Les jauges, et leur bulle au survol (la note en entier, le calcul).
        gap = 16
        gw = (bw - 48 - gap * (len(gauges) - 1)) // max(1, len(gauges))
        for i, g in enumerate(gauges):
            gx = bx + 24 + i * (gw + gap)
            theme.gauge(self.screen, (gx, gy, gw, 46), g["frac"], g["label"], g["value"], g["color"], g["note"], g.get("note_color"))
            if g.get("trend"):
                # LE SENS DU NOMBRE (bands.stock_sense, comme la bulle et
                # la barre) : une pointe qui monte (vert) ou descend (rouge),
                # devant la valeur.
                vw = theme.font("petit_gras").size(g["value"])[0]
                up = g["trend"] > 0
                theme._arrow(self.screen, gx + gw - vw - 11, gy + 4, up, g.get("trend_color") or (C.bon if up else C.mauvais))
            for m in g.get("marks", ()):
                if isinstance(m, tuple):
                    # Une marque a sa couleur (l'hiver : ce que la reserve doit
                    # tenir pour le passer), plus haute que la rainure.
                    frac, mcol = m
                    mx_ = gx + min(gw - 2, int(gw * frac))
                    pygame.draw.line(self.screen, mcol, (mx_, gy + 15), (mx_, gy + 31), 2)
                    continue
                mx_ = gx + int(gw * m)
                pygame.draw.line(self.screen, C.os, (mx_, gy + 17), (mx_, gy + 29), 1)
            if g.get("rows"):
                # QUATRE LIGNES AU PLUS (2026-12-09, apres le tour 6) : le nom
                # de la jauge (ecrit dessus) et la legende de son trait bleu,
                # seulement s'il reste de la place.
                rows = render_objectifs.food_tip_rows(g["rows"])
                if len(rows) < _objectifs.FOOD_ROWS:
                    rows = [(g["label"], C.os, "petit_gras")] + rows
                if any(isinstance(m, tuple) for m in g.get("marks", ())) and len(rows) < _objectifs.FOOD_ROWS:
                    rows.append(("Trait bleu : ce que l'hiver prendra à la réserve (rouge : plus que son maximum).", C.cendre, "mini"))
                tips.append(((gx - 4, gy - 4, gw + 8, GAUGE_H), rows))
            elif g.get("tip"):
                tips.append(((gx - 4, gy - 4, gw + 8, GAUGE_H), [(g["label"], C.os, "petit_gras"), (g["tip"], C.lin, "mini")]))
        yy = gy + GAUGE_H
        # Les lignes : le compte des bandes en gris, les gens et ce qu'ils
        # font en clair, le reste (le chef, le village, la troupe) en ocre.
        count_at = 3 if band_count_line(info) else -1
        plain_end = 3 + (count_at == 3) + int(info.get("extra_plain", 0))
        for i, line in rest:
            col = C.cendre if i == count_at else (C.lin if i < plain_end else C.ocre_jaune)
            theme.text(self.screen, line, "petit", col, (bx + 24, yy), bw - 40)
            yy += 18
        # La place gardee (CARD_REST_MIN) : la place fixe ne bouge pas non plus.
        yy += 18 * (card_rest_rows(band, rest, self.screen.get_height()) - len(rest))
        # La place fixe, toujours la (vide si rien ne menace) : une rangee de
        # pastilles (les vivres a voir : objectifs.food_chips), puis une ligne
        # courte ; le detail dans la bulle (2026-12-09, le joueur : "plus de
        # donnees, pas de paves").
        slot_h = 18 * SLOT_ROWS + 4 + CHIP_EXTRA
        top = yy
        self.band_hits["advice"] = None
        if chips:
            # Un pixel sous la ligne du dessus (2026-12-11, tour 8 bis, le
            # testeur A : « Ici : Campement ... » rognee par le bas, les
            # pastilles posees 3 pixels dans elle).
            rects = draw_chips(self.screen, chips, bx + 22, yy + 1, bw - 44)
            # LE CONSEIL QUI NOMME UN LIEU : un clic sur sa pastille, la
            # camera glisse jusqu'a son repere (render.draw_advice_marks ;
            # sous la fiche, on ne le voyait pas).
            mark = next((t["marks"][0]["hex"] for t in _situations.plan_of(state, band) if t["marks"]), None)
            food = _objectifs.band_food(state, band)
            for (_icon, _label, tone), rect in zip(chips, rects):
                if tone == "conseil" and rect is not None and food is not None and food.get("advice_rows"):
                    # LE CONSEIL EN ENTIER, a sa pastille (la bulle des vivres
                    # le dit en une ligne ; 2026-12-09, tour 6) : passe avant
                    # la bulle de la place fixe.
                    hint = [(ADVICE_HINT, C.cendre, "mini")] if mark is not None else []
                    tips.insert(0, (rect, render_objectifs.food_tip_rows(food["advice_rows"]) + hint))
                if tone == "conseil" and rect is not None and mark is not None:
                    self.band_hits["advice"] = (rect, mark)
                    if _contains(rect, mx, my):
                        pygame.draw.rect(self.screen, C.savoir, rect, 1, border_radius=3)
            yy += 18 + CHIP_EXTRA
            slot = slot[:1]
        for k, row in enumerate(slot[:SLOT_ROWS]):
            if k == len(slot[:SLOT_ROWS]) - 1 and len(slot) > SLOT_ROWS:
                row = row.rstrip(" .,;:") + " …"
            elif chips and len(theme.wrap(small, slot_text, bw - 40)) > 1:
                # UNE LIGNE QUI SE LIT ENTIERE (2026-12-11, tour 8 bis, le
                # testeur B : « ...dans environ 52 semaines, au printemps … ») :
                # sans ses dernieres precisions, plutot que coupee.
                row = theme.fit_clauses(small, slot_text, bw - 40)
            theme.text(self.screen, row, "petit", slot_col, (bx + 24, yy + 18 * k), bw - 40)
        yy = top
        if slot_tip:
            tips.append(((bx + 16, yy - 2, bw - 32, slot_h), slot_tip))
        self.band_hits["slot"] = (bx + 16, yy - 2, bw - 32, slot_h)
        self.band_hits["gauges"] = [rect for rect, _rows in tips if rect[1] < yy - 2]
        for rect, rows in tips:
            if _contains(rect, mx, my):
                self.card_tip = (rows, rect)
                break
        actions = orders.band_actions(state, band.id)
        labels = dict(BAND_BUTTONS)
        labels.update(orders.labels(state, band.id))
        hint = BAND_HINT
        hints = orders.hints(state, band.id)
        # Un geste vient d'etre fait sous la souris immobile (le bouton
        # clique, sa touche) : l'aide du bouton attend qu'elle bouge
        # (theme.hold_tips ; partie_carte.MapInput.band_action).
        quiet = theme.tips_held()
        for key, rect in layout["buttons"].items():
            on = not actions.get(key, "?")
            if quiet:
                pass
            elif _contains(rect, mx, my) and actions.get(key):
                hint = actions[key]
            elif _contains(rect, mx, my) and key in hints:
                hint = hints[key]
            hover = on and _contains(rect, mx, my)
            head, key_hint = split_hint(labels[key])
            # Le bouton "camp" d'une troupe ravage (ravage.py) : une torche.
            icon = "torche" if key == "camp" and band.kind == "armee" else BAND_ICONS.get(key)
            # Fonder le village, quand c'est possible : le but du debut, en avant.
            rank = "principal" if key == "village" and on and band.kind != "armee" else "second"
            armed = key == "camp" and getattr(self, "camp_armed", None) == band.id
            # LE MOMENT DE DEPOSER SE VOIT (objectifs.deposit_now ; 2026-12-11,
            # tour 8 bis) : le conseil dit Deposer et la reserve est pleine,
            # le bouton s'allume.
            ready = key == "deposit" and on and _objectifs.deposit_now(state, band)
            if ready and _contains(rect, mx, my):
                hint = "La réserve est pleine : Déposer garde le reste pour l'hiver (le conseil)."
            if armed:
                # LEVER LE CAMP SE CONFIRME (partie_carte.camp_lift) : le
                # premier appui l'arme, le second le leve.
                head = "Confirmer ?"
                if _contains(rect, mx, my):
                    hint = "Lever le camp : un second appui le lève (le campement disparaît)."
            theme.button(self.screen, rect, head, rank, on, hover, icon_key=icon, key_hint=key_hint, role="bouton_petit", active=armed or ready)
        # ARRETER LA MARCHE (2026-12-08, cinquieme tour : rien ne l'arretait ;
        # un clic sur la bande, ou Echap, la dechoisissait seulement, et une
        # marche de 4 semaines partie par erreur l'a menee en savane en plein
        # hiver). Pendant qu'elle marche, au bout de la ligne d'aide : un
        # bouton, sa touche (Q), sa bulle ; il part avec la marche, et la
        # ligne d'aide (du texte, pas un bouton) reprend sa place.
        halt_rect = None
        unit, fem = unit_word(state, band)
        halt_tip = halt_hint(unit, fem)
        if can_halt(state, band):
            label = HALT_LABEL
            head, key_hint = split_hint(label)
            hw = theme.font("petit_gras").size(head)[0] + 52
            halt_rect = (bx + bw - 16 - hw, by + bh - 10 - 22, hw, 24)
            layout["buttons"]["halt"] = halt_rect
            hover = _contains(halt_rect, mx, my)
            if hover:
                hint = halt_tip
            theme.button(self.screen, halt_rect, head, "second", True, hover, key_hint=key_hint, role="bouton_petit")
        advice = self.band_hits.get("advice")
        if advice is not None and _contains(advice[0], mx, my):
            hint = ADVICE_HINT
        warn = hint != BAND_HINT and hint not in hints.values() and hint != halt_tip and hint != ADVICE_HINT
        col = C.alerte if warn else C.cendre
        mini = theme.font("mini")
        room = bw - 32 - (halt_rect[2] + 8 if halt_rect else 0)
        if mini.size(hint)[0] <= room:
            theme.text(self.screen, hint, "mini", col, (bx + 16, by + bh - 10 - 18), room)
            return
        if halt_rect is not None and hint == BAND_HINT:
            theme.text(self.screen, halt_short_hint(unit), "mini", col, (bx + 16, by + bh - 10 - 18), room)
            return
        # L'aide d'un bouton trop longue pour sa ligne (« Ses murs sont trop
        # forts ? Postez la troupe... ») : entiere, dans une bulle posee sur
        # le haut de la fiche (la fiche ne change pas de taille au survol).
        def strip(width: int):
            key = ("aide de la fiche", hint, width, mini)
            rows = self._wrap_memo.get(key)
            if rows is None:
                rows = theme.wrap(mini, hint, width - 32)
                self._memo(key, rows)
            return rows, 12 + 18 * len(rows)

        # PAR-DESSUS LA COLONNE (2026-12-11, tour 8 bis, le testeur B : juste
        # apres Scinder, l'aide du bouton, posee au-dessus de la fiche, etait
        # sous « Le chemin du premier village », dessinee apres elle) : elle se
        # dessine avec les bulles de la fiche (draw_card_tip).
        # NI SUR LA COLONNE NI SUR VOS BANDES, S'IL Y A UNE PLACE (2026-12-12,
        # tour 8 ter, le testeur B : celle de Scinder cachait les lignes 3 et
        # 4 du chemin du premier village ; celle de Reunir, la bande choisie) :
        # au-dessus de la fiche ; sinon au-dessus d'elle, a droite de la
        # colonne ; sinon a droite de la fiche (theme.free_spot) ; la moins
        # couvrante sinon, vos bandes dessous vues par une fenetre
        # (draw_card_tip).
        spots = []
        rows, th = strip(bw)
        spots.append(((bx, max(HUD_HEIGHT + 4, by - th - 6), bw, th), rows))
        x0 = max(bx, CARD_LEFT_MIN)
        if x0 > bx and bx + bw - x0 >= 240:
            rows, th = strip(bx + bw - x0)
            spots.append(((x0, max(HUD_HEIGHT + 4, by - th - 6), bx + bw - x0, th), rows))
        rows, th = strip(380)
        spots.append(((bx + bw + 8, by + bh - th, 380, th), rows))
        sw = self.screen.get_width()
        spots = [sp for sp in spots if sp[0][0] + sp[0][2] <= sw - 4] or spots[:1]
        rect, _hidden = theme.free_spot([sp[0] for sp in spots], owner=(bx, by, bw, bh))
        rows = next(sp[1] for sp in spots if sp[0] == rect)
        self.card_hint_panel = (rect, rows, col)

    def draw_card_tip(self) -> None:
        """La bulle d'une jauge ou de la place fixe de la fiche de l'unite,
        au survol (draw_band_card la prepare) : par-dessus la carte et ses
        fiches, a cote de ce qu'elle explique (jamais dessus). D'abord l'aide
        longue d'un bouton de la fiche (card_hint_panel), au-dessus d'elle."""
        hint = getattr(self, "card_hint_panel", None)
        self.card_hint_panel = None
        self.card_hint_rect = None
        if hint is not None:
            (hx, top, hw, th), rows, col = hint
            theme.panel(self.screen, (hx, top, hw, th), "peau")
            for k, row in enumerate(rows):
                theme.text(self.screen, row, "mini", col, (hx + 16, top + 6 + 18 * k), hw - 32)
            self.card_hint_rect = (hx, top, hw, th)
        tip = getattr(self, "card_tip", None)
        if not tip:
            return
        if fenetres.covers(self, *pygame.mouse.get_pos()):
            # Une fenetre deplacee posee sur la fiche (fenetres.py) : la bulle
            # de la jauge cachee ne perce pas la fenetre (2026-12-09, joue).
            return
        rows, rect = tip
        chips = render_objectifs.has_chips(rows)
        # LA BULLE NE CACHE PAS LES JAUGES (2026-12-11, tour 8 bis, le
        # testeur A : la bulle du conseil, posee au-dessus de sa pastille,
        # couvrait la jauge des vivres) : sous les jauges, elle evite aussi
        # leur rangee.
        avoid = rect
        gauges = [g for g in ((getattr(self, "band_hits", None) or {}).get("gauges") or ()) if g and g[1] < rect[1]]
        if gauges:
            x0 = min([rect[0]] + [g[0] for g in gauges])
            x1 = max([rect[0] + rect[2]] + [g[0] + g[2] for g in gauges])
            y0 = min(g[1] for g in gauges)
            avoid = (x0, y0, x1 - x0, rect[1] + rect[3] - y0)
        width = render_objectifs.FOOD_TIP_W if chips else 380
        # LA FICHE SE LIT EN ENTIER (2026-12-12, tour 8 quater, le testeur B :
        # la bulle de la jauge des vivres, au-dessus d'elle, couvrait le titre
        # « Bande · 40 personnes ») : la bulle ne couvre rien d'autre de la
        # fiche que ce qu'elle explique (theme.tooltip, whole).
        card = (getattr(self, "band_hits", None) or {}).get("box")
        if avoid is rect:
            theme.tooltip(self.screen, rows, rect[0], rect[1] - 140, width, avoid=rect, terms=False if chips else None, top=HUD_HEIGHT + 8, whole=card)
            return
        mx, my = pygame.mouse.get_pos()
        theme.tooltip(self.screen, rows, mx, my, width, near=(mx, my), hard=[avoid], top=HUD_HEIGHT + 8, terms=not chips, whole=card)

    def draw_trade_marks(self, state: GameState, yaw, pitch, roll, gcx, gcy, focal, dist) -> None:
        """Mode Commerce : sur chaque village connu, les biens que son peuple
        a en reserve (pastilles ; plus grosses quand il en a de trop) ; vos
        partenaires entoures d'or ; la portee de vos porteurs autour de vos
        villages."""
        world = state.world
        w, h = self.screen.get_size()
        partners = set(goods.partners(state, state.viewer))
        heart = chiefs.chief_band(state, state.viewer)
        heart_hex = heart.position if heart is not None and heart.village else None
        reach = goods.trade_range(state, state.viewer, state.viewer)
        self._legend_world = world
        for site in sorted(state.sites.values(), key=lambda s: s.id):
            if site.kind != "village":
                continue
            own = site.tribe_id == state.viewer
            if not own and not is_explored(state, site.hex, state.viewer):
                continue
            pos = self._trade_site_pos(site, world, yaw, pitch, roll, gcx, gcy, focal, dist)
            if pos is None:
                continue
            x, y = int(pos[0]), int(pos[1])
            if x < -30 or y < HUD_HEIGHT or x > w + 30 or y > h + 30:
                continue
            if site.tribe_id in partners:
                pygame.draw.circle(self.screen, (217, 164, 65), (x, y), 12, 2)
            held = [g for g in goods.GOODS if goods.stock(state, site.tribe_id, g) >= 1.0]
            ox = x - (len(held) * 7) // 2 + 3
            for g in held:
                big = goods.spare(state, site.tribe_id, g) >= 1.0
                r_ = 4 if big else 3
                pygame.draw.circle(self.screen, goods.GOOD_COLORS[g], (ox, y - 14), r_)
                pygame.draw.circle(self.screen, (20, 20, 20), (ox, y - 14), r_, 1)
                ox += 7
            if not own and heart_hex is not None and points.lieux(world, site, heart_hex) <= reach and site.tribe_id not in partners:
                # A portee de vos porteurs : un petit repere.
                pygame.draw.circle(self.screen, (95, 176, 166), (x, y), 10, 1)
        if heart_hex is not None:
            self._draw_reach(heart_hex, reach, yaw, pitch, roll, gcx, gcy, focal, dist)

    def _trade_view(self, world, yaw, pitch, roll, gcx, gcy, focal, dist) -> dict:
        """LE MODE COMMERCE GARDE SA GEOMETRIE (le galop, 2026-12-02) : ce qui
        ne depend que de la vue (la place des villages, l'anneau de portee,
        le trace des routes) se calcule une fois par vue ; chaque image ne
        fait que dessiner (les porteurs marchent toujours). Une memoire par
        vue, vide quand la vue change (bornee par ce qu'elle montre)."""
        key = (world, world.width, world.height, yaw, pitch, roll, gcx, gcy, focal, dist)
        if self._trade_geo_key != key:
            self._trade_geo_key = key
            self._trade_geo = {"sites": {}, "reach": {}, "routes": {}}
        return self._trade_geo

    def _trade_site_pos(self, site, world, yaw, pitch, roll, gcx, gcy, focal, dist):
        """_site_pos, gardee pour la vue (un lieu ne bouge pas)."""
        memo = self._trade_view(world, yaw, pitch, roll, gcx, gcy, focal, dist)["sites"]
        key = (site.id, site.hex)
        if key not in memo:
            memo[key] = _site_pos(site, world, yaw, pitch, roll, gcx, gcy, focal, dist)
        return memo[key]

    def _draw_reach(self, center, reach, yaw, pitch, roll, gcx, gcy, focal, dist) -> None:
        """La portee des porteurs autour du village du chef : un anneau fin
        de points sur le globe (ses points gardes pour la vue)."""
        world = self._legend_world
        memo = self._trade_view(world, yaw, pitch, roll, gcx, gcy, focal, dist)["reach"]
        dots = memo.get((center, reach))
        if dots is None:
            dots = memo[(center, reach)] = self._reach_dots(world, center, reach, yaw, pitch, roll, gcx, gcy, focal, dist)
        for p in dots:
            pygame.draw.circle(self.screen, (95, 176, 166), p, 1)

    @staticmethod
    def _reach_dots(world, center, reach, yaw, pitch, roll, gcx, gcy, focal, dist) -> list:
        out = []
        c, r_ = axial_to_offset(center)
        cx0, cy0, cz0 = offset_to_xyz(c, r_, world.width, world.height)
        ang = 2.0 * math.pi * reach / max(1, world.width)
        ux, uy, uz = (-cz0, 0.0, cx0) if abs(cy0) < 0.9 else (1.0, 0.0, 0.0)
        n = math.sqrt(ux * ux + uy * uy + uz * uz) or 1.0
        ux, uy, uz = ux / n, uy / n, uz / n
        vx, vy, vz = cy0 * uz - cz0 * uy, cz0 * ux - cx0 * uz, cx0 * uy - cy0 * ux
        ca, sa = math.cos(ang), math.sin(ang)
        for k in range(180):
            t = 2.0 * math.pi * k / 180
            px = cx0 * ca + (ux * math.cos(t) + vx * math.sin(t)) * sa
            py = cy0 * ca + (uy * math.cos(t) + vy * math.sin(t)) * sa
            pz = cz0 * ca + (uz * math.cos(t) + vz * math.sin(t)) * sa
            rx, ry, rz = rotate_xyz(px, py, pz, yaw, pitch, roll)
            pos = project_xyz(rx, ry, rz, gcx, gcy, focal, dist)
            if pos is not None:
                out.append((int(pos[0]), int(pos[1])))
        return out

    def draw_polity_labels(self, state: GameState, yaw, pitch, roll, gcx, gcy, focal, dist) -> None:
        """Les proto-pays : le nom de chaque peuple fixe, au-dessus de ses
        villages (ceux que vous connaissez), a sa couleur."""
        if dist > 2.9:
            return
        world = state.world
        homes: dict = {}
        vis = vision_of(state, state.viewer)
        known = []
        for site in sorted(state.sites.values(), key=lambda s: s.id):
            if site.kind != "village":
                continue
            if site.tribe_id != state.viewer and not (vis is not None and site.hex in vis.visible):
                continue
            known.append((site.tribe_id, site.hex))
        if vis is not None:
            # Les villages du brouillard : ceux dont on se souvient.
            for _sid, (q, r_, kind, tid, _w, _lord, *_pt) in sorted(vis.sites.items()):
                h_ = Hex(q, r_)
                if kind == "village" and tid != state.viewer and h_ not in vis.visible:
                    known.append((tid, h_))
        for tribe_id, site_hex in known:
            if self.map_mode == "suzerains":
                root = look.realm_of(state, tribe_id)
                if len(look.members_of(state, root)) < 2:
                    continue
                homes.setdefault(root, []).append(site_hex)
                continue
            homes.setdefault(tribe_id, []).append(site_hex)
        font = self.small if dist <= LABEL_DIST else self.tiny
        placed: list = []
        for tid, hexes in sorted(homes.items()):
            tribe = state.tribes.get(tid)
            if tribe is None:
                continue
            x = y = z = 0.0
            for h in hexes:
                c, r_ = axial_to_offset(h)
                px, py, pz = offset_to_xyz(c, r_, world.width, world.height)
                x, y, z = x + px, y + py, z + pz
            n = math.sqrt(x * x + y * y + z * z) or 1.0
            x, y, z = rotate_xyz(x / n, y / n, z / n, yaw, pitch, roll)
            pos = project_xyz(x, y, z, gcx, gcy, focal, dist)
            if pos is None:
                continue
            label = " ".join(tribe.name.upper())
            if self.map_mode == "suzerains" and confed.members(state, tid)[1:]:
                label = " ".join(confed.name(state, tid).upper())
            color = _lighten(country_color(state, tid), 0.35)
            lx, ly = pos[0], pos[1] - (22 if dist <= LABEL_DIST else 12)
            # Ni sur un autre nom, ni sur un jeton, son nombre ou la duree du
            # chemin (label_spot) : au-dessus de ses villages, sinon plus haut
            # ou dessous.
            lw, fh = font.size(label)[0], font.get_height()
            spots = [(lx - lw / 2, ly - fh / 2 + k * fh) for k in (0, -1, 1, -2, 2, -3, 3)]
            rect = self.label_spot(spots, lw, fh, what=label)
            placed.append(rect)
            self._outlined_text(font, label, color, rect[0] + lw / 2, rect[1] + fh / 2)

    def draw_trade_routes(self, state: GameState, yaw, pitch, roll, gcx, gcy, focal, dist) -> None:
        """Les routes commerciales : un chemin en pointilles a la couleur du
        bien, entre les deux villages ; un porteur y marche quand la route a
        porte quelque chose le dernier mois. Les votres partout ; celles des
        autres quand vous connaissez les deux villages."""
        d = getattr(state, "diplo", None)
        if d is None or not getattr(d, "routes", None):
            return
        world = state.world
        homes: dict = {}
        for site in state.sites.values():
            if site.kind == "village":
                homes.setdefault(site.tribe_id, []).append(site.hex)
        t_now = pygame.time.get_ticks() / 1000.0
        drawn = set()
        # Le trace de chaque route (ses deux villages les plus proches, ses
        # points a l'ecran) se garde : la vue (_trade_view) et les villages.
        traced = self._trade_view(world, yaw, pitch, roll, gcx, gcy, focal, dist)["routes"]
        pairs = self._trade_pairs
        if len(pairs) > 512:
            pairs.clear()
        for i, route in enumerate(d.routes):
            if not goods._pact(state, route.exporter, route.importer):
                continue
            xs, ys = homes.get(route.exporter, []), homes.get(route.importer, [])
            if not xs or not ys:
                continue
            ends = (world, tuple(xs), tuple(ys))
            ab = pairs.get(ends)
            if ab is None:
                ab = pairs[ends] = min(((x, y) for x in xs for y in ys), key=lambda p: world.distance(p[0], p[1]))
            a, b = ab
            mine = state.viewer in (route.exporter, route.importer)
            if not mine and not (is_explored(state, a, state.viewer) and is_explored(state, b, state.viewer)):
                continue
            key = (a, b, route.good)
            if key in drawn:
                continue
            drawn.add(key)
            pts = traced.get((a, b))
            if pts is None:
                pts = traced[(a, b)] = self._route_points(world, a, b, yaw, pitch, roll, gcx, gcy, focal, dist)
            color = goods.GOOD_COLORS.get(route.good, (220, 210, 170))
            if route.units <= 0:
                color = _darken(color, 0.55)
            if route.units > 0:
                # Une route qui porte : trait plein, epais selon la charge, et
                # des porteurs (un par convoi) qui vont du vendeur a l'acheteur.
                width = max(1, min(5, int(1 + route.units / 1.5))) if mine else max(1, min(3, int(route.units / 2)))
                for k in range(len(pts) - 1):
                    if pts[k] is not None and pts[k + 1] is not None:
                        pygame.draw.line(self.screen, _darken(color, 0.5), pts[k], pts[k + 1], width + 2)
                        pygame.draw.line(self.screen, color, pts[k], pts[k + 1], width)
                for c in range(max(1, route.level)):
                    t = (t_now * 0.10 + i * 0.37 + c / max(1, route.level)) % 1.0
                    idx = min(len(pts) - 1, int(t * (len(pts) - 1)))
                    if pts[idx] is not None:
                        px, py = int(pts[idx][0]), int(pts[idx][1])
                        pygame.draw.circle(self.screen, (239, 228, 204), (px, py), 3 if mine else 2)
                        pygame.draw.circle(self.screen, (20, 20, 20), (px, py), 3 if mine else 2, 1)
            else:
                # Rien porte le dernier mois : pointilles pales.
                for k in range(0, len(pts) - 1, 2):
                    if pts[k] is not None and pts[k + 1] is not None:
                        pygame.draw.line(self.screen, color, pts[k], pts[k + 1], 1)

    @staticmethod
    def _route_points(world, a, b, yaw, pitch, roll, gcx, gcy, focal, dist) -> list:
        """Les points a l'ecran d'une route de a a b (un arc de grand cercle,
        None derriere la planete)."""
        ca, ra = axial_to_offset(a)
        cb, rb = axial_to_offset(b)
        pa = offset_to_xyz(ca, ra, world.width, world.height)
        pb = offset_to_xyz(cb, rb, world.width, world.height)
        steps = max(6, min(40, world.distance(a, b)))
        pts = []
        for k in range(steps + 1):
            t = k / steps
            x = pa[0] * (1 - t) + pb[0] * t
            y = pa[1] * (1 - t) + pb[1] * t
            z = pa[2] * (1 - t) + pb[2] * t
            n = math.sqrt(x * x + y * y + z * z) or 1.0
            x, y, z = rotate_xyz(x / n, y / n, z / n, yaw, pitch, roll)
            pts.append(project_xyz(x, y, z, gcx, gcy, focal, dist))
        return pts

    def draw_sites(self, state: GameState, yaw, pitch, roll, gcx, gcy, focal, dist) -> None:
        """Campements et caches : les siens partout ou l'on est alle, ceux des
        autres seulement sous les yeux de vos bandes."""
        w, h = self.screen.get_size()
        size = 7 if dist <= LABEL_DIST else 4
        vis = vision_of(state, state.viewer)
        # LE CAMPEMENT SOUS SA BANDE (2026-12-08, troisieme tour, le testeur :
        # « S'y installer pour l'hiver », et le campement etait introuvable) :
        # il nait au point de la bande, et son jeton le couvrait. Une bande du
        # meme peuple sur le lieu : le campement (la cache) se pose a gauche
        # du jeton.
        on_site: dict = {}
        for b in state.bands.values():
            if b.population > 0:
                key = (b.tribe_id, b.position)
                on_site[key] = max(on_site.get(key, 0), band_radius(b.population, dist))
        for site in sorted(state.sites.values(), key=lambda s: s.id):
            mine = site.tribe_id == state.viewer
            seen = is_explored(state, site.hex, state.viewer) if mine else is_visible(state, site.hex, state.viewer)
            if not seen:
                continue
            # Un lieu est a son point (points.site_point), plus au centre.
            pos = _site_pos(site, state.world, yaw, pitch, roll, gcx, gcy, focal, dist)
            if pos is None:
                continue
            x, y = int(pos[0]), int(pos[1])
            if x < -20 or y < HUD_HEIGHT or x > w + 20 or y > h + 20:
                continue
            covered = on_site.get((site.tribe_id, site.hex), 0)
            if covered and site.kind in ("camp", "cache"):
                x -= covered + size + 3
            color = self._people_color(state, site.tribe_id)
            if site.kind == "cache":
                _draw_cache(self.screen, x, y + size, color, max(3, size - 2))
            elif site.kind == "camp":
                _draw_camp(self.screen, x, y + size, color, size)
            # Le village lui-meme est dessine avec sa bande (draw).
        if vis is None:
            return
        # Le brouillard : les lieux des autres tels qu'on les a vus la
        # derniere fois (memory.py), un peu eteints.
        for _sid, entry in sorted(vis.sites.items()):
            q, r_, kind, tid, walled, lord = entry[:6]
            h_ = Hex(q, r_)
            if tid == state.viewer or h_ in vis.visible:
                continue
            col_, row_ = points.to_colrow(*memory.point(entry))
            pos = point_to_globe_screen(col_, row_, state.world, yaw, pitch, roll, gcx, gcy, focal, dist)
            if pos is None:
                continue
            x, y = int(pos[0]), int(pos[1])
            if x < -20 or y < HUD_HEIGHT or x > w + 20 or y > h + 20:
                continue
            color = _darken(self._seen_color(state, tid, lord), 0.8)
            if kind == "village":
                self._draw_village_box(x, y, color, max(6, size + 2), walled)
            elif kind == "camp":
                _draw_camp(self.screen, x, y + size, color, size)
            elif kind == "cache":
                _draw_cache(self.screen, x, y + size, color, max(3, size - 2))

    def _seen_color(self, state, tid, lord) -> tuple:
        if self.map_mode == "suzerains" and not lord and len(look.members_of(state, tid)) < 2:
            return (118, 110, 98)
        return look.seen_color(state, tid, lord)

    def _people_color(self, state, tid) -> tuple:
        """La couleur d'un peuple sur la carte : celle de son pays ; sur la
        carte des suzerains, les peuples seuls s'effacent."""
        if self.map_mode == "suzerains" and tid != state.viewer and len(look.members_of(state, tid)) < 2:
            return (118, 110, 98)
        return country_color(state, tid)

    def draw_village_icon(self, site, x: int, y: int, color, size: int) -> None:
        """Un village : un carre a la couleur du peuple, bord sombre ; une
        palissade l'entoure d'un cadre de bois, la palissade doublee de deux,
        le fosse d'un trait sombre de plus (son niveau : batiments)."""
        walls = places.level(site, "palissade") if palisade_state(site) == "built" else 0
        self._draw_village_box(x, y, color, size, walls)

    def _draw_village_box(self, x: int, y: int, color, size: int, walled: int) -> None:
        half = max(4, size)
        rect = pygame.Rect(x - half, y - half, 2 * half, 2 * half)
        if walled:
            if walled >= 3:
                pygame.draw.rect(self.screen, (24, 30, 34), rect.inflate(22, 22), 3)
            if walled >= 2:
                outer2 = rect.inflate(16, 16)
                pygame.draw.rect(self.screen, (58, 42, 24), outer2)
                pygame.draw.rect(self.screen, (168, 120, 64), outer2, 2)
            outer = rect.inflate(8, 8)
            pygame.draw.rect(self.screen, (58, 42, 24), outer)
            pygame.draw.rect(self.screen, (168, 120, 64), outer, 2)
        pygame.draw.rect(self.screen, _darken(color, 0.35), rect.inflate(2, 2))
        pygame.draw.rect(self.screen, color, rect)
        inner = rect.inflate(-max(2, half // 2), -max(2, half // 2))
        pygame.draw.rect(self.screen, _darken(color, 0.7), inner, 1)

    def draw_map_modes(self, state=None) -> None:
        """Le bouton des modes de carte (en bas a gauche) et, ouverte, sa
        liste ; puis la legende du mode choisi (en haut a droite)."""
        w, h = self.screen.get_size()
        layout = map_mode_layout(w, h, self.mode_menu_open)
        self.mode_hits = layout
        mx, my = fenetres.pointer()
        names = dict(MAP_MODES)
        current, _hint = split_hint(names.get(self.map_mode, "Relief"))
        bx, by, bw, bh = layout["button"]
        # Petit (2026-12-20) : l'icone et le nom de la carte ; sa liste au clic.
        over = _contains(layout["button"], mx, my)
        theme.panel(self.screen, layout["button"], "carte_choisie" if self.mode_menu_open else "carte_survol" if over else "carte")
        col = C.os if over or self.mode_menu_open else C.lin
        self.screen.blit(theme.icon(MAP_MODE_ICONS.get(self.map_mode, "relief"), 18, col), (bx + 9, by + (bh - 18) // 2))
        theme.text(self.screen, current, "bouton_petit", col, (bx + 33, by + (bh - theme.font("bouton_petit").get_height()) // 2), bw - 52)
        # Une petite fleche : vers le haut, la liste s'ouvre au-dessus.
        ax, ay = bx + bw - 13, by + bh // 2
        tip = -4 if not self.mode_menu_open else 4
        pygame.draw.polygon(self.screen, C.ocre_jaune, [(ax - 5, ay - tip // 2), (ax + 5, ay - tip // 2), (ax, ay + tip)])
        if self.map_mode == "commerce":
            self._draw_trade_legend(layout, w)
        if self.map_mode == "suzerains":
            self._draw_realm_legend(layout, w)
        self.turning_hits = {}
        if self.map_mode == "tournants":
            self._draw_turning_legend(layout, w)
        if self.map_mode == "ressources":
            x0, y, bw = layout["legend"]
            # Ce que la planete porte, et que le joueur reconnait.
            if state is not None:
                hidden = resources.hidden_for(state.tribes.get(state.viewer))
                names = [n for n in NAMES if n in state.world.resources and n not in hidden]
            else:
                names = list(NAMES)
            bh = 14 + 18 * ((len(names) + 1) // 2)
            theme.panel(self.screen, (x0, y, bw, bh), "infobulle")
            self.cover.append((x0, y, bw, bh))
            for i, name in enumerate(names):
                cx = x0 + 12 + (i % 2) * (bw // 2)
                cy = y + 8 + (i // 2) * 18
                pygame.draw.polygon(self.screen, COLORS[name], theme.chamfer((cx, cy + 3, 11, 11), 2))
                theme.text(self.screen, LABELS[name], "mini", C.lin, (cx + 16, cy), bw // 2 - 26)

    def draw_map_menu(self) -> None:
        layout = self.mode_hits
        if not layout or not layout.get("items"):
            return
        mx, my = pygame.mouse.get_pos()
        bx, by, _bw, _bh = layout["button"]
        bw = MAP_LIST_W
        first = min(r_[1] for r_ in layout["items"].values())
        theme.panel(self.screen, (bx - 4, first - 6, bw + 8, by - first + 4), "infobulle")
        self.cover.append((bx - 4, first - 6, bw + 8, by - first + 4))
        for key, label in MAP_MODES:
            head, hint = split_hint(label)
            rect = layout["items"][key]
            theme.button(self.screen, rect, head, "second", True, _contains(rect, mx, my), icon_key=MAP_MODE_ICONS.get(key), key_hint=hint, role="bouton_petit", active=self.map_mode == key)

    def shown_turning(self, state) -> str:
        """Le grand tournant montre sur sa carte : celui qu'on a choisi,
        sinon le premier ne qu'on n'a pas encore adopte."""
        turns = tech.turnings()
        if self.turning_pick in tech.TECHS:
            return self.turning_pick
        me = state.tribes.get(state.viewer)
        for t in turns:
            if turning.born(state, t.id) and me is not None and t.id not in me.knowledge:
                return t.id
        return turns[0].id

    def _draw_turning_legend(self, layout, w) -> None:
        """Legende de la carte des grands tournants : une ligne par tournant
        (un clic la choisit), son etat chez vous, son berceau ; les couleurs."""
        state = getattr(self, "_legend_state", None)
        if state is None:
            return
        me = state.tribes.get(state.viewer)
        if me is None:
            return
        x0, y, bw = layout["legend"]
        turns = tech.turnings()
        pick = self.shown_turning(state)
        bh = 12 + 18 + 22 * len(turns) + 18 * 3
        theme.panel(self.screen, (x0, y, bw, bh), "infobulle")
        self.cover.append((x0, y, bw, bh))
        theme.text(self.screen, "Les grands tournants : qui les a découverts, où ils arrivent (cliquez pour choisir)", "mini", C.os, (x0 + 12, y + 6), bw - 24)
        yy = y + 28
        mx, my = fenetres.pointer()
        for t in turns:
            row = (x0 + 8, yy - 2, bw - 16, 20)
            self.turning_hits[t.id] = row
            if t.id == pick or _contains(row, mx, my):
                pygame.draw.rect(self.screen, (70, 52, 32) if t.id == pick else (50, 38, 26), row, border_radius=4)
            pygame.draw.circle(self.screen, look.TURN_ADOPTED if t.id == pick else C.cendre, (x0 + 18, yy + 8), 5, 0 if t.id == pick else 1)
            if t.id in me.knowledge:
                here = "adopté"
            elif turning.presence(me, t.id) > 0:
                here = f"chez vous {turning.presence(me, t.id):.0f} %"
            else:
                here = "pas encore chez vous"
            born = turning.born_text(state, state.viewer, t.id)
            theme.text(self.screen, f"{t.name} : {here} · {born.lower() if born.startswith('Pas') else born} · {len(turning.adopted_by(state, t.id))} peuples l'ont adopté", "mini", C.lin, (x0 + 30, yy), bw - 42)
            yy += 22
        for color, text in (
            (look.TURN_CRADLE, "Blanc doré : son berceau · or : il y est adopté"),
            (look.TURN_HERE, "Ocre : il y arrive (plus c'est clair, plus il est présent)"),
            (look.TURN_UNKNOWN, "Gris : des peuples que vous ne connaissez pas"),
        ):
            pygame.draw.circle(self.screen, color, (x0 + 18, yy + 8), 5)
            theme.text(self.screen, text, "mini", C.cendre, (x0 + 30, yy), bw - 42)
            yy += 18

    def _draw_realm_legend(self, layout, w) -> None:
        """Legende de la carte des suzerains : les grands pays (un suzerain et
        ses tributaires, une confederation), du plus grand au plus petit."""
        state = getattr(self, "_legend_state", None)
        if state is None:
            return
        x0, y, bw = layout["legend"]
        realms = look.great_realms(state)
        known = set(diplo.contacts_of(state, state.viewer)) | {state.viewer}
        realms = [(root, m) for root, m in realms if known & set(m)][:10]
        rows = 1 + max(1, len(realms)) + 2
        theme.panel(self.screen, (x0, y, bw, 12 + 18 * rows), "infobulle")
        self.cover.append((x0, y, bw, 12 + 18 * rows))
        theme.text(self.screen, "Les grands pays que vous connaissez", "mini", C.os, (x0 + 12, y + 6), bw - 24)
        yy = y + 26
        if not realms:
            theme.text(self.screen, "Aucun : pas encore de suzerain ni de confédération.", "mini", C.lin, (x0 + 12, yy), bw - 24)
            yy += 18
        for root, members in realms:
            pygame.draw.circle(self.screen, country_color(state, root), (x0 + 18, yy + 8), 5)
            n_vass = sum(1 for t in members if chiefdom.overlord_of(state, t))
            n_conf = len(confed.members(state, root))
            vill = sum(1 for s in state.sites.values() if s.kind == "village" and s.tribe_id in members)
            title = confed.name(state, root) if n_conf > 1 else f"Les {state.tribes[root].name}"
            parts = []
            if n_conf > 1:
                parts.append(f"{n_conf} confédérés")
            if n_vass:
                parts.append(f"{n_vass} tributaire{'s' if n_vass > 1 else ''}")
            parts.append(f"{vill} village{'s' if vill > 1 else ''}")
            theme.text(self.screen, f"{title} : " + ", ".join(parts), "mini", C.lin, (x0 + 30, yy), bw - 42)
            yy += 18
        theme.text(self.screen, "Les tributaires : une nuance claire de leur suzerain.", "mini", C.cendre, (x0 + 12, yy), bw - 24)
        theme.text(self.screen, "Les peuples seuls sont effacés.", "mini", C.cendre, (x0 + 12, yy + 18), bw - 24)

    def _draw_trade_legend(self, layout, w) -> None:
        """Legende du mode Commerce : les biens, ce que disent les traits,
        et le commerce du mois."""
        state = getattr(self, "_legend_state", None)
        x0, y, bw = layout["legend"]
        rows = [(goods.GOOD_COLORS[g], goods.GOOD_NAMES[g]) for g in goods.GOODS]
        notes = [
            "Trait plein : la route a porté le mois dernier",
            "Pointillés : rien porté",
            "Points blancs : les porteurs (un par convoi)",
            "Pastilles sur un village : biens en réserve",
            "Anneau doré : vos partenaires ; bleu : à portée",
            "Pointillés bleus : portée de vos porteurs",
        ]
        extra = []
        if state is not None:
            month = goods.last_month(state, state.viewer)
            mine = goods.routes_of(state, state.viewer)
            extra = [
                f"Vos routes : {len(mine)}, dont {sum(1 for r in mine if r.units > 0)} actives",
                f"Le mois dernier : +{month['sold']:.0f} / -{month['bought']:.0f} vivres",
                "Écran du commerce : [M]",
            ]
        bh = 14 + 18 * ((len(rows) + 1) // 2) + 16 * (len(notes) + len(extra)) + 12
        theme.panel(self.screen, (x0, y, bw, bh), "infobulle")
        self.cover.append((x0, y, bw, bh))
        for i, (color, label) in enumerate(rows):
            cx = x0 + 12 + (i % 2) * (bw // 2)
            cy = y + 8 + (i // 2) * 18
            pygame.draw.circle(self.screen, color, (cx + 5, cy + 9), 5)
            self._legend_text(label, C.lin, (cx + 16, cy), bw // 2 - 26)
        yy = y + 12 + 18 * ((len(rows) + 1) // 2)
        for t in notes:
            self._legend_text(t, C.cendre, (x0 + 12, yy), bw - 24)
            yy += 16
        yy += 4
        for t in extra:
            self._legend_text(t, C.ocre_jaune, (x0 + 12, yy), bw - 24)
            yy += 16

    def _legend_text(self, s: str, color, pos, width: int) -> None:
        """theme.text en police "mini", la ligne deja ecrite gardee (une
        legende redessinee a chaque image ne recompose plus ses lettres ;
        une memoire bornee)."""
        f = theme.font("mini")
        key = (f, s, tuple(color), width)
        hit = self._legend_texts.get(key)
        if hit is None:
            shown = theme.fit(f, s, width)
            hit = (f.render(shown, True, color), shown != s)
            if len(self._legend_texts) > 128:
                self._legend_texts.clear()
            self._legend_texts[key] = hit
        img, was_cut = hit
        self.screen.blit(img, pos)
        if was_cut:
            # Coupee : elle se lit entiere au survol (theme.end_frame).
            theme.cut_at(self.screen, (pos[0], pos[1], img.get_width(), img.get_height()), s)

    def draw_fight_marks(
        self, state: GameState, globe_yaw, globe_pitch, zoom, open_fight, globe_roll: float = 0.0
    ) -> None:
        w, h = self.screen.get_size()
        gcx, gcy, focal, dist = view_params(zoom, w, h, HUD_HEIGHT)
        me = state.viewer
        for mark in state.fights:
            # Multijoueur : les combats des autres, seulement la ou on est alle.
            if me not in (mark.winner_tribe, mark.loser_tribe) and not is_explored(state, mark.hex, me):
                continue
            pos = fight_mark_screen_pos(
                mark, state.world, globe_yaw, globe_pitch, globe_roll, gcx, gcy, focal, dist
            )
            if pos is None:
                continue
            cx, cy = int(pos[0]), int(pos[1])
            if cx < -20 or cy < HUD_HEIGHT or cx > w + 20 or cy > h + 20:
                continue
            lit = open_fight is not None and open_fight.hex == mark.hex
            _draw_sword(self.screen, cx, cy, lit)

    def draw_fight_panel(self, mark, state: GameState | None = None) -> None:
        if mark is None:
            self.fight_hits = {}
            return
        if mark.report and state is not None:
            # Rapport de bataille (battle.py) : les camps, le moral, l'issue.
            render_village.draw_battle(self, state, mark)
            return
        lines = fight_lines(mark, state.viewer if state is not None else 1)
        w, h = self.screen.get_size()
        layout = fight_panel_layout(w, h, len(lines))
        layout = fenetres.place(self, f"fight:{id(mark)}", layout, hit=lambda x, y: fight_panel_hit(self.fight_hits, x, y), bar=30)
        self.fight_hits = layout
        bx, by, bw, bh = layout["box"]
        theme.panel(self.screen, layout["box"], "peau")
        mx, my = fenetres.pointer()
        theme.button(self.screen, layout["close"], "Fermer", "second", True, _contains(layout["close"], mx, my))
        yy = by + 10
        for i, line in enumerate(lines):
            if i == 0:
                self.screen.blit(theme.icon("combat", 18, C.mauvais), (bx + 12, yy + 1))
                theme.text(self.screen, line, "h3", C.os, (bx + 36, yy))
                yy += 24
            else:
                theme.text(self.screen, line, "petit", C.lin, (bx + 14, yy), bw - 28)
                yy += 18

    def draw_path(
        self,
        state: GameState,
        band,
        camera_x: float,
        camera_y: float,
        zoom: float,
        globe_yaw: float = 0.0,
        globe_pitch: float = 0.0,
        globe_roll: float = 0.0,
    ) -> None:
        """Le chemin d'une bande : une piste de points d'os, un repere au bout,
        la duree de la marche. Au milieu d'une semaine, celui de la semaine
        montree (shown_route), parti d'ou le jeton est dessine."""
        route = self.shown_route(state, band)
        if not route:
            return
        world = state.world
        sw, sh = self.screen.get_size()
        gcx, gcy, focal, dist = view_params(zoom, sw, sh, HUD_HEIGHT)
        # Le chemin en courbe (glisse.smooth) : il contourne comme le chemin,
        # sans l'escalier des cases ; il part d'ou l'unite glisse.
        start = glisse.place(state, band)
        line = glisse._points(world, route)
        if start is not None:
            line[0] = start
        pts = []
        curve = glisse.smooth(line)
        for col, row in curve:
            pos = point_to_globe_screen(col, row, world, globe_yaw, globe_pitch, globe_roll, gcx, gcy, focal, dist)
            if pos is not None:
                pts.append(pos)
        # Le repere du but et sa duree : au VRAI bout du chemin, s'il est sur
        # le disque (2026-12-08, deuxieme tour : le but derriere la planete, le
        # repere et "2 semaines" se posaient au dernier point visible, au bord,
        # a moitie dans le vide).
        end = point_to_globe_screen(*curve[-1], world, globe_yaw, globe_pitch, globe_roll, gcx, gcy, focal, dist) if curve else None
        if end is not None and math.hypot(end[0] - gcx, end[1] - gcy) + 8 > focal * limb_radius(dist):
            end = None
        # LE CHEMIN PART DE SON JETON ET PASSE SOUS LES AUTRES (2026-12-12, tour
        # 8 ter, le testeur A, deux fois : apres Scinder, les deux moities au
        # meme point, ecartees a l'ecran ; le chemin de celle qui part partait
        # du point commun, sur le jeton de l'autre : « on croit que c'est
        # l'autre qui part »). Il part du jeton dessine (pawn_spots : l'ecart
        # compris), et aucun point ne se pose sur un jeton (pawn_boxes).
        token = (getattr(self, "pawn_spots", None) or {}).get(band.id)
        if token is not None and pts:
            pts[0] = (token[0], token[1])
        boxes = [r for bid, r in (getattr(self, "pawn_boxes", None) or {}).items() if bid != band.id]
        # Ni sur le nombre d'une autre bande (joue, 1920 x 1080 : les points
        # passaient sur « 14 » et « 15 » des moitiees restees).
        boxes += [r for bid, r in (getattr(self, "tag_rects", None) or {}).items() if bid != band.id]
        own_r = (token[2] + 3) if token is not None else 0
        # IL CONTOURNE LES AUTRES JETONS, DE LOIN (2026-12-12, tour 8 quater, le
        # testeur A : le chemin de la moitie qui part frolait le jeton de
        # celle qui reste, a deux pixels) : un point d'os a moins de
        # PATH_CLEAR pixels du bord d'un autre jeton est pousse sur un cercle a
        # cette distance ; le chemin fait le tour, il ne le touche pas.
        others = [(sx_, sy_, r_ + PATH_CLEAR) for bid, (sx_, sy_, r_) in (getattr(self, "pawn_spots", None) or {}).items() if bid != band.id]
        walked = 0.0
        for a, b in zip(pts, pts[1:]):
            seg = math.dist(a, b)
            # Les points d'os, en continu le long de la courbe.
            n = int((walked + seg) // 9) - int(walked // 9)
            for k in range(1, n + 1):
                t = ((int(walked // 9) + k) * 9 - walked) / max(1e-6, seg)
                x, y = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
                for ox, oy, reach in others:
                    d = math.hypot(x - ox, y - oy)
                    if 1e-3 < d < reach:
                        x, y = ox + (x - ox) * reach / d, oy + (y - oy) * reach / d
                if token is not None and math.hypot(x - token[0], y - token[1]) < own_r:
                    continue
                if any(r[0] - 2 <= x <= r[0] + r[2] + 2 and r[1] - 2 <= y <= r[1] + r[3] + 2 for r in boxes):
                    continue
                pygame.draw.circle(self.screen, C.nuit, (int(x), int(y)), 3)
                pygame.draw.circle(self.screen, C.os, (int(x), int(y)), 2)
            walked += seg
        if pts and end is not None:
            ex, ey = int(end[0]), int(end[1])
            pygame.draw.circle(self.screen, C.nuit, (ex, ey), 7)
            pygame.draw.circle(self.screen, C.braise, (ex, ey), 6, 2)
            tribe = state.tribes.get(band.tribe_id)
            # Les couts du peuple (ses savoirs de marche), comme la vraie marche.
            # PRISE ENTRE DEUX SEMAINES (shown_between_weeks ; 2026-12-10, le jeu
            # pilote : au milieu d'une semaine, la bande deja avancee, le bout
            # du chemin disait "1 semaine" et sa fiche "arrivee : 2 sem.").
            weeks = self.march_weeks(state, band)
            unit = "semaine" if weeks <= 1 else "semaines"
            font = theme.font("petit_gras")
            text = f"{weeks} {unit}"
            # CE QUE LA MARCHE COUTE (2026-12-09, tour 6, le testeur : une
            # bande partie sans vivres en plein hiver est morte en route, rien
            # ne le disait) : les morts que la prevision compte en chemin
            # (bands.provisions "dead_walk"), une tete de mort et "-4".
            dead = 0
            if band.tribe_id == state.viewer and not band.village and band.kind != "armee":
                prov = provisions(state, band)
                dead = prov.get("dead_walk", 0) if prov is not None else 0
            cost = f"−{dead}" if dead else ""
            cw = (font.size(cost)[0] + 18) if cost else 0
            tw, th = font.size(text)
            label = self._route_label_place((tw + cw, th), ex, ey)
            keep = getattr(self, "keep_rects", None)
            if label is not None:
                lx, ly, lw, lh = label
                self._outlined_text(font, text, C.os, lx + tw / 2, ly + lh / 2)
                if cost:
                    self.screen.blit(theme.icon("danger", 14, C.mauvais), (lx + tw + 4, ly + (lh - 14) // 2))
                    self._outlined_text(font, cost, C.mauvais, lx + tw + 18 + font.size(cost)[0] / 2, ly + lh / 2)
                self.route_label = (label, text + (f" ({cost})" if cost else ""))
                # Le but et sa duree : la fiche d'un lieu ne s'y pose pas (2026-12-03 :
                # pres de la bande, elle cachait "2 semaines", ce qu'on venait d'ordonner).
                if keep is not None:
                    keep.append((lx - 2, ly - 2, lw + 4, lh + 4))
                _note_thing(self, (lx - 2, ly - 2, lw + 4, lh + 4))
            if keep is not None:
                keep.append((ex - 9, ey - 9, 18, 18))
            _note_thing(self, (ex - 9, ey - 9, 18, 18))
            if band.tribe_id == state.viewer:
                marks_ = getattr(self, "my_marks", None)
                if marks_ is not None:
                    marks_.append({"kind": "goal", "at": (ex, ey), "text": text + (f" · {cost}" if cost else ""), "band": band.id})

    def shown_route(self, state, band):
        """Le trajet que la bande fera (points.route : droit quand ca ne coute
        pas plus, sinon il contourne), ou None sans chemin ; calcule quand il
        change, pas a chaque image. AU MILIEU D'UNE SEMAINE (glisse.held ;
        2026-12-10, tour 6 ter) : celui de la semaine montree (pris a la
        semaine montree : week_shown), pas celui du milieu du pas (la bande
        deja avancee, ou arrivee : le chemin raccourcissait ou disparaissait,
        puis revenait a la pause)."""
        routes = self.__dict__.setdefault("_routes", {})
        hit = routes.get(band.id)
        if glisse.held(state) and hit is not None and hit[0][0] == id(state):
            return hit[1]
        if not band.path:
            key, route = (id(state), band.id, None), None
        else:
            key = (id(state), band.id, state.tick_count, len(band.path), band.aim_u, band.aim_v, band.fu, band.fv, band.position)
            if hit is not None and hit[0] == key:
                return hit[1]
            tribe_ = state.tribes.get(band.tribe_id)
            route = points.route(state.world, band, bool(tribe_ and tribe_.cabotage), costs_of(state, band.tribe_id))
        if len(routes) > 32:
            routes.clear()
        routes[band.id] = (key, route)
        return route

    def march_weeks(self, state, band) -> int:
        """Les semaines de la marche, au bout du chemin, PRISES ENTRE DEUX
        SEMAINES (shown_between_weeks ; 2026-12-10, le jeu pilote : au milieu
        d'une semaine, la bande deja avancee, le bout du chemin disait "1
        semaine" et sa fiche "arrivee : 2 sem.")."""
        tribe = state.tribes.get(band.tribe_id)
        return shown_between_weeks(state, f"marche:{band.id}", lambda: travel_weeks(
            state.world, band.position, band.path, water_ok=bool(tribe and tribe.cabotage), costs=costs_of(state, band.tribe_id),
            point=points.point_of(state.world, band), aim=points.aim_of(state.world, band),
        ))

    def week_shown(self, state, selected_id=None) -> None:
        """LA SEMAINE MONTREE (Play._week_done, d'un coup avec la date et les
        nombres ; 2026-12-10, tour 6 ter) : ce que la carte garde jusqu'a la
        suivante, meme si aucune image ne se dessine entre deux semaines (a la
        vitesse 5, elles se suivent) : les unites et leurs glissements
        (layout.remember_week), le brouillard, les zones et les saisons, le
        trajet de la bande choisie et sa duree."""
        remember_week(state)
        self._fog_undone = False
        planet = self._planet
        if planet is not None and planet.world is state.world:
            planet.fog_grow = True
            planet.sync_fog(state)
            if planet.zones_on:
                planet.sync_zones(state)
            # Et ses saisons (2026-12-11, tour 8 : la pause changeait la
            # couleur de la carte ; globe_draw.Planet.keep_seasons).
            planet.keep_seasons()
        band = state.bands.get(selected_id) if selected_id is not None else None
        if band is not None and self.shown_route(state, band) and band.path:
            self.march_weeks(state, band)

    def week_undone(self) -> None:
        """La semaine commencee s'est defaite (Play._week_undone) : ce qu'elle
        avait decouvert (la vue n'est pas dans la copie de la semaine,
        sim.snapshot) ne se montre pas avant qu'elle se refasse."""
        self._fog_undone = True

    def draw_advice_marks(self, state, band, spots, zoom, globe_yaw, globe_pitch, globe_roll) -> None:
        """LE REPERE DU CONSEIL SUR LA CARTE (2026-12-09, le joueur : "un
        visuel et une UI clairs" ; pour un lieu conseille, un repere plutot que
        la phrase "Menez-le a 4 lieues au sud-est") : le premier conseil du
        plan d'hiver de la bande choisie (situations.plan_of) qui nomme des
        lieux ; une ligne pointillee de la bande au lieu, un anneau, et la
        marche ("1 sem.", et "-2" avec une tete de mort si la prevision compte
        des morts en chemin). Un clic dessus y mene la bande (clic : aller)."""
        if band.tribe_id != state.viewer or band.village or band.kind == "armee" or band.id not in spots:
            return
        tips = _situations.plan_of(state, band)
        tip = next((t for t in tips if t["marks"]), None)
        if tip is None:
            return
        world = state.world
        sw, sh = self.screen.get_size()
        gcx, gcy, focal, dist = view_params(zoom, sw, sh, HUD_HEIGHT)
        bx, by, _r = spots[band.id]
        font = theme.font("mini_gras")
        keep = getattr(self, "keep_rects", None)
        for mark in tip["marks"]:
            c, r = points.to_colrow(*points.center(mark["hex"]))
            if world.wrap_x:
                c0 = points.to_colrow(*points.center(band.position))[0]
                while c - c0 > world.width / 2:
                    c -= world.width
                while c0 - c > world.width / 2:
                    c += world.width
            end = point_to_globe_screen(c, r, world, globe_yaw, globe_pitch, globe_roll, gcx, gcy, focal, dist)
            if end is None or math.hypot(end[0] - gcx, end[1] - gcy) + 8 > focal * limb_radius(dist):
                continue
            ex, ey = int(end[0]), int(end[1])
            # Sous les jetons qu'elle traverse, la sienne comprise (2026-12-12,
            # tour 8 ter : comme le chemin de la marche, draw_path).
            theme.dotted(self.screen, (int(bx), int(by)), (ex, ey), C.savoir, gap=7, r=2, skip=list((getattr(self, "pawn_boxes", None) or {}).values()))
            if not (8 <= ex - 15 and ex + 15 <= sw - 8 and HUD_HEIGHT + 8 <= ey - 15 and ey + 15 <= sh - 8):
                # LE REPERE AU BORD DE L'ECRAN (2026-12-11, tour 8 bis, le
                # testeur A : « ½ · 3 sem. » colle au bord bas, son rond coupe,
                # une fois sur cinq) : il se pose en dedans, sa pointe vers le
                # vrai lieu ; un clic y mene la camera (advice_edge,
                # partie_carte : look_advice_free), pas la bande.
                self._advice_edge(mark, ex, ey, bx, by, keep)
                continue
            # La ligne, pour la fiche de la bande : un point tous les 16 pixels.
            line = getattr(self, "card_line", None)
            if line is not None:
                n = int(math.hypot(ex - bx, ey - by) // 16)
                line.extend((bx + (ex - bx) * k / n, by + (ey - by) * k / n) for k in range(1, n))
            # La fleche : sa pointe touche le disque, du cote de la bande.
            span = math.hypot(ex - bx, ey - by)
            if span > 40:
                ux, uy = (ex - bx) / span, (ey - by) / span
                tx, ty = ex - ux * 15, ey - uy * 15
                head = [(tx, ty), (tx - ux * 10 - uy * 6, ty - uy * 10 + ux * 6), (tx - ux * 10 + uy * 6, ty - uy * 10 - ux * 6)]
                pygame.draw.polygon(self.screen, C.savoir, head)
                pygame.draw.polygon(self.screen, C.nuit, head, 1)
            # Un drapeau sur un disque de la couleur du conseil (le savoir).
            pygame.draw.circle(self.screen, C.nuit, (ex, ey), 14)
            pygame.draw.circle(self.screen, C.savoir, (ex, ey), 12)
            self.screen.blit(theme.icon("zones", 16, C.nuit), (ex - 8, ey - 8))
            font = theme.font("petit_gras")
            # Scinder : la moitie qui y va ("½").
            text = ("½ · " if mark.get("half") else "") + f"{mark['weeks']} sem."
            cost = f"−{mark['dead']}" if mark.get("dead") else ""
            tw, th = font.size(text)
            cw = (font.size(cost)[0] + 17) if cost else 0
            label = self._route_label_place((tw + cw, th), ex + 6, ey)
            if label is not None:
                lx, ly, lw, lh = label
                self._outlined_text(font, text, C.os, lx + tw / 2, ly + lh / 2)
                if cost:
                    self.screen.blit(theme.icon("danger", 13, C.mauvais), (lx + tw + 3, ly + (lh - 13) // 2))
                    self._outlined_text(font, cost, C.mauvais, lx + tw + 17 + font.size(cost)[0] / 2, ly + lh / 2)
                if keep is not None:
                    keep.append((lx - 2, ly - 2, lw + 4, lh + 4))
                _note_thing(self, (lx - 2, ly - 2, lw + 4, lh + 4))
            if keep is not None:
                keep.append((ex - 15, ey - 15, 30, 30))
            _note_thing(self, (ex - 15, ey - 15, 30, 30))
            marks_ = getattr(self, "my_marks", None)
            if marks_ is not None:
                marks_.append({"kind": "advice", "at": (ex, ey), "text": text + (f" · {cost}" if cost else ""), "hex": mark["hex"], "band": band.id})

    def _mark_label(self, mark) -> tuple:
        """Le texte du repere du conseil (« ½ · 3 sem. ») et son cout (« −2 »)."""
        text = ("½ · " if mark.get("half") else "") + f"{mark['weeks']} sem."
        return text, (f"−{mark['dead']}" if mark.get("dead") else "")

    def _advice_edge(self, mark, ex: int, ey: int, bx: float, by: float, keep) -> None:
        """LE REPERE DU CONSEIL HORS DE L'ECRAN : un ONGLET AU BORD, qui ne
        ressemble pas au repere (2026-12-12, tour 8 ter, le testeur A : le
        rond du repere, son « 2 sem. » et une petite pointe, poses contre le
        bord haut de la fiche ; il l'a pris pour un troisieme repere, et son
        clic faisait glisser la camera au lieu de donner l'ordre). Une dalle
        sombre cerclee de la couleur du conseil, « Repère · 2 sem. » et une
        grande pointe vers le vrai lieu, posee AU BORD DE L'ECRAN dans sa
        direction (comme le repere de la bande, _draw_finder) ; elle glisse
        LE LONG DU BORD pour eviter l'interface (finder_covers), jamais vers
        le milieu de la carte. self.advice_edge = (rectangle, lieu) : un clic
        y mene la camera (look_advice_free), sa bulle le dit (advice_edge_tip)."""
        sw, sh = self.screen.get_size()
        covers = self.finder_covers() + [(0, 0, sw, HUD_HEIGHT + 4)]
        font = theme.font("mini_gras")
        text, cost = self._mark_label(mark)
        # Ce que fait le clic, en tete (« Voir ») : ce n'est pas le repere.
        label = f"Voir le repère · {text}" + (f" · {cost}" if cost else "")
        lw = font.size(label)[0] + 30
        lh = font.get_height() + 8
        m = 6
        top, bottom, left, right = HUD_HEIGHT + m, sh - m, m, sw - m
        # La direction du lieu, vue de la bande (ou du milieu de l'ecran si
        # la bande est hors de l'ecran elle aussi).
        ox, oy = (bx, by) if (0 <= bx <= sw and HUD_HEIGHT <= by <= sh) else (sw / 2, (HUD_HEIGHT + sh) / 2)
        dx, dy = ex - ox, ey - oy
        if abs(dx) < 1e-6 and abs(dy) < 1e-6:
            dx, dy = 0.0, 1.0
        n = math.hypot(dx, dy)
        ux, uy = dx / n, dy / n
        # Le bord que le rayon touche en premier ; l'onglet s'y pose, sa
        # pointe (10 pixels) dedans.
        hits = []
        if uy > 1e-6:
            hits.append(((bottom - oy) / uy, "bas"))
        if uy < -1e-6:
            hits.append(((top - oy) / uy, "haut"))
        if ux > 1e-6:
            hits.append(((right - ox) / ux, "droite"))
        if ux < -1e-6:
            hits.append(((left - ox) / ux, "gauche"))
        t, side = min(hits)
        px, py = ox + ux * t, oy + uy * t

        def rect_at(c: float):
            # c : la position le long du bord (le centre de l'onglet).
            if side in ("bas", "haut"):
                x = int(max(left, min(right - lw, c - lw / 2)))
                y = bottom - lh - 10 if side == "bas" else top + 10
                return (x, int(y), lw, lh)
            y = int(max(top + 10, min(bottom - lh - 10, c - lh / 2)))
            x = right - lw - 10 if side == "droite" else left + 10
            return (int(x), y, lw, lh)

        def free(rect) -> bool:
            return not any(theme.overlap(rect, c) for c in covers) and not any(theme.overlap(rect, c) for c in (keep or ()))

        want, span = (px, sw) if side in ("bas", "haut") else (py, sh)
        rect = rect_at(want)
        if not free(rect):
            found = None
            for k in range(1, int(span // 12) + 1):
                for sign in (1, -1):
                    cand = rect_at(want + sign * k * 12)
                    if free(cand):
                        found = cand
                        break
                if found is not None:
                    break
            if found is None:
                self.advice_edge = None
                return
            rect = found
        x, y, w, h = rect
        theme.panel(self.screen, rect, "infobulle")
        pygame.draw.rect(self.screen, C.savoir, rect, 2, border_radius=6)
        self.screen.blit(theme.icon("zones", 14, C.savoir), (x + 8, y + (h - 14) // 2))
        self.screen.blit(font.render(label, True, C.os), (x + 26, y + (h - font.get_height()) // 2))
        # La grande pointe, hors de l'onglet, vers le vrai lieu.
        cx, cy = x + w / 2, y + h / 2
        if side == "bas":
            tip, base = (cx, y + h + 9), [(cx - 8, y + h + 1), (cx + 8, y + h + 1)]
        elif side == "haut":
            tip, base = (cx, y - 9), [(cx - 8, y - 1), (cx + 8, y - 1)]
        elif side == "droite":
            tip, base = (x + w + 9, cy), [(x + w + 1, cy - 8), (x + w + 1, cy + 8)]
        else:
            tip, base = (x - 9, cy), [(x - 1, cy - 8), (x - 1, cy + 8)]
        head = [tip] + base
        pygame.draw.polygon(self.screen, C.savoir, head)
        pygame.draw.polygon(self.screen, C.nuit, head, 1)
        grown = (min(x, int(tip[0]) - 1), min(y, int(tip[1]) - 1), 0, 0)
        grown = (grown[0], grown[1], max(x + w, int(tip[0]) + 1) - grown[0], max(y + h, int(tip[1]) + 1) - grown[1])
        # (cover_rects le compte ; pas dans self.cover : l'image d'apres, il
        # s'eviterait lui-meme et sauterait d'une place a l'autre.)
        self.advice_edge = (grown, mark["hex"])
        if keep is not None:
            keep.append(grown)
        mx, my = fenetres.pointer()
        if _contains(grown, mx, my):
            where = {"bas": "plus bas", "haut": "plus haut", "droite": "à droite", "gauche": "à gauche"}[side]
            self.advice_edge_tip = ([(f"Le repère du conseil est hors de l'écran, {where}.", C.os, "petit_gras"),
                                     ("Clic : la caméra y va ; un clic sur le repère y mène la bande.", C.lin, "mini")], grown)

    def _place_tags(self, tags: list, pawns: list, marching: dict | None = None) -> list:
        """Les nombres des jetons, poses (label_spot) : vos bandes et la bande
        choisie d'abord ; a droite du jeton, sinon a gauche, dessous, dessus ;
        une unite qui marche vers la droite (sa pointe, son chemin) : a gauche
        d'abord. Rend [(texte, centre x, centre y)] et les inscrit au tableau
        (label_board)."""
        out = []
        th = self.tiny.get_height()
        for text, bx, by, radius, bid, first in sorted(tags, key=lambda t: (not t[5], t[4])):
            tw = self.tiny.size(text)[0]
            right = (bx + radius + 4, by - th / 2)
            left = (bx - radius - 4 - tw, by - th / 2)
            go = (marching or {}).get(bid)
            if go is not None and go[0] > 0 and go[0] >= abs(go[1]) * 0.5:
                right, left = left, right
            spots = (
                right,
                left,
                (bx - tw / 2, by + radius + 2),
                (bx - tw / 2, by - radius - 2 - th - 8),
            )
            mine = next((rect for b, rect in pawns if b == bid), None)
            rect = self.label_spot(spots, tw, th, skip=mine, what=text)
            tag_rects = getattr(self, "tag_rects", None)
            if tag_rects is not None:
                tag_rects[bid] = (int(rect[0]), int(rect[1]), tw, th)
            out.append((text, rect[0] + tw / 2, rect[1] + th / 2))
        return out

    def label_spot(self, spots, tw: int, th: int, skip=None, avoid=(), what: str = "") -> tuple:
        """LA PLACE D'UNE ETIQUETTE DE LA CARTE : la premiere de `spots` (coins
        haut-gauche) dont le rectangle ne touche aucune etiquette ni aucun
        jeton deja au tableau (label_board ; sauf `skip`, son propre jeton),
        ni `avoid` ; aucune : la premiere. Elle s'inscrit au tableau."""
        board = [r for r in getattr(self, "label_board", ()) if r != skip] + list(avoid)
        pick = None
        for x, y in spots:
            rect = (int(x), int(y), int(tw), int(th))
            if not any(theme.overlap(rect, r) > 0 for r in board):
                pick = rect
                break
        if pick is None:
            x, y = spots[0]
            pick = (int(x), int(y), int(tw), int(th))
        if hasattr(self, "label_board"):
            self.label_board.append(pick)
            self.map_labels.append((what, pick))
        return pick

    def _route_label_place(self, size, ex: int, ey: int):
        """OU POSER "3 semaines" pres du but du chemin (2026-12-08, quatrieme
        tour : toujours a droite, il passait sous l'onglet Savoirs). A droite,
        a gauche, dessous ou dessus du but : la premiere place qui tient dans
        l'ecran sans toucher l'interface (la barre du haut, les onglets, la
        colonne de gauche, la fiche, les nouvelles, les panneaux :
        finder_covers) ; aucune : pas d'etiquette (le but, lui, reste)."""
        tw, th = size
        sw, sh = self.screen.get_size()
        avoid = self.finder_covers() + [(0, 0, sw, HUD_HEIGHT)]
        # LE BUT SOUS UNE DALLE A FENETRES (la fiche de la bande, une
        # nouvelle ; 2026-12-12, tour 8 ter, le testeur A : sous la fiche, on
        # ne voyait que le rond, pas « 2 sem. ») : son etiquette se pose a
        # cote de lui, sous la meme dalle ; la fenetre les montre ensemble.
        slabs = [(getattr(self, "band_hits", None) or {}).get("box")] + [t[0] for t in getattr(self, "toast_rects", ())]
        inside = [tuple(r) for r in slabs if r and r[2] > 0 and _contains(r, ex, ey)]
        if inside:
            avoid = [r for r in avoid if tuple(r) not in inside]
        spots = (
            (ex + 10, ey - 12 - th // 2),
            (ex - 10 - tw, ey - 12 - th // 2),
            (ex - tw // 2, ey + 11),
            (ex - tw // 2, ey - 14 - th),
            # Plus loin, quand des jetons et leurs nombres sont la.
            (ex + 10, ey + 6),
            (ex - 10 - tw, ey + 6),
            (ex + 10, ey - 18 - th),
            (ex - 10 - tw, ey - 18 - th),
            (ex - tw // 2, ey + 13 + th),
            (ex - tw // 2, ey - 16 - 2 * th),
        )
        # Ni sur un jeton ni sur une etiquette deja posee (label_board : les
        # nombres des bandes), puis inscrite au tableau.
        board = list(getattr(self, "label_board", ()))
        for x, y in spots:
            rect = (int(x), int(y), tw, th)
            if rect[0] < 2 or rect[1] < HUD_HEIGHT or rect[0] + tw > sw - 2 or rect[1] + th > sh - 2:
                continue
            if any(theme.overlap(rect, r) for r in avoid):
                continue
            if any(theme.overlap(rect, r) > 0 for r in board):
                continue
            if inside and any(0 < theme.overlap(rect, r) < tw * th for r in inside):
                # Sous la dalle, tout entiere dedans (sa fenetre la montre
                # entiere ; a cheval sur son bord, la fin se perdait).
                continue
            if hasattr(self, "label_board"):
                self.label_board.append(rect)
                self.map_labels.append(("chemin", rect))
            return rect
        return None

    def draw_menu(self) -> None:
        w, h = self.screen.get_size()
        theme.veil(self.screen, 160)
        layout = menu_layout(w, h)
        self.menu_hits = layout
        bx, by, bw, bh = layout["box"]
        theme.panel(self.screen, layout["box"], "pierre")
        logo = theme.font_file("sc-black", 40)
        img = logo.render("Kora", True, C.ocre)
        self.screen.blit(logo.render("Kora", True, C.nuit), (bx + (bw - img.get_width()) // 2 + 2, by + 14))
        self.screen.blit(img, (bx + (bw - img.get_width()) // 2, by + 12))
        theme.stroke(self.screen, bx + bw // 2 - 70, by + 64, 140, C.ocre, 3)
        theme.text(self.screen, f"version {__version__}", "mini", C.cendre, (bx + bw - 90, by + bh - 24))
        # Ouvert sous la souris immobile (Echap) : rien ne s'allume avant
        # qu'elle bouge (fenetres.pointer ; 2026-12-12, tour 8 quater).
        mx, my = fenetres.pointer()
        labels = dict(MENU_ITEMS)
        for key, rect in layout["items"].items():
            rank = "principal" if key == "reprendre" else "second"
            theme.button(self.screen, rect, labels[key], rank, True, _contains(rect, mx, my), role="bouton")

    def _draw_tab(self, rect, label: str, opened: bool, ready: bool = False, icon_key: str | None = None) -> None:
        """Une pastille du rail : l'icone, le nom en dessous. Ouverte : ocre ;
        a voir (un savoir a choisir, un clan qui s'en va) : elle respire."""
        tx, ty, tw, th = rect
        mx, my = pygame.mouse.get_pos()
        hover = _contains(rect, mx, my)
        if ready and not opened:
            theme.glow(self.screen, rect, C.braise, 0.4 + 0.6 * theme.pulse(pygame.time.get_ticks() / 1000.0))
        kind = "carte_choisie" if opened else ("carte_survol" if hover else "carte")
        theme.panel(self.screen, rect, kind)
        col = C.braise if (ready and not opened) else (C.ocre_jaune if opened else (C.os if hover else C.lin))
        isz = 24
        self.screen.blit(theme.icon(icon_key or "feu", isz, col), (tx + (tw - isz) // 2, ty + 6))
        f = theme.font("onglet")
        name = theme.fit(f, label, tw - 4)
        img = f.render(name, True, col)
        self.screen.blit(img, (tx + (tw - img.get_width()) // 2, ty + th - img.get_height() - 5))
        if name != label:
            theme.cut_at(self.screen, rect, label)
        if opened:
            # La pastille ouverte touche sa fenetre : un trait d'ocre a gauche.
            pygame.draw.line(self.screen, C.ocre, (tx, ty + 6), (tx, ty + th - 7), 3)

    def _draw_chip(self, rect, label: str, active: bool) -> None:
        mx, my = fenetres.pointer()
        head, hint = split_hint(label)
        theme.button(self.screen, rect, head, "second", True, _contains(rect, mx, my), key_hint=hint, role="bouton_petit", active=active)

    def draw_side(
        self,
        state: GameState,
        panel: str | None,
        log_filter: str = FILTER_ALL,
        log_newest: bool = True,
        tech_pick: str | None = None,
        ui: dict | None = None,
    ) -> None:
        ui = ui or {}
        w, h = self.screen.get_size()
        army = render_panels.army_ready(state)
        commerce = render_panels.commerce_ready(state)
        treasury = money.has_money(state, state.viewer)
        country = bool(laws.available(state, state.viewer))
        at_war = render_panels.wars_ready(state)
        decide = render_decisions.decisions_ready(self, state, ui)
        # La fiche du tutoriel ouverte sur l'arbre ou Peuples : sa colonne, a
        # part du panneau (render_tutoriel.panel_aside) ; ou, Peuples trop
        # etroit a cote d'elle, son bandeau au-dessus (panel_strip).
        # Peuples sans aucun peuple connu : une petite fenetre contre les
        # onglets (layout.panel_box, empty) ; la fiche du tutoriel reste a sa
        # place, ni colonne ni bandeau.
        empty = panel == "peuples" and not render_peuples.has_peoples(state)
        aside = 0 if empty else render_tutoriel.panel_aside(ui, w, panel)
        strip = 0 if empty else render_tutoriel.panel_strip(ui, w, panel)
        if panel == "savoirs" and ui.get("tech_cam") is None:
            # Premiere ouverture : la vue se pose sur la recherche en cours.
            ui["tech_cam"] = render_tech.focus_cam(state, w, h, aside=aside)
        layout = side_layout(
            w, h, panel=panel, era=ui.get("era", 0), army=army, commerce=commerce,
            tech_cam=ui.get("tech_cam"), tech_tab=ui.get("tech_tab", "arbre"), treasury=treasury, country=country,
            wars=at_war, decide=decide, tech_aside=aside if panel == "savoirs" else 0,
            peoples_aside=aside if panel == "peuples" else 0, peoples_strip=strip, peoples_empty=empty,
            content_h=render_panels.tribe_height(state) if panel == "tribu" else (journal_height(self, state, log_filter, log_newest) if panel == "journal" else None),
        )
        if panel:
            # La fenetre deplacable (fenetres.py) : la boite, ce qu'elle
            # contient, l'arbre ; pas le rail des onglets (fixe).
            layout = fenetres.place(self, f"panel:{panel}", layout, hit=lambda x, y: side_hit(self.side_hits, x, y), only=("box", "items", "tech"))
        if layout.get("tech") is not None:
            ui["tech_cam"] = layout["tech"]["cam"]
        self.side_hits = layout
        if panel == "savoirs":
            self.draw_savoirs(state, layout["tech"], tech_pick, ui)
        if panel == "tribu":
            render_panels.draw_tribe(self, state, layout, ui)
        elif panel == "peuples":
            render_peuples.draw_peoples(self, state, layout, ui)
        if panel == "journal":
            draw_journal(self, state, layout, log_filter, log_newest, ui)
        player = state.tribes.get(state.viewer)
        # UNE CHOSE, UN ENDROIT (2026-12-20) : un onglet ne brille plus pour ce
        # que l'ecran dit deja (un savoir a choisir : le bouton de la barre ;
        # une guerre, une solde, un clan qui part, un village agite : leur
        # alerte, qui mene au meme endroit). Il brille pour ce que rien
        # d'autre ne dit : une decision prete, une route, la base des nombres,
        # un clan qui n'obeit plus.
        said = {str(a["key"]).split(":")[0] for a in _objectifs.alertes(state)}
        tabs = layout["tabs"]
        self._draw_tab(tabs["savoirs"], "Savoirs", panel == "savoirs", False, "savoir")
        if player is not None and player.learning and player.learning in tech.TECHS:
            # Avancement du savoir en cours, en bas de la pastille.
            tx, ty, tw, th = tabs["savoirs"]
            done = render_tech.shown_study(state, player.id, player.learning)[0]
            theme.bar(self.screen, (tx + 8, ty + th - 6, tw - 16, 4), min(1.0, done), C.savoir)
        label = render_panels.tribe_tab_label(state)
        self._draw_tab(tabs["tribu"], label, panel == "tribu", render_panels.tribe_alert(state) and not said & {"part", "agite"}, "tribu" if label == "Tribu" else "village")
        self._draw_tab(tabs["peuples"], "Peuples", panel == "peuples", False, "peuples")
        if "decisions" in tabs:
            self._draw_tab(tabs["decisions"], "Décisions", bool(ui.get("decisions_open")), render_decisions.decisions_alert(self, state, ui), "couronne")
        if "guerres" in tabs:
            self._draw_tab(tabs["guerres"], "Guerre", bool(ui.get("wars_open")), False, "combat")
        if "commerce" in tabs:
            self._draw_tab(tabs["commerce"], "Commerce", bool(ui.get("trade_open")), render_panels.commerce_alert(state), "commerce")
        if "tresor" in tabs:
            self._draw_tab(tabs["tresor"], "Trésor", bool(ui.get("treasury_open")), False, "tresor")
        if "pays" in tabs:
            tribe_ = state.tribes.get(state.viewer)
            waiting = tribe_ is not None and laws.known(state, state.viewer, "base") and not tribe_.base
            self._draw_tab(tabs["pays"], "Pays", bool(ui.get("country_open")), waiting, "balance")
        self._draw_tab(tabs["journal"], "Journal", panel == "journal", False, "journal")

    _TECH_COLORS = {
        "connu": ((58, 50, 30), (217, 164, 65), (239, 228, 204)),
        "en_cours": ((86, 50, 26), (242, 160, 61), (239, 228, 204)),
        "disponible": ((30, 58, 54), (157, 191, 110), (239, 228, 204)),
        "attente": ((36, 27, 21), (111, 88, 67), (194, 177, 148)),
        "verrouille": ((27, 21, 16), (73, 54, 38), (130, 113, 96)),
    }
    # (fond des rangees, bande de l'age, couleur du marqueur et du nom)
    _ERA_COLORS = (
        ((21, 20, 18), (30, 28, 24), (214, 186, 120)),
        ((24, 19, 14), (50, 38, 29), (150, 206, 120)),
    )
    _TECH_LEGEND = (
        ("connu", "connu"),
        ("en_cours", "en cours"),
        ("disponible", "disponible"),
        ("attente", "pas encore"),
        ("verrouille", "verrouille"),
    )

    def _draw_tech_legend(self, right: int, y: int) -> None:
        x = right
        for key, label in reversed(self._TECH_LEGEND):
            fill, edge, _text = self._TECH_COLORS[key]
            surf = self.tiny.render(label, True, edge)
            x -= surf.get_width()
            self.screen.blit(surf, (x, y))
            x -= 16
            pygame.draw.rect(self.screen, fill, (x, y + 1, 12, 11), border_radius=2)
            pygame.draw.rect(self.screen, edge, (x, y + 1, 12, 11), 1, border_radius=2)
            x -= 12

    def _wrap_px(self, font, text: str, width: int) -> list[str]:
        """Coupe un texte en lignes qui tiennent dans `width` pixels."""
        words = text.split(" ")
        lines: list[str] = []
        cur = ""
        for word in words:
            trial = f"{cur} {word}" if cur else word
            if cur and font.size(trial)[0] > width:
                lines.append(cur)
                cur = word
            else:
                cur = trial
        if cur:
            lines.append(cur)
        return lines or [""]

    _DETAIL_COLORS = {
        "titre": (239, 228, 204),
        "texte": (196, 196, 190),
        "effet": (170, 214, 160),
        "ok": (150, 200, 140),
        "manque": (220, 150, 120),
        "note": (175, 159, 136),
    }

    def draw_savoirs(self, state: GameState, lay: dict, pick: str | None, ui: dict | None = None) -> None:
        # Ecran des savoirs a la maniere de Victoria 3 : voir render_tech.py.
        render_tech.draw(self, state, lay, pick, ui)

    def _fit(self, font, text: str, width: int) -> str:
        return theme.fit(font, text, width)

    def draw_toasts(self, toasts: list, top: int = 0) -> None:
        """Les nouvelles : en bas a droite, dans un bloc invisible
        (toast_box) ; deux au plus (partie.MAX_TOASTS), UNE LIGNE chacune
        (2026-12-20 : « on dirait un site couvert de pub » ; avant, jusqu'a
        dix lignes) : la premiere de ses formes qui tient (nouvelles.forms),
        le texte entier dans sa bulle. La reponse a un geste du joueur
        (Play.toast, sans formes) : deux lignes au plus. La plus recente en
        bas. Un clic sur une nouvelle situee y emmene ; sur une nouvelle qui
        porte une action (un savoir : l'arbre), il la fait. Chacune s'efface
        a la fin de sa vie ("life", 4 secondes sinon)."""
        self.toast_hits = []
        self.toast_rects = []
        self.toasts_held = False
        w, h = self.screen.get_size()
        side = getattr(self, "side_hits", {}) or {}
        card = (getattr(self, "band_hits", {}) or {}).get("box")
        panel = side.get("box") if side.get("box", (0, 0, 0, 0))[2] else None
        if panel is not None and not theme.overlap(toast_box(w, h, None, card), panel):
            # Le panneau deplace (fenetres.py) ne couvre plus le coin des
            # nouvelles : elles y reviennent (2026-12-09).
            panel = None
        bx, by, bw, bh = toast_box(w, h, panel, card)
        f = theme.font("petit")
        line_h = f.get_linesize()
        shown = []
        for toast in toasts:
            age = float(toast.get("age", 0.0))
            life = float(toast.get("life", 4.0))
            fade = 1.0 if age < life - 1.0 else max(0.0, life - age)
            if fade <= 0:
                continue
            placed = toast.get("hex") is not None or bool(toast.get("action"))
            text_w = bw - 52 - (22 if placed else 0)
            text = str(toast.get("text", ""))
            forms = toast.get("forms") or ()
            lines_max = 1 if forms else TOAST_LINES
            if forms:
                # SES FORMES, LA PREMIERE QUI TIENT (2026-12-12, le testeur de
                # non-regression 2 : « Disette : Nemaemae, −13 en hiver ;
                # Nearsen, −11… ») : nouvelles.forms ; jamais un mot coupe
                # tant qu'une forme tient ; sans « le clan de » au besoin.
                tries = list(forms) + [_situations.short_who(s) for s in forms]
                text = next((s for s in tries if f.size(s)[0] <= text_w), tries[-1])
            # Les lignes d'une nouvelle, gardees (une memoire bornee) : la
            # couper a chaque image coutait, le jeu tournant, plus que tout
            # le reste de ce qu'elle dessine.
            wrap_key = ("nouvelle", text, text_w, f, lines_max)
            lines = self._wrap_memo.get(wrap_key)
            if lines is None:
                lines = theme.wrap(f, text, text_w)
                if len(lines) > lines_max:
                    lines = lines[: lines_max - 1] + [theme.fit(f, lines[lines_max - 1] + " " + " ".join(lines[lines_max:]), text_w)]
                self._memo(wrap_key, lines)
            th = 12 + line_h * len(lines)
            shown.append((toast, age, fade, placed, lines, th))
        # LA DALLE QUI ARRIVE NE SORT JAMAIS DU BLOC (2026-12-08, cinquieme
        # tour, le testeur : Tribu ou le journal ouvert, une nouvelle coupee
        # sous le bord du panneau) : elle glisse depuis le bord droit du bloc,
        # coupee a ce bord ; et son glissement a sa propre horloge ("seen",
        # partie.Play : elle avance en pause, quand l'age des nouvelles
        # s'arrete), sinon une nouvelle venue juste avant une pause restait a
        # mi-chemin, debordant du bloc.
        # NI PLACE NI REGARD (2026-12-08, cinquieme tour) : un panneau qui
        # prend l'ecran (Savoirs, Peuples) ne laisse pas de bloc (toast_box :
        # largeur nulle ; avant, les nouvelles passaient hors de l'ecran, a
        # gauche), un grand ecran ouvert (screens.py) le couvre, un bloc
        # petit (sous un panneau) n'en tient qu'une ou deux : celles qui ne
        # se dessinent pas ATTENDENT ("toast_waiting" : partie.Play ne les
        # vieillit pas) et viennent quand la place se libere.
        boxr = pygame.Rect(bx, by, bw, bh)
        big = [(getattr(self, s.hits, None) or {}).get("box") for s in screens.SCREENS]
        self.toast_waiting = [s[0] for s in shown]
        if bw <= 0 or bh <= 0 or any(b and b[2] and boxr.colliderect(b) for b in big):
            return
        clip = self.screen.get_clip()
        # VOS BANDES SOUS LES NOUVELLES (2026-12-11, tour 8 bis, le testeur A :
        # une nouvelle cachait sa bande) : depuis le 2026-12-12 (tour 8
        # quater), plus de fenetre percee dans la nouvelle (elle cachait ses
        # mots, « querelle ») : un onglet a son bord (draw_under_tabs).
        self.screen.set_clip(pygame.Rect(bx - 6, by - 6, bw + 12, bh + 12).clip(clip))
        # LA PILE NE SE RESSERRE PAS SOUS LA SOURIS (2026-12-08, cinquieme
        # tour, le testeur : un clic vise sur "Un savoir est à votre portée"
        # est tombe sur "Risque : la disette", descendue a sa place) : tenue
        # (layout.StackHold), une nouvelle qui part laisse sa place vide.
        # Celles qui ne tiennent pas dans le bloc attendent (toast_waiting).
        hold = self.__dict__.get("_news_hold")
        if hold is None:
            hold = self.__dict__["_news_hold"] = StackHold("bottom")
        now = getattr(self, "ui_now", None)
        if now is None:
            now = pygame.time.get_ticks() / 1000.0
        held = hold.held(now, fenetres.pointer())
        order = {id(item[0]): item for item in shown}
        kept = {}
        bottom = by + bh
        items = [(id(item[0]), item[5] + 6) for item in reversed(shown)]
        spots = hold.place(items, held)

        def lost(where):
            return sum(1 for key, d in where if bottom - d - order[key][5] < by)

        if held and lost(spots) > lost(hold.place(items, False)):
            # Tenue, la pile monterait hors de son bloc (la souris posee
            # longtemps sur ses places vides, les nouvelles qui arrivent vont
            # au bout) : plutot que d'en perdre, elle se resserre.
            spots = hold.place(items, False)
        for key, d in spots:
            toast, age, fade, placed, lines, th = order[key]
            y = bottom - d - th
            if y < by:
                continue
            # ELLE S'ECLAIRE A SA PLACE (2026-12-12, tour 8 ter, le testeur B :
            # glissant depuis le bord droit du bloc, coupee a ce bord, son
            # cadre droit manquait et son texte semblait deborder de sa
            # boite) : plus de glissement, elle vient en 0,25 s (son horloge
            # "seen", qui avance en pause).
            slide = 0
            come = min(1.0, max(0.0, float(toast.get("seen", age))) / 0.25)
            kind = toast.get("kind") or ("combat" if toast.get("combat") else "survie")
            layer = self._toast_card(f, lines, kind, placed, bw, th)
            cw = layer.get_width() - 12
            x = bx + bw - cw + slide
            layer.set_alpha(int(255 * fade * (0.35 + 0.65 * come)))
            self.screen.blit(layer, (x - 6, y - 3))
            tip = str(toast.get("tip") or "")
            full = str(toast.get("text", ""))
            if lines and (lines[-1].endswith("…") or (toast.get("forms") and lines[0] != full)):
                # La ligne entiere, puis le detail : une phrase finie avant
                # l'autre (2026-12-12, le testeur de non-regression 2 : « −11
                # en hiver Le clan de Nemaemae : … », le point manquait).
                theme.cut_at(self.screen, (x, y, cw, th), sentence_then(full, tip))
            elif tip:
                theme.cut_at(self.screen, (x, y, cw, th), tip)
            # Ce qui se voit (coupe au bord du bloc pendant qu'elle glisse) :
            # c'est la que la souris la trouve.
            seen = (x, y, max(0, min(cw, bx + bw - x)), th)
            self.cover.append(seen)
            self.toast_rects.append((seen, toast, lines))
            if placed:
                self.toast_hits.append((seen, toast))
            kept[key] = ((x - slide, y, cw, th), d)
        hold.keep(kept, now)
        # La pile tenue (la souris dessus, ou il y a un instant) : ses
        # nouvelles ne partent pas (partie.Play : leur age s'arrete avant
        # l'effacement) ; plus de trou sous la souris (le testeur B).
        self.toasts_held = bool(held)
        self.screen.set_clip(clip)
        drawn = {id(t) for _r, t, _l in self.toast_rects}
        self.toast_waiting = [t for t in self.toast_waiting if id(t) not in drawn]

    def vacated(self, now: float) -> list:
        """Ce que la colonne de gauche et les nouvelles ont quitte il y a un
        instant (layout.StackHold : une chose partie, ou la pile resserree) :
        un clic sur la carte du monde la ne donne pas d'ordre (Play.ghost_click)."""
        out = []
        for name in ("_column_hold", "_news_hold"):
            hold = self.__dict__.get(name)
            if hold is not None:
                out.extend(hold.vacated(now))
        return out

    def _toast_card(self, f, lines, kind, placed, bw, th) -> pygame.Surface:
        """La dalle d'une nouvelle (son fond, son icone, ses lignes), faite une
        fois et gardee (une memoire bornee) : chaque image ne fait que la
        poser, avec son opacite."""
        key = (tuple(lines), kind, placed, bw, th, f)
        memo = self._toast_memo
        layer = memo.get(key)
        if layer is not None:
            return layer
        line_h = f.get_linesize()
        tw = max(f.size(line)[0] for line in lines)
        cw = min(bw, tw + 52 + (22 if placed else 0))
        layer = pygame.Surface((cw + 12, th + 6), pygame.SRCALPHA)
        theme.panel(layer, (6, 3, cw, th), "toast")
        col = C.mauvais if kind == "combat" else C.ocre_jaune
        layer.blit(theme.icon(KIND_ICONS.get(kind, "feu"), 18, col), (16, 9))
        for k, line in enumerate(lines):
            layer.blit(f.render(line, True, C.os), (42, 8 + k * line_h))
        if placed:
            layer.blit(theme.icon("voir", 16, C.lin), (cw - 18, 9))
        while len(memo) >= 16:
            memo.pop(next(iter(memo)))
        memo[key] = layer
        return layer

    def draw_attack_preview(self, preview: dict) -> None:
        """Avant l'attaque (orders.attack_preview) : une fiche a cote de la
        souris ; le rapport en tete, en couleur ; ce qui l'empeche en rouge."""
        mx, my = fenetres.pointer()
        lines = preview_rows(preview, theme.detail())
        # Jamais sur l'etranger vise (la souris), ni sur vos bandes, ni sur
        # les panneaux s'il y a mieux (la meme regle que la fiche d'une case).
        shun = self.cover_rects()
        self.hover_rect = theme.tooltip(
            self.screen, lines, mx + 18, my + 18, 430 if theme.detail() else 330, near=(mx, my), shun=shun,
            keep=getattr(self, "keep_rects", ()), top=HUD_HEIGHT + 8, hard=self.hard_rects(), most=None,
        )

    def draw_engine(self, rows: list) -> None:
        """La fiche du moteur (F3, partie.Play.engine_lines). EN BAS, AU MILIEU
        (2026-12-12, tour 8 ter, les deux testeurs : posee en haut au milieu,
        sous la barre, la bulle d'un bouton de vitesse la couvrait, et elle
        couvrait le titre de Tribu) : la ou les bulles de la barre ne
        s'ouvrent pas, a droite de la fiche de la bande et de la fiche
        epinglee d'un lieu, a gauche des nouvelles ; sans place la, en haut."""
        tones = {"alerte": C.alerte, "note": C.lin, "": C.os, "titre": C.os}
        lines = [(text, tones.get(tone, C.os), "petit_gras" if tone == "titre" else "petit") for text, tone in rows]
        sw, sh = self.screen.get_size()
        left = CARD_LEFT_MIN
        for r in ((getattr(self, "band_hits", None) or {}).get("box"), getattr(self, "pin_rect", None)):
            if r and r[2] > 0:
                left = max(left, r[0] + r[2] + 10)
        right = sw - TAB_W - 24 - TOAST_W
        # NI SUR UN PANNEAU OUVERT (2026-12-12, tour 8 quater, le testeur B :
        # F3 posee sur l'arbre des savoirs cachait « CE QU'IL DEMANDE ») :
        # sa place d'abord (en bas, au milieu), puis en haut au milieu, puis
        # a gauche ou a droite du panneau ; la premiere qui ne couvre ni un
        # panneau, ni une fiche, ni les nouvelles. Aucune (l'arbre couvre
        # tout l'ecran) : dans le coin bas gauche de la toile de l'arbre, qui
        # se glisse, jamais sur le detail du savoir ; sinon elle se tait (F3
        # revient quand le panneau se ferme).
        tw, th = theme.tip_size(lines, 360)
        x = max(left, min(sw // 2 - 180, right - 360))
        spots = []
        if x + 360 <= right + 8:
            spots.append((x, sh - th - 4))
        spots.append((sw // 2 - tw // 2, HUD_HEIGHT + 10))
        panels = self.panel_rects()
        for p in panels:
            spots += [(p[0] - tw - 10, sh - th - 4), (p[0] - tw - 10, HUD_HEIGHT + 10), (p[0] + p[2] + 10, sh - th - 4)]
        busy = panels + self.hard_rects() + [tuple(t[0]) for t in (getattr(self, "toast_rects", None) or ())]
        busy += [r for r in (getattr(self, "pin_rect", None), getattr(self, "goal_box", None)) if r]
        rail = fenetres.right_edge(self)
        for ex, ey in spots:
            box = (int(ex), int(ey), tw, th)
            if ex < 4 or ey < HUD_HEIGHT + 4 or ex + tw > (rail if rail is not None else sw) - 4 or ey + th > sh - 2:
                continue
            if any(theme.overlap(box, b) for b in busy if b and len(b) == 4):
                continue
            self.engine_box = theme.tooltip(self.screen, lines, box[0], box[1], 360, most=None)
            return
        # La toile de l'arbre (render_tech : lay["view"], a l'ecran).
        view = ((getattr(self, "side_hits", None) or {}).get("tech") or {}).get("view")
        if view and view[2] >= tw + 16 and view[3] >= th + 16:
            self.engine_box = theme.tooltip(self.screen, lines, view[0] + 8, view[1] + view[3] - th - 8, 360, most=None)
            return
        self.engine_box = None

    def draw_inspect(self, hover_info: dict | None, pin_info: dict | None) -> None:
        """La fiche d'une case : au survol (pres de la souris, INSPECT_MAX_W au
        plus) et epinglee (en bas a gauche)."""
        w, h = self.screen.get_size()
        self.pin_rect = None
        if pin_info:
            pin_lines = self._wrapped(self._inspect_lines(pin_info), 270)
            # Une ligne de plus : comment l'oter (2026-12-03, deux testeurs :
            # l'encadre restait en bas a gauche sans dire pourquoi).
            ph = 18 + 24 + 18 * max(0, len(pin_lines) - 1) + 20
            card = (getattr(self, "band_hits", None) or {}).get("box")
            if card and card[2] > 0 and card[0] < CARD_LEFT_MIN:
                # La fiche de la bande a sa place (en bas a gauche, huitieme
                # tour) : la fiche du lieu a sa droite, leurs bas alignes.
                rect = (card[0] + card[2] + 10, card[1] + card[3] - ph, 270, ph)
                # NI SUR VOS BANDES (2026-12-12, tour 8 quater, le testeur B :
                # « Voir » d'une ligne du Journal epinglait le lieu a cote de
                # la fiche, sur deux de ses trois bandes) : elle glisse vers la
                # droite, le long du bas, jusqu'a la premiere place qui n'en
                # cache aucune (ni les nouvelles) ; aucune : sa place.
                mine = [k for k in (getattr(self, "keep_rects", None) or ()) if k and len(k) == 4]
                if any(theme.overlap(rect, k) for k in mine):
                    rail = fenetres.right_edge(self)
                    busy = mine + [tuple(t[0]) for t in (getattr(self, "toast_rects", None) or ())] + self.panel_rects()
                    for dx in range(20, w, 20):
                        cand = (rect[0] + dx, rect[1], rect[2], rect[3])
                        if cand[0] + cand[2] > (rail if rail is not None else w) - 6:
                            break
                        if not any(theme.overlap(cand, k) for k in busy):
                            rect = cand
                            break
            else:
                rect = (12, h - ph - 12 - MAP_BUTTON_H - 10, 270, ph)
                # Le bas de la colonne de gauche (render_objectifs) : au-dessus.
                self.left_floor = min(getattr(self, "left_floor", h), h - ph - 12 - MAP_BUTTON_H - 18)
            self._draw_inspect_card(pin_info, *rect, pinned=True)
            self._draw_pin_close(rect)
            self.cover.append(rect)
            self.pin_rect = rect
        # La fiche de survol se dessine plus tard (draw_hover), par-dessus
        # les fiches de la carte.
        self._hover_card = None
        if not self.hover_ready() or not hover_info:
            return
        if pin_info is not None and hover_info.get("hex") == pin_info.get("hex"):
            return
        mx, my = pygame.mouse.get_pos()
        if theme.detail():
            self._hover_card = (hover_info, mx, my, *self._full_card_size(hover_info))
            return
        self._hover_card = (hover_info, mx, my, *self._short_card(hover_info))

    def _short_card(self, info, at=None) -> tuple[int, int]:
        """La bulle courte d'un lieu (sim.hover_lines) : deux ou trois lignes,
        ce que couterait d'y aller en deux pastilles, « Alt : détail » au bout
        de la derniere. Sa taille (largeur, hauteur) ; at (x, y) : dessinee
        la."""
        title, *rest = hover_lines(info)
        chips = hover_chips(info.get("go"))
        f0, f1 = theme.font("petit_gras"), theme.font("mini")
        tail = f1.size(HOVER_MORE)[0]
        widths = [f0.size(title)[0]] + [f1.size(line)[0] for line in rest]
        if chips:
            widths.append(sum(theme.font("mini_gras").size(label)[0] + 36 for _i, label, _t in chips) - 6)
        if len(widths) == 1:
            # Le sol seul, rien ni personne : le renvoi sous lui.
            widths.append(-14)
        widths[-1] += tail + 14
        w = min(INSPECT_MAX_W, max(widths) + 22)
        h = 12 + 19 + 17 * len(rest) + (22 if chips else 0) + (17 if len(rest) + len(chips) == 0 else 0)
        if at is None:
            return w, h
        x, y = at
        theme.panel(self.screen, (x, y, w, h), "infobulle")
        theme.text(self.screen, title, "petit_gras", C.os, (x + 11, y + 6), w - 18)
        yy = y + 6 + 19
        for k, line in enumerate(rest):
            last = k == len(rest) - 1 and not chips
            theme.text(self.screen, line, "mini", C.lin, (x + 11, yy), w - 22 - (tail + 10 if last else 0))
            yy += 17
        if chips:
            draw_chips(self.screen, chips, x + 11, yy + 1, w - 22 - tail - 8)
            yy += 22
        theme.text(self.screen, HOVER_MORE, "mini", C.eteint, (x + w - 11 - tail, y + h - 6 - 17))
        return w, h

    def hover_ready(self) -> bool:
        """LA BULLE DU SOL ATTEND QUE LA SOURIS SE POSE (2026-12-20 : elle
        s'ouvrait sous chaque pas de la souris) : HOVER_REST secondes sans
        bouger de plus de HOVER_STILL pixels ; elle s'en va des que la souris
        repart. Jamais pendant un geste de la camera (la main tient la carte).
        Alt tenu : tout de suite, et elle suit."""
        mouse = pygame.mouse.get_pos()
        now = getattr(self, "ui_now", None)
        if now is None:
            now = time.perf_counter()
        at = self._hover_mouse
        if self.camera_busy or at is None or abs(mouse[0] - at[0]) + abs(mouse[1] - at[1]) > HOVER_STILL:
            self._hover_mouse, self._hover_since = mouse, now
        if self.camera_busy:
            return False
        return theme.detail() or now - self._hover_since >= HOVER_REST

    def _full_card_size(self, info) -> tuple[int, int]:
        """La taille de la bulle entiere d'un lieu (Alt tenu)."""
        lines = self._inspect_lines(info)
        f0, f1 = theme.font("h3"), theme.font("petit")
        # Elle ne s'elargit pas au-dela d'INSPECT_MAX_W : une ligne trop longue
        # passe a la ligne.
        key = ("largeur", tuple(lines), f0, f1)
        tw = self._wrap_memo.get(key)
        if tw is None:
            tw = min(INSPECT_MAX_W, max([f0.size(lines[0])[0]] + [f1.size(line)[0] for line in lines[1:]]) + 30)
            self._memo(key, tw)
        th = 18 + 24 + 18 * max(0, len(self._wrapped(lines, tw)) - 1)
        go = info.get("go")
        if go:
            # CE QUE COUTERAIT D'Y ALLER (objectifs.march_chips) : une rangee
            # de pastilles sous le titre ; elles passent a la ligne plutot que
            # de se couper (2026-12-11, tour 8 bis, le testeur A : « campem… »).
            fg = theme.font("mini_gras")
            head_w = fg.size(info.get("go_head", "Y aller"))[0] + 10
            chips_w = head_w + sum(fg.size(label)[0] + 36 for _i, label, _t in go)
            tw = max(tw, min(INSPECT_MAX_W + 120, chips_w + 30))
            th += 24 + 22 * (len(chip_rows(go, tw - 28 - head_w)) - 1)
        return tw, th

    def _draw_pin_close(self, rect) -> None:
        """La croix de la fiche epinglee, et ce qui l'ote (un clic, Echap)."""
        x, y, w, h = rect
        cx, cy = x + w - 16, y + 15
        pygame.draw.line(self.screen, C.cendre, (cx - 5, cy - 5), (cx + 5, cy + 5), 2)
        pygame.draw.line(self.screen, C.cendre, (cx + 5, cy - 5), (cx - 5, cy + 5), 2)
        theme.text(self.screen, "Épinglée · un clic ou Échap l'ôte", "mini", C.cendre, (x + 14, y + h - 22), w - 26)

    def hover_place(self, mx: int, my: int, tw: int, th: int) -> tuple[int, int]:
        """La place de la fiche d'une case pres de la souris : jamais sur
        elle, ni sur vos bandes (keep_rects), ni sur les panneaux poses sur
        la carte s'il y a mieux (cover_rects, le panneau lateral ouvert)
        (theme.place_near ; 2026-12-03)."""
        w, h = self.screen.get_size()
        shun = self.cover_rects() + self.panel_rects()
        side = getattr(self, "side_hits", None) or {}
        shun.extend((side.get("tabs") or {}).values())
        shun.extend(r for r in (side.get("tab_savoirs"), side.get("tab_journal")) if r)
        return theme.place_near(tw, th, mx, my, w, h, shun, getattr(self, "keep_rects", ()), HUD_HEIGHT + 8, self.hard_rects(), theme.MAP_CARD_BOTTOM)

    def hard_rects(self) -> list:
        """Ce qu'une fiche de la carte ne couvre JAMAIS s'il y a une place
        libre (theme.place_near, hard ; 2026-12-08, troisieme tour : la fiche
        d'un lieu recouvrait la fiche de la bande et celle du tutoriel) : la
        fiche de la bande, la fiche du tutoriel, les panneaux ouverts. ET LA
        COLONNE DE GAUCHE (2026-12-12, tour 8 quater, le testeur A : la souris
        posee la ou une alerte venait de partir, la bulle du lieu s'ouvrait sur
        les alertes restantes ; elles n'etaient qu'a eviter « s'il y a
        mieux », apres vos bandes) : le chemin du premier village, les
        alertes, les cartes en attente."""
        rects = [(getattr(self, "band_hits", None) or {}).get("box"), (getattr(self, "tuto_hits", None) or {}).get("box")]
        rects.append(getattr(self, "goal_box", None))
        rects.extend(rect for rect, _act in (getattr(self, "alert_hits", None) or ()))
        rects.extend(rect for key, rect in (getattr(self, "event_hits", None) or {}).items() if isinstance(key, int))
        return [r for r in rects if r and len(r) == 4 and r[2] > 0] + self.panel_rects()

    def panel_rects(self) -> list:
        """Les panneaux ouverts qui cachent la carte : le panneau lateral
        (l'arbre des savoirs, la tribu, les peuples, le journal) et le grand
        ecran ouvert. La fiche d'un lieu ne se pose JAMAIS dessus (draw_hover ;
        2026-12-04 : la souris dans la mince marge de l'arbre ouvrait la fiche
        "Vallee" par-dessus la fiche du savoir)."""
        out = []
        side = getattr(self, "side_hits", None) or {}
        if side.get("panel") and side.get("box"):
            out.append(side["box"])
        for s in screens.SCREENS:
            box = (getattr(self, s.hits, None) or {}).get("box")
            if box:
                out.append(box)
        return [r for r in out if r and len(r) == 4 and r[2] > 0]

    def draw_hover(self) -> None:
        """La fiche de survol d'une case, par-dessus la fiche de la bande, la
        colonne de gauche et les bandeaux : jamais dessous, illisible
        (2026-12-02, le testeur) ; placee ICI, quand tout ce qu'elle doit
        eviter est pose (hover_place : 2026-12-03, elle cachait la colonne
        Attachement de la bande, puis la bande apres un glisser). Puis la
        fiche du rapport de force, au survol d'un etranger."""
        self.hover_rect = None
        card = self._hover_card
        if card is not None:
            info, mx, my, tw, th = card
            tx, ty = self.hover_place(mx, my, tw, th)
            # Un panneau ouvert ne laisse pas de place (l'arbre des savoirs
            # couvre l'ecran) : pas de fiche, plutot qu'une fiche sur lui.
            if not any(theme.overlap((tx, ty, tw, th), r) for r in self.panel_rects()):
                self.hover_rect = (tx, ty, tw, th)
                if theme.detail():
                    self._draw_inspect_card(info, tx, ty, tw, th, pinned=False)
                else:
                    self._short_card(info, (tx, ty))
        preview = getattr(self, "_attack_preview", None)
        if preview and self.hover_ready():
            self.draw_attack_preview(preview)

    def _inspect_lines(self, info: dict) -> list[str]:
        """Le detail d'un lieu (sim.inspect_lines), sans la saison quand la
        barre dit la meme (2026-12-20 : une chose, un endroit)."""
        lines = inspect_lines(info)
        shown = ((getattr(self, "hud_hits", None) or {}).get("season_shown") or (None,))[0]
        same = f"Saison : {info['season_fr']}" if shown is not None and info.get("season") == shown else None
        return [line for line in lines if line != same]

    def _wrapped(self, lines: list[str], width: int) -> list[str]:
        """Le titre, puis chaque ligne coupee a la largeur de la fiche
        (garde : les memes lignes se coupent pareil ; ne pas modifier)."""
        font = theme.font("petit")
        key = (tuple(lines), width, font)
        out = self._wrap_memo.get(key)
        if out is None:
            out = lines[:1]
            for line in lines[1:]:
                out += theme.wrap(font, line, width - 26)
            self._memo(key, out)
        return out

    def _memo(self, key, value) -> None:
        """Une memoire bornee par sa taille (la plus ancienne s'en va)."""
        memo = self._wrap_memo
        while len(memo) >= 64:
            memo.pop(next(iter(memo)))
        memo[key] = value

    def _draw_inspect_card(self, info: dict, x: int, y: int, bw: int, bh: int, pinned: bool) -> None:
        theme.panel(self.screen, (x, y, bw, bh), "peau" if pinned else "infobulle")
        lines = self._wrapped(self._inspect_lines(info), bw)
        yy = y + 9
        for i, line in enumerate(lines):
            if i == 0:
                theme.text(self.screen, line, "h3", C.os, (x + 14, yy), bw - 26)
                yy += 24
                if info.get("go") and not pinned:
                    # "Une moitie" sur le repere d'un conseil de scinder
                    # (objectifs.advice_chips : ce que le conseil promet).
                    lw = theme.text(self.screen, info.get("go_head", "Y aller"), "mini_gras", C.cendre, (x + 14, yy + 2), 90)
                    for k, row in enumerate(chip_rows(info["go"], bw - 38 - lw)):
                        yy += 22 if k else 0
                        draw_chips(self.screen, row, x + 14 + lw + 10, yy, bw - 38 - lw)
                    yy += 24
            else:
                theme.text(self.screen, line, "petit", C.lin, (x + 14, yy), bw - 26)
                yy += 18

    def _draw_time(self, clock, layout: dict, mx: int, my: int):
        """LE TEMPS (2026-12-04, les testeurs : "en vitesse 5, les cinq
        pastilles s'allument, on ne voit pas laquelle est active" ; "on ne
        voit pas que c'est en pause"). La vitesse choisie se distingue seule :
        en marche, son bouton est plein (orange), les autres eteints ; en
        pause, elle reste marquee (cuir chaud, bord ocre : celle qui
        reprendra) et une etiquette "En pause", DANS la barre a droite des
        vitesses, qu'un clic (ou Espace) relance. Ce qui est dessine est note
        dans layout (shown : la vitesse et son rang ; pause_tag : l'etiquette ;
        time_end : le bord droit du temps), pour les essais.
        Rend la fiche du bouton survole (comme celle d'un compte)."""
        paused = clock.paused
        pause = layout["pause"]
        over_pause = _contains(pause, mx, my)
        # En pause, une vitesse relance (partie.SPEED_RESUMES).
        resumes = bool(getattr(self, "speed_resumes", True))
        theme.icon_button(self.screen, pause, "jouer" if paused else "pause", True, over_pause, active=paused)
        shown = {}
        tips = None
        per_s = WEEKS_PER_SECOND
        # Le pas que tient chaque vitesse ici (sim.TickRunner.pace : None en
        # reseau) et le cout d'une semaine : la raison quand il manque.
        pace, cost = getattr(self, "speed_pace", None) or ({}, 0.0)
        layout["pace"] = {}
        for n, rect in layout["speeds"].items():
            chosen = n == clock.speed
            over = _contains(rect, mx, my)
            rank = "principal" if chosen and not paused else "second"
            theme.button(self.screen, rect, str(n), rank, True, over, role="petit_gras", active=chosen and paused)
            shown[n] = "active" if chosen and not paused else ("choisie" if chosen else "")
            got = pace.get(n)
            short = got is not None and got < SPEED_HELD * per_s.get(n, 0)
            if chosen:
                # Un trait sous la vitesse choisie, en marche comme en pause.
                # En marche, une jauge : plein, la vitesse tient son pas ; en
                # partie, ce qu'elle en tient ici (le reste, eteint).
                x, y, w, h = rect
                x0, x1, ly = x + 5, x + w - 6, y + h + 2
                if paused or not short:
                    pygame.draw.line(self.screen, C.braise if not paused else C.ocre_jaune, (x0, ly), (x1, ly), 2)
                else:
                    cut = x0 + max(2, round((x1 - x0) * got / per_s[n]))
                    pygame.draw.line(self.screen, C.eteint, (x0, ly), (x1, ly), 2)
                    pygame.draw.line(self.screen, C.braise, (x0, ly), (cut, ly), 2)
                    layout["pace"][n] = (got, cut - x0, x1 - x0)
            if over:
                weeks = per_s.get(n, 0)
                # LE MEME NOMBRE QUE F3 (clock.pace_shown ; 2026-12-12, tour 8 ter).
                held = pace_shown(got, n)
                rate, why = [(f"{weeks} semaines par seconde", C.lin, "mini")], []
                if short:
                    # LE PAS QU'ELLE NE TIENT PAS, ET POURQUOI (2026-12-11).
                    rate = [(f"Ici, environ {_pace_text(held)} par seconde ({weeks} voulues)", C.alerte, "mini")]
                    why = [(f"Une semaine demande {cost:.0f} ms de calcul : l'image reste fluide, le temps va à ce pas.", C.cendre, "mini")]
                elif held < weeks:
                    rate = [(f"Ici, environ {_pace_text(held)} semaines par seconde ({weeks} voulues)", C.lin, "mini")]
                # En pause, ce que fera le clic (partie.Play.set_speed,
                # partie.SPEED_RESUMES ; la garde, elle, se voit sur l'etiquette).
                act = f"Clic ou touche {n}" + (" : le temps reprend" if paused and resumes else "")
                tips = (theme.more([(f"Vitesse {n}", C.os, "petit_gras"), *rate, (act, C.braise, "mini")], why), rect, 270)
        layout["shown"] = {"paused": paused, "speeds": shown}
        if over_pause:
            if paused:
                held = pace_shown(pace.get(clock.speed), clock.speed)
                rate = f"{per_s.get(clock.speed, 0)} semaines par seconde"
                if held < per_s.get(clock.speed, 0):
                    rate = f"ici environ {_pace_text(held)} semaines par seconde sur {per_s.get(clock.speed, 0)}"
                tips = ([("Le temps est arrêté", C.os, "petit_gras"),
                         (f"Clic ou Espace : il reprend à la vitesse {clock.speed} ({rate}).", C.lin, "mini")], pause, 270)
            else:
                tips = ([(f"Le temps passe : vitesse {clock.speed}", C.os, "petit_gras"),
                         ("Clic ou Espace : pause", C.braise, "mini")], pause, 270)
        layout.pop("pause_tag", None)
        speeds_end = max(rx + rw for rx, _ry, rw, _rh in layout["speeds"].values())
        # Le bord droit du temps : le savoir en cours (ou a choisir) se range
        # a sa droite, jamais dessus (draw_hud) ; en pause, avec la place de
        # l'etiquette "Pause" la plus courte (_draw_pause_tag).
        # La cause, si le temps s'est arrete pour une : sa forme la plus
        # courte la dit encore (_pause_tag_widths).
        why = getattr(self, "pause_why", "") or ""
        layout["time_end"] = speeds_end + (PAUSE_GAP + self._pause_tag_widths(why)[-1][0] if paused else 0)
        return tips

    def _pause_tag_widths(self, why: str = "") -> list:
        """Les formes de l'etiquette de la pause, de la plus longue a la plus
        courte : [(largeur, titre, ligne du dessous ou "")]. why : pourquoi
        le temps s'est arrete, un mot par cause ("décision", "faim",
        "décision + faim", "tutoriel" ; Play._pause_reason) : "Pause :
        décision". UNE PAUSE DIT TOUJOURS SA CAUSE (2026-12-09, l'agent de
        l'arbre : apres « Apprendre », la barre du savoir a l'etude prenait la
        place et l'etiquette disait « Pause ») : la plus courte est la cause
        seule ("Tutoriel") ; sans cause, "Pause". La barre lui garde la place
        de la plus courte (time_end)."""
        bold, small = theme.font("petit_gras"), theme.font("mini")
        head = f"Pause : {why}" if why else "En pause"
        # L'ARRET REDIT PAR ESPACE (partie.STOP_TOLD ; 2026-12-11, tour 8 bis) :
        # la touche qui l'a redit, encore une fois, relance.
        again = getattr(self, "pause_again", "") or ""
        rest = f"{again} encore : reprendre" if again else "Espace : reprendre"
        forms = [
            (max(bold.size(head)[0], small.size(rest)[0]) + 26, head, rest),
            (bold.size(head)[0] + 26, head, ""),
        ]
        if again:
            # Peu de place : « Encore : reprendre » sous la cause, avant la
            # cause seule (c'est ce qu'il doit lire maintenant).
            forms.insert(1, (max(bold.size(head)[0], small.size("Encore : reprendre")[0]) + 26, head, "Encore : reprendre"))
        if why:
            # Peu de place : la raison seule ("Décision", "Faim"), jamais
            # moins.
            short = why[0].upper() + why[1:]
            forms.append((bold.size(short)[0] + 22, short, ""))
            if " + " in why:
                # Deux causes, tres peu de place : l'une sous l'autre
                # ("Décision" / "+ famine").
                first, second = why.split(" + ", 1)
                first = first[0].upper() + first[1:]
                forms.append((max(bold.size(first)[0], small.size("+ " + second)[0]) + 22, first, "+ " + second))
            return forms
        return forms + [(bold.size("Pause")[0] + 22, "Pause", "")]

    def _draw_pause_tag(self, clock, layout: dict, right: int, mx: int, my: int):
        """L'ETIQUETTE DE LA PAUSE, DANS LA BARRE, entre les vitesses et le
        savoir (2026-12-08, deuxieme tour : pendue sous la barre, le panneau
        Decisions, l'arbre, la Tribu, la legende des ressources la
        couvraient ; rien ne s'ouvre sur la barre du haut, elle se lit
        toujours). La plus longue forme qui tient avant `right` ; des mots,
        pas des phrases (2026-12-09, le joueur : le detail est dans sa
        bulle). LA GARDE SE VOIT (partie.RESUME_GUARD ; 2026-12-09, sixieme
        tour) : juste apres une pause venue seule, Espace, le bouton et les
        vitesses ne font rien ; une barre se vide au pied de l'etiquette et
        la ligne "Espace : reprendre" reste eteinte jusqu'a sa fin. Venue
        seule, un clic mene a sa cause (partie.Play.pause_tag_click) ;
        arretee par le joueur, il relance le temps. Rend sa fiche au survol,
        ou None."""
        if not clock.paused:
            return None
        speeds_end = max(rx + rw for rx, _ry, rw, _rh in layout["speeds"].values())
        x = speeds_end + PAUSE_GAP
        why = getattr(self, "pause_why", "") or ""
        guard = float(getattr(self, "pause_guard", 0.0) or 0.0)
        forms = self._pause_tag_widths(why)
        w, head, rest = next((f for f in forms if x + f[0] <= right), forms[-1])
        y, h = layout["pause"][1], layout["pause"][3]
        tag = (x, y, w, h)
        over = _contains(tag, mx, my)
        bold, small = theme.font("petit_gras"), theme.font("mini")
        since = getattr(self, "pause_since", None)
        layout["stop_frame"] = self._draw_stop_frame(since, tag) if since is not None else 0
        theme.panel(self.screen, tag, "carte_survol" if over else "carte")
        pygame.draw.rect(self.screen, C.ocre_jaune if not over else C.braise, (x + 1, y + 4, 4, h - 8), border_radius=2)
        tone = C.braise if over else C.ocre_jaune
        if rest:
            self.screen.blit(bold.render(head, True, tone), (x + 14, y + 2))
            # Redit par Espace (partie.STOP_TOLD) : la ligne dit le geste qui
            # relance, en couleur de l'arret.
            told = bool(getattr(self, "pause_again", ""))
            self.screen.blit(small.render(rest, True, C.cendre if guard > 0 else C.ocre_jaune if told else C.lin), (x + 14, y + 18))
        else:
            self.screen.blit(bold.render(head, True, tone), (x + 12, y + (h - bold.get_height()) // 2))
        if guard > 0:
            # La garde : une barre qui se vide, de droite a gauche, SOUS
            # l'etiquette (dedans, elle barrait "Espace : reprendre" : vu en
            # jouant, 2026-12-09).
            pygame.draw.rect(self.screen, C.ocre_jaune, (x + 4, y + h + 2, max(1, int((w - 8) * guard)), 2))
        layout["pause_tag"] = tag
        layout["pause_head"] = (head, rest)
        layout["pause_why"] = why
        layout["pause_guard"] = guard
        if not over:
            return None
        resumes = bool(getattr(self, "speed_resumes", True))
        # TROIS LIGNES COURTES AU PLUS (2026-12-09, le joueur : des donnees,
        # pas des paves ; elle en faisait cinq) : pourquoi, ce que fait le
        # clic, les touches entre crochets. Le reste se voit ailleurs :
        # l'echeance de la carte sur sa carte de la colonne (« À décider ·
        # dans 3 semaines »), la vitesse sur son bouton allume, la garde sur
        # l'etiquette.
        keys = "[Espace] [1-5] reprendre" if resumes else "[Espace] reprendre"
        # UNE PROMESSE DE LA BULLE EST VRAIE LA OU ELLE EST LUE (2026-12-12,
        # tour 8 quater, le testeur B : « [Échap] Réglages des arrêts », mais
        # Echap otait d'abord la bande choisie, puis ouvrait le menu, ou il
        # fallait encore cliquer « Réglages ») : le clic droit SUR
        # l'etiquette ouvre les Reglages (partie_carte.MapInput._on_click).
        stops = (f"{keys} · {STOP_PREFS_HINT}", C.cendre, "mini")
        if getattr(self, "pause_screen", ""):
            # UN GRAND ECRAN CACHE LA CARTE (partie.Play._screen_pause ;
            # 2026-12-11, tour 8) : le fermer relance le temps.
            what = "l'arbre des savoirs" if why == "savoirs" else f"l'écran {why[:1].upper() + why[1:]}"
            return ([(f"Arrêt : {what} cache la carte", C.os, "petit_gras"),
                     ("Le fermer [Échap] : le temps reprend", C.lin, "mini"),
                     (f"[Clic] {keys} quand même · {STOP_PREFS_HINT}", C.cendre, "mini")], tag)
        if "décision" in why:
            # La faim de la meme semaine attend son tour : le titre le dit.
            both = "faim" in why
            return ([("Arrêt : une carte" + (", puis la faim" if both else " à décider"), C.os, "petit_gras"),
                     ("[Clic] l'ouvrir · y répondre relance le temps", C.lin, "mini"), stops], tag)
        if why == "faim":
            # LA FAIM S'ANNONCE, ET UN GESTE PEUT ENCORE L'EVITER (2026-12-10,
            # tour 7 : partie.Play._hunger_warning) : laquelle (2026-12-08 :
            # deux clans a quatre semaines d'ecart ; Play.pause_who), et le
            # geste de sa fiche (Play.pause_hint) ; les autres averties la
            # meme semaine, combien (Play.pause_more).
            who = getattr(self, "pause_who", "") or "Une de vos bandes"
            hint = getattr(self, "pause_hint", "") or ""
            more = int(getattr(self, "pause_more", 0) or 0)
            # Ses morts commencent (2026-12-11, tour 8 : Play.hunger_dying).
            # Ses premiers morts la semaine d'apres (2026-12-12 : partie.
            # HUNGER_TOLD_BEFORE, cet arret est celui de ses morts).
            head = "Arrêt : la faim tue" if getattr(self, "pause_dying", False) else (
                "Arrêt : premiers morts dans 1 sem." if getattr(self, "pause_soon", False) else "Arrêt : la faim s'annonce")
            title = head + (f" ({more + 1} bandes)" if more else "")
            # LE CONSEIL EN ENTIER (2026-12-12, tour 8 quater, le testeur B :
            # « Scinder : une moitié au r… », le conseil coupe), ET TROIS
            # LIGNES AU PLUS (2026-12-09, le joueur : des donnees, pas des
            # paves) : c'est le nom qui cede, pas le conseil ; sans « Le clan
            # de », puis sans nom (le clic y mene) ; un conseil trop long a lui
            # seul passe a la ligne.
            forms = [f"[Clic] y aller : {who}"]
            if hint:
                forms = [f"[Clic] y aller : {who} · {hint}", f"[Clic] y aller : {_situations.short_who(who)} · {hint}", f"[Clic] y aller · {hint}"]
            room = PAUSE_TIP_W - 24
            line = next((f for f in forms if theme.font("mini").size(f)[0] <= room), forms[-1])
            return ([(title, C.os, "petit_gras"), (line, C.lin, "mini"), stops], tag)
        if why == "recherche":
            # LA RECHERCHE QUI ATTEND (partie.PAUSE_PREFS « recherche » ;
            # 2026-12-12, tour 8 ter) : le clic ouvre l'arbre.
            return ([("Arrêt : rien n'est à l'étude", C.os, "petit_gras"),
                     ("[Clic] l'arbre : choisir un savoir", C.lin, "mini"), stops], tag)
        again = (f"[Clic] [Espace] [1-5] reprendre (vitesse {clock.speed})" if resumes else
                 f"[Clic] [Espace] reprendre (vitesse {clock.speed}) · [1-5] la choisit")
        if why.startswith("tutoriel"):
            # Une etape a lire (tutoriel._hold_time), parfois avec la famine
            # d'une carte dont elle a pris la pause.
            title = "Arrêt : le tutoriel" + (", puis la faim" if "faim" in why else " (une étape à lire)")
            return ([(title, C.os, "petit_gras"), (again, C.lin, "mini")], tag)
        return ([("Le temps est arrêté", C.os, "petit_gras"), (again, C.lin, "mini")], tag)

    def _draw_stop_frame(self, since: float, tag) -> int:
        """L'ARRET VENU SEUL SE VOIT DE PARTOUT (2026-12-11, tour 8 ; le testeur
        B, a la vitesse 3 : le temps s'arrete seul pendant qu'il lit la carte,
        il n'a pas vu l'etiquette ; son Espace, pour « mettre en pause »,
        relance le temps, la garde passee depuis longtemps). Tant que le temps
        est arrete seul (Play : pause_since, les secondes depuis l'arret), un
        cadre a la couleur de l'etiquette borde la carte : il BAT DEUX FOIS
        pendant STOP_FLASH secondes, plus epais, l'etiquette dans sa lueur ;
        puis il reste, fin. Au bord de l'ecran, il ne cache rien. Rend son
        epaisseur."""
        w, h = self.screen.get_size()
        width = 2
        if since < STOP_FLASH:
            beat = 0.5 + 0.5 * math.cos(since / STOP_FLASH * 4.0 * math.pi)
            width = 3 + int(round(3 * beat))
            theme.glow(self.screen, tag, C.ocre_jaune, 0.6 + 1.4 * beat)
        pygame.draw.rect(self.screen, C.ocre_jaune, (0, HUD_HEIGHT, w, h - HUD_HEIGHT), width)
        return width

    def hud_season(self, state, selected_id=None) -> tuple:
        """LA SAISON DE LA BARRE (2026-12-08, troisieme tour ; il voyait deux
        saisons a la fois : la barre celle du calendrier, la fiche celle du
        lieu). La saison LA OU EST la bande (finder_band : la bande choisie,
        sinon celle du chef, sinon la premiere ; World.hex_season, celle de
        la fiche), prise entre deux semaines (shown_between_weeks) ; sans
        bande, celle du calendrier. Rend (saison, saison du calendrier,
        bande ou None)."""
        band = self.finder_band(state, selected_id)
        clock = state.clock
        if band is None:
            return clock.season(), clock.season(), None
        here, calendar = shown_between_weeks(state, f"saison:{band.id}", lambda: (state.world.hex_season(band.position), clock.season()))
        return here, calendar, band

    def remember_week(self, state, selected_id=None) -> None:
        """ENTRE DEUX SEMAINES, TOUT DE SUITE (sim.TickRunner.on_week, appele
        par Play._week_done). Ce que l'ecran garde d'entre deux semaines
        (shown_between_weeks) ne se prenait que dans une image dessinee entre
        deux semaines ; or a la vitesse 3 ou 5, sur une grande partie, la
        semaine suivante commence le plus souvent dans l'image ou la
        precedente finit (2026-12-08, ses parties aux vitesses 3 et 5 : de 6
        a 43 % des images entre deux semaines selon la charge de la machine,
        et des semaines de suite sans une seule) : la barre, la date et la
        fiche montraient alors un morceau de semaine. La
        date, les comptes, la saison de la bande, la colonne de gauche (le
        chemin, les alertes) et la fiche de l'unite choisie se prennent donc
        ici, a la fin de chaque semaine. D'un coup ici (les essais) ; en
        jouant, en morceaux (remember_week_steps)."""
        for _piece in self.remember_week_steps(state, selected_id):
            pass

    def remember_week_steps(self, state, selected_id=None):
        """L'IMAGE DE LA SEMAINE FINIE, EN MORCEAUX (2026-12-08, cinquieme
        tour : prise d'un coup, elle coutait 25 a 50 ms dans l'image de la fin
        de chaque semaine, la saccade du temps qui tourne a la vitesse 3 ou
        5). Un travail de sim.TickRunner (Play._week_done) : quelques
        millisecondes par morceau, dans le budget du calcul de chaque image ;
        aucune semaine ne commence et aucun ordre ne s'applique avant la fin
        (la partie ne bouge pas). En attendant, l'ecran garde ses dernieres
        valeurs (gamestate.screen_held). La prevision de chaque bande d'abord
        (la plus chere : objectifs.band_food), puis les comptes, la saison et
        le chemin, les alertes, la fiche, et la date en dernier."""

        def taken(make):
            # Un morceau se prend comme entre deux semaines : il garde ce qu'il
            # fait (shown_between_weeks, objectifs._memo, bands.provisions).
            hold = state.__dict__.pop("_screen_hold", None)
            try:
                return make()
            finally:
                if hold is not None:
                    state.__dict__["_screen_hold"] = hold

        me = state.viewer
        # Le plan d'hiver du peuple d'abord, en morceaux (situations.plan_steps :
        # fait d'un coup, 125 a 180 ms, il figeait l'image ; 2026-12-09, tour 6).
        if _situations.plan_due(state, me):
            plan = _situations.plan_steps(state, me, steady=True)
            while True:
                try:
                    taken(lambda: next(plan))
                except StopIteration:
                    break
                yield
        for band in [b for b in state.bands.values() if b.tribe_id == me and b.population > 0 and not b.village]:
            if state.bands.get(band.id) is not band:
                continue  # partie entre deux morceaux : rien d'elle a l'ecran
            # Sa prevision en morceaux d'abord (bands.provisions_steps, gardee :
            # band_food la relit ; 2026-12-10, l'essai du joueur : d'un bloc,
            # 10 a 18 ms dans une image du temps qui tourne).
            steps = provisions_steps(state, band)
            while True:
                try:
                    taken(lambda: next(steps))
                except StopIteration:
                    break
                yield
            taken(lambda band=band: _objectifs.band_food(state, band))
            yield
        taken(lambda: hud_accounts(state))
        yield
        taken(lambda: (self.hud_season(state, selected_id), _objectifs.chemin(state)))
        yield
        # La colonne de gauche : les alertes (objectifs._memo).
        taken(lambda: _objectifs.alertes(state))
        yield
        band = state.bands.get(selected_id) if selected_id is not None else None
        if band is not None and band.tribe_id == state.viewer and not band.village and band.population > 0:
            taken(lambda: card_view(state, band))
            yield
        # LES GENS DES JETONS, LE COMPTE DES SEMAINES, LA MARCHE CHOISIE, LA
        # CASE SURVOLEE, L'ETUDE (2026-12-11, tour 8, le testeur A : le temps
        # tournant, les jetons disaient 152 et la barre 148 ; a la pause, tous
        # les jetons perdaient une personne ; et l'ancien 7a, « encore 15
        # sem. » la date restant a la semaine 29). La semaine suivante
        # commence souvent dans l'image ou celle-ci finit : ce que l'image ne
        # prenait pas, l'ecran le refaisait au milieu de la semaine suivante,
        # sur la partie a moitie faite, que la pause defait.
        taken(lambda: (shown_people(state), shown_tick(state)))
        if band is not None and band.path:
            taken(lambda: self.march_weeks(state, band))
        taken(lambda: retake_cases(state))
        tribe = state.tribes.get(me)
        if tribe is not None and tribe.learning in tech.TECHS:
            taken(lambda: render_tech.shown_study(state, me, tribe.learning))
        yield
        # Le lieu sous la souris ne se refait pas ici (l'ecran tenu attendait
        # son chemin : la semaine glissait en retard) : entre deux semaines
        # (objectifs.march_redo_steps, Play._week_done).
        taken(lambda: hud_date(state))

    def draw_hud(self, state: GameState, selected_id=None) -> None:
        """Le bandeau : la saison la ou est la bande (hud_season) et la
        date ; le temps (_draw_time) ; le peuple en icones."""
        clock = state.clock
        width = self.screen.get_width()
        layout = hud_layout(width)
        self.hud_hits = layout
        theme.panel(self.screen, (0, 0, width, HUD_HEIGHT), "bandeau")
        pygame.draw.line(self.screen, C.ocre_sombre, (0, HUD_HEIGHT - 2), (width, HUD_HEIGHT - 2))
        pygame.draw.line(self.screen, C.nuit, (0, HUD_HEIGHT - 1), (width, HUD_HEIGHT - 1))
        # La date d'entre deux semaines, comme les nombres (shown_between_weeks) :
        # au milieu d'une semaine, l'horloge a deja avance d'une semaine quand
        # la fiche et la barre disent encore la fin de la precedente ; "semaine
        # 51 : epuises dans 2 sem." se lisait une semaine trop tard (2026-12-08,
        # joue sur la sauvegarde du testeur).
        year, week, _calendar = hud_date(state)
        season, calendar, band = self.hud_season(state, selected_id)
        # La date et la saison de la barre : les autres ecrans disent les
        # memes (render_decisions : "an 6, automne").
        layout["date_shown"] = (year, week, season)
        self.screen.blit(theme.medallion(SEASON_ICONS.get(season, "printemps"), 18, "normal", C.froid if season is Season.HIVER else None), (8, (HUD_HEIGHT - 40) // 2))
        theme.text(self.screen, SEASON_FR[season], "h2", C.os, (56, 4), shadow=True)
        season_w = theme.font("h2").size(SEASON_FR[season])[0]
        _draw_age(self, state, layout, 56 + season_w + 10)
        day = getattr(state, "day", 0)
        if _battle.slow(state):
            # Une bataille : le temps passe en jours.
            date = f"an {year}  ·  semaine {week}  ·  jour {day + 1}"
            theme.text(self.screen, date, "petit", C.braise, (57, 28))
        else:
            date = f"an {year}  ·  semaine {week}"
            theme.text(self.screen, date, "petit", C.lin, (57, 28))
        # La saison et la date se survolent (le medaillon, le nom, la date ;
        # pas le marqueur d'age, qui a sa bulle).
        layout["season"] = (4, 2, max(56 + season_w, 57 + theme.font("petit").size(date)[0]) + 4, HUD_HEIGHT - 4)
        layout["season_shown"] = (season, calendar, band.id if band is not None else None)
        mx, my = pygame.mouse.get_pos()
        tips = self._draw_time(clock, layout, mx, my)
        if _contains(layout["season"], mx, my) and not ("age" in layout and _contains(layout["age"], mx, my)):
            tips = (season_tip(state, season, calendar, band), layout["season"])
        tribe = state.tribes[state.viewer]
        # LES COMPTES DU PEUPLE (2026-11-19) : chacun son nom, sa tendance sur
        # un mois (une pointe), sa couleur quand ca va mal ; le detail au survol.
        x = width - 16
        num = theme.font("chiffre")
        lab = theme.font("etiquette")
        layout["accounts"] = {}
        for acc in hud_accounts(state):
            value = acc["value"]
            img = num.render(value, True, acc["color"])
            name_w = lab.size(acc["name"])[0]
            arrow = 10 if acc["trend"] else 0
            cw = max(img.get_width() + arrow, name_w)
            x -= cw
            rect = (x - 30, 2, cw + 34, HUD_HEIGHT - 4)
            layout["accounts"][acc["key"]] = rect
            over = _contains(rect, mx, my)
            if over:
                pygame.draw.polygon(self.screen, C.cuir_clair, theme.chamfer(rect, 4))
            nx = x + (cw - img.get_width() - arrow) // 2
            self.screen.blit(num.render(value, True, C.nuit), (nx + 1, 5))
            self.screen.blit(img, (nx, 3))
            if acc["trend"]:
                up = acc["trend"] > 0
                tone = acc.get("trend_color") or (C.bon if up == acc["good_up"] else C.mauvais)
                theme._arrow(self.screen, nx + img.get_width() + 3, 11, up, tone)
            self.screen.blit(lab.render(acc["name"], True, C.cendre if not over else C.lin), (x + (cw - name_w) // 2, 28))
            x -= 28
            self.screen.blit(theme.icon(acc["icon"], 24, acc["color"]), (x, 8))
            x -= 24
            if over:
                whole = theme.detail() and acc.get("tip_all")
                tips = (acc["tip_all"] if whole else acc["tip"], rect, acc.get("tip_w", 300))
        # Le savoir en cours : son nom et sa barre.
        if tribe.learning and tribe.learning in tech.TECHS:
            t = tech.TECHS[tribe.learning]
            done = render_tech.shown_study(state, tribe.id, tribe.learning)[0]
            # Jamais sur les boutons du temps ni sur "En pause" (petites
            # fenetres) : time_end (_draw_time).
            room = x - layout["time_end"] - 16
            # Peu de place (1024 x 640) : l'icone et la barre seules, jamais sur
            # les boutons du temps (2026-11-27 : il couvrait les vitesses 4 et 5).
            box_w = min(190, room) if room >= 110 else max(28, room)
            x -= box_w
            layout["savoir"] = (x - 4, 4, box_w + 4, HUD_HEIGHT - 8)
            if _contains(layout["savoir"], mx, my):
                pygame.draw.polygon(self.screen, C.cuir_clair, theme.chamfer(layout["savoir"], 4))
            self.screen.blit(theme.icon("savoir", 22, C.savoir), (x, 8))
            if box_w >= 110:
                theme.text(self.screen, t.name, "mini_gras", C.os, (x + 28, 7), box_w - 32)
                theme.bar(self.screen, (x + 28, 28, box_w - 34, 8), done, C.savoir)
            else:
                theme.bar(self.screen, (x, 34, max(20, box_w - 4), 6), done, C.savoir)
        elif learnable_now(state):
            # Un savoir a choisir : un vrai bouton (un clic ouvre l'arbre) ;
            # plus court si la barre est etroite (jamais sur les boutons du temps).
            room = x - layout["time_end"] - 20
            label = "Choisir un savoir" if room >= 200 else ("Un savoir" if room >= 130 else "")
            # Sans mot, l'icone seule ; tres serre, un peu plus etroite (la
            # cause de la pause passe avant : _pause_tag_widths).
            bw_ = 192 if label == "Choisir un savoir" else (min(room, 140) if label else max(34, min(44, room)))
            x -= bw_ + 8
            layout["savoir"] = (x, 9, bw_, 34)
            over = _contains(layout["savoir"], mx, my)
            theme.glow(self.screen, layout["savoir"], C.braise, 0.3 + 0.5 * theme.pulse(pygame.time.get_ticks() / 1000.0))
            theme.button(self.screen, layout["savoir"], label, "principal", True, over, icon_key="savoir", key_hint="T" if label else "")
        # La pause, dans la place qui reste entre les vitesses et le savoir.
        right = (layout["savoir"][0] if "savoir" in layout else x) - 8
        pause_tip = self._draw_pause_tag(clock, layout, right, mx, my)
        if pause_tip is not None:
            tips = pause_tip
        # La recherche dit ce qu'elle est au survol (2026-12-08, le testeur :
        # la barre du savoir en cours ne disait rien) : learning.research_lines.
        if "savoir" in layout and _contains(layout["savoir"], mx, my):
            tips = (render_tech.research_tip(state, True), layout["savoir"], 320)
        # La fiche d'un compte se dessine a la fin de l'image (draw_age_tip) :
        # sinon les legendes et les onglets passaient dessus.
        self.account_tip = tips
        extra_y = HUD_HEIGHT + 8
        if human_dead(state, state.viewer):
            theme.text(self.screen, "Votre peuple n'est plus", "h2", C.mauvais, (16, extra_y), shadow=True)
            extra_y += 26
        if state.last_error:
            theme.text(self.screen, state.last_error, "petit", C.alerte, (16, extra_y))


# La largeur de la bulle d'un compte de la barre (draw_age_tip : celle de la
# pause aussi, _draw_pause_tag).
PAUSE_TIP_W = 340
# Les lignes de la reponse a un geste du joueur (draw_toasts), au plus : au-dela,
# la derniere finit par "…" et la souris dessus dit tout. Une nouvelle : une.
TOAST_LINES = 2
# La hauteur des jauges de la fiche d'une unite (render.draw_band_card).
GAUGE_H = 54
# La place fixe de la fiche (band_slot) : deux lignes, toujours (2026-12-04, le
# testeur : la fiche grandissait d'une ligne quand la faim arrivait, et
# bougeait sous la souris).
SLOT_ROWS = 2
# SES LIGNES ONT LEUR PLACE (2026-12-12, tour 8 ter, le testeur B : la fiche
# grandissait vers le haut quand la ligne du campement venait, et « Voir »
# posait la bande contre son bord haut, mesure avant) : la fiche d'une bande
# ou d'un clan garde la place de CARD_REST_MIN lignes (le compte, les gens,
# la chasse, le chef ou le clan, le campement) ; une ligne qui vient prend
# la place gardee, la fiche ne change pas de taille.
CARD_REST_MIN = 5
# "info" : une reserve que l'hiver videra, mais dans plus de six mois
# (bands.food_verdict "loin") : dit sans alarme (2026-12-08, troisieme tour).
TONE_COLORS = {"mauvais": C.mauvais, "alerte": C.alerte, "info": C.lin, "bon": C.bon}


# Un ecran plus bas que cela n'a pas de ligne a garder vide (1024 x 600 : la
# fiche du tutoriel, au-dessus, la touchait).
CARD_REST_SCREEN = 720


def card_rest_rows(band, rest, screen_h: int = CARD_REST_SCREEN) -> int:
    """Les lignes de la fiche sous ses jauges (CARD_REST_MIN gardees pour
    une bande ou un clan, sur un ecran d'au moins CARD_REST_SCREEN pixels de
    haut ; une troupe, ou un ecran plus petit, les siennes)."""
    if band.kind == "armee" or screen_h < CARD_REST_SCREEN:
        return len(rest)
    return max(len(rest), CARD_REST_MIN)


def band_gauges(state, band, info) -> list[dict]:
    """Les jauges de la fiche d'une unite, chacune avec sa bulle ("tip" : ce
    que la note dit en quelques mots, en entier) :
      - LES VIVRES : la reserve, en vivres (le nombre de la barre du haut), et
        ce que la PREVISION en dit (objectifs.band_food, bands.provisions :
        "passe l'hiver", "epuises dans 9 sem.", "tout juste") ; la meme que
        l'alerte et la bulle des vivres. Avant (2026-12-04, les testeurs) :
        "de quoi tenir 10 semaines", la reserve divisee par le besoin, a
        l'automne, pour un hiver de 12 semaines ou la collecte tombait a 13
        sur 37 ;
      - LA COLLECTE : aujourd'hui contre le besoin (le trait blanc) ; sa note
        dit l'hiver d'ici quand il sera plus maigre ("l'hiver : 13 / sem.",
        jamais "14 de plus que le besoin" a l'automne seul) ;
      - l'attachement d'un clan qui n'est pas celui du chef (les traits :
        partir, obeir)."""
    out = []
    view = _objectifs.band_food(state, band)
    stock, cap = band.stock, max(1.0, float(view["prov"]["cap"])) if view is not None else 1.0
    if view is not None:
        col = TONE_COLORS[view["tone"]]
        # LA MARQUE DE L'HIVER (2026-12-09, le joueur : "plus de donnees") : ce
        # que la reserve doit tenir pour passer l'hiver (objectifs.band_food
        # "winter_need") ; au bout, en rouge, quand meme pleine elle n'y
        # suffit pas.
        need = view.get("winter_need") or 0.0
        marks = ()
        if need >= 1:
            marks = ((min(1.0, need / cap), C.froid if need <= cap else C.mauvais),)
        out.append({
            "label": "Vivres", "value": f"{stock:.0f}", "frac": stock / cap, "color": col, "note": view["note"],
            "note_color": col if col is not C.bon else None, "tip": view["tip"], "rows": view.get("rows"),
            # LA POINTE DE LA RESERVE (bands.stock_sense : la meme que la
            # bulle et la barre ; 2026-12-11, tour 8) ; jamais verte a cote
            # d'une faim annoncee (2026-12-12, tour 8 ter, le testeur B :
            # « ▲160 » vert, « vide en hiver » dessous).
            "trend": stock_sense(view["prov"]), "marks": marks,
            "trend_color": (col if view["tone"] in ("mauvais", "alerte") else C.alerte)
            if view["verdict"] != "tient" and not view.get("waits") else None,
        })
    if band.kind == "armee":
        out.append({"label": "Force", "value": f"{info.get('force', 0):.0f}", "frac": min(1.0, band.population / 200.0), "color": C.ocre_jaune, "note": f"{band.population} guerriers",
                    "tip": f"Sa force au combat : {info.get('force', 0):.0f}, pour {francais.nombre(band.population, 'guerrier')} (le nombre, les armes, le moral)."})
    elif view is not None:
        # A sec : la collecte de la semaine qui vient (objectifs.band_food
        # "collect_now"), celle de la note.
        forage, need = (info["forage"] if view.get("collect_now") is None else view["collect_now"]), max(1, info["need"])
        col = TONE_COLORS[view["collect_tone"]]
        out.append({
            "label": "Collecte", "value": f"{forage:.0f} / {need}", "frac": forage / (2.0 * need), "color": col, "note": view["collect_note"],
            "note_color": col if col is not C.bon else None, "marks": (0.5,), "tip": view["collect_tip"], "rows": view.get("collect_rows"),
        })
    if band.tribe_id == state.viewer and not chiefs.is_chief_band(state, band):
        loy = band.loyalty
        col = C.mauvais if loy < chiefs.LEAVE else C.alerte if loy < chiefs.OBEY else C.bon
        mood = chiefs.mood(state, band)
        out.append({
            "label": "Attachement", "value": f"{loy:.0f}", "frac": loy / 100.0, "color": col, "note": mood, "note_color": col if col is not C.bon else None,
            "marks": (chiefs.LEAVE / 100.0, chiefs.OBEY / 100.0),
            "tip": attachment_tip(loy, mood),
        })
    return out


def attachment_tip(loy: float, mood: str) -> str:
    """La bulle de la jauge d'attachement : ce que CE clan fait a cette
    valeur. La regle (obeir a 40, partir sous 20, ce qui le fait monter) est
    celle du lexique, que la bulle ajoute (theme.with_terms) : elle ne la
    redit pas (2026-12-08, le testeur : la bulle disait deux fois la meme
    chose, avec "40.0" et "20.0")."""
    if loy < chiefs.LEAVE:
        now = f"sous {chiefs.LEAVE:.0f}, le clan peut quitter la tribu"
    elif loy < chiefs.OBEY:
        now = f"sous {chiefs.OBEY:.0f}, le clan n'obéit plus à vos ordres"
    else:
        now = "le clan obéit à vos ordres"
    return f"Attachement {loy:.0f} ({mood}) : {now}. Le panneau Tribu dit ce qui le fait monter ou baisser."


def band_slot(state, band, info) -> tuple[str, tuple, list]:
    """La place fixe de la fiche d'une unite (SLOT_ROWS lignes) : ce qui
    empeche d'ordonner (le repli, un clan indocile), sinon la prevision des
    vivres en une phrase (objectifs.band_food : la faim, "epuises dans",
    "passe l'hiver"). (texte, couleur, bulle : [(texte, couleur, role)])."""
    order = band_slot_order(info)
    if order:
        return order, C.alerte, [(order, C.alerte, "mini")]
    view = _objectifs.band_food(state, band)
    if view is None:
        return "", C.lin, []
    col = {"mauvais": C.mauvais, "alerte": C.alerte}.get(view["tone"], C.lin)
    rows = render_objectifs.food_tip_rows(view.get("rows") or [])
    return view["line"], col, [("Les vivres", C.os, "petit_gras")] + rows


def band_chips(state, band, info) -> list:
    """Les pastilles de la place fixe (objectifs.food_chips) ; aucune quand un
    ordre est bloque (la place fixe le dit)."""
    if band_slot_order(info):
        return []
    view = _objectifs.band_food(state, band)
    return list(view.get("chips") or []) if view is not None else []


# La pastille d'une fiche : sa couleur selon son sens.
CHIP_COLORS = {"perte": C.mauvais, "gain": C.bon, "alerte": C.alerte, "conseil": C.savoir, "neutre": C.lin}
# Ce que la rangee de pastilles prend de plus qu'une ligne.
CHIP_EXTRA = 6
# L'aide de la pastille du conseil (un clic : la carte montre son repere).
ADVICE_HINT = "Clic : la carte montre le repère du conseil."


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


# Au bout de la bulle courte d'un lieu : ou est le reste.
HOVER_MORE = "Alt : détail"


def hover_chips(go) -> list:
    """CE QUE COUTERAIT D'Y ALLER, EN DEUX PASTILLES (objectifs.march_chips) :
    la marche, puis ce qui pese le plus (le geste a faire d'abord, des morts,
    une limite, un hiver qui passe) ; toutes : Alt tenu."""
    if not go:
        return []
    for tone in ("conseil", "perte", "alerte", "gain"):
        worst = next((c for c in go[1:] if c[2] == tone), None)
        if worst is not None:
            return [go[0], worst]
    return [go[0]]


def preview_rows(preview: dict, full: bool) -> list:
    """Les lignes du rapport de force (orders.attack_preview) au survol d'un
    etranger : qui, ce qui l'empeche, le rapport, le pire danger ; Alt tenu
    (full) : tout."""
    tones = {"bon": C.bon, "mauvais": C.mauvais, "alerte": C.alerte, "note": C.lin}
    rows = preview["rows"]
    title = preview["title"]
    if not full:
        # « Attaquer les Nomou (leur clan) : clic droit », sans la parenthese.
        title = re.sub(r" \([^)]*\)(?= : )", "", title)
    lines = [(title, C.os, "petit_gras")]
    if preview.get("blocked"):
        lines.append((preview["blocked"], C.mauvais, "petit_gras"))
    shown = rows if full else rows[:1]
    for i, (text, tone) in enumerate(shown):
        lines.append((text, tones.get(tone, C.lin), "petit_gras" if i == 0 else "petit"))
    if full:
        return lines
    if not preview.get("blocked"):
        worst = next((row for tone in ("mauvais", "alerte") for row in rows[1:] if row[1] == tone), None)
        if worst is not None:
            lines.append((worst[0], tones[worst[1]], "petit"))
    return lines + [(HOVER_MORE, C.cendre, "mini")]


def learnable_now(state) -> bool:
    """Un savoir peut-il etre choisi ? Lu deux fois par image (l'onglet et le
    bouton de la barre), 2 ms chacun a l'an 48 : garde une semaine sur la
    partie (et tant que le peuple n'a rien appris ou choisi de nouveau)."""
    tribe = state.tribes.get(state.viewer)
    if tribe is None:
        return False
    key = (state.tick_count, state.viewer, tribe.learning, len(tribe.knowledge))
    memo = state.__dict__.get("_learnable")
    if memo is None or memo[0] != key:
        memo = (key, bool(learning.available(state, state.viewer)))
        state.__dict__["_learnable"] = memo
    return memo[1]


# La memoire des comptes (pour la tendance) : rangee sur la partie elle-meme
# (jamais selon son adresse), une valeur par semaine, les 9 dernieres.
HUD_TREND_WEEKS = 4


def _hud_history(state, now: dict) -> dict:
    hist = state.__dict__.setdefault("_hud_hist", {})
    if hist.get("viewer") != state.viewer:
        hist.clear()
        hist["viewer"] = state.viewer
    weeks = hist.setdefault("weeks", {})
    weeks[state.tick_count] = now
    for old in sorted(weeks)[:-9]:
        del weeks[old]
    return weeks


def _trend(weeks: dict, tick: int, key: str, now: float, eps: float) -> int:
    """+1, -1 ou 0 : la valeur d'il y a HUD_TREND_WEEKS semaines (ou la plus
    ancienne gardee, deux semaines au moins) contre celle d'aujourd'hui."""
    past = [t for t in weeks if t <= tick - 2]
    if not past:
        return 0
    far = [t for t in past if t <= tick - HUD_TREND_WEEKS]
    then = weeks[max(far) if far else min(past)].get(key)
    if then is None:
        return 0
    if now > then + eps:
        return 1
    if now < then - eps:
        return -1
    return 0


def shown_people(state) -> dict:
    """LES GENS DE CHAQUE BANDE, PRIS ENTRE DEUX SEMAINES (2026-12-08, tour 5,
    le testeur, image 0106 : le jeton disait 65 et la fiche 75 ; au milieu
    d'une semaine de famine, les 10 morts de la semaine etaient deja sur le
    jeton, pas encore sur la fiche ni dans la barre) : {bande : gens}. Le
    jeton, la liste de Tribu et la fiche d'une case lisent ce nombre, comme la
    fiche de l'unite et la barre (shown_between_weeks)."""
    return shown_between_weeks(state, "gens", lambda: {b.id: b.population for b in state.bands.values()})


def shown_count(state, band) -> int:
    """Les gens d'une bande a l'ecran (shown_people ; une bande nee au milieu
    d'une semaine : son nombre)."""
    return shown_people(state).get(band.id, band.population)


def shown_inspect(state, h):
    """La fiche d'une case (sim.hex_inspect : "Vous · 58"), prise entre deux
    semaines comme le jeton et la fiche de l'unite (shown_people)."""
    if h is None:
        return None
    # A part de shown_between_weeks : une case survolee de plus ne doit pas
    # vider la memoire de la fiche, de la barre et des jetons.
    box = state.__dict__.setdefault("_screen_cases", {})
    key = (h.q, h.r)
    now = between(state)
    if state.__dict__.get("_mid_step"):
        hit = box.get(key)
        return hit[1] if hit is not None and hit[0] == now else hex_inspect(state, h)
    value = hex_inspect(state, h)
    if len(box) > 16:
        for old in [k for k, (seen, _v) in box.items() if seen != now]:
            del box[old]
    box[key] = (now, value)
    return value


def retake_cases(state) -> None:
    """Les fiches de case vues juste avant la semaine qui finit (la case
    survolee, la case epinglee : shown_inspect) se refont pour la semaine
    finie, dans son image (Renderer.remember_week_steps) : la suivante peut
    commencer avant qu'une image ne se dessine entre deux (2026-12-11, tour
    8)."""
    box = state.__dict__.get("_screen_cases")
    if not box:
        return
    now = between(state)
    for (q, r), (seen, _value) in list(box.items()):
        if seen == now - 1:
            box[(q, r)] = (now, hex_inspect(state, Hex(q, r)))


def hud_date(state) -> tuple:
    """La date de la barre : (annee, semaine, saison du calendrier), prise
    entre deux semaines (shown_between_weeks)."""
    clock = state.clock
    return shown_between_weeks(state, "date", lambda: (clock.year, clock.week, clock.season()))


def card_view(state, band) -> tuple:
    """La fiche de l'unite : (info, lignes, jauges, place fixe), prise entre
    deux semaines (shown_between_weeks)."""
    def make():
        info = band_summary(state, band.id)
        return info, band_lines(info), band_gauges(state, band, info), band_slot(state, band, info), band_chips(state, band, info)
    return shown_between_weeks(state, f"fiche:{band.id}", make)


def hud_accounts(state) -> list[dict]:
    """Les comptes du peuple dans la barre du haut, de droite a gauche :
    {key, name, icon, value, color, trend, good_up, tip, badge} ; pris entre
    deux semaines (shown_between_weeks : le total et sa bulle, ensemble)."""
    return shown_between_weeks(state, f"comptes:{state.viewer}", lambda: _hud_accounts(state))


def _hud_accounts(state) -> list[dict]:
    me = state.viewer
    tribe = state.tribes[me]
    mine = [b for b in state.bands.values() if b.tribe_id == me]
    pop = sum(b.population for b in mine)
    stock = sum(b.stock for b in mine)
    has_money = _money.has_money(state, me)
    now = {"vivres": stock, "gens": pop, "argent": tribe.money if has_money else 0.0, "prestige": tribe.prestige}
    hist = _hud_history(state, now)
    tick = state.tick_count

    def word(t: int, up: str, down: str) -> str:
        return up if t > 0 else down if t < 0 else "stable"

    out = []
    t = _trend(hist, tick, "prestige", tribe.prestige, 0.5)
    out.append({
        "key": "prestige", "name": "prestige", "icon": "prestige", "value": str(tribe.prestige), "color": C.ocre_jaune,
        "trend": t, "good_up": True,
        "tip": [(f"Prestige : {tribe.prestige} sur 100, {word(t, 'en hausse', 'en baisse')}", C.os, "petit_gras"),
                ("Ce que les autres peuples pensent de vous.", C.lin, "mini")],
    })
    if has_money:
        t = _trend(hist, tick, "argent", tribe.money, max(1.0, abs(tribe.money) * 0.02))
        col = C.mauvais if tribe.money < 0 else (196, 204, 222)
        out.append({
            "key": "argent", "name": "sicles", "icon": "pieces", "value": f"{tribe.money:.0f}", "color": col,
            "trend": t, "good_up": True,
            "tip": [(f"Trésor : {tribe.money:.0f} sicles, {word(t, 'en hausse', 'en baisse')}", C.os, "petit_gras"),
                    ("Clic ou G : le budget, la solde, les gages", C.braise, "mini")],
        })
    t = _trend(hist, tick, "gens", pop, max(1.0, pop * 0.01))
    out.append({
        "key": "gens", "name": "gens", "icon": "gens", "value": str(pop), "color": C.os,
        "trend": t, "good_up": True,
        "tip": [(f"Vos gens : {pop}, {word(t, 'en hausse', 'en baisse')}", C.os, "petit_gras"),
                ("Vos bandes, vos villages et vos troupes.", C.lin, "mini")],
    })
    # LES VIVRES (objectifs.food_account : le nombre compte les campements
    # et les caches, la pointe dit ou la prevision mene tout cela d'ici un
    # mois ; 2026-12-12, tour 8 ter). La couleur est celle de la bande la plus
    # menacee (2026-12-08 : 923 vivres, en clair, pendant qu'un clan mourait de
    # faim) ; la pointe, jamais verte a cote d'une famine ("trend_color").
    # Plus de pastille (2026-12-20 : l'alerte de la colonne compte et nomme
    # deja les bandes menacees). LA BULLE, COURTE : le total et sa tendance,
    # puis seulement les bandes en danger ; Alt tenu, toutes.
    food = _objectifs.food_account(state, me, HUD_FOOD_ROWS)
    col = {"mauvais": C.mauvais, "alerte": C.alerte}.get(food["tone"], C.lin)

    def tinted(rows) -> list:
        return [(text, C.cendre if tone == "total" else TONE_COLORS.get(tone, C.lin) if tone != "bon" else C.lin, "mini") for text, tone in rows]

    out.append({
        "key": "vivres", "name": "vivres", "icon": "vivres", "value": f"{food['value']:.0f}", "color": col,
        "trend": food["sense"], "good_up": True,
        "trend_color": TONE_COLORS.get(food["warn_tone"], C.alerte) if food["warn"] else None,
        "tip": [(food["head"], C.os, "petit_gras")] + tinted(food["short"]), "tip_w": HUD_FOOD_W,
        "tip_all": [(food["head"], C.os, "petit_gras")] + tinted(food["rows"]),
    })
    return out


# Les lignes des bandes et villages que la bulle des vivres de la barre
# detaille (une bande menacee : deux, ses morts et son geste dessous) ; sa
# largeur (chaque ligne sur une ligne : « Le clan de Maeeta : 340 vivres,
# vide au printemps (37 sem.) »).
HUD_FOOD_ROWS = 8
HUD_FOOD_W = 430


def sentence_then(text: str, more: str) -> str:
    """Une ligne puis son detail dans une meme bulle : la ligne finie par un
    point si elle n'a pas sa ponctuation (2026-12-12, le testeur de
    non-regression 2 : « −11 en hiver Le clan de Nemaemae : … ») ; la ligne
    seule sans detail."""
    text, more = text.rstrip(), more.strip()
    if not more:
        return text
    if text and text[-1] not in ".!?…:":
        text += "."
    return f"{text} {more}" if text else more


def band_who_fr(state, band) -> str:
    """Qui est cette bande, en mots, pour commencer une phrase : "La bande
    d'Ilta" (celle du chef), "Le clan d'Urraur", "La troupe de Mael", "Le
    village de Kora", "Une de vos bandes" (sans chef)."""
    if band.village:
        site = site_of(state, band)
        return f"Le village {francais.de(site.name)}" if site is not None and site.name else "Votre village"
    lead = band.leader.name if band.leader is not None else ""
    if not lead:
        return "Une de vos bandes"
    what = "La troupe " if band.kind == "armee" else ("La bande " if chiefs.is_chief_band(state, band) else "Le clan ")
    return what + francais.de(lead)


def band_place_fr(state, band) -> str:
    """Ou est cette bande, en mots : "là où est la bande d'Ilta" (la bande
    du chef), "là où est le clan d'Urraur", "au village de Kora", "là où est
    votre bande"."""
    if band.village:
        site = site_of(state, band)
        return f"au village {francais.de(site.name)}" if site is not None and site.name else "au village"
    lead = band.leader.name if band.leader is not None else ""
    if not lead:
        return "là où est votre bande"
    return ("là où est la bande " if chiefs.is_chief_band(state, band) else "là où est le clan ") + francais.de(lead)


def season_tip(state, season, calendar, band) -> list:
    """La bulle de la saison de la barre (Renderer.hud_season) : de quelle
    bande, comment la saison avance, celle du calendrier si elle n'est pas
    encore arrivee la."""
    if band is None:
        return [(SEASON_FR[season], C.os, "petit_gras"),
                ("Vous n'avez plus de bande : la saison du calendrier.", C.lin, "mini")]
    rows = [(f"{SEASON_FR[season]}, {band_place_fr(state, band)}", C.os, "petit_gras")]
    if calendar is not season:
        the = SEASON_THE[calendar]
        rows.append((f"Au calendrier, {the} a commencé {SEASON_FROM[calendar]} ; il n'est pas encore arrivé ici.", C.lin, "mini"))
    rows.append(("Clic : la caméra va sur cette bande", C.braise, "mini"))
    return theme.more(rows, [
        ("Celle de la bande que vous choisissez, sinon celle du chef.", C.lin, "mini"),
        ("Elle avance sur la planète : l'automne et l'hiver partent des pôles, le printemps et l'été "
         "de l'équateur ; elle n'arrive pas partout la même semaine (le sud a les mêmes saisons que le nord).", C.lin, "mini")])


def _note_thing(self, rect) -> None:
    """Un repere de la bande choisie que sa fiche ne cache pas (card_things)."""
    things = getattr(self, "card_things", None)
    if things is not None:
        things.append(rect)


def _draw_age(self, state, layout, x: int) -> None:
    """Le MARQUEUR D'AGE, a cote de la saison : l'age du peuple (a la
    couleur de sa voie s'il en a pris une) ; son infobulle : draw_age_tip."""
    tribe = state.tribes.get(state.viewer)
    if tribe is None:
        return
    age = tech.age_of(tribe)
    voie = tech.voie_of(tribe)
    col = render_tech.VOIE_COLORS.get(voie) or render_tech.ERA_STYLE[age % len(render_tech.ERA_STYLE)][3]
    name = tech.ERAS[age][0]
    w = theme.font("mini_gras").size(name)[0]
    theme.text(self.screen, name, "mini_gras", col, (x, 9))
    if voie:
        pygame.draw.circle(self.screen, col, (x + w + 6, 17), 3)
        w += 10
    layout["age"] = (x - 4, 4, w + 8, 22)


def draw_age_tip(self, state) -> None:
    """Au survol du marqueur d'age : l'age du peuple, sa voie, le monde ;
    au survol d'un compte de la barre : sa fiche (par-dessus tout)."""
    tips = getattr(self, "account_tip", None)
    if tips is not None:
        tw = tips[2] if len(tips) > 2 else PAUSE_TIP_W
        theme.tooltip(self.screen, tips[0], tips[1][0] + tips[1][2] - tw, HUD_HEIGHT + 6, tw, avoid=tips[1])
        self.account_tip = None
    jtip = getattr(self, "journal_tip", None)
    if jtip is not None:
        box = (self.side_hits or {}).get("box") or jtip[1]
        theme.tooltip(self.screen, jtip[0], box[0] - 348, jtip[1][1], 340, avoid=jtip[1])
        self.journal_tip = None
    rect = (self.hud_hits or {}).get("age")
    if not rect or state.viewer not in state.tribes:
        return
    mx, my = pygame.mouse.get_pos()
    if not _contains(rect, mx, my):
        return
    colors = {"titre": (C.os, "petit_gras"), "texte": (C.lin, "mini"), "note": (C.cendre, "mini")}
    rows = [(text, colors[kind][0], colors[kind][1]) for text, kind in learning.age_lines(state, state.viewer)]
    # Le monde (les peuples de chaque age) : Alt tenu.
    world = next((k for k, row in enumerate(rows) if row[0].startswith("Dans le monde")), len(rows))
    rows = theme.more(rows[:world] + [("Clic : l'arbre des savoirs", C.braise, "mini")], rows[world:])
    theme.tooltip(self.screen, rows, rect[0], HUD_HEIGHT + 6, 340, avoid=rect)


def _journal_rows(state, log_filter, log_newest):
    """Les lignes du journal montrees (groupees : log.group_repeats), et leur
    cle ; gardees sur le journal tant qu'il ne change pas."""
    log = log_of(state, state.viewer) if isinstance(state.log, GameLog) else GameLog()
    jkey = (log.seq, len(log.entries), log_filter, log_newest)
    jmemo = log.__dict__.get("_ui_rows")
    # Au milieu d'une semaine, le journal d'entre deux semaines (comme la
    # fiche, la barre et la prevision : shown_between_weeks).
    now = between(state)
    if state.__dict__.get("_mid_step") and jmemo is not None and jmemo[2] == now and jmemo[0][2:] == jkey[2:]:
        jkey = jmemo[0]
    if jmemo is None or jmemo[0] != jkey:
        jmemo = (jkey, group_repeats(log.filtered(log_filter, newest_first=log_newest)), now)
    if not state.__dict__.get("_mid_step"):
        jmemo = (jmemo[0], jmemo[1], now)
    log.__dict__["_ui_rows"] = jmemo
    return log, jkey, jmemo[1]


def _journal_parts(log, jkey, rows, text_w: int):
    """Les lignes coupees de chaque entree, gardees avec le journal (refaites
    seulement quand il change) : une fonction i -> [parties]."""
    f = theme.font("petit")
    cut = log.__dict__.get("_ui_cut")
    if cut is None or cut[0] != (jkey, text_w):
        cut = log.__dict__["_ui_cut"] = ((jkey, text_w), {})
    parts_of = cut[1]

    def wrapped(i):
        if i not in parts_of:
            parts_of[i] = theme.wrap(f, rows[i]["text"], text_w)
        return parts_of[i]

    return wrapped


# Le journal : sa largeur (layout.side_layout) et celle de son texte.
JOURNAL_W = 340


def journal_height(self, state, log_filter, log_newest) -> int:
    """La hauteur des lignes du journal (layout.side_layout, content_h ; la
    fenetre a leur taille : 2026-12-10, septieme tour, le testeur : des
    fenetres presque vides). Comptee jusqu'a 600 pixels au plus (au-dela, la
    fenetre est a sa taille habituelle et defile)."""
    log, jkey, rows = _journal_rows(state, log_filter, log_newest)
    wrapped = _journal_parts(log, jkey, rows, JOURNAL_W - 64)
    total = 0
    for i in range(len(rows)):
        total += 18 + 18 * len(wrapped(i)) + 6
        if total > 600:
            break
    return total


def draw_journal(self, state, layout, log_filter, log_newest, ui=None) -> None:
    """Le journal : une icone par genre, la date en petit, le texte ;
    une ligne situee (un oeil) emmene la camera. La molette le fait defiler
    (ui["log_scroll"] : les lignes sautees en haut, partie_ecrans.wheel_ui ;
    2026-12-03, le testeur : la molette etait prise et rien ne bougeait,
    le dessin ne lisait pas ce nombre) ; une barre a droite dit ou l'on est."""
    ui = ui if ui is not None else {}
    bx, by, bw, bh = layout["box"]
    theme.panel(self.screen, layout["box"], "peau")
    theme.title(self.screen, "Journal", bx + 18, by + 12, "h1")
    labels = dict((k, lab) for k, lab, _w in FILTER_CHIPS)
    labels.update((k, lab) for k, lab, _w in SORT_CHIPS)
    for key, rect in list(layout["items"].items()):
        if key.startswith("filter_"):
            active = FILTER_BY_HIT[key] == log_filter
        elif key == "sort_recent":
            active = log_newest
        else:
            active = not log_newest
        self._draw_chip(rect, labels[key], active)
    # Les lignes qui se repetent (la famine, semaine apres semaine) n'en font
    # qu'une, avec leur nombre de fois et leurs dates (log.group_repeats).
    # Garde sur le journal lui-meme tant qu'il ne change pas (refait a chaque
    # image avant) ; jamais selon une adresse.
    log, jkey, rows = _journal_rows(state, log_filter, log_newest)
    list_y = layout["items"]["sort_recent"][1] + 36
    theme.dotted(self.screen, (bx + 16, list_y - 8), (bx + bw - 16, list_y - 8), C.ocre_sombre, 5)
    bottom = by + bh - 12
    f, fm = theme.font("petit"), theme.font("mini")
    text_w = bw - 64
    mx, my = fenetres.pointer()
    top_y = list_y
    # Les lignes coupees et leur hauteur, gardees avec le journal (refaites
    # seulement quand il change) : la derniere page se calcule par le bas.
    wrapped = _journal_parts(log, jkey, rows, text_w)
    if not rows:
        # Rien encore (la fenetre a la taille de cette ligne : journal_height).
        theme.text(self.screen, "Rien encore : ce qui arrive à votre peuple s'inscrira ici.", fm, C.cendre, (bx + 18, list_y + 4), bw - 36)
    # Jusqu'ou descendre : la derniere ligne tout en bas, pas plus loin.
    room, last = bottom - top_y, len(rows)
    while last > 0 and room - (18 + 18 * len(wrapped(last - 1)) + 6) >= 0:
        room -= 18 + 18 * len(wrapped(last - 1)) + 6
        last -= 1
    max_start = last
    start = max(0, min(int(ui.get("log_scroll", 0) or 0), max_start))
    ui["log_scroll"] = start
    for i in range(start, len(rows)):
        group = rows[i]
        entry, first, count = group["entry"], group["first"], group["count"]
        parts = wrapped(i)
        row_h = 18 + 18 * len(parts) + 6
        if list_y + row_h > bottom:
            break
        placed = entry.hex is not None
        rect = (bx + 10, list_y - 2, bw - 20, row_h)
        if placed and _contains(rect, mx, my):
            pygame.draw.polygon(self.screen, C.cuir_clair, theme.chamfer(rect, 4))
        kind = getattr(entry.kind, "value", str(entry.kind))
        col = C.mauvais if kind == "combat" or (kind == "survie" and "amine" in entry.text) else C.ocre_jaune
        self.screen.blit(theme.icon(KIND_ICONS.get(kind, "feu"), 18, col), (bx + 16, list_y + 2))
        if count > 1:
            when = f"{log_span(first, entry)}  ·  {count} fois"
        else:
            when = f"an {entry.year}, semaine {entry.week}"
        theme.text(self.screen, when, fm, C.cendre, (bx + 42, list_y), text_w - (22 if placed else 0))
        if placed:
            self.screen.blit(theme.icon("voir", 15, C.lin), (bx + bw - 34, list_y))
        yy = list_y + 18
        for part in parts:
            self.screen.blit(f.render(part, True, C.os), (bx + 42, yy))
            yy += 18
        if getattr(entry, "detail", ""):
            # Le detail d'une ligne (log.LogEntry "detail") : au survol.
            theme.cut_at(self.screen, rect, entry.detail)
        if placed:
            # Clic sur la ligne : la camera va sur place.
            layout["items"][f"log_{entry.seq}"] = rect
        list_y += row_h
    if max_start > 0:
        # La barre de defilement : sa poignee est la part visible du journal.
        track = (bx + bw - 9, top_y, 4, bottom - top_y)
        pygame.draw.rect(self.screen, C.cuir_clair, track, border_radius=2)
        th = max(24, int(track[3] * (len(rows) - max_start) / len(rows)))
        ty = track[1] + int((track[3] - th) * start / max_start)
        pygame.draw.rect(self.screen, C.ocre_jaune, (track[0], ty, track[2], th), border_radius=2)
    # Ce que range chaque filtre, au survol (log.KIND_RULE ; 2026-12-08, le
    # testeur ne savait pas ou chercher une ligne) : a gauche du journal, a
    # la fin de l'image (draw_age_tip : les onglets passaient dessus).
    self.journal_tip = None
    for key, rect in layout["items"].items():
        if key.startswith("filter_") and _contains(rect, mx, my):
            rule = KIND_RULE.get(FILTER_BY_HIT[key])
            if rule:
                self.journal_tip = ([(labels[key], C.os, "petit_gras"), (f"Ses lignes : {rule}.", C.lin, "mini")], rect)
            break


def _draw_heading(surf: pygame.Surface, cx: int, cy: int, radius: int, dx: float, dy: float, color) -> None:
    """Le signe de la marche (layout.band_heading) : une petite pointe au bord
    du jeton, tournee vers ou va l'unite ; a taille fixe, comme les jetons."""
    n = math.hypot(dx, dy)
    if n < 0.5:
        return
    ux, uy = dx / n, dy / n
    px, py = -uy, ux
    r = radius + 3
    tip = (cx + ux * (r + 9), cy + uy * (r + 9))
    notch = (cx + ux * (r + 3), cy + uy * (r + 3))
    left = (cx + ux * r + px * 6, cy + uy * r + py * 6)
    right = (cx + ux * r - px * 6, cy + uy * r - py * 6)
    pts = [tip, left, notch, right]
    pygame.draw.polygon(surf, C.nuit, [(x + 1, y + 2) for x, y in pts])
    pygame.draw.polygon(surf, color, pts)
    pygame.draw.polygon(surf, C.nuit, pts, 2)


def _draw_hostile(surf: pygame.Surface, cx: int, cy: int, r: int, square: bool) -> None:
    """Le lisere rouge d'une unite en guerre avec vous : rouge vif, cerne de
    sombre pour se detacher de toutes les terres."""
    _ring(surf, C.nuit, cx, cy, r + 1, square)
    _ring(surf, C.mauvais, cx, cy, r, square)
    _ring(surf, C.mauvais, cx, cy, r - 1, square)


def _site_pos(site, world, yaw, pitch, roll, gcx, gcy, focal, dist):
    """Ou dessiner un lieu : a son point (points.site_point), la ou la bande
    etait quand elle l'a pose."""
    col, row = points.to_colrow(*points.site_point(site))
    return point_to_globe_screen(col, row, world, yaw, pitch, roll, gcx, gcy, focal, dist)


def _draw_fire(surf: pygame.Surface, cx: int, cy: int, radius: int) -> None:
    """Le signe du feu, en bas a droite d'un village : on ravage ses champs,
    ou on l'assiege (ravage.py, siege.py). Une flamme sur une pastille
    sombre, dessinee a la main (une icone si petite ne se lit pas)."""
    d = int(radius * 0.72) + 5
    x, y = cx + d, cy + d
    pygame.draw.circle(surf, C.nuit, (x, y), 9)
    pygame.draw.circle(surf, C.mauvais, (x, y), 8)
    flame = [(x, y - 7), (x + 4, y - 1), (x + 5, y + 3), (x + 2, y + 6), (x - 2, y + 6), (x - 5, y + 3), (x - 3, y - 1), (x - 1, y - 2)]
    pygame.draw.polygon(surf, C.braise, flame)
    heart = [(x, y - 2), (x + 2, y + 2), (x + 1, y + 5), (x - 1, y + 5), (x - 2, y + 2)]
    pygame.draw.polygon(surf, C.os, heart)


def _draw_hunger(surf: pygame.Surface, cx: int, cy: int, radius: int, kind: str) -> None:
    """Le signe de la faim, en bas a gauche du jeton : un bol vide sur une
    pastille rouge si elle meurt de faim (famine), ocre si sa collecte ne
    suffit plus et que sa reserve baisse (disette). Dessine a la main : une
    icone de 13 pixels ne se lit pas."""
    color = C.mauvais if kind == "famine" else C.ocre_jaune
    d = int(radius * 0.72) + 5
    x, y = cx - d, cy + d
    pygame.draw.circle(surf, C.nuit, (x, y), 9)
    pygame.draw.circle(surf, color, (x, y), 8)
    bowl = [(x - 5, y - 2), (x + 5, y - 2)] + [(x + round(5 * math.cos(a / 6 * math.pi)), y - 2 + round(5 * math.sin(a / 6 * math.pi))) for a in range(1, 6)]
    pygame.draw.polygon(surf, C.nuit, bowl)
    pygame.draw.line(surf, C.nuit, (x - 2, y + 4), (x + 2, y + 4), 2)


def _draw_beacon(surf: pygame.Surface, cx: int, cy: int, radius: int) -> None:
    """La bande choisie, vue de loin (2026-12-02 : il perdait sa bande) : un
    cercle de braise cerne de nuit, a une dizaine de pixels autour du jeton,
    qui respire (une seconde et demie) ; on le trouve d'un coup d'oeil, meme
    sur le brouillard noir."""
    beat = 0.5 + 0.5 * math.sin(pygame.time.get_ticks() / 240.0)
    r = int(radius + 11 + 5 * beat)
    size = 2 * r + 8
    g = pygame.Surface((size, size), pygame.SRCALPHA)
    pygame.draw.circle(g, (*C.nuit, 150), (size // 2, size // 2), r + 1, 4)
    pygame.draw.circle(g, (*C.braise, int(130 + 110 * (1 - beat))), (size // 2, size // 2), r, 2)
    surf.blit(g, (cx - size // 2, cy - size // 2))


def _draw_token(surf: pygame.Surface, cx: int, cy: int, color, radius: int) -> None:
    """Une bande : un jeton peint, ombre portee, reflet en haut, bord sombre."""
    pygame.draw.circle(surf, (0, 0, 0), (cx + 1, cy + 2), radius + 1)
    pygame.draw.circle(surf, _darken(color, 0.55), (cx, cy), radius + 1)
    pygame.draw.circle(surf, color, (cx, cy), radius)
    if radius >= 4:
        hi = tuple(min(255, int(c + (255 - c) * 0.45)) for c in color)
        pygame.draw.circle(surf, hi, (cx - radius // 3, cy - radius // 3), max(1, radius // 3))
    pygame.draw.circle(surf, C.nuit, (cx, cy), radius + 1, 1)
