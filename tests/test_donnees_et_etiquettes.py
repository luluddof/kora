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


# --- la fiche du tutoriel ne couvre jamais ce qu'elle explique ---------------------------


TUTO_SIZES = ((1536, 864), (1366, 768), (1280, 720), (1024, 768), (1024, 600))


def _tuto_at(key, size):
    """La partie guidee arrivee a l'etape `key`, ce que l'etape fait ouvrir
    ouvert comme le joueur l'ouvre (une touche, un clic) : l'arbre, Peuples,
    le Journal, la liste des cartes ; « Vos gens » : la bande cliquee (sa
    fiche, en bas)."""
    from test_arbre_et_textes_coupes import _guided, _press
    from test_corrections_testeur import _click
    st, play = _guided(key, size)
    r = play.renderer
    keys = {"savoirs": pygame.K_t, "peuples": pygame.K_p, "journal": pygame.K_j}
    if key in keys:
        _press(play, keys[key])
    elif key == "cartes":
        _click(play, _middle(r.mode_hits["button"]))
    elif key == "bande":
        x, y, _rad = _spots(play)[partie_carte.first_player_band(st)]
        _click(play, (int(x), int(y)))
    _frames(play, 3)
    return st, play


def _middle(rect):
    return (rect[0] + rect[2] // 2, rect[1] + rect[3] // 2)


def _spots(play) -> dict:
    """Ou sont les jetons a l'ecran (x, y, rayon), par bande."""
    from src.kora.globe import view_params
    from src.kora.layout import band_screen_positions
    w, h = play.renderer.screen.get_size()
    cx, cy, focal, dist = view_params(play.zoom, w, h, HUD_HEIGHT)
    return band_screen_positions(play.state, *play.cam(), cx, cy, focal, dist)


def _tuto_shows(play, key) -> list:
    """Ce que la fiche du tutoriel ne doit jamais couvrir a cette etape :
    ce que l'etape explique (son onglet, le bouton du temps, celui des
    cartes et sa liste, la fenetre ouverte) et, a toutes les etapes, vos
    bandes (leur jeton, sa couronne, son nombre), la fiche de la bande
    choisie, les onglets, le bouton des cartes, la barre du temps."""
    from src.kora import tutoriel
    r = play.renderer
    st = play.state
    out = []
    for bid, spot in _spots(play).items():
        b = st.bands.get(bid)
        if b is None or b.tribe_id != st.viewer:
            continue
        x, y, rad = spot
        w, h = r.screen.get_size()
        if 0 <= x <= w and HUD_HEIGHT <= y <= h:
            out.append(("le jeton de la bande", (int(x - rad - 2), int(y - rad - 12), int(2 * rad + 34), int(2 * rad + 14))))
    hud = getattr(r, "hud_hits", None) or {}
    if hud.get("pause"):
        out.append(("le bouton du temps", hud["pause"]))
    for n, rect in (hud.get("speeds") or {}).items():
        out.append((f"la vitesse {n}", rect))
    side = getattr(r, "side_hits", None) or {}
    for name, rect in (side.get("tabs") or {}).items():
        out.append((f"l'onglet {name}", rect))
    mode = getattr(r, "mode_hits", None) or {}
    if mode.get("button"):
        out.append(("le bouton Carte", mode["button"]))
    for name, rect in (mode.get("items") or {}).items():
        out.append((f"la carte {name}", rect))
    band = getattr(r, "band_hits", None) or {}
    if play.selected is not None and band.get("box"):
        out.append(("la fiche de la bande", band["box"]))
    panel = side.get("panel")
    if panel == "savoirs":
        tech = side.get("tech") or {}
        if tech.get("view"):
            out.append(("l'arbre des savoirs", tech["view"]))
        for name, rect in (tech.get("tabs") or {}).items():
            out.append((f"l'onglet {name} de l'arbre", rect))
    elif panel and side.get("box") and side["box"][2] > 0:
        out.append((f"la fenetre {panel}", side["box"]))
    step = tutoriel.BY_KEY[key]
    if step.look:
        assert panel, (key, "la fenetre de l'etape n'est pas ouverte")
    return out


@pytest.mark.parametrize("size", TUTO_SIZES)
def test_the_tutorial_card_never_covers_what_it_explains(size):
    """Un ami du joueur : « la boite du tutoriel cache la fenetre des
    peuples ». A chaque etape, a chaque taille d'ecran (la sienne et plus
    petit), ce que l'etape fait ouvrir ouvert : la fiche du tutoriel ne
    couvre jamais ce qu'elle explique (la fenetre, l'onglet, le bouton), ni
    vos bandes, ni la fiche de la bande choisie, ni les boutons de l'ecran.
    Elle se met a cote, ou se fait petite ; et elle se lit toujours (son
    titre et ses boutons dans l'ecran)."""
    from src.kora import tutoriel
    w, h = size
    for step in tutoriel.STEPS:
        st, play = _tuto_at(step.key, size)
        box = play.renderer.tuto_hits["box"]
        assert 0 <= box[0] and box[0] + box[2] <= w and HUD_HEIGHT <= box[1] and box[1] + box[3] <= h, (step.key, box)
        for name, rect in _tuto_shows(play, step.key):
            assert theme.overlap(box, rect) == 0, (size, step.key, name, rect, box)


def test_a_card_decided_during_a_reading_step_does_not_restart_the_time():
    """Joue (2026-12-09) : « Le temps » fait, le joueur relance le temps ;
    une carte arrive et l'arrete (« Pause : une décision ») ; Suivant mene a
    « Manger », une etape a lire ; la carte decidee relancait le temps, et
    les semaines couraient pendant qu'on lisait, jusqu'a la famine. L'etape a
    lire garde le temps arrete, la carte decidee comprise."""
    from src.kora import tutoriel
    from test_arbre_et_textes_coupes import _click_at, _event, _guided, _press
    st, play = _guided("temps", (1280, 720))
    # La pause a l'arrivee d'une carte, comme dans le jeu (conftest l'ote).
    play.settings.pauses["decision"] = True
    _press(play, pygame.K_SPACE)
    for _ in range(600):
        _frames(play, 1, dt=0.05)
        if tutoriel.doing(play.ui) == "fait":
            break
    assert tutoriel.doing(play.ui) == "fait" and st.clock.paused
    # Le joueur relance le temps ; une carte arrive et l'arrete.
    _press(play, pygame.K_SPACE)
    assert not st.clock.paused
    inst = _event(st, "troupeau")
    for _ in range(600):
        _frames(play, 1, dt=0.05)
        if st.clock.paused:
            break
    assert st.clock.paused and play.pause_why is not None and play.pause_why[0] == "decision", play.pause_why
    _click_at(play, play.renderer.tuto_hits["next"])
    assert tutoriel.current(play.ui).key == "manger"
    week = st.tick_count
    events.choose(st, inst.uid, 2)
    _frames(play, 120, dt=0.05)
    assert st.clock.paused and st.tick_count == week, (st.clock.paused, st.tick_count - week)


@pytest.mark.parametrize("size", ((1280, 720), (1024, 600)))
def test_the_more_alerts_line_never_writes_on_the_band_card(size, monkeypatch):
    """Joue (2026-12-09, 1280x720) : le Journal ouvert range la fiche de la
    bande a gauche ; les alertes s'arretaient au-dessus d'elle, mais la ligne
    « et 2 autres alertes » s'ecrivait SUR la fiche. Rien de la colonne ne
    passe sous son plancher (Renderer.left_floor)."""
    from src.kora import objectifs, render_objectifs, theme
    from test_arbre_et_textes_coupes import _guided, _press
    fake = [{"key": f"essai:{i}", "text": f"Alerte d'essai {i}", "tone": "alerte", "icon": "grenier", "action": "tab_tribu"} for i in range(6)]
    monkeypatch.setattr(objectifs, "alertes", lambda state, tribe=None: fake)
    st, play = _guided("journal", size)
    _frames(play, 3)
    written = []
    real = theme.text

    def spy(surf, text, role, color, pos, *a, **k):
        if isinstance(text, str) and "autre" in text and "alerte" in text:
            # Le plancher de CETTE image (la fiche se dessine avant la colonne).
            written.append((pos[1], play.renderer.left_floor))
        return real(surf, text, role, color, pos, *a, **k)

    monkeypatch.setattr(theme, "text", spy)
    _press(play, pygame.K_j)
    r = play.renderer
    for _ in range(3):
        written.clear()
        _frames(play, 1)
        box = (r.band_hits or {}).get("box")
        assert box is not None and box[0] < 310, box
        for y, floor in written:
            assert y + render_objectifs.LINE_H <= floor, (y, floor, box)
        for rect, _act in r.alert_hits:
            assert rect[1] + rect[3] <= r.left_floor, (rect, r.left_floor)


# --- le tutoriel : sa place dans Peuples, sa question --------------------------------------


@pytest.mark.parametrize("size", [(1920, 1080), (1536, 864), (1366, 768), (1280, 720), (1024, 600)])
def test_the_tutorial_card_keeps_its_place_in_peoples(size):
    """Le testeur : dans Peuples, la fiche du tutoriel sautait en bas a
    gauche, et il fallait la chercher ; un ami du joueur : elle cachait la
    fenetre des peuples. Elle reste a sa place, en haut a gauche, la ou elle
    etait sur la carte ; Peuples ne passe jamais dessous et garde sa largeur
    lisible (layout.PEOPLES_MIN) : a cote d'elle s'il y a la place (elle s'y
    fait plus etroite), sinon sous elle, en bandeau ; ses boutons et son
    titre dans l'ecran."""
    from src.kora import tutoriel
    from src.kora.layout import PEOPLES_MIN
    from test_arbre_et_textes_coupes import _guided, _press
    st, play = _guided("peuples", size)
    on_map = play.renderer.tuto_hits["box"]
    _press(play, pygame.K_p)
    _frames(play, 8, dt=0.5)
    assert play.side_panel == "peuples" and tutoriel.doing(play.ui) == "vu"
    hits = play.renderer.tuto_hits
    card = hits["box"]
    assert card[:2] == on_map[:2], (card, on_map)
    box = play.renderer.side_hits["box"]
    assert theme.overlap(card, box) == 0, (card, box)
    assert box[2] >= PEOPLES_MIN and box[0] + box[2] <= size[0], box
    assert box[3] >= 420 and box[1] + box[3] <= size[1], box
    for key in ("next", "prev", "close"):
        rect = hits[key]
        assert rect is not None and theme.overlap(rect, card) == rect[2] * rect[3], (key, rect, card)
    if size[0] >= 1440:
        assert card[0] + card[2] < box[0], "à côté de Peuples"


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
