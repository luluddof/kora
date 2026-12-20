"""L'IMAGE QUI SUIT LA MAIN (2026-12-02 ; sa demande : « l'image qui bouge est
TROP floue »). Pendant un geste, la carte montre la derniere image nette
reprojetee sur la vue du moment (globe_draw.reproject_plan) : presque l'image
nette elle-meme ; seul le neuf (un bord qui entre a l'ecran) prend l'image
rapide, et rien ne reste vide. La premiere image d'un monde est nette d'un
coup ; au lacher, l'image nette (la meme au pixel) remplace celle du geste
d'un fondu. Les tuiles se cuisent par tranches (les memes nombres) ; le sol
sous la souris se lit sans cuire de tuile.

Et ce que le testeur a vu le meme jour : la fiche de survol passe par-dessus
la fiche de la bande et se retient pendant un geste ; la fiche de la bande ne
coupe aucun texte ; deux jetons voisins (et leurs nombres) ne se chevauchent
pas."""

import os
import time

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import numpy as np
import pygame
import pytest

from src.kora import app, partie, partie_carte, render, render_fiche, sim, theme
from src.kora.globe import view_params
from src.kora.globe_draw import TILE_GRAINS, TILE_SUB, Planet, finish, reproject_plan
from src.kora.layout import HUD_HEIGHT, TOKEN_GAP, TOKEN_LABEL_H, TOKEN_LABEL_W, spread_tokens
from src.kora.mapgen import generate_world
from src.kora.partie_carte import first_player_band
from src.kora.render import FADE_FRAMES, Renderer

W, H = 800, 500


@pytest.fixture(scope="module")
def varied():
    """Une petite partie sur un vrai monde (des cotes, des rivieres : une
    image qui a des bords) et la vue de pres du joueur."""
    st = sim.new_game(generate_world(seed=5, width=192, height=96), setup={"seed": 3})
    pygame.init()
    pygame.display.set_mode((W, H))
    _s, _sel, _cx, _cy, zoom, yaw, pitch = app._start_view(st, first_player_band(st), W, H)
    return st, (yaw, pitch, zoom)


def _pixels(surf):
    return pygame.surfarray.array3d(surf).astype(np.int16)


def _sharp(st, view):
    """L'image nette d'une vue (un dessinateur neuf : la premiere image d'un
    monde est nette d'un coup)."""
    r = Renderer(pygame.display.set_mode((W, H)))
    r._draw_sphere(st, *view)
    assert r._shown == "fine" and r._job is None
    return r


def _gesture(st, view, steps, d_yaw, d_zoom=1.0):
    """La main glisse (ou la molette zoome) depuis `view`, a petits pas ; le
    dessinateur et la vue d'arrivee."""
    yaw, pitch, zoom = view
    r = _sharp(st, view)
    r.camera_busy = True
    for _ in range(steps):
        yaw += d_yaw
        zoom *= d_zoom
        r._draw_sphere(st, yaw, pitch, zoom)
        assert r._shown == "quick" and r._repro, "l'image du geste est la reprojetee"
    return r, (yaw, pitch, zoom)


def test_a_view_reprojected_onto_itself_moves_nothing():
    clip = pygame.Rect(0, HUD_HEIGHT, W, H - HUD_HEIGHT)
    cx, cy, f, d = view_params(3.0, W, H, HUD_HEIGHT)
    view = (0.4, -0.2, 0.0, cx, cy, f, d)
    plan = reproject_plan(view, view, clip, clip)
    assert plan["blits"], "des blocs"
    for x, y, u, v, _w, _h in plan["blits"]:
        assert np.array_equal(x, u) and np.array_equal(y, v)
    for x, y, u, v in plan["gather"]:
        assert np.array_equal(np.broadcast_to(x, u.shape), u) and np.array_equal(np.broadcast_to(y, v.shape), v)
    assert plan["holes"] is None and plan["scale"] is None and plan["light"] is None


@pytest.mark.parametrize("zoom_share", [1.0, 0.35, 0.0])
def test_the_gesture_image_is_almost_the_sharp_image(varied, zoom_share):
    """De pres, a mi-distance, de loin : l'image du geste et l'image nette de
    la meme vue ne different qu'au bord neuf (l'image rapide) et d'un pixel
    sur quelques bords. (Avant : l'image rapide partout, 2 % des pixels
    eloignes de plus de 24.)"""
    st, (yaw, pitch, zoom) = varied
    zoom = max(0.3, zoom * zoom_share)
    r, view = _gesture(st, (yaw, pitch, zoom), 8, 0.004 / max(1.0, zoom))
    d = np.abs(_pixels(r._layer) - _pixels(_sharp(st, view)._layer)).max(axis=2)
    assert d.mean() < 2.0, d.mean()
    assert (d > 24).mean() < 0.02, (d > 24).mean()


def test_a_zoom_gesture_is_the_sharp_image_rescaled(varied):
    st, (yaw, pitch, zoom) = varied
    r, view = _gesture(st, (yaw, pitch, zoom * 0.5), 6, 0.0, 1.04)
    d = np.abs(_pixels(r._layer) - _pixels(_sharp(st, view)._layer)).max(axis=2)
    assert d.mean() < 3.0, d.mean()
    assert (d > 24).mean() < 0.03, (d > 24).mean()


def test_nothing_of_the_planet_stays_empty_during_a_long_gesture(varied, monkeypatch):
    """Un grand geste (une bonne part de la planete est neuve) : chaque pixel
    de la planete vient de l'image nette ou de l'image rapide de ses trous."""
    st, (yaw, pitch, zoom) = varied
    zoom = max(0.3, zoom * 0.35)
    r = _sharp(st, (yaw, pitch, zoom))
    magenta = (255, 0, 255)
    monkeypatch.setattr(r, "_paint_background", lambda layer, *a: layer.fill(magenta))
    r.camera_busy = True
    r._draw_sphere(st, yaw + 0.5, pitch + 0.2, zoom)
    assert r._repro
    cx, cy, f, d = view_params(zoom, W, H, HUD_HEIGHT)
    rim = f / np.sqrt(d * d - 1.0)
    px = _pixels(r._layer)
    X, Y = np.meshgrid(np.arange(W), np.arange(H), indexing="ij")
    disc = ((X - cx) ** 2 + (Y - cy) ** 2 < (rim - 3.0) ** 2) & (Y >= HUD_HEIGHT)
    empty = disc & (px[..., 0] == 255) & (px[..., 1] == 0) & (px[..., 2] == 255)
    assert not empty.any(), int(empty.sum())


def test_the_first_image_of_a_world_is_sharp_at_once(varied):
    """Le chargement, l'ecran titre : nette des la premiere image (jamais des
    paves, puis une coupure nette / floue qui descend)."""
    st, view = varied
    r = Renderer(pygame.display.set_mode((W, H)))
    r.camera_busy = True
    r._draw_sphere(st, *view)
    assert r._shown == "fine" and r._job is None and r._fade is None
    first = pygame.image.tobytes(r._layer, "RGB")
    r.camera_busy = False
    for _ in range(3):
        r._draw_sphere(st, *view)
    assert pygame.image.tobytes(r._layer, "RGB") == first, "l'image ne change plus"


def test_a_new_world_after_a_resting_title_globe_is_sharp_at_once(varied):
    """Le globe du titre au repos (net), puis « Continuer » : la premiere
    image de la partie est nette d'un coup, pas l'image rapide (le testeur :
    des paves, puis une coupure nette / floue qui descend)."""
    st, view = varied
    title = sim.new_game(generate_world(seed=8, width=96, height=48), setup={"seed": 1})
    r = Renderer(pygame.display.set_mode((W, H)))
    r.map_mode = "relief"
    for _ in range(3):
        r._draw_sphere(title, 0.3, 0.35, 0.5)
    assert r._shown == "fine"
    r.map_mode = "zones"
    r._draw_sphere(st, *view)
    assert r._shown == "fine" and r._job is None
    assert pygame.image.tobytes(r._layer, "RGB") == pygame.image.tobytes(_sharp(st, view)._layer, "RGB")


def test_on_release_the_sharp_image_fades_in_and_is_the_sharp_image(varied):
    st, view = varied
    r, end = _gesture(st, view, 6, 0.003)
    r.camera_busy = False
    frames = 0
    while not (r._shown == "fine" and r._job is None):
        r._draw_sphere(st, *end)
        frames += 1
        assert frames < 3000
    assert r._fade is not None, "l'image du geste s'efface (pas de saut)"
    alphas = []
    while r._fade is not None:
        alphas.append(r._fade[1])
        r._draw_sphere(st, *end)
    assert len(alphas) == FADE_FRAMES - 1 and alphas == sorted(alphas, reverse=True)
    sharp = _sharp(st, end)
    assert pygame.image.tobytes(r._layer, "RGB") == pygame.image.tobytes(sharp._layer, "RGB"), "l'image nette est la même au pixel"
    assert pygame.image.tobytes(r.screen, "RGB") == pygame.image.tobytes(r._layer, "RGB"), "le fondu fini, l'écran est l'image nette"


def test_a_tile_baked_in_slices_is_the_whole_tile(varied):
    st, _view = varied
    planet = Planet(st.world)
    for level in TILE_GRAINS[:3]:
        for tx, ty in ((0, 0), (3, 2)):
            xf, yf = planet._tile_points(level, tx, ty)
            whole = planet._bake_codes(xf, yf)[0].reshape(TILE_SUB, TILE_SUB)
            steps = planet._tile_steps(level, tx, ty)
            pieces = 0
            for _ in steps:
                pieces += 1
            assert pieces > 1, "par tranches"
            assert np.array_equal(planet._tiles[(level, tx, ty)], whole)


def test_a_zone_tile_baked_in_slices_is_the_whole_tile(varied):
    st, _view = varied
    world = st.world
    other = next(t for t in sorted(st.tribes) if t != st.viewer)
    world._influence = {(c, r): {other: 0.8} for c in range(0, 30) for r in range(10, 40)}
    world._influence_gen = getattr(world, "_influence_gen", 0) + 1
    whole_planet, sliced = Planet(world), Planet(world)
    for p in (whole_planet, sliced):
        p.zones_on = True
        p.sync_zones(st)
    for level in TILE_GRAINS[:2]:
        own, alpha = whole_planet._zone_tile(level, 0, 0)
        assert sum(1 for _ in sliced._zone_tile_steps(level, 0, 0)) > 1
        own2, alpha2 = sliced._zone_tile(level, 0, 0)
        assert np.array_equal(own, own2) and np.array_equal(alpha, alpha2)


def test_the_zones_of_one_view_in_pieces_of_two_sizes_are_the_same(varied, monkeypatch):
    """La meme vue se fait en morceaux de tailles differentes (l'image nette
    en gros, la reference du geste en petits) sur la meme planete : ce qui
    est garde d'une taille ne sert pas a l'autre (une ancienne cle les
    confondait et la partie s'arretait sur une erreur)."""
    st, (yaw, pitch, zoom) = varied
    world = st.world
    other = next(t for t in sorted(st.tribes) if t != st.viewer)
    monkeypatch.setattr(world, "_influence", {(c, r): {other: 0.8} for c in range(world.width) for r in range(world.height)}, raising=False)
    monkeypatch.setattr(world, "_influence_gen", getattr(world, "_influence_gen", 0) + 1, raising=False)
    planet = Planet(world)
    planet.zones_on = True
    planet.sync_zones(st)
    cx, cy, f, d = view_params(zoom, W, H, HUD_HEIGHT)
    clip = pygame.Rect(0, HUD_HEIGHT, W, H - HUD_HEIGHT)
    images = []
    for chunk in (render.REFINE_CHUNK, render.REF_CHUNK, None, render.REF_CHUNK):
        surf, _at = finish(planet.zone_steps(st, yaw, pitch, 0.0, cx, cy, f, d, clip, render.OVERLAY_SAMPLES, chunk))
        images.append(pygame.surfarray.array_alpha(surf).copy())
    assert images[0].any(), "des zones dans la vue"
    for other_image in images[1:]:
        assert np.array_equal(images[0], other_image)


def test_the_ground_under_the_mouse_bakes_no_tile(varied):
    st, _view = varied
    planet = Planet(st.world)
    rng = np.random.default_rng(4)
    for lon, lat in zip(rng.uniform(-3.1, 3.1, 40), rng.uniform(-1.4, 1.4, 40)):
        alone = planet.terrain_at(float(lon), float(lat))
        assert not planet._tiles, "pas de tuile cuite pour un survol"
        tid, ntx, _ly, _lx = planet._tile_of(
            np.array([(lon + np.pi) * (planet.width / (2 * np.pi)) - 0.5], dtype=np.float32),
            np.array([(np.pi / 2 - lat) * ((planet.height - 1) / np.pi)], dtype=np.float32),
            16,
        )
        t = int(tid[0])
        planet._tile(16, t % ntx, t // ntx)
        assert planet.terrain_at(float(lon), float(lat)) == alone, "le même sol que la tuile"
        planet._tiles.clear()


# --- ce que le testeur a vu (2026-12-02) ------------------------------------


W2, H2 = 1280, 720


def _real_play():
    pygame.init()
    renderer = Renderer(pygame.display.set_mode((W2, H2)))
    st = sim.new_game(generate_world(seed=5, width=192, height=96), setup={"seed": 3})
    st.clock.paused = True
    boot = app._start_view(st, partie_carte.first_player_band(st), W2, H2)
    play = partie.Play(renderer, None, boot)
    play._frame(1 / 60)
    return st, play


def test_the_hover_card_waits_while_the_hand_holds_the_map(monkeypatch):
    pygame.init()
    r = Renderer(pygame.display.set_mode((W2, H2)))
    # L'horloge de l'interface (Play.now, posee sur le Renderer).
    r.ui_now = 100.0
    mouse = [(600, 400)]
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: mouse[0])
    info = {"hex": (3, 4), "terrain_fr": "Plaine", "food": 2.0, "visible": True}
    r.draw_inspect(info, None)
    assert r._hover_card is None, "la souris vient d'arriver"
    r.ui_now += render.HOVER_REST + 0.01
    r.draw_inspect(info, None)
    assert r._hover_card is not None, "au repos : la fiche"
    # La main glisse la carte : plus de fiche qui suit la souris.
    r.camera_busy = True
    for k in range(5):
        mouse[0] = (600 + 10 * k, 400)
        r.ui_now += 1 / 60
        r.draw_inspect(info, None)
        assert r._hover_card is None
    # Lachee : la fiche attend que la souris se repose un instant.
    r.camera_busy = False
    r.ui_now += 1 / 60
    r.draw_inspect(info, None)
    assert r._hover_card is None
    r.ui_now += render.HOVER_REST + 0.01
    r.draw_inspect(info, None)
    assert r._hover_card is not None


def test_the_hover_card_is_drawn_over_the_band_card(monkeypatch):
    st, play = _real_play()
    r = play.renderer
    box = r.band_hits["box"]
    # La souris juste au-dessus de la fiche : la fiche de survol descend
    # sur elle.
    at = (box[0] + 120, box[1] - 30)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: at)
    order = []
    for name in ("draw_band_card", "draw_hover"):
        real = getattr(Renderer, name)
        monkeypatch.setattr(Renderer, name, lambda self, *a, _real=real, _name=name, **k: order.append(_name) or _real(self, *a, **k))
    real_card = Renderer._short_card
    monkeypatch.setattr(Renderer, "_short_card", lambda self, info, at=None: (order.append("survol") if at else None) or real_card(self, info, at))
    for _ in range(int(render.HOVER_REST * 60) + 30):
        order.clear()
        play.now += 1 / 60
        play._frame(1 / 60)
    assert "survol" in order, "la fiche de survol se montre"
    assert order.index("draw_band_card") < order.index("survol"), order


def test_no_text_of_the_band_card_is_cut(monkeypatch):
    """« (1/8 band… », « Bougez, scindez, ou n… » (le testeur) : le lieu passe
    sous le titre, une ligne longue va a la ligne, l'aide longue d'un bouton
    s'ecrit entiere dans une bulle."""
    st, play = _real_play()
    r = play.renderer
    band = st.bands[play.selected]
    real_lines = render.band_lines
    famine = sim.HUNGER_TEXT["famine"]

    def long_lines(info):
        out = list(real_lines(info))
        out[0] = out[0] + " (12/8 bandes)"
        out[2] = "Jungle profonde · Été · hiver ici : 6 sem./an · marche difficile"
        return out + [famine]

    monkeypatch.setattr(render, "band_lines", long_lines)
    cut = []
    real_fit = theme.fit

    def spy(f, text, width):
        out = real_fit(f, text, width)
        if out != text:
            cut.append(text)
        return out

    monkeypatch.setattr(theme, "fit", spy)
    r.draw_band_card(st, band.id)
    assert not cut, cut
    # L'aide de chaque bouton au survol, meme tres longue.
    long_hint = "Ses murs sont trop forts ? Postez la troupe dans ses champs (à 3 lieues) et ravagez-les : la récolte brûle, votre avantage monte"
    monkeypatch.setattr(render_fiche.orders, "band_actions", lambda state, bid: {key: long_hint for key in r.band_hits["buttons"]})
    for key, rect in list(r.band_hits["buttons"].items()):
        monkeypatch.setattr(pygame.mouse, "get_pos", lambda rect=rect: (rect[0] + 5, rect[1] + 5))
        r.draw_band_card(st, band.id)
        assert not cut, (key, cut)


def test_neighbour_tokens_and_their_numbers_never_overlap():
    spots = {1: (400.0, 300.0, 9.0), 2: (404.0, 303.0, 9.0), 3: (398.0, 306.0, 7.0), 9: (700.0, 300.0, 9.0)}
    out = spread_tokens(spots)
    assert out[9] == spots[9], "un jeton seul ne bouge pas"
    assert all(out[k][0] == spots[k][0] for k in spots), "seulement en hauteur"
    keys = [1, 2, 3]
    for i, a in enumerate(keys):
        for b in keys[i + 1:]:
            ax, ay, ar = out[a]
            bx, by, br = out[b]
            # Un vide qui se voit entre deux disques (2026-12-10, tour 7).
            apart = abs(by - ay) >= max(ar + br + TOKEN_GAP, TOKEN_LABEL_H) - 0.5 or abs(bx - ax) >= ar + br + TOKEN_LABEL_W
            assert apart, (a, b, out)
    # Sans les nombres (de loin), seuls les disques s'ecartent.
    far = spread_tokens({1: (400.0, 300.0, 5.0), 2: (420.0, 300.0, 5.0)}, labels=False)
    assert far[1] == (400.0, 300.0, 5.0) and far[2] == (420.0, 300.0, 5.0)


def test_the_quick_soils_bake_within_their_budget(varied):
    """Un nouveau zoom ne cuit pas des dizaines de tuiles d'un coup dans
    l'image rapide : les points sans tuile prennent un autre grain ou la case
    dessous, et les tuiles manquantes se cuisent peu a peu."""
    st, (yaw, pitch, zoom) = varied
    planet = Planet(st.world)
    rng = np.random.default_rng(2)
    n = 30_000
    xf = rng.uniform(0, planet.width - 1, n).astype(np.float32)
    yf = rng.uniform(0, planet.height - 1, n).astype(np.float32)
    nr = np.clip(np.rint(yf).astype(np.int32), 0, planet.height - 1)
    nc = np.rint(xf).astype(np.int32) % planet.width
    level = TILE_GRAINS[0]
    t = time.perf_counter()
    code = planet._quick_codes(xf, yf, level, nr, nc)
    assert time.perf_counter() - t < 0.25
    assert code.shape == (n,)
    exact = finish(planet._codes_steps(xf, yf, level))
    again = planet._quick_codes(xf, yf, level, nr, nc)
    assert np.array_equal(again, exact), "toutes les tuiles cuites : les sols exacts"
