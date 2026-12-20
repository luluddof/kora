"""Le journal, les savoirs, les arrets et les images figees (tour 8 quater,
2026-12-12 ; deux testeurs aveugles ont rejoue le code fusionne du tour 8
ter) :
  - les depots de vivres s'additionnaient mal (« 498 de vivres mis au
    campement, en 2 fois », 246 repris entre les deux sans un mot ; deux
    bandes dans deux campements additionnees) : chaque ligne nomme la bande,
    le lieu et ce que la reserve garde ; Reprendre se dit ; la meme famille
    (un campement etabli, abandonne, leve) dit qui et ou ;
  - l'arbre s'ouvrait sur un savoir pas encore possible, sans nommer les
    possibles, hors de la vue : le testeur croyait qu'aucun ne l'etait ;
  - les mots des cartes : « avance de 30 % → +21 % », « au lieu de 4 » (de
    quoi ?), « Le feu a tout pris, et des gens avec » (combien ?) ;
  - la bulle de l'etiquette d'un arret promettait « [Echap] Reglages des
    arrets », faux (Echap ote d'abord la bande choisie) ; Espace, 40 s apres
    un arret, demandait encore un second appui (STOP_SEEN_S) ;
  - 193 ms d'image figee au clic sur « Les envoyer explorer au loin », 86 ms
    a un Espace (une carte decidee d'office), 50 a 64 ms a l'arrivee d'une
    carte : ce qui se cherchait d'un bloc se cherche en morceaux, la partie
    la meme.
"""

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import random

import pygame
import pytest

from src.kora import app, chiefs, commands, events, learning, log, objectifs, partie, partie_carte, render, render_tech, sites, systems, tech
from src.kora.clock import Clock
from src.kora.gamestate import GameState
from src.kora.render import Renderer
from src.kora.session import sync_digest
from src.kora.sim import new_game
from src.kora.types import Band, Terrain, Tribe
from src.kora.world import make_filled_world, offset_to_axial

W, H = 1536, 864


def _state(bands=((1, 20, 15),)):
    world = make_filled_world(60, 30, Terrain.PLAINE, wrap_x=True)
    st = GameState(
        world=world,
        clock=Clock(),
        tribes={
            1: Tribe(1, "Kora", 30, True, knowledge=set(tech.START_KNOWLEDGE) | {"huttes", "fumage"}),
            2: Tribe(2, "Steppe", 30, False, knowledge=set(tech.START_KNOWLEDGE), culture="steppe"),
        },
        bands={bid: Band(bid, 1, offset_to_axial(col, row), 40, 800.0) for bid, col, row in bands},
        next_band_id=10,
    )
    world.fill_season(st.clock.season())
    chiefs.ensure(st)
    return st


# --- 1. le journal des reserves --------------------------------------------------------


def test_a_deposit_a_withdrawal_and_a_deposit_are_three_true_lines():
    """DEFAUT A2 : Deposer, Reprendre, Deposer. Trois lignes, chacune avec la
    bande, le lieu et ce que la reserve garde apres ; Reprendre se dit ; le
    journal et les nouvelles (log.group_repeats) ne les additionnent pas."""
    st = _state()
    sites.make_camp(st, 1)
    before = len(st.log.entries)
    sites.deposit(st, 1)
    sites.withdraw(st, 1)
    sites.deposit(st, 1)
    lines = [e.text for e in st.log.entries[before:]]
    assert len(lines) == 3, lines
    lead = st.bands[1].leader.name
    assert all(lead in t and "(Plaine)" in t for t in lines), lines
    assert " met " in lines[0] and " reprend " in lines[1] and " met " in lines[2], lines
    assert "réserve" in lines[0] and ("vide" in lines[1] or "réserve" in lines[1]), lines
    assert not any(log.summable(t) for t in lines), "une réserve ne s'additionne jamais"
    groups = log.group_repeats(st.log.entries[before:])
    assert len(groups) == 2 or len(groups) == 3, groups
    assert not any("en 2 fois" in g["text"] for g in groups), groups


def test_two_bands_in_two_camps_never_make_one_line():
    """Le Journal regroupait « 510 ... 2 fois » pour deux bandes dans deux
    campements differents : deux lignes, chacune sa bande."""
    st = _state(bands=((1, 10, 10), (2, 40, 20)))
    st.bands[2].stock = st.bands[1].stock
    sites.make_camp(st, 1)
    sites.make_camp(st, 2)
    before = len(st.log.entries)
    sites.deposit(st, 1)
    sites.deposit(st, 2)
    rows = st.log.entries[before:]
    assert len(rows) == 2
    assert rows[0].text != rows[1].text, [r.text for r in rows]
    assert len(log.group_repeats(rows)) == 2


def test_a_struck_camp_says_where_and_what_its_cache_keeps():
    """La meme famille : « Campement leve : sa reserve reste en cache (N
    vivres) » s'additionnait avec celle d'un autre campement."""
    st = _state()
    camp = sites.make_camp(st, 1)
    sites.deposit(st, 1)
    st.bands[1].position = offset_to_axial(45, 15)
    sites.update(st)
    line = next(e.text for e in reversed(st.log.entries) if e.text.startswith("Campement levé"))
    assert "(Plaine)" in line and "/" in line and not log.summable(line), line
    assert st.sites[camp.id].kind == "cache"


def test_two_camps_of_two_bands_are_two_lines():
    """La meme famille (le testeur de non-regression, 2026-12-12) : le Journal
    disait « 2 fois : Campement établi » pour deux bandes dans deux lieux.
    Chaque ligne dit qui et ou ; deux campements ne font pas une ligne."""
    st = _state(bands=((1, 10, 10), (2, 40, 20)))
    before = len(st.log.entries)
    sites.make_camp(st, 1)
    sites.make_camp(st, 2)
    rows = st.log.entries[before:]
    assert len(rows) == 2 and rows[0].text != rows[1].text, [r.text for r in rows]
    assert all("(Plaine)" in r.text and "campement" in r.text for r in rows), [r.text for r in rows]
    assert len(log.group_repeats(rows)) == 2


def test_two_camps_struck_by_hand_are_two_lines():
    """La meme famille, trouvee par une main au hasard (camper, deposer,
    reprendre... : le regroupement mesure sur toutes les lignes) :
    « Campement abandonné. » se regroupait « 2 fois » pour deux lieux. Lever
    le camp dit ou, qui, et ce que devient la reserve ; la ligne commence
    toujours par « Campement abandonné » (objectifs.CAMP_ENDS la lit)."""
    from src.kora import orders
    st = _state(bands=((1, 10, 10), (2, 40, 20)))
    st.bands[2].stock = st.bands[1].stock
    for bid in (1, 2):
        sites.make_camp(st, bid)
        sites.deposit(st, bid)
    before = len(st.log.entries)
    orders.perform(st, 1, "camp")
    orders.perform(st, 2, "camp")
    rows = st.log.entries[before:]
    assert len(rows) == 2 and rows[0].text != rows[1].text, [r.text for r in rows]
    assert all(r.text.startswith(objectifs.CAMP_ENDS) and "(Plaine)" in r.text and " par " in r.text for r in rows), [r.text for r in rows]
    assert "vivres repris" in rows[0].text, rows[0].text
    assert len(log.group_repeats(rows)) == 2


# --- 2. l'arbre quand rien n'est a l'etude -----------------------------------------------


POSSIBLE = ["epieu", "peche"]


def _possible(monkeypatch):
    """Deux savoirs possibles (une partie neuve n'en a pas : il faut le vecu),
    ceux de sa partie, l'an 1."""
    monkeypatch.setattr(objectifs, "_available", lambda state, tid: list(POSSIBLE))
    monkeypatch.setattr(learning, "available", lambda state, tid: list(POSSIBLE))


def test_the_tree_names_what_can_be_learned_when_its_card_shows_a_locked_one(monkeypatch):
    """DEFAUT A8 : le clic sur l'etape « Savoir camper » ouvrait l'arbre sur
    Huttes et campements, pas encore possible, les possibles hors de la vue ;
    la carte du haut les nomme, et son clic y mene."""
    _possible(monkeypatch)
    st = new_game(make_filled_world(40, 24, Terrain.VALLEE, wrap_x=True))
    tribe = st.tribes[st.viewer]
    tribe.learning = None
    ready = objectifs.next_techs(st, st.viewer, n=len(tech.TECHS))
    assert ready, "une partie neuve a des savoirs possibles"
    locked = "huttes"
    text, go = render_tech.idle_words(st, locked)
    assert text.startswith("Possibles : ") and tech.TECHS[ready[0]].name in text and tech.TECHS[ready[1]].name in text, text
    assert go in ready
    # Sur un savoir possible : un autre au clic suivant (un autre a chaque clic).
    text2, go2 = render_tech.idle_words(st, ready[0])
    # Celui du chemin (Huttes, l'etape 1) pas encore possible : le dire, et
    # quoi faire (la non-regression de la 0.36.0).
    name = tech.TECHS[objectifs.goal_tech(st)].name
    assert name in text2 and "pas encore possible" in text2 and "choisissez un savoir" in text2, text2
    assert go2 in ready and (len(ready) == 1 or go2 != ready[0])


@pytest.mark.parametrize("width", (296, 360, 436, 640))
def test_the_path_not_yet_possible_says_why_and_what_to_do_on_one_whole_line(monkeypatch, width):
    """La non-regression de la 0.36.0 (partie_an6, l'arbre ouvert, 1536 x
    864) : la carte du haut disait « Le chemin : Premières semailles, pas
    encore possible. » ; la 0.35.0 disait « Choisissez un savoir disponible
    (bord bleu-vert) puis Apprendre. ». Elle dit les deux, sur une ligne qui
    tient dans sa carte, sans « … » ; sa bulle porte le detail (le nom du
    savoir du chemin, ou mene le clic)."""
    _possible(monkeypatch)
    pygame.init()
    font = Renderer(pygame.display.set_mode((W, H))).tiny
    st = new_game(make_filled_world(40, 24, Terrain.VALLEE, wrap_x=True))
    st.tribes[st.viewer].learning = None
    for goal in ("huttes", "semis", "chamanes"):
        if goal not in tech.TECHS:
            continue
        monkeypatch.setattr(objectifs, "goal_tech", lambda state, g=goal: g)
        text, go = render_tech.idle_words(st, POSSIBLE[0], font, width)
        assert font.size(text)[0] <= width and "…" not in text, (width, text, font.size(text)[0])
        assert ("pas encore possible" in text or "attend" in text) and "choisissez un savoir" in text, text
        assert go in POSSIBLE
        tip = " ".join(row[0] for row in render_tech.idle_tip(st))
        assert tech.TECHS[goal].name in tip and "Clic ici" in tip, tip


def test_nothing_possible_is_said_and_leads_nowhere(monkeypatch):
    st = new_game(make_filled_world(40, 24, Terrain.VALLEE, wrap_x=True))
    st.tribes[st.viewer].learning = None
    monkeypatch.setattr(objectifs, "next_techs", lambda *a, **k: [])
    text, go = render_tech.idle_words(st, None)
    assert text.startswith("Rien n'est possible") and go is None


def _play(st):
    pygame.init()
    renderer = Renderer(pygame.display.set_mode((W, H)))
    boot = app._start_view(st, partie_carte.first_player_band(st), W, H)
    play = partie.Play(renderer, None, boot)
    play._frame(1 / 60)
    return play


def _frames(play, n=1):
    for _ in range(n):
        play.now += 1 / 60
        play._frame(1 / 60)


def test_a_click_on_the_trees_top_card_goes_to_a_possible_savoir(monkeypatch):
    _possible(monkeypatch)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: (5, 5))
    st = new_game(make_filled_world(40, 24, Terrain.VALLEE, wrap_x=True))
    st.tribes[st.viewer].learning = None
    play = _play(st)
    play.open_tree("huttes")
    _frames(play, 2)
    rect = play.renderer.side_hits["items"]["tnext"]
    at = (rect[0] + rect[2] // 2, rect[1] + rect[3] // 2)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: at)
    play._on_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=at, button=1))
    play._on_event(pygame.event.Event(pygame.MOUSEBUTTONUP, pos=at, button=1))
    assert play.tech_pick in POSSIBLE, play.tech_pick


def test_the_possibles_line_fits_its_card_with_whole_names(monkeypatch):
    """Joue a 1536 x 864 (partie_an6) : « Possibles : Pêche au harpon ou Rites
    et sépultures (et 2 autres) · clic ici : y a… », coupee. Les noms entiers
    qui tiennent, puis « et N autres », puis ou mene le clic : rien de coupe."""
    many = ["peche", "rites", "palabres", "peaux", "fumage", "epieu"]
    monkeypatch.setattr(objectifs, "_available", lambda state, tid: list(many))
    monkeypatch.setattr(learning, "available", lambda state, tid: list(many))
    pygame.init()
    font = Renderer(pygame.display.set_mode((W, H))).tiny
    st = new_game(make_filled_world(40, 24, Terrain.VALLEE, wrap_x=True))
    st.tribes[st.viewer].learning = None
    width = 430
    text, _go = render_tech.idle_words(st, "huttes", font, width)
    assert font.size(text)[0] <= width and "…" not in text, (text, font.size(text)[0])
    assert text.startswith("Possibles : ") and text.endswith("· clic : y aller") and " autre" in text, text


# --- 3. les mots des cartes -----------------------------------------------------------


def test_a_bounded_effect_says_what_it_will_give_in_its_own_words():
    """DEFAUT A8 : « Peche au harpon avance de 30 % → +21 % » se lisait
    « 30 % devient 21 % » : le nombre qui viendra, a sa place, et pourquoi."""
    st = new_game(make_filled_world(40, 24, Terrain.VALLEE, wrap_x=True))
    tribe = st.tribes[st.viewer]
    tid = next(t for t in sorted(tech.TECHS) if t not in tribe.knowledge and tech.TECHS[t].cost >= 20)
    tribe.learning = tid
    tribe.progress[tid] = tech.TECHS[tid].cost * 0.9
    band = next(b for b in st.bands.values() if b.tribe_id == st.viewer)
    inst = events._new_instance(st, events.EVENTS["enfant_prodige"], st.viewer, band.id)
    chip = events.summary_chips(st, inst, events.EVENTS["enfant_prodige"].options[0])[0][0]
    assert "→" not in chip and chip.startswith(f"{tech.TECHS[tid].name} avance de ") and chip.endswith("(presque appris)"), chip
    assert events._bounded_chip("+2 prestige", "votre prestige est à 98", "+2") == "+2 prestige (déjà à 98)"
    assert events._bounded_chip("attachement de tous les clans +2", "des clans déjà au plus haut", "+5 en tout") == "attachement de tous les clans : +5 en tout (certains au plus haut)"


def test_a_winter_compared_says_to_what():
    """« collecte d'hiver 19/sem. au lieu de 4 » : au lieu de quoi ? Ici."""
    chips = events.winter_chips({"weeks": 10, "here_weeks": 12, "food": 19, "here_food": 4})
    assert [c[0] for c in chips] == ["hiver plus court : 10 sem. (ici 12)", "collecte d'hiver 19/sem. (ici 4)"]


def test_a_decided_card_says_in_numbers_what_it_did(monkeypatch):
    """DEFAUT B9 : « Le feu a tout pris, et des gens avec » : ni combien de
    gens, ni combien de vivres. La ligne le dit, en nombres."""
    st = _state()
    monkeypatch.setattr(events, "_roll", lambda state, inst, outcomes: outcomes[1])
    inst = events._new_instance(st, events.EVENTS["orage"], 1, 1)
    stock, pop = st.bands[1].stock, st.bands[1].population
    text = events.resolve(st, inst, 1)
    lost = round(stock - st.bands[1].stock)
    dead = pop - st.bands[1].population
    assert text.startswith("Le feu a tout pris, et des gens avec : "), text
    assert f"−{lost} vivres" in text and (f"{dead} mort" in text), text
    assert st.log.entries[-1].text == text


# --- 4. la promesse de la bulle de l'arret ------------------------------------------------


def test_the_stop_tags_bubble_promise_is_true(monkeypatch):
    """DEFAUT B9 : la bulle promettait « [Echap] Reglages des arrets » ; Echap
    ote d'abord la bande choisie. Le geste qu'elle dit (render.
    STOP_PREFS_HINT) ouvre les Reglages, la ou elle est lue."""
    assert render.STOP_PREFS_HINT.startswith("[Clic droit]")
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: (5, 5))
    play = _play(new_game(make_filled_world(40, 24, Terrain.VALLEE, wrap_x=True)))
    play.state.clock.paused = True
    _frames(play)
    tag = play.renderer.hud_hits["pause_tag"]
    at = (tag[0] + tag[2] // 2, tag[1] + tag[3] // 2)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: at)
    selected = play.selected
    play._on_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=at, button=3))
    play._on_event(pygame.event.Event(pygame.MOUSEBUTTONUP, pos=at, button=3))
    assert play.settings.open, "le clic droit sur l'étiquette ouvre les Réglages"
    assert play.state.clock.paused and play.selected == selected, "rien d'autre ne bouge"


def _space(play):
    play._on_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE, mod=0, unicode=" ", scancode=0))
    play._on_event(pygame.event.Event(pygame.KEYUP, key=pygame.K_SPACE, mod=0, unicode=" ", scancode=0))
    _frames(play)


def _wait(play, seconds):
    end = play.now + seconds
    while play.now < end:
        play.now += 0.1
        play._frame(0.1)


def test_space_long_after_a_stop_resumes_at_once(monkeypatch):
    """Le testeur de non-regression (2026-12-12) : « Pause : recherche », 40 s
    plus tard son Espace demandait encore un second appui. Juste apres un
    arret venu seul (une ou deux secondes : le defaut du tour 8 bis), Espace
    le redit ; STOP_SEEN_S plus tard, le joueur a eu le temps de le voir :
    Espace relance."""
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: (700, 600))
    st, inst = _with_card("loups")
    play = _play(st)
    play.settings.pauses["decision"] = True  # un arret qu'il a demande (2026-12-20)
    play._auto_pause(("decision", inst.uid), set())
    _wait(play, 1.5)
    _space(play)
    assert st.clock.paused and play.stop_told == "Espace", "juste après l'arrêt : Espace le redit"
    _space(play)
    assert not st.clock.paused
    st.clock.paused = False
    play._auto_pause(("decision", inst.uid), set())
    _wait(play, partie.STOP_SEEN_S + 0.5)
    _space(play)
    assert not st.clock.paused and play.stop_told == "", "longtemps après l'arrêt : Espace relance"


# --- 5. les images figees : en morceaux, la meme partie ------------------------------------


def _with_card(eid):
    st = new_game(make_filled_world(80, 40, Terrain.PLAINE, wrap_x=True))
    st.rng = random.Random(3)
    me = st.viewer
    band = max((b for b in st.bands.values() if b.tribe_id == me), key=lambda b: b.population)
    band.population = max(band.population, 50)
    inst = events._new_instance(st, events.EVENTS[eid], me, band.id)
    events.fire(st, inst)
    return st, inst


def test_a_heavy_choice_is_made_in_pieces_and_gives_the_same_game():
    """DEFAUT A5 : 193 ms au clic sur « Les envoyer explorer au loin » (le
    lieu promis au clan qui part, cherche d'un bloc dans le clic). En
    morceaux (commands.apply_steps), la meme partie qu'en un bloc."""
    for eid, index in (("jeunes_partent", 2), ("orage", 0), ("orage", 1), ("loups", 2)):
        st_a, inst_a = _with_card(eid)
        st_b, inst_b = _with_card(eid)
        cmd = commands.make(st_a.viewer, "event", inst_a.uid, index)
        assert commands.heavy(st_b, cmd), eid
        commands.apply(st_a, cmd)
        steps = commands.apply_steps(st_b, cmd)
        pieces = 0
        try:
            while True:
                next(steps)
                pieces += 1
        except StopIteration:
            pass
        assert pieces > 3, (eid, pieces)
        assert sync_digest(st_a) == sync_digest(st_b), eid


def test_the_click_on_a_heavy_choice_does_not_search_in_the_click(monkeypatch):
    """Le clic ne cherche rien d'un bloc : Play.issue confie le choix au
    TickRunner (job) ; les images qui suivent le font, puis la carte s'en va."""
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: (5, 5))
    st, inst = _with_card("jeunes_partent")
    play = _play(st)
    play.state.clock.paused = True
    calls = []
    real = events.far_target_steps

    def counted(*a, **k):
        calls.append(1)
        return (yield from real(*a, **k))

    monkeypatch.setattr(events, "far_target_steps", counted)
    play.issue(commands.make(st.viewer, "event", inst.uid, 2))
    assert not calls and events.find(st, inst.uid) is not None, "rien dans le clic"
    for _ in range(600):
        if events.find(st, inst.uid) is None:
            break
        _frames(play)
    assert events.find(st, inst.uid) is None and calls, "les images suivantes l'ont fait"


def test_a_default_decision_in_pieces_is_the_same_week():
    """DEFAUT B10 : 86 ms a un Espace (une carte decidee d'office, sa marche
    promise cherchee d'un bloc au milieu de la semaine). Preparee en
    morceaux avant weekly (due_steps) : la meme semaine que weekly seul ; la
    recherche n'est pas refaite dans weekly."""
    for eid in ("hiver_rude", "loups", "jeunes_partent"):
        st_a, inst_a = _with_card(eid)
        st_b, inst_b = _with_card(eid)
        inst_a.deadline = inst_b.deadline = st_a.tick_count
        events.weekly(st_a)
        pieces = 0
        for _ in events.due_steps(st_b):
            pieces += 1
        assert events._DUE.get("memo"), eid
        searched = []
        real = (events.far_target_steps, events.warm_target_steps)
        events.far_target_steps = lambda *a, **k: searched.append(1) or real[0](*a, **k)
        events.warm_target_steps = lambda *a, **k: searched.append(1) or real[1](*a, **k)
        try:
            events.weekly(st_b)
        finally:
            events.far_target_steps, events.warm_target_steps = real
        assert events.find(st_a, inst_a.uid) is None, eid
        assert sync_digest(st_a) == sync_digest(st_b), eid
        assert pieces > 1 and not searched, (eid, pieces, len(searched))


def test_a_big_disk_in_pieces_is_the_same_disk():
    """Le disque de 30 lieux autour d'une bande (world.hexes_and_distances),
    15 a 30 ms d'un bloc : en morceaux, le meme, dans le meme ordre."""
    world_a = make_filled_world(120, 60, Terrain.PLAINE, wrap_x=True)
    world_b = make_filled_world(120, 60, Terrain.PLAINE, wrap_x=True)
    h = offset_to_axial(30, 30)
    one = world_a.hexes_and_distances(h, 31)
    steps = world_b.hexes_and_distances_steps(h, 31)
    pieces = 0
    try:
        while True:
            next(steps)
            pieces += 1
    except StopIteration as stop:
        two = stop.value
    assert pieces > 1 and one == two


def test_inshore_is_the_same_without_hex_objects():
    """world.inshore_at sans objets Hex : les memes rivages que neighbors."""
    from src.kora.world import axial_to_offset
    world = make_filled_world(30, 20, Terrain.EAU, wrap_x=True)
    for col, row in ((5, 5), (6, 5), (0, 10), (29, 10), (12, 0), (12, 19)):
        world._terrains[row][col] = Terrain.PLAINE
    for row in range(world.height):
        for col in range(world.width):
            want = world._terrains[row][col] is Terrain.EAU and any(
                world._terrains[axial_to_offset(nb)[1]][axial_to_offset(nb)[0]] is not Terrain.EAU
                for nb in world.neighbors(offset_to_axial(col, row))
            )
            assert world.inshore_at(col, row) == want, (col, row)
