"""Ce que le joueur voit tout de suite, et ce qui ne fige plus l'ecran
(2026-12-02) : une decision prise en pause passe "En repos" a l'image
suivante et ne se paie pas deux fois ; l'onglet reste sous l'ecran ouvert ;
la sauvegarde en morceaux ecrit le meme texte que save_game, par un fil a
part, d'un coup ; les continents se calculent vite, avec le meme resultat."""

import json
import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame

from src.kora import decisions, persist, tech, world as W
from src.kora.sim import new_game, tick
from src.kora.types import Terrain
from src.kora.world import World, make_filled_world


def test_a_decision_taken_in_pause_shows_at_once_and_is_paid_once(monkeypatch, tmp_path):
    from test_app_clicks import _center, _click, _key, _money_state, _play

    st = _money_state()
    tribe = st.tribes[1]
    tribe.knowledge.add("ancetres")
    band = next(b for b in st.bands.values() if b.village)
    band.stock = 4000.0
    tech.invalidate()
    assert decisions.block(st, 1, "fete_morts") == ""
    seen = {}

    def need(cond, what):
        assert cond, what

    def shown(did):
        return st.__dict__["_decisions_rows"]["rows"][did]["status"]

    def second_click(r):
        seen["stock"] = band.stock
        return _click(_center(r.decisions_hits["buttons"]["ddecide:fete_morts"]))

    steps = [
        lambda r: [],
        lambda r: _key(pygame.K_d),
        lambda r: need(r.decisions_hits, "D ouvre les decisions") or _click(_center(r.decisions_hits["buttons"]["dpick:fete_morts"])),
        lambda r: need(shown("fete_morts") == "possible", "la fête est possible") or _click(_center(r.decisions_hits["buttons"]["ddecide:fete_morts"])),
        # L'image suivante : la fiche dit "En repos" (avant : "Possible" une
        # semaine durant, le bouton actif).
        lambda r: need(decisions.status(st, 1, "fete_morts")[0] == "repos", "la decision est prise")
        or need(shown("fete_morts") == "repos", "l'écran le montre tout de suite")
        or need("decisions" in r.side_hits["tabs"], "l'onglet reste sous l'écran ouvert")
        or second_click(r),
        lambda r: need(band.stock == seen["stock"], "un second clic ne paie pas deux fois") or [],
    ]
    _play(monkeypatch, tmp_path, st, steps)


def test_the_decisions_tab_stays_while_its_screen_is_open():
    from src.kora import render_decisions

    st = new_game(make_filled_world(40, 24, Terrain.VALLEE, wrap_x=True), setup={"seed": 4})
    ui = {"decisions_open": True}
    assert render_decisions.decisions_ready(None, st, ui)


def test_the_save_in_pieces_writes_the_same_text_as_save_game(tmp_path):
    st = new_game(make_filled_world(60, 36, Terrain.VALLEE, wrap_x=True), setup={"seed": 6})
    for _ in range(9):
        tick(st)
    view = {"camera_x": 2.0, "zoom": 1.5}
    pieces = 0
    gen = persist.save_text_steps(st, view)
    while True:
        try:
            next(gen)
            pieces += 1
        except StopIteration as stop:
            text = stop.value
            break
    assert pieces > 10
    assert text == json.dumps(persist.game_to_json(st, view))
    persist.save_game(st, tmp_path / "a.json", view)
    assert (tmp_path / "a.json").read_text(encoding="utf-8") == text
    # Les saisons des cases : le meme texte que l'ancienne ecriture.
    rows = st.world._hex_season
    assert [persist._season_line(row) for row in rows] == ["".join(str(v) for v in row) for row in rows]
    assert persist._season_line([12, 3]) == "123"
    # Une grande liste par tranches : le meme texte que json.dumps.
    for value in ([1.5, float("nan"), None, True, "é", {"a": [1, 2]}] * 40, list(range(5000)), [], [[]] * 70):
        gen = persist._dumps_steps(value)
        while True:
            try:
                next(gen)
            except StopIteration as stop:
                assert stop.value == json.dumps(value)
                break


def test_the_save_writer_writes_whole_files_and_says_when_it_fails(tmp_path):
    writer = persist.SaveWriter()
    text = json.dumps({"a": list(range(50_000))})
    writer.start([tmp_path / "x.json", tmp_path / "copie.json"], text, "Partie sauvegardée.")
    writer.wait()
    assert (tmp_path / "x.json").read_text(encoding="utf-8") == text
    assert (tmp_path / "copie.json").read_text(encoding="utf-8") == text
    assert not (tmp_path / "x.json.tmp").exists()
    assert writer.take() == [("Partie sauvegardée.", None)]
    assert writer.take() == []
    # Un dossier a la place du fichier : l'erreur est rendue, rien n'est casse.
    (tmp_path / "dossier.json").mkdir()
    writer.start([tmp_path / "dossier.json"], text)
    writer.wait()
    (ok, err), = writer.take()
    assert ok == "" and isinstance(err, OSError)


def _slow_landmass(world):
    """Les continents comme avant le 2026-12-02 (par les Hex et neighbors)."""
    ids = [[0] * world.width for _ in range(world.height)]
    next_id = 1
    for row in range(world.height):
        for col in range(world.width):
            if ids[row][col] or world._terrains[row][col] is Terrain.EAU or W._polar_ice(world, col, row):
                continue
            stack = [(col, row)]
            ids[row][col] = next_id
            while stack:
                c, r = stack.pop()
                for nb in world.neighbors(W.offset_to_axial(c, r)):
                    nc, nr = W.axial_to_offset(nb)
                    if ids[nr][nc] or world._terrains[nr][nc] is Terrain.EAU or W._polar_ice(world, nc, nr):
                        continue
                    ids[nr][nc] = next_id
                    stack.append((nc, nr))
            next_id += 1
    return ids


def test_the_continents_are_the_same_as_before():
    import random

    rng = random.Random(11)
    choices = [Terrain.EAU, Terrain.EAU, Terrain.VALLEE, Terrain.FORET, Terrain.SOMMET, Terrain.GLACE]
    for wrap in (True, False):
        for w, h in ((31, 17), (40, 24)):
            grid = [[rng.choice(choices) for _ in range(w)] for _ in range(h)]
            world = World(grid, wrap_x=wrap)
            assert W.landmass_grid(world) == _slow_landmass(world), (wrap, w, h)
