"""LA PLANETE PAR LA CARTE GRAPHIQUE (2026-12-03 ; sa demande : « tu comprends
ce qu'est un jeu fluide ? » puis « le flou du visuel, pas ouf non plus »).
globe_gpu dessine chaque pixel a chaque image : l'image est NETTE tout le temps
(plus d'image rapide floue pendant un geste), les memes sols que le processeur,
le brouillard net, en quelques millisecondes. Sans carte graphique (le serveur
de tests de GitHub), ces tests se sautent : le processeur prend le relais
(test_image_du_geste, test_vitesse_dessin le testent)."""

import os
import time

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import numpy as np
import pygame
import pytest

from src.kora import app, globe_gpu, sim
from src.kora.globe import look_center
from src.kora.layout import HUD_HEIGHT
from src.kora.mapgen import generate_world
from src.kora.partie_carte import first_player_band
from src.kora.render import Renderer

W, H = 800, 500


@pytest.fixture(scope="module")
def gpu():
    try:
        import moderngl

        ctx = moderngl.create_standalone_context(require=330)
    except Exception as exc:
        pytest.skip(f"pas de carte graphique utilisable ({exc})")
    return globe_gpu.GpuGlobe(ctx)


@pytest.fixture(scope="module")
def varied():
    st = sim.new_game(generate_world(seed=5, width=192, height=96), setup={"seed": 3})
    pygame.init()
    pygame.display.set_mode((W, H))
    _s, _sel, _cx, _cy, zoom, yaw, pitch = app._start_view(st, first_player_band(st), W, H)
    return st, (yaw, pitch, zoom)


def _renderer(gpu_or_none):
    r = Renderer(pygame.display.set_mode((W, H)))
    r._gpu = gpu_or_none if gpu_or_none is not None else False
    r.refine_budget = None
    return r


def _image(r, st, view):
    for _ in range(2):
        r._draw_sphere(st, *view)
    return pygame.surfarray.array3d(r._layer).astype(np.int16)


def test_memes_sols_que_le_processeur(gpu, varied):
    """Sans brouillard ni zones, la carte graphique dessine les memes sols que
    l'image nette du processeur : moins de 1,5 % des pixels different (des
    bords de forme : le processeur lit des tuiles cuites, elle chaque pixel)."""
    st, view = varied
    gpu_r, cpu_r = _renderer(gpu), _renderer(None)
    for r in (gpu_r, cpu_r):
        r.map_mode = "relief"
        planet = r._planet_for(st.world)
        planet.sync_fog = lambda state, p=planet: p.fog_gen
        planet.fog[:] = 2
        planet.fog_gen += 1
    for zoom in (view[2], view[2] * 0.4, 0.7):
        v = (view[0], view[1], zoom)
        a, b = _image(gpu_r, st, v), _image(cpu_r, st, v)
        diff = np.abs(a - b).max(axis=2)[:, HUD_HEIGHT:]
        assert (diff > 24).mean() < 0.015, f"zoom {zoom:.2f} : {100 * (diff > 24).mean():.2f} % des pixels different"


def test_brouillard_net(gpu, varied):
    """LE BROUILLARD NET : entre ce qu'on voit et le jamais-vu, la carte passe
    du clair au noir sur deux pixels au plus (le processeur l'etalait sur une
    case et demie, floue)."""
    st, view = varied
    r = _renderer(gpu)
    r.map_mode = "relief"
    # Un carre de cases vues au milieu de l'ecran, le reste jamais vu.
    planet = r._planet_for(st.world)
    col, row = look_center(st.world, view[0], view[1])
    planet.sync_fog = lambda state, p=planet: p.fog_gen
    planet.fog[:] = 0
    planet.fog[int(row) - 1:int(row) + 2, int(col) - 2:int(col) + 3] = 2
    planet.fog_gen += 1
    img = _image(r, st, (view[0], view[1], view[2] * 0.6))
    lum = img.sum(axis=2)[:, HUD_HEIGHT:]
    # Le long de chaque rangee, la largeur des pentes entre noir (< 30) et
    # clair (> 120) : comptees en pixels.
    widths = []
    for row in lum.T[::7]:
        dark = row < 30
        bright = row > 120
        x = 0
        while x < len(row) - 1:
            if bright[x]:
                k = x + 1
                while k < len(row) and not bright[k] and not dark[k]:
                    k += 1
                if k < len(row) and dark[k] and k - x - 1 >= 0:
                    widths.append(k - x - 1)
                x = k
            else:
                x += 1
    assert widths, "aucun bord de brouillard à l'écran"
    assert np.percentile(widths, 90) <= 2, f"bords du brouillard trop larges : {sorted(widths)[-10:]}"


def test_chaque_image_du_geste_est_nette(gpu, varied):
    """Pendant un glisser, chaque image est l'image nette de sa vue (pas
    d'image rapide, pas de fondu) ; au repos, rien n'est redessine."""
    st, view = varied
    r = _renderer(gpu)
    r.camera_busy = True
    yaw, pitch, zoom = view
    for k in range(6):
        v = (yaw + 0.01 * k, pitch, zoom * (1.0 + 0.05 * k))
        moving = _image(r, st, v)
        sharp = _image(_renderer(gpu), st, v)
        assert r._shown == "fine" and r._fade is None and r._job is None
        assert np.array_equal(moving, sharp), f"l'image du geste {k} n'est pas l'image nette de sa vue"
    r.camera_busy = False
    calls = []
    real = gpu.draw
    gpu.draw = lambda *a, **k: (calls.append(1), real(*a, **k))
    try:
        for _ in range(5):
            r._draw_sphere(st, *v)
    finally:
        gpu.draw = real
    assert not calls, "la camera au repos redessine la planete"


def test_assez_rapide_pour_60_images(gpu, varied):
    """Une image qui bouge (dessin, relecture, rivieres) tient dans une image
    a 60 par seconde avec de la marge : moins de 10 ms (mediane) ici."""
    st, view = varied
    r = _renderer(gpu)
    yaw, pitch, zoom = view
    _image(r, st, view)
    times = []
    for k in range(40):
        t0 = time.perf_counter()
        r._draw_sphere(st, yaw + 0.002 * k, pitch, zoom)
        times.append(time.perf_counter() - t0)
    assert float(np.median(times)) < 0.010, f"{1000 * float(np.median(times)):.1f} ms par image"


def test_la_carte_graphique_qui_echoue_laisse_la_place(gpu, varied):
    """Si la carte graphique echoue en pleine partie, le processeur reprend
    (l'image est la, nette) et la carte graphique n'est plus essayee."""
    st, view = varied
    r = _renderer(gpu)

    class Broken:
        def draw(self, *a, **k):
            raise RuntimeError("contexte perdu")

    r._gpu = Broken()
    img = _image(r, st, view)
    assert r._gpu is False and r._shown == "fine"
    assert img[:, HUD_HEIGHT:].sum() > 0


def test_les_textures_ne_renvoient_que_ce_qui_change(gpu, varied):
    """Le brouillard qui avance d'une case ne renvoie que quelques rangees a
    la carte graphique (pas toute la planete a chaque pas d'une bande)."""
    st, view = varied
    r = _renderer(gpu)
    _image(r, st, view)
    planet = r._planet
    tex = gpu.tex["fogt"]
    sent = []
    real = tex.write
    tex.write = lambda data, viewport=None, **k: (sent.append(viewport), real(data, viewport=viewport, **k))
    try:
        planet.fog[10, 20] = 2 if planet.fog[10, 20] != 2 else 1
        planet.fog_gen += 1
        planet.sync_fog = lambda state, p=planet: p.fog_gen
        _image(r, st, (view[0] + 0.01, view[1], view[2]))
    finally:
        tex.write = real
    assert sent and sent[0][3] == 1, f"renvoye : {sent}"


def test_les_envois_partiels_donnent_la_meme_carte(gpu):
    """Les saisons (seules les rangees dont la liste a change), les zones
    (seules les rangees d'une zone, avant ou maintenant) : apres des semaines
    de jeu, les textures sont celles d'un envoi complet. Et les cases d'une
    zone que trouve sync_zones sont celles de np.nonzero."""
    st = sim.new_game(generate_world(seed=7, width=128, height=64), setup={"seed": 4})
    pygame.init()
    pygame.display.set_mode((W, H))
    _s, _sel, _cx, _cy, zoom, yaw, pitch = app._start_view(st, first_player_band(st), W, H)
    r = _renderer(gpu)
    gpu.planet = None  # une autre planete que celle des tests d'avant
    seasons_seen, zones_seen = set(), set()
    for week in range(60):
        sim.tick(st)
        r._draw_sphere(st, yaw + 0.002 * week, pitch, zoom)
        planet = r._planet
        seasons_seen.add(st.world._season_gen)
        zones_seen.add(planet.zone_gen)
        owner = planet.zone_owner
        ir, ic = np.nonzero(owner >= 0)
        seen = planet._zone_seen
        if seen is not None:
            assert np.array_equal(seen[0], ir) and np.array_equal(seen[1], ic)
        assert np.array_equal(planet.zone_rows, np.unique(ir))
        season = np.frombuffer(gpu.tex["seasons"].read(), dtype=np.uint8).reshape(planet.height, planet.width)
        assert np.array_equal(season, planet.seasons()), f"semaine {week} : les saisons different"
        zid = np.frombuffer(gpu.tex["zid"].read(), dtype=np.int16).reshape(planet.height, planet.width, 2)
        assert np.array_equal(zid[..., 0], planet.zone_owner), f"semaine {week} : les zones different"
        assert np.array_equal(zid[..., 1], planet.zone_group)
    assert len(seasons_seen) > 1 and len(zones_seen) > 1, "ni la saison ni les zones n'ont change : le test ne prouve rien"


def test_les_points_par_pixel_seulement_pres_des_bords(gpu, varied, monkeypatch):
    """Les points par pixel (les bords lisses) ne se calculent que pres d'un
    bord : l'image est celle des points partout (au plus 2 sur 255 d'ecart),
    a tous les zooms, zones et brouillard compris."""
    import moderngl

    st, view = varied
    real = globe_gpu._frag
    monkeypatch.setattr(globe_gpu, "_frag", lambda *a: real(*a).replace("lone = cpp > 0.0", "lone = false && cpp > 0.0"))
    everywhere = globe_gpu.GpuGlobe(moderngl.create_standalone_context(require=330))
    monkeypatch.setattr(globe_gpu, "_frag", real)
    assert gpu.ss.get((W, H), 2) == 2 or everywhere.ss.get((W, H), 2) == 2
    for zoom in (view[2], view[2] * 2.0, view[2] * 0.4, 0.7):
        v = (view[0], view[1], zoom)
        imgs = []
        for g in (gpu, everywhere):
            r = _renderer(g)
            g.ss[(W, H)] = 2
            imgs.append(_image(r, st, v))
        diff = np.abs(imgs[0] - imgs[1]).max(axis=2)
        assert diff.max() <= 2, f"zoom {zoom:.2f} : {int((diff > 2).sum())} pixels different (pire {diff.max()})"
