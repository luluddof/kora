"""LE JOUEUR TIENT LE TEMPS (2026-12-20 ; lui : « au final la pause par event
c'est juste frustrant, mieux vaut que les joueurs quand ça va vite fassent la
pause par eux-mêmes »).

Avec les reglages d'une partie neuve (conftest : reglages.json vide) :
  - des annees a la vitesse 5, des cartes a decider, une famine, rien a
    l'etude : le temps ne s'arrete jamais, aucune carte ne s'ouvre seule ; a
    leur echeance, le choix d'office se fait et le journal le dit ;
  - ouvrir une carte, une crise, un grand ecran n'arrete pas le temps ;
    Espace, 1 a 5 et les boutons de la barre marchent par-dessus ;
  - la pause du joueur : « En pause », sans cadre ni garde ; Espace relance
    du premier coup, toujours.
Les arrets que le joueur demande (Réglages) : test_pause_et_saison.py. Aucun
de ces essais ne depend de la vitesse de la machine : le temps attendu se
compte en semaines du jeu, pas en images."""

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest

from src.kora import app, events, objectifs, partie, partie_carte, render_menu, screens, situations, theme
from src.kora.render import Renderer
from src.kora.sim import new_game
from src.kora.types import Terrain
from src.kora.world import make_filled_world

W, H = 1536, 864
FAR = (700, 500)  # la souris sur la carte, loin des boutons
CARD = "loups"


@pytest.fixture(autouse=True)
def _mouse(monkeypatch):
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)


def _play(size=(W, H)):
    st = new_game(make_filled_world(40, 24, Terrain.VALLEE, wrap_x=True))
    pygame.init()
    renderer = Renderer(pygame.display.set_mode(size))
    play = partie.Play(renderer, None, app._start_view(st, partie_carte.first_player_band(st), *size))
    _frames(play)
    return st, play


def _frames(play, n=1):
    for _ in range(n):
        play.now += 1 / 60
        play._frame(1 / 60)


def _key(play, key, uni=""):
    play._on_event(pygame.event.Event(pygame.KEYDOWN, key=key, mod=0, unicode=uni, scancode=0))
    play._on_event(pygame.event.Event(pygame.KEYUP, key=key, mod=0, unicode=uni, scancode=0))
    _frames(play)


def _space(play):
    _key(play, pygame.K_SPACE, " ")


def _click(monkeypatch, play, rect):
    at = (rect[0] + rect[2] // 2, rect[1] + rect[3] // 2)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: at)
    play._on_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=at, button=1))
    play._on_event(pygame.event.Event(pygame.MOUSEBUTTONUP, pos=at, button=1))
    _frames(play)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)


def _fire(st, event_id=CARD):
    inst = events._new_instance(st, events.EVENTS[event_id], st.viewer, partie_carte.first_player_band(st))
    assert events.fire(st, inst)
    return inst


def _weeks(play, weeks, each=lambda: None, most=200_000):
    """`weeks` semaines de plus, le temps en marche ; `each` a chaque image.
    Faux des que le temps s'arrete (personne ne l'a arrete ici)."""
    st, goal = play.state, play.state.tick_count + weeks
    for _ in range(most):
        _frames(play)
        each()
        if st.clock.paused:
            return False
        if st.tick_count >= goal and not play.runner.busy:
            return True
    raise AssertionError(("les semaines ne passent plus", st.tick_count, goal))


def _free(play):
    """Rien d'un arret venu seul a l'ecran : ni cause, ni cadre, ni garde."""
    hits = play.renderer.hud_hits
    assert play.pause_why is None and play._guard_left() == 0.0 and not play.stop_told, (play.pause_why, play.stop_told)
    assert not hits.get("pause_why") and not hits.get("stop_frame"), (hits.get("pause_why"), hits.get("stop_frame"))


def test_years_at_speed_5_never_stop_by_themselves(monkeypatch):
    """Trois ans a la vitesse 5 sans rien toucher : des cartes du jeu et celles
    du test (une jamais ouverte, deux la meme semaine, plus qu'il n'en tient),
    une famine qui tue, un savoir possible et rien a l'etude. Le temps ne
    s'arrete JAMAIS, aucune carte ne s'ouvre seule, rien ne dit « Pause : » ;
    a l'echeance, le choix d'office se fait et le journal le dit."""
    st, play = _play()
    assert play.settings.pauses == dict.fromkeys(partie.PAUSE_PREFS, False), play.settings.pauses
    people = sum(b.population for b in st.bands.values() if b.tribe_id == st.viewer)
    fired, seen = [], {"faim": 0, "etude": 0, "cartes": 0}
    real = events.weekly

    def weekly(state):
        real(state)
        if state.tick_count in (4, 5, 5 + events.MAX_PENDING, 60) or 80 <= state.tick_count < 81 + events.MAX_PENDING:
            fired.append(_fire(state).uid)
        if 100 <= state.tick_count <= 112:
            # La faim tue (en janvier comme en juin) : plus de reserve.
            for band in state.bands.values():
                if band.tribe_id == state.viewer:
                    band.food = 0.0
                    band.famine_tick = state.tick_count

    monkeypatch.setattr(events, "weekly", weekly)

    def each():
        assert not st.clock.paused, (st.tick_count, play.pause_why)
        assert play.ui["event_open"] is None and play.card_to_open is None, ("une carte s'ouvre seule", st.tick_count)
        _free(play)
        mine = [b for b in st.bands.values() if b.tribe_id == st.viewer and b.population > 0]
        seen["faim"] += any(b.famine_tick >= st.tick_count - 1 for b in mine)
        seen["etude"] += objectifs.research_idle(st, st.viewer)
        seen["cartes"] = max(seen["cartes"], len(events.pending(st, st.viewer)))

    st.clock.set_speed(5)
    assert _weeks(play, 3 * 52, each)
    assert st.tick_count >= 156 and people > 0
    assert len(fired) >= 5 and seen["faim"] and seen["etude"] and seen["cartes"] >= 2, (len(fired), seen)
    left = {p.uid for p in events.pending(st, st.viewer)}
    assert not left & set(fired), "chacune s'est décidée d'office à son échéance"
    told = [e.text for e in st.log.entries if e.text.startswith("Décidé d'office (")]
    assert told, "le journal le dit"


def test_the_card_decided_without_him_is_told_once(monkeypatch):
    """Son delai passe, la carte se decide d'office : le journal le dit, une
    ligne et une seule pour elle, et le temps continue."""
    st, play = _play()
    inst = _fire(st)
    title = events.EVENTS[CARD].title
    st.clock.set_speed(5)
    assert _weeks(play, inst.deadline - st.tick_count + 2)
    assert events.find(st, inst.uid) is None
    told = [e.text for e in st.log.entries if e.text.startswith(f"Décidé d'office ({title})")]
    assert len(told) == 1, told


def test_his_own_pause_is_plain_and_space_resumes_at_once():
    """Sa pause : « En pause », aucun cadre, aucune garde ; Espace relance du
    premier coup, meme la semaine ou une carte vient d'arriver."""
    st, play = _play()
    st.clock.set_speed(5)
    for _ in range(4):
        _fire(st)
        assert _weeks(play, 1)
        _space(play)
        assert st.clock.paused
        _frames(play, 2)
        _free(play)
        assert play.renderer.hud_hits["pause_head"] == ("En pause", ""), play.renderer.hud_hits["pause_head"]
        _space(play)
        assert not st.clock.paused, "du premier coup"
    for speed, key in enumerate((pygame.K_1, pygame.K_2, pygame.K_3), start=1):
        _space(play)
        assert st.clock.paused
        _key(play, key, str(speed))
        assert not st.clock.paused and st.clock.speed == speed


def _open(play, uid, most=5000):
    """Le joueur ouvre la carte (E, un clic) : sa lecture se fait d'abord."""
    play.open_event(uid)
    for _ in range(most):
        if play.ui["event_open"] == uid:
            return
        _frames(play)
    raise AssertionError("la carte ne s'ouvre pas")


@pytest.mark.parametrize("card", (CARD, "louveteaux"))
def test_a_card_open_lets_the_time_run_and_obeys_space(monkeypatch, card):
    """La carte qu'il ouvre : le temps continue (sa lecture suit les semaines),
    Espace l'arrete et le relance du premier coup, 1 a 5 et les boutons de la
    barre marchent, la carte reste ouverte ; a son echeance elle se ferme,
    decidee d'office."""
    if card not in events.EVENTS:
        card = next(e.id for e in events.EVENTS.values() if e.scope == "band" and not e.special and e.id != CARD)
    st, play = _play()
    inst = _fire(st, card)
    st.clock.set_speed(5)
    _open(play, inst.uid)
    assert not st.clock.paused and play.pause_why is None
    assert _weeks(play, 3) and play.ui["event_open"] == inst.uid
    _space(play)
    assert st.clock.paused and play.ui["event_open"] == inst.uid
    _frames(play, 2)
    _free(play)
    said = play.renderer.event_hits["modal"]["deadline"]
    assert f"{inst.deadline - st.tick_count} semaine" in said, (said, inst.deadline - st.tick_count)
    _space(play)
    assert not st.clock.paused and play.ui["event_open"] == inst.uid, "Espace relance du premier coup"
    _key(play, pygame.K_2, "2")
    assert st.clock.speed == 2 and play.ui["event_open"] == inst.uid
    _click(monkeypatch, play, play.renderer.hud_hits["pause"])
    assert st.clock.paused and play.ui["event_open"] == inst.uid, "le bouton de la pause, la carte ouverte"
    _click(monkeypatch, play, play.renderer.hud_hits["speeds"][5])
    assert not st.clock.paused and st.clock.speed == 5 and play.ui["event_open"] == inst.uid
    assert _weeks(play, inst.deadline - st.tick_count + 1)
    assert play.ui["event_open"] is None and events.find(st, inst.uid) is None


def test_the_last_card_asked_is_the_one_that_opens():
    """Deux cartes a lire en morceaux, cliquees coup sur coup le temps en
    marche : la derniere demandee s'ouvre, l'autre non."""
    st, play = _play()
    first, second = _fire(st), _fire(st)
    if not events.reading_heavy(st, first):
        pytest.skip("une carte legere s'ouvre tout de suite")
    st.clock.set_speed(5)
    play.open_event(first.uid)
    _open(play, second.uid)
    assert play.ui["event_open"] == second.uid and play.card_asked is None


def test_closing_a_card_never_touches_the_time():
    """« Plus tard », Echap : le temps reste comme il etait, en marche ou
    arrete par le joueur."""
    st, play = _play()
    inst = _fire(st)
    st.clock.set_speed(3)
    _open(play, inst.uid)
    _key(play, pygame.K_ESCAPE)
    assert play.ui["event_open"] is None and not st.clock.paused
    _space(play)
    _open(play, inst.uid)
    _key(play, pygame.K_ESCAPE)
    assert play.ui["event_open"] is None and st.clock.paused and play.pause_why is None


def test_the_big_screens_and_a_crisis_let_the_time_run(monkeypatch):
    """L'arbre, les grands ecrans, la fenetre d'une crise : ouverts, le temps
    continue ; fermes, il continue ; Espace l'arrete et le relance."""
    st, play = _play()
    st.clock.set_speed(5)
    _key(play, pygame.K_t, "t")
    assert play.side_panel == "savoirs" and _weeks(play, 2), "l'arbre ouvert"
    _space(play)
    _free(play)
    assert st.clock.paused
    _space(play)
    assert not st.clock.paused
    _key(play, pygame.K_ESCAPE)
    _key(play, pygame.K_d, "d")
    assert screens.opened(play.ui).name == "decisions" and _weeks(play, 2), "les décisions ouvertes"
    _key(play, pygame.K_ESCAPE)
    assert not st.clock.paused
    while play.runner.busy:
        _frames(play)
    crisis = situations._start(st, situations.SPECS["gibier"], None, 0, [st.viewer], {})
    play.open_situation(crisis.uid)
    assert play.ui["situation_open"] == crisis.uid and not st.clock.paused and _weeks(play, 1), "une crise ouverte"
    _space(play)
    assert st.clock.paused and play.ui["situation_open"] == crisis.uid
    _free(play)
    _space(play)
    assert not st.clock.paused and play.ui["situation_open"] == crisis.uid
    _key(play, pygame.K_ESCAPE)
    assert play.ui["situation_open"] is None and not st.clock.paused


def test_the_settings_say_no_and_a_stop_turned_off_lets_go(monkeypatch):
    """Les Reglages d'une partie neuve : quatre lignes a « Non », un titre qui
    dit que c'est le defaut. Une remise a oui s'enregistre (PAUSE_ASKED) ;
    remise a non pendant son arret, l'etiquette n'est plus qu'une pause."""
    box: dict = {}
    monkeypatch.setattr(partie, "load_prefs", lambda: dict(box))
    monkeypatch.setattr(partie, "save_prefs", lambda prefs: (box.clear(), box.update(prefs)))
    st, play = _play()
    s = play.settings
    s.show()
    said = []
    real = theme.text
    monkeypatch.setattr(theme, "text", lambda screen, text, *a, **k: said.append(str(text)) or real(screen, text, *a, **k))
    _frames(play)
    assert any("non par défaut" in t for t in said), said
    assert s.pauses == dict.fromkeys(partie.PAUSE_PREFS, False)
    hits = play.renderer.settings_hits

    def press(key):
        x, y, w, h = hits[key]
        s.handle(play.renderer, pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=(x + w // 2, y + h // 2), button=1))

    press("pause_decision")
    assert s.pauses["decision"] and partie.pause_prefs() == {"decision": True, "famine": False, "ecran": False, "recherche": False}
    s.close()
    inst = _fire(st)
    st.clock.set_speed(5)
    assert not _weeks(play, 3), "l'arrêt demandé arrête"
    assert play.pause_why == ("decision", inst.uid)
    s.show()
    press("pause_decision")
    s.close()
    _frames(play, 2)
    _free(play)
    assert st.clock.paused and play.renderer.hud_hits["pause_head"] == ("En pause", "")
    _space(play)
    assert not st.clock.paused


def test_a_yes_of_an_older_version_does_not_stop_the_time():
    """reglages.json d'avant (les arrets etaient a oui par defaut) : un « oui »
    qu'elle y a laisse (enleve puis remis) ne vaut plus ; choisi depuis, oui."""
    old = {"pause_decision": True, "pause_ecran": True, "volume": 0.5}
    assert partie.pause_prefs(old) == dict.fromkeys(partie.PAUSE_PREFS, False)
    new = dict(old, **{partie.PAUSE_ASKED: True})
    assert partie.pause_prefs(new) == {"decision": True, "famine": False, "ecran": True, "recherche": False}


def test_every_row_of_the_settings_is_a_real_stop():
    """Les quatre lignes des Reglages : les quatre arrets, une fois chacun."""
    rows = [(kind, key) for key, kind, _title, _line in render_menu.PAUSE_ROWS]
    assert sorted(rows) == sorted(partie.PAUSE_PREFS.items())
