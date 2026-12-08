"""La pause qui vient seule et la saison de la bande (2026-12-08, troisieme
tour du chantier "le temps et les gestes" ; le joueur a dit oui aux deux).

  - En solo, le temps s'arrete a la fin de la semaine ou arrive une carte a
    decider, ou ou COMMENCE une famine (pas chaque semaine ou elle dure),
    comme dans les jeux Paradox ; l'etiquette de la barre dit pourquoi
    ("Pause : une décision", "Pause : famine") et Espace relance. Une carte
    deja vue n'arrete plus le temps (le joueur relance, la carte encore la :
    pas de boucle). Chaque sorte a son reglage (la fenetre des Reglages,
    enregistre dans reglages.json). Jamais en multijoueur, jamais pour un
    combat.
  - La barre du haut dit la saison LA OU EST la bande (la choisie, sinon
    celle du chef ; la meme que sa fiche), l'annee et la semaine ; sans
    bande, celle du calendrier. Une bulle l'explique ; un clic y mene. Le
    sud a les memes saisons que le nord (la saison part des poles ou de
    l'equateur : World.seed_season) ; la ligne du calendrier dit, a
    l'ecran, d'ou elle part ; quand elle gagne la bande, une nouvelle le dit.
Le quatrieme tour (2026-12-08, un testeur qui ne connait pas le code a joue
le troisieme) :
  - en pause, les nouvelles ne vieillissent pas ; un clic sur l'etiquette
    mene a la cause (la carte s'ouvre, la camera va sur la bande affamee) ;
  - un clic la ou une nouvelle, une carte, le menu etaient montres il y a
    moins de GHOST_CLICK secondes ne donne pas d'ordre ;
  - une pause de famine par EPISODE du peuple (pas une par clan) ;
  - repondre a la carte qui a arrete le temps le relance (une pause du
    joueur reste) ; le bouton du menu dit ce qu'il fait ;
  - Espace, un bouton, une vitesse juste apres une pause venue seule
    (RESUME_GUARD) : sans effet, la ligne "Espace : reprendre" s'eteint ;
  - le panneau Decisions dit la saison de la barre ; "3 semaines" ne se
    pose jamais sous l'interface ; un savoir a portee se dit tout de suite ;
    une partie neuve dit ce qu'elle prepare.
Verifie par la vraie boucle (Play._frame, sim.TickRunner), sur ce qui est
dessine."""

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from types import SimpleNamespace

import pygame

from src.kora import app, events, layout, partie, partie_carte, render_menu, tech, theme
from src.kora.bands import set_goto, split_band
from src.kora.gamestate import note_all
from src.kora.log import LogKind
from src.kora.render import SEASON_FR, Renderer, band_who_fr
from src.kora.sim import new_game
from src.kora.types import Season, Terrain
from src.kora.world import axial_to_offset, make_filled_world, offset_to_axial

W, H = 1536, 864
FAR = (700, 500)  # la souris sur la carte, loin des boutons


def _prefs(monkeypatch, start=None):
    """reglages.json en memoire (jamais celui du joueur)."""
    box = dict(start or {})
    monkeypatch.setattr(partie, "load_prefs", lambda: dict(box))
    monkeypatch.setattr(partie, "save_prefs", lambda prefs: box.clear() or box.update(prefs))
    return box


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


def _space(play):
    play._on_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE, mod=0, unicode=" ", scancode=0))
    play._on_event(pygame.event.Event(pygame.KEYUP, key=pygame.K_SPACE, mod=0, unicode=" ", scancode=0))
    _frames(play)


def _wait(play, seconds=None):
    """Le temps reel passe (Play.now), le jeu arrete : par defaut un peu
    plus que RESUME_GUARD et GHOST_CLICK."""
    if seconds is None:
        seconds = max(partie.RESUME_GUARD, partie.GHOST_CLICK) + 0.1
    end = play.now + seconds
    while play.now < end:
        play.now += 0.1
        play._frame(0.1)


def _click(monkeypatch, play, at):
    """Un clic gauche a cet endroit, par la vraie boucle (la souris y est)."""
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: at)
    play._on_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=at, button=1))
    play._on_event(pygame.event.Event(pygame.MOUSEBUTTONUP, pos=at, button=1))
    _frames(play)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)


def _key(play, key):
    play._on_event(pygame.event.Event(pygame.KEYDOWN, key=key, mod=0, unicode="", scancode=0))
    play._on_event(pygame.event.Event(pygame.KEYUP, key=key, mod=0, unicode="", scancode=0))
    _frames(play)


def _map_clicks(monkeypatch, play):
    """Les clics qui arrivent a la carte (Play.click_map : un ordre de
    marche, un choix de bande)."""
    seen, real = [], play.click_map

    def spy(mx, my, shift=False):
        seen.append((mx, my))
        return real(mx, my, shift)

    monkeypatch.setattr(play, "click_map", spy)
    return seen


def _center(rect):
    return rect[0] + rect[2] // 2, rect[1] + rect[3] // 2


def _run(play, weeks, speed=5, most=4000):
    """Le temps a cette vitesse jusqu'a `weeks` semaines de plus, ou jusqu'a
    ce qu'il s'arrete ; rend les semaines faites."""
    st = play.state
    start = st.tick_count
    st.clock.set_speed(speed)
    for _ in range(most):
        _frames(play)
        if st.clock.paused or st.tick_count >= start + weeks:
            break
    return st.tick_count - start


def _quiet(monkeypatch, st):
    """Sans les evenements tires au sort ni les rencontres ("etrangers") :
    seules arrivent les cartes du test (TEST_CARD)."""
    from src.kora import systems
    monkeypatch.setitem(systems._FN, "events.monthly", lambda state: None)
    monkeypatch.setitem(systems._STEPS, "events.monthly", None)
    events._book(st).pending.clear()
    real = events.fire

    def fire(state, inst):
        tribe = state.tribes.get(inst.tribe_id)
        if tribe is not None and tribe.is_player and inst.event_id != TEST_CARD:
            return False
        return real(state, inst)

    monkeypatch.setattr(events, "fire", fire)


TEST_CARD = "loups"


def _card_at(monkeypatch, st, week, event_id="loups"):
    """Une carte a decider arrive pendant la semaine qui finit a ce tick_count
    (events.weekly passe apres le tick_count += 1 de la semaine)."""
    real = events.weekly
    fired = []

    def weekly(state):
        real(state)
        if state.tick_count == week and not fired:
            ev = events.EVENTS[event_id]
            inst = events._new_instance(state, ev, state.viewer, partie_carte.first_player_band(state))
            assert events.fire(state, inst)
            fired.append(inst.uid)

    monkeypatch.setattr(events, "weekly", weekly)
    return fired


def _valley():
    return new_game(make_filled_world(40, 24, Terrain.VALLEE, wrap_x=True))


# --- la pause qui vient seule ---------------------------------------------------------


def test_time_stops_at_the_end_of_the_week_a_card_arrives_and_says_why(monkeypatch):
    """Vitesse 5 : la carte arrive pendant la semaine 3 ; le temps s'arrete a
    la fin de CETTE semaine (aucune autre ne commence), l'etiquette dit
    "Pause : une décision" et sa bulle dit quoi faire. Espace au meme
    instant (moins de RESUME_GUARD) ne la defait pas ; un clic sur
    l'etiquette ouvre la carte. Espace relance ; la carte attend toujours,
    le temps ne s'arrete plus pour elle (pas de boucle), et la carte se
    decide d'office a son echeance."""
    _prefs(monkeypatch)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st = _valley()
    _quiet(monkeypatch, st)
    fired = _card_at(monkeypatch, st, 3)
    play = _play(st)
    done = _run(play, 30)
    assert fired and st.clock.paused, "le temps s'arrête seul"
    assert st.tick_count == 3 and done == 3, ("la fin de la semaine de la carte, pas une de plus", st.tick_count)
    _frames(play, 2)
    hud = play.renderer.hud_hits
    assert hud.get("pause_why") == "une décision" and "pause_tag" in hud
    # Espace au meme instant : sans effet (il appuyait en meme temps et
    # defaisait la pause sans l'avoir vue).
    assert play.renderer.pause_held
    _space(play)
    assert st.clock.paused and play.pause_why == ("decision", fired[0]), "Espace au même instant ne défait pas la pause"
    x, y, w, h = hud["pause_tag"]
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: (x + w // 2, y + h // 2))
    _frames(play, 2)
    said = [line for _rect, lines in theme.tips_seen() for line in lines]
    assert any("carte à décider" in s for s in said) and any("Réglages" in s for s in said), said
    assert any(s.startswith("Clic ici : la carte s'ouvre") for s in said), said
    assert not any("en bas à droite" in s for s in said), "la bulle ne renvoie pas à ce qui peut s'effacer"
    # Un clic sur l'etiquette ouvre la carte (sa cause) ; le temps reste
    # arrete, la carte ouverte prend les touches. Il la referme sans
    # repondre (Echap), puis relance.
    _click(monkeypatch, play, (x + w // 2, y + h // 2))
    assert play.ui["event_open"] == fired[0] and st.clock.paused
    # La souris toujours sur l'etiquette : sa bulle ne passe pas sur la carte
    # ouverte (la fenetre voile la barre).
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: (x + w // 2, y + h // 2))
    _frames(play, 2)
    said = [line for _rect, lines in theme.tips_seen() for line in lines]
    assert not any("Le temps s'est arrêté" in s for s in said), said
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    _space(play)
    assert st.clock.paused and play.ui["event_open"] == fired[0]
    play._on_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE, mod=0, unicode="", scancode=0))
    _frames(play)
    assert play.ui["event_open"] is None and st.clock.paused, "fermer la carte ne relance pas : c'était la pause qui vient seule"
    _wait(play)
    assert not play.renderer.pause_held
    _space(play)
    assert not st.clock.paused and events.find(st, fired[0]) is not None, "la carte attend encore"
    deadline = events.find(st, fired[0]).deadline
    done = _run(play, deadline - st.tick_count + 2)
    assert not st.clock.paused, ("la même carte n'arrête plus le temps", st.tick_count)
    assert events.find(st, fired[0]) is None, "à son échéance, elle s'est décidée d'office"


def test_a_famine_stops_time_once_per_episode_of_the_people(monkeypatch):
    """Un desert, la reserve vide : on meurt de faim des la premiere semaine.
    Le temps s'arrete ("Pause : famine") ; un clic sur l'etiquette mene a la
    bande (choisie, la camera y va), le temps reste arrete. Relance, la
    famine dure sans l'arreter de nouveau ; le clan qu'il scinde pour le
    sauver, affame lui aussi, ne l'arrete pas ; un clan affame quatre
    semaines apres la fin de la faim non plus (le meme episode du peuple :
    2026-12-08, quatrieme tour, quatre pauses en un an). Le peuple nourri
    FAMINE_PAUSE_GAP semaines et plus, puis un clan affame : un nouvel
    episode, le temps s'arrete encore, et l'etiquette mene a CE clan."""
    _prefs(monkeypatch)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st = new_game(make_filled_world(40, 24, Terrain.DESERT, wrap_x=True))
    _quiet(monkeypatch, st)
    monkeypatch.setattr(events, "weekly", lambda state: None)
    band = st.bands[partie_carte.first_player_band(st)]
    band.stock = 0.0
    play = _play(st)
    _run(play, 10)
    assert st.clock.paused and band.famine_tick == st.tick_count - 1, (st.tick_count, band.famine_tick)
    _frames(play, 2)
    hud = play.renderer.hud_hits
    assert hud.get("pause_why") == "famine"
    # Sa bulle dit QUELLE bande a faim, et que le clic y mene.
    x, y, w, h = hud["pause_tag"]
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: (x + w // 2, y + h // 2))
    _frames(play, 2)
    said = [line for _rect, lines in theme.tips_seen() for line in lines]
    who = band_who_fr(st, band)
    assert who != "Une de vos bandes" and any(f"{who} meurt de faim. Clic ici : la caméra y va." in s for s in said), (who, said)
    # Le clic mene a la bande ; le temps reste arrete.
    play.selected = None
    _click(monkeypatch, play, (x + w // 2, y + h // 2))
    assert play.selected == band.id and st.clock.paused
    _wait(play)
    _space(play)
    assert not st.clock.paused
    start = band.famine_tick
    _run(play, 3)
    assert not st.clock.paused and band.famine_tick > start, "elle dure, le temps passe"
    # Il scinde le clan pour le sauver : l'autre a faim aussi, meme episode.
    nid = split_band(st, band.id)
    assert nid is not None
    other = st.bands[nid]
    other.stock = 0.0
    assert _run(play, 3) == 3 and not st.clock.paused and other.famine_tick >= st.tick_count - 1, "le clan scindé : pas de pause"
    # Les deux nourris ; quatre semaines plus tard, l'autre clan a faim : le
    # meme episode (moins de FAMINE_PAUSE_GAP semaines sans faim).
    band.stock = other.stock = 10_000.0
    assert _run(play, 4) == 4 and not st.clock.paused
    other.stock = 0.0
    assert _run(play, 3) == 3 and not st.clock.paused and other.famine_tick >= st.tick_count - 1, "un autre clan, même épisode : pas de pause"
    # Nourris : plus aucune faim pendant plus de FAMINE_PAUSE_GAP semaines.
    other.stock = 10_000.0
    last = max(band.famine_tick, other.famine_tick)
    _run(play, partie.FAMINE_PAUSE_GAP + 2)
    assert not st.clock.paused and max(band.famine_tick, other.famine_tick) == last
    other.stock = 0.0
    _run(play, 10)
    assert st.clock.paused and other.famine_tick > last, "une nouvelle famine arrête le temps"
    assert play.pause_why == ("famine", nid)
    play.selected = None
    play.pause_tag_click()
    assert play.selected == nid and st.clock.paused, "l'étiquette mène au clan qui a faim"


def test_the_settings_take_the_pauses_away_and_remember(monkeypatch):
    """La fenetre des Reglages : "Une carte à décider arrive : Pause : oui" ;
    un clic -> "non", enregistre dans reglages.json ; la carte arrive alors
    sans arreter le temps. La famine, elle, garde son reglage."""
    box = _prefs(monkeypatch)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st = _valley()
    _quiet(monkeypatch, st)
    fired = _card_at(monkeypatch, st, 2)
    play = _play(st)
    s = play.settings
    s.show()
    _frames(play)
    lay = play.renderer.settings_hits
    x, y, w, h = lay["pause_decision"]
    s.handle(play.renderer, pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=(x + w // 2, y + h // 2), button=1))
    assert box["pause_decision"] is False and s.pauses == {"decision": False, "famine": True}
    assert partie.pause_prefs() == {"decision": False, "famine": True}, "relu du fichier"
    s.close()
    _run(play, 8)
    assert fired and not st.clock.paused and st.tick_count >= 8, "la carte est là, le temps passe"
    # Le menu titre (une autre fenetre des Reglages) relit le fichier.
    other = partie.Settings(play.director)
    other.show()
    assert other.pauses["decision"] is False


def test_no_pause_comes_alone_in_multiplayer_nor_when_already_paused(monkeypatch):
    """En multijoueur, l'hote tient le temps et la pause arrete tout le
    monde : rien ne s'arrete seul (la semaine finie ne fait rien). Deja en
    pause (le joueur, une carte ouverte) : l'etiquette ne change pas."""
    _prefs(monkeypatch)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st = _valley()
    _quiet(monkeypatch, st)
    play = _play(st)
    ev = events.EVENTS["loups"]
    inst = events._new_instance(st, ev, st.viewer, partie_carte.first_player_band(st))
    assert events.fire(st, inst)
    st.clock.paused = False
    play.mp = SimpleNamespace()
    play._week_done()
    assert not st.clock.paused and play.pause_why is None
    play.mp = None
    st.clock.paused = True
    inst2 = events._new_instance(st, ev, st.viewer, partie_carte.first_player_band(st))
    assert events.fire(st, inst2)
    play._week_done()
    assert play.pause_why is None, "déjà en pause : ce n'est pas elle qui l'a arrêté"


def _answer(monkeypatch, play, uid):
    """Repondre a une carte par sa fenetre : la premiere reponse permise."""
    play.open_event(uid)
    _frames(play)
    inst = events.find(play.state, uid)
    opts = events.options_for(play.state, inst)
    index = next(i for i, o in enumerate(opts) if not o["blocked"])
    _click(monkeypatch, play, _center(play.renderer.event_hits["modal"]["options"][index]))
    _frames(play)


def test_answering_the_card_that_stopped_time_starts_it_again(monkeypatch):
    """La carte qui a arrete le temps est decidee (par la vraie fenetre : un
    clic sur l'etiquette l'ouvre, un clic sur une reponse) : le temps
    repart, a sa vitesse, et l'etiquette s'en va (2026-12-08, quatrieme
    tour : le temps restait arrete, l'etiquette disait encore "Pause")."""
    _prefs(monkeypatch)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st = _valley()
    _quiet(monkeypatch, st)
    fired = _card_at(monkeypatch, st, 1)
    play = _play(st)
    _run(play, 10, speed=3)
    _frames(play)
    assert play.renderer.hud_hits.get("pause_why") == "une décision"
    _click(monkeypatch, play, _center(play.renderer.hud_hits["pause_tag"]))
    assert play.ui["event_open"] == fired[0]
    inst = events.find(st, fired[0])
    opts = events.options_for(st, inst)
    index = next(i for i, o in enumerate(opts) if not o["blocked"])
    _click(monkeypatch, play, _center(play.renderer.event_hits["modal"]["options"][index]))
    _frames(play)
    assert events.find(st, fired[0]) is None and play.ui["event_open"] is None
    assert not st.clock.paused and st.clock.speed == 3, "répondre relance le temps"
    assert "pause_tag" not in play.renderer.hud_hits and play.pause_why is None


def test_two_cards_keep_the_pause_and_a_pause_of_the_player_stays(monkeypatch):
    """Deux cartes la meme semaine : la premiere decidee, la pause reste
    pour la seconde ("Pause : une décision") ; la seconde decidee, le temps
    repart. Le joueur arrete le temps lui-meme et decide une carte : son
    arret reste."""
    _prefs(monkeypatch)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st = _valley()
    _quiet(monkeypatch, st)
    real = events.weekly
    fired = []

    def weekly(state):
        real(state)
        if state.tick_count == 2 and not fired:
            for _ in range(2):
                inst = events._new_instance(state, events.EVENTS[TEST_CARD], state.viewer, partie_carte.first_player_band(state))
                assert events.fire(state, inst)
                fired.append(inst.uid)

    monkeypatch.setattr(events, "weekly", weekly)
    play = _play(st)
    _run(play, 10, speed=2)
    assert st.clock.paused and len(fired) == 2
    first, second = sorted(fired, key=lambda u: u != play.pause_why[1])
    _answer(monkeypatch, play, first)
    assert events.find(st, first) is None and st.clock.paused, "une autre carte attend : la pause reste"
    assert play.renderer.hud_hits.get("pause_why") == "une décision" and play.pause_why == ("decision", second)
    _answer(monkeypatch, play, second)
    assert not st.clock.paused and st.clock.speed == 2
    # Le joueur arrete le temps ; une carte vient (un ordre) ; il la decide.
    _wait(play)
    _space(play)
    assert st.clock.paused and play.pause_why is None
    inst = events._new_instance(st, events.EVENTS[TEST_CARD], st.viewer, partie_carte.first_player_band(st))
    assert events.fire(st, inst)
    _frames(play)
    _answer(monkeypatch, play, inst.uid)
    assert events.find(st, inst.uid) is None and st.clock.paused, "son arrêt à lui reste"


def test_a_new_game_and_a_loaded_one_do_not_stop_at_once(monkeypatch):
    """Une partie chargee avec une carte qui attend deja et une bande qui a
    faim : rien ne s'arrete au premier pas (deja vues)."""
    _prefs(monkeypatch)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st = _valley()
    _quiet(monkeypatch, st)
    monkeypatch.setattr(events, "weekly", lambda state: None)
    ev = events.EVENTS["loups"]
    assert events.fire(st, events._new_instance(st, ev, st.viewer, partie_carte.first_player_band(st)))
    play = _play(st)
    assert _run(play, 3) == 3 and not st.clock.paused


def test_a_card_that_comes_while_paused_does_not_stop_time_later(monkeypatch):
    """Le temps arrete, une carte vient (un ordre, une decision du joueur) :
    il l'a vue venir ; relance, le temps ne s'arrete pas pour elle a la fin
    de la semaine."""
    _prefs(monkeypatch)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st = _valley()
    _quiet(monkeypatch, st)
    monkeypatch.setattr(events, "weekly", lambda state: None)
    play = _play(st)
    assert st.clock.paused
    ev = events.EVENTS[TEST_CARD]
    assert events.fire(st, events._new_instance(st, ev, st.viewer, partie_carte.first_player_band(st)))
    _frames(play)
    assert _run(play, 3) == 3 and not st.clock.paused


def test_the_tutorial_is_not_blocked_by_a_pause_that_comes_alone(monkeypatch):
    """Le tutoriel, l'etape "Le temps" (lancer le temps, deux semaines) : une
    carte arrive pendant ces deux semaines, le temps s'arrete et le dit ;
    Espace relance, l'etape se fait, et Suivant la passe (2026-12-08,
    cinquieme tour : la fiche attend le clic du joueur)."""
    from src.kora import tutoriel
    _prefs(monkeypatch)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st = _valley()
    _quiet(monkeypatch, st)
    fired = _card_at(monkeypatch, st, 1)
    pygame.init()
    renderer = Renderer(pygame.display.set_mode((W, H)))
    boot = app._start_view(st, partie_carte.first_player_band(st), W, H)
    play = partie.Play(renderer, None, boot, tuto=True)
    tutoriel.guide_open(play, next(i for i, s in enumerate(tutoriel.STEPS) if s.key == "temps"))
    _frames(play, 2)
    _space(play)
    stops, was = 0, False
    for _ in range(400):
        _frames(play)
        # Les deux semaines passees, le tutoriel arrete lui-meme le temps
        # des le « C'est fait » (tutoriel._hold_time) : ce n'est pas la carte.
        if tutoriel.current(play.ui).key != "temps" or tutoriel.doing(play.ui) == "fait":
            break
        held = st.clock.paused and play.pause_why is not None
        # Espace attend un instant apres la pause (RESUME_GUARD) : on compte
        # les pauses, pas les appuis.
        stops += held and not was
        was = held
        if held:
            _space(play)
    assert fired and stops == 1, (fired, stops)
    _frames(play, 120)
    assert tutoriel.current(play.ui).key == "temps" and tutoriel.doing(play.ui) == "fait"
    _click(monkeypatch, play, _center(play.renderer.tuto_hits["next"]))
    assert tutoriel.current(play.ui).key == "manger"
    # L'etape a lire qui suit arrete le temps, et la barre le dit
    # (tutoriel._hold_time, 2026-12-08, troisieme tour).
    assert st.clock.paused and play.pause_why == ("tutoriel", None)


def test_at_speed_5_the_news_of_a_finished_week_come_at_once(monkeypatch):
    """Sa partie, vitesse 5 : la semaine suivante commence le plus souvent
    dans l'image ou la precedente finit ; l'ecran ne dessinait presque jamais
    entre deux semaines, et les nouvelles du journal (gardees pour "entre
    deux semaines") arrivaient jusqu'a dix semaines en retard. Ici, des
    semaines en morceaux (un budget de calcul minuscule) : la nouvelle de
    l'ete qui commence (semaine 14) arrive a la fin de sa semaine ; la date
    de la barre est celle de la semaine finie."""
    from src.kora import sim
    from src.kora.render import hud_date
    _prefs(monkeypatch, {"pause_decision": False, "pause_famine": False})
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st = _valley()
    _quiet(monkeypatch, st)
    for _ in range(11):
        sim.tick(st)
    play = _play(st)
    monkeypatch.setattr(play.runner, "budget", lambda dt, spent=None: 0.0005)
    # La date de chaque semaine finie (a la fin de la semaine : on_week). Au
    # milieu d'une semaine, l'horloge avance a un morceau donne (pas au
    # premier) : la date montree est celle de la derniere semaine FINIE, que
    # l'horloge ait deja avance ou pas (machine chargee : des morceaux plus
    # petits, une image avant que l'horloge n'avance).
    finished = [(st.clock.year, st.clock.week)]
    week_done = play.runner.on_week

    def spy():
        week_done()
        finished.append((st.clock.year, st.clock.week))

    play.runner.on_week = spy
    st.clock.set_speed(5)
    frames = between = ahead = 0
    seen_at = None
    for _ in range(3000):
        if "_mid_step" not in st.__dict__:
            between += 1
        frames += 1
        _frames(play)
        if "_mid_step" in st.__dict__:
            # La date dessinee au milieu d'une semaine : celle de la semaine finie.
            assert hud_date(st)[:2] == finished[-1], (hud_date(st), finished[-1], st.clock.week)
            ahead += (st.clock.year, st.clock.week) != finished[-1]
        if seen_at is None and any(t["text"].startswith("L'été commence") for t in play.toasts):
            seen_at = st.tick_count
        if st.tick_count >= 20:
            break
    assert between < frames * 0.5, ("des semaines en morceaux, peu d'images entre deux", between, frames)
    assert ahead > 0, "des images où l'horloge a déjà avancé : la barre garde la semaine finie"
    assert seen_at is not None and seen_at <= 14, seen_at


def test_in_pause_the_news_wait(monkeypatch):
    """EN PAUSE, LES NOUVELLES NE VIEILLISSENT PAS (2026-12-08, quatrieme
    tour : elles s'effacaient en moins de dix secondes, temps arrete, et la
    bulle de "Pause : famine" y renvoyait). Une minute en pause, puis le
    menu (Echap, il tient le temps) : la nouvelle du journal est toujours
    dessinee ; le temps relance, elle s'en va a son heure. La reponse a un
    geste ("Partie sauvegardée.") vieillit, elle."""
    _prefs(monkeypatch)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st = _valley()
    _quiet(monkeypatch, st)
    monkeypatch.setattr(events, "weekly", lambda state: None)
    play = _play(st)
    assert st.clock.paused
    note_all(st, LogKind.DECOUVERTE, "Une source chaude, au pied du rocher.")
    play.toast("Partie sauvegardée.")
    _frames(play)

    def drawn():
        return [t["text"] for _r, t, _l in play.renderer.toast_rects]

    assert any("source chaude" in s for s in drawn()) and "Partie sauvegardée." in drawn()
    _wait(play, 60)
    assert any("source chaude" in s for s in drawn()), "une minute en pause : elle est toujours là"
    assert "Partie sauvegardée." not in drawn(), "la réponse à un geste s'en va"
    play.selected = None
    _key(play, pygame.K_ESCAPE)
    assert play.menu_open
    _wait(play, 30)
    _key(play, pygame.K_ESCAPE)
    assert not play.menu_open and any("source chaude" in s for s in drawn())
    _wait(play)
    _space(play)
    assert not st.clock.paused
    _wait(play, partie.TOAST_LIFE + 0.5)
    assert not any("source chaude" in s for s in drawn()), "le temps relancé, elle s'en va"


def _tag_line_glow(play):
    """L'eclat de la ligne du dessous de l'etiquette ("Espace : reprendre"),
    tel qu'il est dessine : le pixel le plus clair (lin, vive ; cendre,
    eteinte)."""
    x, y, w, h = play.renderer.hud_hits["pause_tag"]
    return max(
        sum(tuple(play.renderer.screen.get_at((px, py)))[:3])
        for px in range(x + 14, x + w - 4) for py in range(y + 19, y + h - 1)
    )


def test_space_a_button_or_a_speed_right_after_a_pause_that_came_alone_wait(monkeypatch):
    """Juste apres une pause venue seule (moins de RESUME_GUARD) : Espace, le
    bouton de la pause et un clic sur une vitesse ne relancent pas le temps
    (2026-12-08, quatrieme tour : il appuyait au meme moment et la defaisait
    sans l'avoir vue) ; la vitesse choisie est gardee. La ligne "Espace :
    reprendre" est eteinte, puis vive : Espace relance a la vitesse choisie."""
    _prefs(monkeypatch)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st = _valley()
    _quiet(monkeypatch, st)
    _card_at(monkeypatch, st, 2)
    play = _play(st)
    _run(play, 10, speed=5)
    assert st.clock.paused and play.pause_why is not None
    _frames(play)
    dim = _tag_line_glow(play)
    assert dim <= sum(theme.C.cendre), dim
    _space(play)
    assert st.clock.paused
    hud = play.renderer.hud_hits
    _click(monkeypatch, play, _center(hud["speeds"][3]))
    assert st.clock.paused and st.clock.speed == 3, "la vitesse est gardée, le temps reste arrêté"
    _click(monkeypatch, play, _center(hud["pause"]))
    assert st.clock.paused
    _wait(play)
    lit = _tag_line_glow(play)
    assert lit > dim * 1.15, ("la ligne se rallume", dim, lit)
    _space(play)
    assert not st.clock.paused and st.clock.speed == 3


def test_a_click_where_a_news_just_vanished_gives_no_order(monkeypatch):
    """UN CLIC SUR CE QUI VIENT DE DISPARAITRE (2026-12-08, quatrieme tour :
    il cliquait une nouvelle qui s'effacait, le clic tombait sur la carte et
    la bande choisie partait pour quatre semaines). La ou une nouvelle etait
    dessinee il y a moins de GHOST_CLICK secondes, le clic ne va pas a la
    carte (ni ordre ni choix) ; un peu plus tard, si."""
    _prefs(monkeypatch)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st = _valley()
    _quiet(monkeypatch, st)
    play = _play(st)
    band = st.bands[play.selected]
    note_all(st, LogKind.DECOUVERTE, "Une source chaude, au pied du rocher.")
    _frames(play)
    rect = next(r for r, t, _l in play.renderer.toast_rects if "source chaude" in t["text"])
    at = _center(rect)
    clicks = _map_clicks(monkeypatch, play)
    play.toasts.clear()
    _frames(play)
    assert not play.renderer.toast_rects and not play.renderer.covered(*at)
    _click(monkeypatch, play, at)
    assert not clicks and not band.path and play.selected == band.id, "la nouvelle effacée : pas d'ordre"
    # Le clic droit non plus (attaquer ce qui est dessous).
    play._on_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=at, button=3))
    assert play.right_press["target"] is None
    play._on_event(pygame.event.Event(pygame.MOUSEBUTTONUP, pos=at, button=3))
    _wait(play)
    _click(monkeypatch, play, at)
    assert clicks == [at], "plus tard, le même clic va à la carte"


def test_a_click_where_a_card_or_the_menu_just_closed_gives_no_order(monkeypatch):
    """La meme famille, tout ce qui disparait sous la souris : la carte
    d'evenement fermee (sa croix ; une reponse), le menu ferme (son premier
    bouton, "Retour à la partie" : il ne touche pas au temps, et le dit). Le
    clic qui suit au meme endroit ne va pas a la carte ; un peu plus tard,
    si."""
    _prefs(monkeypatch)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st = _valley()
    _quiet(monkeypatch, st)
    play = _play(st)
    clicks = _map_clicks(monkeypatch, play)
    inst = events._new_instance(st, events.EVENTS[TEST_CARD], st.viewer, partie_carte.first_player_band(st))
    assert events.fire(st, inst)
    play.open_event(inst.uid)
    _frames(play)
    modal = play.renderer.event_hits["modal"]
    shut = _center(modal["close"])
    bx, by, bw, bh = modal["box"]
    inside = (bx + bw // 3, by + bh - 20)
    _click(monkeypatch, play, shut)
    assert play.ui["event_open"] is None
    _click(monkeypatch, play, shut)
    _click(monkeypatch, play, inside)
    assert not clicks, "la carte fermée : le clic d'après ne donne pas d'ordre"
    # Le menu : "Retour à la partie" le ferme, le temps reste arrete (il le
    # dit : ce n'est pas "Reprendre").
    assert dict(layout.MENU_ITEMS)["reprendre"] == "Retour à la partie"
    _wait(play)
    play.selected = None
    _key(play, pygame.K_ESCAPE)
    assert play.menu_open and st.clock.paused
    back = _center(play.renderer.menu_hits["items"]["reprendre"])
    _click(monkeypatch, play, back)
    assert not play.menu_open and st.clock.paused, "le menu fermé, le temps reste comme il était"
    _click(monkeypatch, play, back)
    assert not clicks, "le menu fermé : le clic d'après ne donne pas d'ordre"
    _wait(play)
    _click(monkeypatch, play, inside)
    assert clicks == [inside]


# --- la saison de la bande --------------------------------------------------------------


def _tall():
    """Une planete haute (200 rangees) : l'hiver a commence aux poles a la
    semaine 40 et n'a pas encore gagne l'equateur."""
    st = new_game(make_filled_world(40, 200, Terrain.PLAINE, wrap_x=True))
    world = st.world
    st.clock.week = 41
    world.fill_season(Season.AUTOMNE)
    world.seed_season(Season.HIVER)
    world.spread_season(Season.HIVER)
    return st


def _drawn_seasons(monkeypatch, play):
    seen, real = [], theme.text

    def spy(surface, text, *args, **kwargs):
        if text in SEASON_FR.values():
            seen.append(text)
        return real(surface, text, *args, **kwargs)

    monkeypatch.setattr(theme, "text", spy)
    _frames(play)
    monkeypatch.setattr(theme, "text", real)
    return seen


def test_the_bar_shows_the_season_where_the_band_is(monkeypatch):
    """Semaine 41 : aux poles l'hiver, a l'equateur encore l'automne. La
    barre dit la saison du lieu de la bande (celle de sa fiche) : Hiver pres
    du pole nord, Automne a l'equateur, Hiver pres du pole sud (le sud n'a
    pas les saisons inversees) ; la bulle le dit, et la saison du calendrier
    quand elle n'est pas encore arrivee ; un clic y mene."""
    _prefs(monkeypatch)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st = _tall()
    play = _play(st)
    band = st.bands[partie_carte.first_player_band(st)]
    play.selected = band.id
    shown = {}
    for name, row in (("nord", 3), ("equateur", 100), ("sud", 196)):
        band.position = offset_to_axial(10, row)
        st.__dict__.pop("_screen_view", None)
        drawn = _drawn_seasons(monkeypatch, play)
        shown[name] = drawn[0] if drawn else None
        assert play.renderer.hud_hits["season_shown"][0] is st.world.hex_season(band.position)
    assert shown == {"nord": "Hiver", "equateur": "Automne", "sud": "Hiver"}, shown
    # La bulle, a l'equateur : la saison du calendrier pas encore arrivee.
    band.position = offset_to_axial(10, 100)
    st.__dict__.pop("_screen_view", None)
    _frames(play)
    x, y, w, h = play.renderer.hud_hits["season"]
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: (x + 20, y + h - 6))
    _frames(play, 2)
    said = [line for _rect, lines in theme.tips_seen() for line in lines]
    assert any(s.startswith("Automne, là où est") for s in said), said
    assert any("l'hiver a commencé aux pôles" in s for s in said), said
    # Un clic sur la saison : la bande choisie, la camera y va.
    play.selected = None
    play._on_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=(x + 20, y + h - 6), button=1))
    play._on_event(pygame.event.Event(pygame.MOUSEBUTTONUP, pos=(x + 20, y + h - 6), button=1))
    assert play.selected == band.id


def test_without_a_band_the_bar_shows_the_calendar(monkeypatch):
    _prefs(monkeypatch)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st = _tall()
    play = _play(st)
    band = st.bands[partie_carte.first_player_band(st)]
    band.position = offset_to_axial(10, 100)
    for b in [b for b in st.bands.values() if b.tribe_id == st.viewer]:
        b.population = 0
    st.__dict__.pop("_screen_view", None)
    season, calendar, who = play.renderer.hud_season(st, None)
    assert who is None and season is calendar is Season.HIVER


def test_the_news_says_where_the_season_starts_and_when_it_reaches_the_band(monkeypatch):
    """La ligne du calendrier ("Hiver commence.", la simulation) se dit a
    l'ecran avec son lieu ("aux pôles") ; quand la saison de la barre change
    pour la MEME bande, une nouvelle le dit ; choisir une autre bande ne dit
    rien."""
    _prefs(monkeypatch)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st = _tall()
    play = _play(st)
    band = st.bands[partie_carte.first_player_band(st)]
    play.selected = band.id
    band.position = offset_to_axial(10, 100)
    st.__dict__.pop("_screen_view", None)
    _frames(play, 2)
    note_all(st, LogKind.SAISON, "Hiver commence.")
    _frames(play)
    texts = [t["text"] for t in play.toasts]
    assert "L'hiver commence aux pôles ; il gagne l'équateur semaine après semaine." in texts, texts
    band.position = offset_to_axial(10, 3)
    _frames(play)
    news = [t for t in play.toasts if t["text"].startswith("C'est l'hiver")]
    assert news and news[0]["hex"] == band.position, [t["text"] for t in play.toasts]
    # Une autre bande, ailleurs : la barre change, aucune nouvelle.
    other = next(b for b in st.bands.values() if b.tribe_id != st.viewer)
    other.tribe_id, before = st.viewer, len(play.toasts)
    other.position = offset_to_axial(10, 100)
    play.selected = other.id
    _frames(play)
    assert len(play.toasts) == before


def test_the_settings_window_fits_and_says_its_choices(monkeypatch):
    """La fenetre des Reglages, a 1024 x 640 comme a 1920 x 1080 : tout tient
    dans la boite, les boutons ne se touchent pas."""
    for size in ((1024, 640), (1536, 864), (1920, 1080)):
        lay = render_menu.settings_layout(*size)
        bx, by, bw, bh = lay["box"]
        assert by >= 0 and by + bh <= size[1]
        rects = [lay[k] for k in ("toggle", "listen", "pause_decision", "pause_famine", "close")]
        for r in rects:
            assert bx <= r[0] and r[0] + r[2] <= bx + bw and by <= r[1] and r[1] + r[3] <= by + bh, (size, r)
        for i, a in enumerate(rects):
            for b in rects[i + 1:]:
                assert not (a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]), (a, b)


# --- le quatrieme tour : la saison des panneaux, les reperes, les savoirs, le chargement ---


def test_the_decisions_panel_says_the_season_of_the_bar(monkeypatch):
    """Semaine 41 : l'hiver aux poles, encore l'automne a l'equateur, ou est
    la bande. Le panneau Decisions disait "an 6, hiver" (le calendrier)
    quand la barre et la fiche disaient "Automne" : il dit celle de la barre
    (2026-12-08, quatrieme tour)."""
    _prefs(monkeypatch)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st = _tall()
    play = _play(st)
    band = st.bands[partie_carte.first_player_band(st)]
    band.position = offset_to_axial(10, 100)
    play.selected = band.id
    st.__dict__.pop("_screen_view", None)
    _frames(play)
    assert st.clock.season() is Season.HIVER and play.renderer.hud_hits["date_shown"][2] is Season.AUTOMNE
    play.open_screen("decisions")
    seen, real = [], theme.text

    def spy(surface, text, *args, **kwargs):
        if isinstance(text, str) and " · an " in text:
            seen.append(text)
        return real(surface, text, *args, **kwargs)

    monkeypatch.setattr(theme, "text", spy)
    _frames(play, 2)
    monkeypatch.setattr(theme, "text", real)
    assert seen and all(", automne · " in s for s in seen), seen


def test_the_path_label_never_sits_under_the_interface(monkeypatch):
    """"3 semaines", pres du but du chemin : toujours a droite, il passait
    sous l'onglet Savoirs (2026-12-08, quatrieme tour). Le but pres des
    onglets : a gauche. Partout sur l'ecran : jamais sur la barre, les
    onglets, la colonne de gauche, la fiche ; dans l'ecran, ou pas du tout."""
    _prefs(monkeypatch)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st = _valley()
    _quiet(monkeypatch, st)
    play = _play(st)
    r = play.renderer
    band = st.bands[play.selected]
    col, row = axial_to_offset(band.position)
    goal = offset_to_axial((col + 1) % 40, row)
    assert set_goto(st, band.id, goal) and band.path
    # La camera tournee : le but juste a gauche de l'onglet Savoirs.
    from src.kora.globe import hex_to_globe_screen, view_params
    from src.kora.layout import HUD_HEIGHT
    tab = r.side_hits["tab_savoirs"]
    cx, cy, f, d = view_params(play.zoom, W, H, HUD_HEIGHT)
    yaw, pitch, roll = play.cam()
    cam = next(
        c for i in range(-200, 201) for j in range(-60, 61, 3)
        for c in [(yaw + i * 0.005, pitch + j * 0.005, roll)]
        if (p := hex_to_globe_screen(goal, st.world, *c, cx, cy, f, d)) and tab[0] - 50 <= p[0] <= tab[0] - 8 and tab[1] + 10 <= p[1] <= tab[1] + 200
    )
    play.set_cam(cam)
    _frames(play, 3)
    assert r.route_label is not None, "le but sur le disque : sa durée"
    (lx, ly, lw, lh), text = r.route_label
    end = hex_to_globe_screen(goal, st.world, *cam, cx, cy, f, d)
    assert text.endswith(("semaine", "semaines")) and lx + lw <= end[0], ("à gauche du but", r.route_label, end)
    avoid = r.finder_covers() + [(0, 0, W, HUD_HEIGHT)]
    assert not any(theme.overlap((lx, ly, lw, lh), a) for a in avoid), (r.route_label, avoid)
    # Partout : la place choisie ne touche rien.
    for ex in range(0, W, 48):
        for ey in range(0, H, 36):
            spot = r._route_label_place((80, 18), ex, ey)
            if spot is None:
                continue
            assert spot[0] >= 2 and spot[1] >= HUD_HEIGHT and spot[0] + spot[2] <= W - 2 and spot[1] + spot[3] <= H - 2, spot
            assert not any(theme.overlap(spot, a) for a in avoid), (ex, ey, spot)


def test_a_savoir_within_reach_is_said_at_once(monkeypatch):
    """Une partie neuve n'a aucun savoir possible ; les premiers le
    deviennent a la fin de la quatrieme semaine (ici) et rien ne le disait
    fort : le testeur a perdu 38 semaines (2026-12-08, quatrieme tour). A
    cette fin de semaine, rien a l'etude : une nouvelle "Des savoirs sont à
    votre portée", qui reste et ouvre l'arbre d'un clic, et l'alerte de la
    colonne de gauche ; le temps ne s'arrete pas. Un savoir qui vient de
    finir le dit deja (Savoir appris : ...) : pas une seconde nouvelle."""
    from src.kora import learning
    _prefs(monkeypatch)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st = _valley()
    _quiet(monkeypatch, st)
    play = _play(st)
    assert not learning.available(st, st.viewer)
    seen_at = None
    st.clock.set_speed(3)
    for _ in range(3000):
        _frames(play)
        if seen_at is None and any("à votre portée" in t["text"] for t in play.toasts):
            seen_at = st.tick_count
        if st.tick_count >= 6:
            break
    assert not st.clock.paused and seen_at is not None, "dite, sans arrêter le temps"
    assert learning.available(st, st.viewer) and seen_at <= 5, seen_at
    news = [t for t in play.toasts if "à votre portée" in t["text"]]
    assert len(news) == 1 and news[0]["action"] == "tab_savoirs", [t["text"] for t in play.toasts]
    names = [tech.TECHS[t].name for t in learning.available(st, st.viewer)]
    assert any(n in news[0]["text"] for n in names) and "Rien n'est à l'étude" in news[0]["text"], news[0]["text"]
    # L'alerte de la colonne de gauche, dessinee (elle ouvre l'arbre).
    assert any(action == "tab_savoirs" for _rect, action in play.renderer.alert_hits), play.renderer.alert_hits
    # Un clic sur elle ouvre l'arbre.
    st.clock.paused = True
    _frames(play)
    rect = next(r for r, t, _l in play.renderer.toast_rects if "à votre portée" in t["text"])
    _click(monkeypatch, play, _center(rect))
    assert play.side_panel == "savoirs"
    # Un savoir choisi, presque fini : la nouvelle qui appelait s'en va ;
    # fini, celle de _research_news le dit, seule.
    tribe = st.tribes[st.viewer]
    pick = learning.available(st, st.viewer)[0]
    tribe.learning = pick
    tribe.progress[pick] = tech.TECHS[pick].cost - 1e-6
    _frames(play)
    assert not any(t.get("action") == "tab_savoirs" for t in play.toasts)
    _run(play, 1, speed=1)
    _frames(play, 2)
    calls = [t for t in play.toasts if t.get("action") == "tab_savoirs"]
    assert pick in tribe.knowledge and len(calls) == 1, [t["text"] for t in play.toasts]
    assert "à votre portée" not in calls[0]["text"], calls[0]["text"]


def test_a_new_game_says_what_it_is_doing(monkeypatch):
    """Apres "Commencer la partie", l'ecran restait fige deux a trois
    secondes sans rien dire de neuf (2026-12-08, quatrieme tour) : la partie
    neuve dit ses etapes (les peuples, les petits peuples, la vue), la barre
    avance."""
    said = []
    worlds = SimpleNamespace(fresh=lambda pid: make_filled_world(40, 24, Terrain.VALLEE, wrap_x=True))
    app._new_boot(worlds, {"seed": 7}, W, H, say=lambda text, part: said.append((text, part)))
    texts = [t for t, _p in said]
    # (Les petits peuples ne viennent que sur les grandes planetes : leur
    # etape, la plus longue, se dit alors entre les deux.)
    assert texts == ["La planète se prépare...", "Les peuples choisissent leur terre...", "Chacun regarde autour de lui..."], texts
    parts = [p for _t, p in said]
    assert parts == sorted(parts) and parts[-1] < 0.8, parts
