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
Verifie par la vraie boucle (Play._frame, sim.TickRunner), sur ce qui est
dessine."""

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from types import SimpleNamespace

import pygame

from src.kora import app, events, partie, partie_carte, render_menu, theme
from src.kora.gamestate import note_all
from src.kora.log import LogKind
from src.kora.render import SEASON_FR, Renderer, band_who_fr
from src.kora.sim import new_game
from src.kora.types import Season, Terrain
from src.kora.world import make_filled_world, offset_to_axial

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
    "Pause : une décision" et sa bulle dit quoi faire. Espace relance ; la
    carte attend toujours, le temps ne s'arrete plus pour elle (pas de
    boucle), et la carte se decide d'office a son echeance."""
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
    x, y, w, h = hud["pause_tag"]
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: (x + w // 2, y + h // 2))
    _frames(play, 2)
    said = [line for _rect, lines in theme.tips_seen() for line in lines]
    assert any("carte à décider" in s for s in said) and any("Réglages" in s for s in said), said
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    # Il ouvre la carte (le temps reste arrete, la carte ouverte prend les
    # touches), la referme sans repondre (Echap), puis relance.
    play.open_event(fired[0])
    _space(play)
    assert st.clock.paused and play.ui["event_open"] == fired[0]
    play._on_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE, mod=0, unicode="", scancode=0))
    _frames(play)
    assert play.ui["event_open"] is None and st.clock.paused, "fermer la carte ne relance pas : c'était la pause qui vient seule"
    _space(play)
    assert not st.clock.paused and events.find(st, fired[0]) is not None, "la carte attend encore"
    deadline = events.find(st, fired[0]).deadline
    done = _run(play, deadline - st.tick_count + 2)
    assert not st.clock.paused, ("la même carte n'arrête plus le temps", st.tick_count)
    assert events.find(st, fired[0]) is None, "à son échéance, elle s'est décidée d'office"


def test_a_famine_stops_time_at_its_start_not_every_week_it_lasts(monkeypatch):
    """Un desert, la reserve vide : on meurt de faim des la premiere semaine.
    Le temps s'arrete ("Pause : famine") ; relance, la famine dure semaine
    apres semaine sans l'arreter de nouveau. Nourrie FAMINE_PAUSE_GAP
    semaines et plus, puis affamee de nouveau : c'est une nouvelle famine,
    le temps s'arrete encore."""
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
    # Sa bulle dit QUELLE bande a faim (deux clans affames : deux pauses).
    x, y, w, h = hud["pause_tag"]
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: (x + w // 2, y + h // 2))
    _frames(play, 2)
    said = [line for _rect, lines in theme.tips_seen() for line in lines]
    who = band_who_fr(st, band)
    assert who != "Une de vos bandes" and any(f"{who} meurt de faim" in s for s in said), (who, said)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    _space(play)
    start = band.famine_tick
    _run(play, 6)
    assert not st.clock.paused and band.famine_tick > start, "elle dure, le temps passe"
    # Nourrie : plus de faim pendant plus de FAMINE_PAUSE_GAP semaines.
    band.stock = 10_000.0
    last = band.famine_tick
    _run(play, partie.FAMINE_PAUSE_GAP + 2)
    assert not st.clock.paused and band.famine_tick == last
    band.stock = 0.0
    _run(play, 10)
    assert st.clock.paused and band.famine_tick > last, "une nouvelle famine arrête le temps"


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


def test_answering_the_card_turns_the_tag_back_to_plain_pause(monkeypatch):
    """La carte qui a arrete le temps est decidee : l'etiquette redevient
    "En pause" (elle ne dit plus une decision qui n'attend plus)."""
    _prefs(monkeypatch)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st = _valley()
    _quiet(monkeypatch, st)
    fired = _card_at(monkeypatch, st, 1)
    play = _play(st)
    _run(play, 10)
    _frames(play)
    assert play.renderer.hud_hits.get("pause_why") == "une décision"
    events.choose(st, fired[0], 0)
    _frames(play)
    assert play.renderer.hud_hits.get("pause_why") == "" and st.clock.paused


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
    Espace relance, l'etape passe."""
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
    stops = 0
    for _ in range(400):
        _frames(play)
        # Les deux semaines passees, le tutoriel arrete lui-meme le temps
        # des le « C'est fait » (tutoriel._hold_time) : ce n'est pas la carte.
        if tutoriel.current(play.ui).key != "temps" or tutoriel.doing(play.ui) == "fait":
            break
        if st.clock.paused and play.pause_why is not None:
            stops += 1
            _space(play)
    assert fired and stops == 1, (fired, stops)
    _frames(play, 120)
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
