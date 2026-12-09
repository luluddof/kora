"""Des donnees, pas des paves ; des etiquettes qui ne se chevauchent pas
(2026-12-09, sixieme tour : un testeur qui ne connait pas le code a rejoue,
et le joueur : « le but c'est pas d'inonder l'UI de paves d'information,
mais plus de donnees, et indiquer si elles montent ou descendent »).

  - une carte qui promet une marche (« Suivre le troupeau », « Partir vers le
    soleil », le clan qui part au loin...) la MONTRE : le cap et les semaines
    de marche, l'hiver la-bas contre ici, ses vivres, une pointe qui monte ou
    descend ; le lieu se marque sur la carte au survol ; jamais sur les terres
    d'une autre de vos bandes ; et la marche y va (« le grand troupeau » menait
    le clan sur les terres de Diar, ou il passait l'hiver le ventre vide) ;
  - la question de la croix du tutoriel attend sa reponse ; la fiche reste a
    sa place dans Peuples ;
  - les etiquettes de la carte (les nombres des jetons, la duree du chemin,
    les noms des peuples) ne se posent jamais l'une sur l'autre
    (« 1 s50aine ») ;
  - la fiche d'une bande ne cache pas sa bande ;
  - les noms de l'arbre restent lisibles (« Le dan » pour « Le clan »).
Chaque test est verifie sur ce que le joueur voit ou vit (l'ecran dessine,
la marche jouee semaine apres semaine)."""

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest

from src.kora import bands, events, partie_carte, points, theme
from src.kora.layout import HUD_HEIGHT, LABEL_DIST
from src.kora.world import axial_to_offset, offset_to_axial
from test_corrections_testeur import W, H, _frames, _play


# --- les marches promises : montrees, tenues, jamais chez une autre de vos bandes ---------


# Chaque carte qui promet une marche : (evenement, choix).
MARCHES = (
    ("loups", 2),
    ("loups_reviennent", 2),
    ("troupeau", 1),
    ("fievre", 2),
    ("orage", 0),
    ("hiver_rude", 1),
    ("jeunes_partent", 2),
)


def test_every_promised_march_is_in_this_list():
    """Une carte nouvelle qui promet une marche a son test ici."""
    found = {
        (eid, i) for eid, ev in events.EVENTS.items() for i, o in enumerate(ev.options)
        if any(e[0] in ("goto_far", "goto_warm") or (e[0] == "split" and len(e) > 2) for e in o.effects)
    }
    assert found == set(MARCHES), found ^ set(MARCHES)


def _chip(opt, icon=None, cap=False):
    for c in opt["chips"]:
        if cap and getattr(c, "cap", None) is not None:
            return c
        if icon and getattr(c, "icon", None) == icon:
            return c
    return None


@pytest.mark.parametrize("event_id, index", MARCHES)
def test_a_promised_march_shows_its_data_avoids_your_bands_and_keeps_its_word(event_id, index):
    """« LE GRAND TROUPEAU » disait « la bande part (10 à 16 lieues) », et le
    clan arrivait sur les terres de Diar, une autre bande du joueur, ou il
    passait l'hiver le ventre vide. Chaque marche promise :
      - se MONTRE en donnees (le joueur : « plus de donnees, et indiquer si
        elles montent ou descendent ») : le cap et les semaines de marche,
        l'hiver la-bas (sa duree) et ses vivres, contre ici, avec leur
        pointe ; le lieu, pour la carte au survol ;
      - ne mene jamais sur les terres d'une autre de vos bandes (la ou elle
        est, ou elle va) ;
      - y va : la marche jouee semaine apres semaine arrive au lieu dit, dans
        le temps dit, et l'hiver y dure ce que la pastille disait."""
    from src.kora import sim
    from test_promesses_et_bords import _autumn, _put, _tall_world
    from test_arbre_et_textes_coupes import _event
    from src.kora.world import local_winter_weeks
    st, play = _play(world=_tall_world(), size=(W, H))
    band = st.bands[partie_carte.first_player_band(st)]
    band.population = max(band.population, 64)
    _put(st, band, 20, 550)
    _autumn(st)
    inst = _event(st, event_id, band.id)
    first = events.options_for(st, inst)[index]["aim"]
    assert first is not None, events.options_for(st, inst)[index]
    st.events.pending = [p for p in st.events.pending if p.uid != inst.uid]
    # Une autre de vos bandes, la ou la marche allait.
    mate = st.bands[bands.split_band(st, band.id)]
    mate.position = first["hex"]
    mate.fu, mate.fv = points.center(mate.position)
    mate.path = []
    inst = _event(st, event_id, band.id)
    opt = events.options_for(st, inst)[index]
    assert not opt["blocked"], opt["blocked"]
    aim = opt["aim"]
    assert aim is not None and st.world.distance(aim["hex"], mate.position) > events.MATES_GAP, (aim, mate.position)
    walk = _chip(opt, cap=True)
    winter = _chip(opt, icon="hiver")
    food = _chip(opt, icon="vivres")
    assert walk is not None and walk[0] == f"{aim['walk']} sem.", opt["chips"]
    assert winter is not None and food is not None, opt["chips"]
    weeks, here = (int(v) for v in winter[0].replace("sem. (ici", "").rstrip(")").split())
    assert here == local_winter_weeks(st.world, band.position)
    assert (winter.arrow == "bas") == (weeks < here) and (winter.arrow == "haut") == (weeks > here), winter
    assert winter[1] == ("gain" if weeks < here else "perte" if weeks > here else "neutre"), winter
    assert len(opt["label"]) < 40 and all(len(c[0]) <= 24 for c in opt["chips"] if getattr(c, "icon", None) or getattr(c, "cap", None) is not None), opt["chips"]
    before = set(st.bands)
    events.choose(st, inst.uid, index)
    walker = band if event_id != "jeunes_partent" else next(st.bands[b] for b in st.bands if b not in before)
    assert walker.order.target_hex == aim["hex"] and walker.path, (walker.order, aim)
    st.clock.paused = False
    ticks = 0
    while walker.path and ticks < aim["walk"] + 4:
        sim.tick(st)
        ticks += 1
    assert not walker.path, "la marche promise ne finit pas"
    assert ticks <= aim["walk"] + 1, (ticks, aim["walk"])
    assert st.world.distance(walker.position, aim["hex"]) <= 1, (walker.position, aim["hex"])
    assert local_winter_weeks(st.world, walker.position) == weeks
    assert st.world.distance(walker.position, mate.position) > events.MATES_GAP


def _braise_marks(before, after, box):
    """Les pixels braise que le survol a poses hors de la dalle."""
    from src.kora.theme import C
    want = tuple(C.braise)[:3]
    w, h = after.get_size()
    bx, by, bw, bh = box
    out = []
    for y in range(HUD_HEIGHT, h, 1):
        for x in range(0, w, 1):
            if bx <= x < bx + bw and by <= y < by + bh:
                continue
            a = tuple(after.get_at((x, y)))[:3]
            if a == want and tuple(before.get_at((x, y)))[:3] != want:
                out.append((x, y))
    return out


def test_the_promised_place_is_pointed_at_on_the_map():
    """Le joueur : « avoir un visuel ». Au survol d'une option qui fait
    marcher la bande, le lieu se marque sur la carte ; hors de vue, une fleche
    au bord de la dalle le montre. Joue (sixieme tour) : la pointe, un
    triangle presque equilateral, vers le nord-ouest semblait montrer l'est.
    La fleche est longue (une hampe, une pointe : trois fois plus longue que
    large) et son axe suit le cap du lieu."""
    import math
    from src.kora import render_panels
    from src.kora.globe import hex_to_globe_screen
    from test_arbre_et_textes_coupes import _event
    st, play, band, other = _two_bands()
    r = play.renderer
    inst = _event(st, "troupeau", band.id)
    play.ui["event_open"] = inst.uid
    _frames(play, 3)
    lay = r.event_hits["modal"]
    box = lay["box"]
    base = r.screen.copy()
    # Le survol de l'option qui marche : une marque braise sur la carte.
    x, y, w, h = lay["options"][1]
    pygame.mouse.set_pos((x + w - 40, y + 12))
    play._on_event(pygame.event.Event(pygame.MOUSEMOTION, pos=(x + w - 40, y + 12), rel=(0, 0), buttons=(0, 0, 0)))
    _frames(play, 3)
    assert _braise_marks(base, r.screen, box), "le survol ne marque rien sur la carte"
    # Hors de vue, dans quatre directions : la fleche suit le cap du lieu.
    yaw, pitch, roll, gcx, gcy, focal, dist = r.globe_view
    sw, sh = r.screen.get_size()
    cx, cy = box[0] + box[2] / 2, box[1] + box[3] / 2
    col, row = axial_to_offset(band.position)
    tried = 0
    for dc, dr in ((-1, -1), (1, -1), (-1, 1), (1, 1), (0, -1), (-1, 0)):
        goal = None
        for k in range(4, 120):
            hx = offset_to_axial((col + dc * k) % 480, max(1, min(238, row + dr * k)))
            to = hex_to_globe_screen(hx, st.world, yaw, pitch, roll, gcx, gcy, focal, dist)
            if to is not None and not (0 <= to[0] <= sw and HUD_HEIGHT <= to[1] <= sh):
                goal = (hx, to)
                break
        if goal is None:
            continue
        hx, to = goal
        _frames(play, 1)
        pygame.mouse.set_pos((5, sh - 5))
        play._on_event(pygame.event.Event(pygame.MOUSEMOTION, pos=(5, sh - 5), rel=(0, 0), buttons=(0, 0, 0)))
        _frames(play, 2)
        before = r.screen.copy()
        render_panels._mark_aim(r, st, {"hex": hx, "walk": 5, "band": band.id}, box)
        pts = _braise_marks(before, r.screen, box)
        assert len(pts) > 20, (dc, dr, len(pts))
        mx = sum(p[0] for p in pts) / len(pts)
        my = sum(p[1] for p in pts) / len(pts)
        sxx = sum((p[0] - mx) ** 2 for p in pts) / len(pts)
        syy = sum((p[1] - my) ** 2 for p in pts) / len(pts)
        sxy = sum((p[0] - mx) * (p[1] - my) for p in pts) / len(pts)
        tr, det = sxx + syy, sxx * syy - sxy * sxy
        big = tr / 2 + math.sqrt(max(0.0, tr * tr / 4 - det))
        small = tr / 2 - math.sqrt(max(0.0, tr * tr / 4 - det))
        axis = (sxy, big - sxx) if abs(sxy) > 1e-9 else ((1.0, 0.0) if sxx >= syy else (0.0, 1.0))
        n = math.hypot(*axis)
        ux, uy = to[0] - cx, to[1] - cy
        nu = math.hypot(ux, uy)
        cos = abs(axis[0] * ux + axis[1] * uy) / (n * nu)
        assert big > 3 * max(small, 0.5), ("une fleche, pas un triangle", dc, dr, big, small)
        assert cos > 0.9, ("la fleche suit le cap du lieu", dc, dr, cos)
        tried += 1
    assert tried >= 4, tried


# --- les etiquettes de la carte ------------------------------------------------------------


def _two_bands(width=480, height=240):
    """Une partie sur un monde a l'echelle (les cases de quelques dizaines
    de pixels de pres) : votre bande et un clan qui s'en est detache, a deux
    cases a l'est ; la premiere choisie."""
    from src.kora.types import Terrain
    from src.kora.world import make_filled_world
    st, play = _play(world=make_filled_world(width, height, Terrain.VALLEE, wrap_x=True), size=(W, H))
    band = st.bands[partie_carte.first_player_band(st)]
    band.population = max(band.population, 60)
    other = st.bands[bands.split_band(st, band.id)]
    col, row = axial_to_offset(band.position)
    other.position = offset_to_axial((col + 2) % width, row)
    other.fu, other.fv = points.center(other.position)
    other.path = []
    play.selected = band.id
    _frames(play, 2)
    return st, play, band, other


def test_map_labels_never_sit_on_one_another():
    """Le testeur : « 1 s50aine », « 2 s49naines » : la duree d'une marche
    posee sur le nombre de la bande voisine. Deux de vos bandes proches, le
    chemin de l'une s'arrete sur l'autre ou a son pied, de pres puis de plus loin
    (les jetons se rapprochent a l'ecran) : aucune etiquette (les nombres,
    « 1 semaine ») ne touche une autre, ni le jeton d'une autre bande."""
    from src.kora.commands import set_goto
    from src.kora.globe import dist_from_zoom
    st, play, band, other = _two_bands()
    r = play.renderer
    col, row = axial_to_offset(band.position)
    checked = 0
    for zoom in (3.2, 2.0, 1.3, 1.0, 0.85):
        assert dist_from_zoom(zoom) <= LABEL_DIST
        play.zoom = zoom
        for dc, dr in ((2, 0), (3, 0), (2, 1), (1, 1), (3, 1), (1, -1), (2, -1)):
            goal = offset_to_axial((col + dc) % 480, row + dr)
            if not set_goto(st, band.id, goal):
                continue
            _frames(play, 2)
            labels = r.map_labels
            nums = [rect for text, rect in labels if text.isdigit()]
            assert len(nums) == 2, labels
            for i, (a_text, a) in enumerate(labels):
                for b_text, b in labels[i + 1:]:
                    assert theme.overlap(a, b) == 0, (zoom, (dc, dr), a_text, a, b_text, b)
            checked += 1
    assert checked >= 15


# --- la fiche de la bande ne la cache pas --------------------------------------------------


def _pawn_at(play, band, spot):
    """La camera tournee pour poser le jeton de la bande en `spot` (a
    l'ecran), sans glisser."""
    from src.kora.globe import lonlat_from_offset, north_up_holding, ray_point, view_params
    world = play.state.world
    col, row = points.to_colrow(*points.point_of(world, band))
    lon, lat = lonlat_from_offset(col, row, world.width, world.height)
    cx, cy, focal, dist = view_params(play.zoom, W, H, HUD_HEIGHT)
    point = ray_point((spot[0] - cx) / focal, (cy - spot[1]) / focal, dist, 0.9)
    play.spin = None
    play.set_cam(north_up_holding(lon, lat, point, play.globe_yaw, play.globe_pitch) + (0.0,))
    _frames(play, 2)


def _pawn(play, band):
    from src.kora.globe import view_params
    from src.kora.layout import band_screen_positions
    cx, cy, focal, dist = view_params(play.zoom, W, H, HUD_HEIGHT)
    return band_screen_positions(play.state, *play.cam(), cx, cy, focal, dist)[band.id]


def _hidden(box, pawn):
    """Le jeton (et son nombre a droite) touche-t-il la fiche, a 8 pixels
    pres ?"""
    x, y, r = pawn
    return box[0] - r - 30 <= x <= box[0] + box[2] + r + 8 and box[1] - r - 8 <= y <= box[1] + box[3] + r + 8


def test_the_band_card_never_hides_its_band():
    """Le testeur, une partie neuve : sa bande marchee au coin de sa fiche,
    « les pions colles au coin de la fiche, a moitie caches ». Ou que soit le
    jeton sous la fiche (son coin, son milieu, son bord), la fiche glisse de
    cote et le laisse voir ; ses ordres se cliquent ou elle est dessinee ; la
    camera n'a pas bouge ; le jeton parti, elle revient a sa place."""
    st, play, band, other = _two_bands()
    r = play.renderer
    home = r.band_hits["box"]
    assert not _hidden(home, _pawn(play, band))
    for spot in ((home[0] + home[2] - 4, home[1] + 14), (home[0] + 30, home[1] + 40), (home[0] + home[2] // 2, home[1] + 100), (home[0] + home[2] + 10, home[1] - 6)):
        _pawn_at(play, band, spot)
        cam = play.cam()
        pawn = _pawn(play, band)
        assert abs(pawn[0] - spot[0]) < 3 and abs(pawn[1] - spot[1]) < 3, (pawn, spot)
        box = r.band_hits["box"]
        assert not _hidden(box, pawn), (spot, box, pawn)
        assert play.cam() == cam, "la camera ne bouge pas"
        scinder = r.band_hits["buttons"]["split"]
        assert box[0] <= scinder[0] and scinder[0] + scinder[2] <= box[0] + box[2]
    _pawn_at(play, band, (W // 2, 200))
    assert r.band_hits["box"] == home, "le jeton loin : la fiche à sa place"


def test_the_band_card_holds_still_under_the_mouse():
    """La souris sur un ordre de la fiche, le jeton qui passe dessous : la
    fiche ne s'enleve pas sous le clic (il deviendrait un ordre de marche)."""
    st, play, band, other = _two_bands()
    r = play.renderer
    home = r.band_hits["box"]
    pygame.mouse.set_pos((home[0] + 40, home[1] + home[3] - 30))
    _frames(play, 2)
    _pawn_at(play, band, (home[0] + home[2] - 4, home[1] + 14))
    assert r.band_hits["box"] == home
    pygame.mouse.set_pos((200, 300))
    _frames(play, 2)
    assert r.band_hits["box"] != home


# --- le tutoriel : sa place dans Peuples, sa question --------------------------------------


@pytest.mark.parametrize("size", [(1536, 864), (1280, 720), (1920, 1080)])
def test_the_tutorial_card_keeps_its_place_in_peoples(size):
    """Le testeur : dans Peuples, la fiche du tutoriel sautait en bas a
    gauche, et il fallait la chercher. Elle reste a sa place, en haut a
    gauche, la ou elle etait sur la carte ; Peuples commence a sa droite,
    sans rien sous elle, et se lit (sa largeur)."""
    from src.kora import tutoriel
    from test_arbre_et_textes_coupes import _guided, _press
    st, play = _guided("peuples", size)
    on_map = play.renderer.tuto_hits["box"]
    _press(play, pygame.K_p)
    _frames(play, 8, dt=0.5)
    assert play.side_panel == "peuples" and tutoriel.doing(play.ui) == "vu"
    card = play.renderer.tuto_hits["box"]
    assert card[:2] == on_map[:2], (card, on_map)
    box = play.renderer.side_hits["box"]
    assert theme.overlap(card, box) == 0, (card, box)
    assert box[2] >= 640 and box[0] + box[2] <= size[0], box


# --- les noms de l'arbre restent lisibles --------------------------------------------------


@pytest.mark.parametrize("family", ["sans-bold", "sans", "sc-bold"])
def test_letters_that_would_read_as_another_never_touch(family):
    """« Le dan » pour « Le clan » (le testeur, l'arbre a 56 %) : la police
    grasse collait le « c » au « l » a presque toutes les tailles. Dans les
    polices du jeu, de 9 a 22 pixels, les deux lettres d'une paire qui se
    lirait comme une autre (cl : d, rn : m, vv : w) sont deux taches d'encre
    separees (alpha >= 128) ; et la largeur mesuree (size) est celle du
    texte dessine (les colonnes, les coupes « … » se calculent juste)."""
    pygame.init()
    pygame.display.set_mode((10, 10))
    for px in range(9, 23):
        font = theme.font_file(family, px)
        for word in ("cl", "rn", "vv"):
            surf = font.render(word, True, (255, 255, 255))
            ink = pygame.mask.from_surface(surf, 128)
            assert len(ink.connected_components()) >= 2, (family, px, word)
        for text in ("Le clan", "Journal des tournants", "Le clan · 47"):
            assert font.size(text)[0] == font.render(text, True, (255, 255, 255)).get_width(), (family, px, text)


def test_tree_names_never_shrink_below_their_legible_size():
    """L'arbre de loin (le testeur : de 20 a 30 %, des noms de 9 pixels,
    resserres, aux lignes qui se touchent). A tous les zooms, un nom de
    savoir est ecrit en 11 pixels au moins (render_tech.TREE_MIN_PX) ; sinon
    il se coupe, et la souris dessus le dit entier."""
    from src.kora import layout, render_tech
    from test_corrections_testeur import _play as play_
    st, play = play_(size=(W, H))
    play.side_panel = "savoirs"
    _frames(play, 3)
    lay = play.renderer.side_hits["tech"]
    floor = theme.font_file("sans", render_tech.TREE_MIN_PX).get_height()
    seen = 0
    for z100 in range(15, 161, 5):
        play.ui["tech_cam"] = layout.clamp_cam((lay["cam"][0], lay["cam"][1], z100 / 100), lay["view"], lay["world"])
        _frames(play, 1)
        names = play.renderer.side_hits["tech"]["names"]
        for tid, (height, parts, _rect) in names.items():
            assert height >= floor, (z100, tid, height, parts)
            seen += 1
    assert seen > 100
