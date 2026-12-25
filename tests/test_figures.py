"""LES GENS ET LES LIEUX EN FIGURES (figures, render_gens, rive ; 2026-12-22) : ce que
le joueur vise, lit et voit marcher.

  - la souris vise ce qu'elle voit : la figure entiere, jamais moins qu'avant,
    et la petite a cote de la grosse ;
  - un camp n'est pas dans l'eau, et le clic suit le dessin ; le jeu, lui, ne
    bouge pas ;
  - le pas suit le chemin fait, et se fige en pause ;
  - un village garde son plan ; une plaque garde son cote ; le nom d'un pays
    ne se pose sur personne ; les noms partent quand on s'eloigne ;
  - les images : toutes la, et moins de 100 Mo en memoire.
"""

from __future__ import annotations

import json
import math

import numpy as np
import pygame
import pytest

from src.kora import app, figures, glisse, layout, memory, partie, partie_carte, places, points, render_gens, rive
from src.kora.globe import look_at_offset, view_params
from src.kora.layout import HUD_HEIGHT
from src.kora.render import Renderer
from src.kora.types import Hex, Order, OrderKind
from src.kora.vision import recompute_vision
from test_approach import _state

W, H = 1536, 864
MOI = 1


@pytest.fixture
def en_figures(monkeypatch):
    monkeypatch.setattr(figures, "STYLE", "reel")
    monkeypatch.setattr(figures, "_CAPS", {})
    pygame.init()


def _zoom(dist: float) -> float:
    return max(1e-3, ((2.15 / (dist - 1.022)) - 0.40) / 5.4) ** (1 / 1.45)


def _jeu(st, dist=1.09):
    play = partie.Play(Renderer(pygame.display.set_mode((W, H))), None, app._start_view(st, MOI, W, H))
    play.sw, play.sh, play.zoom = W, H, _zoom(dist)
    col, row = points.to_colrow(*points.point_of(st.world, st.bands[MOI]))
    play.globe_yaw, play.globe_pitch = look_at_offset(col, row, st.world.width, st.world.height)
    return play


def _places(play):
    cx, cy, f, d = view_params(play.zoom, W, H, HUD_HEIGHT)
    return layout.band_screen_positions(play.state, *play.cam(), cx, cy, f, d), d


def _vise(play, x, y):
    hit = partie_carte.band_at_pixel(play.state, x, y, play.zoom, *play.cam(), W, H)
    return hit.id if hit is not None else None


def _seule():
    """Notre bande, seule au monde, qui campe."""
    st = _state()
    for bid in [b for b in st.bands if b != MOI]:
        st.bands[bid].population = 0
    st.bands[MOI].population = 60
    recompute_vision(st)
    return st


# --- la souris ---------------------------------------------------------------------------------


def test_the_mouse_hits_the_whole_figure_and_never_less_than_before(en_figures, monkeypatch):
    play = _jeu(_seule())
    spots, dist = _places(play)
    x, y, _r = spots[MOI]
    k = rive.echelle(dist)
    rx, ry = figures.au_sol("camp2", k)
    pied = y + figures.PIED["bande"] * k
    # Au bord de l'anneau, dans les tentes : c'est elle (un jeton : non).
    for at in ((x + rx - 3, pied), (x - rx + 3, pied), (x, pied - ry - 8 * k), (x + 0.5 * rx, pied + 0.7 * ry)):
        assert _vise(play, *at) == MOI, at
    # Juste dehors : le sol.
    for at in ((x + rx + 6, pied), (x, pied + ry + 6), (x + rx, pied + ry), (x, pied - 2.4 * rx)):
        assert _vise(play, *at) is None, at
    # Seize pixels autour de sa place, toujours, meme de tres loin.
    for d in (1.09, 1.3, 1.7):
        play.zoom = _zoom(d)
        x, y, _r = _places(play)[0][MOI]
        for a in range(0, 360, 30):
            assert _vise(play, x + 15 * math.cos(math.radians(a)), y + 15 * math.sin(math.radians(a))) == MOI
        if d == 1.7:
            assert _vise(play, x + 17, y) is None, "de loin, un point : pas plus que son rayon"
    # Le style ancien : le rayon du jeton, comme avant.
    monkeypatch.setattr(figures, "STYLE", "ancien")
    play.zoom = _zoom(1.09)
    x, y, _r = _places(play)[0][MOI]
    assert _vise(play, x + 15, y) == MOI and _vise(play, x + 17, y) is None


def test_the_small_one_beside_the_big_one_can_always_be_aimed_at(en_figures, monkeypatch):
    """Un gros village, une petite bande a sa porte, de tous les cotes : le
    corps de la petite est a elle, celui du village a lui."""
    st = _seule()
    play = _jeu(st)
    grosse, petite = st.bands[MOI], st.bands[3]
    petite.tribe_id, petite.population = MOI, 20
    monkeypatch.setattr(render_gens, "_corps", lambda state, band, n, x, y, go: figures.Unite(x, y, (200, 60, 60), "village" if band is grosse else "bande", 300 if band is grosse else 20, mur=1 if band is grosse else 0))
    dist = view_params(play.zoom, W, H, HUD_HEIGHT)[3]
    k = rive.echelle(dist)
    rx, ry = figures.au_sol("village3_1a", k)
    prx, _pry = figures.au_sol("camp0", k)
    X, Y = 700.0, 450.0
    for a in range(0, 360, 20):
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        bx, by = X + rx * 0.95 * c, Y + ry * 0.95 * s
        monkeypatch.setattr(partie_carte, "band_screen_positions", lambda *_a: {MOI: (X, Y, 9), 3: (bx, by, 8)})
        for dx, dy in ((0, 0), (10, 0), (-10, 0), (0, 8), (0, -10)):
            assert _vise(play, bx + dx, by + dy) == 3, (a, dx, dy)
        assert _vise(play, X, Y) == MOI and _vise(play, X - 0.6 * rx * c, Y - 0.6 * ry * s) == MOI
        # Le bout de la petite, loin du village : encore elle.
        assert _vise(play, bx + (prx - 3) * (1 if c >= 0 else -1), by + figures.PIED["bande"] * k) == 3


def test_a_remembered_village_is_hit_where_it_is_drawn(en_figures, monkeypatch):
    st = _seule()
    play = _jeu(st)
    vis = partie_carte.vision_of(st, MOI)
    h = next(h for h in (Hex(st.bands[MOI].position.q + d, st.bands[MOI].position.r) for d in range(5, 30)) if st.world.canonicalize(h) not in vis.visible)
    vis.sites[77] = (h.q, h.r, "village", 3, 2, 0)
    cx, cy, f, d = view_params(play.zoom, W, H, HUD_HEIGHT)
    col, row = points.to_colrow(*memory.point(vis.sites[77]))
    play.globe_yaw, play.globe_pitch = look_at_offset(col, row, st.world.width, st.world.height)
    x, y = layout.point_to_globe_screen(col, row, st.world, *play.cam(), cx, cy, f, d)
    rx, _ry = figures.au_sol(figures.figure_village(80, 2, plan=figures.plan_de(77)), rive.echelle(d))
    vise = lambda mx, my: partie_carte.seen_village_at_pixel(st, mx, my, play.zoom, *play.cam(), W, H)  # noqa: E731
    assert vise(x + rx - 4, y + 5) == 3 and vise(x + rx + 8, y + 5) == 0
    monkeypatch.setattr(figures, "STYLE", "ancien")
    assert vise(x + 13, y) == 3 and vise(x + 15, y) == 0


# --- la rive -------------------------------------------------------------------------------------


def _riviere(st, dcol=0.0):
    """Un fleuve du nord au sud, qui passe a `dcol` cases de notre bande."""
    w, h = st.world.width, st.world.height
    col, row = points.to_colrow(*points.point_of(st.world, st.bands[MOI]))

    def ball(c, r):
        lon, lat = (c + 0.5) * (2 * math.pi / w) - math.pi, math.pi / 2 - r * (math.pi / (h - 1))
        return (math.cos(lat) * math.sin(lon), math.sin(lat), math.cos(lat) * math.cos(lon))

    rows = [row - 4 + i * 0.25 for i in range(33)]
    lits = np.array([(*ball(col + dcol, a), *ball(col + dcol, b), 0.13, 0.13, 0, 0, 3) for a, b in zip(rows, rows[1:])], np.float32)
    rive.preparer(st, st.world, lambda _planet: lits)


def test_a_camp_is_drawn_on_the_bank_and_the_click_follows(en_figures, monkeypatch):
    st = _seule()
    sec = _places(_jeu(_seule()))[0][MOI]
    _riviere(st)
    play = _jeu(st)
    monkeypatch.setattr(rive, "_sec", lambda *_a: True)
    avant = points.point_of(st.world, st.bands[MOI])
    spots, dist = _places(play)
    x, y, _r = spots[MOI]
    case = rive.case_px(st.world, view_params(play.zoom, W, H, HUD_HEIGHT)[2], dist)
    veut = min(rive.PLUS, rive.rayon(False, 60, dist) * rive.COUVRE + 0.13 * case)
    assert abs(math.hypot(x - sec[0], y - sec[1]) - veut) < 4, "juste au bord, pas plus loin"
    assert _vise(play, x, y) == MOI
    assert points.point_of(st.world, st.bands[MOI]) == avant, "le jeu ne bouge pas"
    # Vue de haut : a sa place.
    play.zoom = _zoom(1.4)
    loin = _places(play)[0][MOI]
    assert math.hypot(loin[0] - W / 2, loin[1] - (HUD_HEIGHT + (H - HUD_HEIGHT) / 2)) < 1.0


def test_the_bank_never_makes_a_figure_jump(en_figures, monkeypatch):
    """Un zoom tout du long : d'une image a l'autre, deux pixels au plus."""
    st = _seule()
    _riviere(st, 0.2)
    monkeypatch.setattr(rive, "_sec", lambda *_a: True)
    play = _jeu(st)
    vieux = None
    for d in np.linspace(1.05, 1.4, 240):
        play.zoom = _zoom(float(d))
        x, y, _r = _places(play)[0][MOI]
        if vieux is not None:
            assert math.hypot(x - vieux[0], y - vieux[1]) < 2.0, d
        vieux = (x, y)


def test_a_band_that_leaves_goes_back_to_its_path_smoothly(en_figures, monkeypatch):
    st = _seule()
    _riviere(st)
    heure = [50.0]
    monkeypatch.setattr(rive, "_clock", lambda: heure[0])
    part = lambda arretee: rive.suivre(st, MOI, 10.0, 10.0, arretee)[0]  # noqa: E731
    assert part(True) == 1.0
    vues = []
    for _ in range(30):
        heure[0] += 1 / 60
        vues.append(part(False))
    assert vues[-1] == 0.0 and max(a - b for a, b in zip([1.0] + vues, vues)) < 0.12
    # Elle s'arrete a mi-chemin : elle repart d'ou elle en est.
    part(True)
    for _ in range(8):
        heure[0] += 1 / 60
        a = part(True)
    assert abs(part(False) - a) < 0.35


# --- le pas ----------------------------------------------------------------------------------------


def test_the_step_follows_the_ground_and_stops_with_the_time(en_figures, monkeypatch):
    st = _seule()
    band, r, ou = st.bands[MOI], type("R", (), {})(), [30.0, 20.0]
    monkeypatch.setattr(glisse, "spot", lambda *_a: (tuple(ou), False))
    pas = lambda t: render_gens._pas(r, st, band, 40.0, 1.0, t)  # noqa: E731
    debut = pas(0.0)
    assert [pas(i / 60) for i in range(60)] == [debut] * 60, "arretee, rien ne bouge"
    vues = []
    for i in range(60, 180):
        ou[0] += 0.004  # 9,6 pixels par seconde : moins de deux pas
        vues.append(pas(i / 60))
    assert 2 <= sum(a != b for a, b in zip(vues, vues[1:])) <= 5
    vues = []
    for i in range(180, 240):
        ou[0] += 0.2  # 480 pixels par seconde : le pas ne clignote pas
        vues.append(pas(i / 60))
    assert 4 <= sum(a != b for a, b in zip(vues, vues[1:])) <= render_gens.PAS_PAR_SECONDE + 1


# --- les villages, les images -------------------------------------------------------------------------


def test_every_figure_the_game_can_ask_for_is_there(en_figures):
    noms = {figures.figure_bande(n, cap, chef, simple, p) for n in (10, 40, 70) for cap in (None, *range(8)) for chef in (0, 1) for simple in (0, 1) for p in range(4)}
    noms |= {figures.figure_troupe(cap, b, p) for cap in (None, *range(8)) for b in (0, 1) for p in range(4)}
    noms |= {figures.figure_village(n, mur, v, simple, plan) for n in (20, 100, 200, 400) for mur in range(4) for v in (0, 1) for simple in (0, 1) for plan in range(4)}
    noms |= {"campement", "cache"}
    fiches = json.loads((figures._dossier() / "index.json").read_text(encoding="utf-8"))
    assert noms == set(fiches), "toutes, et aucune de trop"
    for nom in fiches:
        assert (figures._dossier() / f"{nom}.png").exists(), nom
        assert ("sol" in fiches[nom]) == nom.startswith("vill"), nom
    # En memoire (huit octets par pixel : la base ; la lumiere des etoffes et la neige).
    assert sum(f["taille"][0] * f["taille"][1] * 8 for f in fiches.values()) < 85e6


def test_a_village_keeps_its_plan_and_neighbours_differ():
    assert [figures.plan_de(i) for i in range(1, 60)] == [figures.plan_de(i) for i in range(1, 60)]
    compte = [sum(figures.plan_de(i) == p for i in range(1, 201)) for p in range(4)]
    assert min(compte) > 25, compte
    # Il grandit : le meme plan.
    assert {figures.figure_village(n, 1, plan=figures.plan_de(12))[-1] for n in (20, 100, 200, 400)} == {figures.PLANS[figures.plan_de(12)]}


def test_a_crowd_that_appears_at_once_is_spread_over_a_few_images(en_figures):
    pygame.display.set_mode((W, H))
    figures.oublier()
    figures.nouvelle_image()
    noms = [f"marche{t}_{c}a" for t in range(3) for c in range(8)]
    pretes = [figures.sprite(n, (200, 60, 60), 1.0) is not None for n in noms]
    assert sum(pretes) == figures.PREMIERES
    images = 1
    while not all(figures.sprite(n, (200, 60, 60), 1.0) for n in noms):
        figures.nouvelle_image()
        images += 1
    assert images <= math.ceil(len(noms) / figures.NEUVES) + 1
    # Une autre taille, un autre instant du pas : la voisine, sans trou.
    figures.nouvelle_image()
    assert all(figures.sprite(n[:-1] + "c", (200, 60, 60), 1.0) for n in noms)


def test_snow_falls_on_roofs_not_on_people(en_figures):
    def ecart(nom):
        figures.nouvelle_image()
        ete = figures.sprite(nom, (200, 60, 60), 1.0)[0]
        figures.nouvelle_image()
        blanc = figures.sprite(nom, (200, 60, 60), 1.0, 0.0, figures.NEIGES)[0]
        a, b = (pygame.surfarray.array3d(s).astype(int) for s in (ete, blanc))
        plein = pygame.surfarray.array_alpha(ete) > 200
        return (b - a)[plein].mean()

    assert ecart("village1_0a") > 25 and ecart("camp1") > 10
    assert abs(ecart("marche1_0a")) < 4, "les gens la secouent"
    # Elle arrive sur toute une foule : aucune figure ne redevient un point.
    noms = [f"village{t}_{m}{p}" for t in range(2) for m in range(3) for p in figures.PLANS]
    noms = [n for n in noms if n in figures.fiches()]
    for n in noms:
        figures.nouvelle_image()
        figures.sprite(n, (200, 60, 60), 1.0)
    figures.nouvelle_image()
    assert all(figures.sprite(n, (200, 60, 60), 1.0, 0.0, 2) for n in noms)


def test_roofs_whiten_with_the_ground_step_by_step(monkeypatch):
    class Pl:
        height, width = 200, 10
        lignes = [[0] * 10 for _ in range(200)]

        def shown_seasons(self):
            return self.lignes, 0

    pl = Pl()
    pl.__dict__["_chaleur"] = np.full((200, 10), 60, np.uint8)
    monkeypatch.setattr(render_gens.reel, "on", lambda: True)
    r = type("R", (), {"_planet_for": lambda self, w: pl})()
    st = type("S", (), {"world": None})()
    vus = []
    for front in range(60, 140):
        pl.lignes[front] = [render_gens.HIVER] * 10
        for q in range(front):
            pl.lignes[q] = pl.lignes[front]
        vus.append(render_gens.neige_a(r, st, 3, 100))
    assert vus[0] == 0 and vus[-1] == figures.NEIGES
    assert all(0 <= b - a <= 1 for a, b in zip(vus, vus[1:])), vus
    # Avec la carte graphique : la part que le sol montre a cette image.
    sol = np.zeros((200, 4), np.float32)
    sol[:, render_gens.HIVER] = 0.5
    r._gpu = type("G", (), {"realistic": type("Q", (), {"year": sol})()})()
    assert render_gens.neige_a(r, st, 3, 100) == figures.NEIGES // 2
    pl.__dict__["_chaleur"][:] = 200
    assert render_gens.neige_a(r, st, 3, 100) == 0, "les pays chauds"


# --- les noms et les nombres ----------------------------------------------------------------------------


def test_names_leave_as_we_climb_bands_first_and_never_flicker():
    assert figures.noms_a("bande", 1.09, False) and figures.noms_a("village", 1.09, False)
    assert not figures.noms_a("bande", 1.18, True) and figures.noms_a("village", 1.18, True)
    assert not figures.noms_a("village", 1.35, True)
    for genre, (pres, loin) in figures.NOMS.items():
        milieu = (pres + loin) / 2
        assert figures.noms_a(genre, milieu, True) and not figures.noms_a(genre, milieu, False)


def test_only_ours_and_villages_are_named(en_figures):
    st = _state()
    play = _jeu(st)
    ville = next(b for b in st.bands.values() if b.tribe_id != MOI and b.village)
    nous = st.bands[MOI]
    titre = lambda b: render_gens._unite(play.renderer, st, b, b.population, 0, 0, None, set(), set(), None).titre  # noqa: E731
    assert titre(nous) == nous.leader.name
    assert titre(ville) == places.name(st.sites[ville.village])
    ville.village = 0
    assert titre(ville) == "", "la bande d'un autre : le nombre, le nom au survol"
    nous.kind = "armee"
    assert titre(nous) == "", "une troupe : le nombre seul"


def _tableau(boites):
    r = type("R", (), {})()
    r.pawn_boxes, r.tag_rects, r.map_labels = dict(enumerate(boites)), {}, []
    r.label_board = list(boites)
    r.label_spot = lambda spots, w, h, skip=None, avoid=(), what="": Renderer.label_spot(r, spots, w, h, skip, avoid, what)
    return r


def test_a_plate_keeps_its_side_until_it_is_really_covered(en_figures, monkeypatch):
    heure = [10_000]
    monkeypatch.setattr(pygame.time, "get_ticks", lambda: heure[0])
    pygame.display.set_mode((W, H))
    u = figures.Unite(500, 400, (200, 60, 60), gens=60, titre="Arare")
    dist = 1.09
    boite = figures.emprise(u, dist, 9)

    def cote(genee):
        r = _tableau([boite] + genee)
        r.__dict__.update(memoire)
        render_gens.nombres(r, [(u, 0, 9, None, boite, "")], dist)
        memoire.update({k: v for k, v in r.__dict__.items() if k in ("_cotes_nombres", "_noms_ouverts")})
        return r._cotes_nombres[0][0], r.tag_rects[0]

    memoire: dict = {}
    ici, rect = cote([])
    assert ici == "bas"
    # Un coin touche : elle reste.
    coin = (rect[0] + rect[2] - 10, rect[1] - 10, 40, 16)
    assert cote([coin])[0] == "bas"
    # Vraiment couverte : elle change, une fois ; et pas deux fois de suite.
    heure[0] += 5000
    la = cote([rect])[0]
    assert la != "bas"
    heure[0] += 200
    couvre = [q for q in [cote([rect])[1]]]
    moitie = (couvre[0][0], couvre[0][1], couvre[0][2] // 2, couvre[0][3])
    assert cote([rect, moitie])[0] == la, "pas deux fois en une seconde"


def test_a_country_name_never_sits_on_people_or_plates(en_figures):
    rng = np.random.default_rng(4)
    for _ in range(200):
        boites = [(int(rng.integers(300, 700)), int(rng.integers(200, 500)), int(rng.integers(30, 120)), int(rng.integers(20, 80))) for _ in range(int(rng.integers(1, 40)))]
        r = _tableau(boites)
        at = render_gens.place_du_pays(r, 5, 500, 340, 60, 18)
        if at is not None:
            assert not any(at[0] < x + w and x < at[0] + 60 and at[1] < y + h and y < at[1] + 18 for x, y, w, h in boites)
            assert render_gens.place_du_pays(r, 5, 500, 340, 60, 18) == at, "elle garde sa place"


def test_a_march_shows_walkers_and_a_halt_shows_a_camp(en_figures):
    st = _seule()
    band = st.bands[MOI]
    assert render_gens._corps(st, band, 60, 0, 0, None).nom() == "camp2"
    band.order = Order(OrderKind.GOTO, target_hex=Hex(band.position.q + 4, band.position.r))
    assert layout.shown_heading(st, band) is not None
    assert render_gens._corps(st, band, 60, 0, 0, (1.0, 0.0)).nom().startswith("marche2_0")


# --- ce que le testeur a trouve (2026-12-22) ---------------------------------------------------
def test_un_clic_sur_le_nom_vise_la_bande(en_figures):
    """Le nom et le nombre sont la bande : un clic dessus la choisit, il
    n'envoie plus la bande choisie marcher dessous."""
    st = _seule()
    play = _jeu(st)
    for _ in range(3):
        play._frame(1 / 60)
    x, y, w, h = play.renderer.tag_rects[MOI]
    for at in ((x + 3, y + h // 2), (x + w - 3, y + h // 2)):
        hit = partie_carte.band_at_pixel(st, *at, play.zoom, *play.cam(), W, H, play.plaques())
        assert hit is not None and hit.id == MOI
    hit = partie_carte.band_at_pixel(st, x + w + 60, y + h + 60, play.zoom, *play.cam(), W, H, play.plaques())
    assert hit is None


@pytest.mark.parametrize("village", (False, True))
def test_un_seul_dessin_a_la_fois(en_figures, monkeypatch, village):
    """Au repos, a tout recul : une figure ou un point, jamais deux tailles
    l'une sur l'autre ; le fondu dure moins d'un quart de seconde."""
    t = [1000]
    monkeypatch.setattr(figures, "_NIVEAUX", {})
    monkeypatch.setattr(pygame.time, "get_ticks", lambda: t[0])
    for i in range(60):
        dist = 1.04 + i * 0.012
        figures.niveaux(dist, village)
        t[0] += 250
        opacites = [a for _k, a in figures.niveaux(dist, village)]
        assert sorted(opacites) == [0, 0, 255], (dist, opacites)
        assert not village or opacites[1] == 0


def test_une_troupe_reste_de_son_cote_au_zoom():
    """A l'est du village de pres, a l'est de loin ; le village ne bouge pas,
    et rien ne le cache."""
    for vers in ((1.0, 0.0), (0.0, -1.0), (-0.7, 0.7), (-1.0, -0.2)):
        for case in (48.0, 30.0, 16.0, 6.0, 2.0):
            vrai = {1: (500.0, 400.0), 2: (500.0 + vers[0] * case, 400.0 + vers[1] * case)}
            spots = {k: (*v, 9) for k, v in vrai.items()}
            out = rive.ecarter(vrai, spots, {1: 1.0, 2: 1.0}, {1: -40.0, 2: 24.0})
            assert out[1][:2] == (500.0, 400.0)
            dx, dy = out[2][0] - 500.0, out[2][1] - 400.0
            assert math.cos(math.atan2(dy, dx) - math.atan2(vers[1], vers[0])) > 0.99
            assert math.hypot(dx, dy / rive.PLAT) > 0.80 * 64


def test_deux_bandes_au_meme_point_se_voient_toutes():
    vrai = {k: (300.0, 300.0) for k in (5, 8)}
    out = rive.ecarter(vrai, {k: (300.0, 300.0, 9) for k in vrai}, {5: 1.0, 8: 1.0}, {5: 24.0, 8: 24.0})
    assert math.hypot(out[5][0] - out[8][0], out[5][1] - out[8][1]) > 30
    # Une bande qui marche n'est pas ecartee.
    assert rive.ecarter(vrai, {k: (300.0, 300.0, 9) for k in vrai}, {5: 1.0, 8: 0.0}, {5: 24.0, 8: 24.0})[8] == (300.0, 300.0, 9)
