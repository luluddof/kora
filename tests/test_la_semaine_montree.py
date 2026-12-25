"""La semaine MONTREE : au milieu d'une semaine (le calcul a deja avance),
l'ecran dit encore la semaine precedente, et rien ne recule ni n'avance a la
pause. Pris dans tests/test_pause_et_saison.py (2026-12-25, coupe en deux pour
que les tests vont plus vite ; pas une verification de moins) :

  - Espace au milieu d'une semaine : la semaine se defait, personne ne meurt
    en pause, la bande reste ou on la voyait, la camera la trouve la ou elle
    est dessinee ;
  - une marche arretee s'arrete la ou est la bande ;
  - une pause venue seule laisse la semaine glisser jusqu'a sa fin ;
  - la carte garde les saisons de la semaine montree, les decomptes aussi ;
  - les deux semaines du tutoriel sont les deux semaines montrees.
Par la vraie boucle (Play._frame, sim.TickRunner), sur une machine lente
(TickRunner.budget a zero : un morceau de semaine par image)."""

import pygame
import pytest

from src.kora import events, layout, partie_carte, sim, theme
from src.kora.bands import set_goto, split_band
from src.kora.sim import new_game
from src.kora.types import Terrain
from src.kora.world import axial_to_offset, make_filled_world, offset_to_axial
from test_pause_et_saison import (
    FAR, H, W, _applied, _card_at, _center, _click, _desert, _frames, _key, _play, _prefs, _quiet, _run, _space, _valley, _wait,
)

# La planete n'est qu'un fond pour ces essais (conftest._planete_simple).
pytestmark = pytest.mark.planete_simple


def test_space_mid_week_stops_on_the_week_shown(monkeypatch):
    """2026-12-09, sixieme tour (le testeur, sa partie a la vitesse 1
    pendant une famine : Espace a la semaine 3, "En pause" a la semaine 4 et
    trois morts de plus ; la semaine commencee se finissait en pause). Sur
    une machine lente (une phase par image), Espace au milieu d'une semaine,
    apres ses morts de faim : la semaine se defait ; la date, la barre et
    la partie restent celles de la semaine montree, personne ne meurt en
    pause. Relance, la semaine se fait."""
    monkeypatch.setattr(sim.TickRunner, "budget", lambda self, dt, spent=None: 0.0)
    st, _season = _desert(monkeypatch)
    cid = partie_carte.first_player_band(st)
    play = _play(st)
    play.settings.pauses = {"decision": True, "famine": False}
    _run(play, 2, speed=1)
    st.bands[cid].stock = 0.0
    # La partie defaite est une copie : on relit la bande (state.bands).
    alive = lambda: st.bands[cid].population  # noqa: E731
    shown, people = st.tick_count, alive()
    _frames(play)
    for _ in range(100_000):
        _frames(play)
        if st.tick_count == shown + 1 and play.runner.in_step:
            break
    assert alive() < people, "au milieu de la semaine, la faim a déjà tué"
    _space(play)
    assert st.clock.paused and play.pause_why is None
    assert not play.runner.busy and play.runner.undone == 1
    assert st.tick_count == shown and alive() == people, "la partie est celle de la semaine montrée"
    for _ in range(300):
        _frames(play)
    assert st.tick_count == shown and alive() == people, "en pause, personne ne meurt"
    from src.kora.render import hud_date
    assert hud_date(st)[:2] == (st.clock.year, st.clock.week)
    _space(play)
    assert not st.clock.paused
    for _ in range(100_000):
        _frames(play)
        if st.tick_count > shown and not play.runner.busy:
            break
    assert st.tick_count == shown + 1 and alive() < people


def test_a_march_stops_where_the_band_is(monkeypatch):
    """2026-12-08, cinquieme tour : rien n'arretait une marche (un clic sur
    la bande, ou Echap, la dechoisissait seulement) ; une marche de 4
    semaines partie par erreur a mene la bande en savane en plein hiver.
    Pendant la marche, la fiche a un bouton "Arrêter [Q]" (sa bulle le dit) ;
    lui et la touche Q l'arretent LA OU ELLE EST (son point), par l'ordre de
    marche ordinaire (commands "goto" : le multijoueur et la sauvegarde le
    voient). UN SIMPLE CLIC SUR LA BANDE NE DEFAIT JAMAIS SA MARCHE
    (2026-12-12, tour 8 ter, le testeur A : il recliquait sa bande pour la
    verifier, le clic arretait la marche qui la sauvait) : elle reste
    choisie et marche ; le double clic qui la choisit non plus."""
    from src.kora import commands
    from src.kora.layout import HALT_HINT
    _prefs(monkeypatch)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st = _valley()
    _quiet(monkeypatch, st)
    play = _play(st)
    band = st.bands[play.selected]
    col, row = axial_to_offset(band.position)
    goal = offset_to_axial(col, row + 15)
    sent = []
    real_make = commands.make
    monkeypatch.setattr(commands, "make", lambda *a: sent.append(a) or real_make(*a))

    def march():
        assert set_goto(st, band.id, goal) and band.path
        play.selected = band.id
        _frames(play, 2)

    # Une semaine de marche : elle est partie.
    march()
    assert _run(play, 1, speed=1) == 1 and band.path
    st.clock.paused = True
    _frames(play, 2)
    rect = play.renderer.band_hits["buttons"].get("halt")
    assert rect is not None, "pendant la marche, le bouton de la fiche"
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: _center(rect))
    _frames(play, 2)
    assert theme.tips_seen() and theme.tips_seen()[-1][1] == ["Arrêter [Q]", HALT_HINT], "sa bulle dit ce qu'il fait"
    here = (band.position, band.fu, band.fv)
    _click(monkeypatch, play, _center(rect))
    _applied(play)
    assert not band.path and sent[-1][1] == "goto" and sent[-1][2] == band.id, sent[-1:]
    _frames(play, 2)
    # Arretee : le bouton garde sa place, eteint (2026-12-20) ; un clic sur
    # lui ne donne rien.
    assert play.renderer.band_hits["buttons"]["halt"] == rect and not layout.can_halt(st, band)
    told = len(sent)
    _wait(play)
    _click(monkeypatch, play, _center(rect))
    _applied(play)
    assert len(sent) == told, ("éteint", sent[told:])
    _wait(play)
    _space(play)
    _run(play, 3)
    assert (band.position, band.fu, band.fv) == here, "elle reste là où elle était"
    st.clock.paused = True
    # La touche Q.
    march()
    _key(play, pygame.K_q)
    _applied(play)
    assert not band.path
    # Un clic sur la bande choisie, en marche : elle reste choisie ET marche
    # (2026-12-12, tour 8 ter).
    march()
    play.look_band_free(band)
    _frames(play, 90)
    from src.kora.globe import view_params
    cx, cy, f, d = view_params(play.zoom, W, H, layout.HUD_HEIGHT)
    token = tuple(int(c) for c in layout.band_screen_positions(st, *play.cam(), cx, cy, f, d)[band.id][:2])
    _wait(play)
    n = len(sent)
    _click(monkeypatch, play, token)
    _applied(play)
    assert band.path and play.selected == band.id, "un clic sur elle ne l'arrête pas"
    assert len(sent) == n, ("aucun ordre", sent[n:])
    # Arretee (Q) : un clic la garde choisie (2026-12-11, tour 8 bis, le
    # testeur A : qui la recliquait pour la reprendre en main la perdait) ;
    # Echap la dechoisit.
    _key(play, pygame.K_q)
    _applied(play)
    assert not band.path
    _wait(play)
    _click(monkeypatch, play, token)
    assert play.selected == band.id
    # Le double clic qui la choisit ne l'arrete pas.
    march()
    play.selected = None
    _frames(play, 2)
    _click(monkeypatch, play, token)
    _click(monkeypatch, play, token)
    assert play.selected == band.id and band.path, "le double clic la choisit, la marche continue"


@pytest.mark.parametrize("pieces", (1, 2, 3, 4, 7))
def test_the_two_weeks_of_the_tutorial_are_the_two_weeks_shown(monkeypatch, pieces):
    """L'etape « Le temps » (deux semaines) se fait a la fin de la deuxieme
    semaine MONTREE, ni avant ni apres. Avant : au milieu de la deuxieme
    (tick_count a deja avance), le « C'est fait » arretait le temps et la
    semaine se defaisait. Attendre un moment « entre deux semaines » au
    debut d'une image ne suffit pas : quand la machine peine, l'image d'une
    semaine finit et la suivante commence dans la meme image, et l'etape se
    faisait de 3 a 230 semaines trop tard (vu sous la charge :
    test_a_card_decided_during_a_reading_step...). Ici, une horloge du
    calcul qui avance d'un cran a chaque lecture : `pieces` morceaux par
    image, la vitesse 5, des semaines qui s'enchainent."""
    from src.kora import sim, tutoriel
    _prefs(monkeypatch, {"pause_decision": False, "pause_famine": False})
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st = _valley()
    _quiet(monkeypatch, st)
    play = _play(st)
    tutoriel.guide_open(play, next(i for i, s in enumerate(tutoriel.STEPS) if s.key == "temps"))
    start = tutoriel.mark(play)["tick"]
    _frames(play, 2)
    ticks = [0.0]

    def counter():
        ticks[0] += 0.001
        return ticks[0]

    monkeypatch.setattr(sim.time, "perf_counter", counter)
    monkeypatch.setattr(play.runner, "budget", lambda *a, **k: 0.002 * pieces + 0.0005)
    st.clock.set_speed(5)
    _wait(play)
    assert not st.clock.paused
    for _ in range(3000):
        _frames(play)
        if tutoriel.doing(play.ui) == "fait":
            break
    assert tutoriel.doing(play.ui) == "fait"
    assert play.week_mark == start + 2, (play.week_mark, start)
    _frames(play, 30)
    assert st.clock.paused and st.tick_count == start + 2, (st.tick_count, start)


def _token(play, bid):
    """Ou le jeton de la bande est dessine (layout.band_screen_positions,
    comme l'image) ; None : pas dessine."""
    from src.kora.globe import view_params
    cx, cy, f, d = view_params(play.zoom, W, H, layout.HUD_HEIGHT)
    spot = layout.band_screen_positions(play.state, *play.cam(), cx, cy, f, d).get(bid)
    return None if spot is None else (spot[0], spot[1])


def _marching(monkeypatch):
    """Une bande en marche (30 rangees au sud), la camera sur elle, une
    machine lente (un morceau de semaine par image : les semaines se suivent
    sans image entre deux), l'horloge du glissement celle de Play.now."""
    from src.kora import glisse
    _prefs(monkeypatch)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    monkeypatch.setattr(sim.TickRunner, "budget", lambda self, dt, spent=None: 0.0)
    st = new_game(make_filled_world(160, 96, Terrain.VALLEE, wrap_x=True))
    _quiet(monkeypatch, st)
    play = _play(st)
    monkeypatch.setattr(glisse, "_clock", lambda: play.now)
    bid = play.selected
    band = st.bands[bid]
    col, row = axial_to_offset(band.position)
    assert set_goto(st, bid, offset_to_axial(col, row + 30)) and band.path
    play.look_band_free(band)
    play.zoom = play.zoom_goal = 1.2
    _frames(play, 60)
    return st, play, bid


def _gap(a, b):
    return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5


def test_space_mid_week_leaves_a_marching_band_where_it_was_seen(monkeypatch):
    """2026-12-10, tour 6 ter (l'agent des nombres, sa partie de l'an 6,
    images 0055 a 0062) : Espace au milieu d'une semaine defait la semaine
    (la regle du sixieme tour) ; la bande en marche, deja avancee sur la
    carte, reculait alors de 230 px. A l'ecran, la bande reste la ou on la
    voyait au moment d'Espace, ne bouge pas pendant la pause, et la reprise
    repart de la sans saut, ni en avant ni en arriere."""
    from src.kora import points
    st, play, bid = _marching(monkeypatch)
    st.clock.set_speed(1)
    shown = points.point_of(st.world, st.bands[bid])
    for _ in range(20_000):
        _frames(play)
        if not play.runner.busy:
            shown = points.point_of(st.world, st.bands[bid])
        elif play.runner.in_step and points.point_of(st.world, st.bands[bid]) != shown and st.tick_count >= 2:
            break
    else:
        raise AssertionError("la bande n'a pas avancé au milieu d'une semaine")
    # Quelques images du milieu de la semaine, la bande deja avancee.
    for _ in range(6):
        if not play.runner.in_step:
            break
        _frames(play)
    seen = _token(play, bid)
    _space(play)
    assert st.clock.paused and play.runner.undone >= 1, "la semaine s'est défaite"
    assert _gap(_token(play, bid), seen) < 0.5, ("Espace : la bande reste où on la voyait", seen, _token(play, bid))
    for _ in range(120):
        _frames(play)
        assert _gap(_token(play, bid), seen) < 0.5, "en pause, elle ne bouge pas"
    # La reprise : d'ou elle etait en pause, l'image d'Espace comprise.
    last, worst, start = _token(play, bid), 0.0, st.tick_count
    _space(play)
    worst = _gap(_token(play, bid), last)
    last = _token(play, bid)
    for _ in range(20_000):
        _frames(play)
        now = _token(play, bid)
        worst = max(worst, _gap(now, last))
        last = now
        if st.tick_count >= start + 3 and not play.runner.busy:
            break
    assert _gap(last, seen) > 5, "relancée, elle avance"
    assert worst < 100, ("relancée, elle repart de là sans saut (une semaine : 300 px)", worst)


def test_a_band_that_leaves_a_shared_place_stays_where_it_was_seen_mid_week(monkeypatch):
    """2026-12-11, tour 8 (le testeur A, sa partie chargee : a la premiere
    reprise, le clan d'Urraur glissait de 20 px vers l'ouest, son but au
    nord-est, puis revenait d'un coup a la pause). Deux bandes au meme lieu,
    au centre (une partie chargee : sans point fin) : la seconde est
    decalee pour rester cliquable. Au milieu de la semaine, la seconde deja
    partie (son point fin, un autre lieu), son jeton perdait ce decalage :
    le lieu et le decalage se lisaient sur la bande du milieu du pas, le
    point sur la semaine montree. Les deux se lisent sur la semaine montree
    (glisse.shown_stack) : le jeton ne bouge pas avant la semaine montree."""
    from src.kora import points
    st, play, bid = _marching(monkeypatch)
    band = st.bands[bid]
    band.path = []
    nid = split_band(st, bid)
    assert nid is not None and nid > bid
    other = st.bands[nid]
    other.position, other.fu, other.fv = band.position, -1, -1
    band.fu = band.fv = -1
    col, row = axial_to_offset(band.position)
    assert set_goto(st, nid, offset_to_axial(col + 20, row + 20)) and other.path
    _frames(play, 30)
    seen = _token(play, nid)
    assert _gap(seen, _token(play, bid)) > 5, "au même lieu, la seconde est décalée"
    st.clock.set_speed(1)
    for _ in range(20_000):
        _frames(play)
        if not play.runner.busy:
            seen = _token(play, nid)
        elif play.runner.in_step and other.position != band.position:
            break
    else:
        raise AssertionError("la bande n'est pas partie au milieu d'une semaine")
    assert other.fu >= 0, "partie, elle a un point fin"
    assert _gap(_token(play, nid), seen) < 0.5, ("au milieu de la semaine, son jeton reste où on le voyait", seen, _token(play, nid))
    # La semaine montree : elle glisse d'ou on la voyait, son decalage
    # s'effacant le long du glissement (glisse.lift), sans saut : aucun pas
    # d'une image a l'autre au-dela du pas de son glissement (le decalage
    # perdu d'un coup : 20 px de plus).
    last, steps, start = _token(play, nid), [], st.tick_count
    for _ in range(20_000):
        _frames(play)
        now = _token(play, nid)
        steps.append(_gap(now, last))
        last = now
        if st.tick_count >= start + 2 and not play.runner.busy:
            break
    moving = sorted(s for s in steps if s > 0.01)
    assert _gap(last, seen) > 5 and moving, "elle avance"
    typical = moving[len(moving) // 2]
    assert moving[-1] < typical + 4, ("elle part d'où on la voyait, sans saut", moving[-1], typical)


def test_after_space_mid_march_the_camera_finds_the_band_where_it_is_drawn(monkeypatch):
    """2026-12-11, tour 7 (la suite, sous la charge : le test de la marche
    qu'on arrete perdait la bande). Espace pendant une marche fige le
    glissement : la bande reste ou on la voyait. Tab (find_band), une ligne
    de Tribu, une alerte, une nouvelle (look_band_free) envoyaient la camera
    au bout du glissement, une semaine de marche plus loin : au zoom de
    pres, le jeton sortait de l'ecran, a 650 px du milieu. La camera va la
    ou le jeton est dessine (glisse.shown_point)."""
    from src.kora import glisse
    st, play, bid = _marching(monkeypatch)
    st.clock.set_speed(1)
    for _ in range(20_000):
        _frames(play)
        if st.tick_count >= 2 and not play.runner.busy and bid in glisse._books(st)[1]:
            break
    else:
        raise AssertionError("la bande ne glisse pas")
    for _ in range(12):
        _frames(play)
    _space(play)
    assert st.clock.paused and bid in glisse._books(st)[1], "figée au milieu de son glissement"
    play.zoom = play.zoom_goal = 3.0
    _frames(play, 10)
    play.find_band(bid)
    _frames(play, 90)
    # Tab et « Voir » sont un seul geste (2026-12-11, huitieme tour :
    # look_band_free) : la bande au milieu de la carte libre (sa fiche,
    # a sa place fixe, contournee : frame_spot), plus au milieu de l'ecran.
    spot = play.free_spot(card=False)
    got = _token(play, bid)
    assert got is not None and _gap(got, spot) < 3, ("Tab : la bande dans la carte libre", got, spot)
    play.look_band_free(st.bands[bid])
    _frames(play, 90)
    got = _token(play, bid)
    assert got is not None and _gap(got, spot) < 3, ("une ligne de Tribu : la bande dans la carte libre", got, spot)
    assert bid in glisse._books(st)[1], "la camera ne fait pas finir le glissement : il attend la relance"


def test_space_during_a_glide_freezes_it_and_the_restart_goes_on_from_there(monkeypatch):
    """La meme regle quand Espace vient pendant le glissement d'une semaine
    finie (glisse.py : la bande glisse le long de son chemin pendant la
    duree d'une semaine) : le glissement se fige a la pause (il avancait
    pendant la pause) et reprend de la a la reprise."""
    from src.kora import glisse
    st, play, bid = _marching(monkeypatch)
    st.clock.set_speed(1)
    for _ in range(20_000):
        _frames(play)
        if st.tick_count >= 2 and bid in glisse._books(st)[1]:
            break
    else:
        raise AssertionError("aucun glissement")
    _frames(play, 3)
    seen = _token(play, bid)
    _space(play)
    assert st.clock.paused
    held = _token(play, bid)
    assert _gap(held, seen) < 30, (seen, held)
    for _ in range(120):
        _frames(play)
        assert _gap(_token(play, bid), held) < 0.5, "en pause, le glissement est figé"
    # La reprise : d'ou il etait fige, l'image d'Espace comprise (le
    # glissement fige filait d'un coup a son bout : 170 px dans la partie
    # pilotee, la reprise lisait son depart avant de le decaler).
    last, worst = held, 0.0
    _space(play)
    for _ in range(90):
        _frames(play)
        now = _token(play, bid)
        worst = max(worst, _gap(now, last))
        last = now
    assert _gap(last, held) > 5, "relancé, il reprend"
    assert worst < 100, ("relancé, il repart de là sans saut (une semaine : 300 px)", worst)


def test_a_pause_that_comes_alone_lets_the_week_glide_to_its_end(monkeypatch):
    """Une pause venue seule a la fin d'une semaine (ici une carte a decider)
    n'est pas Espace : la bande finit de glisser jusqu'ou la semaine montree
    l'a mise (la date, la fiche le disent ; figee au depart, elle restait une
    semaine en arriere pendant toute la pause), puis plus rien ne bouge."""
    from src.kora import glisse
    st, play, bid = _marching(monkeypatch)
    _card_at(monkeypatch, st, 2)
    st.clock.set_speed(1)
    for _ in range(20_000):
        _frames(play)
        if st.clock.paused:
            break
    assert play.pause_why is not None and st.tick_count == 2, "le temps s'est arrêté seul à la carte"
    assert bid in glisse._books(st)[1], "la semaine montrée glisse"
    start = _token(play, bid)
    _frames(play, 60)
    end = _token(play, bid)
    assert bid not in glisse._books(st)[1] and _gap(end, start) > 5, ("la bande a fini de glisser", start, end)
    for _ in range(120):
        _frames(play)
        assert _gap(_token(play, bid), end) < 0.5, "puis plus rien ne bouge"


@pytest.mark.vraie_planete
def test_at_speed_5_the_map_takes_the_seasons_of_each_week_shown(monkeypatch):
    """2026-12-11, tour 8 (le clignotement de couleur a la pause, tour 6 :
    juste avant la pause la carte etait d'une autre saison, puis la pause la
    changeait). Reproduit (scratchpad, clignote.py : Espace au milieu d'une
    semaine, partie de l'an 6, vitesse 5) : un coin de la carte passait de
    l'ete a l'automne A LA PAUSE. A la vitesse 5, les semaines se suivent
    sans image entre deux : la carte ne prenait les saisons qu'a une image
    d'entre deux semaines, et gardait au milieu du pas celles d'une semaine
    bien plus ancienne ; la pause (la semaine defaite) montrait enfin celles
    de la semaine montree. La carte les prend a chaque semaine montree
    (Renderer.week_shown -> Planet.keep_seasons)."""
    from src.kora import glisse
    monkeypatch.setattr(sim.TickRunner, "budget", lambda self, dt, spent=None: 0.0)
    _prefs(monkeypatch, {"pause_decision": False})
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st = _valley()
    _quiet(monkeypatch, st)
    play = _play(st)
    planet = play.renderer._planet_for(st.world)
    shown = [st.world._season_gen]
    real_week = play.renderer.week_shown

    def week_shown(*a, **k):
        real_week(*a, **k)
        shown.append(st.world._season_gen)

    monkeypatch.setattr(play.renderer, "week_shown", week_shown)
    seen = []
    real = play.renderer._draw_sphere

    def drawn(*a, **k):
        real(*a, **k)
        seen.append((glisse.held(st), planet.season_gen(), shown[-1]))

    monkeypatch.setattr(play.renderer, "_draw_sphere", drawn)
    # Comme sur sa machine a la vitesse 5 : la semaine suivante commence dans
    # l'image ou la precedente finit (son premier morceau), aucune image
    # d'entre deux semaines.
    runner = play.runner
    done = runner.on_week

    def on_week():
        done()
        if not st.clock.paused and runner._start(False, True):
            runner._next()

    runner.on_week = on_week
    st.clock.set_speed(5)
    st.clock.paused = False
    changed = 0
    for _ in range(200_000):
        seen.clear()
        _frames(play)
        for held, map_gen, last in seen:
            if held:
                assert map_gen == last, ("au milieu du pas, la carte montre les saisons de la semaine montrée", st.tick_count, map_gen, last)
        changed = len(set(shown))
        if changed >= 4 and st.tick_count > 20:
            break
    assert changed >= 4, "les saisons ont changé plusieurs fois"
    # Espace au milieu d'une semaine : la carte ne change pas de saison.
    for _ in range(1000):
        _frames(play)
        if glisse.held(st):
            break
    before = planet.season_gen()
    _space(play)
    _frames(play, 3)
    assert st.clock.paused and planet.season_gen() == before, "la pause ne change pas les couleurs de la carte"


def test_the_countdowns_follow_the_week_shown(monkeypatch):
    """2026-12-10, tour 7 (le testeur : la carte « L'orage » disait « encore
    16 sem. », puis « 15 sem. » juste apres la reprise, la date restant a la
    semaine 29). Au milieu d'une semaine (une phase par image), le compte des
    semaines a deja avance : la carte de la colonne, la date et l'etude du
    savoir disent encore la semaine montree."""
    from src.kora import learning, render_tech
    from src.kora.render import hud_date
    monkeypatch.setattr(sim.TickRunner, "budget", lambda self, dt, spent=None: 0.0)
    _prefs(monkeypatch, {"pause_decision": False})
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st = _valley()
    _quiet(monkeypatch, st)
    fired = _card_at(monkeypatch, st, 30)
    play = _play(st)
    tribe = st.tribes[st.viewer]
    for _ in range(29):
        if learning.available(st, st.viewer):
            break
        _run(play, 1)
    tid = learning.available(st, st.viewer)[0]
    _run(play, 31 - st.tick_count)
    assert fired and not st.clock.paused
    # Il commence l'etude, le temps arrete (entre deux semaines).
    st.clock.paused = True
    tribe.learning, tribe.progress[tid] = tid, 0.0
    _frames(play, 2)
    deadline = events.find(st, fired[0]).deadline
    shown, date = st.tick_count, hud_date(st)[:2]
    study = render_tech.shown_study(st, st.viewer, tid)
    said = []
    real = theme.text
    monkeypatch.setattr(theme, "text", lambda screen, text, *a, **k: said.append(str(text)) or real(screen, text, *a, **k))
    st.clock.paused = False
    for _ in range(100_000):
        said.clear()
        _frames(play)
        if st.tick_count == shown + 1 and play.runner.in_step and tribe.progress.get(tid, 0.0) > 0:
            break
    assert st.tick_count == shown + 1 and play.runner.in_step and tribe.progress[tid] > 0, "l'étude a déjà avancé"
    assert hud_date(st)[:2] == date
    assert f"{deadline - shown} sem." in said, ("la carte compte de la semaine montrée", deadline - shown, [s for s in said if "sem." in s])
    assert f"{deadline - shown - 1} sem." not in said
    assert render_tech.shown_study(st, st.viewer, tid) == study, "l'étude du savoir aussi"


@pytest.mark.vraie_planete
def test_the_map_keeps_the_seasons_of_the_week_shown(monkeypatch):
    """2026-12-10, tour 7 (le testeur, images 0177 a 0179 : la carte passait
    a l'automne juste avant la pause, puis revenait a l'ete). Au milieu d'une
    semaine (une phase par image), la saison du monde a deja avance : la
    carte garde celle de la semaine montree (globe_draw.Planet.season_hold),
    et la prend a la fin de la semaine."""
    from src.kora import glisse
    monkeypatch.setattr(sim.TickRunner, "budget", lambda self, dt, spent=None: 0.0)
    _prefs(monkeypatch, {"pause_decision": False})
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st = _valley()
    _quiet(monkeypatch, st)
    play = _play(st)
    planet = play.renderer._planet_for(st.world)
    seen = []
    real = play.renderer._draw_sphere

    def drawn(*a, **k):
        real(*a, **k)
        seen.append((glisse.held(st), st.world._season_gen, planet.season_gen()))

    monkeypatch.setattr(play.renderer, "_draw_sphere", drawn)
    st.clock.set_speed(5)
    st.clock.paused = False
    shown_gen = planet.season_gen()
    ahead = 0
    for _ in range(200_000):
        seen.clear()
        _frames(play)
        for held, world_gen, map_gen in seen:
            if held:
                assert map_gen == shown_gen, ("la carte montre la saison d'une semaine pas encore montrée", st.tick_count)
                ahead += world_gen != shown_gen
            else:
                assert map_gen == world_gen
                shown_gen = map_gen
        if ahead >= 3 and st.tick_count > 20:
            break
    assert ahead >= 3, "la saison a avancé au milieu d'une semaine"
