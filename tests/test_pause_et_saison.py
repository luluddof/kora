"""La pause qui vient seule et la saison de la bande (2026-12-08, troisieme
tour du chantier "le temps et les gestes" ; le joueur a dit oui aux deux).

  - En solo, le temps s'arrete a la fin de la semaine ou arrive une carte a
    decider, ou ou COMMENCE une famine (pas chaque semaine ou elle dure),
    comme dans les jeux Paradox ; l'etiquette de la barre dit pourquoi
    ("Pause : décision", "Pause : famine") et Espace relance. Une carte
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
  - Espace, le bouton, une vitesse (touche ou bouton) juste apres une
    pause venue seule (RESUME_GUARD) : sans effet, tous pareils, et la garde
    se voit (une barre qui se vide, la ligne eteinte) ; ensuite une vitesse
    relance a cette vitesse, toujours (2026-12-09, sixieme tour) ; une carte
    jamais ouverte s'ouvre a sa derniere semaine (2026-12-20 : si l'arret des
    cartes est voulu ; sinon elle se decide d'office, temps en marche) ;
  - le panneau Decisions dit la saison de la barre ; "3 semaines" ne se
    pose jamais sous l'interface ; un savoir a portee se dit tout de suite ;
    une partie neuve dit ce qu'elle prepare.
2026-12-20 (le joueur : « la pause par event c'est juste frustrant ») : ces
arrets sont a NON par defaut. Ici, un joueur qui les a demandes (_prefs) ; le
defaut, rien n'arrete le temps, est tenu par tests/test_le_joueur_tient_le_temps.py.
Verifie par la vraie boucle (Play._frame, sim.TickRunner), sur ce qui est
dessine."""

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from types import SimpleNamespace

import pygame
import pytest

from src.kora import app, events, layout, partie, partie_carte, render_menu, render_panels, sim, situations, tech, theme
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
    """reglages.json en memoire (jamais celui du joueur) : UN JOUEUR QUI A
    DEMANDE LES ARRETS (2026-12-20 : ils sont a non par defaut, et tests/
    test_le_joueur_tient_le_temps.py verifie ce defaut), celui des cartes, de
    la faim et des grands ecrans. L'arret de la recherche (partie.PAUSE_PREFS
    « recherche », 2026-12-12, tour 8 ter) reste a non sauf si `start` le
    nomme : le premier savoir de la vallee devient possible vers la cinquieme
    semaine, et son arret n'est pas ce que regardent les autres tests (ceux de
    la recherche le demandent)."""
    box = {partie.PAUSE_ASKED: True, "pause_decision": True, "pause_famine": True, "pause_ecran": True, "pause_recherche": False}
    box.update(start or {})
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
    plus que RESUME_GUARD, GHOST_CLICK et layout.STACK_MOVED."""
    if seconds is None:
        seconds = max(partie.RESUME_GUARD, partie.GHOST_CLICK, layout.STACK_MOVED) + 0.1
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


def _goes_on(play, week, most=5000):
    """Le temps tourne : une semaine de plus que `week` finit, en autant
    d'images qu'il faut, le temps jamais arrete entre-temps. Combien de
    semaines une image fait depend de l'HORLOGE REELLE (sim.TickRunner.budget :
    le calcul s'arrete apres quelques millisecondes par image) : sous la
    charge, une demi-seconde d'images ne finissait pas toujours une semaine
    (2026-12-12 : l'agent de l'interface, un echec sur quatre ; refait a
    chaque fois avec une horloge du moteur qui saute de 20 ms par lecture,
    sim.time remplace)."""
    st = play.state
    for _ in range(most):
        if st.tick_count > week:
            return True
        if st.clock.paused:
            return False
        _frames(play)
    return st.tick_count > week


def _run(play, weeks, speed=5, most=100_000):
    """Le temps a cette vitesse, `weeks` semaines de plus au plus, ou jusqu'a
    ce qu'il s'arrete ; rend les semaines faites. Il rend la main ENTRE DEUX
    SEMAINES, la semaine finie et son image prise (runner.busy), comme le
    joueur dont l'ordre attend la fin du pas (TickRunner.after) : aucune
    semaine ne commence au-dela de `weeks`. La semaine se compte
    (tick_count) au milieu de son pas ; sous la charge, une image s'arretait
    juste apres, et ce que le test changeait ensuite (la saison, les
    vivres) se melait au reste de la semaine (2026-12-09 : un nouvel hiver
    juge une semaine trop tot). Une pause venue seule que le test n'a pas
    relancee lui-meme le fait echouer : set_speed la defaisait en silence."""
    st = play.state
    runner = play.runner
    assert not (st.clock.paused and play.pause_why is not None), ("le temps s'est arrêté seul : au test de le relancer", play.pause_why, st.tick_count)
    start = st.tick_count
    begin = runner._start
    runner._start = lambda started, running: begin(started, running and st.tick_count < start + weeks)
    try:
        st.clock.set_speed(speed)
        for _ in range(most):
            _frames(play)
            if not runner.busy and (st.clock.paused or st.tick_count >= start + weeks):
                break
    finally:
        del runner._start
    return st.tick_count - start


def _between(play):
    """Le temps arrete (Espace) au milieu d'une semaine : a l'image qui
    suit, elle se defait (sim.TickRunner.settle, 2026-12-09, sixieme tour) ;
    la partie est entre deux semaines, la ou l'ordre d'un joueur s'applique
    (TickRunner.after)."""
    _frames(play)
    assert play.state.clock.paused and not play.runner.busy, "en pause, aucune semaine n'est commencée"


def _quiet(monkeypatch, st, hunger=False):
    """Sans les evenements tires au sort ni les rencontres ("etrangers") :
    seules arrivent les cartes du test (TEST_CARD). Sans l'avertissement de
    la faim (partie.Play._hunger_warning ; 2026-12-10, tour 7 : dans une
    vallee sans fin, la reserve « vide en hiver » s'annonce vers la semaine
    12, avec un geste, Scinder), sauf `hunger` : les tests de la faim."""
    from src.kora import systems
    if not hunger:
        monkeypatch.setattr(partie.Play, "_hunger_warning", lambda self: None)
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


def _shown(play, most=240):
    """La carte qui s'ouvre d'elle-meme (sa lecture faite d'abord : _opened),
    ou None."""
    for _ in range(most):
        if play.ui["event_open"] is not None:
            return play.ui["event_open"]
        _frames(play)
    return play.ui["event_open"]


def _opened(play, uid, most=240):
    """Une carte qui s'ouvre d'elle-meme : sa lecture se fait d'abord, en
    morceaux entre deux images (Play.card_to_open, 2026-12-11, tour 8) ;
    vrai si elle s'ouvre en moins de `most` images."""
    for _ in range(most):
        if play.ui["event_open"] == uid:
            return True
        _frames(play)
    return play.ui["event_open"] == uid


# --- la pause qui vient seule ---------------------------------------------------------


def test_time_stops_at_the_end_of_the_week_a_card_arrives_and_says_why(monkeypatch):
    """Vitesse 5 : la carte arrive pendant la semaine 3 ; le temps s'arrete a
    la fin de CETTE semaine (aucune autre ne commence), l'etiquette dit
    "Pause : décision" et sa bulle dit quoi faire. Espace au meme instant
    (la garde, RESUME_GUARD, qui se voit) ne la defait pas ; un clic sur
    l'etiquette ouvre la carte. Espace relance ; la carte attend toujours,
    le temps ne s'arrete plus pour elle chaque semaine (pas de boucle) ; sa
    derniere semaine l'arrete une fois (2026-12-08, cinquieme tour) ;
    relance, elle se decide d'office a son echeance."""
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
    assert hud.get("pause_why") == "décision" and "pause_tag" in hud
    # Espace au meme instant : sans effet (il appuyait en meme temps et
    # defaisait la pause sans l'avoir vue) ; la garde se voit.
    assert play.renderer.hud_hits["pause_guard"] > 0
    _space(play)
    assert st.clock.paused and play.pause_why == ("decision", fired[0]), "Espace au même instant ne défait pas la pause"
    x, y, w, h = hud["pause_tag"]
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: (x + w // 2, y + h // 2))
    _frames(play, 2)
    said = [line for _rect, lines in theme.tips_seen() for line in lines]
    assert any("carte à décider" in s for s in said) and any("Réglages" in s for s in said), said
    assert any(s.startswith("[Clic] l'ouvrir") for s in said), said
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
    assert play.renderer.hud_hits["pause_guard"] == 0
    _space(play)
    assert not st.clock.paused and events.find(st, fired[0]) is not None, "la carte attend encore"
    deadline = events.find(st, fired[0]).deadline
    done = _run(play, deadline - st.tick_count + 2)
    assert st.clock.paused and play.pause_why == ("decision", fired[0]), ("sa dernière semaine seulement", st.tick_count, play.pause_why)
    assert deadline - st.tick_count == 1, ("pas avant sa dernière semaine", deadline, st.tick_count)
    # 2026-12-11, tour 8 (le testeur A : remise a « Plus tard », le temps
    # s'arretait a sa derniere semaine sans qu'elle s'ouvre, le reglage
    # disant « elle s'ouvre ») : deja ouverte une fois, elle s'ouvre quand meme
    # (sa lecture faite d'abord, en morceaux : _opened).
    assert _opened(play, fired[0]), "sa dernière semaine : elle s'ouvre, même déjà ouverte une fois"
    # Refermee (« Plus tard ») pendant sa derniere semaine : elle ne se rouvre
    # pas, la reprise la decide d'office.
    _key(play, pygame.K_ESCAPE)
    assert play.ui["event_open"] is None and st.clock.paused
    _wait(play)
    _space(play)
    assert not st.clock.paused and play.ui["event_open"] is None, "montrée à sa dernière semaine : la reprise la décide d'office"
    done = _run(play, 3)
    assert done == 3 and not st.clock.paused, ("la même carte n'arrête plus le temps", st.tick_count, play.pause_why)
    assert events.find(st, fired[0]) is None, "à son échéance, elle s'est décidée d'office"


def test_a_card_opens_without_a_frozen_frame(monkeypatch):
    """2026-12-11, tour 8 (le testeur A : des images figees de 200 a 500 ms
    autour des cartes ; mesure : la premiere image d'une carte cherchait ses
    marches promises d'un bloc, events.far_target, 80 a 240 ms). Le temps
    arrete pour une carte, sa lecture se fait d'avance, en morceaux entre
    deux images (Play._card_reading_frame) : le clic sur l'etiquette l'ouvre
    sans rien chercher ; a sa derniere semaine, elle s'ouvre des que sa
    lecture est faite, jamais d'un bloc."""
    _prefs(monkeypatch)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st = _valley()
    _quiet(monkeypatch, st)
    fired = _card_at(monkeypatch, st, 3)
    play = _play(st)
    blocks = []
    real = events.far_target
    monkeypatch.setattr(events, "far_target", lambda *a, **k: blocks.append(a[2:4]) or real(*a, **k))
    _run(play, 30)
    assert st.clock.paused and play.pause_why == ("decision", fired[0])
    inst = events.find(st, fired[0])
    assert events.reading_heavy(st, inst), "la carte du test cherche une marche promise"
    for _ in range(120):
        if render_panels.event_reading_ready(play.renderer, st, inst):
            break
        _frames(play)
    assert render_panels.event_reading_ready(play.renderer, st, inst), "le temps arrêté, sa lecture se fait d'avance"
    _wait(play)
    x, y, w, h = play.renderer.hud_hits["pause_tag"]
    _click(monkeypatch, play, (x + w // 2, y + h // 2))
    assert play.ui["event_open"] == fired[0]
    assert not blocks, ("la carte s'ouvre sans chercher d'un bloc", blocks)
    # « Plus tard », puis sa derniere semaine : elle s'ouvre seule, sans bloc.
    _key(play, pygame.K_ESCAPE)
    _wait(play)
    _space(play)
    _run(play, inst.deadline - st.tick_count + 2)
    assert st.clock.paused and play.pause_why == ("decision", fired[0]) and inst.deadline - st.tick_count == 1
    assert _opened(play, fired[0]), "sa dernière semaine : elle s'ouvre"
    assert not blocks, ("à sa dernière semaine non plus", blocks)


def _gestures(monkeypatch, which: set):
    """Le plan d'hiver du peuple (situations.plan_of) : un geste (Reunir)
    pour les bandes de `which` (on le change en cours de test), aucun pour
    les autres."""
    def plan_of(state, band):
        if band.id in which:
            return [{"kind": "reunir", "text": "réunissez-la à la bande voisine", "short": "Réunir", "line": "réunissez-la", "icon": "reunir", "marks": []}]
        return []
    monkeypatch.setattr(situations, "plan_of", plan_of)


def test_hunger_stops_time_while_a_gesture_can_still_save_the_band(monkeypatch):
    """2026-12-10, tour 7 (le testeur : la pause « une famine commence »
    venait quand plus rien n'etait faisable). Un desert, l'hiver, la reserve
    vide : la faim s'annonce. Aucun geste du plan d'hiver : pas d'arret, la
    nouvelle des morts au journal. Un geste : le temps s'arrete (« Pause :
    faim »), la bulle dit quelle bande et son geste, le clic y mene. Relance :
    la meme bande ne l'arrete plus cet hiver ; le clan qu'il scinde d'elle,
    menace aussi, non plus (la meme faim, deja dite) ; le printemps non plus,
    ni un ete ou elle reste menacee. Un ete ou elle mange, puis l'automne
    qui affame : un nouvel hiver, le temps s'arrete encore."""
    st, season = _desert(monkeypatch)
    which: set = set()
    _gestures(monkeypatch, which)
    band = st.bands[partie_carte.first_player_band(st)]
    band.stock = 0.0
    seq = partie.log_of(st, st.viewer).seq
    # (Sans geste, les morts arretent le temps quand meme, une fois :
    # test_when_the_deaths_begin_time_stops_once_more, tour 8 bis.)
    which.add(band.id)
    play = _play(st)
    assert _run(play, 2) == 1 and st.clock.paused and play.pause_why == ("famine", band.id), play.pause_why
    assert band.famine_tick >= st.tick_count - 1
    said = [e.text for e in partie.log_of(st, st.viewer).entries if e.seq > seq]
    assert any(t.startswith("Famine : ") for t in said), "la nouvelle des morts"
    _frames(play, 2)
    hud = play.renderer.hud_hits
    assert hud.get("pause_why") == "faim"
    x, y, w, h = hud["pause_tag"]
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: (x + w // 2, y + h // 2))
    _frames(play, 2)
    said = [line for _rect, lines in theme.tips_seen() for line in lines]
    who = band_who_fr(st, band)
    assert any(s.startswith("Arrêt : la faim s'annonce") for s in said), said
    assert any(s.startswith(f"[Clic] y aller : {who} · Réunir") for s in said), (who, said)
    play.selected = None
    _click(monkeypatch, play, (x + w // 2, y + h // 2))
    assert play.selected == band.id and st.clock.paused
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    _resume(play)
    nid = split_band(st, band.id)
    assert nid is not None, band.population
    other = st.bands[nid]
    other.stock = 0.0
    which.add(nid)
    assert _run(play, 3) == 3 and not st.clock.paused, "la même bande, le même hiver, et le clan scindé d'elle : la même faim, déjà dite"
    # Le printemps : encore menacees, deja dites. Un ete ou elles restent
    # menacees (le desert : leur reserve pleine ne passe pas l'hiver qui
    # vient) : un manque de toute l'annee, deja dit ; pas d'arret.
    band.stock = other.stock = 10_000.0
    season[0] = Season.PRINTEMPS
    assert _run(play, 2) == 2 and not st.clock.paused, "le printemps du même hiver"
    season[0] = Season.ETE
    assert _run(play, 2) == 2 and not st.clock.paused, "toujours menacée l'été : déjà dite"
    # Un ete ou elles mangent a leur faim (ici : le jugement des vivres le
    # dit), puis l'automne qui affame : un nouvel hiver, le temps s'arrete.
    monkeypatch.setattr(partie.Play, "_hungry", lambda self, b: False)
    assert _run(play, 1) == 1 and not st.clock.paused
    monkeypatch.setattr(partie.Play, "_hungry", lambda self, b: True)
    season[0] = Season.AUTOMNE
    # LA FAIM N'ATTEND PAS (2026-12-11, tour 8 bis ; le testeur B : l'alerte
    # a la semaine 8, l'arret a la semaine 14, retenu par le regroupement) :
    # moins d'une saison apres l'arret d'avant, elle arrete le temps la
    # semaine ou son alerte vient.
    assert _run(play, 1) == 1 and st.clock.paused and play.pause_why == ("famine", band.id), ("un été où elle mange, puis un nouvel hiver", play.pause_why)


def _desert(monkeypatch):
    """Un desert : la reserve vide, on meurt de faim des la semaine qui vient ;
    pleine (10 000), on mange. Les saisons du lieu sont celles du test
    (season[0]) : la famine d'un hiver, d'un ete, d'un autre hiver."""
    _prefs(monkeypatch)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st = new_game(make_filled_world(40, 24, Terrain.DESERT, wrap_x=True))
    _quiet(monkeypatch, st, hunger=True)
    monkeypatch.setattr(events, "weekly", lambda state: None)
    season = [Season.HIVER]
    monkeypatch.setattr(st.world, "hex_season", lambda h: season[0])
    return st, season


def _resume(play):
    """Relancer une pause venue seule, la garde passee (une carte ouverte
    d'elle-meme a sa derniere semaine : Echap la referme). Sans un geste
    depuis l'arret, le premier Espace le redit (partie.STOP_TOLD, tour 8
    bis) : le joueur lit « Espace encore : reprendre » et appuie encore."""
    _wait(play)
    if play.ui["event_open"] is not None:
        _key(play, pygame.K_ESCAPE)
    _space(play)
    if play.state.clock.paused and play.stop_told:
        _space(play)
    assert not play.state.clock.paused


def test_two_bands_warned_the_same_week_make_one_pause(monkeypatch):
    """Deux bandes menacees la meme semaine, chacune avec son geste : UNE
    pause, pour la plus pressee (celle qui meurt deja de faim, puis la
    reserve qui se vide le plus tot), et son titre dit combien ; l'autre
    n'arrete pas le temps la semaine suivante (deja dite)."""
    st, _season = _desert(monkeypatch)
    which: set = set()
    _gestures(monkeypatch, which)
    chief = st.bands[partie_carte.first_player_band(st)]
    nid = split_band(st, chief.id)
    clan = st.bands[nid]
    chief.stock, clan.stock = 10_000.0, 0.0
    play = _play(st)
    # (Sans geste, les morts du clan arreteraient le temps quand meme, une
    # fois : tour 8 bis, test_deaths_that_begin_without_a_warning_stop_time_once.)
    which |= {chief.id, nid}
    chief.stock = 2.5 * chief.population
    _run(play, 3)
    assert st.clock.paused and play.pause_why == ("famine", nid), ("la plus pressée : le clan, qui meurt déjà de faim", play.pause_why)
    _frames(play, 2)
    x, y, w, h = play.renderer.hud_hits["pause_tag"]
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: (x + w // 2, y + h // 2))
    _frames(play, 2)
    said = [line for _rect, lines in theme.tips_seen() for line in lines]
    assert any(s.startswith("Arrêt : la faim s'annonce (2 bandes)") for s in said), said
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    _resume(play)
    # Ses vivres tiennent ces semaines-ci (sinon ses premiers morts
    # arreteraient le temps une fois de plus : la faim tue, 2026-12-11, tour
    # 8, test_when_the_deaths_begin_time_stops_once_more).
    chief.stock = 10 * chief.population
    assert _run(play, 4) == 4 and not st.clock.paused, "l'autre : déjà dite"


def test_where_there_is_no_winter_the_hunger_is_told_again_a_year_later(monkeypatch):
    """Ou il n'y a pas d'hiver (l'ete toute l'annee), une bande avertie le
    redevient un an plus tard (partie.HUNGER_REARM_WEEKS), pas avant."""
    st, season = _desert(monkeypatch)
    season[0] = Season.ETE
    which: set = set()
    _gestures(monkeypatch, which)
    band = st.bands[partie_carte.first_player_band(st)]
    which.add(band.id)
    band.stock = 0.0
    play = _play(st)
    _run(play, 3)
    assert st.clock.paused and play.pause_why == ("famine", band.id)
    warned = st.tick_count
    _resume(play)
    band.stock = 10_000.0
    left = partie.HUNGER_REARM_WEEKS - (st.tick_count - warned) - 2
    # Toujours autant de bouches (2026-12-21, les ages : les naissances ne
    # refont plus en un an une bande que la faim a prise ; a quatre, elle
    # mange, et son avertissement s'en va).
    from src.kora import population
    for _ in range(left):
        population.add(band, 36 - band.population, "")
        assert _run(play, 1) == 1 and not st.clock.paused
    population.add(band, 36 - band.population, "")
    band.stock = 0.0
    assert _run(play, 1) == 1 and not st.clock.paused, "pas avant un an"
    _run(play, 4)
    assert st.clock.paused and play.pause_why == ("famine", band.id), "un an plus tard"


def test_the_famine_pauses_hold_on_a_slow_machine(monkeypatch):
    """2026-12-09 : sous la charge (un ordinateur lent a la vitesse 5), une
    semaine se fait en beaucoup d'images ; ici, une seule phase par image (le
    budget du runner a zero). Les pauses de famine sont les memes : la fin
    de semaine (Play._week_done) juge la semaine entiere, quel que soit le
    nombre d'images, et le test (_run) agit entre deux semaines, comme un
    joueur dont l'ordre attend la fin du pas. Avant, _run rendait la main au
    milieu d'une semaine (tick_count avance au milieu du pas) : l'automne
    pose a mi-semaine faisait juger le dernier ete comme un nouvel hiver."""
    monkeypatch.setattr(sim.TickRunner, "budget", lambda self, dt, spent=None: 0.0)
    test_hunger_stops_time_while_a_gesture_can_still_save_the_band(monkeypatch)
    test_a_famine_the_same_week_as_a_card_waits_for_it(monkeypatch)


def test_a_famine_the_same_week_as_a_card_waits_for_it(monkeypatch):
    """Une carte et une famine a la fin de la meme semaine : la carte arrete
    le temps ; decidee, le temps reste arrete pour la famine ("Pause :
    famine"), il ne repart pas sans qu'il l'ait vue."""
    st, _season = _desert(monkeypatch)
    chief = st.bands[partie_carte.first_player_band(st)]
    _gestures(monkeypatch, {chief.id})
    chief.stock = 0.0
    _card_at(monkeypatch, st, 1)
    play = _play(st)
    _run(play, 5)
    assert st.clock.paused and play.pause_why[0] == "decision"
    # L'etiquette dit les deux (2026-12-09, sixieme tour, le testeur : elle
    # ne disait que "une décision").
    _frames(play)
    assert play.renderer.hud_hits["pause_why"] == "décision + faim"
    uid = play.pause_why[1]
    _answer(monkeypatch, play, uid)
    _frames(play, 2)
    assert st.clock.paused and play.pause_why == ("famine", chief.id), play.pause_why
    assert play.renderer.hud_hits["pause_why"] == "faim"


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


def test_the_settings_take_the_pauses_away_and_remember(monkeypatch):
    """La fenetre des Reglages : "Une carte à décider arrive : Pause : oui" ;
    un clic -> "non", enregistre dans reglages.json ; la carte arrive alors
    sans arreter le temps. La famine, elle, garde son reglage."""
    box = _prefs(monkeypatch, {"pause_recherche": True})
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
    assert box["pause_decision"] is False and s.pauses == {"decision": False, "famine": True, "ecran": True, "recherche": True}
    assert partie.pause_prefs() == {"decision": False, "famine": True, "ecran": True, "recherche": True}, "relu du fichier"
    # La ligne de la recherche (2026-12-12, tour 8 ter) : son bouton aussi.
    x, y, w, h = lay["pause_recherche"]
    s.handle(play.renderer, pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=(x + w // 2, y + h // 2), button=1))
    assert box["pause_recherche"] is False and partie.pause_prefs()["recherche"] is False
    s.handle(play.renderer, pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=(x + w // 2, y + h // 2), button=1))
    assert box["pause_recherche"] is True and partie.pause_prefs()["recherche"] is True
    # A non pour la suite (le premier savoir de la vallee viendrait l'arreter).
    s.handle(play.renderer, pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=(x + w // 2, y + h // 2), button=1))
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


def _order_done(play, most=600):
    """Les images passent jusqu'a ce que l'ordre en morceaux soit fait : le
    choix d'une carte qui cherche une marche promise se prepare entre les
    images (commands.apply_steps, 2026-12-12, tour 8 quater : 193 ms figees
    au clic), quelques images, un dixieme de seconde ; le joueur ne
    rejoue pas plus vite. Puis une image : celle qui montre l'ordre fait
    (l'etiquette de la pause, le temps qui repart)."""
    runner = play.runner
    for _ in range(most):
        if not runner.jobs and not (runner.steps is not None and not runner.in_step):
            _frames(play)
            return
        _frames(play)
    raise AssertionError("l'ordre en morceaux ne finit pas")


def _answer(monkeypatch, play, uid):
    """Repondre a une carte par sa fenetre : la premiere reponse permise."""
    play.open_event(uid)
    _frames(play)
    inst = events.find(play.state, uid)
    opts = events.options_for(play.state, inst)
    index = next(i for i, o in enumerate(opts) if not o["blocked"])
    _click(monkeypatch, play, _center(play.renderer.event_hits["modal"]["options"][index]))
    _frames(play)
    _order_done(play)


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
    assert play.renderer.hud_hits.get("pause_why") == "décision"
    _click(monkeypatch, play, _center(play.renderer.hud_hits["pause_tag"]))
    assert play.ui["event_open"] == fired[0]
    inst = events.find(st, fired[0])
    opts = events.options_for(st, inst)
    index = next(i for i, o in enumerate(opts) if not o["blocked"])
    _click(monkeypatch, play, _center(play.renderer.event_hits["modal"]["options"][index]))
    _frames(play)
    _order_done(play)
    assert events.find(st, fired[0]) is None and play.ui["event_open"] is None
    assert not st.clock.paused and st.clock.speed == 3, "répondre relance le temps"
    assert "pause_tag" not in play.renderer.hud_hits and play.pause_why is None


def test_two_cards_keep_the_pause_and_a_pause_of_the_player_stays(monkeypatch):
    """Deux cartes la meme semaine : la premiere decidee, la pause reste
    pour la seconde ("Pause : décision") ; la seconde decidee, le temps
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
    assert play.renderer.hud_hits.get("pause_why") == "décision" and play.pause_why == ("decision", second)
    _answer(monkeypatch, play, second)
    assert not st.clock.paused and st.clock.speed == 2
    # Le joueur arrete le temps ; une carte vient (un ordre) ; il la decide.
    _wait(play)
    _space(play)
    assert st.clock.paused and play.pause_why is None
    _between(play)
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
        # Le premier Espace ouvre la carte (Echap la referme), le second
        # relance : on compte les pauses, pas les appuis.
        stops += held and not was
        was = held
        if held and play.ui["event_open"] is not None:
            _key(play, pygame.K_ESCAPE)
        elif held:
            _space(play)
    assert fired and stops == 1, (fired, stops)
    _frames(play, 120)
    assert tutoriel.current(play.ui).key == "temps" and tutoriel.doing(play.ui) == "fait"
    _click(monkeypatch, play, _center(play.renderer.tuto_hits["next"]))
    assert tutoriel.current(play.ui).key == "manger"
    # L'etape a lire qui suit garde le temps arrete (tutoriel._hold_time),
    # une pause comme celle du joueur (2026-12-20).
    assert st.clock.paused and play.pause_why is None


def test_at_speed_5_the_news_of_a_finished_week_come_at_once(monkeypatch):
    """Sa partie, vitesse 5 : la semaine suivante commence le plus souvent
    dans l'image ou la precedente finit ; l'ecran ne dessinait presque jamais
    entre deux semaines, et les nouvelles du journal (gardees pour "entre
    deux semaines") arrivaient jusqu'a dix semaines en retard. Ici, des
    semaines en morceaux (un budget de calcul minuscule) : une ligne du
    journal (l'ete qui commence, semaine 14 ; elle reste d'ordinaire au
    Journal, nouvelles.py : ici, tout vient a l'ecran) arrive a la fin de sa
    semaine ; la date de la barre est celle de la semaine finie."""
    from src.kora import sim
    from src.kora.render import hud_date
    monkeypatch.setattr(partie.nouvelles, "on_screen", lambda text: True)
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
        for px in range(x + 14, x + w - 4) for py in range(y + 19, y + h - 5)
    )


def _guard_bar(play):
    """Les points de la barre de la garde, sous l'etiquette (ocre_jaune)."""
    x, y, w, h = play.renderer.hud_hits["pause_tag"]
    want = tuple(theme.C.ocre_jaune)[:3]
    return sum(1 for px in range(x, x + w) if tuple(play.renderer.screen.get_at((px, y + h + 2)))[:3] == want)


def test_space_a_button_or_a_speed_right_after_a_pause_that_came_alone_wait(monkeypatch):
    """LA GARDE, LA MEME POUR TOUS (2026-12-09, sixieme tour ; le testeur :
    Espace attendait, une vitesse changeait, "des choses differentes d'une
    fois a l'autre"). Juste apres une pause venue seule (moins de
    RESUME_GUARD) : Espace, le bouton de la pause, un clic sur une vitesse
    et sa touche ne font rien. Elle se voit : une barre au pied de
    l'etiquette, la ligne "Espace : reprendre" eteinte. Ensuite, choisir une
    vitesse relance le temps a cette vitesse, toujours (le joueur : "si tu
    cliques sur le truc de vitesse ? je dirais oui") ; l'autre choix tient
    en une ligne (SPEED_RESUMES)."""
    _prefs(monkeypatch)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st = _valley()
    _quiet(monkeypatch, st)
    _card_at(monkeypatch, st, 2)
    play = _play(st)
    _run(play, 10, speed=5)
    assert st.clock.paused and play.pause_why is not None
    _frames(play)
    hud = play.renderer.hud_hits
    assert hud["pause_guard"] > 0 and _guard_bar(play) > 20, "la barre de la garde, sous l'étiquette"
    dim = _tag_line_glow(play)
    assert dim <= sum(theme.C.cendre), dim
    _space(play)
    assert st.clock.paused
    _click(monkeypatch, play, _center(hud["speeds"][3]))
    assert st.clock.paused and st.clock.speed == 5, "pendant la garde, une vitesse ne fait rien"
    _key(play, pygame.K_2)
    assert st.clock.paused and st.clock.speed == 5, "sa touche non plus"
    _click(monkeypatch, play, _center(hud["pause"]))
    assert st.clock.paused
    _wait(play)
    assert play.renderer.hud_hits["pause_guard"] == 0 and _guard_bar(play) == 0
    lit = _tag_line_glow(play)
    assert lit > dim * 1.15, ("la ligne se rallume", dim, lit)
    _click(monkeypatch, play, _center(hud["speeds"][3]))
    assert not st.clock.paused and st.clock.speed == 3, "ensuite, une vitesse relance, à cette vitesse"
    # Une pause du joueur : la touche d'une vitesse relance aussi.
    _space(play)
    assert st.clock.paused and play.pause_why is None
    _key(play, pygame.K_2)
    assert not st.clock.paused and st.clock.speed == 2
    # L'autre choix, d'une ligne : en pause, une vitesse se choisit seulement.
    monkeypatch.setattr(partie, "SPEED_RESUMES", False)
    _space(play)
    _key(play, pygame.K_4)
    assert st.clock.paused and st.clock.speed == 4
    _space(play)
    assert not st.clock.paused and st.clock.speed == 4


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


def test_the_journal_says_where_the_season_starts_and_the_bar_its_band(monkeypatch):
    """La ligne du calendrier ("Hiver commence.", la simulation) se dit avec
    son lieu ("aux pôles"), au Journal ; la saison de la barre suit la bande
    choisie. Aucune nouvelle sur la carte (2026-12-20, une chose, un endroit :
    la saison venait deux fois en bas a droite)."""
    from src.kora.log import shown_text
    _prefs(monkeypatch)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st = _tall()
    play = _play(st)
    band = st.bands[partie_carte.first_player_band(st)]
    play.selected = band.id
    band.position = offset_to_axial(10, 100)
    st.__dict__.pop("_screen_view", None)
    _frames(play, 2)
    before = play.renderer.hud_hits["season_shown"][0]
    note_all(st, LogKind.SAISON, "Hiver commence.")
    _frames(play)
    assert shown_text(st.log.entries[-1]) == "L'hiver commence aux pôles ; il gagne l'équateur semaine après semaine."
    band.position = offset_to_axial(10, 3)
    _frames(play, 2)
    assert play.renderer.hud_hits["season_shown"][0] is not before, "la barre dit la saison de la bande"
    assert not [t["text"] for t in play.toasts], "rien sur la carte"


def test_the_settings_window_fits_and_says_its_choices(monkeypatch):
    """La fenetre des Reglages, a 1024 x 640 comme a 1920 x 1080 : tout tient
    dans la boite, les boutons ne se touchent pas."""
    for size in ((1024, 640), (1536, 864), (1920, 1080)):
        lay = render_menu.settings_layout(*size)
        bx, by, bw, bh = lay["box"]
        assert by >= 0 and by + bh <= size[1]
        rects = [lay[k] for k in ("toggle", "listen", "pause_decision", "pause_famine", "pause_ecran", "pause_recherche", "close")]
        for r in rects:
            assert bx <= r[0] and r[0] + r[2] <= bx + bw and by <= r[1] and r[1] + r[3] <= by + bh, (size, r)
        for i, a in enumerate(rects):
            for b in rects[i + 1:]:
                assert not (a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]), (a, b)


def test_the_settings_sentences_are_never_cut():
    """2026-12-11, tour 8 bis (le testeur A lisait la phrase de la faim
    coupee ; celle des cartes l'etait aussi, « arrête toujours le te... ») :
    la phrase de chaque arret tient dans la fenetre des Reglages, a la plus
    petite taille de l'ecran comme aux autres (la boite a la meme largeur)."""
    from src.kora import theme

    pygame.init()
    for size in ((1024, 640), (1536, 864), (1920, 1080)):
        lay = render_menu.settings_layout(*size)
        room = lay["box"][2] - 80
        for _key, _kind, label, always in render_menu.PAUSE_ROWS:
            width = theme.font("mini").size(always)[0]
            assert width <= room, (size, always, width, room)
        # La ligne du bas (2026-12-20 : coupee, vue en jouant).
        assert theme.font("mini").size(render_menu.PAUSE_FOOT)[0] <= lay["box"][2] - 60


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
            # Le but SOUS la fiche (2026-12-12, tour 8 ter) : son etiquette se
            # pose a cote de lui, tout entiere sous la fiche (sa fenetre les
            # montre ensemble) ou tout entiere dehors, jamais a cheval sur son
            # bord ni sur autre chose.
            card = r.band_hits.get("box")
            under = card and card[0] <= ex <= card[0] + card[2] and card[1] <= ey <= card[1] + card[3]
            if under:
                assert theme.overlap(spot, card) in (0, spot[2] * spot[3]), (ex, ey, spot, card)
                assert not any(theme.overlap(spot, a) for a in avoid if tuple(a) != tuple(card)), (ex, ey, spot)
                continue
            assert not any(theme.overlap(spot, a) for a in avoid), (ex, ey, spot)


def test_an_answer_read_in_the_middle_of_a_week_is_never_kept(monkeypatch):
    """2026-12-21 : tick_count avance au milieu du pas, les savoirs du mois
    s'ouvrent apres. Une image prise entre les deux gardait « rien a choisir »
    toute la semaine (vu une fois, la machine chargee)."""
    from src.kora import learning, render
    st, ready = _valley(), []
    monkeypatch.setattr(learning, "available", lambda state, tid: list(ready))
    assert not render.learnable_now(st)
    st.tick_count += 1
    st.__dict__["_mid_step"] = True
    assert not render.learnable_now(st)
    ready.append("cueillette")
    del st.__dict__["_mid_step"]
    assert render.learnable_now(st), "la semaine finie, la vraie réponse"


def test_the_decisions_forget_a_week_undone(monkeypatch):
    """2026-12-21 : les fiches des decisions refaites au milieu d'une semaine
    que la pause defait disaient la semaine suivante, l'alerte la semaine
    montree (« dans 28 sem., il manquera 3 » ; « dans 27 sem., il manquera 2 »)."""
    from src.kora import render_decisions
    st = _valley()
    play = _play(st)
    monkeypatch.setattr(render_decisions, "_row", lambda state, ui, me, did: {"week": state.clock.week, "status": "manque"})
    render_decisions.forget_rows(st)
    st.clock.week += 1
    st.__dict__["_mid_step"] = True
    ahead = dict(render_decisions._rows(play.renderer, st, play.ui))
    del st.__dict__["_mid_step"]
    st.clock.week -= 1
    play._week_undone()
    rows = render_decisions._rows(play.renderer, st, play.ui)
    assert any(row["week"] == st.clock.week + 1 for row in ahead.values())
    assert all(row["week"] == st.clock.week for row in rows.values()), "la semaine montrée, partout"


def test_a_savoir_within_reach_is_said_at_once(monkeypatch):
    """Une partie neuve n'a aucun savoir possible ; les premiers le
    deviennent a la fin de la quatrieme semaine (ici) et rien ne le disait
    fort : le testeur a perdu 38 semaines (2026-12-08, quatrieme tour). A
    cette fin de semaine, rien a l'etude : le bouton « Choisir un savoir » de
    la barre, qui ouvre l'arbre d'un clic, et lui seul (2026-12-20, une
    chose, un endroit : avant, une nouvelle et une alerte en plus). Un savoir
    fini : une seule nouvelle, courte."""
    from src.kora import learning
    _prefs(monkeypatch, {"pause_recherche": True})
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st = _valley()
    _quiet(monkeypatch, st)
    play = _play(st)
    assert not learning.available(st, st.viewer)
    assert "savoir" not in play.renderer.hud_hits, "rien à choisir : pas de bouton"
    seen_at = None
    st.clock.set_speed(3)
    for _ in range(3000):
        _frames(play)
        if seen_at is None and "savoir" in play.renderer.hud_hits:
            seen_at = st.tick_count
        if st.tick_count >= 6 or (st.clock.paused and not play.runner.busy):
            break
    _frames(play, 2)
    assert learning.available(st, st.viewer) and "savoir" in play.renderer.hud_hits and (seen_at or 0) <= 5, seen_at
    assert not any(t.get("action") == "tab_savoirs" for t in play.toasts), [t["text"] for t in play.toasts]
    assert not any(action == "tab_savoirs" for _rect, action in play.renderer.alert_hits), play.renderer.alert_hits
    # Un clic sur lui ouvre l'arbre.
    st.clock.paused = True
    _between(play)
    _frames(play)
    _click(monkeypatch, play, _center(play.renderer.hud_hits["savoir"]))
    assert play.side_panel == "savoirs"
    # Un savoir choisi, presque fini ; fini, une nouvelle le dit, seule.
    tribe = st.tribes[st.viewer]
    pick = learning.available(st, st.viewer)[0]
    tribe.learning = pick
    tribe.progress[pick] = tech.TECHS[pick].cost - 1e-6
    _frames(play)
    # L'arbre ouvert pendant l'arret garde le temps ; ferme, il reprend.
    _key(play, pygame.K_ESCAPE)
    _frames(play, 2)
    _run(play, 1, speed=1)
    _frames(play, 2)
    calls = [t for t in play.toasts if t.get("action") == "tab_savoirs"]
    assert pick in tribe.knowledge and len(calls) == 1, [t["text"] for t in play.toasts]
    assert calls[0]["forms"] == [f"Savoir appris : {tech.TECHS[pick].name}."], calls[0]["forms"]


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


# --- arreter une marche ------------------------------------------------------------


def _applied(play, most=200):
    """Les images jusqu'a ce que les ordres donnes s'appliquent (en pause au
    milieu d'une semaine, a la fin du pas en cours : TickRunner.after)."""
    for _ in range(most):
        if not play.runner.waiting:
            return
        _frames(play)
    raise AssertionError("l'ordre ne s'applique pas")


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


# --- la colonne et les nouvelles ne bougent pas sous la souris ----------------------


def test_a_clan_is_called_a_clan_in_the_orders(monkeypatch):
    """2026-12-09, sixieme tour (le testeur, essai2 0009 : "La bande
    s'arrête" pour un clan). Les textes des ordres disent ce qu'est l'unite
    (bands.unit_word) : "Le clan s'arrête là où il est", "Le clan est en
    repli", "Scinder : le clan se partage en deux", "la réserve du clan" ;
    la bande du chef reste "la bande"."""
    from src.kora import bands, commands, orders
    _prefs(monkeypatch)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st = _valley()
    _quiet(monkeypatch, st)
    play = _play(st)
    chief = st.bands[play.selected]
    nid = split_band(st, chief.id)
    clan = st.bands[nid]
    assert bands.unit_word(st, chief) == ("la bande", True) and bands.unit_word(st, clan) == ("le clan", False)
    col, row = axial_to_offset(clan.position)
    assert set_goto(st, clan.id, offset_to_axial(col, row + 15)) and clan.path
    play.selected = clan.id
    st.clock.paused = True
    _frames(play, 2)
    # La bulle du bouton Arreter le dit aussi.
    rect = play.renderer.band_hits["buttons"].get("halt")
    assert rect is not None
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: _center(rect))
    _frames(play, 2)
    seen = theme.tips_seen()
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    # Un clic sur le clan ne l'arrete plus (2026-12-12, tour 8 ter) : la bulle ne le dit plus.
    assert seen and seen[-1][1] == ["Arrêter [Q]", "Le clan reste là où il est."], seen
    play.toasts.clear()
    _key(play, pygame.K_q)
    _applied(play)
    _frames(play)
    assert not clan.path
    assert any(t["text"] == "Le clan s'arrête là où il est." for t in play.toasts), [t["text"] for t in play.toasts]
    said = orders.hints(st, clan.id)
    assert said["split"].startswith("Deux moitiés") and "la réserve du clan" in said["withdraw"], said
    assert not any("la bande" in said[k] for k in ("split", "withdraw", "camp")), said
    clan.retreating = True
    out = commands.apply(st, commands.make(st.viewer, "goto", clan.id, clan.position.q, clan.position.r))
    assert out["msg"] == "Le clan est en repli.", out
    assert "la réserve de la bande" in orders.hints(st, chief.id)["withdraw"]
    # Le conseil de la famine (situations.winter_tips, en jouant le
    # 2026-12-09 : "Scindez la bande et menez une moitié ailleurs" pour un clan).
    # Le plan d'hiver du peuple (essai/nombres, tour 6) ecrit ses phrases avec
    # situations._name, qui lit bands.unit_word : "scindez-le", "il".
    from src.kora import situations
    who, it, she = situations._name(st, clan)
    assert who.startswith("le clan ") and (it, she) == ("le", "il"), (who, it, she)
    tips = situations.winter_tips(st, clan, {"crowded": True, "shared": False})
    assert all("-la " not in t and " elle " not in t for t in tips), tips


def _alerts(monkeypatch, keys):
    """Les alertes de la colonne, tenues par le test (objectifs.alertes) :
    keys, une liste que le test change."""
    from src.kora import objectifs

    def alertes(state):
        return [
            {"key": k, "text": f"Alerte {k}", "tone": "alerte", "icon": "savoir", "action": "tab_savoirs"}
            for k in keys
        ]

    monkeypatch.setattr(objectifs, "alertes", alertes)


def _moved_up(before, after):
    return after[1] < before[1]


def test_the_left_column_does_not_close_up_under_the_mouse(monkeypatch):
    """2026-12-08, cinquieme tour (le testeur : l'alerte "Aucun savoir à
    l'étude" partie, la carte d'evenement dessous est montee de 47 px ; son
    clic, vise sur elle, est tombe sur la carte du monde : une marche de
    quatre semaines). Une alerte qui part ne fait pas remonter la carte
    tant que la souris est sur la colonne, ou y etait il y a moins de
    STACK_HOLD secondes : sa place reste vide. Ensuite la colonne se
    resserre ; un clic sur la carte du monde la ou la carte se tenait il y a
    moins de STACK_MOVED secondes ne donne pas d'ordre ; plus tard, si."""
    _prefs(monkeypatch)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st = _valley()
    _quiet(monkeypatch, st)
    keys = ["a", "b"]
    _alerts(monkeypatch, keys)
    play = _play(st)
    band = st.bands[play.selected]
    inst = events._new_instance(st, events.EVENTS[TEST_CARD], st.viewer, partie_carte.first_player_band(st))
    assert events.fire(st, inst)
    st.clock.paused = True
    _frames(play, 2)
    card = play.renderer.event_hits[inst.uid]
    second = next(r for r, _a in play.renderer.alert_hits if r[1] > play.renderer.alert_hits[0][0][1])
    # La souris sur la carte ; la premiere alerte s'en va.
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: _center(card))
    _frames(play, 2)
    keys.remove("a")
    _frames(play, 5)
    assert play.renderer.event_hits[inst.uid] == card, "sous la souris, la carte reste où elle est"
    assert [r for r, _a in play.renderer.alert_hits] == [second], "l'autre alerte aussi : la place vide reste"
    # La souris s'en va : encore un instant, puis la colonne se resserre.
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    _wait(play, layout.STACK_HOLD - 0.4)
    assert play.renderer.event_hits[inst.uid] == card, "un instant après, elle tient encore"
    _wait(play, 0.6)
    now = play.renderer.event_hits[inst.uid]
    assert _moved_up(card, now), (card, now)
    # Le clic vise sur la carte, a sa place d'avant : pas d'ordre.
    clicks = _map_clicks(monkeypatch, play)
    spot = (card[0] + card[2] // 2, card[1] + card[3] - 4)
    assert not (now[1] <= spot[1] <= now[1] + now[3]), "le clic tombe hors de la carte remontée"
    _click(monkeypatch, play, spot)
    assert not clicks and not band.path, "là où la carte était il y a un instant : pas d'ordre"
    assert play.ui["event_open"] is None
    # Plus tard, le meme clic va a la carte du monde.
    _wait(play)
    _click(monkeypatch, play, spot)
    assert clicks == [spot]


def test_the_column_hidden_under_a_panel_waits_to_be_seen(monkeypatch):
    """Le cas du testeur : l'arbre des savoirs ouvert, il choisit un savoir ;
    l'alerte "Aucun savoir à l'étude" part SOUS le panneau ; Echap le ferme
    et il clique la carte d'evenement la ou il l'avait vue. Cachee, la
    colonne ne bouge pas (le joueur ne la voit pas changer) : la carte est
    encore la, le clic l'ouvre."""
    _prefs(monkeypatch)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st = _valley()
    _quiet(monkeypatch, st)
    keys = ["savoir"]
    _alerts(monkeypatch, keys)
    play = _play(st)
    inst = events._new_instance(st, events.EVENTS[TEST_CARD], st.viewer, partie_carte.first_player_band(st))
    assert events.fire(st, inst)
    st.clock.paused = True
    _frames(play, 2)
    card = play.renderer.event_hits[inst.uid]
    play.open_savoirs()
    _frames(play, 3)
    keys.clear()
    _wait(play, layout.STACK_HOLD + 1.0)
    _key(play, pygame.K_ESCAPE)
    assert play.side_panel is None
    _wait(play, 0.9)
    assert play.renderer.event_hits[inst.uid] == card, "le panneau fermé, la carte est encore où il l'a vue"
    _click(monkeypatch, play, _center(card))
    assert play.ui["event_open"] == inst.uid


def test_the_news_do_not_close_up_under_the_mouse(monkeypatch):
    """La meme famille, en bas a droite (le testeur : un clic vise sur "Un
    savoir est à votre portée" est tombe sur "Risque : la disette", descendue
    a sa place). Sous la souris, une nouvelle qui part laisse sa place vide ;
    la souris partie, la pile se resserre, et un clic sur la carte du monde
    la ou une nouvelle se tenait il y a un instant ne donne pas d'ordre."""
    _prefs(monkeypatch)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st = _valley()
    _quiet(monkeypatch, st)
    play = _play(st)
    band = st.bands[play.selected]
    st.clock.paused = True
    play.toasts.clear()
    play.toast("Une nouvelle d'en haut.")
    play.toast("Une nouvelle d'en bas.")
    _frames(play, 20)
    rects = {t["text"]: r for r, t, _l in play.renderer.toast_rects}
    top, low = rects["Une nouvelle d'en haut."], rects["Une nouvelle d'en bas."]
    assert top[1] < low[1]
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: _center(top))
    _frames(play, 2)
    play.toasts[:] = [t for t in play.toasts if t["text"] != "Une nouvelle d'en bas."]
    _frames(play, 5)
    rects = {t["text"]: r for r, t, _l in play.renderer.toast_rects}
    assert rects == {"Une nouvelle d'en haut.": top}, "sous la souris, elle ne descend pas"
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    _wait(play, layout.STACK_HOLD + 0.2)
    now = next(r for r, t, _l in play.renderer.toast_rects)
    assert now[1] > top[1], "la souris partie, la pile se resserre"
    clicks = _map_clicks(monkeypatch, play)
    spot = (top[0] + top[2] // 2, top[1] + 4)
    assert not (now[1] <= spot[1] <= now[1] + now[3])
    _click(monkeypatch, play, spot)
    assert not clicks and not band.path, "là où la nouvelle était il y a un instant : pas d'ordre"


def test_the_news_do_not_close_up_under_the_mouse_on_an_empty_place(monkeypatch):
    """2026-12-08, cinquieme tour, en jouant (images 0088 a 0092) : la souris
    sur la nouvelle du BAS ; elle part, sa place reste vide ; la souris est
    encore la, sur la place vide (hors de la boite des nouvelles qui
    restent) : 1,5 s plus tard la pile se resserrait et "Risque : la
    disette" descendait sous elle. La boite de la pile va jusqu'a son bord
    (layout.StackHold, anchor) : la place vide est encore la pile."""
    _prefs(monkeypatch)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st = _valley()
    _quiet(monkeypatch, st)
    play = _play(st)
    st.clock.paused = True
    play.toasts.clear()
    play.toast("Une nouvelle d'en haut.")
    play.toast("Une nouvelle d'en bas.")
    for t in play.toasts:
        t["life"] = 30.0
    _frames(play, 20)
    rects = {t["text"]: r for r, t, _l in play.renderer.toast_rects}
    top, low = rects["Une nouvelle d'en haut."], rects["Une nouvelle d'en bas."]
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: _center(low))
    _frames(play, 2)
    play.toasts[:] = [t for t in play.toasts if t["text"] != "Une nouvelle d'en bas."]
    _wait(play, layout.STACK_HOLD + 1.0)
    rects = {t["text"]: r for r, t, _l in play.renderer.toast_rects}
    assert rects == {"Une nouvelle d'en haut.": top}, "la souris sur la place vide : rien ne descend sous elle"
    # La souris reste ; les nouvelles qui arrivent vont au bout, et jamais
    # hors du bloc : plutot que d'en perdre une, la pile se resserre.
    for i in range(30):
        play.toast(f"Une nouvelle de plus, la {i + 1}e.")
        play.toasts[-1]["life"] = 30.0
        _frames(play, 3)
        drawn = {t["text"] for _r, t, _l in play.renderer.toast_rects}
        assert {t["text"] for t in play.toasts} <= drawn, (i, drawn)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    _wait(play, layout.STACK_HOLD + 0.2)
    bottoms = [r[1] + r[3] for r, t, _l in play.renderer.toast_rects]
    assert max(bottoms) > low[1], "la souris partie, la pile se resserre"


# --- les nouvelles qui disent un etat --------------------------------------------------


def test_a_state_is_never_a_news(monkeypatch):
    """2026-12-08, cinquieme tour (le testeur : "À décider : Le grand
    troupeau" restait apres la decision, en pause, ou les nouvelles ne
    vieillissent pas ; "Risque : la disette" a cote de "La crise est
    surmontée ... Tout redevient comme avant"). Depuis le 2026-12-20, un etat
    n'est plus une nouvelle : une carte a decider est dans la colonne, un
    risque a son medaillon ou son alerte, la base des nombres son onglet ; le
    Journal garde les lignes. La crise surmontee dont le risque revient deja
    ne dit toujours pas "Tout redevient"."""
    from src.kora.gamestate import note
    _prefs(monkeypatch)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st = _valley()
    _quiet(monkeypatch, st)
    fired = _card_at(monkeypatch, st, 1)
    play = _play(st)
    _run(play, 3)
    assert fired
    _frames(play, 10)
    assert fired[0] in play.renderer.event_hits, "la carte est dans la colonne"
    me = st.viewer
    st.situation_risks = {me: [["revolte", "Les champs grondent."]]}
    note(st, LogKind.SURVIE, "Risque : la révolte des cultivateurs. Les champs grondent.", to=me)
    tribe = st.tribes[me]
    tribe.base = None
    note(st, LogKind.DECOUVERTE, "Vos nombres attendent leur base : Pays [N], onglet « Lois ».", to=me)
    _frames(play, 2)
    for head in ("À décider", "Risque", "Vos nombres attendent"):
        assert not any(t["text"].startswith(head) for t in play.toasts), (head, [t["text"] for t in play.toasts])
    assert len([e for e in st.log.entries if e.text.startswith(("Risque", "Vos nombres"))]) >= 2, "le Journal les garde"
    # La crise surmontee, son risque deja revenu.
    st.situation_risks = {me: [["disette", "Les vivres manqueront."]]}
    note(st, LogKind.DECOUVERTE, "La crise est surmontée : la disette est derrière vous. Tout redevient comme avant.", to=me)
    _frames(play, 2)
    over = [t["text"] for t in play.toasts if t["text"].startswith("La crise est surmontée")]
    assert over and "Tout redevient" not in over[0] and "revient" in over[0], over


def test_a_news_that_comes_with_the_pause_finishes_arriving(monkeypatch):
    """2026-12-08, cinquieme tour, en jouant (image 0021) : en pause les
    nouvelles ne vieillissent pas, et celle venue avec la pause restait a
    mi-glissement, decalee de 30 pixels des autres, toute la pause. Elle finit
    d'arriver (partie.TOAST_SETTLE), puis ne vieillit plus."""
    from src.kora.gamestate import note
    _prefs(monkeypatch)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st = _valley()
    _quiet(monkeypatch, st)
    play = _play(st)
    st.clock.paused = True
    _frames(play, 2)
    note(st, LogKind.DECOUVERTE, "Nouveau savoir : Cueillette. +10 % de cueillette.", to=st.viewer)
    # Une nouvelle plus ancienne, arrivee depuis longtemps (le bord des autres).
    old = "Les Nomou et les Akor font la paix."
    play.toasts.insert(0, {"text": old, "age": 1.0, "seq": -1, "hex": None, "combat": False, "kind": "politique", "key": None, "texts": [old]})
    _wait(play, 3.0)
    rects = [(x, w, t["text"]) for (x, y, w, h), t, _lines in play.renderer.toast_rects]
    assert any(r[2] == old for r in rects), rects
    assert any("Cueillette" in r[2] for r in rects), rects
    edges = {x + w for x, w, _text in rects}
    assert len(edges) == 1, f"toutes les nouvelles finissent au même bord : {rects}"
    _wait(play, 10.0)
    assert any("Cueillette" in t["text"] for t in play.toasts), "en pause, elle reste"


# --- une carte ne se decide jamais seule parce que le temps a repris trop tot ----------


def test_a_card_is_never_decided_alone_because_time_resumed_too_early(monkeypatch):
    """2026-12-08, cinquieme tour (le testeur, images 0043 a 0046 : deux
    cartes la meme semaine ; il repond a celle qui a arrete le temps ; la
    pause reste pour l'autre ; son Espace, 0,7 s plus tard, relance le temps ;
    seize semaines apres, "Décidé d'office"). La garde compte depuis que
    l'autre carte devient la cause (son ARRIVEE pour le joueur). Relance, le
    temps ne s'arrete plus pour son arrivee (une pause par cause,
    2026-12-09) ; a sa derniere semaine, il s'arrete et, jamais ouverte, la
    carte S'OUVRE : elle ne se decide jamais d'office sans avoir ete ouverte."""
    _prefs(monkeypatch)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st = _valley()
    _quiet(monkeypatch, st)
    real, fired = events.weekly, []

    def weekly(state):
        real(state)
        if state.tick_count == 2 and not fired:
            for _ in range(2):
                inst = events._new_instance(state, events.EVENTS[TEST_CARD], state.viewer, partie_carte.first_player_band(state))
                assert events.fire(state, inst)
                fired.append(inst.uid)

    monkeypatch.setattr(events, "weekly", weekly)
    play = _play(st)
    _run(play, 10)
    assert st.clock.paused and play.pause_why == ("decision", fired[-1]), play.pause_why
    _wait(play)
    _answer(monkeypatch, play, fired[-1])
    _frames(play)
    assert st.clock.paused and play.pause_why == ("decision", fired[0]), "l'autre carte garde la pause"
    # Espace au meme instant : la garde compte depuis maintenant.
    _space(play)
    assert st.clock.paused, "la carte vient d'arriver pour le joueur : Espace n'y fait rien"
    _wait(play, 0.7)
    # Rien fait depuis que l'autre carte est la cause : Espace la redit
    # (partie.STOP_TOLD, tour 8 bis) ; l'appui suivant relance.
    _space(play)
    assert st.clock.paused and play.stop_told == "Espace"
    _space(play)
    assert not st.clock.paused
    assert _run(play, 3) == 3 and not st.clock.paused, "une pause par cause : son arrivée ne l'arrête plus"
    deadline = events.find(st, fired[0]).deadline
    _run(play, 60)
    assert st.clock.paused and play.pause_why == ("decision", fired[0]) and deadline - st.tick_count == 1
    assert _opened(play, fired[0]), "sa dernière semaine, jamais ouverte : elle s'ouvre"
    _resume(play)
    _run(play, 3)
    assert events.find(st, fired[0]) is None, "ouverte, puis à son échéance : d'office"


def test_a_card_stops_time_once_before_it_is_decided_alone(monkeypatch):
    """2026-12-08, cinquieme tour, en jouant (an 6, images 0017 a 0022) : la
    carte vue, Espace, et deux secondes plus tard a la vitesse 3 seize
    semaines etaient passees : "Décidé d'office (Une querelle de
    chasseurs)". Avant la semaine ou elle se deciderait seule, le temps
    s'arrete une fois pour elle et sa ligne de la colonne passe au rouge
    (render_panels.card_last ; 2026-12-20 : une nouvelle le redisait) ;
    relance, elle se decide."""
    _prefs(monkeypatch)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st = _valley()
    _quiet(monkeypatch, st)
    fired = _card_at(monkeypatch, st, 2)
    play = _play(st)
    _run(play, 10)
    assert fired and st.clock.paused and play.pause_why == ("decision", fired[0])
    inst = events.find(st, fired[0])
    _resume(play)
    _run(play, events.CARD_WEEKS + 10)
    assert st.clock.paused and play.pause_why == ("decision", fired[0]), (st.tick_count, play.pause_why)
    assert inst.deadline - st.tick_count == 1, (inst.deadline, st.tick_count)
    assert _opened(play, fired[0]), "jamais ouverte : sa dernière semaine l'ouvre"
    _frames(play, 3)
    assert render_panels.card_last(inst.deadline - st.tick_count)
    _resume(play)
    done = _run(play, 3)
    assert done == 3 and not st.clock.paused, (done, play.pause_why)
    assert events.find(st, fired[0]) is None, "relancée, elle se décide d'office"


def test_a_last_week_waits_its_turn_behind_a_new_card(monkeypatch):
    """La derniere semaine d'une carte et une carte nouvelle, la meme
    semaine : la nouvelle est la cause de la pause ; repondue, la pause
    passe a l'autre (sa derniere semaine), qui ne se decide pas seule."""
    _prefs(monkeypatch)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st = _valley()
    _quiet(monkeypatch, st)
    real, fired = events.weekly, []

    def weekly(state):
        real(state)
        first = events.find(state, fired[0]) if fired else None
        if state.tick_count == 2 and not fired or first is not None and state.tick_count == first.deadline - 1 and len(fired) == 1:
            inst = events._new_instance(state, events.EVENTS[TEST_CARD], state.viewer, partie_carte.first_player_band(state))
            assert events.fire(state, inst)
            fired.append(inst.uid)

    monkeypatch.setattr(events, "weekly", weekly)
    play = _play(st)
    _run(play, 10)
    assert fired and play.pause_why == ("decision", fired[0])
    _resume(play)
    _run(play, events.CARD_WEEKS + 10)
    assert len(fired) == 2 and play.pause_why == ("decision", fired[1]), (fired, play.pause_why)
    _wait(play)
    _answer(monkeypatch, play, fired[1])
    _frames(play)
    assert st.clock.paused and play.pause_why == ("decision", fired[0]), "la carte de la dernière semaine garde la pause"
    assert events.find(st, fired[0]) is not None
    assert _opened(play, fired[0]), "jamais ouverte : elle s'ouvre"


def test_a_card_hidden_under_a_panel_opens_at_its_last_week(monkeypatch):
    """2026-12-08, cinquieme tour, en jouant (images 0033 a 0039) : l'arbre
    des savoirs ouvert, une carte arrive ; "Pause : décision" en haut, la
    carte dessous, jamais montree ; Espace, et seize semaines plus tard :
    "Décidé d'office (L'étoile chevelue)". Le temps ne s'arrete qu'une fois
    pour son arrivee ; a sa derniere semaine, il s'arrete et la carte
    s'ouvre, par-dessus l'arbre."""
    _prefs(monkeypatch)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st = _valley()
    _quiet(monkeypatch, st)
    fired = _card_at(monkeypatch, st, 2)
    play = _play(st)
    _key(play, pygame.K_t)
    assert play.side_panel == "savoirs"
    _run(play, 10)
    assert fired and st.clock.paused and play.pause_why == ("decision", fired[0]), play.pause_why
    # Peu apres l'arret (partie.STOP_SEEN_S : passe ce temps, l'arret a ete
    # vu et Espace relance du premier coup ; 2026-12-12, tour 8 quater).
    _wait(play, partie.STOP_SEEN_S - 1.5)
    _space(play)
    assert st.clock.paused, "rien fait depuis l'arrêt : Espace le redit (tour 8 bis)"
    _space(play)
    assert not st.clock.paused
    assert _run(play, 3) == 3 and not st.clock.paused
    _run(play, 60)
    assert st.clock.paused and play.pause_why == ("decision", fired[0])
    _frames(play)
    assert play.side_panel == "savoirs"
    assert _opened(play, fired[0]), "elle s'ouvre"
    _frames(play)
    assert play.renderer.event_hits.get("modal"), "elle s'ouvre, dessinée par-dessus l'arbre"


def test_the_pause_bubble_is_three_short_lines_at_most():
    """La bulle de l'etiquette de la pause (2026-12-09, le joueur : des
    donnees, pas des paves ; elle faisait cinq lignes) : trois lignes au
    plus, chacune tient sur une ligne de la bulle ; les touches entre
    crochets. Pour chaque cause : une carte, une carte puis une famine, une
    famine, la pause du joueur ; avec un nom de bande long."""
    pygame.init()
    r = Renderer(pygame.display.set_mode((W, H)))
    clock = SimpleNamespace(paused=True, speed=3)
    for why, who in (("décision", ""), ("décision + faim", ""), ("faim", "Le clan de Nearsen-la-Grande"), ("", "")):
        r.pause_why, r.pause_who, r.pause_guard = why, who, 0.0
        r.pause_hint, r.pause_more = ("réunissez-le à la bande d'Ilta-la-Sage", 2) if who else ("", 0)
        lay = {"speeds": {1: (300, 9, 30, 34)}, "pause": (300, 9, 60, 34)}
        r._draw_pause_tag(clock, lay, 1100, -50, -50)
        x, y, w, h = lay["pause_tag"]
        lines, _tag = r._draw_pause_tag(clock, lay, 1100, x + 5, y + 5)
        rows = [row for text, _c, role in theme.with_terms(lines) for row in theme.wrap(theme.font(role), text, 340 - 24)]
        assert len(rows) <= 3, (why, rows)
        assert any("[" in text for text, _c, _r in lines), (why, "les touches entre crochets")
        if why:
            assert any("Réglages" in text for text, _c, _r in lines), (why, "les reglages des arrets se disent")


def test_the_tutorial_takes_a_card_pause_and_its_famine_is_told_once(monkeypatch):
    """tutoriel._hold_time (l'agent de l'arbre, sixieme tour) prend a son
    compte la pause d'une carte ; une famine de la meme semaine attendait la
    carte (il a demande les deux arrets) : elle se dit maintenant
    (« Pause : faim ») ; le temps relance, elle ne l'arretera pas une seconde
    fois, meme quand la carte est decidee (une pause par cause)."""
    from src.kora import tutoriel
    _prefs(monkeypatch)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st = _valley()
    _quiet(monkeypatch, st)
    play = _play(st)
    band = partie_carte.first_player_band(st)
    # Sa faim la menace toujours (l'etiquette suit sa cause : Play._famine_still).
    monkeypatch.setattr(partie.Play, "_hungry", lambda self, b: True)
    inst = events._new_instance(st, events.EVENTS[TEST_CARD], st.viewer, band)
    assert events.fire(st, inst)
    play._auto_pause(("decision", inst.uid), set())
    play.famine_pending = band
    _frames(play)
    assert play.renderer.pause_why == "décision + faim"
    tutoriel._hold_time(play)
    _frames(play)
    assert st.clock.paused and play.pause_why == ("famine", band)
    assert play.renderer.pause_why == "faim"
    _resume(play)
    assert not st.clock.paused and play.famine_pending is None
    st.clock.paused = True
    from src.kora import commands
    play.issue(commands.make(st.viewer, "event", inst.uid, 0))
    _frames(play, 3)
    _order_done(play)
    assert events.find(st, inst.uid) is None
    assert play.pause_why is None, play.pause_why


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


# --- en pause, rien ne recule ni n'avance a l'ecran (tour 6 ter) ---------------------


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


# --- rien ne se decide sans avoir ete montre (2026-12-10, tour 7) ----------------------


def test_a_card_never_opened_opens_at_its_last_week(monkeypatch):
    """L'arret des cartes voulu (le testeur, 2026-12-08 : deux cartes sur deux
    « Décidé d'office » sans s'etre ouvertes) : la carte arrive, le temps
    s'arrete ; relance sans la lire, il s'arrete encore a sa derniere semaine,
    et elle s'ouvre. Refermee sans reponse, relance : elle se decide d'office
    (elle a ete montree). L'arret enleve : tests/test_le_joueur_tient_le_
    temps.py."""
    _prefs(monkeypatch)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st = _valley()
    _quiet(monkeypatch, st)
    fired = _card_at(monkeypatch, st, 2)
    play = _play(st)
    assert play.settings.pauses["decision"] is True
    assert _run(play, 3) == 2 and fired and st.clock.paused, "son arrivée arrête le temps"
    _wait(play, partie.STOP_SEEN_S + 0.1)
    st.clock.paused, play.pause_why = False, None
    deadline = events.find(st, fired[0]).deadline
    _run(play, deadline)
    assert st.clock.paused and play.pause_why == ("decision", fired[0]), (st.tick_count, play.pause_why)
    assert deadline - st.tick_count == 1, ("sa dernière semaine", deadline, st.tick_count)
    assert _opened(play, fired[0]), "elle s'ouvre"
    _resume(play)
    assert _run(play, 3) == 3 and not st.clock.paused
    assert events.find(st, fired[0]) is None, "montrée, elle s'est décidée d'office à son échéance"


def test_too_many_cards_show_the_oldest_before_it_is_decided(monkeypatch):
    """events.MAX_PENDING cartes en attente : la suivante qui arrive ferait
    decider d'office la plus ancienne (events.fire). Jamais ouverte, elle se
    montre d'abord : le temps s'arrete a la fin de la semaine ou elles sont
    trop, et elle s'ouvre (l'arret des cartes voulu)."""
    _prefs(monkeypatch)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st = _valley()
    _quiet(monkeypatch, st)
    play = _play(st)
    band = partie_carte.first_player_band(st)
    uids = []
    for _ in range(events.MAX_PENDING):
        inst = events._new_instance(st, events.EVENTS[TEST_CARD], st.viewer, band)
        assert events.fire(st, inst)
        uids.append(inst.uid)
    play.cards_seen = play._cards_now()  # leur arrivee a deja arrete le temps
    _run(play, 2)
    oldest = events.pending(st, st.viewer)[0].uid
    assert st.clock.paused and play.pause_why == ("decision", oldest), play.pause_why
    assert _opened(play, oldest), "la plus ancienne se montre"


def test_two_cards_at_their_last_week_open_one_after_the_other(monkeypatch):
    """Deux cartes jamais ouvertes, la meme derniere semaine : la premiere
    s'ouvre ; refermee sans reponse (Echap), la suivante s'ouvre aussitot ;
    refermee, le temps reste arrete (c'etait la pause venue seule)."""
    _prefs(monkeypatch)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st = _valley()
    _quiet(monkeypatch, st)
    play = _play(st)
    band = partie_carte.first_player_band(st)
    uids = []
    for _ in range(2):
        inst = events._new_instance(st, events.EVENTS[TEST_CARD], st.viewer, band)
        assert events.fire(st, inst)
        uids.append(inst.uid)
    deadline = events.find(st, uids[0]).deadline
    assert events.find(st, uids[1]).deadline == deadline
    play.cards_seen = play._cards_now()  # leur arrivee a deja arrete le temps
    _run(play, deadline)
    assert st.clock.paused and deadline - st.tick_count == 1, (st.tick_count, deadline)
    first = _shown(play)
    assert first in uids, first
    _wait(play)
    _key(play, pygame.K_ESCAPE)
    _frames(play)
    second = _shown(play)
    assert second in uids and second != first, ("la suivante s'ouvre", first, second)
    _key(play, pygame.K_ESCAPE)
    _frames(play)
    assert play.ui["event_open"] is None and st.clock.paused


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


# --- le tour 8 (2026-12-11) : un grand ecran arrete le temps -------------------------


def _tag(play):
    """Ce que dit l'etiquette de la pause dessinee (son titre), ou None."""
    head = play.renderer.hud_hits.get("pause_head")
    return head[0] if "pause_tag" in play.renderer.hud_hits and head else None


def test_a_big_screen_that_hides_the_map_stops_time_and_gives_it_back(monkeypatch):
    """L'ARBRE DES SAVOIRS N'ARRETAIT PAS LE TEMPS (2026-12-11, le testeur B :
    ouvert a la vitesse 5, plus d'un an passe derriere lui). En solo, un grand
    ecran qui cache la carte (l'arbre, Decisions, Pays...) arrete le temps qui
    tournait, la barre dit pourquoi (« Pause : savoirs ») ; le fermer le
    relance. Une pause du joueur reste une pause ; le temps relance l'ecran
    ouvert continue apres lui. Son reglage l'enleve."""
    box = _prefs(monkeypatch)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st = _valley()
    _quiet(monkeypatch, st)
    play = _play(st)
    assert _run(play, 3) == 3
    st.clock.set_speed(5)
    _frames(play, 5)
    # L'arbre (T) : le temps s'arrete, l'etiquette dit pourquoi.
    _key(play, pygame.K_t)
    assert play.side_panel == "savoirs"
    week = st.tick_count
    _wait(play, 2.0)
    assert st.clock.paused and st.tick_count == week, ("le temps ne passe pas derrière l'arbre", week, st.tick_count)
    assert _tag(play) == "Pause : savoirs", play.renderer.hud_hits.get("pause_head")
    # Echap le ferme : le temps reprend, a sa vitesse.
    _key(play, pygame.K_ESCAPE)
    assert play.side_panel is None and not st.clock.paused and st.clock.speed == 5
    _wait(play, 1.0)
    assert _goes_on(play, week), "le temps est reparti"
    # Un grand ecran (Decisions) : pareil.
    play.open_screen("decisions")
    _frames(play)
    week = st.tick_count
    _wait(play, 1.0)
    assert st.clock.paused and st.tick_count == week and _tag(play) == "Pause : décisions"
    screens_close = __import__("src.kora.screens", fromlist=["close_all"]).close_all
    screens_close(play.ui)
    _frames(play)
    assert not st.clock.paused
    # La pause du joueur reste une pause : l'arbre ouvert puis ferme ne la touche pas.
    _space(play)
    _wait(play)
    assert st.clock.paused and play.pause_why is None
    _key(play, pygame.K_t)
    _key(play, pygame.K_ESCAPE)
    _wait(play, 0.5)
    assert st.clock.paused, "une pause du joueur reste une pause"
    # Relance l'arbre ouvert (Espace) : le temps tourne, et continue apres.
    _space(play)
    _key(play, pygame.K_t)
    assert st.clock.paused
    _space(play)
    assert not st.clock.paused, "Espace relance, l'arbre ouvert"
    week = st.tick_count
    _wait(play, 0.5)
    assert _goes_on(play, week), "l'arbre ouvert, le temps relancé tourne"
    _key(play, pygame.K_ESCAPE)
    assert not st.clock.paused
    # Le reglage l'enleve : l'arbre ouvert, le temps tourne.
    box["pause_ecran"] = False
    play.settings.show()
    play.settings.close()
    _key(play, pygame.K_t)
    week = st.tick_count
    _wait(play, 0.5)
    assert not st.clock.paused and _goes_on(play, week), "le réglage l'enlève : le temps tourne"


# --- tour 8 (2026-12-11) : la faim qui arrete le temps, les arrets regroupes -------------


def _food(monkeypatch, verdict, dead, out=10):
    """Le jugement des vivres (objectifs.band_food) que lit l'avertissement :
    le vrai, son verdict et ses morts prevues remplaces (une liste : le test
    les change en cours de route)."""
    from src.kora import objectifs

    real = objectifs.band_food
    say = {"verdict": verdict, "dead": dead, "out": out}

    def band_food(state, band):
        view = real(state, band)
        if view is None:
            return None
        view = dict(view)
        view["verdict"] = say["verdict"]
        view["prov"] = dict(view.get("prov") or {}, dead=say["dead"], out=say["out"])
        return view

    monkeypatch.setattr(objectifs, "band_food", band_food)
    return say


def test_a_band_at_the_limit_with_no_death_ahead_does_not_stop_time(monkeypatch):
    """2026-12-11, tour 8 (le testeur A : « Arret : la faim s'annonce » pour
    un clan « a la limite » dont la fiche disait « au plus bas 24 vivres »,
    personne ne mourant). A la limite sans un mort prevu : pas d'arret ; les
    memes chiffres avec des morts prevues : le temps s'arrete."""
    st, _season = _desert(monkeypatch)
    band = st.bands[partie_carte.first_player_band(st)]
    band.stock = 10_000.0
    _gestures(monkeypatch, {band.id})
    say = _food(monkeypatch, "juste", 0, out=None)
    play = _play(st)
    assert _run(play, 4) == 4 and not st.clock.paused, ("à la limite, personne ne meurt : pas d'arrêt", play.pause_why)
    # Un manque prevu, si petit soit-il, se dit par ses morts : « vide »
    # (bands.food_verdict, 2026-12-12, tour 8 quater ; « à la limite » veut
    # dire sans un mort).
    say.update(verdict="vide", dead=3, out=10)
    _run(play, 3)
    assert st.clock.paused and play.pause_why == ("famine", band.id), "des morts prévues : l'arrêt"


def test_when_the_deaths_begin_time_stops_once_more(monkeypatch):
    """2026-12-11, tour 8 (le testeur A : averti l'ete, il relance d'un
    Espace ; puis 30 morts sans un arret de plus). Des bandes averties avant
    leurs morts : quand la faim se met a tuer, le temps s'arrete UNE fois de
    plus (« Arrêt : la faim tue »), si un geste la sauve encore ; puis plus
    cet hiver. Sans geste a ce moment : pas d'arret (rien qui serve)."""
    st, _season = _desert(monkeypatch)
    which: set = set()
    _gestures(monkeypatch, which)
    band = st.bands[partie_carte.first_player_band(st)]
    nid = split_band(st, band.id)
    assert nid is not None
    clan = st.bands[nid]
    band.stock = clan.stock = 10_000.0
    which |= {band.id, nid}
    _food(monkeypatch, "vide", 6, out=8)
    play = _play(st)
    _run(play, 3)
    assert st.clock.paused and play.pause_why[0] == "famine", "l'avertissement, avant les morts"
    assert band.famine_tick < st.tick_count - 1 and clan.famine_tick < st.tick_count - 1, "personne n'est encore mort"
    assert set(play.hunger_warned) == {band.id, nid}
    _resume(play)
    assert _run(play, 2) == 2 and not st.clock.paused, "déjà averties"
    # Le clan n'a plus de geste ; sa reserve finie, la faim le tue. Tour 8
    # bis (le testeur A, deux parties sur deux : 16 morts, puis 7, sans un
    # arret ; le plan n'avait plus de geste qui sauve) : le temps s'arrete
    # quand meme, une fois, et la bulle dit les morts a venir.
    which.discard(nid)
    clan.stock = 0.0
    _run(play, 3)
    assert st.clock.paused and play.pause_why == ("famine", nid), ("ses morts commencent, aucun geste : l'arrêt quand même", play.pause_why)
    assert clan.famine_tick >= st.tick_count - 1
    _frames(play, 2)
    x, y, w, h = play.renderer.hud_hits["pause_tag"]
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: (x + w // 2, y + h // 2))
    _frames(play, 2)
    said = [line for _rect, lines in theme.tips_seen() for line in lines]
    assert any(s.startswith("Arrêt : la faim tue") for s in said), said
    assert any(s.startswith("[Clic] y aller : ") and s.endswith("−6 à venir") for s in said), ("sans geste : les morts à venir", said)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    _resume(play)
    assert _run(play, 2) == 2 and not st.clock.paused, "une fois"
    # La bande du chef : un geste la sauve encore ; sa faim se met a tuer.
    band.stock = 0.0
    _run(play, 3)
    assert st.clock.paused and play.pause_why == ("famine", band.id), ("les morts commencent : un arrêt de plus", play.pause_why)
    assert band.famine_tick >= st.tick_count - 1
    _frames(play, 2)
    x, y, w, h = play.renderer.hud_hits["pause_tag"]
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: (x + w // 2, y + h // 2))
    _frames(play, 2)
    said = [line for _rect, lines in theme.tips_seen() for line in lines]
    assert any(s.startswith("Arrêt : la faim tue") for s in said), said
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    _resume(play)
    assert _run(play, 4) == 4 and not st.clock.paused, "une fois : pas un arrêt par semaine de morts"


def _cards_at(monkeypatch, st, plan):
    """Des cartes a decider qui arrivent a ces semaines : {semaine: (carte,
    semaines pour decider ou None)}."""
    real = events.weekly
    fired = {}

    def weekly(state):
        real(state)
        got = plan.get(state.tick_count)
        if got is not None and state.tick_count not in fired:
            ev = events.EVENTS[got[0]]
            inst = events._new_instance(state, ev, state.viewer, partie_carte.first_player_band(state))
            assert events.fire(state, inst)
            if got[1] is not None:
                inst.deadline = state.tick_count + got[1]
            fired[state.tick_count] = inst.uid

    monkeypatch.setattr(events, "weekly", weekly)
    return fired


def test_stops_less_than_a_season_apart_come_together(monkeypatch):
    """2026-12-11, tour 8 (le testeur A : trois arrets en douze semaines,
    « on ne joue jamais plus de 4 a 8 semaines d'affilee »). Apres un arret
    venu seul, une carte qui n'est pas pressee attend la fin de la saison
    (partie.PAUSE_GROUP_WEEKS) et vient alors, en un arret, avec les autres
    qui ont attendu ; une carte pressee (elle serait decidee avant) arrete le
    temps tout de suite, et emmene celles qui attendaient."""
    _prefs(monkeypatch)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st = _valley()
    _quiet(monkeypatch, st)
    group = partie.PAUSE_GROUP_WEEKS
    fired = _cards_at(monkeypatch, st, {2: ("loups", None), 5: ("loups", None), 8: ("loups", None), 2 + group + 3: ("loups", None), 2 + group + 6: ("loups", 4)})
    play = _play(st)
    _run(play, 10)
    assert st.clock.paused and play.pause_why == ("decision", fired[2]) and st.tick_count == 2
    _answer(monkeypatch, play, fired[2])
    # Decidee, la carte relance le temps : il tourne. N'attendre (la garde
    # d'Espace) que s'il est arrete : attendre pendant qu'il tourne laissait
    # passer des semaines selon la vitesse de la machine (2026-12-13 : sur
    # celle de GitHub, l'arret de la fin de la saison venait pendant l'attente).
    if st.clock.paused:
        _wait(play)
        _space(play)
    # Les cartes des semaines 5 et 8 attendent : pas d'arret avant la fin de la saison.
    done = _run(play, group + 5)
    assert st.clock.paused and st.tick_count == 2 + group, ("une saison après le premier arrêt", st.tick_count, play.pause_why)
    assert play.pause_why == ("decision", fired[8]), play.pause_why
    _answer(monkeypatch, play, fired[8])
    _frames(play, 2)
    assert st.clock.paused and play.pause_why == ("decision", fired[5]), ("l'autre qui attendait, au même arrêt", play.pause_why)
    _answer(monkeypatch, play, fired[5])
    _frames(play, 2)
    if st.clock.paused:
        _wait(play)
        _space(play)
    assert not st.clock.paused
    # 3 semaines apres : une carte qui peut attendre ; 6 semaines apres : une
    # carte de 4 semaines (decidee avant la fin de la saison) : l'arret vient
    # pour elle, et l'autre avec elle.
    _run(play, 10)
    assert st.clock.paused and st.tick_count == 2 + group + 6, (st.tick_count, play.pause_why)
    assert play.pause_why == ("decision", fired[2 + group + 6])
    _answer(monkeypatch, play, fired[2 + group + 6])
    _frames(play, 2)
    assert st.clock.paused and play.pause_why == ("decision", fired[2 + group + 3]), ("celle qui attendait vient avec", play.pause_why)



def test_a_stop_that_came_by_itself_is_seen_from_anywhere(monkeypatch):
    """2026-12-11, tour 8 (le testeur B, vitesse 3 : le temps s'arrete seul
    pendant qu'il lit la carte ; il n'a pas vu l'etiquette, et son Espace,
    pour « mettre en pause », relance le temps). Arrete seul, un cadre a la
    couleur de l'etiquette borde la carte : il bat (plus epais) les
    premieres secondes, puis reste, fin ; au bord de l'ecran, il ne cache
    rien. Le temps relance, ou arrete par le joueur : pas de cadre."""
    from src.kora import render as render_mod
    from src.kora.theme import C

    _prefs(monkeypatch)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st = _valley()
    _quiet(monkeypatch, st)
    _card_at(monkeypatch, st, 2)
    play = _play(st)
    screen = play.renderer.screen
    edge = lambda: tuple(screen.get_at((0, 400))[:3]) == tuple(C.ocre_jaune[:3])  # noqa: E731
    _frames(play, 2)
    assert not edge()
    _run(play, 6)
    assert st.clock.paused and play.pause_why is not None
    _frames(play)
    beat = play.renderer.hud_hits["stop_frame"]
    assert beat > 2 and edge(), ("arrêté seul : le cadre bat", beat)
    _wait(play, render_mod.STOP_FLASH + 0.2)
    assert play.renderer.hud_hits["stop_frame"] == 2 and edge(), "puis il reste, fin"
    # Espace sans un geste depuis l'arret : il le redit, le cadre bat de
    # nouveau (tour 8 bis) ; l'appui suivant relance.
    _space(play)
    _frames(play)
    assert st.clock.paused and play.renderer.hud_hits["stop_frame"] > 2, "Espace sans geste : le cadre bat de nouveau"
    _space(play)
    _frames(play, 2)
    assert not st.clock.paused and not edge(), "le temps relancé : plus de cadre"
    _space(play)
    _wait(play)
    assert st.clock.paused and play.pause_why is None
    assert play.renderer.hud_hits.get("stop_frame") == 0 and not edge(), "arrêté par le joueur : pas de cadre"


def test_space_after_a_stop_the_player_did_not_see_says_it_again(monkeypatch):
    """2026-12-11, tour 8 bis (le testeur B, trois fois sur trois : le temps
    s'arrete seul pendant qu'il lit ; quelques secondes plus tard, son
    Espace, pour « arrêter », le RELANCE ; a la vitesse 5, quatre semaines
    passent). Apres un arret venu seul, sans un geste depuis (ni clic, ni
    autre touche, ni la souris sur l'etiquette), Espace ou une vitesse au
    clavier ne relancent pas : l'arret se redit (le cadre bat de nouveau,
    « Espace encore : reprendre ») ; l'appui suivant relance. Un geste depuis
    l'arret (une touche, un clic) rend a Espace son sens."""
    _prefs(monkeypatch)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st = _valley()
    _quiet(monkeypatch, st)
    group = partie.PAUSE_GROUP_WEEKS
    # Des cartes qui ont le temps (aucune n'arrive a sa derniere semaine).
    _cards_at(monkeypatch, st, {2: ("loups", 80), 2 + group + 2: ("loups", 80), 2 + 2 * group + 4: ("loups", 80),
                                2 + 3 * group + 6: ("loups", 80)})
    play = _play(st)
    _run(play, 6)
    assert st.clock.paused and play.pause_why[0] == "decision"
    # Il lisait autre chose : quelques secondes, la souris immobile ou qui
    # bouge en regardant (ce n'est pas un geste).
    _wait(play, 3.0)
    play._on_event(pygame.event.Event(pygame.MOUSEMOTION, pos=(710, 505), rel=(10, 5), buttons=(0, 0, 0)))
    # La main TRAVERSE l'etiquette en allant au bouton 5 (une image ; la
    # partie jouee du tour 8 bis) : elle ne l'a pas lue, ce n'est pas un geste.
    tx, ty, tw, th = play.renderer.hud_hits["pause_tag"]
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: (tx + tw // 2, ty + th // 2))
    _frames(play, 1)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    _frames(play, 1)
    week = st.tick_count
    _space(play)
    _wait(play, 0.4)
    assert st.clock.paused and st.tick_count == week, "Espace sans un geste depuis l'arrêt : le temps reste arrêté"
    hits = play.renderer.hud_hits
    assert hits["pause_head"][1] == "Espace encore : reprendre", hits["pause_head"]
    assert hits["stop_frame"] > 2, ("l'arrêt se redit : le cadre bat de nouveau", hits["stop_frame"])
    _space(play)
    _frames(play, 2)
    assert not st.clock.paused, "l'appui suivant relance"
    # Une vitesse au clavier, de meme.
    _run(play, group + 4)
    assert st.clock.paused and play.pause_why[0] == "decision", play.pause_why
    _wait(play, 2.0)
    _key(play, pygame.K_5)
    _wait(play, 0.3)
    assert st.clock.paused and play.renderer.hud_hits["pause_head"][1] == "5 encore : reprendre"
    _key(play, pygame.K_5)
    _frames(play, 2)
    assert not st.clock.paused and st.clock.speed == 5
    # Un geste depuis l'arret (une autre touche : F3) : Espace relance d'un coup.
    _run(play, group + 4)
    assert st.clock.paused and play.pause_why[0] == "decision", play.pause_why
    _wait(play, 1.0)
    _key(play, pygame.K_F3)
    _space(play)
    _frames(play, 2)
    assert not st.clock.paused, "un geste depuis l'arrêt : Espace relance"
    # La souris POSEE sur l'etiquette (sa bulle lue) en est un aussi.
    _run(play, group + 4)
    assert st.clock.paused and play.pause_why[0] == "decision", play.pause_why
    _frames(play, 2)
    tx, ty, tw, th = play.renderer.hud_hits["pause_tag"]
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: (tx + tw // 2, ty + th // 2))
    _wait(play, max(partie.TAG_READ_S, partie.RESUME_GUARD) + 0.2)
    assert play.stop_acted, "la souris posée sur l'étiquette : un geste"
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    before = play.pause_why
    _space(play)
    # Espace fait ce qu'il fait apres un geste : il ne redit pas l'arret (les
    # cartes d'avant, non decidees ici, attendent : la suivante se montre).
    assert play.stop_told == "" and (not st.clock.paused or play.pause_why != before), (play.pause_why, play.stop_told)


def _food_by_band(monkeypatch, say):
    """Le jugement des vivres (objectifs.band_food) que lit l'avertissement,
    bande par bande : say[id] = (verdict, morts prevues, vide dans) ; la
    colonne de gauche le lit aussi (sa disette prevue : bands.food_warning,
    la meme prevision dans le jeu)."""
    from src.kora import objectifs

    real = objectifs.band_food
    real_warning = objectifs.food_warning

    def food_warning(state, band):
        if band.id not in say:
            return real_warning(state, band)
        view = band_food(state, band)
        return view["prov"] if view is not None and view["verdict"] == "vide" else None

    monkeypatch.setattr(objectifs, "food_warning", food_warning)

    def band_food(state, band):
        view = real(state, band)
        if view is None or band.id not in say:
            return view
        verdict, dead, out = say[band.id]
        view = dict(view)
        view["verdict"] = verdict
        view["prov"] = dict(view.get("prov") or {}, dead=dead, out=out)
        return view

    monkeypatch.setattr(objectifs, "band_food", band_food)


def test_the_hunger_stops_time_the_week_its_alert_comes(monkeypatch):
    """2026-12-11, tour 8 bis (le testeur B : la fiche montrait le danger,
    l'alerte et la nouvelle venaient, et l'arret seulement six semaines plus
    tard : le regroupement des arrets le retenait, un arret de carte etant
    venu moins d'une saison avant). La faim arrete le temps LA SEMAINE OU SON
    ALERTE VIENT, meme peu apres un autre arret. La bande dont la prevision
    compte des morts plus loin (« loin ») n'a pas d'alerte : cet arret ne la
    dit pas (2026-12-12, tour 8 ter : il la disait d'avance, et son alerte,
    venue plus tard, n'arretait plus rien) ; son alerte venue, le temps
    s'arrete pour elle, la semaine meme."""
    st, season = _desert(monkeypatch)
    season[0] = Season.ETE
    band = st.bands[partie_carte.first_player_band(st)]
    nid = split_band(st, band.id)
    assert nid is not None
    band.stock = st.bands[nid].stock = 10_000.0
    _gestures(monkeypatch, {band.id, nid})
    say = {band.id: ("tient", 0, None), nid: ("tient", 0, None)}
    _food_by_band(monkeypatch, say)
    fired = _cards_at(monkeypatch, st, {2: ("loups", 80)})
    play = _play(st)
    _run(play, 4)
    assert st.clock.paused and play.pause_why == ("decision", fired[2]), play.pause_why
    _answer(monkeypatch, play, fired[2])
    _frames(play, 2)
    assert not st.clock.paused
    assert _run(play, 3) == 3 and not st.clock.paused
    # L'alerte vient (la reserve vide avant la recolte, des morts prevues) ;
    # l'autre bande compte des morts plus loin.
    say[band.id] = ("vide", 6, 20)
    say[nid] = ("loin", 4, 30)
    week = st.tick_count
    _run(play, 3)
    assert st.clock.paused and play.pause_why == ("famine", band.id), ("l'arrêt vient avec l'alerte", play.pause_why)
    assert st.tick_count == week + 1, ("la semaine même, pas à la fin de la saison", st.tick_count - week)
    assert set(play.hunger_warned) == {band.id} and play.hunger_more == 0, (play.hunger_warned, play.hunger_more)
    _resume(play)
    assert _run(play, 3) == 3 and not st.clock.paused, "l'autre, loin : pas d'alerte, pas d'arrêt"
    say[nid] = ("vide", 4, 25)
    week = st.tick_count
    _run(play, 3)
    assert st.clock.paused and play.pause_why == ("famine", nid), ("son alerte vient : son arrêt", play.pause_why)
    assert st.tick_count == week + 1, st.tick_count - week


def test_a_hunger_that_gets_much_worse_is_told_again(monkeypatch):
    """2026-12-11, tour 8 bis (la partie jouee, sa_partie : la bande d'Ilta
    avertie l'ete a « −3 au printemps » ; sa prevision monte a « −35 cette
    semaine » sans un arret, jusqu'a une semaine des morts). Une bande
    avertie dont les morts prevues ont au moins double (et d'au moins
    HUNGER_WORSE_MIN) arrete le temps une fois de plus, si un geste la sauve
    encore ; un peu plus de morts prevues, non."""
    st, season = _desert(monkeypatch)
    season[0] = Season.ETE
    band = st.bands[partie_carte.first_player_band(st)]
    band.stock = 10_000.0
    _gestures(monkeypatch, {band.id})
    say = {band.id: ("vide", 3, 30)}
    _food_by_band(monkeypatch, say)
    play = _play(st)
    _run(play, 3)
    assert st.clock.paused and play.pause_why == ("famine", band.id), play.pause_why
    assert play.hunger_warned[band.id]["dead"] == 3, play.hunger_warned
    _resume(play)
    # Un peu plus de morts : deja dite.
    say[band.id] = ("vide", 6, 28)
    assert _run(play, 3) == 3 and not st.clock.paused, "6 au lieu de 3 : pas assez pour un autre arrêt"
    # Beaucoup plus : dite de nouveau, la semaine meme.
    say[band.id] = ("vide", 35, 20)
    week = st.tick_count
    _run(play, 3)
    assert st.clock.paused and play.pause_why == ("famine", band.id), ("elle s'aggrave : un arrêt de plus", play.pause_why)
    assert st.tick_count == week + 1, st.tick_count - week
    assert play.hunger_warned[band.id]["dead"] == 35, play.hunger_warned
    _resume(play)
    say[band.id] = ("vide", 40, 18)
    assert _run(play, 3) == 3 and not st.clock.paused, "40 au lieu de 35 : déjà dite"
    # Sans geste qui la sauve, pas d'arret pour s'aggraver (celui des morts
    # viendra quand ils commencent).
    _gestures(monkeypatch, set())
    say[band.id] = ("vide", 90, 15)
    assert _run(play, 3) == 3 and not st.clock.paused, "aucun geste : l'arrêt des morts, plus tard"


def test_deaths_that_begin_without_a_warning_stop_time_once(monkeypatch):
    """2026-12-11, tour 8 bis (le testeur A, sa_partie : « an 5, semaines 4 a
    6 : Famine », sept morts sans un arret ; mesure : aucun geste ne sauvait
    les deux bandes, jamais averties ou plus de geste). Une bande dont la faim
    se met a tuer arrete le temps une fois, geste ou non ; une autre dont les
    morts viennent dans moins de GROUP_LEFT semaines est dite avec elle."""
    st, _season = _desert(monkeypatch)
    band = st.bands[partie_carte.first_player_band(st)]
    nid = split_band(st, band.id)
    assert nid is not None
    clan = st.bands[nid]
    band.stock = 0.0
    clan.stock = 10_000.0
    _gestures(monkeypatch, set())
    say = {nid: ("vide", 5, 3)}
    _food_by_band(monkeypatch, say)
    seq = partie.log_of(st, st.viewer).seq
    play = _play(st)
    _run(play, 3)
    assert st.clock.paused and play.pause_why == ("famine", band.id), ("ses morts commencent : un arrêt, sans geste", play.pause_why)
    said = [e.text for e in partie.log_of(st, st.viewer).entries if e.seq > seq]
    assert any(t.startswith("Famine : ") for t in said)
    assert play.hunger_dying == band.id and play.hunger_more == 1, ("le clan, dont les morts viennent dans 3 semaines, avec elle", play.hunger_more)
    _resume(play)
    clan.stock = 0.0
    assert _run(play, 4) == 4 and not st.clock.paused, "une fois par hiver, et le clan déjà dit"


# --- le tour 8 ter (2026-12-12) : la faim qui revient, une regle pour la dire, l'etiquette qui suit sa
# cause, l'arret du tutoriel, la recherche qui attend, l'arbre peint d'avance -----------------------


def _says_hunger(play, band) -> dict:
    """Ce que l'ecran dit de la faim de cette bande, la meme semaine : la
    pastille rouge des morts de sa fiche, l'alerte de la colonne, la pastille
    de son jeton, la barre du haut (objectifs, Renderer._band_marks)."""
    from src.kora import objectifs

    st = play.state
    st.__dict__.pop("_objectifs", None)
    view = objectifs.band_food(st, band)
    prov = view["prov"]
    chips = objectifs.food_chips(st, band, prov, view["verdict"], situations.plan_of(st, band))
    marks = play.renderer._band_marks(st)[0]
    return {
        "fiche": any(c[0] == "danger" and c[2] == "perte" for c in chips),
        "alerte": any(a["key"] == f"faim:{band.id}" for a in objectifs.alertes(st)),
        "jeton": marks.get(band.id, ""),
        "barre": objectifs.food_state(st, st.viewer)["danger"],
    }


def test_the_hunger_that_will_kill_is_said_everywhere_the_same_week(monkeypatch):
    """2026-12-12, tour 8 ter (le testeur A, sa partie, l'an 4 semaine 13 : la
    fiche disait en rouge « −3 au printemps » et conseillait Scinder ; ni
    l'alerte, ni la pastille du jeton, ni la barre du haut, ni l'arret ne le
    disaient avant la semaine 17). UNE REGLE (objectifs.hunger_alarm) : loin
    (le temps d'y penser), rien de rouge nulle part ; l'alerte venue (des
    morts prevues bientot), la fiche, la colonne, le jeton, la barre et
    l'arret le disent tous, la semaine meme."""
    st, season = _desert(monkeypatch)
    season[0] = Season.ETE
    band = st.bands[partie_carte.first_player_band(st)]
    band.stock = 10_000.0
    _gestures(monkeypatch, {band.id})
    say = {band.id: ("loin", 3, 30)}
    _food_by_band(monkeypatch, say)
    play = _play(st)
    assert _run(play, 3) == 3 and not st.clock.paused, ("loin : pas d'arrêt", play.pause_why)
    told = _says_hunger(play, band)
    assert told == {"fiche": False, "alerte": False, "jeton": "", "barre": 0}, ("loin : rien de rouge, nulle part", told)
    say[band.id] = ("vide", 3, 20)
    week = st.tick_count
    _run(play, 3)
    assert st.clock.paused and play.pause_why == ("famine", band.id) and st.tick_count == week + 1, (play.pause_why, st.tick_count - week)
    told = _says_hunger(play, band)
    assert told["fiche"] and told["alerte"] and told["jeton"] == "disette" and told["barre"] >= 1, ("l'alerte venue : partout", told)
    # La bande qui passe quand les autres suivent leur fiche (« gardez-la
    # ici ») : ses morts « sinon », sans alarme nulle part. Le plan refait
    # dans la meme semaine (situations.plan_rev) : le jeton suit aussi (joue :
    # au chargement, il gardait l'alarme d'avant le plan).
    monkeypatch.setattr(situations, "plan_of", lambda state, b: [{"kind": "rester", "text": "gardez-la ici", "short": "Rester", "line": "gardez-la ici", "icon": "rester", "marks": []}])
    st.__dict__.pop("_objectifs", None)
    st.__dict__["_plan_rev"] = situations.plan_rev(st) + 1
    told = _says_hunger(play, band)
    assert told == {"fiche": False, "alerte": False, "jeton": "", "barre": 0}, ("elle passe si l'autre part : rien de rouge", told)


def test_a_hunger_that_comes_back_stops_time_again(monkeypatch):
    """2026-12-12, tour 8 ter (le testeur B, une partie neuve : la bande
    d'Ilta avertie l'ete de l'an 5, sauvee d'un Scinder, puis de nouveau
    « −2 au printemps » avec un geste a une semaine ; la vitesse 5 a file
    douze semaines jusqu'a la reserve vide). Une faim partie (l'alerte n'est
    plus) puis revenue est une nouvelle faim : le temps s'arrete, la semaine
    ou son alerte revient ; tant qu'elle dure, une fois."""
    st, season = _desert(monkeypatch)
    season[0] = Season.ETE
    band = st.bands[partie_carte.first_player_band(st)]
    band.stock = 10_000.0
    _gestures(monkeypatch, {band.id})
    say = {band.id: ("vide", 3, 20)}
    _food_by_band(monkeypatch, say)
    play = _play(st)
    _run(play, 3)
    assert st.clock.paused and play.pause_why == ("famine", band.id), play.pause_why
    _resume(play)
    assert _run(play, 3) == 3 and not st.clock.paused, "la même faim : déjà dite"
    # Sauvee (un Scinder, une marche) : l'alerte s'en va.
    say[band.id] = ("tient", 0, None)
    assert _run(play, 4) == 4 and not st.clock.paused
    # Elle revient : un arret, la semaine meme.
    say[band.id] = ("vide", 2, 15)
    week = st.tick_count
    _run(play, 3)
    assert st.clock.paused and play.pause_why == ("famine", band.id), ("la faim revient : l'arrêt", play.pause_why)
    assert st.tick_count == week + 1, st.tick_count - week


def test_the_hunger_tag_does_not_outlive_its_cause(monkeypatch):
    """2026-12-12, tour 8 ter (le testeur B : « Pause : faim » restait affiche
    apres qu'un Scinder avait fait partir l'alerte, jusqu'a la reprise).
    L'etiquette suit sa cause : la bande sauvee en pause, la cause devient
    l'autre bande dite au meme arret, encore menacee ; aucune : une pause
    comme une autre (le temps reste arrete ; Espace relance)."""
    st, season = _desert(monkeypatch)
    season[0] = Season.ETE
    band = st.bands[partie_carte.first_player_band(st)]
    nid = split_band(st, band.id)
    assert nid is not None
    band.stock = st.bands[nid].stock = 10_000.0
    _gestures(monkeypatch, {band.id, nid})
    say = {band.id: ("vide", 3, 20), nid: ("vide", 4, 22)}
    _food_by_band(monkeypatch, say)
    play = _play(st)
    _run(play, 3)
    assert st.clock.paused and play.pause_why == ("famine", band.id) and play.hunger_more == 1, (play.pause_why, play.hunger_more)
    _frames(play, 2)
    assert play.renderer.pause_why == "faim"
    # Un geste en pause la sauve : la cause passe a l'autre.
    say[band.id] = ("tient", 0, None)
    _frames(play, 2)
    assert st.clock.paused and play.pause_why == ("famine", nid) and play.hunger_more == 0, (play.pause_why, play.hunger_more)
    assert play.renderer.pause_why == "faim"
    # L'autre aussi : plus de faim, plus d'etiquette de faim.
    say[nid] = ("tient", 0, None)
    _frames(play, 2)
    assert st.clock.paused and play.pause_why is None, play.pause_why
    assert play.renderer.pause_why == "" and play.renderer.hud_hits.get("pause_why") == ""
    _wait(play)
    _space(play)
    assert not st.clock.paused, "une pause comme une autre : Espace relance"


def test_space_after_the_tutorial_stop_resumes_at_once(monkeypatch):
    """L'arret du tutoriel (le temps de lire une etape) est une pause comme
    celle du joueur (2026-12-20 ; du 2026-12-12 au 2026-12-20, un arret « venu
    seul » : un cadre, une garde, et Espace ne faisait que le redire) : la
    barre dit « En pause », et Espace relance du premier coup."""
    from src.kora import tutoriel

    _prefs(monkeypatch)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st = _valley()
    _quiet(monkeypatch, st)
    play = _play(st)
    tutoriel.guide_open(play, 3)
    st.clock.paused = False
    _frames(play)
    tutoriel._hold_time(play)
    _frames(play)
    assert st.clock.paused and play.pause_why is None and play._guard_left() == 0
    assert play.renderer.hud_hits["pause_head"] == ("En pause", ""), play.renderer.hud_hits["pause_head"]
    _space(play)
    assert not st.clock.paused and not play.stop_told, "Espace relance du premier coup"


def _research_ends(monkeypatch, prefs=None):
    """Une vallee, un savoir a l'etude a un demi-point de sa fin, rien a
    choisir d'autre ; les arrets voulus (prefs : reglages.json)."""
    from src.kora import learning, objectifs

    _prefs(monkeypatch, {"pause_recherche": True} if prefs is None else prefs)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st = _valley()
    _quiet(monkeypatch, st)
    me = st.tribes[st.viewer]
    # Des points deja la : « disponibles » sans leurs conditions (learning.status).
    pick, other = "epieu", "cueillette"
    me.learning = pick
    me.progress[pick] = learning.TECHS[pick].cost - 0.5
    me.progress[other] = 1.0
    assert objectifs.next_techs(st) and not objectifs.research_idle(st)
    play = _play(st)
    return st, play, pick


def test_a_finished_research_with_nothing_next_stops_time(monkeypatch):
    """2026-12-12, tour 8 ter (le testeur B : rien a l'etude un an entier,
    l'an 2 puis l'an 5, l'alerte de la colonne, le bouton de la barre et une
    nouvelle n'y ont rien fait : a la vitesse 5, un an passe en cinq
    secondes). Un savoir appris, rien d'autre a l'etude : le temps s'arrete la
    semaine meme (« Pause : recherche ») ; Espace sans un geste le redit ; le
    clic sur l'etiquette ouvre l'arbre ; un savoir choisi, l'arbre ferme, le
    temps reprend. Le reglage « Rien à l'étude » a non : pas d'arret."""
    from src.kora import objectifs

    st, play, pick = _research_ends(monkeypatch)
    me = st.tribes[st.viewer]
    _run(play, 6, speed=1)
    assert pick in me.knowledge and me.learning is None
    assert st.clock.paused and play.pause_why == ("recherche", None), play.pause_why
    _frames(play, 2)
    assert play.renderer.pause_why == "recherche"
    _wait(play)
    _space(play)
    assert st.clock.paused and play.stop_told, "Espace sans un geste : l'arrêt redit"
    x, y, w, h = play.renderer.hud_hits["pause_tag"]
    _click(monkeypatch, play, (x + w // 2, y + h // 2))
    assert st.clock.paused and play.covering_screen() == "savoirs", "le clic ouvre l'arbre"
    me.learning = objectifs.next_techs(st)[0]
    st.__dict__.pop("_objectifs", None)
    _frames(play, 2)
    assert st.clock.paused and play.pause_why == ("ecran", "savoirs"), ("un savoir choisi : l'arbre ouvert garde le temps", play.pause_why)
    _key(play, pygame.K_ESCAPE)
    _frames(play, 2)
    assert play.covering_screen() is None and not st.clock.paused, "l'arbre fermé : le temps reprend"
    # Le reglage a non : la recherche finie n'arrete pas le temps.
    st, play, pick = _research_ends(monkeypatch, {"pause_recherche": False})
    assert _run(play, 6, speed=1) == 6 and not st.clock.paused and pick in st.tribes[st.viewer].knowledge


def test_a_savoir_within_reach_with_nothing_studied_stops_time(monkeypatch):
    """2026-12-12, tour 8 ter, joue (la partie de B chargee a l'an 6, rien a
    l'etude : « Un savoir est à votre portée » ne venait qu'en nouvelle, le
    temps filait ; la meme famille que le savoir fini). Rien a l'etude, un
    savoir devient possible : le temps s'arrete la semaine meme (« Pause :
    recherche »), une fois ; relance sans choisir, il ne revient qu'au
    prochain savoir possible. Le reglage a non : pas d'arret."""
    from src.kora import objectifs

    def reach(prefs):
        _prefs(monkeypatch, prefs)
        monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
        st = _valley()
        _quiet(monkeypatch, st)
        me = st.tribes[st.viewer]
        me.learning = None
        assert not objectifs.research_idle(st), "rien à choisir au début"
        play = _play(st)
        # Des points deja la : « disponible » sans ses conditions (learning.status).
        me.progress["cueillette"] = 1.0
        st.__dict__.pop("_objectifs", None)
        return st, play

    st, play = reach({"pause_recherche": True})
    _run(play, 3, speed=1)
    assert st.clock.paused and play.pause_why == ("recherche", None), play.pause_why
    _frames(play, 2)
    assert play.renderer.pause_why == "recherche"
    # Relance sans choisir : pas d'autre arret pour le meme choix.
    _wait(play)
    _space(play)
    _space(play)
    assert not st.clock.paused
    assert _run(play, 4, speed=1) == 4 and not st.clock.paused
    st, play = reach({"pause_recherche": False})
    assert _run(play, 3, speed=1) == 3 and not st.clock.paused


def test_the_tree_is_painted_before_choose_a_savoir_opens_it(monkeypatch):
    """2026-12-12, tour 8 ter (le testeur B : une image de 74 ms en ouvrant
    les Savoirs par « Choisir un savoir » de la barre du haut, l'an 5 : la
    toile de l'arbre ne vaut que pour sa semaine, et l'ouverture la
    repeignait d'un bloc). Rien a l'etude et le temps arrete (ici par le
    joueur ; l'arret de la recherche aussi) : l'arbre se peint a part, un
    instant apres ; l'image qui l'ouvre ensuite ne repeint pas sa toile."""
    from src.kora import render_tech

    st, play, pick = _research_ends(monkeypatch, {"pause_recherche": False})
    assert _run(play, 2, speed=1) == 2 and pick in st.tribes[st.viewer].knowledge
    _space(play)
    assert st.clock.paused
    _wait(play)
    painted = []
    real = render_tech._repaint
    monkeypatch.setattr(render_tech, "_repaint", lambda *a, **k: (painted.append(1), real(*a, **k))[1])
    x, y, w, h = play.renderer.hud_hits["savoir"]
    _click(monkeypatch, play, (x + w // 2, y + h // 2))
    _frames(play, 2)
    assert play.covering_screen() == "savoirs"
    assert not painted, ("l'arbre ouvert pose sa toile peinte d'avance", len(painted))
