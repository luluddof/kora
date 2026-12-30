"""LA PARTIE A L'ECRAN, COTE CARTE : la souris sur la planete, le clavier,
les ordres aux bandes (MapInput, une des bases de partie.Play).

LA CAMERA (2026-12-02, sa demande : "rendre les controles bien plus
fluides") : glisser la planete (n'importe quel bouton ; le gauche au-dela
de CLICK_SLOP pixels) garde le point saisi SOUS la souris (start_drag,
drag_to : globe.camera_holding), avec un leger elan au relachement
(end_drag, SPIN_*) qu'un clic arrete ; la molette zoome VERS la souris, en
douceur, chaque cran du meme effet (wheel_zoom : globe.zoom_step) ; les
fleches deplacent la vue (PAN_KEYS), + et - zooment (ZOOM_KEYS) ; un lieu
demande (Tab, une nouvelle) : la camera y glisse (look_at). Tout s'anime
dans camera_step, une fois par image ; la camera ne bouge jamais seule.

Un clic gauche choisit une de vos bandes, ou la fait marcher (order_move),
ou ouvre la diplomatie d'un etranger (et de son suzerain : _country_at) ;
un clic droit sur un etranger l'ATTAQUE avec la bande choisie (order_raid ;
deux clics si l'on est en paix : CONFIRM_SECONDS) ; au survol, le rapport
de force (_attack_preview). Le clavier : _on_key (PANEL_KEYS ouvrent les
onglets, ACTION_KEYS donnent les ordres d'une bande : band_action).
Les outils de selection, purs et partages : band_at_pixel,
seen_village_at_pixel, fight_at_pixel, look_hex (la camera), player_band_ids,
first_player_band, refresh_selection, next_player_band, nearest_band_of,
in_rect. Tout ordre au jeu passe par Play.issue (commands.py).
"""

from __future__ import annotations

import math

import pygame

from src.kora import (
    arbre,
    arbre_lu,
    battle as _battle,
    chiefs,
    fenetres,
    francais,
    commands,
    diplo,
    events,
    guerre,
    influence,
    influence_dite,
    laws,
    memory,
    money,
    orders,
    render_arbre,
    render_battle,
    render_tutoriel,
    render_decisions,
    render_gens,
    render_wars,
    rive,
    screens,
    sites,
    tutoriel,
    points,
    glisse,
    objectifs,
    situations,
    theme,
)
from src.kora.globe import (
    HEX_ROW_SHIFT,
    POLAR_VIEW,
    camera_holding,
    camera_matrix,
    camera_level,
    camera_moved,
    camera_rotated,
    camera_spin,
    camera_spun,
    camera_toward,
    holding_pull,
    limb_radius,
    clamp_pitch,
    colrow_of_lonlat,
    dist_from_zoom,
    ground_scale,
    hit_globe,
    lonlat_from_offset,
    lonlat_under,
    look_at_hex,
    look_at_offset,
    offset_to_xyz,
    pixel_to_hex_globe,
    point_to_globe_screen,
    ray_point,
    view_params,
    zoom_from_dist,
    zoom_step,
)
from src.kora.layout import (
    band_card_hit,
    band_screen_positions,
    can_halt,
    fight_mark_screen_pos,
    fight_panel_hit,
    HUD_HEIGHT,
    hud_hit,
    map_mode_hit,
    max_zoom_for,
    min_zoom_for,
    pan,
    side_hit,
    toast_hit,
    TREE_ZOOM_STEP,
    zoom_at,
)
from src.kora.render_panels import army_ready, commerce_ready, wars_ready
from src.kora.render_situations import banner_hit
from src.kora import render_objectifs
from src.kora.persist import load_prefs, save_prefs
from src.kora.sim import hex_inspect
from src.kora.types import Hex
from src.kora.bands import stock_max, unit_word
from src.kora.vision import is_explored, is_visible, vision_of
from src.kora.world import enter_cost_for


# Deux clics sur la meme bande d'un peuple ami en moins de ce temps : on
# confirme le raid (et la trahison du pacte).
CONFIRM_SECONDS = 3.0
PANEL_KEYS = {
    pygame.K_t: "savoirs",
    pygame.K_b: "tribu",
    pygame.K_p: "peuples",
    pygame.K_j: "journal",
}
ACTION_KEYS = {
    pygame.K_s: "split",
    pygame.K_f: "merge",
    pygame.K_TAB: "next",
    pygame.K_c: "camp",
    pygame.K_k: "deposit",
    pygame.K_h: "honor",
    pygame.K_v: "village",
    pygame.K_l: "army",
}

# LA CAMERA (2026-12-02 ; sa demande : "rendre les controles bien plus
# fluides", il perdait sa bande des le debut). Le monde reste COLLE a la
# souris quand on le glisse (globe.camera_holding), avec un leger ELAN au
# relachement qu'un clic arrete ; la molette zoome VERS la souris, en douceur
# (le zoom rejoint son but en quelques images) ; les fleches deplacent la vue
# (ZQSD / WASD sont deja des ordres : S scinder, Z la carte, D les
# decisions...) ; + et - zooment. Un clic gauche sur la carte qui bouge de
# plus de CLICK_SLOP pixels devient un glisser : l'ordre se donne au
# relachement, s'il n'a pas glisse. La camera ne bouge jamais d'elle-meme :
# seulement quand le joueur glisse, zoome, appuie sur une fleche ou demande
# un lieu (Tab, une nouvelle, "Voir") ; elle y GLISSE (LOOK_EASE), sans saut.
CLICK_SLOP = 6
# La fiche de la bande ouverte sous la souris, ou ses boutons qui changent de
# sens (une autre bande) : un clic sur elle pendant tant de secondes ne donne
# pas d'ordre (le second clic d'un double clic ; partie.GHOST_CLICK, son
# pendant pour ce qui disparait).
FRESH_CARD = 0.5
# Au plus, la vue tourne de tant de fois ce qu'a bouge la souris (drag_to).
DRAG_SWING = 3.0
# Les durees d'amorti, en secondes (exponentielles : l'essentiel est fait en
# deux ou trois fois ce temps).
ZOOM_EASE = 0.06
LOOK_EASE = 0.09
SPIN_EASE = 0.16
# L'elan se lit sur les derniers instants du glisser ; en pixels par seconde
# a l'ecran : au plus SPIN_MAX (il porte alors la vue d'environ
# SPIN_MAX * SPIN_EASE pixels), il s'arrete sous SPIN_MIN.
SPIN_WINDOW = 0.08
SPIN_MAX = 2000.0
SPIN_MIN = 25.0
# Les fleches : tant de pixels par seconde a l'ecran, a tous les zooms.
# Gauche et droite font tourner la planete sur son axe ; pres d'un pole
# (globe.POLAR_VIEW), ou ce serait faire tourner l'image, elles la deplacent
# comme haut et bas : selon l'ecran.
KEY_SPEED = 650.0
# LEUR BUTEE (MapInput._land_in_view) : un lieu connu reste au moins a tant de
# pixels a l'interieur de la carte (sous la barre du haut). Elle lit TOUS les
# lieux connus, projetes a l'ecran (known_places : par blocs de KNOWN_BLOCK x
# KNOWN_BLOCK lieux, puis lieu par lieu au bord de l'ecran). 2026-12-04, le
# testeur : "en vue lointaine, les fleches ne bougent presque pas" ; elle
# lisait 9 x 5 points de l'ecran, et une petite tache exploree qui quittait le
# point du milieu comptait comme "plus de terre" (sur sa partie, de tout loin :
# la vue s'arretait apres 2 images sur 120, ses 1 839 lieux connus encore a
# l'ecran).
KEY_MARGIN = 80
# ... et a tant de pixels du bord du disque de la planete (de tout loin, pres
# du bord, le sol s'ecrase en un fil noir : la vue s'arretait sur une planete
# qui semblait vide).
LIMB_MARGIN = 60
KNOWN_BLOCK = 8
# Le second clic d'un double clic sur le repere d'une bande qu'il vient de
# choisir : il n'y mene pas la camera (finder_click).
PICK_DOUBLE = 0.5
# UN DOUBLE CLIC NE FAIT JAMAIS DEUX FOIS UNE ACTION DE LA FICHE (2026-12-11,
# tour 8 bis, le testeur A : un double clic sur « Scinder » a coupe un clan de
# 47 en trois, 12, 12 et 23 ; la moitie choisie apres la scission etait la
# meme bande, encore assez grande, et son bouton n'avait pas change de sens) :
# un clic sur un bouton de la fiche moins de FRESH_CARD secondes apres le
# precedent (pris ou non) ne fait rien (MapInput.card_twice).
# LEVER LE CAMP PERD UN PROGRES (le campement, sa reserve au-dela de ce que la
# bande emporte, l'etape du chemin du premier village) : un premier appui
# demande, un second le fait, dans CONFIRM_SECONDS (band_action, camp_lift).

# Les touches du temps (MapInput.time_key) : elles marchent aussi par-dessus
# une fenetre ouverte (une carte, une crise, la fondation ; on_key).
TIME_KEYS = (pygame.K_SPACE, pygame.K_PAUSE, pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4, pygame.K_5)
PAN_KEYS = {
    pygame.K_LEFT: (1, 0),
    pygame.K_RIGHT: (-1, 0),
    pygame.K_UP: (0, 1),
    pygame.K_DOWN: (0, -1),
}
ZOOM_KEYS = {
    pygame.K_PLUS: 1,
    pygame.K_KP_PLUS: 1,
    pygame.K_EQUALS: 1,
    pygame.K_MINUS: -1,
    pygame.K_KP_MINUS: -1,
}


def look_hex(state, h):
    return look_at_hex(h, state.world.width, state.world.height)


def look_band(state, band):
    """La camera sur le point de l'unite (la ou son jeton est dessine), pas
    sur le centre de son lieu (le monde sans grille : points.py) ; celui de
    la semaine montree (glisse.shown_point)."""
    col, row = glisse.shown_point(state, band)
    return look_at_offset(col, row, state.world.width, state.world.height)


# Aucune figure n'est plus large (le plus gros village, de pres).
TOUCHE_MAX = 120.0


def token_at_pixel(state, x, y, zoom, globe_yaw, globe_pitch, globe_roll, sw, sh, plaques=None):
    """L'unite sous la souris : (la bande, sa place a l'ecran), ou None. LA
    SOURIS VISE CE QU'ELLE VOIT (2026-12-22, le style reel) : la figure (son
    ellipse au sol et son corps : render_gens.touche), et toujours 16 pixels
    au moins autour de sa place (un jeton ; une figure de loin). Deux figures
    qui se touchent : la plus proche de la souris ; la petite se vise donc a
    cote de la grosse. Les places sont celles du dessin (2026-12-03 : un
    jeton pres du bord de sa case, ou deux jetons serres, mettaient la souris
    sur la case voisine). SON NOM, SON NOMBRE SONT ELLE AUSSI (plaques :
    Renderer.tag_rects ; 2026-12-22, le testeur : un clic sur le nom d'une
    bande envoyait la bande choisie marcher dessous) : la plaque, dessinee
    par-dessus tout, passe avant les figures."""
    hit = None
    best = TOUCHE_MAX
    gcx, gcy, focal, dist = view_params(zoom, sw, sh, HUD_HEIGHT)
    spots = band_screen_positions(state, globe_yaw, globe_pitch, globe_roll, gcx, gcy, focal, dist)
    for band_id, (px, py, pw, ph) in (plaques or {}).items():
        if band_id in spots and px <= x < px + pw and py <= y < py + ph:
            return state.bands[band_id], spots[band_id][:2]
    for band_id, (bx, by, _radius) in spots.items():
        d = ((bx - x) ** 2 + (by - y) ** 2) ** 0.5
        if d < best and (d < 16.0 or render_gens.touche(state, state.bands[band_id], bx, by, dist, x, y)):
            best = d
            hit = (state.bands[band_id], (bx, by))
    return hit


def band_at_pixel(state, x, y, zoom, globe_yaw, globe_pitch, globe_roll, sw, sh, plaques=None):
    hit = token_at_pixel(state, x, y, zoom, globe_yaw, globe_pitch, globe_roll, sw, sh, plaques)
    return hit[0] if hit is not None else None


# Le rond du repere du conseil (render.draw_advice_marks : 14 pixels).
ADVICE_R = 15


def seen_village_at_pixel(state, x, y, zoom, globe_yaw, globe_pitch, globe_roll, sw, sh):
    """Le peuple d'un village etranger qu'on connait sous la souris : dans le
    brouillard, d'apres la memoire du joueur (memory.py) ; 0 sinon."""
    vis = vision_of(state, state.viewer)
    if vis is None:
        return 0
    gcx, gcy, focal, dist = view_params(zoom, sw, sh, HUD_HEIGHT)
    best, hit = TOUCHE_MAX, 0
    case = rive.case_px(state.world, focal, dist)
    for sid, entry in sorted(vis.sites.items()):
        q, r, kind, tid = entry[:4]
        if kind != "village" or tid == state.viewer:
            continue
        h = Hex(q, r)
        if h in vis.visible:
            continue
        # La ou il est dessine : a son point (memory.point).
        col, row = rive.lieu(state, *points.to_colrow(*memory.point(entry)), rive.rayon(True, 0, dist), case, dist)
        pos = point_to_globe_screen(col, row, state.world, globe_yaw, globe_pitch, globe_roll, gcx, gcy, focal, dist)
        if pos is None:
            continue
        d = ((pos[0] - x) ** 2 + (pos[1] - y) ** 2) ** 0.5
        if d < best and (d < 14.0 or render_gens.touche_lieu(sid, pos[0], pos[1], dist, entry[4], x, y)):
            best, hit = d, tid
    return hit


def fight_at_pixel(state, x, y, zoom, globe_yaw, globe_pitch, globe_roll, sw, sh):
    hit = None
    best = 16.0
    gcx, gcy, focal, dist = view_params(zoom, sw, sh, HUD_HEIGHT)
    for mark in state.fights:
        pos = fight_mark_screen_pos(
            mark, state.world, globe_yaw, globe_pitch, globe_roll, gcx, gcy, focal, dist
        )
        if pos is None:
            continue
        d = ((pos[0] - x) ** 2 + (pos[1] - y) ** 2) ** 0.5
        if d < best:
            best = d
            hit = mark
    return hit


def player_band_ids(state) -> list[int]:
    return sorted(b.id for b in state.bands.values() if b.tribe_id == state.viewer)


def first_player_band(state):
    ids = player_band_ids(state)
    return ids[0] if ids else None


def refresh_selection(state, selected):
    # None = rien de selectionne, voulu par le joueur : un clic sur la carte
    # montre alors la case sans deplacer personne. Une bande disparue
    # (reunie, detruite, partie) passe la selection a celle qu'elle a
    # rejointe (un clan entre au village), sinon a une autre.
    if selected is None or (selected in state.bands and state.bands[selected].tribe_id == state.viewer):
        return selected
    joined = state.__dict__.get("_joined", {}).get(selected)
    if joined in state.bands and state.bands[joined].tribe_id == state.viewer:
        return joined
    return first_player_band(state)


def next_player_band(state, selected, trail=()):
    """La bande que Tab choisit apres `selected`. LES BANDES AU MEME POINT,
    L'UNE APRES L'AUTRE (2026-12-10, tour 7, le testeur : les deux moities
    d'une scission, deux jetons colles, "il faut viser juste") : d'abord
    celles qui sont au meme point que la bande choisie, chacune une fois
    depuis celle d'ou ce Tab est parti (trail : les bandes de ce point deja
    passees, MapInput.band_action), puis le point suivant. Les villages se gerent dans leur
    ecran : Tab passe d'une bande a l'autre."""
    ids = [i for i in player_band_ids(state) if not state.bands[i].village] or player_band_ids(state)
    if not ids:
        return None
    groups: dict = {}
    for i in sorted(ids):
        b = state.bands[i]
        groups.setdefault((b.position, b.fu, b.fv), []).append(i)
    order = sorted(groups.values(), key=lambda g: g[0])
    group = next((g for g in order if selected in g), None)
    if group is None:
        return order[0][0]
    # Le tour de ce point commence a la bande d'ou ce Tab est parti (trail).
    start = trail[0] if trail and trail[0] in group else selected
    k = group.index(start)
    ring = group[k:] + group[:k]
    at = ring.index(selected)
    if at + 1 < len(ring):
        return ring[at + 1]
    if len(order) == 1:
        # Toutes au meme point : l'une apres l'autre, en rond.
        return ring[0]
    return order[(order.index(group) + 1) % len(order)][0]


def nearest_band_of(state, tid: int, near):
    bands = [b for b in state.bands.values() if b.tribe_id == tid and b.population > 0]
    if not bands:
        return None
    if near is None:
        return min(bands, key=lambda b: b.id)
    return min(bands, key=lambda b: (points.lieux(state.world, b, near), b.id))


def in_rect(rect, mx, my) -> bool:
    x, y, w, h = rect
    return x <= mx <= x + w and y <= my <= y + h


def _angle(a, b) -> float:
    dot = a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
    return math.acos(max(-1.0, min(1.0, dot)))


def known_places(state, viewer) -> list:
    """Les lieux connus (explores) d'un joueur, pour la butee des fleches :
    des blocs de KNOWN_BLOCK x KNOWN_BLOCK lieux, chacun [son centre sur la
    sphere, son rayon en radians (le coin le plus loin de sa boite : il
    contient tous ses lieux), ses lieux (colonne, rangee)]. Garde sur la
    partie et complete quand l'exploration grandit : seuls les blocs qui ont
    un lieu de plus se refont (sa partie : 1 839 lieux, quelques ms ; une
    fin de partie a 32 000 lieux : app._warm_tables, sous l'ecran de
    chargement)."""
    vis = vision_of(state, viewer)
    explored = vis.explored if vis is not None else set()
    memo = state.__dict__.get("_known_places")
    if memo is None or memo["viewer"] != viewer or len(explored) < len(memo["seen"]):
        memo = state.__dict__["_known_places"] = {"viewer": viewer, "seen": set(), "groups": {}, "blocks": {}, "list": []}
    if len(explored) == len(memo["seen"]):
        return memo["list"]
    fresh = explored - memo["seen"]
    memo["seen"] |= fresh
    groups = memo["groups"]
    size = KNOWN_BLOCK
    dirty = set()
    for h in fresh:
        row = h.r
        col = h.q + (row - (row & 1)) // 2  # world.axial_to_offset
        key = (col // size, row // size)
        cells = groups.get(key)
        if cells is None:
            cells = groups[key] = []
        cells.append((col, row))
        dirty.add(key)
    width, height = state.world.width, state.world.height
    for key in dirty:
        cells = groups[key]
        c0 = min(c for c, _r in cells) - HEX_ROW_SHIFT
        c1 = max(c for c, _r in cells) + HEX_ROW_SHIFT
        r0, r1 = min(r for _c, r in cells), max(r for _c, r in cells)
        center = offset_to_xyz((c0 + c1) / 2.0, (r0 + r1) / 2.0, width, height)
        # Le point d'une boite (longitudes, latitudes) le plus loin de son
        # centre est un de ses coins.
        radius = max(_angle(center, offset_to_xyz(c, r, width, height)) for c in (c0, c1) for r in (r0, r1))
        memo["blocks"][key] = [center, radius, cells]
    memo["list"] = list(memo["blocks"].values())
    return memo["list"]


def _place_xyz(col: int, row: int, world):
    """Le point d'un lieu, ou il est dessine (globe.hex_to_globe_screen)."""
    return offset_to_xyz(col + (HEX_ROW_SHIFT if row & 1 else -HEX_ROW_SHIFT), row, world.width, world.height)



# Les pas du point clique vers le centre du lieu au sol dessine (place_under).
AIM_STEPS = 8


def place_under(world, hx, point, drawn, ground_at) -> tuple:
    """(lieu, point) : LE LIEU SOUS LA SOURIS, LE MEME POUR LA BULLE, LE CLIC
    ET L'ARRIVEE (2026-12-11, tour 8 bis, le testeur B : la bulle disait
    « Vallée », Nourriture 3 ; le clan envoye au meme pixel arrivait sur la
    savane voisine, Nourriture 1,8, et sa fiche et sa bulle disaient
    « Savane », le jeton pose sur le vert de la vallee). Trois lieux pour un
    pixel : la case de la forme deformee (hx, globe.warp), la case du point
    (points.cell_of : la ou allait le clic, 27 % du temps une autre case,
    3,7 % un autre sol) et le sol dessine (drawn, lisse). Le lieu est celui
    du SOL DESSINE : la case du point si son sol est celui-la (le point
    clique, le jeton au pixel clique) ; sinon la case de la forme, puis ses
    voisines, la premiere de ce sol, ou l'on peut entrer, et le point le
    plus proche du clic, sur le chemin de son centre, qui soit dans cette
    case et dessine sur ce sol (ground_at : le sol dessine sous un point ;
    aucun : son centre). Aucun lieu de ce sol : la case du point, puis la
    forme, comme avant. La bulle decrit ce lieu (son sol, ses vivres), le
    clic y mene, la fiche le nomme a l'arrivee."""
    hx = world.canonicalize(hx) if hx is not None else None
    under = points.cell_of(world, *point)

    def open_(h):
        return h is not None and enter_cost_for(world, h, False) is not None

    if open_(under) and world.terrain(under) == drawn:
        return under, point
    span = 2 * world.width * points.FINE
    near = []
    if hx is not None:
        near = [hx] + sorted(
            (n for n in world.neighbors(hx) if n is not None),
            key=lambda n: _fine_gap(world, points.center(n), point, span),
        )
    for h in near:
        if h == under or not open_(h) or world.terrain(h) != drawn:
            continue
        cu, cv = points.center(h)
        if world.wrap_x:
            cu += round((point[0] - cu) / span) * span
        for k in range(1, AIM_STEPS + 1):
            p = (round(point[0] + (cu - point[0]) * k / AIM_STEPS), round(point[1] + (cv - point[1]) * k / AIM_STEPS))
            if world.wrap_x:
                p = (p[0] % span, p[1])
            if points.cell_of(world, *p) == h and ground_at(*p) == drawn:
                return h, p
        return h, None
    if open_(under):
        return under, point
    return hx, None


def _fine_gap(world, a, b, span) -> float:
    """L'ecart de deux points fins (le tour du monde compris)."""
    du = abs(a[0] - b[0])
    if world.wrap_x:
        du = min(du, span - du)
    return du * du + 3 * (a[1] - b[1]) ** 2


class MapInput:
    # --- la camera -------------------------------------------------------

    def cam_init(self) -> None:
        """L'etat des gestes de la camera (Play.__init__). La camera part nord
        en haut (roulis nul : globe.camera_holding)."""
        self.globe_roll = 0.0
        self.zoom_goal = self.zoom
        # Le zoom tel que camera_step l'a laisse (un zoom change ailleurs
        # devient le but).
        self.zoom_left = self.zoom
        # (x, y de la souris, longitude, latitude du point vise) : le zoom
        # garde ce point sous la souris ; None : vers le centre de l'ecran.
        self.zoom_anchor = None
        # La camera qui rejoint un lieu demande (Tab, une nouvelle) : (yaw, pitch).
        self.cam_goal = None
        # Le point du monde saisi par le glisser (longitude, latitude).
        self.grab = None
        # Le clic gauche sur la carte, en attendant de savoir s'il glisse.
        self.left_press = None
        # L'elan (une vitesse de rotation, repere de la camera : globe.camera_spin)
        # et les derniers instants du glisser (instant, camera).
        self.spin = None
        self.trail: list = []
        # Les fleches tenues.
        self.held: set = set()

    def cam(self) -> tuple[float, float, float]:
        """La camera : (yaw, pitch, roll)."""
        return self.globe_yaw, self.globe_pitch, self.globe_roll

    def set_cam(self, cam) -> None:
        self.globe_yaw, self.globe_pitch, self.globe_roll = cam

    def _view(self):
        return view_params(self.zoom, self.sw, self.sh, HUD_HEIGHT)

    def _cam_stop(self) -> None:
        """Le joueur reprend la main : plus d'elan, plus de camera en route."""
        self.spin = None
        self.cam_goal = None

    def camera_busy(self) -> bool:
        """La camera bouge ou va bouger a l'image suivante : la planete tenue
        (meme immobile un instant), l'elan, le zoom doux en route, la camera
        qui rejoint un lieu, les fleches tenues. Le dessin reste alors en
        image rapide (Renderer.camera_busy) : jamais de repeinture nette au
        milieu d'un geste."""
        if self.dragging or self.spin is not None or self.cam_goal is not None:
            return True
        if self.zoom_goal is not None and self.zoom_goal != self.zoom:
            return True
        return bool(self.held) and any(k in PAN_KEYS for k in self.held) and self._keys_pan()

    def start_drag(self, button: int, at) -> None:
        """Saisir la planete sous la souris (le bord du disque si a cote)."""
        self._cam_stop()
        self.zoom_anchor = None
        cx, cy, focal, dist = self._view()
        self.grab = lonlat_under((at[0] - cx) / focal, (cy - at[1]) / focal, *self.cam(), dist)
        self.dragging = True
        self.drag_button = button
        self.last_mouse = at
        self.trail = [(self.now, self.cam())]

    def drag_to(self, at, free: bool = False) -> None:
        """Le point saisi revient sous la souris (1 pour 1, a tous les zooms,
        poles compris : globe.camera_holding). free : sans borne (le zoom qui
        change pendant qu'on tient la planete). La main ne retourne jamais
        l'image : par-dessus un pole, la planete suit la main (elle reste a
        l'envers de l'autre cote, jusqu'a ce qu'on repasse le pole ou Tab)."""
        prev, self.last_mouse = self.last_mouse, at
        if self.grab is None:
            return
        cx, cy, focal, dist = self._view()
        point = ray_point((at[0] - cx) / focal, (cy - at[1]) / focal, dist)
        cam = camera_holding(*self.grab, point, *self.cam(), hand=True)
        # Tout au bord du disque, un pixel de souris fait tourner beaucoup la
        # planete : elle ne tourne jamais plus de DRAG_SWING fois ce qu'a
        # bouge la souris (pas d'a-coup) ; le point saisi glisse un peu, on
        # reprend celui du dessous. (Ce que la main demande : globe.
        # holding_pull ; le nord qui revient, un petit tour autour du point
        # tenu, a sa propre borne.)
        swing = ground_scale(dist, focal) * holding_pull(*self.grab, point, self.cam())
        limit = DRAG_SWING * math.hypot(at[0] - prev[0], at[1] - prev[1]) + 2.0
        if swing > limit and not free:
            cam = camera_toward(self.cam(), cam, limit / swing)
            self.grab = lonlat_under((at[0] - cx) / focal, (cy - at[1]) / focal, *cam, dist)
        self.set_cam(cam)
        if self.trail and self.trail[-1][0] == self.now:
            self.trail[-1] = (self.now, self.cam())
        else:
            self.trail = (self.trail + [(self.now, self.cam())])[-12:]

    def end_drag(self, fling: bool = True) -> None:
        """Lacher la planete : elle garde un peu de son elan (pas si la souris
        etait immobile au relachement), sans toucher a son axe ; elle ne
        tourne jamais seule (voir _camera_step)."""
        if self.dragging and fling and self.trail:
            then = self.now - SPIN_WINDOW
            # La camera il y a SPIN_WINDOW secondes (elle ne change qu'aux
            # mouvements notes), et maintenant.
            old = next((t for t in reversed(self.trail) if t[0] <= then), self.trail[0])
            new = self.trail[-1]
            span = max(1.0 / 120.0, self.now - max(old[0], then))
            spin = camera_spin(old[1], new[1], span)
            cx, cy, focal, dist = self._view()
            speed = ground_scale(dist, focal) * math.sqrt(sum(w * w for w in spin))
            if speed > SPIN_MAX:
                spin = tuple(w * SPIN_MAX / speed for w in spin)
            self.spin = spin if speed > SPIN_MIN * 4 else None
        self.dragging = False
        self.drag_button = 0
        self.grab = None
        self.trail = []

    def press_moved(self, at) -> None:
        """La souris bouge, le bouton gauche tenu sur la carte : au-dela de
        CLICK_SLOP pixels, le clic devient un glisser (depuis le point presse :
        le monde rattrape la souris, sans saut)."""
        press = self.left_press
        if press is None or self.dragging:
            return
        if math.hypot(at[0] - press["at"][0], at[1] - press["at"][1]) > CLICK_SLOP:
            press["dragged"] = True
            self.start_drag(1, press["at"])
            self.drag_to(at)

    def release_left(self) -> None:
        """Le bouton gauche relache : un clic sur la carte qui n'a pas glisse
        donne son ordre maintenant, la ou il a ete presse."""
        press, self.left_press = self.left_press, None
        if press is not None and not press.get("dragged"):
            self.click_map(*press["at"], press["shift"])

    def wheel_zoom(self, notches: float, at=None) -> None:
        """Zoomer de `notches` crans (positif : plus pres), vers le point sous
        `at` (la souris) s'il est sur la planete, sinon vers le centre."""
        world = self.state.world
        goal = self.zoom_goal if self.zoom_goal is not None else self.zoom
        self.zoom_goal = zoom_step(goal, notches, min_zoom_for(world, self.sw, self.sh), max_zoom_for(world))
        self.spin = None
        self.zoom_anchor = None
        if at is not None:
            cx, cy, focal, dist = self._view()
            hit = hit_globe((at[0] - cx) / focal, (cy - at[1]) / focal, *self.cam(), dist)
            if hit is not None:
                self.cam_goal = None
                self.zoom_anchor = (at[0], at[1], hit[0], hit[1])

    def look_at(self, yaw: float, pitch: float) -> None:
        """La camera rejoint (yaw, pitch), le nord en haut, en glissant
        (quelques images)."""
        self.spin = None
        self.zoom_anchor = None
        self.cam_goal = (yaw, clamp_pitch(pitch))

    def camera_step(self, dt: float) -> None:
        """Une image de la camera : le zoom qui rejoint son but (le point vise
        reste sous la souris), la camera en route vers un lieu, l'elan, les
        fleches. Rien ne bouge si le joueur ne fait rien (le dessin net de la
        planete revient des que la vue s'arrete)."""
        if self.zoom != self.zoom_left:
            # Un zoom pose d'ailleurs (une partie chargee, un essai) : c'est
            # le nouveau but, la camera ne revient pas a l'ancien.
            self.zoom_goal, self.zoom_anchor = self.zoom, None
        self._camera_step(dt)
        self.zoom_left = self.zoom

    def _camera_step(self, dt: float) -> None:
        if dt <= 0:
            return
        cx, cy, focal, dist = self._view()
        goal = self.zoom_goal
        if goal is not None and goal != self.zoom:
            h, hg = dist_from_zoom(self.zoom) - 1.0, dist_from_zoom(goal) - 1.0
            step = (math.log(hg) - math.log(h)) * (1.0 - math.exp(-dt / ZOOM_EASE))
            if abs(math.log(hg) - math.log(h) - step) < 0.004:
                self.zoom = goal
            else:
                self.zoom = zoom_from_dist(1.0 + h * math.exp(step))
            cx, cy, focal, dist = self._view()
            if self.dragging:
                self.drag_to(self.last_mouse, free=True)
            elif self.zoom_anchor is not None:
                ax, ay, lon, lat = self.zoom_anchor
                # Le point vise reste sous la souris, a toutes les latitudes
                # (globe.camera_holding : la camera qui regarde les poles ; le
                # nord revient en haut en douceur) ; de tres loin, la souris
                # hors de la planete, il glisse vers son centre.
                point = ray_point((ax - cx) / focal, (cy - ay) / focal, dist, 0.9)
                self.set_cam(camera_holding(lon, lat, point, *self.cam(), dt))
            if self.zoom == goal:
                self.zoom_anchor = None
        scale = ground_scale(dist, focal)
        if self.cam_goal is not None and not self.dragging:
            gy, gp = self.cam_goal
            dy = (gy - self.globe_yaw + math.pi) % (2.0 * math.pi) - math.pi
            dp = gp - self.globe_pitch
            # Le roulis a defaire : l'angle de l'image, pas les tours qu'il a faits.
            dr = -((self.globe_roll + math.pi) % (2.0 * math.pi) - math.pi)
            # Le roulis compte au bord de l'image (la moitie de sa hauteur).
            if scale * math.hypot(dy * math.cos(gp), dp) < 0.5 and abs(dr) * self.sh < 1.0:
                self.set_cam((self.globe_yaw + dy, gp, 0.0))
                self.cam_goal = None
            else:
                k = 1.0 - math.exp(-dt / LOOK_EASE)
                self.set_cam((self.globe_yaw + dy * k, clamp_pitch(self.globe_pitch + dp * k), self.globe_roll + dr * k))
        if self.spin is not None and not self.dragging:
            # L'elan prolonge la main sans toucher a l'axe : loin des poles,
            # l'image garde son inclinaison (nord en haut, elle le reste ;
            # penchee, elle le reste : la main, la molette ou Tab la
            # redressent). Il ne redresse rien : la planete lachee qui se
            # redressait seule tournait autour du centre de l'ecran (75 degres,
            # la bande deplacee de 250 pixels : le rejeu des gestes du second
            # testeur, 2026-12-03). Pres d'un pole, la rotation telle quelle
            # (l'inclinaison n'y a guere de sens).
            before = self.cam()
            yaw, pitch, roll = camera_spun(before, self.spin, dt)
            if abs(math.sin(pitch)) <= math.cos(POLAR_VIEW):
                roll = before[2]
            self.set_cam((yaw, pitch, roll))
            fade = math.exp(-dt / SPIN_EASE)
            self.spin = tuple(w * fade for w in self.spin)
            if scale * math.sqrt(sum(w * w for w in self.spin)) <= SPIN_MIN:
                self.spin = None
        if self.held and self._keys_pan():
            sx = sum(PAN_KEYS[k][0] for k in self.held if k in PAN_KEYS)
            sy = sum(PAN_KEYS[k][1] for k in self.held if k in PAN_KEYS)
            if sx or sy:
                self._cam_stop()
                angle = KEY_SPEED / scale * dt
                now = self.cam()
                across = self._key_turn(now, sx * angle, 0.0)
                both = self._key_turn(across, 0.0, sy * angle)
                # LA BUTEE (2026-12-02, le testeur : la fleche tenue partait
                # loin dans le noir) : les fleches ne quittent pas tout a fait
                # les terres connues ; la vue s'arrete quand la derniere
                # sortirait de l'ecran (un glisser va au-dela, la main sur la
                # planete). Une diagonale garde l'axe qui reste possible.
                cam = both
                if self._land_in_view(*now):
                    for c in (both, across, self._key_turn(now, 0.0, sy * angle)):
                        if self._land_in_view(*c):
                            cam = c
                            break
                    else:
                        cam = now
                if cam != now:
                    cam = (cam[0], cam[1], camera_level(cam[1], cam[2], camera_moved(now, cam)))
                self.set_cam(cam)

    @staticmethod
    def _key_turn(cam, across: float, up: float):
        """La camera apres un pas des fleches : `across` (radians de sol au
        centre, positif : on voit plus a gauche), `up` (positif : plus haut).
        Haut et bas, et pres d'un pole gauche et droite, deplacent l'image
        selon l'ecran (une rotation autour d'un axe de la camera) ; loin des
        poles, gauche et droite font tourner la planete sur son axe (le
        centre de la vue suit sa latitude ; dans le sens de l'ecran, meme
        l'image retournee)."""
        yaw, pitch, roll = cam
        if across:
            if abs(math.sin(pitch)) > math.cos(POLAR_VIEW):
                cam = camera_rotated(cam, (0.0, 1.0, 0.0), across)
            else:
                side = 1.0 if math.cos(roll) >= 0.0 else -1.0
                cam = (yaw + side * across / max(0.3, math.cos(pitch)), pitch, roll)
        if up:
            cam = camera_rotated(cam, (1.0, 0.0, 0.0), up)
        return cam

    def _land_in_view(self, yaw: float, pitch: float, roll: float) -> bool:
        """Un lieu connu (explore) est-il dessine a l'ecran pour cette vue, a
        KEY_MARGIN pixels au moins des bords de la carte, et a LIMB_MARGIN
        pixels au moins du bord du disque de la planete (pres du bord, le sol
        s'ecrase en un fil : de tout loin, la vue s'arretait sur une planete
        toute noire) ? TOUS les lieux connus comptent (known_places), ou
        qu'ils soient : un bloc entier dedans ou dehors se juge d'un coup (son
        rayon borne ce qu'il couvre a l'ecran), un bloc a cheval sur un bord
        lieu par lieu. La derniere reponse est gardee, et le bloc vu la
        derniere fois passe d'abord (les fleches tenues la redemandent a
        chaque image)."""
        cx, cy, focal, dist = self._view()
        blocks = known_places(self.state, self.state.viewer)
        vis = vision_of(self.state, self.state.viewer)
        known = len(vis.explored) if vis is not None else 0
        key = (yaw, pitch, roll, cx, cy, focal, dist, self.sw, self.sh, self.state.viewer, known)
        # Les dernieres reponses (a la butee, les memes vues se redemandent a
        # chaque image : la vue d'avant et les trois pas essayes).
        memo = getattr(self, "_land_memo", None)
        if not isinstance(memo, dict):
            memo = self._land_memo = {}
        if key in memo:
            return memo[key]
        m = camera_matrix(yaw, pitch, roll)
        left, right = KEY_MARGIN, self.sw - KEY_MARGIN
        top, bottom = HUD_HEIGHT + KEY_MARGIN, self.sh - KEY_MARGIN
        # Ce qui se dessine (globe.project_xyz) : devant le bord du disque ;
        # et assez loin de ce bord, a l'ecran.
        front = 0.98 / dist
        disk = focal * limb_radius(dist) - LIMB_MARGIN
        # Au plus tant de pixels par radian de sol (au centre de la vue ;
        # moins ailleurs) : un bloc de rayon r tient dans r * scale pixels.
        scale = focal / max(1e-6, dist - 1.0)

        def seen_at(p) -> bool:
            x = m[0][0] * p[0] + m[0][1] * p[1] + m[0][2] * p[2]
            y = m[1][0] * p[0] + m[1][1] * p[1] + m[1][2] * p[2]
            z = m[2][0] * p[0] + m[2][1] * p[1] + m[2][2] * p[2]
            if z < front or dist - z <= 0.04:
                return False
            sx, sy = cx + focal * x / (dist - z), cy - focal * y / (dist - z)
            return left <= sx <= right and top <= sy <= bottom and math.hypot(sx - cx, sy - cy) <= disk

        world = self.state.world

        def block_seen(block) -> bool:
            c, r, cells = block[0], block[1], block[2]
            x = m[0][0] * c[0] + m[0][1] * c[1] + m[0][2] * c[2]
            y = m[1][0] * c[0] + m[1][1] * c[1] + m[1][2] * c[2]
            z = m[2][0] * c[0] + m[2][1] * c[1] + m[2][2] * c[2]
            side = math.sqrt(max(0.0, 1.0 - z * z))
            cr, sr = math.cos(r), math.sin(r)
            if z * cr + side * sr < front:
                return False  # tout le bloc est derriere la planete
            if z >= front and dist - z > 0.04:
                sx, sy = cx + focal * x / (dist - z), cy - focal * y / (dist - z)
                reach = r * scale + 1.0
                off = math.hypot(sx - cx, sy - cy)
                if sx + reach < left or sx - reach > right or sy + reach < top or sy - reach > bottom or off - reach > disk:
                    return False  # tout le bloc est hors de la carte (ou sur le bord du disque)
                if (
                    z * cr - side * sr >= front
                    and left + reach <= sx <= right - reach
                    and top + reach <= sy <= bottom - reach
                    and off + reach <= disk
                ):
                    return True  # tout le bloc est dedans
            # A cheval sur le bord de la carte (ou de la planete) : lieu par
            # lieu (leurs points se calculent une fois, gardes dans le bloc).
            if len(block) < 4:
                block.append([_place_xyz(col, row, world) for col, row in cells])
            return any(seen_at(p) for p in block[3])

        hint = getattr(self, "_land_hint", 0)
        first = [hint] if 0 <= hint < len(blocks) else []
        seen = False
        for i in first + [i for i in range(len(blocks)) if i != hint]:
            if block_seen(blocks[i]):
                seen = True
                self._land_hint = i
                break
        if len(memo) >= 8:
            memo.pop(next(iter(memo)))
        memo[key] = seen
        return seen

    def _keys_pan(self) -> bool:
        """Les fleches deplacent la vue (pas dans l'arbre des savoirs, ni
        sous une fenetre ou un grand ecran)."""
        return not (
            self.menu_open
            or self.side_panel == "savoirs"
            or self.ui["event_open"] is not None
            or self.ui["found"] is not None
            or self.ui["situation_open"] is not None
            or screens.opened(self.ui) is not None
            or self.chat_text is not None
        )

    # --- les ordres --------------------------------------------------------

    def band_action(self, action: str, band_id=None, button: bool = False) -> None:
        target = self.selected if band_id is None else band_id
        if action == "next":
            # La bande cachee (son repere au bord de la planete dit "Tab") :
            # Tab y va ; sinon, la bande suivante. LE BOUTON « SUIVANTE » DE
            # LA FICHE (button) CHOISIT TOUJOURS LA SUIVANTE (2026-12-13, le
            # testeur de la 0.36.0 : la bande choisie sous sa propre fiche, son
            # repere dit « Tab votre clan » ; un clic sur Suivante allait
            # d'abord a ELLE, la fiche restait la sienne, il fallait un second
            # clic ; en 0.35.0, un clic suffisait). Le bouton dit « la bande
            # suivante » : c'est elle qu'il donne ; Tab, lui, tient la promesse
            # du repere (« Clic ou Tab : y aller »).
            hidden = None if button else getattr(self.renderer, "finder", None)
            if hidden is not None:
                self.find_band(hidden[1])
                return
            if not button and self.selected is not None and self.band_unseen(self.selected):
                # La bande choisie sous une fenetre ouverte (pas de repere
                # sur un panneau) : Tab y va d'abord (2026-12-11, huitieme
                # tour, le testeur A : Tribu ouverte, Tab allait a la suivante).
                self.find_band(self.selected)
                return
            # Les bandes de ce point deja passees par Tab (next_player_band) :
            # la suite d'un Tab precedent seulement.
            trail = getattr(self, "tab_trail", [])
            trail = trail if trail and trail[-1] == self.selected else []
            nxt = next_player_band(self.state, self.selected, trail)
            here = self.state.bands.get(self.selected)
            there = self.state.bands.get(nxt) if nxt is not None else None
            same = here is not None and there is not None and (here.position, here.fu, here.fv) == (there.position, there.fu, there.fv)
            self.tab_trail = (trail or [self.selected]) + [nxt] if same else [nxt]
            self.find_band(nxt)
            return
        if target is None or target not in self.state.bands:
            return
        band = self.state.bands[target]
        if band_id is None:
            # LE GESTE FAIT, SON AIDE SE TAIT (2026-12-12, tour 8 quater, le
            # testeur B : apres Scinder, la souris restee sur le bouton, son
            # aide disait encore « menez-en une ailleurs ») : les aides et les
            # bulles de ce qui est sous la souris attendent qu'elle bouge
            # (theme.hold_tips ; Renderer._band_card_body).
            theme.hold_tips(pygame.mouse.get_pos())
        if action == "camp" and band_id is None and self.camp_lift(band):
            return
        if action == "village":
            why = orders.band_actions(self.state, target).get("village", "?")
            if why:
                self.toast(why)
            elif band.village:
                self.open_village(band.village)
            else:
                self.open_found(target)
            return
        # SCINDER SUR CONSEIL (2026-12-10, tour 7, le testeur : la fiche
        # montrait la moitie qui reste, quatre fois sur quatre ; celle a
        # envoyer etait un jeton colle a l'autre) : la moitie choisie est
        # celle que le conseil envoie (situations._split_steps : "goes" ; 0
        # la moitie qui garde la bande, 1 la nouvelle), avec son repere. Le
        # plan refait apres (Play._split_follow) le confirme.
        # Et le geste fait le conseil (2026-12-12, tour 8 ter, les testeurs :
        # la moitie choisie gardait l'ancien ordre, ou recevait un autre
        # repere) : la moitie qui part marche a SON repere, celle qui reste
        # s'arrete (situations.split_orders, des ordres "goto").
        # Scinder en trois (2026-12-12, tour 8 quater) : la moitie a scinder
        # encore ("again") est choisie ; son conseil suit (le plan refait).
        goes = advice = None
        if action == "split" and band_id is None:
            tip = objectifs.marked_tip(self.state, band) if band.kind != "armee" else None
            if tip is not None and tip.get("kind") == "scinder" and (tip.get("goes") or tip.get("again") is not None):
                goes, advice = (tip["again"] if tip.get("again") is not None else tip["goes"][0]), tip

        def done(res):
            if res["msg"]:
                self.toast(res["msg"])
            elif band_id is None and res["sel"] is not None:
                self.selected = res["sel"]
                if action == "split" and goes is None and target in self.state.bands:
                    # SANS CONSEIL, LA BANDE CHOISIE LE RESTE (2026-12-12, tour 8
                    # quater, le testeur B : Scinder sur place, la fiche passait
                    # sur la nouvelle moitie, pas sur la bande du chef choisie ;
                    # Tab pour revenir). Aucune moitie ne part : la fiche ne
                    # change pas de bande. Sur conseil, elle passe a celle qui
                    # part (goes, plus bas).
                    self.selected = target
                if goes is not None and res["sel"] != target and target in self.state.bands:
                    pair = (target, res["sel"])
                    self.selected = pair[goes]
                    self.split_follow = (pair, situations.plan_rev(self.state))
                    self.state.__dict__.pop("_grow_tip", None)
                    for bid, hx in situations.split_orders(self.state, advice, pair):
                        b = self.state.bands[bid]
                        to = (b.position.q, b.position.r, *points.point_of(self.state.world, b)) if hx is None else (hx.q, hx.r)
                        self.issue(commands.make(self.me(), "goto", bid, *to))

        self.issue(commands.make(self.me(), "band", target, action), done)

    def show_grow(self) -> None:
        """UN CLIC SUR « VOTRE PAYS » MONTRE LE LIEU QUE SA BULLE CONSEILLE
        (influence_dite.montrer ; 2026-12-25) : la bande qui part est choisie,
        le lieu est un repere de conseil comme un autre (objectifs.marked_tip :
        un clic dessus donne l'ordre), la camera montre les deux. Rien a
        montrer : rien."""
        tip = influence_dite.montrer(self.state)
        if tip is None:
            return
        self.state.__dict__["_grow_tip"] = tip
        self.selected = tip["band"]
        self.look_advice_free(tip["band"], tip["marks"][0]["hex"])

    def do_advice(self, tip: dict) -> None:
        """LE GESTE D'UN CONSEIL, FAIT (la pastille du conseil sur la fiche ;
        2026-12-25, le deuxieme joueur neuf : « Scinder : une moitié au repère »
        ne scindait rien, la carte glissait, et trois personnes sont mortes de
        faim) : elle fait ce qu'elle dit, puis la camera montre ou."""
        kind, marks = tip["kind"], tip["marks"]
        band = self.selected
        if kind == "scinder":
            self.band_action("split")
        elif kind == "reunir":
            self.band_action("merge")
        elif kind == "arreter":
            self.halt_band()
        elif marks:
            self.order_move(marks[0]["hex"])
        if marks:
            self.look_advice_free(band, marks[0]["hex"])

    def camp_lift(self, band) -> bool:
        """LEVER LE CAMP SE CONFIRME (2026-12-11, tour 8 bis, le testeur A : un
        clic donne a travers la fiche effacee a leve le campement, sans
        question, et l'etape 3 du chemin etait a refaire). Le premier appui
        (le bouton, la touche C) dit ce qui sera perdu et arme le bouton
        (« Confirmer ? » : Renderer.camp_armed) ; le second, dans
        CONFIRM_SECONDS, le leve. Rend True si l'appui est garde (rien n'est
        envoye). Poser un camp, ou une troupe qui ravage : rien a confirmer."""
        here = sites.own_site_at(self.state, band) if band.kind != "armee" and not band.village else None
        if here is None or here.kind != "camp" or orders.band_actions(self.state, band.id).get("camp"):
            self.camp_armed = None
            return False
        armed = getattr(self, "camp_armed", None)
        if armed is not None and armed[0] == band.id and self.now - armed[1] <= CONFIRM_SECONDS:
            self.camp_armed = None
            return False
        self.camp_armed = (band.id, self.now)
        word, _fem = unit_word(self.state, band)
        back = min(here.store, max(0.0, stock_max(band, self.state) - band.stock))
        lost = here.store - back
        said = [f"Lever le camp ? Le campement disparaît"]
        if lost >= 1:
            said.append(f", et {lost:.0f} vivres de sa réserve ({francais.maj(word)} n'en emporte que {back:.0f})")
        path = objectifs.chemin(self.state)
        steps = (path or {}).get("steps") or []
        keep = steps[2].get("keep") if len(steps) > 2 and steps[2].get("done") else None
        if keep and keep.get("id") == here.id:
            said.append(" ; l'étape 3 du chemin du premier village sera à refaire")
        said.append(". Encore une fois (clic ou C) pour le lever.")
        self.toast("".join(said))
        return True

    def card_twice(self) -> bool:
        """UN DOUBLE CLIC NE FAIT JAMAIS DEUX FOIS UNE ACTION DE LA FICHE
        (Scinder, Camper / Lever le camp, Reunir, Deposer, Suivante, Arreter...
        ; 2026-12-11, tour 8 bis). Un clic sur un bouton de la fiche moins de
        FRESH_CARD secondes apres le precedent : rien. Chaque clic relance le
        compte (une souris qui rebondit trois fois : une action)."""
        last = getattr(self, "card_acted_at", None)
        self.card_acted_at = self.now
        return last is not None and self.now - last < FRESH_CARD

    def finder_click(self, band_id) -> None:
        """UN CLIC SUR LE REPERE DE LA BANDE CACHEE (Renderer._draw_finder) : il
        a sa couleur et sa couronne, on le prend pour elle ; il prend donc le
        clic comme elle (2026-12-11, tour 8 ; le testeur A : la bande du chef
        sous la barre du haut, il clique son repere pour la CHOISIR, la camera
        glisse pour la centrer, et son clic suivant donne un ordre la ou il ne
        visait pas). Pas encore choisie : elle est choisie, la camera ne bouge
        pas (la regle : elle ne bouge jamais seule). Deja choisie : y aller
        (find_band, comme Tab ; sa bulle le dit). Le second clic d'un double
        clic qui vient de la choisir ne fait rien (PICK_DOUBLE)."""
        if band_id is None or band_id not in self.state.bands:
            return
        if self.selected != band_id:
            self.selected = band_id
            self._picked = (band_id, self.now)
            return
        picked = getattr(self, "_picked", None)
        if picked is not None and picked[0] == band_id and self.now - picked[1] < PICK_DOUBLE:
            return
        self.find_band(band_id)

    def under_tab_click(self, kind: str, what) -> None:
        """Un clic sur l'onglet d'une chose sous une dalle (la fiche de la
        bande, une nouvelle, la colonne ; Renderer.draw_under_tabs) : une de
        vos bandes est choisie et la camera la pose dans la place libre
        (find_band, comme Tab) ; le bout de la marche ou le repere du conseil :
        la camera y va (look_free, look_advice_free). Jamais un ordre."""
        if kind == "band":
            self.find_band(what)
        elif kind == "advice":
            self.look_advice_free(what.get("band"), what["hex"])
        elif kind == "goal":
            band = self.state.bands.get(what.get("band"))
            if band is not None:
                end = self.band_marks(band)
                if end:
                    self.look_free(*end[0], marks=[glisse.shown_point(self.state, band)])

    def find_band(self, band_id) -> None:
        """Aller a une bande (Tab, le repere au bord de la planete) : elle
        est choisie, la camera glisse dessus ; de loin, le zoom de jeu revient
        aussi (2026-12-08, deuxieme tour : Tab recentrait sans zoomer, la bande
        restait un point sur la planete entiere). DEPUIS LE 2026-12-11
        (huitieme tour : « de loin » ne comptait que les jetons en points ;
        toute la planete a l'ecran, Tab ne rapprochait pas ; Tribu ouverte, la
        bande tombait sous la fenetre) : comme « Voir » (look_band_free), la
        bande et ses reperes dans la carte libre, de tres loin le zoom de jeu
        (partie_ecrans.too_far)."""
        if band_id is None or band_id not in self.state.bands:
            return
        self.selected = band_id
        self.look_band_free(self.state.bands[band_id])

    def band_unseen(self, band_id) -> bool:
        """Le jeton de cette bande, dessine, est-il hors de la vue, ou sous
        une fenetre ouverte (un panneau, un grand ecran) ? Pas dessine
        (derriere la planete : son repere le dit) ou la camera deja en route
        (un Tab juste avant) : non, Tab passe a la suivante."""
        spot = (getattr(self.renderer, "pawn_spots", None) or {}).get(band_id)
        if spot is None or self.cam_goal is not None:
            return False
        if not (0 <= spot[0] <= self.sw and HUD_HEIGHT <= spot[1] <= self.sh):
            return True
        return any(in_rect(r, spot[0], spot[1]) for r in self.renderer.panel_rects())

    def halt_band(self, band_id=None) -> None:
        """ARRETER UNE MARCHE (2026-12-08, cinquieme tour : rien ne l'arretait,
        une marche de 4 semaines partie par erreur a mene la bande en savane
        en plein hiver). L'ordre "va ou tu es" : une marche vers son propre
        point (commands "goto", comme tout ordre de marche : le multijoueur et
        la sauvegarde le voient ; la marche de l'IA ne change pas). Le bouton
        "Arrêter [Q]" de la fiche, la touche Q ; jamais un simple clic sur la
        bande (2026-12-12, tour 8 ter : il defaisait sans le dire la marche
        qui la sauvait). Une marche vers un allie (le rejoindre) ou vers un etranger
        (l'attaquer) s'arrete de meme."""
        bid = self.selected if band_id is None else band_id
        band = self.state.bands.get(bid) if bid is not None else None
        if not can_halt(self.state, band):
            return
        pos = band.position
        args = (pos.q, pos.r, *points.point_of(self.state.world, band))
        # "Le clan s'arrête là où il est" (2026-12-09, le testeur : "La
        # bande" pour un clan) : bands.unit_word.
        word, fem = unit_word(self.state, band)
        said = f"{francais.maj(word)} s'arrête là où {'elle' if fem else 'il'} est."

        def done(res):
            self.toast(res["msg"] or said)

        self.issue(commands.make(self.me(), "goto", bid, *args), done)

    def aim_at(self, mx, my, hx) -> tuple:
        """(lieu, point) : LE LIEU SOUS LA SOURIS (place_under) et le point
        ou va un clic de marche ; le survol le decrit et cherche ce que
        couterait d'y aller AU MEME POINT (objectifs.march_chips ;
        2026-12-10, tour 6 ter, le jeu pilote : le survol du lieu, compte de
        son centre, disait "-36 la-bas", et la fiche, la bande envoyee au
        point clique, "-22"). point : None si la souris n'est pas sur le
        disque (le centre du lieu)."""
        world = self.state.world
        # Une fois par pixel et par vue (le survol le demande a chaque image).
        key = (mx, my, hx, self.cam(), self.zoom, self.sw, self.sh, id(world))
        memo = getattr(self, "_aim_memo", None)
        if memo is not None and memo[0] == key:
            return memo[1]
        gcx, gcy, focal, dist = view_params(self.zoom, self.sw, self.sh, HUD_HEIGHT)
        hit = hit_globe((mx - gcx) / focal, (gcy - my) / focal, *self.cam(), dist)
        if hit is None:
            return hx, None
        col, row = colrow_of_lonlat(hit[0], hit[1], world)
        planet = self.renderer._planet_for(world)
        drawn = planet.terrain_at(hit[0], hit[1])

        def ground_at(u, v):
            return planet.terrain_at(*lonlat_from_offset(*points.to_colrow(u, v), world.width, world.height))

        got = place_under(world, hx, points.from_colrow(col, row), drawn, ground_at)
        self._aim_memo = (key, got)
        return got

    def advice_at(self, mx: int, my: int):
        """LE REPERE DU CONSEIL SOUS LA SOURIS (Renderer.my_marks : son rond) :
        {"hex", "band"...} de la bande choisie, ou None. UN CLIC SUR LUI DONNE
        L'ORDRE, TOUJOURS (2026-12-21, le deuxieme testeur : le repere etait
        pose sur un camp ou vivait un autre de ses clans ; le clic choisissait
        ce clan, aucun ordre, aucun mot, et quatre morts de faim) : il passe
        avant le jeton qui s'y trouve (Tab, ou la bande dechoisie, le prend)."""
        for mark in getattr(self.renderer, "my_marks", None) or ():
            if mark["kind"] == "advice" and mark.get("band") == self.selected and self.selected is not None:
                if (mark["at"][0] - mx) ** 2 + (mark["at"][1] - my) ** 2 <= ADVICE_R**2:
                    return mark
        return None

    def order_move(self, hx, aim=None) -> bool:
        band = self.state.bands.get(self.selected) if self.selected is not None else None
        if band is None:
            return False
        if not chiefs.obeys(self.state, band):
            self.toast(f"{orders.INDOCILE} : {chiefs.win_back(self.state, band)}.")
            return False
        if band.village:
            self.toast("Un village ne bouge pas : formez une bande [S] pour partir.")
            return False
        if band.homebound:
            self.toast(orders.HOMEBOUND + ".")
            return False
        if aim is not None:
            self.issue(commands.make(self.me(), "goto", self.selected, hx.q, hx.r, aim[0], aim[1]))
        else:
            self.issue(commands.make(self.me(), "goto", self.selected, hx.q, hx.r))
        return True

    def _attack_preview(self, foe_id: int):
        """Le rapport de force sous la souris : recalcule quand la bande, la
        proie ou la semaine changent (il cherche un chemin)."""
        band, prey = self.state.bands.get(self.selected), self.state.bands.get(foe_id)
        if band is None or prey is None:
            return None
        key = (band.id, prey.id, band.position, prey.position, band.population, prey.population, self.state.step)
        if self.preview_cache.get("key") != key:
            self.preview_cache = {"key": key, "value": orders.attack_preview(self.state, band.id, prey.id)}
        return self.preview_cache["value"]

    def plaques(self) -> dict:
        """Les plaques de la derniere image (le nom et le nombre des bandes) :
        la souris les vise comme la bande (token_at_pixel)."""
        return getattr(self.renderer, "tag_rects", None) or {}

    def _foe_under(self, mx: int, my: int):
        """La bande etrangere sous la souris, si une de vos bandes est
        choisie (le clic droit l'attaquera) ; None sinon."""
        mine = self.state.bands.get(self.selected) if self.selected is not None else None
        if mine is None or mine.tribe_id != self.state.viewer:
            return None
        hit = band_at_pixel(self.state, mx, my, self.zoom, *self.cam(), self.sw, self.sh, self.plaques())
        return hit.id if hit is not None and hit.tribe_id != self.state.viewer else None

    def _country_at(self, h, point=None) -> int:
        """Le peuple etranger dont on voit le village la, ou chez qui l'on est
        au point clique (0 : aucun, ou un peuple qu'on ne connait pas)."""
        me = self.state.viewer
        h = self.state.world.canonicalize(h) or h
        if not is_explored(self.state, h, me):
            return 0
        if is_visible(self.state, h, me):
            site = sites.site_on_hex(self.state, h)
            tid = site.tribe_id if site is not None and site.tribe_id != me else influence.chez_un_autre(self.state.world, points.center(h) if point is None else point, me)
        else:
            # Le brouillard : ce dont on se souvient (memory.py).
            seen = memory.site_at(self.state, h, me)
            zone = vision_of(self.state, me).zones.get(self.state.world._index(h))
            tid = seen[1][3] if seen is not None else (zone[0] if zone and zone[1] >= influence.ZONE_MIN else 0)
            tid = 0 if tid == me else tid
        return tid if tid and tid in diplo.contacts_of(self.state, me) else 0

    def order_raid(self, target) -> None:
        band = self.state.bands.get(self.selected) if self.selected is not None else None
        if band is None:
            return
        if not chiefs.obeys(self.state, band):
            self.toast(orders.INDOCILE + ".")
            return
        if band.village:
            self.toast("Un village ne bouge pas : formez une bande [S] pour aller raider.")
            return
        if band.homebound:
            self.toast(orders.HOMEBOUND + ".")
            return
        if target.tribe_id != self.state.viewer and guerre.at_peace(self.state, self.state.viewer, target.tribe_id):
            name = self.state.tribes[target.tribe_id].name
            if self.confirm["band"] != target.id or self.now > self.confirm["until"]:
                self.confirm["band"] = target.id
                self.confirm["until"] = self.now + CONFIRM_SECONDS
                self.toast(f"Pacte avec les {name} : clic droit encore pour attaquer (trahison, prestige -10).", True)
                return
            self.confirm["band"] = None
        self.issue(commands.make(self.me(), "march", self.selected, target.id))

    def _on_key(self, event):
        """Une touche (hors discussion) : Echap, panneaux, temps, modes de carte.

        ECHAP (2026-12-04, le testeur : "Echap ouvre le menu au lieu de
        deselectionner la bande") fait ce qu'attend un joueur de jeux de
        strategie, une chose par appui : il ferme d'abord ce qui est ouvert,
        du dessus vers le dessous (le menu, une fenetre, la liste des cartes,
        un grand ecran, un combat, un panneau, la fiche epinglee), puis il
        DESELECTIONNE la bande choisie, et seulement alors il ouvre le menu."""
        if event.key == pygame.K_ESCAPE:
            if self.menu_open:
                # Le menu est par-dessus tout : il se ferme le premier.
                self.menu_open = False
            elif self.ui["event_open"] is not None:
                self.close_event()
            elif self.ui["situation_open"] is not None:
                self.close_situation()
            elif self.ui["found"] is not None:
                self.close_found()
            elif getattr(self.renderer, "mode_menu_open", False):
                # La liste des cartes ouverte : Echap la referme (2026-12-03 ;
                # avant, il ouvrait le menu du jeu par-dessus).
                self.renderer.mode_menu_open = False
            elif screens.opened(self.ui) is not None:
                screens.close_all(self.ui)
            elif self.open_fight is not None:
                self.open_fight = None
            elif self.pinned_hex is not None and self.side_panel and getattr(self, "pin_over", None) == (self.side_panel, self.pinned_hex):
                # La fiche d'un lieu epinglee par « Voir » d'une ligne du
                # panneau ouvert : la derniere venue, elle part la premiere
                # (ScreenClicks.show_place_free ; 2026-12-12, tour 8 quater).
                self.pinned_hex = None
                self.pin_over = None
            elif self.side_panel == "savoirs" and self.tech_pick is not None and self.ui.get("tech_tab") in ("arbre", "ramure") and arbre.allume(self.state):
                # La fiche ouverte sous l'arbre (une invention, ce qui approche) : elle part la premiere (2026-12-29, le sixieme joueur neuf : Echap fermait tout l'ecran).
                self.tech_pick = None
            elif self.side_panel == "savoirs" and self.ui.get("arbre_de") is not None:
                # L'arbre d'un autre peuple : on revient a sa fiche.
                self.side_click("arbre_fiche")
            elif self.side_panel:
                self.side_panel = None
            elif self.pinned_hex is not None:
                self.pinned_hex = None
            elif self.selected is not None:
                # Rien d'ouvert : la bande choisie ne l'est plus (sa fiche
                # s'en va ; refresh_selection garde ce choix).
                self.selected = None
            else:
                self.menu_open = True
                # Ouvert sous la souris immobile : rien ne s'allume ni ne se
                # prend avant qu'elle bouge (fenetres.hold_still ; 2026-12-12,
                # tour 8 quater).
                fenetres.hold_still("menu")
        elif self.menu_open or self.ui["event_open"] is not None or self.ui["found"] is not None or self.ui["situation_open"] is not None:
            # Une fenetre prend les touches, sauf celles du TEMPS (2026-12-20 :
            # le joueur le tient ; elle reste ouverte). Le menu les prend
            # toutes. SUR UNE CARTE, UN CHIFFRE EST CELUI DU CHOIX (le testeur
            # 1 de la 0.37 : les choix portent « 1. 2. 3. » ; sa touche 1
            # relancait le temps derriere la carte, qui se decidait d'office) :
            # elle prend le choix qui porte ce numero, jamais une vitesse.
            if self.menu_open or event.key not in TIME_KEYS:
                pass
            elif self.ui["event_open"] is not None and event.key not in (pygame.K_SPACE, pygame.K_PAUSE):
                lay = self.renderer.event_hits.get("modal") if isinstance(self.renderer.event_hits, dict) else None
                if lay is not None and event.key - pygame.K_1 in lay["options"]:
                    self.choose_option(event.key - pygame.K_1)
            else:
                self.time_key(event.key)
        elif self.side_panel == "savoirs" and event.key in (
            pygame.K_LEFT, pygame.K_RIGHT, pygame.K_UP, pygame.K_DOWN,
            pygame.K_PLUS, pygame.K_KP_PLUS, pygame.K_EQUALS, pygame.K_MINUS, pygame.K_KP_MINUS,
        ):
            # Fleches : se deplacer dans l'arbre ; + et - : zoomer.
            tlay = self.renderer.side_hits.get("tech")
            if tlay:
                view = tlay["view"]
                step = {pygame.K_LEFT: (120, 0), pygame.K_RIGHT: (-120, 0), pygame.K_UP: (0, 90), pygame.K_DOWN: (0, -90)}.get(event.key)
                if step is not None:
                    self.ui["tech_cam"] = pan(tlay["cam"], view, tlay["world"], *step)
                else:
                    zin = event.key in (pygame.K_PLUS, pygame.K_KP_PLUS, pygame.K_EQUALS)
                    self.ui["tech_cam"] = zoom_at(tlay["cam"], view, tlay["world"], view[0] + view[2] / 2, view[1] + view[3] / 2, TREE_ZOOM_STEP if zin else 1.0 / TREE_ZOOM_STEP)
        elif event.key in PAN_KEYS:
            # Les fleches : la vue se deplace tant qu'on les tient (camera_step).
            self.held.add(event.key)
        elif event.key in ZOOM_KEYS:
            # + et - : un cran de zoom, vers le centre de l'ecran.
            self.wheel_zoom(ZOOM_KEYS[event.key])
        elif event.key in TIME_KEYS:
            self.time_key(event.key)
        elif event.key == pygame.K_F1:
            # le tutoriel : l'ouvrir (la ou on l'avait laisse) ou le fermer
            tutoriel.guide_toggle(self)
        elif event.key == pygame.K_F3:
            # la fiche du moteur : l'image, la semaine, la vitesse tenue
            self.show_engine = not self.show_engine
        elif event.key == pygame.K_F5:
            if self.mp is not None and self.mp.role != "host":
                self.toast("C'est l'hôte qui sauvegarde la partie.")
            else:
                self.persist()
                self.toast("Partie sauvegardée.")
        elif event.key == pygame.K_l and self.ui.get("village_open") is not None:
            # L'ecran d'un village ouvert : [L] fait ce que dit son bouton
            # « Lever la compagnie [L] » (la levee choisie, de CE village).
            self.village_click("vraise")
        elif event.key in ACTION_KEYS:
            self.band_action(ACTION_KEYS[event.key])
        elif event.key in PANEL_KEYS:
            key = PANEL_KEYS[event.key]
            if key == "savoirs" and (self.side_panel != key or self.ui.get("arbre_de") is not None):
                self.open_savoirs()  # le votre, meme de l'arbre d'un autre
            else:
                self.side_panel = None if self.side_panel == key else key
                screens.close_all(self.ui)
        elif event.key == pygame.K_m:
            if not commerce_ready(self.state):
                self.toast("Le commerce vient avec le premier village.")
                return None
            self.open_screen("commerce", toggle=True)
        elif event.key == pygame.K_g:
            if not money.has_money(self.state, self.state.viewer):
                self.toast("Le trésor vient avec Valeurs d'échange.")
                return None
            self.open_screen("tresor", toggle=True)
        elif event.key == pygame.K_q:
            # Arreter la marche de la bande choisie (halt_band).
            self.halt_band()
        elif event.key == pygame.K_o:
            # Deplier, replier la fiche de la bande (WindowDrag.card_toggle).
            self.card_toggle()
        elif event.key == pygame.K_z:
            self.renderer.map_mode = "relief" if self.renderer.map_mode == "zones" else "zones"
        elif event.key == pygame.K_a:
            if not army_ready(self.state) and not wars_ready(self.state):
                self.toast("L'armée vient avec le premier village.")
                return None
            self.open_war_room(render_wars.ARMY)
        elif event.key == pygame.K_d:
            if not render_decisions.decisions_ready(self.renderer, self.state, self.ui):
                self.toast("Les décisions viennent avec le premier village.")
                return None
            self.open_screen("decisions", toggle=True)
        elif event.key == pygame.K_w:
            if not wars_ready(self.state) and not army_ready(self.state):
                self.toast("Les guerres se déclarent avec Messagers et serments (la diplomatie vient avec les villages).")
                return None
            self.open_war_room(None)
        elif event.key == pygame.K_n:
            if not laws.available(self.state, self.state.viewer):
                self.toast("Les lois viennent avec Valeurs d'échange ou Nombres additifs.")
                return None
            self.open_screen("pays", toggle=True)
        elif event.key == pygame.K_i:
            self.renderer.map_mode = "relief" if self.renderer.map_mode == "tournants" else "tournants"
        elif event.key == pygame.K_u:
            self.renderer.map_mode = "relief" if self.renderer.map_mode == "suzerains" else "suzerains"
        elif event.key == pygame.K_r:
            self.renderer.map_mode = "relief" if self.renderer.map_mode == "ressources" else "ressources"
        elif event.key == pygame.K_x:
            self.renderer.map_mode = "relief" if self.renderer.map_mode == "commerce" else "commerce"
        elif event.key == pygame.K_e:
            waiting = [p for p in events.pending(self.state, self.state.viewer) if p.uid not in self.ui["answered"]]
            if waiting:
                # Ouverte par E, la souris ou qu'elle soit : sous elle, elle
                # attend qu'elle bouge, comme une carte ouverte seule
                # (2026-12-12, tour 8 quater, le testeur A : un choix allume,
                # le clic sans bouger pris ; open_event, event_still_click).
                self.open_event(waiting[0].uid)

    def time_key(self, key: int) -> None:
        """Une touche du temps (TIME_KEYS) : Espace ou Pause l'arrete et le
        relance, 1 a 5 choisissent la vitesse. Apres un arret que le joueur a
        demande et n'a pas vu, elle le redit d'abord (partie.STOP_TOLD)."""
        if key in (pygame.K_SPACE, pygame.K_PAUSE):
            # Espace, ou la touche Pause des claviers (celle des jeux de strategie).
            self.toggle_pause("Espace" if key == pygame.K_SPACE else "Pause")
        else:
            self.set_speed(key - pygame.K_0, key=True)

    def _on_click(self, event, defer: bool = False):
        """Un bouton de souris : glisser la carte (droit, milieu ; gauche sur
        la carte), viser un ecran, une bande, une case (gauche). defer (la
        vraie boucle, Play._on_event) : sur la carte, le clic gauche attend le
        relachement (un clic, ou un glisser : release) ; sans defer (un appel
        direct), c'est un clic entier."""
        self.selected = refresh_selection(self.state, self.selected)
        # Un clic arrete l'elan et la camera en route.
        self._cam_stop()
        tlay = self.renderer.side_hits.get("tech") if self.side_panel == "savoirs" else None
        tag = (self.renderer.hud_hits or {}).get("pause_tag") if isinstance(self.renderer.hud_hits, dict) else None
        if event.button == 3 and tag and in_rect(tag, *event.pos):
            # Le clic droit sur l'etiquette d'un arret : les Reglages, ou se
            # choisissent les arrets (sa bulle le promet : render.
            # STOP_PREFS_HINT ; 2026-12-12, tour 8 quater, le testeur B).
            self.settings.show()
            return None
        if event.button in (2, 3) and tlay and in_rect(tlay["view"], *event.pos):
            self.tech_drag = event.button
            self.last_mouse = event.pos
            return None
        if event.button in (2, 3):
            mx, my = event.pos
            on_card = render_tutoriel.tuto_hit(self.renderer.tuto_hits, mx, my) is not None
            if (
                side_hit(self.renderer.side_hits, mx, my) is None
                and not screens.under_mouse(self.renderer, self.ui, mx, my)
                and not on_card
            ):
                # Glisser la planete, meme depuis une fiche posee sur la carte
                # (la fiche de l'unite, la colonne de gauche : 2026-12-02) ; mais
                # rien sous l'interface (2026-11-27) : un clic droit sur la barre,
                # une fiche, la colonne de gauche n'attaque pas l'etranger dessous.
                self.start_drag(event.button, event.pos)
                if event.button == 3:
                    foe = None if self.renderer.covered(mx, my) or self.ghost_click(mx, my) else self._foe_under(mx, my)
                    self.right_press = {"at": event.pos, "target": foe}
        elif event.button == 1:
            mx, my = event.pos
            ui_hit = hud_hit(self.renderer.hud_hits, mx, my)
            if ui_hit == "pause":
                self.toggle_pause()
                return None
            if ui_hit == "pause_tag":
                # L'etiquette : venue seule, la pause mene a sa cause.
                self.pause_tag_click()
                return None
            if isinstance(ui_hit, tuple) and ui_hit[0] == "speed":
                self.set_speed(ui_hit[1])
                return None
            # Les medaillons des crises et conjonctures sont DANS la barre du
            # haut : leur clic passe avant celui de la barre.
            sit_uid = banner_hit(self.renderer.situation_hits, mx, my)
            if sit_uid is not None:
                self.open_situation(sit_uid)
                return None
            if ui_hit in ("age", "savoir"):
                # Le marqueur d'age, le savoir en cours ou a choisir : l'arbre ;
                # la derniere invention (l'arbre pousse tout seul) : elle, dans l'arbre.
                nd = render_arbre.barre(self.state) if ui_hit == "savoir" and arbre.allume(self.state) else None
                self.montrer_invention(nd.n) if nd is not None else self.open_savoirs()
                return None
            if ui_hit == "season":
                # La saison de la barre est celle d'une bande : on y va.
                shown = self.renderer.hud_hits.get("season_shown") or (None, None, None)
                self.find_band(shown[2])
                return None
            if isinstance(ui_hit, tuple) and ui_hit[0] == "account":
                # Les sicles : l'ecran du tresor.
                if ui_hit[1] == "argent":
                    self.open_screen("tresor")
                return None
            if ui_hit == "bar":
                return None
            # Le tutoriel : sa fiche (par-dessus les ecrans).
            th = render_tutoriel.tuto_hit(self.renderer.tuto_hits, mx, my) if tutoriel.is_open(self.ui) else None
            if th is not None:
                self.tuto_click(th)
                return None
            scr, schoice = screens.hit(self.renderer, self.ui, mx, my)
            if scr is not None:
                # Le grand ecran ouvert (screens.py) prend le clic ;
                # un clic hors de lui (et des onglets) le ferme.
                if schoice is not None:
                    if schoice != "panel":
                        self.screen_clicks[scr.name](schoice)
                    return None
                if side_hit(self.renderer.side_hits, mx, my) is None:
                    screens.close_all(self.ui)
                    return None
            choice = side_hit(self.renderer.side_hits, mx, my)
            if choice == "tview" and (tree := self.renderer.side_hits.get("tech") or {}).get("arbre"):
                # L'arbre qui pousse : l'invention sous la souris (0 : le vide).
                choice = f"noeud:{render_arbre.sous(tree, mx, my)}"
            if self.side_panel == "savoirs" and isinstance(choice, str) and (choice.startswith(("tech:", "noeud:")) or choice == "tview"):
                self.tech_drag = 1
                self.last_mouse = (mx, my)
                self.tech_press.update({"at": (mx, my), "moved": False, "pick": choice if choice != "tview" else None})
                return None
            if choice is not None:
                self.side_click(choice)
                return None
            # LES FENETRES AVANT CE QU'ELLES COUVRENT (2026-12-09 : elles se
            # deplacent, fenetres.py) : la fiche d'un combat et la dalle de
            # bataille sont dessinees par-dessus la legende, le bouton des
            # cartes, la colonne de gauche et les nouvelles ; elles prennent le
            # clic d'abord.
            if self.open_fight is not None:
                fhit = fight_panel_hit(self.renderer.fight_hits, mx, my)
                if fhit == "close" or fhit == "panel":
                    if fhit == "close":
                        self.open_fight = None
                    return None
            bhit = render_battle.hit(self.renderer.battle_hits, mx, my)
            if bhit is not None:
                bt = next((x for x in _battle.battles(self.state) if x.uid == self.renderer.battle_hits.get("uid")), None)
                if bt is not None and bhit == "retreat":
                    mine_band = next((b for b in bt.attackers + bt.defenders if b in self.state.bands and self.state.bands[b].tribe_id == self.me()), None)
                    if mine_band is not None:
                        self.issue(commands.make(self.me(), "battle_retreat", mine_band))
                elif bt is not None and bhit == "see":
                    self.show_place(bt.hex)
                self.renderer.mode_menu_open = False
                return None
            # La carte des grands tournants : une ligne de sa legende le choisit.
            pick = next((tid for tid, rect in self.renderer.turning_hits.items() if in_rect(rect, mx, my)), None)
            if pick is not None:
                self.renderer.turning_pick = pick
                return None
            if not self.renderer.mode_menu_open and self._card_click(mx, my):
                # La fiche de la bande, dessinee par-dessus la colonne de gauche
                # et le bouton des cartes : le joueur la pose ou il veut
                # (2026-12-20). La liste des cartes, ouverte, est sur elle.
                return None
            mode = map_mode_hit(self.renderer.mode_hits, mx, my)
            if mode == "menu":
                self.renderer.mode_menu_open = not self.renderer.mode_menu_open
                return None
            if mode is not None:
                self.renderer.map_mode = mode
                self.renderer.mode_menu_open = False
                return None
            if self.renderer.mode_menu_open:
                # Un clic ailleurs referme la liste des modes.
                self.renderer.mode_menu_open = False
                return None
            line = getattr(self.renderer, "pays_rect", None)
            if line is not None and in_rect(line, mx, my):
                self.show_grow()
                return None
            # La colonne de gauche (render_objectifs) : une alerte mene ou agir ;
            # le titre du chemin du premier village le replie ou le deplie.
            act = render_objectifs.alert_hit(self.renderer, mx, my)
            if act is not None:
                self.alert_click(act)
                return None
            goal = render_objectifs.goal_hit(self.renderer, mx, my)
            if goal is not None and goal.startswith("act:"):
                # Une etape qui montre quelque chose (la terre a cultiver, la
                # bande qui fondera) : comme une alerte.
                self.alert_click(goal[4:])
                return None
            if goal is not None and goal.startswith("tech:"):
                # Une etape qui est un savoir : l'arbre s'ouvre sur lui.
                self.open_tree(goal[5:])
                return None
            if goal is not None:
                # Plie ou deplie, il le reste d'une partie a l'autre
                # (reglages.json : 2026-12-20, ce qu'il regle reste regle).
                self.ui["goal_folded"] = not self.ui.get("goal_folded", True)
                save_prefs(load_prefs() | {render_objectifs.FOLD_PREF: self.ui["goal_folded"]})
                return None
            card_uid = next(
                (uid for uid, rect in self.renderer.event_hits.items() if isinstance(uid, int)
                 and rect[0] <= mx <= rect[0] + rect[2] and rect[1] <= my <= rect[1] + rect[3]),
                None,
            ) if isinstance(self.renderer.event_hits, dict) else None
            if card_uid is not None:
                # Sa pastille : la carte s'ouvre au milieu ; si elle couvre
                # la souris, elle attend qu'elle bouge (open_event).
                self.open_event(card_uid)
                return None
            finder = getattr(self.renderer, "finder", None)
            if finder is not None and in_rect(finder[0], mx, my):
                self.finder_click(finder[1])
                return None
            edge = getattr(self.renderer, "advice_edge", None)
            if edge is not None and in_rect(edge[0], mx, my):
                # Le repere du conseil pose au bord (son lieu hors de l'ecran) :
                # la camera y va, comme la pastille du conseil ; rien n'est
                # ordonne (2026-12-11, tour 8 bis).
                self.look_advice_free(self.selected, edge[1])
                return None
            tab = next((t for t in (getattr(self.renderer, "under_tabs", None) or ()) if in_rect(t[0], mx, my)), None)
            if tab is not None:
                # L'ONGLET D'UNE CHOSE SOUS UNE DALLE (Renderer.draw_under_tabs ;
                # 2026-12-12, tour 8 quater : plus de fenetre percee dans la
                # fiche, qui cachait son texte et la moitie de ses boutons) :
                # la camera y va, la bande est choisie ; jamais un ordre.
                self.under_tab_click(tab[1], tab[2])
                return None
            if self.open_fight is None:
                hit_toast = toast_hit(self.renderer.toast_hits, mx, my)
                if hit_toast is not None:
                    n = arbre_lu.nommee(self.state, self.state.viewer, hit_toast["text"]) if hit_toast.get("action") == "tab_savoirs" and arbre.allume(self.state) else 0
                    if n:
                        self.montrer_invention(n)  # l'invention que nomme la nouvelle
                    elif hit_toast.get("action"):
                        # La nouvelle de la recherche qui attend : l'arbre.
                        self.alert_click(hit_toast["action"])
                    else:
                        self.show_place(hit_toast.get("hex"))
                    return None
            if self._card_click(mx, my):
                return None
            pin = getattr(self.renderer, "pin_rect", None)
            if pin and in_rect(pin, mx, my):
                # La fiche epinglee d'un lieu : un clic sur elle la ferme (sa
                # croix le montre).
                self.pinned_hex = None
                return None
            if self.renderer.covered(mx, my):
                # Dessine par-dessus la carte sans etre un bouton (une nouvelle
                # sans lieu, une fiche, une legende, le corps du chemin) : le
                # clic s'arrete la, il ne donne pas d'ordre sur la carte.
                return None
            if self.ghost_click(mx, my):
                # Ce qui etait la il y a un instant (une nouvelle effacee, une
                # carte fermee d'un double clic) : pas d'ordre (Play.ghost_click).
                return None
            shift = bool(pygame.key.get_mods() & pygame.KMOD_SHIFT)
            if defer:
                # Sur la carte : un clic ou un glisser ? Le relachement le dira
                # (release : l'ordre part si la souris n'a pas glisse).
                self.left_press = {"at": (mx, my), "shift": shift}
                return None
            return self.click_map(mx, my, shift)

    def _card_click(self, mx: int, my: int) -> bool:
        """Un clic dans la fiche de la bande (render_fiche.py) : un ordre, la
        pointe qui la deplie, la pastille du conseil, ou rien (son fond). True :
        il est pour elle."""
        if band_card_hit(self.renderer.band_hits, mx, my) is None:
            return False
        fresh = getattr(self.renderer, "card_fresh", None)
        if fresh is not None and self.now - fresh[0] <= FRESH_CARD and in_rect(fresh[1], mx, my):
            # La fiche de la bande vient de s'ouvrir sous la souris, ou ses
            # boutons de changer de sens (une autre bande : Scinder,
            # Suivante) : le second clic d'un double clic par reflexe ne
            # donne pas d'ordre (2026-12-11, huitieme tour ; render_fiche._fresh).
            return True
        advice = (self.renderer.band_hits or {}).get("advice")
        if advice is not None and in_rect(advice[0], mx, my):
            # La pastille du conseil : son geste (do_advice).
            if not self.card_twice():
                self.do_advice(advice[1])
            return True
        card = band_card_hit(self.renderer.band_hits, mx, my)
        if (card in ("halt", "fold") or card in orders.ACTIONS) and self.card_twice():
            # Le second clic d'un double clic sur un bouton de la fiche.
            return True
        if card == "halt":
            self.halt_band()
        elif card == "fold":
            self.card_toggle()
        elif card in orders.ACTIONS:
            self.band_action(card, button=True)
        return True

    def click_map(self, mx: int, my: int, shift: bool = False):
        """Un clic gauche sur la carte (pas sur l'interface) : une epee (le
        combat), une de vos bandes (la choisir ; Maj : la rejoindre), un
        village a vous (son ecran), un etranger (sa diplomatie), sinon le
        lieu : la bande choisie y marche (au point exact du clic)."""
        sword = fight_at_pixel(self.state, mx, my, self.zoom, *self.cam(), self.sw, self.sh)
        if sword is not None:
            self.open_fight = sword
            return None
        if self.open_fight is not None:
            self.open_fight = None
            return None
        advice = None if shift else self.advice_at(mx, my)
        if advice is not None:
            band = self.state.bands.get(self.selected)
            if band is not None and objectifs.advice_mark(self.state, band, advice["hex"]) is not None:
                # « ½ » : la moitie y va, pas la bande entiere (2026-12-25).
                self.band_action("split")
            else:
                self.order_move(advice["hex"])
            self.hover_quiet = (mx, my)
            return None
        hit = band_at_pixel(self.state, mx, my, self.zoom, *self.cam(), self.sw, self.sh, self.plaques())
        if hit is not None and hit.tribe_id == self.state.viewer and hit.village and not shift:
            # Un clic sur un de vos villages ouvre son ecran.
            self.selected = hit.id
            self.open_village(hit.village)
            return None
        if hit is not None and hit.tribe_id == self.state.viewer:
            if shift and self.selected not in (None, hit.id):
                # Rejoindre : les deux bandes se reunissent.
                band = self.state.bands.get(self.selected)
                if band is not None and chiefs.obeys(self.state, band):
                    self.issue(commands.make(self.me(), "march", self.selected, hit.id))
                else:
                    self.toast(orders.INDOCILE + ".")
            elif self.selected == hit.id:
                # LA BANDE CHOISIE ELLE-MEME : elle RESTE CHOISIE, et UN
                # SIMPLE CLIC SUR ELLE NE DEFAIT JAMAIS SON ORDRE (2026-12-12,
                # tour 8 ter, le testeur A, sa_partie an 5 sem. 18 : il
                # recliquait sa bande en marche, vue par sa fenetre sous la
                # fiche, pour verifier que c'etait elle ; le clic l'a arretee
                # et a defait la marche qui la sauvait de la faim, sans rien
                # demander). Arreter, c'est Q ou le bouton « Arrêter » de la
                # fiche (halt_band) ; Echap la dechoisit (2026-12-11, tour 8
                # bis : qui la recliquait la perdait, sa fiche partie).
                pass
            else:
                self.selected = hit.id
                self._picked = (hit.id, self.now)
        elif hit is not None:
            # Un clic gauche sur un autre peuple : sa diplomatie (on
            # l'attaque au clic droit).
            self.open_diplomacy(hit.tribe_id)
        elif (
            seen := seen_village_at_pixel(self.state, mx, my, self.zoom, *self.cam(), self.sw, self.sh)
        ) and seen in diplo.contacts_of(self.state, self.state.viewer):
            # Une ville connue, meme dans le brouillard : sa diplomatie.
            self.open_diplomacy(seen)
        else:
            gcx, gcy, focal, dist = view_params(self.zoom, self.sw, self.sh, HUD_HEIGHT)
            hx = pixel_to_hex_globe(mx, my, self.state.world, *self.cam(), gcx, gcy, focal, dist)
            if hx is not None:
                # Le lieu que la bulle decrivait (place_under) : celui ou va
                # la marche, et celui qu'un clic examine.
                hx, aim = self.aim_at(mx, my, hx)
                if self.selected is not None:
                    self.order_move(hx, aim)
                    # LE CLIC A FAIT SON OEUVRE (2026-12-11, tour 8 bis, le
                    # testeur A : apres chaque ordre, la souris restee sur le
                    # but, la bulle du lieu, treize lignes, s'ouvrait sur la
                    # bande ou sa fiche) : pas de bulle du lieu tant que la
                    # souris n'a pas bouge (partie.Play : hover_quiet).
                    self.hover_quiet = (mx, my)
                    # Un ordre de marche n'epingle pas la fiche du lieu
                    # (2026-12-03, deux testeurs : un encadre "Vallee" restait
                    # en bas a gauche apres chaque ordre, sans dire pourquoi).
                    return None
                other = self._country_at(hx, aim)
                if other:
                    self.open_diplomacy(other)
                    return None
                # Aucune bande choisie : le clic EXAMINE le lieu (sa fiche
                # s'epingle en bas a gauche ; un clic sur elle, ou Echap, l'ote).
                info = hex_inspect(self.state, hx)
                if info is None:
                    self.pinned_hex = None
                elif self.pinned_hex == info["hex"]:
                    self.pinned_hex = None
                else:
                    self.pinned_hex = info["hex"]
