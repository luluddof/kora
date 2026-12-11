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
    places,
    render_tech,
    render_treasury,
    render_tutoriel,
    render_decisions,
    render_wars,
    screens,
    situations,
    troupes,
    tutoriel,
    villages,
    wars,
)
from src.kora import glisse, points
from src.kora.gamestate import log_of
from src.kora.globe import HEX_ROW_SHIFT, lonlat_from_offset, north_up_holding, ray_point, view_params
from src.kora.layout import FILTER_BY_HIT, HUD_HEIGHT, TREE_ZOOM_STEP, band_screen_positions, clamp_people_top, people_thumb, side_hit, side_layout, zoom_at
from src.kora.world import axial_to_offset
from src.kora.sim import player_home_hex
from src.kora.situations import SPECS
from src.kora.types import Hex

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
    fermee l'oublie (fenetres.forget)."""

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
                self.win_moves[drag["key"]] = (drag["off"][0] + event.pos[0] - ax, drag["off"][1] + event.pos[1] - ay)
                return True
            if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                self.end_window_drag()
                return True
            # Pendant le glisser, la souris ne fait rien d'autre.
            return event.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP, pygame.MOUSEWHEEL)
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and not self.menu_open and not self.settings.open:
            key = fenetres.grab_at(self.renderer, *event.pos)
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

    def window_frame(self) -> None:
        """Avant le dessin : l'ecart des fenetres et celle que la souris
        tient ou survole (sa poignee s'eclaire) ; une fenetre fermee pendant
        le glisser (Echap, une touche) le finit."""
        if self.win_drag is not None and self.win_drag["key"] is not None:
            if self.win_drag["key"] not in (getattr(self.renderer, "windows", None) or {}):
                self.win_drag = None
            elif self.win_drag["key"] not in fenetres.grabbable_keys(self.renderer):
                # Une carte a decider s'ouvre pendant le glisser (la derniere
                # semaine, une famine) : la fenetre se pose la, et la souris
                # tenue ne fait plus rien jusqu'au relacher (2026-12-09, joue).
                self.end_window_drag()
                self.win_drag = {"key": None}
        self.renderer.moved = self.win_moves
        self.renderer.window_hot = self.win_drag["key"] if self.win_drag is not None else self.window_under_mouse()

    def window_under_mouse(self):
        """La fenetre dont la barre s'attrape sous la souris, ou None (rien
        ne s'attrape sous le menu ou les Reglages)."""
        if self.menu_open or self.settings.open:
            return None
        return fenetres.grab_at(self.renderer, *pygame.mouse.get_pos())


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

    def free_spot(self) -> tuple[float, float]:
        sw, sh = self.screen.get_size()
        left, right, top, bottom = 0.0, float(sw), float(HUD_HEIGHT), float(sh)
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
        card = (getattr(r, "band_hits", None) or {}).get("box")
        if self.selected is not None and self.selected in self.state.bands and card and card[2] > 0:
            if card[0] < right and card[0] + card[2] > left:
                bottom = min(bottom, float(card[1]) - 8.0)
        if right - left < 220 or bottom - top < 160:
            return sw / 2.0, (HUD_HEIGHT + sh) / 2.0
        return (left + right) / 2.0, (top + bottom) / 2.0

    def look_free(self, col: float, row: float) -> None:
        """La camera glisse jusqu'a poser ce point du monde (colonne, rangee)
        au milieu de la carte libre (free_spot)."""
        sw, sh = self.screen.get_size()
        world = self.state.world
        lon, lat = lonlat_from_offset(col, row, world.width, world.height)
        sx, sy = self.free_spot()
        zoom = getattr(self, "zoom_goal", None) or self.zoom
        cx, cy, focal, dist = view_params(zoom, sw, sh, HUD_HEIGHT)
        point = ray_point((sx - cx) / focal, (cy - sy) / focal, dist, 0.9)
        self.look_at(*north_up_holding(lon, lat, point, self.globe_yaw, self.globe_pitch))

    def look_band_free(self, band) -> None:
        """Le jeton de l'unite (son point, points.py ; celui de la semaine
        montree : glisse.shown_point) au milieu de la carte libre."""
        self.look_free(*glisse.shown_point(self.state, band))

    def panel_follow(self) -> None:
        """LE PANNEAU NE CACHE PAS LA BANDE CHOISIE (2026-12-08, troisieme
        tour, le testeur : Tribu s'ouvrait sur sa bande). Un panneau de cote
        vient de s'ouvrir (Tribu, le journal : ceux qui laissent la carte a
        gauche) et le jeton de la bande choisie est dessous ou a son bord : la
        camera glisse jusqu'a le poser dans la carte libre (look_band_free).
        Une fois, a l'ouverture ; ensuite le joueur deplace la carte comme il
        veut. L'arbre et Peuples couvrent toute la carte : rien a faire.
        LA VUE RENDUE (2026-12-08, cinquieme tour, le testeur : Tribu ferme, la
        vue restait decalee, et la moitie droite de l'ecran etait noire : des
        terres jamais vues, que la vue d'avant ne montrait pas) : le panneau
        ferme, la camera revient ou elle etait, si le joueur ne l'a pas bougee
        depuis (sinon elle reste ou il l'a mise)."""
        now, was = self.side_panel, getattr(self, "_panel_seen", None)
        self._panel_seen = now
        back = getattr(self, "_panel_back", None)
        if now is None and back is not None:
            self._panel_back = None
            if self._view_untouched(back):
                self.look_at(*back["cam"])
        if now is None or now == was or self.selected is None:
            return
        band = self.state.bands.get(self.selected)
        if band is None or band.tribe_id != self.state.viewer or band.population <= 0:
            return
        sw, sh = self.screen.get_size()
        box = side_layout(sw, sh, panel=now)["box"]
        if not box or box[2] <= 0 or box[0] < sw * 0.3:
            return
        gcx, gcy, focal, dist = view_params(self.zoom, sw, sh, HUD_HEIGHT)
        spot = band_screen_positions(self.state, self.globe_yaw, self.globe_pitch, getattr(self, "globe_roll", 0.0), gcx, gcy, focal, dist).get(band.id)
        if spot is None:
            return
        x, y, rad = spot
        if box[0] - rad - 40 <= x <= box[0] + box[2] + rad and box[1] - rad <= y <= box[1] + box[3] + rad:
            # La vue d'avant (celle d'avant le premier panneau, s'il en passe
            # plusieurs), pour la rendre a la fermeture.
            first = back["cam"] if back is not None and self._view_untouched(back) else (self.globe_yaw, self.globe_pitch)
            self.look_band_free(band)
            self._panel_back = {"cam": first, "goal": self.cam_goal, "zoom": self._zoom_aim()}

    def _zoom_aim(self) -> float:
        goal = getattr(self, "zoom_goal", None)
        return goal if goal is not None else self.zoom

    def _view_untouched(self, back) -> bool:
        """La camera est-elle encore celle que panel_follow a posee (en route
        vers elle, ou arrivee), au meme zoom ?"""
        if abs(self._zoom_aim() - back["zoom"]) > 1e-9:
            return False
        goal = getattr(self, "cam_goal", None)
        if goal is not None:
            return goal == back["goal"]
        if back["goal"] is None:
            return False
        gy, gp = back["goal"]
        dy = (gy - self.globe_yaw + math.pi) % (2.0 * math.pi) - math.pi
        return abs(dy) < 1e-6 and abs(gp - self.globe_pitch) < 1e-6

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
        """Fonder un village : un choix qui arrete le temps (en solo)."""
        if self.ui["found"] is None and self.mp is None:
            self.resume_after_found = not self.state.clock.paused
            self.state.clock.paused = True
        self.ui["found"] = band_id
        self.ui["found_oath"] = None
        self.side_panel = None

    def close_found(self) -> None:
        self.ui["found"] = None
        self.ui["found_oath"] = None
        if self.resume_after_found:
            self.state.clock.paused = False
        self.resume_after_found = False

    def open_village(self, site_id) -> None:
        screens.open(self.ui, "village", site_id)
        self.ui["village_pick"] = None
        self.side_panel = None

    def open_savoirs(self) -> None:
        """Ouvrir l'arbre des savoirs (T, l'onglet, le bouton de la barre,
        l'alerte, la nouvelle d'un savoir fini). La recherche qui attend : sur
        un savoir qu'on peut apprendre (objectifs.next_techs : celui du
        chemin, ou ce qui y mene), Apprendre allume (2026-12-08, deuxieme
        tour : le bouton "Choisir un savoir" ouvrait la fiche sur Premieres
        semailles, verrouillee, Apprendre eteint). Sinon comme avant (la
        fiche : learning.shown)."""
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
        self.ui["tech_tab"] = "arbre"
        self.tech_pick = tid
        w, h = self.screen.get_size()
        # La vue telle qu'elle sera : a cote de la fiche du tutoriel s'il est
        # ouvert (2026-12-10, septieme tour).
        self.ui["tech_cam"] = render_tech.focus_cam(self.state, w, h, focus=tid, aside=render_tutoriel.aside_width(self.ui, w))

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

    def open_event(self, uid) -> None:
        if events.find(self.state, uid) is None:
            return
        if self.ui["event_open"] is None and self.mp is None:
            # Lire un evenement met en pause (en solo) ; on reprend en le fermant.
            self.resume_after_event = not self.state.clock.paused
            self.state.clock.paused = True
        self.ui["event_open"] = uid
        # Ouverte au moins une fois : elle ne s'ouvrira pas d'elle-meme a sa
        # derniere semaine (Play._open_unseen).
        opened = getattr(self, "cards_opened", None)
        if opened is not None:
            opened.add(uid)

    def see_event(self, uid) -> None:
        """« Voir » sur la dalle d'une carte (events.place_of, 2026-12-08) :
        la carte se range a gauche (E la rouvre), le temps reste arrete, la
        camera va au lieu ; la bande dont elle parle est choisie."""
        inst = events.find(self.state, uid)
        if inst is None:
            return
        band, where = events.place_of(self.state, inst)
        self.resume_after_event = False
        self.close_event()
        if band is not None:
            self.selected = band.id
            self.look_band_free(band)
        elif where is not None:
            self.look_hex_free(where)

    def close_event(self) -> None:
        self.ui["event_open"] = None
        if self.resume_after_event and not events.pending(self.state, self.state.viewer):
            self.state.clock.paused = False
        elif self.resume_after_event:
            self.state.clock.paused = False
        self.resume_after_event = False

    def open_situation(self, uid) -> None:
        if situations.find(self.state, uid) is None:
            return
        if self.ui["situation_open"] is None and self.mp is None:
            # Lire une crise met en pause (en solo) ; on reprend en fermant.
            self.resume_after_situation = not self.state.clock.paused
            self.state.clock.paused = True
        self.ui["situation_open"] = uid

    def close_situation(self) -> None:
        self.ui["situation_open"] = None
        if self.resume_after_situation:
            self.state.clock.paused = False
        self.resume_after_situation = False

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
        if choice in ("tview", "tzoom_in", "tzoom_out", "tcenter"):
            lay = self.renderer.side_hits.get("tech")
            if not lay:
                return True
            mx, my = pygame.mouse.get_pos()
            view, world, cam = lay["view"], lay["world"], lay["cam"]
            if choice == "tview":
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
            if key == "savoirs" and self.side_panel != key:
                self.open_savoirs()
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
        if choice.startswith("tech:"):
            self.tech_pick = choice[5:]
            return True
        if choice.startswith("ttab:"):
            self.ui["tech_tab"] = choice[5:]
            self.ui["base_confirm"] = None
            return True
        if choice == "nlaws":
            # La base des nombres est une loi : l'ecran du pays.
            self.open_screen("pays")
            return True
        if choice.startswith("era:"):
            self.ui["era"] = int(choice[4:])
            self.tech_pick = None
            return True
        if choice == "learn":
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
            bid = int(choice.split(":")[1])
            self.ui["tribe_pick"] = bid
            return True
        if choice.startswith("place:"):
            # Un lieu nomme par un texte (l'objectif : "une terre a cultiver",
            # 2026-12-04) : la camera y glisse et sa fiche s'epingle.
            _k, q, r = choice.split(":")
            self.show_place_free(Hex(int(q), int(r)))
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
        elif choice == "next":
            tutoriel.go(self, 1)
        elif choice == "prev":
            tutoriel.go(self, -1)
        elif choice == "card" and tutoriel.closing(self.ui):
            # Un clic ailleurs sur la fiche : on ne ferme pas.
            self.ui["tuto"]["closing"] = False
