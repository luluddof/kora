"""LE JOUEUR TIENT LE TEMPS (2026-12-20 ; lui : « au final la pause par event
c'est juste frustrant, mieux vaut que les joueurs quand ça va vite fassent la
pause par eux-mêmes »).

Avec les reglages d'une partie neuve (conftest : reglages.json vide) :
  - des annees a la vitesse 5, des cartes a decider, une famine, rien a
    l'etude : le temps ne s'arrete jamais, aucune carte ne s'ouvre seule ; a
    leur echeance, le choix d'office se fait et le journal le dit ;
  - un grand ecran (l'arbre, les Decisions...) n'arrete pas le temps ;
  - la fenetre QU'IL OUVRE (une carte, une crise, la fondation) le tient tant
    qu'elle est ouverte, sans cadre ni garde ; fermee, ou la reponse donnee, il
    repart a sa vitesse ; sa pause d'avant reste une pause ; Espace et 1 a 5
    marchent par-dessus, et il garde alors la main ;
  - la pause du joueur : « En pause », sans cadre ni garde ; Espace relance
    du premier coup, toujours.
Les arrets que le joueur demande (Réglages) : test_pause_et_saison.py. Aucun
de ces essais ne depend de la vitesse de la machine : le temps attendu se
compte en semaines du jeu, pas en images."""

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from types import SimpleNamespace

import pygame
import pytest

from src.kora import app, events, objectifs, partie, partie_carte, render_menu, screens, situations, theme
from src.kora.render import Renderer
from src.kora.sim import new_game
from src.kora.types import Terrain
from src.kora.world import make_filled_world

# La planete n'est qu'un fond pour ces essais (conftest._planete_simple).
pytestmark = pytest.mark.planete_simple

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
            _frames(play, 2)
            return
        _frames(play)
    raise AssertionError("la carte ne s'ouvre pas")


def _held(play):
    """La fenetre tient le temps : « En pause », rien d'autre, et les images
    passent sans une semaine de plus."""
    at = play.state.tick_count
    _frames(play, 120)
    assert play.state.clock.paused and play.state.tick_count == at
    _free(play)
    assert play.renderer.hud_hits["pause_head"] == ("En pause", ""), play.renderer.hud_hits["pause_head"]


def _card(st):
    return _fire(st).uid


def _crisis(st):
    at = st.bands[partie_carte.first_player_band(st)].position
    return situations._start(st, situations.SPECS["gibier"], at, 9, [st.viewer], {"mean": 0.7}).uid


def _founder(st):
    return partie_carte.first_player_band(st)


# Les trois fenetres : (de quoi l'ouvrir, l'ouvrir, ce qui est ouvert).
WINDOWS = {
    "carte": (_card, _open, "event_open"),
    "crise": (_crisis, lambda play, uid: play.open_situation(uid), "situation_open"),
    "fondation": (_founder, lambda play, bid: play.open_found(bid), "found"),
}


@pytest.mark.parametrize("name", WINDOWS)
def test_the_window_he_opens_holds_the_time_until_he_closes_it(name):
    """La fenetre qu'il ouvre, a la vitesse 5 : le temps s'arrete tant qu'elle
    est ouverte, sans cadre ni etiquette d'un arret venu seul, et repart a la
    vitesse 5 quand il la ferme. Sa pause d'avant : elle reste."""
    make, show, key = WINDOWS[name]
    st, play = _play()
    st.clock.set_speed(5)
    assert _weeks(play, 1)
    what = make(st)
    show(play, what)
    assert play.ui[key] == what
    _held(play)
    _key(play, pygame.K_ESCAPE)
    assert play.ui[key] is None and not st.clock.paused and st.clock.speed == 5
    assert _weeks(play, 2), "le temps repart"
    _space(play)
    show(play, what)
    _held(play)
    _key(play, pygame.K_ESCAPE)
    assert play.ui[key] is None and st.clock.paused and play.pause_why is None, "sa pause reste une pause"
    _space(play)
    assert _weeks(play, 1)


@pytest.mark.parametrize("name", WINDOWS)
def test_he_takes_the_time_back_over_the_window(name):
    """Par-dessus la fenetre, Espace relance du premier coup et 1 a 5 choisissent
    la vitesse (la barre, sur une carte : ses choix ont les chiffres), elle
    reste ouverte ; il garde alors la main : la fermer ne
    touche plus au temps, ni en marche, ni s'il l'a arrete de nouveau."""
    make, show, key = WINDOWS[name]
    st, play = _play()
    what = make(st)

    def speed(n):
        if name == "carte":
            play.set_speed(n)
        else:
            _key(play, pygame.K_0 + n, str(n))

    st.clock.set_speed(5)
    show(play, what)
    _space(play)
    assert not st.clock.paused and play.ui[key] == what, "du premier coup"
    speed(2)
    assert not st.clock.paused and st.clock.speed == 2
    assert _weeks(play, 2) and play.ui[key] == what
    _key(play, pygame.K_ESCAPE)
    assert play.ui[key] is None and not st.clock.paused
    show(play, what)
    _space(play)
    _space(play)
    assert st.clock.paused and play.ui[key] == what
    _key(play, pygame.K_ESCAPE)
    assert play.ui[key] is None and st.clock.paused, "son dernier geste : la pause"
    show(play, what)
    speed(3)
    _key(play, pygame.K_ESCAPE)
    assert not st.clock.paused and st.clock.speed == 3


def test_on_a_card_a_number_is_its_choice():
    """Le testeur 1 de la 0.37 : les choix portent « 1. 2. 3. » ; il a appuye
    sur 1, et le temps est reparti a la vitesse 1 derriere la carte, qui s'est
    decidee d'office. Le chiffre prend le choix qui porte ce numero ; un
    chiffre sans choix, rien ; la carte repondue, le temps repart."""
    st, play = _play()
    st.clock.set_speed(5)
    uid = _card(st)
    _open(play, uid)
    n = len(play.renderer.event_hits["modal"]["options"])
    assert n < 5
    _key(play, pygame.K_5, "5")
    _frames(play, 5)
    assert play.ui["event_open"] == uid and st.clock.paused and events.find(st, uid) is not None
    _key(play, pygame.K_1, "1")
    for _ in range(5000):
        if events.find(st, uid) is None:
            break
        _frames(play)
    assert events.find(st, uid) is None and play.ui["event_open"] is None
    assert not st.clock.paused and st.clock.speed == 5
    assert "Décidé d'office" not in " ".join(e.text for e in st.log.entries)


def _choose(monkeypatch, play, uid):
    """Il clique le premier choix possible, jusqu'a la reponse appliquee."""
    opts = events.options_for(play.state, events.find(play.state, uid))
    i = next(i for i, opt in enumerate(opts) if not opt["blocked"])
    _click(monkeypatch, play, play.renderer.event_hits["modal"]["options"][i])
    for _ in range(5000):
        if events.find(play.state, uid) is None and play.ui["event_open"] is None:
            return
        _frames(play)
    raise AssertionError("la réponse ne s'applique pas")


def test_answering_a_card_gives_the_time_back(monkeypatch):
    """La reponse donnee, le temps repart a sa vitesse ; s'il etait en pause
    avant d'ouvrir, il y reste."""
    st, play = _play()
    uid = _card(st)
    st.clock.set_speed(4)
    _open(play, uid)
    _held(play)
    _choose(monkeypatch, play, uid)
    assert not st.clock.paused and st.clock.speed == 4 and _weeks(play, 1)
    uid = _card(st)
    _space(play)
    _open(play, uid)
    _choose(monkeypatch, play, uid)
    assert st.clock.paused and play.pause_why is None


def test_seeing_the_place_keeps_the_time_held(monkeypatch):
    """« Voir » range la carte et montre le lieu : il regarde pour repondre, le
    temps reste tenu ; la carte rouverte puis fermee, il repart."""
    st, play = _play()
    uid = _card(st)
    st.clock.set_speed(5)
    _open(play, uid)
    _click(monkeypatch, play, play.renderer.event_hits["modal"]["see"])
    assert play.ui["event_open"] is None and events.find(st, uid) is not None
    _held(play)
    _open(play, uid)
    _key(play, pygame.K_ESCAPE)
    assert play.ui["event_open"] is None and not st.clock.paused and _weeks(play, 1)


@pytest.mark.parametrize("card", (CARD, "louveteaux"))
def test_the_time_may_run_under_a_card_until_its_deadline(card):
    """Il relance le temps par-dessus une carte : elle suit les semaines (son
    delai), et se ferme a son echeance, decidee d'office ; le temps court."""
    st, play = _play()
    inst = _fire(st, card)
    st.clock.set_speed(5)
    _open(play, inst.uid)
    _space(play)
    assert _weeks(play, 3) and play.ui["event_open"] == inst.uid
    _space(play)
    _frames(play, 2)
    said = play.renderer.event_hits["modal"]["deadline"]
    assert f"{inst.deadline - st.tick_count} semaine" in said, (said, inst.deadline - st.tick_count)
    _space(play)
    assert _weeks(play, inst.deadline - st.tick_count + 1)
    assert play.ui["event_open"] is None and events.find(st, inst.uid) is None


def test_the_last_card_asked_is_the_one_that_opens():
    """Deux cartes demandees coup sur coup le temps en marche (leur lecture en
    morceaux se fait d'abord) : la derniere s'ouvre, l'autre non ; fermee, le
    temps repart (le second appui ne prend pas l'arret du premier pour une
    pause du joueur)."""
    st, play = _play()
    first, second = _fire(st), _fire(st)
    assert events.reading_heavy(st, first), "une carte qui cherche des marches promises"
    st.clock.set_speed(5)
    play.open_event(first.uid)
    assert st.clock.paused and play.ui["event_open"] is None and play.card_to_open == first.uid
    _open(play, second.uid)
    assert play.card_to_open is None
    _held(play)
    _key(play, pygame.K_ESCAPE)
    assert play.ui["event_open"] is None and not st.clock.paused


def test_a_card_gone_before_it_opens_lets_the_time_go(monkeypatch):
    """La carte demandee n'est plus la avant que sa lecture soit faite : rien
    ne s'ouvre, et le temps n'est plus tenu. (L'horloge des calculs faits
    d'avance est celle de l'essai, arretee : sur une machine chargee, les
    autres calculs prenaient tout le temps des deux images ; 2026-12-25.)"""
    monkeypatch.setattr(partie, "time", SimpleNamespace(perf_counter=lambda: 0.0))
    st, play = _play()
    inst = _fire(st)
    assert events.reading_heavy(st, inst)
    st.clock.set_speed(5)
    play.open_event(inst.uid)
    st.events.pending.remove(inst)
    assert events.find(st, inst.uid) is None
    _frames(play, 2)
    assert play.ui["event_open"] is None and play.card_to_open is None and not st.clock.paused


def test_the_big_screens_let_the_time_run():
    """L'arbre, les grands ecrans : ouverts, le temps continue ; fermes, il
    continue ; Espace l'arrete et le relance."""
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
