"""Le moteur du temps (sim.tick_steps, sim.TickRunner) : la semaine calculee
en morceaux, l'ecran dessinant entre deux, donne EXACTEMENT la meme partie que
la semaine d'une traite ; un ordre attend la fin de la semaine (et donne la
meme partie que l'ordre donne entre deux semaines d'une traite) ; la
sauvegarde se fait entre deux semaines, en morceaux, avec le texte de
save_game ; une erreur ramene la partie a la semaine d'avant ; aucun morceau
n'est gros (2026-12-02). LA PAUSE DEFAIT LA SEMAINE COMMENCEE (2026-12-09,
sixieme tour : elle se finissait en pause, et tuait sous "En pause") : la
partie revient a la semaine montree, et la semaine se refait la meme a la
reprise, ou qu'on l'ait arretee."""

import copy
import json
import time

import pytest

from src.kora import commands, diplo, persist, sim, tech
from src.kora.sim import TickRunner, hex_inspect, new_game, tick, tick_steps
from src.kora.types import Hex, Terrain
from src.kora.world import make_filled_world


def _game(seed: int = 3):
    st = new_game(make_filled_world(60, 36, Terrain.VALLEE, wrap_x=True), setup={"seed": seed})
    st.story = True
    for t in st.tribes.values():
        t.is_player = False
    return st


def _fingerprint(st) -> str:
    out = persist.game_to_json(st, None)
    out.pop("game_version", None)
    out["clock"].pop("paused", None)
    out["clock"].pop("speed", None)
    return json.dumps(out, sort_keys=True, default=str)


def _read_like_the_screen(st) -> None:
    """Ce que l'ecran lit entre deux morceaux : une case, des relations, des
    savoirs. Lire ne doit rien changer."""
    for b in list(st.bands.values())[:3]:
        hex_inspect(st, b.position)
    ids = sorted(st.tribes)
    for a in ids[:3]:
        tech.bonuses(st.tribes[a])
        for b in ids[:3]:
            if a != b:
                diplo.relation(st, a, b)


def _one_piece_per_frame(monkeypatch) -> None:
    # Le budget a zero : chaque image ne fait qu'un morceau de la semaine.
    monkeypatch.setattr(sim, "RUNNER_BUDGET", 0.0)
    monkeypatch.setattr(sim, "RUNNER_BUDGET_MIN", 0.0)
    monkeypatch.setattr(sim, "RUNNER_BUDGET_FLOOR", 0.0)
    monkeypatch.setattr(sim, "RUNNER_SHARE_MAX", 0.0)


def test_a_week_in_pieces_is_the_same_week(monkeypatch):
    _one_piece_per_frame(monkeypatch)
    whole, pieces = _game(), _game()
    for _ in range(40):
        tick(whole)
    runner = TickRunner(pieces)
    pieces.clock.paused = False
    pieces.clock.speed = 5
    frames = 0
    # Une image par morceau (le budget a zero) : la semaine finie, l'image
    # s'arrete entre deux semaines ; on s'arrete a la quarantieme.
    while not (pieces.tick_count >= 40 and not runner.busy):
        runner.frame(1.0)
        _read_like_the_screen(pieces)
        frames += 1
        assert frames < 100_000
    assert frames > 40 * 8, "la semaine se fait bien en plusieurs morceaux"
    assert _fingerprint(pieces) == _fingerprint(whole)


def test_a_month_is_cut_in_many_pieces():
    st = _game()
    while (st.tick_count + 1) % 4:
        tick(st)
    pieces = sum(1 for _ in tick_steps(st))
    assert st.tick_count % 4 == 0
    assert pieces >= 20, f"une semaine de mois en {pieces} morceaux seulement"


def _goto_order(st):
    band = next(b for b in sorted(st.bands.values(), key=lambda b: b.id) if b.tribe_id == 1 and not b.village)
    goal = Hex(band.position.q + 4, band.position.r)
    return commands.make(1, "goto", band.id, goal.q, goal.r)


def test_an_order_waits_for_the_end_of_the_week(monkeypatch):
    _one_piece_per_frame(monkeypatch)
    st = _game()
    st.clock.paused = False
    runner = TickRunner(st)
    runner.frame(1.0)
    assert runner.busy and st.tick_count == 0
    seen = []
    runner.after(lambda: seen.append(st.tick_count))
    assert not seen, "un ordre ne s'applique jamais au milieu d'une semaine"
    for _ in range(100_000):
        runner.frame(1.0)
        if seen:
            break
    assert seen == [1], "il s'applique à la fin de la semaine en cours"
    runner2 = TickRunner(_game())
    now = []
    runner2.after(lambda: now.append(1))
    assert now == [1], "aucune semaine en cours : tout de suite"


def test_an_order_given_mid_week_gives_the_order_between_two_weeks(monkeypatch):
    _one_piece_per_frame(monkeypatch)
    # Le meme ordre des deux cotes (une bande, un lieu) : il s'applique
    # entre la troisieme et la quatrieme semaine.
    order = _goto_order(_game())
    whole = _game()
    for _ in range(3):
        tick(whole)
    assert commands.apply(whole, order)["msg"] == ""
    for _ in range(5):
        tick(whole)
    pieces = _game()
    pieces.clock.paused = False
    pieces.clock.speed = 5
    runner = TickRunner(pieces)
    given = False
    frames = 0
    second = None
    while not (pieces.tick_count >= 8 and not runner.busy):
        runner.frame(1.0)
        frames += 1
        if runner.in_step and pieces.step == 1:
            second = runner.steps
        # au milieu de la troisieme semaine : l'ordre attend sa fin. Pas la
        # fin de la deuxieme (systems.WEEK_END : son pas deja compte, step 2,
        # la meme semaine ; 2026-12-10, tour 6 quater).
        if not given and pieces.step == 2 and runner.in_step and runner.steps is not second:
            runner.after(lambda: commands.apply(pieces, order))
            given = True
        assert frames < 200_000
    assert given
    assert _fingerprint(pieces) == _fingerprint(whole)


def test_the_pause_undoes_the_week_in_progress_and_redoes_it_the_same(monkeypatch):
    """Le testeur (2026-12-09) : Espace a la semaine 3, l'ecran disait "En
    pause" et la semaine 4, avec trois morts de plus. Arrete au milieu, la
    semaine se defait : la partie est celle qu'on montrait ; relancee, elle
    se refait, la meme. Le menu (hold), lui, laisse la semaine finir."""
    _one_piece_per_frame(monkeypatch)
    whole = _game()
    for _ in range(2):
        tick(whole)
    st = _game()
    shown = _fingerprint(st)
    st.clock.paused = False
    runner = TickRunner(st)
    for _ in range(30):
        runner.frame(1.0)
    assert runner.in_step and st.tick_count == 0
    st.clock.paused = True
    assert runner.settle() and not runner.busy and runner.undone == 1
    assert st.tick_count == 0 and _fingerprint(st) == shown, "la partie est celle de la semaine montrée"
    assert "_mid_step" not in st.__dict__
    for _ in range(50):
        runner.frame(1.0)
    assert not runner.busy and st.tick_count == 0, "en pause, aucune semaine ne se fait"
    st.clock.paused = False
    while not (st.tick_count >= 2 and not runner.busy):
        runner.frame(1.0)
    assert _fingerprint(st) == _fingerprint(whole), "refaite, la semaine est la même"
    # Le menu ouvert : la semaine commencee finit, aucune autre ne commence.
    runner.frame(1.0)
    runner.frame(1.0, hold=True)
    assert runner.in_step
    for _ in range(5000):
        runner.frame(1.0, hold=True)
    assert not runner.busy and st.tick_count == 3


def test_a_month_undone_anywhere_is_redone_the_same(monkeypatch):
    """La copie du debut de la semaine est complete : une semaine de mois
    (la plus lourde) arretee a n'importe quel morceau, puis refaite, donne la
    partie de la semaine faite d'une traite."""
    _one_piece_per_frame(monkeypatch)
    base = _game(seed=5)
    for _ in range(9):
        tick(base)
    while (base.tick_count + 1) % 4:
        tick(base)
    whole = copy.deepcopy(base)
    tick(whole)
    want = _fingerprint(whole)
    pieces = sum(1 for _ in tick_steps(copy.deepcopy(base)))
    for cut in (1, 2, 3, pieces // 4, pieces // 2, pieces - 2):
        st = copy.deepcopy(base)
        st.clock.paused, st.clock.speed = False, 5
        runner = TickRunner(st)
        for _ in range(cut):
            runner.frame(1.0)
        assert runner.in_step, cut
        st.clock.paused = True
        runner.frame(1.0)
        assert runner.undone == 1 and st.tick_count == base.tick_count, cut
        st.clock.paused = False
        while not (st.tick_count > base.tick_count and not runner.busy):
            runner.frame(1.0)
        assert _fingerprint(st) == want, f"défaite au morceau {cut} sur {pieces}"


def test_an_order_at_the_end_of_the_week_keeps_it(monkeypatch):
    """Un ordre qui attendait la fin de la semaine s'y applique : elle ne se
    defait plus (la copie d'avant effacerait l'ordre) ; son image se finit
    meme en pause (tail)."""
    _one_piece_per_frame(monkeypatch)
    st = _game()
    st.clock.paused = False
    runner = TickRunner(st)
    taken = []

    def picture():
        def steps():
            for _ in range(5):
                yield
        return steps(), taken.append

    runner.tail = picture
    while not runner.busy:
        runner.frame(1.0)
    orders = []
    runner.after(lambda: orders.append(st.tick_count))
    while not orders:
        runner.frame(1.0)
    assert orders == [1] and runner.busy, "l'image de la semaine se prend"
    st.clock.paused = True
    for _ in range(20):
        runner.frame(1.0)
    assert runner.undone == 0 and taken and st.tick_count == 1
    # Sans ordre : arretee pendant son image, la semaine se defait aussi.
    st.clock.paused = False
    while not (runner.busy and runner._in_tail):
        runner.frame(1.0)
    st.clock.paused = True
    runner.frame(1.0)
    assert runner.undone == 1 and st.tick_count == 1 and len(taken) == 1


def test_an_error_mid_week_brings_back_the_week_before(monkeypatch):
    _one_piece_per_frame(monkeypatch)
    st = _game()
    tick(st)
    before = _fingerprint(st)

    def boom(state):
        raise RuntimeError("panne")

    monkeypatch.setattr(sim, "collect_food_steps", boom)
    st.clock.paused = False
    runner = TickRunner(st)
    for _ in range(5000):
        runner.frame(1.0)
        if not runner.busy and st.clock.paused:
            break
    assert st.last_error and "panne" in st.last_error
    assert st.clock.paused
    st.last_error = None
    assert _fingerprint(st) == before


@pytest.mark.parametrize("speed", [1, 5])
def test_the_runner_keeps_the_speed_when_weeks_are_cheap(speed):
    st = _game()
    st.clock.paused = False
    st.clock.speed = speed
    runner = TickRunner(st)
    for _ in range(60):          # une seconde a 60 images par seconde
        runner.frame(1 / 60)
    runner.finish()
    want = {1: 2, 5: 10}[speed]
    assert want - 1 <= st.tick_count <= want + 1


def test_the_budget_keeps_frames_short_and_the_game_moving():
    """LA CADENCE (2026-12-03) : le calcul complete l'image jusqu'a ~15,5 ms
    (60 images par seconde ; avant, 28 ms : 30 images, pas fluide) ; quand le
    dessin seul est lourd, il garde une part (la partie ne s'arrete pas :
    2026-12-02, 4 ms par image laissaient l'an 48 a 0,3 semaine par
    seconde), jamais plus de 16 ms. Le reste de l'image se compte sans le
    temps passe a dessiner cette image (spent : le temps vient apres le
    dessin)."""
    runner = TickRunner(_game())
    runner.steps = iter(())
    runner.due = 1.5
    ms = lambda rest: 1000 * runner.budget(rest)  # noqa: E731
    assert 5 <= ms(0.010) <= 6, "un dessin leger : l'image reste sous 15,5 ms"
    assert 4 <= ms(0.014) <= 5, "un dessin qui remplit presque l'image : le calcul garde sa part"
    assert 12 <= ms(0.040) <= 16, "un dessin lourd : le calcul garde sa part"
    assert ms(0.200) == 16, "jamais plus de 16 ms de calcul dans une image lourde"
    assert ms(0.0) <= 16
    assert 1000 * runner.budget(0.0167, spent=0.009) == pytest.approx(6.5), "apres le dessin : ce qui reste dans l'image"
    runner.due = 0.5
    assert runner.budget(0.004) == sim.RUNNER_BUDGET, "à l'heure, un dessin leger : le budget entier"
    assert 1000 * runner.budget(0.010) == pytest.approx(5.5), "à l'heure : ce qui reste sous la cible"
    assert runner.budget(0.040) == sim.RUNNER_BUDGET_FLOOR, "à l'heure, un dessin lourd : le plancher"


def test_the_save_is_made_between_two_weeks_in_pieces(monkeypatch):
    """Play.persist : la sauvegarde attend la fin de la semaine en cours, se
    fait en morceaux sans qu'aucune semaine ne commence ni qu'aucun ordre ne
    s'applique, et son texte est celui de save_game."""
    _one_piece_per_frame(monkeypatch)
    st = _game()
    st.clock.paused = False
    st.clock.speed = 5
    runner = TickRunner(st)
    runner.frame(1.0)
    assert runner.in_step
    texts, orders = [], []
    view = {"camera_x": 1.5}
    runner.job(persist.save_text_steps(st, view), texts.append)
    runner.after(lambda: orders.append(st.tick_count))
    frames = 0
    while not texts:
        runner.frame(1.0)
        frames += 1
        assert st.tick_count <= 1, "aucune semaine ne commence avant la fin de la sauvegarde"
        assert not orders or texts, "l'ordre attend la fin de la sauvegarde"
        assert frames < 100_000
    assert frames > 5, "la sauvegarde se fait en plusieurs morceaux"
    assert st.tick_count == 1
    assert texts[0] == json.dumps(persist.game_to_json(st, view))
    assert orders == [1]
    # Une semaine entiere, un morceau par image : 41 morceaux, 56 depuis que
    # la prevision des bandes se fait en morceaux (2026-12-10, le meme calcul :
    # tools/empreinte.py) ; 50 images ne suffisaient plus.
    for _ in range(1000):
        runner.frame(1.0)
        if st.tick_count > 1:
            break
    assert st.tick_count > 1, "le temps reprend"


def test_finish_ends_the_week_and_the_waiting_save():
    st = _game()
    st.clock.paused = False
    runner = TickRunner(st)
    runner.frame(1e-9)
    texts = []
    runner.job(persist.save_text_steps(st, None), texts.append)
    runner.finish()
    assert not runner.busy and texts and texts[0] == persist.dumps_game(st, None)


def test_no_piece_of_a_month_is_big():
    """Le decoupage tient : le plus gros morceau d'une semaine de mois reste
    petit devant la semaine entiere (2026-12-02, sa partie a l'an 48 : 19 ms
    au pire pour une semaine de 430 ms, au lieu de 150 a 450 ms d'un bloc)."""
    st = _game(seed=5)
    for _ in range(30):
        tick(st)
    while (st.tick_count + 1) % 4:
        tick(st)
    sizes = []
    gen = tick_steps(st)
    while True:
        t = time.perf_counter()
        try:
            next(gen)
        except StopIteration:
            sizes.append(time.perf_counter() - t)
            break
        sizes.append(time.perf_counter() - t)
    total = sum(sizes)
    assert len(sizes) >= 100
    assert max(sizes) <= max(0.004, 0.25 * total), f"un morceau de {1000 * max(sizes):.1f} ms sur {1000 * total:.0f}"
