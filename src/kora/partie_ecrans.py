"""LA PARTIE A L'ECRAN, COTE ECRANS : les grands ecrans, les fenetres et
les panneaux lateraux (ScreenClicks, une des bases de partie.Play).

Un grand ecran (screens.SCREENS : le village, le commerce, le tresor, le
pays, l'armee et les guerres) a ici sa methode de clic (village_click,
trade_click, treasury_click, country_click, wars_click et army_click) ; ses
mises en page et ses dessins sont dans render_<x>.py. Aussi : la fenetre de
fondation (open_found, found_click), les cartes d'evenements (open_event),
les situations (open_situation, situation_click), la diplomatie d'un peuple
(open_diplomacy), les onglets lateraux (side_click : savoirs, tribu,
peuples, journal). Tout ordre au jeu passe par Play.issue (commands.py) ;
ouvrir et fermer, par screens.py.
"""

from __future__ import annotations

import math

import pygame

from src.kora import (
    arbre,
    arbre_lu,
    batiments,
    chiefdom,
    chiefs,
    commands,
    diplo,
    decisions,
    events,
    fenetres,
    goods,
    grain,
    learning,
    money,
    objectifs,
    orders,
    partie_carte,
    persist,
    places,
    render_arbre,
    render_fiche,
    render_panels,
    render_tech,
    render_treasury,
    render_tutoriel,
    render_decisions,
    render_wars,
    screens,
    situations,
    tech,
    theme,
    troupes,
    tutoriel,
    villages,
    wars,
)
from src.kora import glisse
from src.kora.gamestate import log_of
from src.kora.globe import HEX_ROW_SHIFT, limb_radius, lonlat_from_offset, look_at_offset, north_up_holding, point_to_globe_screen, ray_point, view_params
from src.kora.layout import FILTER_BY_HIT, HUD_HEIGHT, TAB_W, TREE_ZOOM_STEP, clamp_people_top, focus_zoom_for, people_thumb, side_hit, side_layout, zoom_at
from src.kora import points
from src.kora.world import axial_to_offset
from src.kora.sim import player_home_hex
from src.kora.situations import SPECS
from src.kora.types import Hex

# Suivant eteint (une etape a geste), clique : ce qu'il attend, a la souris
# (ScreenClicks.tuto_click).
TUTO_WAIT_NOTE = "D'abord ce qui est à faire, ou Passer pour sauter l'étape."

# Les gestes de l'ecran Peuples qui ne se defont pas : un second clic les
# confirme (ce que dit le premier).
CONFIRM_TWICE = {
    "revolte": "Cliquez encore pour vous révolter : leur pays vous fera la guerre.",
    "affranchir": "Cliquez encore pour les affranchir : leur tribut et leurs guerriers s'en vont.",
}


class WindowDrag:
    """LES FENETRES DEPLACABLES (fenetres.py ; 2026-12-09) : appuyer sur la
    barre de titre d'une fenetre l'attrape, la souris la promene, relacher
    la pose. Ce geste ne fait RIEN d'autre : ni a l'appui ni au relacher, il
    ne fait pas glisser la carte, ne choisit pas de bande, ne donne pas
    d'ordre (les evenements de la souris s'arretent ici). L'ecart de chaque
    fenetre ouverte : win_moves (le Renderer le lit : r.moved) ; une fenetre
    fermee l'oublie (fenetres.forget).
    LA FICHE DE LA BANDE, ELLE, GARDE SA PLACE ET SON PLI (2026-12-20, sa
    demande ; fenetres.KEPT, render_fiche.py) : d'une bande a l'autre, et d'une
    partie a l'autre (reglages.json, « fiche » : card_load, card_save) ; un
    double clic sur son titre la remet a sa place de depart."""

    def card_load(self) -> None:
        """La fiche de la bande comme le joueur l'a laissee (persist.load_prefs) :
        son ecart a sa place de depart, depliee ou non. Un fichier abime :
        sa place de depart, repliee."""
        got = persist.load_prefs().get("fiche")
        got = got if isinstance(got, dict) else {}
        self.card_open = got.get("depliee") is True
        # A-t-il deja choisi (deplier, replier) ? Sinon, la fin du tutoriel la
        # laisse depliee (card_shown_open).
        self.card_chosen = "depliee" in got
        # Le tutoriel la montre depliee, sauf si le joueur l'y a repliee.
        self.card_tuto: bool | None = None
        self._card_title_at = None
        place = got.get("place")
        if isinstance(place, (list, tuple)) and len(place) == 2 and all(isinstance(v, (int, float)) and abs(v) < 1e5 for v in place):
            self.win_moves["card"] = (int(place[0]), int(place[1]))

    def card_save(self) -> None:
        off = tuple(self.win_moves.get("card") or (0, 0))
        fiche = {"place": list(off) if off != (0, 0) else None}
        if self.card_chosen:
            fiche["depliee"] = bool(self.card_open)
        persist.save_prefs(persist.load_prefs() | {"fiche": fiche})

    def card_shown_open(self) -> bool:
        """La fiche est-elle depliee a l'ecran ? Pendant le tutoriel, oui (il
        nomme ses boutons), sans changer le choix du joueur."""
        if tutoriel.is_open(self.ui):
            self._card_taught = True
            return True if self.card_tuto is None else self.card_tuto
        self.card_tuto = None
        if getattr(self, "_card_taught", False):
            # LE TUTORIEL FINI, ELLE RESTE COMME IL L'A MONTREE (2026-12-20, le
            # testeur 1 de la 0.37 : elle se repliait seule en icones sans
            # nom, juste apres qu'il avait appris ses boutons) ; c'est lui qui
            # la replie (O : la derniere fiche du tutoriel le dit).
            self._card_taught = False
            if not self.card_chosen:
                self.card_open = self.card_chosen = True
                self.card_save()
        return self.card_open

    def card_toggle(self) -> None:
        """Deplier, replier la fiche (la pointe au bout de ses boutons, la
        touche O) : son choix se garde. Rien sans fiche a l'ecran."""
        if not getattr(self.renderer, "band_hits", None):
            return
        self.card_open = not self.card_shown_open()
        self.card_chosen = True
        if tutoriel.is_open(self.ui):
            self.card_tuto = self.card_open
        self.card_save()

    def _card_title_twice(self, pos) -> bool:
        """Le second clic d'un double clic sur le titre de la fiche."""
        last, self._card_title_at = self._card_title_at, (self.now, tuple(pos))
        return last is not None and self.now - last[0] < TITLE_DOUBLE and abs(pos[0] - last[1][0]) + abs(pos[1] - last[1][1]) <= TITLE_SLOP

    def window_grab(self, event) -> bool:
        """Un evenement de la souris pour les fenetres ; True s'il est pris."""
        drag = self.win_drag
        if drag is not None and drag["key"] is None:
            # Le glisser lache (une carte a decider s'est ouverte dessus,
            # window_frame) : la souris ne fait rien jusqu'au relacher.
            if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                self.win_drag = None
            return event.type in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP, pygame.MOUSEWHEEL)
        if drag is not None:
            if event.type == pygame.MOUSEMOTION:
                ax, ay = drag["at"]
                if drag["key"] == "card" and not drag.get("moved") and abs(event.pos[0] - ax) + abs(event.pos[1] - ay) <= TITLE_SLOP:
                    # Un clic qui tremble ne la deplace pas (sa place se garde).
                    return True
                drag["moved"] = True
                self.win_moves[drag["key"]] = (drag["off"][0] + event.pos[0] - ax, drag["off"][1] + event.pos[1] - ay)
                return True
            if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                self.end_window_drag()
                return True
            # Pendant le glisser, la souris ne fait rien d'autre.
            return event.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP, pygame.MOUSEWHEEL)
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and not self.menu_open and not self.settings.open:
            key = fenetres.grab_at(self.renderer, *event.pos)
            if key == "card" and self._card_title_twice(event.pos):
                # A sa place de depart ; la souris ne fait rien jusqu'au relacher.
                self.win_moves.pop("card", None)
                self._card_title_at = None
                self.card_save()
                self.win_drag = {"key": None}
                return True
            if key is not None:
                win = self.renderer.windows[key]
                self.win_drag = {"key": key, "at": tuple(event.pos), "off": win.off}
                return True
        return False

    def end_window_drag(self) -> None:
        """La fenetre posee la ou on la voit (son ecart borne)."""
        drag, self.win_drag = self.win_drag, None
        if drag is not None and drag["key"] in self.win_moves:
            self.win_moves[drag["key"]] = fenetres.release(self.renderer, drag["key"], self.win_moves[drag["key"]])
        if drag is not None and drag["key"] == "card" and drag.get("moved"):
            self.card_save()

    def window_frame(self) -> None:
        """Avant le dessin : l'ecart des fenetres et celle que la souris
        tient ou survole (sa poignee s'eclaire) ; une fenetre fermee pendant
        le glisser (Echap, une touche) le finit."""
        if self.win_drag is not None and self.win_drag["key"] is not None:
            if self.win_drag["key"] not in (getattr(self.renderer, "windows", None) or {}):
                self.end_window_drag()
            elif self.win_drag["key"] not in fenetres.grabbable_keys(self.renderer):
                # Une carte a decider s'ouvre pendant le glisser (la derniere
                # semaine, une famine) : la fenetre se pose la, et la souris
                # tenue ne fait plus rien jusqu'au relacher (2026-12-09, joue).
                self.end_window_drag()
                self.win_drag = {"key": None}
        self.renderer.moved = self.win_moves
        self.renderer.window_hot = self.win_drag["key"] if self.win_drag is not None else self.window_under_mouse()
        self.renderer.card_open = self.card_shown_open()
        self.renderer.card_held = self.win_drag is not None and self.win_drag["key"] == "card" and bool(self.win_drag.get("moved"))

    def window_under_mouse(self):
        """La fenetre dont la barre s'attrape sous la souris, ou None (rien
        ne s'attrape sous le menu ou les Reglages)."""
        if self.menu_open or self.settings.open:
            return None
        return fenetres.grab_at(self.renderer, *pygame.mouse.get_pos())


# Aller voir une chose (frame_spot) : la grille des places essayees (pixels).
FRAME_STEP = 16
# Les unites voisines d'une unite qu'on va voir, a tant de pixels d'elle au
# plus, se posent aussi dans la carte libre s'il y a la place (look_band_free).
FRAME_NEAR = 240
# Deux clics sur le titre de la fiche de la bande en moins de tant de secondes
# la remettent a sa place ; une souris qui tremble de tant de pixels ne la
# deplace pas (WindowDrag).
TITLE_DOUBLE = 0.5
TITLE_SLOP = 5


def too_far(zoom: float, sw: int, sh: int) -> bool:
    """DE TRES LOIN (2026-12-11, huitieme tour, le testeur B : toute la
    planete a l'ecran, Tab et « Voir » centraient sans rapprocher, la bande
    restait un point de 8 pixels) : la planete entiere tient en largeur
    (son bord se voit a gauche et a droite). Aller voir y ramene le zoom de
    jeu (look_free zoom_in, partie_carte.find_band)."""
    cx, cy, focal, dist = view_params(zoom, sw, sh, HUD_HEIGHT)
    return focal * limb_radius(dist) < sw / 2


class ScreenClicks(WindowDrag):
    # --- montrer une chose : au milieu de la carte LIBRE (2026-12-02) ----------------------
    # Le testeur : "Voir" (Tribu) laissait la bande a moitie sous le panneau :
    # la camera centrait le point a l'ecran, et le panneau couvre la moitie
    # droite. free_spot : le milieu de la carte que rien ne cache (a gauche du
    # panneau ouvert, a droite de la colonne de gauche, au-dessus de la fiche
    # de l'unite) ; look_free y pose le point (globe.north_up_holding : la
    # camera y glisse, le nord en haut). Tout ce qui MONTRE une chose (un bouton Voir, une ligne du
    # journal, une alerte, un village) passe par look_free / look_band_free /
    # show_place_free.

    def panel_box_now(self, sw: int, sh: int):
        """La boite du panneau lateral ouvert, LA OU IL EST (deplace :
        fenetres.py), sinon a sa place de depart ; None sans panneau."""
        if not self.side_panel:
            return None
        hits = getattr(self.renderer, "side_hits", None) or {}
        if hits.get("panel") == self.side_panel and hits.get("box"):
            return hits["box"]
        return side_layout(sw, sh, panel=self.side_panel)["box"]

    def free_spot(self, card=True) -> tuple[float, float]:
        """Le milieu de la carte libre ; card=False : sans compter la fiche de
        la bande (frame_spot la contourne) ; card="auto" : seulement si elle
        prend plus de la moitie de sa largeur."""
        sw, sh = self.screen.get_size()
        left, right, top, bottom = 0.0, float(sw - TAB_W - 8), float(HUD_HEIGHT), float(sh)
        r = self.renderer
        panel = self.panel_box_now(sw, sh)
        moved = bool(self.side_panel) and fenetres.is_moved(r, f"panel:{self.side_panel}")
        if panel and panel[2] > 0 and panel[0] > sw * 0.3 and not moved:
            right = float(panel[0])
        column = [rect for rect, _a in (getattr(r, "alert_hits", None) or ())]
        column.append(getattr(r, "goal_box", None))
        column.extend(rect for key, rect in (getattr(r, "event_hits", None) or {}).items() if isinstance(key, int))
        tuto = (getattr(r, "tuto_hits", None) or {}).get("box")
        tuto_moved = bool(tuto) and tuple(fenetres.home(r, tuto)) != tuple(tuto)
        column.append(None if tuto_moved else tuto)
        column = [c for c in column if c and c[2] > 0 and c[0] < sw * 0.3]
        if column:
            left = float(max(c[0] + c[2] for c in column)) + 8.0
        # Une fenetre deplacee (fenetres.py : le panneau, la fiche du
        # tutoriel) posee sur la carte : le plus large cote libre, a sa gauche
        # ou a sa droite (2026-12-09, joue : « Voir » posait la bande sous le
        # panneau pose au milieu).
        for box in ((panel if moved else None), (tuto if tuto_moved else None)):
            if box and box[2] > 0 and box[0] < right and box[0] + box[2] > left:
                sides = ((left, min(right, float(box[0]))), (max(left, float(box[0] + box[2])), right))
                left, right = max(sides, key=lambda ab: ab[1] - ab[0])
        box = (getattr(r, "band_hits", None) or {}).get("box")
        if card and self.selected is not None and self.selected in self.state.bands and box and box[2] > 0:
            if box[0] < right and box[0] + box[2] > left:
                # card="auto" (frame_spot) : la fiche ne compte que si elle
                # prend plus de la moitie de la largeur libre (Tribu ouverte :
                # le milieu au-dessus d'elle ; 2026-12-12, tour 8 ter, le
                # testeur A : « Voir » posait la bande contre son bord haut).
                share = (min(right, float(box[0] + box[2])) - max(left, float(box[0]))) / max(1.0, right - left)
                if card is True or share > 0.5:
                    # Posee en haut par le joueur (2026-12-20) : dessous.
                    if box[1] + box[3] / 2 < (top + bottom) / 2:
                        top = max(top, float(box[1] + box[3]) + 8.0)
                    else:
                        bottom = min(bottom, float(box[1]) - 8.0)
        if right - left < 220 or bottom - top < 160:
            return sw / 2.0, (HUD_HEIGHT + sh) / 2.0
        return (left + right) / 2.0, (top + bottom) / 2.0

    def look_free(self, col: float, row: float, marks=(), zoom_in: bool = False, near=()) -> None:
        """La camera glisse jusqu'a poser ce point du monde (colonne, rangee)
        dans la carte libre (frame_spot), et avec lui ses reperes (marks : des
        points du monde, le bout de la marche, le repere du conseil). zoom_in :
        de tres loin (too_far), le zoom de jeu revient."""
        sw, sh = self.screen.get_size()
        world = self.state.world
        zoom = getattr(self, "zoom_goal", None) or self.zoom
        if zoom_in and too_far(zoom, sw, sh):
            zoom = focus_zoom_for(world)
            self.zoom_goal = zoom
            self.zoom_anchor = None
        cx, cy, focal, dist = view_params(zoom, sw, sh, HUD_HEIGHT)
        # Ou seraient les reperes, le point au milieu de l'ecran : leurs
        # ecarts a lui (a peu pres les memes, le point pose un peu a cote).
        yaw, pitch = look_at_offset(col, row, world.width, world.height)

        def offsets(pts, reach=None):
            out = []
            for mc, mr in pts:
                if world.wrap_x:
                    while mc - col > world.width / 2:
                        mc -= world.width
                    while col - mc > world.width / 2:
                        mc += world.width
                at = point_to_globe_screen(mc, mr, world, yaw, pitch, 0.0, cx, cy, focal, dist)
                if at is not None and math.hypot(at[0] - cx, at[1] - cy) + 8 < focal * limb_radius(dist):
                    if reach is None or math.hypot(at[0] - cx, at[1] - cy) <= reach:
                        out.append((at[0] - cx, at[1] - cy))
            return out

        sx, sy = self.frame_spot(offsets(marks), offsets(near, FRAME_NEAR), offsets(near))
        lon, lat = lonlat_from_offset(col, row, world.width, world.height)
        point = ray_point((sx - cx) / focal, (cy - sy) / focal, dist, 0.9)
        self.look_at(*north_up_holding(lon, lat, point, self.globe_yaw, self.globe_pitch))

    def look_band_free(self, band) -> None:
        """ALLER VOIR UNE UNITE (2026-12-11, huitieme tour ; les deux testeurs :
        de tres loin, Tab et « Voir » ne rapprochaient pas, la bande restait un
        point ; Tribu ouverte, Tab posait la bande sous la fenetre ; apres
        « Voir », le but de la marche restait cache sous Tribu). Tous les
        gestes qui demandent d'aller voir une unite passent ici (Tab et le
        repere au bord : partie_carte.find_band ; « Voir » ; une ligne de
        Tribu ; une alerte) : son jeton (celui de la semaine montree :
        glisse.shown_point) et ses reperes (band_marks) dans la carte libre,
        a cote des fenetres ouvertes, de la colonne et de sa fiche ; de tres
        loin, le zoom de jeu revient."""
        # SES VOISINES AUSSI, S'IL Y A LA PLACE (2026-12-11, tour 8 bis, le
        # testeur A : apres « Voir », deux autres clans a moitie sous le bord
        # de Tribu, leurs nombres caches) : vos unites a moins de FRAME_NEAR
        # pixels d'elle.
        near = [glisse.shown_point(self.state, b) for b in sorted(self.state.bands.values(), key=lambda b: b.id)
                if b.id != band.id and b.tribe_id == self.state.viewer and b.population > 0]
        self.look_free(*glisse.shown_point(self.state, band), marks=self.band_marks(band), zoom_in=True, near=near)

    def look_advice_free(self, band_id, where) -> None:
        """Le repere d'un conseil (la pastille de la fiche) dans la carte
        libre, et sa bande avec lui s'il y a la place (look_free : le repere
        d'abord, c'est lui qu'on a demande)."""
        band = self.state.bands.get(band_id) if band_id is not None else None
        col, row = points.to_colrow(*points.center(where))
        self.look_free(col, row, marks=[glisse.shown_point(self.state, band)] if band is not None else [])

    def band_marks(self, band) -> list:
        """Les reperes d'une de vos unites, des points du monde : le bout de
        sa marche (celle de la semaine montree : Renderer.shown_route) et le
        repere du conseil (situations.plan_of, comme render.draw_advice_marks)."""
        if band.tribe_id != self.state.viewer:
            return []
        world = self.state.world
        out = []
        route = self.renderer.shown_route(self.state, band) if band.path else None
        if route:
            out.append(glisse._points(world, route)[-1])
        if not band.village and band.kind != "armee":
            for mark in (objectifs.marked_tip(self.state, band) or {}).get("marks", ()):
                out.append(points.to_colrow(*points.center(mark["hex"])))
        return out

    def frame_obstacles(self) -> list:
        """Ce qui couvre la carte pour qui va voir (frame_spot) : le panneau
        ouvert (la ou il est), la colonne de gauche, la fiche du tutoriel, la
        fiche de la bande la ou elle est ou s'ouvrira (render_fiche.reach) et
        la fiche epinglee d'un lieu."""
        sw, sh = self.screen.get_size()
        r = self.renderer
        out = [self.panel_box_now(sw, sh)]
        column = [rect for rect, _a in (getattr(r, "alert_hits", None) or ())]
        column.append(getattr(r, "goal_box", None))
        column += [rect for key, rect in (getattr(r, "event_hits", None) or {}).items() if isinstance(key, int)]
        # Avec de l'air, comme les nouvelles : des lignes basses (2026-12-20),
        # un jeton se posait au ras de leur bout.
        out += [(c[0] - 6, c[1] - 6, c[2] + 12, c[3] + 12) for c in column if c and len(c) == 4 and c[2] > 0]
        out.append((getattr(r, "tuto_hits", None) or {}).get("box"))
        out.append(render_fiche.reach(r))
        out.append(getattr(r, "pin_rect", None))
        # LA PILE DES NOUVELLES (2026-12-11, tour 8 bis, le testeur B : un
        # clic sur l'alerte de faim posait le repere du conseil sous la
        # nouvelle « Disette ») : chaque nouvelle a l'ecran, avec de l'air.
        out += [(t[0] - 8, t[1] - 8, t[2] + 16, t[3] + 16) for t, _toast in (getattr(r, "toast_hits", None) or ()) if t and len(t) == 4]
        return [tuple(o) for o in out if o and len(o) == 4 and o[2] > 0]

    def frame_spot(self, offs=(), near=(), around=()) -> tuple[float, float]:
        """OU POSER CE QU'ON VA VOIR (2026-12-11, huitieme tour) : le point de
        l'ecran le plus proche du milieu de la carte libre (free_spot) ou ni
        lui (et son nombre) ni ses reperes (offs : leurs ecarts a lui, en
        pixels) ne tombent sous une fenetre, la colonne, une fiche, ni hors
        de l'ecran ; ses reperes oublies si rien ne les tient tous ; le milieu
        sinon. around : les ecarts de toutes vos autres unites (aucune a cheval
        sur le bord d'une fenetre, s'il y a une place)."""
        sw, sh = self.screen.get_size()
        prefer = self.free_spot(card="auto")
        obstacles = self.frame_obstacles()
        lo_x, hi_x = 8, sw - TAB_W - 12
        lo_y, hi_y = HUD_HEIGHT + 8, sh - 8

        def free(rx, ry, rw, rh) -> bool:
            if rx < lo_x or ry < lo_y or rx + rw > hi_x or ry + rh > hi_y:
                return False
            return not any(rx < ox + ow and ox < rx + rw and ry < oy + oh and oy < ry + rh for ox, oy, ow, oh in obstacles)

        def hidden(rx, ry, rw, rh) -> bool:
            # Tout entier hors de l'ecran, ou sous une seule fenetre.
            if rx + rw <= 0 or ry + rh <= HUD_HEIGHT or rx >= sw or ry >= sh:
                return True
            return any(ox <= rx and oy <= ry and rx + rw <= ox + ow and ry + rh <= oy + oh for ox, oy, ow, oh in obstacles)

        def fits(x, y, offs_, loose=()):
            # Le jeton et son nombre, et l'ecart des jetons voisins au meme
            # point (layout.spread_tokens : les moities d'une scission ; joue,
            # Tab posait la troisieme au bord de la fiche) ; un repere, son
            # etiquette (« ½ · 3 sem. ») et de l'air (le testeur A : le repere
            # colle au bord bas).
            spots = [(x - 24, y - 48, 74, 96)] + [(x + dx - 30, y + dy - 32, 128, 64) for dx, dy in offs_]
            if not all(free(*r) for r in spots):
                return False
            # UNE VOISINE SE VOIT OU NE SE VOIT PAS (2026-12-12, tour 8 ter, le
            # testeur A : apres « Voir » de tres loin, un clan a moitie sous
            # le bord de Tribu, son nombre coupe, « 3 ») : son jeton et son
            # nombre, libres, ou tout entiers sous une fenetre (hors de
            # l'ecran), jamais a cheval sur un bord.
            return all(free(*r) or hidden(*r) for r in ((x + dx - 16, y + dy - 16, 64, 32) for dx, dy in loose))

        key = (sw, sh, int(prefer[0]), int(prefer[1]))
        grid = self.__dict__.get("_frame_grid")
        if grid is None or grid[0] != key:
            pts = [(x, y) for x in range(lo_x, hi_x, FRAME_STEP) for y in range(lo_y, hi_y, FRAME_STEP)]
            pts.sort(key=lambda p: (p[0] - prefer[0]) ** 2 + (p[1] - prefer[1]) ** 2)
            grid = self.__dict__["_frame_grid"] = (key, [prefer] + pts)
        # Les reperes et les voisines (near : leurs ecarts), puis les reperes
        # seuls, puis rien.
        # Toutes vos autres unites a l'ecran (around), proches ou non : jamais
        # a cheval sur le bord d'une fenetre, s'il y a une place.
        loose = list(around) or list(near)
        tries = [(list(offs) + list(near), loose), (list(offs), loose), (list(offs), []), ([], loose), ([], [])]
        tries = [t for k, t in enumerate(tries) if t not in tries[:k]]
        for offs_, loose in tries:
            for x, y in grid[1]:
                if fits(x, y, offs_, loose):
                    return float(x), float(y)
        return prefer

    # LA CAMERA NE BOUGE JAMAIS SEULE (2026-12-10, tour 7 ; le testeur : ouvrir
    # Tribu, ou le Journal par J, faisait glisser la carte, la fermer la
    # ramenait ; la regle du joueur, de toujours). Une fenetre qui s'ouvre ou
    # se ferme ne deplace jamais la vue : si elle couvre la bande choisie, le
    # joueur la deplace (fenetres.py) ; la fiche de la bande peut changer de
    # cote, la camera non. Avant : panel_follow (2026-12-08) posait la bande
    # dans la carte libre a l'ouverture et rendait la vue a la fermeture.
    # Ce qui bouge encore la camera, tous des gestes qui DEMANDENT d'aller
    # voir : Tab et le repere au bord (find_band), « Voir » d'une carte
    # (see_event), une nouvelle ou une alerte cliquee (show_place), la
    # pastille du conseil, la saison de la barre du haut (la bande dont elle
    # dit la saison), l'etiquette de la pause venue seule (_show_cause),
    # les lignes des panneaux (Tribu : une bande ; Peuples, Guerres, Villages,
    # Armees, Journal, une crise : « Voir », un lieu) ; et la vue de depart
    # d'une partie chargee (app.py : rien avant elle).

    def look_hex_free(self, h) -> None:
        col, row = axial_to_offset(h)
        self.look_free(col + (HEX_ROW_SHIFT if row & 1 else -HEX_ROW_SHIFT), row)

    def show_place_free(self, where) -> None:
        """show_place (la fiche du lieu, la bataille), la camera posant le
        lieu dans la carte libre."""
        if where is None:
            return
        self.show_place(where)
        self.look_hex_free(where)
        # Epinglee par-dessus le panneau ouvert (« Voir » d'une ligne du
        # Journal) : Echap l'ote AVANT le panneau (partie_carte, Echap ;
        # 2026-12-12, tour 8 quater, le testeur B : le premier Echap fermait
        # le Journal, la fiche restait).
        self.pin_over = (self.side_panel, self.pinned_hex) if self.pinned_hex is not None and self.side_panel else None

    # --- la molette sur l'interface (2026-12-02) --------------------------------------------
    # Le testeur : la molette sur le journal dezoomait la carte, et le journal
    # ne defilait pas. wheel_ui : sur un panneau, un grand ecran, une fiche,
    # la colonne de gauche, la molette ne touche JAMAIS la carte ; elle fait
    # defiler ce qui defile (le journal : ui["log_scroll"], en lignes du
    # journal ; la liste des peuples : ui["people_scroll"]). Rend True si
    # l'interface la prend (Play._on_event ne zoome alors pas).
    LOG_WHEEL_ROWS = 2

    def wheel_ui(self, notches: float, mx: int, my: int) -> bool:
        r = self.renderer
        hits = getattr(r, "side_hits", None) or {}
        box = hits.get("box")
        over_panel = bool(box) and box[2] > 0 and box[0] <= mx <= box[0] + box[2] and box[1] <= my <= box[1] + box[3]
        if self.side_panel == "journal" and over_panel:
            step = -1 if notches > 0 else 1
            self.ui["log_scroll"] = max(0, int(self.ui.get("log_scroll", 0)) + step * self.LOG_WHEEL_ROWS)
            return True
        plist = getattr(r, "people_list", None)
        if self.side_panel == "peuples" and plist and partie_carte.in_rect(plist, mx, my):
            self.ui["people_scroll"] = max(0, int(self.ui.get("people_scroll", 0)) - (1 if notches > 0 else -1))
            return True
        if over_panel or (hits and side_hit(hits, mx, my) is not None):
            return True
        if screens.under_mouse(r, self.ui, mx, my):
            return True
        return bool(r.covered(mx, my))

    def open_found(self, band_id) -> None:
        """Fonder un village : la fenetre tient le temps (window_hold)."""
        if self.ui["found"] is None:
            self.window_hold()
        self.ui["found"] = band_id
        self.ui["found_oath"] = None
        self.side_panel = None

    def close_found(self) -> None:
        self.ui["found"] = None
        self.ui["found_oath"] = None
        self.window_release()

    def window_hold(self) -> None:
        """LA FENETRE QUE LE JOUEUR OUVRE TIENT LE TEMPS (une carte, une crise,
        la fondation d'un village ; en solo, sans reglage) : c'est son geste a
        lui, et a la vitesse 5 une carte de 16 semaines se deciderait d'office
        en deux secondes, pendant qu'il la lit. Le temps qui tournait s'arrete
        (« En pause », rien d'autre) et repart quand elle se ferme
        (window_release) ; une pause qu'il avait mise reste une pause ; s'il
        prend le temps lui-meme par-dessus (Espace, 1 a 5 : Play.toggle_pause,
        set_speed), il le garde."""
        if self.mp is None:
            self.window_holds = self.window_holds or not self.state.clock.paused
            self.state.clock.paused = True

    def window_release(self) -> None:
        """La fenetre se ferme : le temps qu'elle tenait repart, a sa vitesse."""
        if self.window_holds:
            self.state.clock.paused = False
        self.window_holds = False

    def open_village(self, site_id) -> None:
        screens.open(self.ui, "village", site_id)
        self.ui["village_pick"] = None
        self.side_panel = None

    def open_savoirs(self) -> None:
        """Ouvrir l'arbre des savoirs (T, l'onglet, le bouton de la barre,
        la nouvelle d'un savoir fini). La recherche qui attend : sur
        un savoir qu'on peut apprendre (objectifs.next_techs : celui du
        chemin, ou ce qui y mene), Apprendre allume (2026-12-08, deuxieme
        tour : le bouton "Choisir un savoir" ouvrait la fiche sur Premieres
        semailles, verrouillee, Apprendre eteint). Sinon comme avant (la
        fiche : learning.shown). L'arbre qui pousse tout seul s'ouvre entier,
        aujourd'hui a droite, sans fiche : ce qui approche (render_arbre)."""
        self.ui["arbre_de"] = None
        if arbre.allume(self.state):
            self.tech_pick = self.ui["tech_cam"] = None
            self.ui["tech_tab"] = "ramure"
        ready = objectifs.next_techs(self.state) if objectifs.research_idle(self.state) else []
        if ready:
            self.open_tree(ready[0])
            return
        self.side_panel = "savoirs"
        screens.close_all(self.ui)

    def open_tree(self, tid: str) -> None:
        """L'arbre des savoirs ouvert SUR ce savoir (la vue posee dessus, sa
        fiche en bas) : une etape du chemin du premier village qui est un
        savoir (2026-12-03 : il etait hors de l'ecran a l'ouverture)."""
        screens.close_all(self.ui)
        self.side_panel = "savoirs"
        self.ui["tech_tab"] = "ramure" if arbre.allume(self.state) else "arbre"
        self.ui["arbre_de"] = None
        self.tech_pick = tid
        if arbre.allume(self.state):
            # Vos gens le tiennent : l'invention qui le porte ; sinon ce qu'il demande ici, et la rangee ou il nait.
            self.ui["tech_cam"] = None
            if n := arbre_lu.porteur(self.state, self.me(), tid):
                self.montrer_invention(n)
            return
        w, h = self.screen.get_size()
        # La vue telle qu'elle sera : a cote de la fiche du tutoriel s'il est
        # ouvert (2026-12-10, septieme tour).
        self.ui["tech_cam"] = render_tech.focus_cam(self.state, w, h, focus=tid, aside=render_tutoriel.aside_width(self.ui, w))

    def montrer_invention(self, n: int) -> None:
        """L'arbre ouvert SUR cette invention, sa fiche en bas (2026-12-29, le joueur neuf : la barre du haut l'annoncait, un clic ouvrait
        l'arbre, et rien ne la montrait)."""
        self.open_savoirs()
        self.tech_pick = f"noeud:{n}"
        self.ui["arbre_vers"] = n

    def open_arbre_de(self, tid, metier: str = "") -> None:
        """L'arbre d'un AUTRE peuple que l'on connait, a lire (sa fiche,
        « Voir leur arbre ») : le meme ecran, sans aucun ordre. metier : ouvert
        sur ce qu'ils y font surtout (« Les croyances, chez les Senur » ouvrait
        un tableau ou il n'y avait pas de croyances)."""
        if not arbre.allume(self.state) or not arbre_lu.connu(self.state, self.me(), tid):
            return
        screens.close_all(self.ui)
        self.side_panel = "savoirs"
        self.tech_pick = self.ui["tech_cam"] = None
        self.ui["tech_tab"] = "arbre"
        self.ui["arbre_de"] = tid
        if metier and (n := arbre_lu.principale(self.state, tid, metier)):
            self.tech_pick = f"noeud:{n}"
            self.ui["arbre_vers"] = n

    def open_screen(self, name: str, toggle: bool = False) -> None:
        """Un grand ecran (screens.py) : les autres et les panneaux se ferment."""
        if toggle:
            screens.toggle(self.ui, name)
        else:
            screens.open(self.ui, name)
        self.side_panel = None

    def treasury_click(self, choice) -> None:
        """Clic dans l'ecran du tresor : le budget passe par commands.py."""
        if choice == "mclose":
            screens.close_all(self.ui)
            return
        tribe = self.state.tribes.get(self.me())
        if tribe is None or ":" not in choice:
            return
        kind, key = choice.split(":", 1)
        bud = money.budget(tribe)
        if kind in ("mminus", "mplus"):
            self.set_slider(key, render_treasury.slider_step(bud, key, -1 if kind == "mminus" else 1))
        elif kind == "mslide":
            # Un clic sur la piste pose le curseur ; on peut ensuite le glisser.
            self.slider_drag = key
            self.set_slider(key, render_treasury.slider_value(self.renderer.treasury_hits, key, pygame.mouse.get_pos()[0]))

    def country_click(self, choice) -> None:
        """Clic dans l'ecran du pays : une loi passe par commands.py ; une
        reforme des nombres demande un second clic."""
        if choice == "lclose":
            screens.close_all(self.ui)
            return
        if choice.startswith("ltab:"):
            self.ui["country_tab"] = choice[5:]
            return
        if choice.startswith("law:"):
            _k, law_id, option = choice.split(":", 2)
            if law_id == "base" and self.ui.get("law_confirm") != (law_id, option):
                self.ui["law_confirm"] = (law_id, option)
                return
            self.ui["law_confirm"] = None
            self.issue(commands.make(self.me(), "law", law_id, option))

    def open_war_room(self, pick) -> None:
        """L'ecran de l'armee et des guerres : A (pick = l'armee) ou W (pick
        None : la premiere guerre, sinon l'armee). La meme touche le ferme."""
        if pick is None:
            fronts = [f.key for f in wars.fronts(self.state, self.state.viewer)]
            pick = self.ui.get("war_pick") if self.ui.get("war_pick") in fronts else (fronts[0] if fronts else render_wars.ARMY)
        if self.ui.get("wars_open") and (self.ui.get("war_pick") == pick or (pick != render_wars.ARMY and self.ui.get("war_pick") != render_wars.ARMY)):
            screens.close_all(self.ui)
            return
        self.ui["war_pick"] = pick
        self.open_screen("guerres")

    def decisions_click(self, choice) -> None:
        """Clic dans l'ecran des decisions : choisir une decision, un
        filtre, une cible ; Decider (commands.py, "decide")."""
        if choice == "dclose":
            screens.close_all(self.ui)
            return
        kind, _sep, rest = choice.partition(":")
        if kind == "dpick":
            self.ui["dec_pick"] = rest
            self.ui.pop("dec_keep", None)
        elif kind == "dfilt":
            self.ui["dec_filter"] = rest
            self.ui.pop("dec_keep", None)
        elif kind == "dtarget":
            did, step = rest.rsplit(":", 1)
            render_decisions.cycle_target(self.state, self.ui, did, int(step))
        elif kind == "ddecide":
            why = decisions.block(self.state, self.state.viewer, rest, render_decisions.target_of(self.state, self.ui, rest))
            if why:
                self.toast(why)
                return
            self.issue(commands.make(self.me(), "decide", rest, render_decisions.target_of(self.state, self.ui, rest)))
            # Elle reste choisie (render_decisions._shown) : son bouton
            # s'eteint ("En repos"), un second clic ne prend rien.
            self.ui["dec_pick"] = rest
            self.ui["dec_keep"] = rest

    def wars_click(self, choice) -> None:
        """Clic dans l'ecran de l'armee et des guerres : l'armee (lever,
        voir, dissoudre : army_click) ; choisir une guerre, voir une troupe,
        un village ou un combat ; exiger la soumission, proposer la treve
        (commands.py, "diplo") ; leur fiche (Peuples)."""
        if choice == "wclose":
            screens.close_all(self.ui)
            return
        if choice == "wlevy":
            self.ui["war_pick"] = render_wars.ARMY
            return
        if choice.startswith(("asize:", "araise:", "avillage:", "asee:", "adissolve:")):
            if choice.startswith("asee:"):
                screens.close_all(self.ui)
            self.army_click(choice)
            return
        kind, _sep, rest = choice.partition(":")
        if kind == "wpick":
            self.ui["war_pick"] = rest if rest == render_wars.ARMY else int(rest)
        elif kind == "wsee":
            band = self.state.bands.get(int(rest))
            if band is not None:
                screens.close_all(self.ui)
                if band.tribe_id == self.state.viewer:
                    self.selected = band.id
                self.look_band_free(band)
        elif kind == "wsite":
            site = self.state.sites.get(int(rest))
            if site is not None:
                screens.close_all(self.ui)
                self.show_place_free(site.hex)
        elif kind == "whex":
            q, r = rest.split(":")
            screens.close_all(self.ui)
            self.show_place_free(Hex(int(q), int(r)))
        elif kind == "wact":
            action, tid = rest.split(":")
            tid = int(tid)
            if action == "fiche":
                screens.close_all(self.ui)
                self.open_diplomacy(tid)
                return
            verdict = diplo.evaluate(self.state, self.state.viewer, tid, action)
            if verdict.blocked:
                self.toast(verdict.blocked)
            elif diplo.on_cooldown(self.state, self.state.viewer, tid, action):
                self.toast("Vous avez déjà proposé cela récemment.")
            else:
                self.issue(commands.make(self.me(), "diplo", tid, action))

    def set_slider(self, key: str, value) -> None:
        """Un curseur du budget : l'ordre ne part que si la valeur change."""
        tribe = self.state.tribes.get(self.me())
        if tribe is not None and money.budget(tribe)[key] != value and self.slider_sent != (key, value):
            self.slider_sent = (key, value)
            self.issue(commands.make(self.me(), "budget", key, value))

    def trade_click(self, choice) -> None:
        """Clic dans l'ecran du commerce."""
        if choice == "tclose":
            screens.close_all(self.ui)
            return
        if choice.startswith("tpartner:"):
            self.ui["trade_partner"] = int(choice.split(":")[1])
            return
        if choice.startswith("tgood:"):
            self.ui["trade_good"] = choice.split(":")[1]
            return
        if choice.startswith("tdir:"):
            self.ui["trade_sell"] = choice.endswith("sell")
            return
        if choice.startswith("tlevel:"):
            self.ui["trade_level"] = int(choice.split(":")[1])
            return
        if choice == "topen":
            partner = self.ui["trade_partner"]
            good = self.ui["trade_good"] or goods.GOODS[0]
            if partner is None:
                self.toast("Choisissez un partenaire (il faut un accord commercial).")
                return
            why = goods.open_block(self.state, self.state.viewer, partner, good, self.ui["trade_sell"], self.ui["trade_level"])
            if why:
                self.toast(why)
                return
            self.issue(commands.make(self.me(), "route_open", partner, good, self.ui["trade_sell"], self.ui["trade_level"]))
            return
        if choice.startswith(("rlevel:", "rclose:")):
            parts = choice.split(":")
            idx = int(parts[1])
            if idx >= len(self.renderer.trade_routes):
                return
            route = self.renderer.trade_routes[idx]
            if choice.startswith("rclose:"):
                self.issue(commands.make(self.me(), "route_close", commands.route_key(route)))
                return
            level = int(parts[2])
            why = goods.level_block(self.state, self.state.viewer, route, level)
            if why:
                self.toast(why)
            else:
                self.issue(commands.make(self.me(), "route_level", commands.route_key(route), level))
            return
        if choice.startswith("tpropose:"):
            tid = int(choice.split(":")[1])
            if diplo.on_cooldown(self.state, self.state.viewer, tid, "commerce"):
                self.toast("Vous avez déjà proposé cela récemment.")
            else:
                self.issue(commands.make(self.me(), "diplo", tid, "commerce"))
            return

    def village_click(self, choice) -> None:
        """Clic dans l'ecran du village."""
        site = self.state.sites.get(self.ui["village_open"])
        home = places.band_of(self.state, site) if site is not None and site.kind == "village" else None
        if home is None or choice == "vclose":
            screens.close_all(self.ui)
            return
        if choice.startswith(("bpick:", "vb:")):
            self.ui["village_pick"] = choice.split(":", 1)[1]
            return
        if choice.startswith("btech:"):  # la pastille « le mur de pieux » : ce qu'il faut pour le savoir, dans l'arbre
            self.open_tree(choice[6:])
            return
        if choice.startswith(("bplus:", "bminus:", "bunq:")) or choice in ("bdo", "bdemo"):
            self.building_click(site, home, choice)
            return
        if choice == "vgrain":
            why = grain.quote(self.state, home.tribe_id, site.id)["why"]
            if why:
                self.toast(why)
            else:
                self.issue(commands.make(self.me(), "grain", site.id))
            return
        if choice.startswith("vpage:"):
            self.ui["village_page"] = choice[6:]
            return
        if choice.startswith("crate:"):
            self.issue(commands.make(self.me(), "levy_rate", int(choice[6:])))
            return
        if choice == "cfeast":
            self.issue(commands.make(self.me(), "feast"))
            return
        if choice.startswith("ccharge:"):
            _k, idx, charge = choice.split(":", 2)
            fams = self.state.tribes[home.tribe_id].families or []
            if int(idx) < len(fams):
                self.issue(commands.make(self.me(), "charge", fams[int(idx)]["id"], charge))
            return
        if choice == "vtrade":
            screens.open(self.ui, "commerce")
            return
        if choice.startswith(("vteam+:", "vteam-:")):
            cid = choice.split(":")[1]
            if not chiefs.obeys(self.state, home):
                self.toast(orders.INDOCILE)
                return
            if choice.startswith("vteam+:"):
                why = goods.add_block(self.state, site, cid)
                if why:
                    self.toast(why)
                else:
                    self.issue(commands.make(self.me(), "teams", site.id, cid, 1))
            elif goods.teams_of(site, cid) > 0:
                self.issue(commands.make(self.me(), "teams", site.id, cid, -1))
            return
        if choice == "vbuild":
            self.building_click(site, home, "bdo")
            return
        if choice.startswith("levy:"):
            self.ui["levy"] = choice[5:]
            return
        if choice == "vraise":
            share = troupes.LEVY_SHARE.get(self.ui["levy"], troupes.LEVY_SHARE["troupe"])
            why = troupes.army_block(self.state, home.id, share) or ("" if chiefs.obeys(self.state, home) else orders.INDOCILE)
            if why:
                self.toast(why)
            else:
                self.issue(commands.make(self.me(), "raise", home.id, self.ui["levy"], None))
            return
        if choice.startswith(("vsee:", "vrecall:", "vreequip:")):
            bid = int(choice.split(":")[1])
            army = self.state.bands.get(bid)
            if army is None:
                return
            if choice.startswith("vsee:"):
                self.selected = bid
                self.ui["village_open"] = None
                self.look_band_free(army)
            elif choice.startswith("vreequip:"):
                why = troupes.reequip_block(self.state, bid)
                if why:
                    self.toast(why)
                else:
                    self.issue(commands.make(self.me(), "reequip", bid))
            else:
                why = troupes.dissolve_block(self.state, bid)
                if why:
                    self.toast(why)
                else:
                    self.issue(commands.make(self.me(), "dissolve", bid))
            return

    def building_click(self, site, home, choice) -> None:
        """La page Les batiments (render_batiments) : batir ou mettre en file
        un niveau (+), en abattre un (-, deux clics), retirer de la file."""
        kind, _sep, arg = choice.partition(":")
        if kind == "bunq":
            self.issue(commands.make(self.me(), "unqueue", home.id, int(arg)))
            return
        bid = arg if kind in ("bplus", "bminus") else self.ui.get("village_pick")
        if bid not in batiments.BUILDINGS:
            return
        self.ui["village_pick"] = bid
        if kind in ("bplus", "bdo"):
            why = batiments.build_block(self.state, home.id, bid) or ("" if chiefs.obeys(self.state, home) else orders.INDOCILE)
            if why:
                self.toast(why)
            else:
                self.issue(commands.make(self.me(), "build", home.id, bid))
            return
        # Abattre ne se defait pas : un second clic le confirme.
        why = batiments.demolish_block(self.state, site, bid)
        if why:
            self.toast(why)
            return
        if self.ui.get("demolish_confirm") != (bid, self.state.tick_count):
            self.ui["demolish_confirm"] = (bid, self.state.tick_count)
            self.toast(f"Cliquez encore pour abattre un niveau : {batiments.building_name(site, bid)} (rien n'est rendu).")
            return
        self.ui["demolish_confirm"] = None
        self.issue(commands.make(self.me(), "demolish", home.id, bid))

    def army_click(self, choice) -> None:
        """Clic dans le panneau Armee."""
        kind, _sep, rest = choice.partition(":")
        if kind == "asize":
            sid, key = rest.split(":")
            self.ui.setdefault("army_size", {})[int(sid)] = key
            return
        if kind in ("araise", "avillage"):
            site = self.state.sites.get(int(rest))
            home = places.band_of(self.state, site) if site is not None and site.kind == "village" else None
            if home is None:
                return
            if kind == "avillage":
                self.side_panel = None
                self.open_village(site.id)
                return
            key = self.ui.get("army_size", {}).get(site.id, "troupe")
            share = troupes.LEVY_SHARE.get(key, troupes.LEVY_SHARE["troupe"])
            why = troupes.army_block(self.state, home.id, share) or ("" if chiefs.obeys(self.state, home) else orders.INDOCILE)
            if why:
                self.toast(why)
            else:
                self.issue(commands.make(self.me(), "raise", home.id, key, None))
            return
        bid = int(rest)
        army = self.state.bands.get(bid)
        if army is None:
            return
        if kind == "asee":
            self.selected = bid
            self.look_band_free(army)
            return
        why = troupes.dissolve_block(self.state, bid)
        if why:
            self.toast(why)
        else:
            self.issue(commands.make(self.me(), "dissolve", bid))

    def found_click(self, choice) -> None:
        if choice is None:
            return
        if choice == "found_cancel":
            self.close_found()
            return
        if choice.startswith("oath:"):
            self.ui["found_oath"] = choice[5:]
            return
        if choice == "found_ok":
            bid = self.ui["found"]
            if self.ui["found_oath"] not in villages.OATHS:
                self.toast("Choisissez d'abord le serment du village.")
                return
            why = villages.found_block(self.state, bid) if bid in self.state.bands else "Pas de bande"
            if why:
                self.toast(why)
                self.close_found()
                return
            oath = self.ui["found_oath"]
            self.close_found()

            def founded(res):
                self.say(res)
                if res["site"] is not None and res["site"] in self.state.sites:
                    self.open_village(res["site"])

            self.issue(commands.make(self.me(), "found", bid, oath), founded)

    def open_event(self, uid, alone: bool = False) -> None:
        """Ouvrir une carte. Le temps tournait, ou elle s'ouvre d'elle-meme
        (alone) : celle qui cherche des marches promises (100 a 300 ms) se lit
        d'abord, en morceaux, le temps arrete (Play._card_reading_frame)."""
        inst = events.find(self.state, uid)
        if inst is None:
            return
        if self.ui["event_open"] is None and self.mp is None:
            self.window_hold()
            if (alone or self.window_holds) and events.reading_heavy(self.state, inst) and not render_panels.event_reading_ready(self.renderer, self.state, inst):
                self.card_to_open = uid
                return
        if self.ui["event_open"] != uid:
            # Ouverte sous la souris (seule, a sa derniere semaine, ou la
            # suivante d'une chaine) : son bouton « Plus tard » ou un choix y
            # tombe ; tant que la souris n'a pas bouge, rien ne s'allume sous
            # elle et un clic ne la touche pas (Play.event_still_click ;
            # 2026-12-11, tour 8 bis, le testeur A : « Plus tard » se
            # rouvrait exactement sous la souris ; 2026-12-12, tour 8 ter :
            # plus de limite de temps). De meme ouverte par le joueur (E, sa
            # pastille, l'etiquette de la pause) : sous la souris, elle
            # attend qu'elle bouge (2026-12-12, tour 8 quater, le testeur A :
            # ouverte par E, un choix allume, le clic sans bouger pris).
            self.ui["event_still"] = pygame.mouse.get_pos()
            self.ui["event_still_told"] = None
        self.ui["event_open"] = uid
        # Ouverte au moins une fois (Play.cards_opened : TROP DE CARTES, la
        # plus ancienne jamais ouverte se montre).
        opened = getattr(self, "cards_opened", None)
        if opened is not None:
            opened.add(uid)
        # Ouverte pendant sa derniere semaine (Play.card_due) : elle ne
        # s'ouvrira plus d'elle-meme (2026-12-11, tour 8).
        shown = getattr(self, "cards_due_shown", None)
        if shown is not None and self.card_due(uid):
            shown.add(uid)

    def see_event(self, uid) -> None:
        """« Voir » sur la dalle d'une carte (events.place_of, 2026-12-08) :
        la carte se range a gauche (E la rouvre), le temps qu'elle tenait le
        reste (il regarde le lieu pour repondre ; la carte rouverte puis
        fermee, il repart : window_holds), la camera va au lieu ; la bande
        dont elle parle est choisie."""
        inst = events.find(self.state, uid)
        if inst is None:
            return
        band, where = events.place_of(self.state, inst)
        self.ui["event_open"] = None
        if band is not None:
            self.selected = band.id
            self.look_band_free(band)
        elif where is not None:
            self.look_hex_free(where)

    def close_event(self) -> None:
        self.ui["event_open"] = None
        nxt = self.next_unseen() if self.mp is None else None
        if nxt is not None:
            # Une autre carte que la semaine qui vient deciderait d'office,
            # jamais ouverte (2026-12-10, tour 7 ; qui a demande l'arret des
            # cartes) : elle s'ouvre a son tour, le temps toujours arrete ; la
            # reprise attend la derniere (window_holds).
            self.open_event(nxt, alone=True)
            return
        self.window_release()

    def open_situation(self, uid) -> None:
        if situations.find(self.state, uid) is None:
            return
        if self.ui["situation_open"] is None:
            # Lire une crise tient le temps, comme une carte (window_hold).
            self.window_hold()
        self.ui["situation_open"] = uid

    def close_situation(self) -> None:
        self.ui["situation_open"] = None
        self.window_release()

    def situation_click(self, hit) -> None:
        inst = situations.find(self.state, self.ui["situation_open"])
        if inst is None or hit is None:
            self.close_situation()
            return
        if hit == "close":
            self.close_situation()
        elif hit == "place" and inst.center is not None:
            self.close_situation()
            self.show_place_free(inst.center)
        elif isinstance(hit, tuple) and hit[0] == "action":
            actions = SPECS[inst.sid].actions
            if hit[1] < len(actions):
                self.issue(commands.make(self.me(), "situation", inst.uid, actions[hit[1]].id))

    def open_diplomacy(self, tid: int) -> None:
        """L'ecran Peuples sur ce peuple ; un tributaire n'a pas de diplomatie
        a lui : c'est son grand suzerain qui parle pour lui."""
        me = self.state.viewer
        if tid == me or tid not in self.state.tribes:
            return
        lord = chiefdom.top_lord(self.state, tid)
        if lord != tid and lord != me and lord in diplo.contacts_of(self.state, me):
            self.toast(f"Les {self.state.tribes[tid].name} sont tributaires des {self.state.tribes[lord].name} : c'est à eux de parler.")
            tid = lord
        elif tid not in diplo.contacts_of(self.state, me):
            return
        screens.close_all(self.ui)
        self.side_panel = "peuples"
        self.ui["people_pick"] = tid

    def alert_click(self, action: str) -> None:
        """Une alerte de la colonne de gauche (render_objectifs) : elle OUVRE
        ce qu'elle nomme (un panneau, un ecran), sans le refermer s'il l'est
        deja (side_click bascule les onglets) ; le reste comme un panneau.
        L'arbre des savoirs : open_savoirs."""
        if action == "tab_savoirs":
            self.open_savoirs()
            return
        if action.startswith("tab_"):
            key = action[4:]
            if key in screens.BY_NAME:
                self.open_screen(key)
            else:
                self.side_panel = key
                screens.close_all(self.ui)
            return
        self.side_click(action)

    def side_click(self, choice) -> bool:
        """Clic dans un panneau lateral ; True si traite."""
        if not isinstance(choice, str):
            return False
        if choice == "tnext":
            # La carte du haut de l'arbre : le savoir a l'etude, sinon un
            # savoir possible, un autre a chaque clic (render_tech.idle_words :
            # ceux qu'elle nomme, meme hors de la vue ; 2026-12-12, tour 8
            # quater, le testeur A croyait qu'aucun n'etait possible).
            tribe = self.state.tribes.get(self.me())
            go = tribe.learning if tribe is not None and tribe.learning in tech.TECHS else render_tech.idle_words(self.state, self.tech_pick)[1]
            if go is not None:
                self.open_tree(go)
            return True
        if choice in ("tview", "tzoom_in", "tzoom_out", "tcenter"):
            lay = self.renderer.side_hits.get("tech")
            if not lay:
                return True
            mx, my = pygame.mouse.get_pos()
            view, world, cam = lay["view"], lay["world"], lay["cam"]
            if choice == "tcenter" and lay.get("arbre"):
                # Tout l'arbre, aujourd'hui a droite : la vue de l'ouverture.
                self.ui["tech_cam"] = None
            elif choice == "tview":
                # Glisser la toile (le clic gauche sur un savoir le choisit).
                self.tech_drag = 1
                self.last_mouse = (mx, my)
            elif choice == "tcenter":
                # Recentrer : sur le savoir que la fiche montre.
                focus = learning.shown(self.state, self.me(), self.tech_pick, objectifs.goal_tech(self.state))
                w, h = self.screen.get_size()
                self.ui["tech_cam"] = render_tech.focus_cam(self.state, w, h, focus=focus, aside=render_tutoriel.aside_width(self.ui, w))
            else:
                factor = TREE_ZOOM_STEP if choice == "tzoom_in" else 1.0 / TREE_ZOOM_STEP
                self.ui["tech_cam"] = zoom_at(cam, view, world, view[0] + view[2] / 2, view[1] + view[3] / 2, factor)
            return True
        if choice.startswith("log_"):
            seq = int(choice[4:])
            entry = next((e for e in log_of(self.state, self.state.viewer).entries if e.seq == seq), None)
            if entry is not None:
                self.show_place_free(entry.hex)
            return True
        if choice.startswith("tab_"):
            key = choice[4:]
            if key in screens.BY_NAME:
                # Commerce, Tresor : des onglets qui ouvrent un grand ecran.
                self.open_screen(key, toggle=True)
                return True
            if key == "savoirs" and (self.side_panel != key or self.ui.get("arbre_de") is not None):
                self.open_savoirs()  # le votre, meme de l'arbre d'un autre
                return True
            self.side_panel = None if self.side_panel == key else key
            screens.close_all(self.ui)
            return True
        if choice == "trade_with":
            self.open_screen("commerce")
            self.ui["trade_partner"] = self.ui.get("people_pick")
            return True
        if choice.startswith(("vil_open:", "vil_see:", "vil_row:")):
            sid = int(choice.split(":")[1])
            site = self.state.sites.get(sid)
            if site is not None and site.kind == "village":
                if choice.startswith("vil_see:"):
                    self.show_place_free(site.hex)
                else:
                    self.open_village(sid)
            return True
        if choice.startswith("dec_open:"):
            # Une alerte mene a la decision qui la regle (objectifs.village_way_out).
            self.open_screen("decisions")
            self.ui["dec_filter"] = "toutes"
            self.ui["dec_pick"] = choice[9:]
            return True
        if choice.startswith("tech:"):
            self.tech_pick = choice[5:]
            return True
        if choice.startswith("geste:"):
            # Une ligne de « Ce qui approche » : la fiche de ce geste (arbre_lu.a_venir).
            self.tech_pick = None if choice == self.tech_pick else choice
            return True
        if choice.startswith("noeud:"):
            # Une invention de l'arbre qui pousse : sa fiche ; le vide : ce
            # qui approche. Un nom de la fiche l'amene dans la vue.
            lay = self.renderer.side_hits.get("tech")
            n = render_arbre.noeud_de(choice)
            # (La meme, cliquee encore, reste ouverte : un clic sur son encoche la fermait. Echap, le vide ou « Revenir à la liste » la ferment.)
            self.tech_pick = choice if n else None
            # Cliquee DANS l'arbre, elle est deja sous les yeux : la vue ne bouge pas (le joueur neuf : « 6 clics sur 11 perdus », un nom garde au bord).
            if n and lay and lay.get("arbre") and not (self.tech_drag == 1 and self.tech_press["pick"] == choice) and (cam := render_arbre.montrer(lay, n)) != lay["cam"]:
                self.ui["tech_cam"] = cam
            return True
        if choice.startswith("carte:"):
            # « Plus de sel » : ou il y en a (le neuvieme joueur neuf a clique la ligne, rien ne venait).
            self.renderer.map_mode = choice.split(":")[1]
            self.side_panel = None
            return True
        if choice.startswith("metier:"):
            # Le nom d'un metier, ou son nombre : ce que l'on y fait surtout.
            lay = self.renderer.side_hits.get("tech") or {}
            qui = lay["de"] if lay.get("de") is not None else self.state.viewer
            n = arbre_lu.principale(self.state, qui, choice.split(":")[1])
            return self.side_click(f"noeud:{n}") if n else True
        if choice == "arbre_leur":
            self.open_arbre_de(self.ui.get("people_pick"))
            return True
        if choice.startswith("arbre_de:"):
            # Une ligne de « Ailleurs, on fait mieux » : l'arbre de ce peuple.
            self.open_arbre_de(int(choice.split(":")[1]), choice.split(":")[3])
            return True
        if choice in ("arbre_liste", "arbre_liste:haut"):
            self.tech_pick = None
            return True
        if choice == "arbre_moi":
            self.open_savoirs()
            return True
        if choice == "arbre_fiche":
            # De l'arbre d'un autre peuple a sa fiche.
            self.ui["people_pick"], self.ui["arbre_de"] = self.ui.get("arbre_de"), None
            self.tech_pick = None
            self.side_panel = "peuples"
            return True
        if choice.startswith("enc:"):
            # Encourager un metier : le seul ordre de l'arbre qui pousse (le votre).
            self.issue(commands.make(self.me(), "encourager", choice[4:]))
            return True
        if choice.startswith("ttab:"):
            self.ui["tech_tab"] = choice[5:]
            self.ui["base_confirm"] = None
            self.tech_pick = None  # « L'arbre » ramene a l'arbre, pas au metier d'avant (le joueur neuf, 2026-12-30)
            return True
        if choice == "nlaws":
            # La base des nombres est une loi : l'ecran du pays.
            self.open_screen("pays")
            return True
        if choice.startswith("era:"):
            self.ui["era"] = int(choice[4:])
            self.tech_pick = None
            return True
        if choice == "learn" and not arbre.allume(self.state):
            # Le savoir que la FICHE montre (learning.shown : le clique, sinon
            # celui a l'etude, sinon le premier possible), pas seulement celui
            # qu'on a clique dans l'arbre ; s'il ne s'apprend pas, l'ordre le dit.
            shown = learning.shown(self.state, self.me(), self.tech_pick, objectifs.goal_tech(self.state))
            if shown is not None:
                self.issue(commands.make(self.me(), "learn", shown))
            return True
        if choice in FILTER_BY_HIT:
            self.log_filter = FILTER_BY_HIT[choice]
            self.ui["log_scroll"] = 0
            return True
        if choice == "sort_recent":
            self.log_newest = True
            self.ui["log_scroll"] = 0
            return True
        if choice == "sort_ancien":
            self.log_newest = False
            self.ui["log_scroll"] = 0
            return True
        if choice.startswith("tribe_row:"):
            # UN CLIC SUR LA LIGNE MONTRE LA BANDE (2026-12-11, huitieme tour,
            # les deux testeurs : un clic sur le nom allumait la ligne, la
            # carte ne bougeait pas ; il fallait le petit bouton « Voir ») :
            # comme « Voir », elle est choisie et la camera y va.
            bid = int(choice.split(":")[1])
            self.ui["tribe_pick"] = bid
            if bid in self.state.bands:
                self.selected = bid
                self.look_band_free(self.state.bands[bid])
            return True
        if choice.startswith("place:"):
            # Un lieu nomme par un texte (l'objectif : "une terre a cultiver",
            # 2026-12-04) : la camera y glisse et sa fiche s'epingle.
            _k, q, r = choice.split(":")
            self.show_place_free(Hex(int(q), int(r)))
            return True
        if choice.startswith("clan_open:"):
            # L'alerte d'un clan qui va partir : l'onglet Tribu SUR LUI (il suit
            # la bande choisie : partie.py), et la carte aussi (2026-12-21, le
            # deuxieme testeur : le clic montrait la bande du chef).
            screens.close_all(self.ui)
            self.side_panel = "tribu"
            self.side_click(f"tribe_see:{choice.split(':')[1]}")
            return True
        if choice.startswith("tribe_see:"):
            bid = int(choice.split(":")[1])
            if bid in self.state.bands:
                self.selected = bid
                self.ui["tribe_pick"] = bid
                self.look_band_free(self.state.bands[bid])
            return True
        if choice.startswith("tribe_honor:"):
            bid = int(choice.split(":")[1])
            why = chiefs.can_honor(self.state, bid)
            if why:
                self.toast(why)
            else:
                self.issue(commands.make(self.me(), "honor", bid))
            return True
        if choice.startswith(("arole:", "asize:", "araise:", "avillage:", "asee:", "adissolve:")):
            self.army_click(choice)
            return True
        if choice.startswith("promote:"):
            _k, bid, pid = choice.split(":")
            why = chiefs.can_promote(self.state, int(bid), int(pid))
            if why:
                self.toast(why)
            else:
                self.issue(commands.make(self.me(), "promote", int(bid), int(pid)))
            return True
        if choice.startswith("tribe_heir:"):
            bid = int(choice.split(":")[1])
            self.issue(commands.make(self.me(), "heir", bid))
            return True
        if choice.startswith("people:"):
            self.ui["people_pick"] = int(choice.split(":")[1])
            return True
        if choice == "people_see":
            tid = self.ui.get("people_pick")
            home = self.state.bands[self.selected].position if self.selected in self.state.bands else player_home_hex(self.state)
            band = partie_carte.nearest_band_of(self.state, tid, home) if tid is not None else None
            if band is not None:
                self.look_band_free(band)
                # Le conseil prend tout l'ecran : il se ferme pour montrer la carte.
                self.side_panel = None
            return True
        if choice.startswith("pfilter:"):
            self.ui["people_filter"] = choice.split(":")[1]
            self.ui["people_scroll"] = 0
            return True
        if choice in ("ptrack", "pthumb"):
            # La barre de la liste : la poignee se glisse ; un clic dans la
            # rainure saute d'une page vers lui.
            info = getattr(self.renderer, "people_scroll_info", None)
            if info is None:
                return True
            lay, n = info
            mx, my = pygame.mouse.get_pos()
            top = int(self.ui.get("people_scroll", 0))
            thumb = people_thumb(lay, n, top)
            if choice == "pthumb" and thumb is not None:
                self.ui["people_drag"] = my - thumb[1]
            elif thumb is not None:
                page = lay["visible"] - 1
                self.ui["people_scroll"] = clamp_people_top(lay, n, top - page if my < thumb[1] else top + page)
            return True
        if choice.startswith("gift:"):
            tid = self.ui.get("people_pick")
            if tid is not None:
                self.issue(commands.make(self.me(), "diplo", tid, "cadeau", float(choice.split(":")[1])))
            return True
        if choice.startswith("present:"):
            tid = self.ui.get("people_pick")
            if tid is not None:
                self.issue(commands.make(self.me(), "diplo", tid, "present", float(choice.split(":")[1])))
            return True
        if choice.startswith("invite:"):
            self.issue(commands.make(self.me(), "invite", int(choice.split(":")[1])))
            return True
        if choice.startswith("diplo:"):
            tid = self.ui.get("people_pick")
            action = choice.split(":")[1]
            if tid is not None:
                if diplo.on_cooldown(self.state, self.state.viewer, tid, action) and action not in diplo.NO_COOLDOWN:
                    self.toast("Vous avez déjà proposé cela récemment.")
                elif action in CONFIRM_TWICE and self.ui.get("diplo_confirm") != (tid, action, self.state.tick_count):
                    # Se revolter, affranchir : cela ne se defait pas ; un second clic le confirme.
                    self.ui["diplo_confirm"] = (tid, action, self.state.tick_count)
                    self.toast(CONFIRM_TWICE[action])
                else:
                    self.ui["diplo_confirm"] = None
                    self.issue(commands.make(self.me(), "diplo", tid, action))
            return True
        return choice == "panel"

    def tuto_other(self, event) -> None:
        """Un geste du joueur (clic, touche, molette) qui n'est pas la croix
        du tutoriel : sa question (« Fermer le tutoriel ? ») tombe (2026-12-08,
        cinquieme tour, le testeur : elle restait affichee apres d'autres
        actions, et un clic bien plus tard sur la croix fermait tout)."""
        if not tutoriel.closing(self.ui):
            return
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if render_tutoriel.tuto_hit(getattr(self.renderer, "tuto_hits", None) or {}, *event.pos) == "close":
                return
        tutoriel.forget_close(self.ui)

    def tuto_click(self, choice) -> None:
        """Un clic dans la fiche du tutoriel (render_tutoriel.tuto_hit)."""
        if choice == "close":
            # Le premier clic demande, le second ferme (2026-12-08, le
            # testeur : un clic fermait tout, sans dire comment rouvrir).
            if tutoriel.ask_close(self):
                self.toast("Tutoriel fermé. F1 rouvre le tutoriel à cette étape.")
        elif choice in ("next", "skip", "prev"):
            # Le second clic d'un double clic n'avance pas d'une etape de plus.
            g = self.ui.setdefault("tuto", {"step": 0})
            if self.now - g.get("went_at", -9.0) < partie_carte.FRESH_CARD:
                return
            if choice == "next" and tutoriel.doing(self.ui) == "geste":
                # SUIVANT ATTEND LE GESTE (2026-12-13, la non-regression de la
                # 0.36.0 : « Passer » etait venu a la place de Suivant, et un
                # clic de plus au meme endroit, par l'habitude des etapes a
                # lire, sautait le geste) : eteint, il le dit a la souris ;
                # Passer, au milieu, saute l'etape.
                theme.mouse_note(TUTO_WAIT_NOTE, pygame.mouse.get_pos())
                return
            tutoriel.go(self, -1 if choice == "prev" else 1)
            self.ui.setdefault("tuto", {"step": 0})["went_at"] = self.now
        elif choice == "card" and tutoriel.closing(self.ui):
            # Un clic ailleurs sur la fiche : on ne ferme pas.
            self.ui["tuto"]["closing"] = False
