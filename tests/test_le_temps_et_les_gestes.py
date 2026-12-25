"""Le temps et les gestes (2026-12-04, ce que des testeurs de la 0.34 ont vu),
verifies sur ce qui est DESSINE (ajouter-un-systeme 4.10) :
  - une partie chargee demarre en pause, a la vitesse qu'elle avait (avant :
    le temps repartait a la vitesse 5 avant qu'on ait regarde) ;
  - la vitesse en cours se distingue seule (avant : en vitesse 5, les cinq
    boutons s'allumaient) et la pause se voit (une etiquette DANS la barre,
    qu'un clic relance ; 2026-12-08 : pendue dessous, les panneaux la
    couvraient) ;
  - Echap ferme ce qui est ouvert, puis deselectionne la bande, puis ouvre
    le menu (avant : il ouvrait le menu, la bande choisie) ;
  - les fleches deplacent la vue de tout loin (avant : leur butee lisait 9 x
    5 points de l'ecran ; la petite tache exploree quittait celui du milieu
    et la vue s'arretait apres deux images) ;
  - la carte choisie (Relief, Ressources...) reste celle de la partie quand
    on y revient du menu titre (avant : Influence a chaque fois).
Le deuxieme tour (2026-12-08, un testeur qui ne connait pas le code a joue
l'ensemble) :
  - l'etiquette "En pause" n'est jamais couverte (aucun panneau, ecran ni
    legende ne s'ouvre sur la barre du haut) et ne touche jamais le savoir,
    de 1024 a 1920 pixels ;
  - un savoir fini, rien d'autre a l'etude : une nouvelle qui le dit, reste
    et ouvre l'arbre d'un clic, et une alerte dans la colonne de gauche ; le
    temps ne s'arrete pas ; l'arbre s'ouvre (T, le bouton, l'onglet,
    l'alerte) sur un savoir qu'Apprendre apprend ;
  - la bande derriere la planete, hors de l'ecran ou sous sa fiche : un
    repere au bord du disque ou a cote de la fiche, dans sa direction
    (roulis compris) ; un clic ou Tab y va et zoome ; jamais sur l'arbre ni
    les onglets ; jamais un jeton ni le bout d'un chemin a cheval sur le
    bord."""

import math
import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from types import SimpleNamespace

import pygame
import pytest

from src.kora import app, learning, objectifs, partie, partie_carte, persist, render_tech, screens, theme
from src.kora.bands import set_goto
from src.kora.clock import pace_shown, pace_text
from src.kora.globe import hex_to_globe_screen, limb_radius, view_params
from src.kora.layout import HUD_HEIGHT, MAP_MODES, focus_zoom_for, map_mode_layout, menu_layout, min_zoom_for
from src.kora.render import Renderer
from src.kora.sim import _default_world, new_game, tick
from src.kora.types import Terrain
from src.kora.world import axial_to_offset, make_filled_world, offset_to_axial

# La planete n'est qu'un fond pour ces essais (conftest._planete_simple).
pytestmark = pytest.mark.planete_simple

W, H = 1536, 864
FAR = (5, 5)  # la souris loin des boutons (pas de survol)


def _play(st, map_mode=None):
    pygame.init()
    renderer = Renderer(pygame.display.set_mode((W, H)))
    boot = app._start_view(st, partie_carte.first_player_band(st), W, H)
    play = partie.Play(renderer, None, boot, map_mode=map_mode)
    play._frame(1 / 60)
    return play


def _frames(play, n=1):
    for _ in range(n):
        play.now += 1 / 60
        play._frame(1 / 60)


def _orange(px) -> bool:
    """Un bouton plein (principal : l'ocre), pas le cuir d'un bouton eteint."""
    r, g, b = px[0], px[1], px[2]
    return r > 120 and r > g + 40 and b < 100


def _speed_colors(play):
    """La couleur de chaque bouton de vitesse, lue sur l'image (le bord
    gauche, a mi-hauteur : le fond, pas le chiffre)."""
    shot = play.renderer.screen
    out = {}
    for n, (x, y, w, h) in play.renderer.hud_hits["speeds"].items():
        out[n] = shot.get_at((x + 3, y + h // 2))
    return out


def _key(play, key):
    play._on_event(pygame.event.Event(pygame.KEYDOWN, key=key, mod=0, unicode="", scancode=0))
    play._on_event(pygame.event.Event(pygame.KEYUP, key=key, mod=0, unicode="", scancode=0))
    _frames(play)


def test_a_loaded_game_starts_paused_and_keeps_its_speed(monkeypatch, tmp_path):
    """La sauvegarde a ete faite le temps en marche, a la vitesse 5 (la
    sauvegarde automatique, ou le menu principal) : rechargee, la partie est
    en pause (l'etiquette "En pause", aucun bouton plein, le 5 marque) et le
    temps ne passe pas ; Espace la relance a la vitesse 5."""
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    world = make_filled_world(40, 24, Terrain.VALLEE, wrap_x=True)
    st = new_game(world)
    st.clock.paused, st.clock.speed = False, 5
    path = tmp_path / "partie.json"
    persist.save_game(st, path, partie.view_dict(0.0, 0.0, 3.0, None))
    loaded = app._continue_boot(SimpleNamespace(fresh=lambda pid=None: world), W, H, path)
    assert loaded is not None
    boot, mode = loaded
    pygame.init()
    renderer = Renderer(pygame.display.set_mode((W, H)))
    play = partie.Play(renderer, None, boot, map_mode=mode)
    week = play.state.tick_count
    _frames(play, 90)
    hud = renderer.hud_hits
    assert "pause_tag" in hud, "la pause se voit (l'étiquette dans la barre)"
    assert play.state.tick_count == week, "le temps ne passe pas tout seul"
    colors = _speed_colors(play)
    assert not any(_orange(c) for c in colors.values()), "en pause, aucune vitesse n'est pleine"
    assert hud["shown"]["speeds"][5] == "choisie", "la vitesse qui reprendra reste marquée"
    # Espace : le temps repart, a la vitesse 5, seul le 5 est plein.
    _key(play, pygame.K_SPACE)
    _frames(play, 60)
    assert "pause_tag" not in renderer.hud_hits
    # Combien de semaines une image fait depend de l'horloge reelle
    # (sim.TickRunner.budget) : sous la charge, autant d'images qu'il faut.
    for _ in range(5000):
        if play.state.tick_count > week or play.state.clock.paused:
            break
        _frames(play)
    assert play.state.tick_count > week, "Espace relance le temps"
    colors = _speed_colors(play)
    assert _orange(colors[5]) and not any(_orange(colors[n]) for n in (1, 2, 3, 4)), colors


def test_a_new_game_and_the_tutorial_start_paused_too():
    """La meme regle partout : une partie neuve (et le tutoriel, une partie
    neuve guidee) nait en pause (clock.Clock)."""
    st = new_game(make_filled_world(40, 24, Terrain.VALLEE, wrap_x=True))
    assert st.clock.paused


def test_only_the_running_speed_is_lit(monkeypatch):
    """A chaque vitesse, un seul bouton plein : le sien (avant, a la vitesse
    5, les cinq)."""
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    play = _play(new_game(make_filled_world(40, 24, Terrain.VALLEE, wrap_x=True)))
    for n in range(1, 6):
        _key(play, getattr(pygame, f"K_{n}"))
        assert not play.state.clock.paused
        colors = _speed_colors(play)
        lit = [k for k, c in colors.items() if _orange(c)]
        assert lit == [n], (n, lit)
        assert play.renderer.hud_hits["shown"]["speeds"][n] == "active"
        assert "pause_tag" not in play.renderer.hud_hits
    _key(play, pygame.K_SPACE)
    assert "pause_tag" in play.renderer.hud_hits
    assert not any(_orange(c) for c in _speed_colors(play).values())


def test_the_runner_measures_the_pace_each_speed_holds():
    """LE PAS VRAI DE CHAQUE VITESSE (2026-12-11, tour 7 ; tour 8 :
    sim.PACE_WEEKS) : les dernieres semaines faites d'affilee a cette
    vitesse, le temps tournant ; deux au moins apres une reprise. Une pause
    ou un changement de vitesse recommence la mesure : le temps arrete ne
    compte jamais comme un pas lent."""
    from src.kora.sim import TickRunner

    st = new_game(make_filled_world(40, 24, Terrain.VALLEE, wrap_x=True))
    runner = TickRunner(st)
    st.clock.paused, st.clock.speed = False, 1
    for _ in range(int(1.1 * 60)):
        runner.frame(1 / 60)
    assert 1 not in runner.pace, "deux semaines au moins après la reprise"
    for _ in range(int(2.1 * 60)):
        runner.frame(1 / 60)
    assert 1.5 <= runner.pace[1] <= 2.5, runner.pace
    assert runner.week_cost > 0
    # Une pause au milieu : le pas de la vitesse 2 reste son vrai pas.
    st.clock.speed = 2
    for k in range(200):
        st.clock.paused = 20 <= k < 80
        runner.frame(1 / 60)
    st.clock.paused = False
    assert 0.8 * st.clock.ticks_per_second() <= runner.pace[2] <= 1.2 * st.clock.ticks_per_second(), runner.pace


def test_the_gauge_and_f3_say_the_same_pace_and_follow_a_slower_season(monkeypatch):
    """2026-12-11, tour 8 (le testeur A, l'hiver de sa partie a la vitesse 5 :
    F3 disait « 2 semaines par seconde (10 voulues) », la jauge du bouton 5
    etait a moitie pleine ; sa bulle passait sous F3). Les semaines
    deviennent plus cheres (ici : le calcul d'une image bride) : en une
    seconde, la jauge dit le nouveau pas, F3 dit le meme nombre, et la bulle
    du bouton passe par-dessus F3."""
    from src.kora import events, theme
    from src.kora.sim import TickRunner

    from src.kora import systems

    # Aucune carte, aucune faim qui arrete le temps : le pas seul.
    monkeypatch.setitem(systems._FN, "events.monthly", lambda state: None)
    monkeypatch.setitem(systems._STEPS, "events.monthly", None)
    monkeypatch.setattr(events, "fire", lambda state, inst: False)
    monkeypatch.setattr(partie.Play, "_hunger_warning", lambda self: None)
    st = new_game(make_filled_world(40, 24, Terrain.VALLEE, wrap_x=True))
    events._book(st).pending.clear()
    play = _play(st)
    rect = play.renderer.hud_hits["speeds"][5]
    at = (rect[0] + rect[2] // 2, rect[1] + rect[3] // 2)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    # Le pas d'avant ne depend pas de la machine (2026-12-12 : 8,9 semaines
    # par seconde une fois sur quatre, la machine chargee) : une image a le
    # temps d'une semaine entiere.
    monkeypatch.setattr(TickRunner, "budget", lambda self, dt, spent=None: 1.0)
    _key(play, pygame.K_5)
    _frames(play, 120)
    assert play.runner.pace[5] >= 9, play.runner.pace
    n = [0]

    def slow(self, dt, spent=None):
        n[0] += 1
        return 1.0 if n[0] % 30 == 0 else 0.0

    monkeypatch.setattr(TickRunner, "budget", slow)
    _frames(play, 60)
    start = play.state.tick_count
    _frames(play, 120)
    real = (play.state.tick_count - start) / 2.0
    assert real < 7, real
    assert 5 in play.renderer.hud_hits["pace"], (play.runner.pace, real, play.state.clock.paused, play.pause_why)
    got, filled, full = play.renderer.hud_hits["pace"][5]
    assert abs(got - real) <= 0.25 * real, ("la jauge suit le nouveau pas", got, real)
    assert abs(filled / full - got / 10) < 0.05
    play.show_engine = True
    for _ in range(40):
        # La meme image : la jauge et F3 lisent le meme nombre.
        _frames(play)
        got = play.renderer.hud_hits["pace"][5][0]
        line = next(text for text, _tone in play.renderer.engine_rows if "voulues" in text)
        assert line.startswith(pace_text(got) + " semaines par seconde"), (line, got)
    # La bulle du bouton 5, F3 ouverte : par-dessus.
    drawn = []
    real_tip = theme.tooltip
    monkeypatch.setattr(theme, "tooltip", lambda surf, lines, *a, **k: (drawn.append(lines[0][0]), real_tip(surf, lines, *a, **k))[1])
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: at)
    _frames(play, 2)
    last = [t for t in drawn if t in ("Le moteur (F3)", "Vitesse 5")][-2:]
    assert last == ["Le moteur (F3)", "Vitesse 5"], drawn
    # LE MEME NOMBRE, ECRIT PAREIL (2026-12-11, tour 8 bis ; F3 « 3,8 », la
    # bulle « environ 5 ») : la bulle du bouton dit le nombre de F3 ; en pause
    # aussi (F3 disait « 0,0 (0 voulues) »).
    from src.kora import render as _render
    monkeypatch.setattr(theme, "tooltip", real_tip)
    said = []
    monkeypatch.setattr(theme, "tooltip", lambda surf, lines, *a, **k: (said.append([t for t, *_ in lines]), real_tip(surf, lines, *a, **k))[1])
    for paused in (False, True):
        play.state.clock.paused = paused
        said.clear()
        _frames(play)
        got = play.runner.pace[5]
        words = f"{got:.1f}".replace(".", ",").replace(",0", "")
        tip = next(t for t in said if t and t[0] == "Vitesse 5")
        assert f"Ici, environ {words} par seconde (10 voulues)" in tip, (tip, got)
        line = next(text for text, _tone in play.renderer.engine_rows if "voulues" in text)
        assert pace_text(got) + " semaines par seconde (10 voulues)" in line, (line, got, paused)
        assert _render._pace_text(got) == words


def test_a_speed_that_cannot_hold_its_pace_says_what_it_holds_and_why(monkeypatch):
    """La vitesse 5 veut 10 semaines par seconde ; une partie ou une semaine
    coute 120 ms en tient environ 3 : sous son bouton, une jauge au tiers ;
    sa bulle dit ce qu'elle tient ici, ce qu'elle voudrait, et pourquoi."""
    from src.kora import theme

    play = _play(new_game(make_filled_world(40, 24, Terrain.VALLEE, wrap_x=True)))
    rect = play.renderer.hud_hits["speeds"][5]
    at = (rect[0] + rect[2] // 2, rect[1] + rect[3] // 2)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: at)
    seen = []
    real = theme.tooltip
    monkeypatch.setattr(theme, "tooltip", lambda surf, lines, *a, **k: (seen.append([ln[0] for ln in lines]), real(surf, lines, *a, **k))[1])
    play.state.clock.speed, play.state.clock.paused = 5, False
    play.runner.pace[5], play.runner.week_cost = 3.0, 120.0
    _frames(play, 2)
    got, filled, full = play.renderer.hud_hits["pace"][5]
    assert got == 3.0 and 0.2 < filled / full < 0.45, (filled, full)
    text = " | ".join(seen[-1])
    assert "Ici, environ 3 par seconde (10 voulues)" in text and "120 ms" not in text, text
    # Pourquoi : Alt tenu (2026-12-20, les bulles courtes).
    monkeypatch.setattr(pygame.key, "get_mods", lambda: pygame.KMOD_ALT)
    _frames(play, 1)
    assert "120 ms" in " | ".join(seen[-1])
    monkeypatch.setattr(pygame.key, "get_mods", lambda: 0)
    # La vitesse qui tient son pas : pas de jauge, la bulle dit son pas.
    play.runner.pace[5] = 9.5
    _frames(play, 1)
    assert 5 not in play.renderer.hud_hits["pace"]
    assert "10 semaines par seconde" in " | ".join(seen[-1]) and "Ici" not in " | ".join(seen[-1])


def test_the_speed_bubble_and_f3_say_one_number_even_paused(monkeypatch):
    """2026-12-12, tour 8 ter (le testeur A, une fois sur trois, en pause :
    la bulle du bouton 5 disait « 10 semaines par seconde », F3 « la vitesse
    5 tenait 8,4 (10 voulues) » ; la bulle ne disait le pas tenu que sous 80 %
    de celui voulu). Pour tout pas, en marche et en pause : la bulle du
    bouton, celle de la pause et F3 disent le meme nombre (clock.pace_shown)."""
    from src.kora import theme

    play = _play(new_game(make_filled_world(40, 24, Terrain.VALLEE, wrap_x=True)))
    rect = play.renderer.hud_hits["speeds"][5]
    at = (rect[0] + rect[2] // 2, rect[1] + rect[3] // 2)
    pause = play.renderer.hud_hits["pause"]
    seen = []
    real = theme.tooltip
    monkeypatch.setattr(theme, "tooltip", lambda surf, lines, *a, **k: (seen.append([ln[0] for ln in lines]), real(surf, lines, *a, **k))[1])
    play.show_engine = True
    play.state.clock.speed = 5
    for got in (8.4, 8.0, 9.2, 9.6, 3.0):
        for paused in (True, False):
            play.state.clock.paused = paused
            play.runner.pace[5], play.runner.week_cost = got, 60.0
            monkeypatch.setattr(pygame.mouse, "get_pos", lambda: at)
            seen.clear()
            _frames(play, 1)
            bubble = " | ".join(next(t for t in seen if t and t[0] == "Vitesse 5"))
            line = next(text for text, _tone in play.renderer.engine_rows if "voulues" in text)
            said = pace_text(pace_shown(got, 5))
            assert f"{said} semaines par seconde" in line, (got, paused, line)
            if said == "10":
                assert "10 semaines par seconde" in bubble and "Ici" not in bubble, (got, paused, bubble)
            else:
                assert f"Ici, environ {said} " in bubble, (got, paused, bubble, line)
            if paused:
                # La bulle du bouton de la pause : le meme nombre.
                monkeypatch.setattr(pygame.mouse, "get_pos", lambda: (pause[0] + pause[2] // 2, pause[1] + pause[3] // 2))
                seen.clear()
                _frames(play, 1)
                tip = " | ".join(next(t for t in seen if t and t[0] == "Le temps est arrêté"))
                assert (f"environ {said} semaines par seconde sur 10" in tip) if said != "10" else ("(10 semaines par seconde)" in tip), (got, tip)


def test_a_march_glides_for_the_real_length_of_a_week():
    """Une vitesse qui ne tient pas son pas (la 5 : 10 voulues, 4 tenues) :
    le glissement d'une semaine dure 0,25 s, pas 0,1 (glisse.set_pace) ;
    la marche est continue au lieu d'avancer par a-coups."""
    from src.kora import glisse

    st = new_game(make_filled_world(40, 24, Terrain.VALLEE, wrap_x=True))
    band = st.bands[partie_carte.first_player_band(st)]
    st.clock.paused, st.clock.speed = False, 5
    durations = []
    for paces in (None, {5: 4.0}, {5: 12.0}):
        glisse.set_pace(st, paces)
        glisse.observe(st, band, now=0.0)
        band.position = offset_to_axial(*[v + 1 for v in axial_to_offset(band.position)])
        glisse.observe(st, band, now=1.0)
        durations.append(glisse._books(st)[1][band.id][2])
    assert abs(durations[0] - 0.1) < 1e-9, durations
    assert abs(durations[1] - 0.25) < 1e-9, durations
    assert abs(durations[2] - 0.1) < 1e-9, "plus vite que voulu : le pas voulu"


def test_a_click_on_the_pause_tag_resumes_and_gives_no_order(monkeypatch):
    """L'etiquette "En pause" se clique (elle relance le temps) et le clic ne
    traverse pas vers la carte (la bande choisie ne part pas)."""
    play = _play(new_game(make_filled_world(40, 24, Terrain.VALLEE, wrap_x=True)))
    play.state.clock.paused = True
    _frames(play)
    tag = play.renderer.hud_hits["pause_tag"]
    at = (tag[0] + tag[2] // 2, tag[1] + tag[3] - 4)
    assert at[1] < HUD_HEIGHT, "l'étiquette est dans la barre (rien ne s'ouvre dessus)"
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: at)
    band = play.state.bands[play.selected]
    play._on_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=at, button=1))
    play._on_event(pygame.event.Event(pygame.MOUSEBUTTONUP, pos=at, button=1))
    _frames(play)
    assert not play.state.clock.paused
    assert not band.path, "le clic sur l'étiquette n'envoie pas la bande"


def test_escape_closes_then_deselects_then_opens_the_menu(monkeypatch):
    """Echap, une chose par appui : le panneau ouvert, puis la fiche
    epinglee, puis la bande choisie (sa fiche s'en va), puis le menu ; Echap
    referme le menu."""
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    play = _play(new_game(make_filled_world(40, 24, Terrain.VALLEE, wrap_x=True)))
    band = play.state.bands[play.selected]
    play.side_panel = "journal"
    play.pinned_hex = band.position
    _frames(play)
    reprendre = menu_layout(W, H)["items"]["reprendre"]
    menu_px = (reprendre[0] + 6, reprendre[1] + reprendre[3] // 2)

    def menu_drawn() -> bool:
        return _orange(play.renderer.screen.get_at(menu_px))

    assert play.renderer.band_hits, "la fiche de la bande est dessinée"
    assert play.renderer.side_hits.get("panel") == "journal"
    _key(play, pygame.K_ESCAPE)
    assert play.renderer.side_hits.get("panel") is None and not menu_drawn()
    _key(play, pygame.K_ESCAPE)
    assert play.pinned_hex is None and play.renderer.band_hits and not menu_drawn()
    _key(play, pygame.K_ESCAPE)
    assert not play.renderer.band_hits, "Échap désélectionne : la fiche de la bande s'en va"
    assert not menu_drawn(), "le menu ne s'ouvre pas encore"
    _key(play, pygame.K_ESCAPE)
    assert menu_drawn(), "rien d'ouvert, rien de choisi : Échap ouvre le menu"
    _key(play, pygame.K_ESCAPE)
    assert not menu_drawn(), "Échap referme le menu"
    assert play.selected is None, "la bande reste désélectionnée"


def _token(play):
    """Le jeton de la bande du chef tel qu'il est dessine (Renderer.keep_rects :
    vos bandes a l'ecran), ou None s'il n'est pas a l'ecran."""
    rects = play.renderer.keep_rects
    if not rects:
        return None
    x, y, w, h = rects[0]
    return x + w / 2, y + h / 2


def test_arrows_move_the_view_from_far_away():
    """La vraie planete, une partie neuve (253 lieux connus : une petite
    tache de tout loin) : tenue un tiers de seconde, une fleche deplace le
    jeton dessine de plus de 100 pixels, dans les quatre sens (avant : 20 a
    30 pixels, puis plus rien)."""
    st = new_game(_default_world())
    play = _play(st)
    for key in (pygame.K_RIGHT, pygame.K_LEFT, pygame.K_UP, pygame.K_DOWN):
        start = app._start_view(st, play.selected, W, H)
        play.set_cam((start[5], start[6], 0.0))
        play.zoom = play.zoom_goal = min_zoom_for(st.world, W, H)
        _frames(play, 3)
        before = _token(play)
        assert before is not None
        play._on_event(pygame.event.Event(pygame.KEYDOWN, key=key, mod=0, unicode="", scancode=0))
        _frames(play, 20)
        play._on_event(pygame.event.Event(pygame.KEYUP, key=key, mod=0, unicode="", scancode=0))
        _frames(play, 2)
        after = _token(play)
        assert after is not None
        assert math.hypot(after[0] - before[0], after[1] - before[1]) > 100, (key, before, after)


@pytest.mark.vraie_planete
def test_far_away_the_arrows_stop_with_known_land_still_drawn():
    """La butee tient toujours (le testeur du 2026-12-02 : la fleche tenue
    partait loin dans le noir) : tenue dix secondes, de tout loin, la vue
    s'arrete et des lieux connus restent DESSINES a l'ecran (des pixels qui
    ne sont ni l'espace ni l'inconnu). (Vers le haut : gauche et droite font
    tourner la planete sur son axe, et sa bande, a 57 degres sud, tourne alors
    autour du pole sans quitter l'ecran : la vue n'a pas de raison de
    s'arreter.)"""
    st = new_game(_default_world())
    play = _play(st)
    play.zoom = play.zoom_goal = min_zoom_for(st.world, W, H)
    play.selected = None  # sans la fiche de la bande, la carte est libre
    _frames(play, 3)
    play._on_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_UP, mod=0, unicode="", scancode=0))
    _frames(play, 600)
    stopped = play.cam()
    _frames(play, 10)
    assert play.cam() == stopped, "la vue est à la butée"
    play._on_event(pygame.event.Event(pygame.KEYUP, key=pygame.K_UP, mod=0, unicode="", scancode=0))
    _frames(play, 2)
    cx, cy, f, d = view_params(play.zoom, W, H, HUD_HEIGHT)
    shown = [hex_to_globe_screen(h, st.world, *play.cam(), cx, cy, f, d) for h in st.vision.explored]
    inside = [p for p in shown if p is not None and 0 <= p[0] < W and HUD_HEIGHT <= p[1] < H]
    assert inside, "des lieux connus restent à l'écran"
    shot = play.renderer.screen
    lit = 0
    for x, y in inside:
        r, g, b = shot.get_at((int(x), int(y)))[:3]
        if max(r, g, b) > 30:
            lit += 1
    # (2026-12-25 : une carte toute noire en laissait 165 sur 436, les jetons et
    # les noms ; la vraie, 358.)
    assert lit > 0.6 * len(inside), ("et ils sont dessinés (pas le noir de l'inconnu)", lit, len(inside))


def test_the_chosen_map_comes_back_with_the_game(monkeypatch, tmp_path):
    """Ressources choisie, retour au menu titre (la partie se sauvegarde),
    Continuer : la carte est encore Ressources (sa legende est posee sur la
    carte) ; une partie neuve repart sur Influence."""
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    world = make_filled_world(40, 24, Terrain.VALLEE, wrap_x=True)
    st = new_game(world)
    play = _play(st)
    play.save_path = tmp_path / "partie.json"
    _key(play, pygame.K_r)
    legend = map_mode_layout(W, H, False)["legend"]

    def legend_drawn(p) -> bool:
        return any(tuple(c[:3]) == tuple(legend) for c in p.renderer.cover)

    assert legend_drawn(play)
    play.leave()
    loaded = app._continue_boot(SimpleNamespace(fresh=lambda pid=None: world), W, H, tmp_path / "partie.json")
    boot, mode = loaded
    again = partie.Play(play.renderer, None, boot, map_mode=mode)
    _frames(again)
    assert again.renderer.map_mode == "ressources" and legend_drawn(again), "la carte choisie revient"
    fresh = _play(new_game(make_filled_world(40, 24, Terrain.VALLEE, wrap_x=True)))
    assert fresh.renderer.map_mode == "zones" and not legend_drawn(fresh)


# --- le deuxieme tour (2026-12-08) -------------------------------------------------------


def _tag_pixels(play):
    """L'interieur de l'etiquette "En pause" tel qu'il est a l'ecran (sans
    ses coins arrondis, ou passe la lueur du bouton du savoir)."""
    x, y, w, h = play.renderer.hud_hits["pause_tag"]
    return pygame.image.tobytes(play.renderer.screen.subsurface((x + 3, y + 3, w - 6, h - 6)), "RGB")


def test_nothing_covers_the_pause_tag(monkeypatch):
    """Le testeur : le panneau Decisions, puis la legende des Ressources,
    passaient sur "En pause" (pendue sous la barre). Dans la barre, elle est
    dessinee pixel pour pixel pareil, quoi qu'on ouvre : chaque panneau de
    droite, chaque grand ecran, chaque carte et sa legende."""
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    play = _play(new_game(make_filled_world(40, 24, Terrain.VALLEE, wrap_x=True)))
    play.state.clock.paused = True
    _frames(play, 2)
    bare = _tag_pixels(play)
    tag = play.renderer.hud_hits["pause_tag"]
    assert tag[1] >= 0 and tag[1] + tag[3] <= HUD_HEIGHT, "dans la barre"
    seen = []
    for panel in ("savoirs", "tribu", "peuples", "journal"):
        play.side_panel = panel
        _frames(play, 2)
        assert play.renderer.side_hits.get("panel") == panel
        seen.append((panel, _tag_pixels(play) == bare))
    play.side_panel = None
    for name in ("decisions", "tresor", "pays", "guerres", "commerce"):
        play.open_screen(name)
        _frames(play, 2)
        seen.append((name, _tag_pixels(play) == bare))
        screens.close_all(play.ui)
    for mode, _label in MAP_MODES:
        play.renderer.map_mode = mode
        _frames(play, 2)
        seen.append((mode, _tag_pixels(play) == bare))
    assert all(same for _what, same in seen), [what for what, same in seen if not same]


def _ready(st):
    """Quelques semaines : des savoirs deviennent possibles (une partie
    neuve n'en a aucun)."""
    for _ in range(40):
        if learning.available(st, st.viewer):
            return st
        tick(st)
    raise AssertionError("aucun savoir possible")


def _overlap(a, b) -> bool:
    return a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]


def test_the_pause_tag_never_meets_the_savoir_on_any_screen(monkeypatch):
    """De 1024 a 1920 pixels de large, le savoir a choisir (le bouton) ou a
    l'etude (sa barre) : l'etiquette tient entre les vitesses et lui, sans le
    toucher (plus courte s'il le faut : "Pause")."""
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    for width, height in ((1024, 640), (1280, 720), (1536, 864), (1920, 1080)):
        st = _ready(new_game(make_filled_world(40, 24, Terrain.VALLEE, wrap_x=True)))
        pygame.init()
        renderer = Renderer(pygame.display.set_mode((width, height)))
        play = partie.Play(renderer, None, app._start_view(st, partie_carte.first_player_band(st), width, height))
        st.clock.paused = True
        for learning_now in (None, objectifs.next_techs(st)[0]):
            st.tribes[st.viewer].learning = learning_now
            _frames(play, 2)
            hud = renderer.hud_hits
            tag = hud["pause_tag"]
            assert tag[1] >= 0 and tag[1] + tag[3] <= HUD_HEIGHT and tag[0] + tag[2] <= width
            others = [hud["savoir"], hud["pause"], *hud["speeds"].values(), *hud["accounts"].values()]
            assert not any(_overlap(tag, r) for r in others), (width, learning_now, tag, others)


def test_a_pause_always_says_its_cause_on_any_screen(monkeypatch):
    """UNE PAUSE DIT TOUJOURS SA CAUSE (2026-12-09, l'agent de l'arbre :
    apres « Apprendre », la barre du savoir a l'etude prenait la place et
    l'etiquette disait « Pause » au lieu de la cause). De 1024 a 1920 pixels,
    un savoir a l'etude ou a choisir, chaque cause : l'etiquette la nomme,
    et ne touche ni le savoir ni les vitesses."""
    from src.kora import events

    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    # La faim de la cause la menace toujours (l'etiquette suit sa cause :
    # Play._famine_still, 2026-12-12).
    monkeypatch.setattr(partie.Play, "_hungry", lambda self, b: True)
    for width, height in ((1024, 640), (1280, 720), (1536, 864), (1920, 1080)):
        st = _ready(new_game(make_filled_world(40, 24, Terrain.VALLEE, wrap_x=True)))
        pygame.init()
        renderer = Renderer(pygame.display.set_mode((width, height)))
        band = partie_carte.first_player_band(st)
        play = partie.Play(renderer, None, app._start_view(st, band, width, height))
        inst = events._new_instance(st, events.EVENTS["loups"], st.viewer, band)
        assert events.fire(st, inst)
        st.clock.paused = True
        # Des arrets que le joueur a demandes (non par defaut, 2026-12-20).
        play.settings.pauses.update(dict.fromkeys(partie.PAUSE_PREFS, True))
        causes = (("recherche", None, "recherche"), ("famine", band, "faim"), ("decision", inst.uid, "décision + faim"))
        for learning_now in (None, objectifs.next_techs(st)[0]):
            st.tribes[st.viewer].learning = learning_now
            for kind, what, word in causes:
                if kind == "recherche" and learning_now is not None:
                    continue  # un savoir choisi : cet arret n'a plus de cause
                play.pause_why = (kind, what)
                play.famine_pending = band if kind == "decision" else None
                _frames(play, 2)
                hud = renderer.hud_hits
                said = " ".join(hud["pause_head"]).lower()
                # « Savoir » : la forme la plus courte de la recherche.
                assert all(w in said for w in word.split(" + ")) or (kind == "recherche" and "savoir" in said), (width, learning_now, word, hud["pause_head"])
                tag = hud["pause_tag"]
                others = [hud["savoir"], hud["pause"], *hud["speeds"].values(), *hud["accounts"].values()]
                assert not any(_overlap(tag, r) for r in others), (width, learning_now, word, tag, others)


def test_the_end_of_a_research_is_told_and_time_goes_on(monkeypatch):
    """Le testeur : un savoir fini, la recherche s'arretait sans rien dire.
    Puis elle s'est dite a quatre endroits (l'alerte, la nouvelle, l'onglet,
    le bouton) ; depuis le 2026-12-20, UNE CHOSE, UN ENDROIT : le bouton
    « Choisir un savoir » de la barre, allume tant que rien n'est choisi ; sa
    bulle nomme ce qu'on peut apprendre. La nouvelle dit le savoir appris, en
    une ligne, ouvre l'arbre d'un clic, et s'en va ; le temps continue."""
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st = _ready(new_game(make_filled_world(40, 24, Terrain.VALLEE, wrap_x=True)))
    play = _play(st)
    me = st.tribes[st.viewer]
    pick = objectifs.next_techs(st)[0]
    me.learning = pick
    me.progress[pick] = learning.TECHS[pick].cost - 0.5
    _frames(play, 2)

    def alert_drawn() -> bool:
        return any(act == "tab_savoirs" for _rect, act in play.renderer.alert_hits)

    def news():
        return [(rect, t) for rect, t in play.renderer.toast_hits if t.get("action") == "tab_savoirs"]

    assert not alert_drawn(), "un savoir à l'étude : pas d'alerte"
    st.clock.paused, st.clock.speed = False, 1
    for _ in range(600):
        _frames(play)
        if me.learning != pick:
            break
    # La colonne et les nouvelles viennent avec l'image de la semaine finie,
    # prise en morceaux dans le calcul des images qui suivent (2026-12-08,
    # cinquieme tour) : une seconde au plus, meme la machine chargee.
    for _ in range(60):
        _frames(play)
        if news():
            break
    assert pick in me.knowledge
    assert not st.clock.paused, "la fin d'un savoir n'arrête pas le temps"
    assert not alert_drawn(), "la colonne de gauche ne le redit pas"
    drawn = news()
    assert drawn, "la nouvelle est dessinée, et se clique"
    text = drawn[0][1]["text"]
    assert learning.TECHS[pick].name in text and "à l'étude" not in text
    assert drawn[0][1]["forms"] == [f"Savoir appris : {learning.TECHS[pick].name}."], "une ligne"
    assert "savoir" in play.renderer.hud_hits, "le bouton du savoir est là"
    tip = " ".join(row[0] for row in render_tech.research_tip(st, True))
    assert learning.TECHS[objectifs.next_techs(st)[0]].name in tip, "ce qu'on peut apprendre ensuite"
    rect = drawn[0][0]
    at = (rect[0] + rect[2] // 2, rect[1] + rect[3] // 2)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: at)
    play._on_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=at, button=1))
    play._on_event(pygame.event.Event(pygame.MOUSEBUTTONUP, pos=at, button=1))
    _frames(play, 2)
    assert play.renderer.side_hits.get("panel") == "savoirs", "un clic sur la nouvelle ouvre l'arbre"
    ready = objectifs.next_techs(st)[0]
    assert play.renderer.side_hits["tech"]["detail_shown"] == ready, "sur un savoir qu'on peut apprendre"
    learn = play.renderer.side_hits["items"]["learn"]
    at = (learn[0] + learn[2] // 2, learn[1] + learn[3] // 2)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: at)
    play._on_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=at, button=1))
    play._on_event(pygame.event.Event(pygame.MOUSEBUTTONUP, pos=at, button=1))
    for _ in range(120):
        _frames(play)
        if me.learning:
            break
    _frames(play, 2)
    assert me.learning == ready, "Apprendre : il est à l'étude"
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    play.side_panel = None
    # L'arbre ferme, le temps repart et elle vieillit (une carte d'evenement
    # venue entre-temps l'arrete : « Plus tard », comme le joueur).
    for _ in range(20):
        if play.ui["event_open"] is not None:
            play.close_event()
        st.clock.paused = False
        _frames(play, 30)
        if not news():
            break
    assert not [t for _rect, t in news() if learning.TECHS[pick].name in t["text"]], "la nouvelle s'en va"


def test_choosing_a_savoir_opens_on_one_that_can_be_learnt(monkeypatch):
    """Rien a l'etude : T, le bouton "Choisir un savoir" de la barre,
    l'onglet Savoirs : l'arbre s'ouvre sur un savoir qu'on peut
    apprendre, Apprendre allume (vu en jouant la partie du testeur : le
    bouton ouvrait la fiche sur Premieres semailles, verrouillee). Un savoir
    a l'etude : la fiche le montre, comme avant."""
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st = _ready(new_game(make_filled_world(40, 24, Terrain.VALLEE, wrap_x=True)))
    play = _play(st)
    me = st.viewer

    def click(rect):
        at = (rect[0] + rect[2] // 2, rect[1] + rect[3] // 2)
        monkeypatch.setattr(pygame.mouse, "get_pos", lambda: at)
        play._on_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=at, button=1))
        play._on_event(pygame.event.Event(pygame.MOUSEBUTTONUP, pos=at, button=1))
        monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)

    ways = {
        "T": lambda: _key(play, pygame.K_t),
        "le bouton de la barre": lambda: click(play.renderer.hud_hits["savoir"]),
        "l'onglet": lambda: click(play.renderer.side_hits["tabs"]["savoirs"]),
    }
    for how, do in ways.items():
        play.side_panel, play.tech_pick = None, None
        _frames(play, 2)
        do()
        _frames(play, 2)
        assert play.renderer.side_hits.get("panel") == "savoirs", how
        shown = play.renderer.side_hits["tech"]["detail_shown"]
        assert shown == objectifs.next_techs(st)[0] and learning.status(st, me, shown) == "disponible", (how, shown)
    st.tribes[me].learning = shown
    play.side_panel, play.tech_pick = None, None
    _frames(play, 2)
    _key(play, pygame.K_t)
    assert play.renderer.side_hits["tech"]["detail_shown"] == shown, "à l'étude : la fiche le montre"


def _far_planet(selected=True):
    """La vraie planete, une partie neuve, de tout loin (la planete
    entiere) ; la bande choisie, ou aucune."""
    st = new_game(_default_world())
    play = _play(st)
    if not selected:
        play.selected = None
    play.zoom = play.zoom_goal = min_zoom_for(st.world, W, H)
    _frames(play, 3)
    return st, play


def _disk(play):
    cx, cy, f, d = view_params(play.zoom, W, H, HUD_HEIGHT)
    return cx, cy, f * limb_radius(d)


def _finder_center(play):
    """Le jeton du repere : sous son etiquette quand sa pointe va vers le
    bas (render._draw_finder, shape : 63 pixels de haut), sinon en haut."""
    x, y, w, h = play.renderer.finder[0]
    return x + w // 2, y + (40 if h == 63 else 16)


def test_the_marker_reads_as_a_key_and_says_what_it_finds(monkeypatch):
    """2026-12-08, cinquieme tour (le testeur, image 0073 : "Tab" sous le
    jeton se lisait comme le nom de la bande). Le repere dit "votre bande" a
    cote de la touche Tab, dessinee comme une touche du clavier ; jamais
    "Tab" seul. Le mot tient dans le rectangle du repere (il evite ce qui
    couvre la carte avec lui, et le clic y va)."""
    from src.kora import render as render_mod
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st, play = _far_planet()
    yaw, pitch, roll = play.cam()
    play.set_cam((yaw + math.pi, pitch, roll))
    _frames(play, 2)
    assert play.renderer.finder is not None
    seen, real = [], play.renderer._outlined_text
    monkeypatch.setattr(play.renderer, "_outlined_text", lambda font, text, *a, **k: seen.append(text) or real(font, text, *a, **k))
    _frames(play)
    assert render_mod.FINDER_LABEL in seen and render_mod.FINDER_KEY not in seen, seen
    rect = play.renderer.finder[0]
    assert rect[2] >= play.renderer.finder_label_width(), (rect, play.renderer.finder_label_width())


def test_a_band_behind_the_planet_has_a_marker_that_takes_you_there(monkeypatch):
    """Le testeur, de tout loin : la bande passee derriere la planete, plus
    rien ne la montrait. Un repere a sa couleur se pose hors du disque ; un
    clic dessus la choisit, la camera y va et le zoom de jeu revient : le
    repere s'en va, la bande est dessinee. 2026-12-11, tour 8 (le testeur A :
    il a pris le repere pour la bande, l'a clique pour la CHOISIR, la camera
    a glisse et son clic suivant a donne un ordre ailleurs) : pas encore
    choisie, le premier clic la choisit sans bouger la camera (comme un clic
    sur la bande) ; le second clic, ou Tab, y va (sa bulle le dit)."""
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st, play = _far_planet()
    assert play.renderer.finder is None, "la bande est à l'écran : pas de repère"
    yaw, pitch, roll = play.cam()
    play.set_cam((yaw + math.pi, pitch, roll))
    _frames(play, 2)
    finder = play.renderer.finder
    assert finder is not None, "derrière la planète : le repère"
    band = st.bands[finder[1]]
    assert band.tribe_id == st.viewer
    cx, cy, rim = _disk(play)
    fx, fy = _finder_center(play)
    assert math.hypot(fx - cx, fy - cy) > rim, "hors du disque"
    color = play.renderer._people_color(st, band.tribe_id)
    assert tuple(play.renderer.screen.get_at((fx + 2, fy + 2))[:3]) == tuple(color[:3]), "à la couleur du peuple"
    play.selected = None
    _frames(play, 2)
    fx, fy = _finder_center(play)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: (fx, fy))
    _frames(play, 2)
    said = [line for _rect, lines in theme.tips_seen() for line in lines]
    assert "Clic : la choisir · Tab : y aller." in said, said
    cam, zoom = play.cam(), play.zoom
    play._on_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=(fx, fy), button=1))
    play._on_event(pygame.event.Event(pygame.MOUSEBUTTONUP, pos=(fx, fy), button=1))
    _frames(play, 60)
    assert play.selected == band.id, "le premier clic la choisit"
    assert play.cam() == cam and play.zoom == zoom, "la caméra ne bouge pas : un clic pour choisir"
    assert play.renderer.finder is not None and play.renderer.finder[1] == band.id
    fx, fy = _finder_center(play)
    _frames(play, 2)
    said = [line for _rect, lines in theme.tips_seen() for line in lines]
    assert "Clic ou Tab : y aller." in said, said
    play._on_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=(fx, fy), button=1))
    play._on_event(pygame.event.Event(pygame.MOUSEBUTTONUP, pos=(fx, fy), button=1))
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    _frames(play, 120)
    assert play.selected == band.id
    assert abs(play.zoom - focus_zoom_for(st.world)) < 0.05, "le zoom de jeu revient"
    assert play.renderer.finder is None and play.renderer.keep_rects, "la bande est dessinée"
    assert not band.path, "le clic sur le repère n'envoie pas la bande"


def test_a_band_under_its_card_shows_through_and_under_the_column_has_a_marker(monkeypatch):
    """La meme famille, vue en jouant sa partie (2026-12-08) : la vue
    glissee, la bande passe sous sa propre fiche ; rien ne la montrait.
    DEPUIS LE 2026-12-11 (huitieme tour : la fiche a une place et ne se
    pousse plus) : sous sa fiche, la souris loin, la fiche s'efface et le
    jeton se voit, sans repere. Sous la colonne de gauche, le repere se
    pose a cote, la pointe vers elle ; un clic la ramene sur la carte libre."""
    from src.kora import layout
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st = new_game(_default_world())
    play = _play(st)
    _frames(play, 3)
    card = play.renderer.band_hits["box"]
    band = st.bands[play.selected]
    yaw, pitch, roll = play.cam()
    cx, cy, f, d = view_params(play.zoom, W, H, HUD_HEIGHT)

    def find(rect):
        # La camera qui pose la bande au milieu de rect (sans glisser).
        from src.kora import points
        from src.kora.globe import lonlat_from_offset, north_up_holding, ray_point
        col, row = points.to_colrow(*points.point_of(st.world, band))
        lon, lat = lonlat_from_offset(col, row, st.world.width, st.world.height)
        sx, sy = rect[0] + rect[2] // 2, rect[1] + rect[3] // 2
        point = ray_point((sx - cx) / f, (cy - sy) / f, d, 0.9)
        return north_up_holding(lon, lat, point, yaw, pitch) + (0.0,)

    under = find(card)
    assert under is not None
    play.set_cam(under)
    _frames(play, 20)
    assert play.renderer.band_hits["box"] == card, "la fiche reste à sa place"
    # DEPUIS LE TOUR 8 QUATER (2026-12-12) : plus de fenetre dans la fiche ;
    # sous sa fiche, la bande choisie a son repere, comme sous la colonne.
    assert play.renderer.finder is not None, "sous sa fiche : son repère"
    assert not theme.overlap(play.renderer.finder[0], card)
    column = play.renderer.goal_box
    assert column is not None
    hidden = find(column)
    assert hidden is not None
    play.set_cam(hidden)
    _frames(play, 3)
    finder = play.renderer.finder
    assert finder is not None, "sous la colonne : le repere"
    rect = finder[0]
    assert not theme.overlap(rect, column), (rect, column)
    fx, fy = rect[0] + rect[2] // 2, rect[1] + rect[3] // 2
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: (fx, fy))
    play._on_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=(fx, fy), button=1))
    play._on_event(pygame.event.Event(pygame.MOUSEBUTTONUP, pos=(fx, fy), button=1))
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    _frames(play, 90)
    assert play.renderer.finder is None, "la bande est revenue sur la carte libre"
    assert not band.path, "le clic sur le repère n'envoie pas la bande"


def test_no_marker_on_an_open_panel_or_the_tabs(monkeypatch):
    """L'arbre des savoirs ouvert (il couvre la carte) : le repere ne se
    pose ni sur lui ni sur les onglets de droite (vu en jouant sa partie :
    "Tab" sur les onglets, sous Decisions), que la bande soit sous l'arbre
    ou derriere la planete."""
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st, play = _far_planet()
    play.side_panel = "savoirs"
    for turn in (0.0, math.pi):
        yaw, pitch, roll = play.cam()
        play.set_cam((yaw + turn, pitch, roll))
        _frames(play, 3)
        side = play.renderer.side_hits
        shun = [side["box"], *(side.get("tabs") or {}).values()]
        finder = play.renderer.finder
        assert finder is None or not any(_overlap(finder[0], r) for r in shun), (turn, finder, shun)


def test_tab_goes_to_the_hidden_band_and_zooms_in(monkeypatch):
    """Tab, la bande derriere la planete : celle du repere, et le zoom de
    jeu (avant : la camera tournait, la bande restait un point)."""
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st, play = _far_planet()
    yaw, pitch, roll = play.cam()
    play.set_cam((yaw + math.pi, pitch, roll))
    _frames(play, 2)
    hidden = play.renderer.finder[1]
    _key(play, pygame.K_TAB)
    _frames(play, 120)
    assert play.selected == hidden
    assert abs(play.zoom - focus_zoom_for(st.world)) < 0.05
    assert play.renderer.finder is None and play.renderer.keep_rects


def test_the_band_is_always_shown_and_never_astride_the_rim(monkeypatch):
    """Un tour complet de la planete, de tout loin, par pas de 0,1 : a
    chaque image, la bande est dessinee SUR le disque ou son repere est la ;
    aucun jeton n'est a cheval sur le bord (le testeur : des marques qui
    flottaient au bord, a moitie dans le vide)."""
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    _st, play = _far_planet(selected=False)
    yaw, pitch, roll = play.cam()
    cx, cy, rim = _disk(play)
    for k in range(63):
        play.set_cam((yaw + 0.1 * k, pitch, roll))
        _frames(play)
        tokens = play.renderer.keep_rects
        assert tokens or play.renderer.finder is not None, k
        for x, y, w, h in tokens:
            pad = (h - 8) / 2
            bx, by, radius = x + pad, y + pad + 8, pad - 8
            assert math.hypot(bx - cx, by - cy) + radius <= rim + 1, (k, (bx, by, radius), rim)


def test_the_marker_follows_the_roll(monkeypatch):
    """La vue tournee sur elle-meme (le roulis) : le repere tourne avec,
    il montre toujours ou est la bande."""
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    _st, play = _far_planet(selected=False)
    yaw, _pitch, _roll = play.cam()
    cx, cy, _rim = _disk(play)
    angles = []
    for roll in (0.0, 0.8):
        # Face a l'equateur, de l'autre cote : elle est vraiment derriere (a sa
        # latitude, pres du pole, elle se voyait au bord du disque).
        play.set_cam((yaw + math.pi * 0.9, 0.0, roll))
        _frames(play, 2)
        assert play.renderer.finder is not None
        fx, fy = _finder_center(play)
        angles.append(math.atan2(fy - cy, fx - cx))
    turned = (angles[1] - angles[0] + math.pi) % (2 * math.pi) - math.pi
    assert abs(abs(turned) - 0.8) < 0.15, turned


def test_the_end_of_a_path_behind_the_planet_is_not_drawn_on_the_rim(monkeypatch):
    """Le testeur (de loin) : le but derriere la planete, son repere et
    "2 semaines" se posaient au bord du disque, a moitie dans le vide. Le
    but sur le disque : son repere et sa duree ; derriere : ni l'un ni
    l'autre (la piste s'arrete au bord)."""
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    world = make_filled_world(40, 24, Terrain.VALLEE, wrap_x=True)
    st = new_game(world)
    play = _play(st)
    band = st.bands[play.selected]
    col, row = axial_to_offset(band.position)
    goal = offset_to_axial((col + 8) % 40, row)
    assert set_goto(st, band.id, goal) and band.path
    play.zoom = play.zoom_goal = min_zoom_for(world, W, H)
    _frames(play, 2)
    cx, cy, f, d = view_params(play.zoom, W, H, HUD_HEIGHT)

    def label_drawn() -> bool:
        return play.renderer.route_label is not None

    yaw, pitch, roll = play.cam()
    found = {}
    for k in range(64):
        cam = (yaw + k * math.tau / 64, pitch, roll)
        here = hex_to_globe_screen(band.position, world, *cam, cx, cy, f, d)
        there = hex_to_globe_screen(goal, world, *cam, cx, cy, f, d)
        rim = f * limb_radius(d)
        if here is None or math.hypot(here[0] - cx, here[1] - cy) > 0.7 * rim:
            continue
        if there is None:
            found.setdefault("behind", cam)
        elif math.hypot(there[0] - cx, there[1] - cy) < 0.8 * rim:
            found.setdefault("shown", cam)
    assert {"behind", "shown"} <= set(found), found
    play.set_cam(found["shown"])
    _frames(play, 2)
    assert label_drawn(), "le but sur le disque : sa durée"
    play.set_cam(found["behind"])
    _frames(play, 2)
    assert not label_drawn(), "le but derrière la planète : rien au bord"


def test_choosing_a_card_option_does_not_read_what_the_screen_shows(monkeypatch):
    """2026-12-11, tour 8 bis (le testeur B : une image figee de 65 ms au clic
    sur un choix de carte ; mesure ici, sa_partie : 74 ms, dont 53 dans le
    clic). Choisir ne relit pas la carte entiere (les pastilles de tous ses
    choix et leurs marches promises : des chemins, des previsions) : seulement
    si le choix est permis (events.light_options) ; l'IA et le choix d'office
    de meme. Les memes textes que la fenetre pour un choix bloque."""
    from src.kora import events

    st = new_game(make_filled_world(40, 24, Terrain.VALLEE, wrap_x=True))
    bid = partie_carte.first_player_band(st)
    read = []
    real = events.summary_chips
    monkeypatch.setattr(events, "summary_chips", lambda *a, **k: (read.append(1), real(*a, **k))[1])
    for eid in ("troupeau", "loups"):
        inst = events._new_instance(st, events.EVENTS[eid], st.viewer, bid)
        assert events.fire(st, inst)
        shown = events.options_for(st, inst)
        light = events.light_options(st, inst)
        assert [(o["label"], o["blocked"]) for o in shown] == [(o["label"], o["blocked"]) for o in light], eid
        read.clear()
        events.choose(st, inst.uid, events.default_index(st, inst))
        assert not read, ("choisir ne lit pas les pastilles", eid, len(read))
        assert events.find(st, inst.uid) is None


def test_the_tree_of_knowledge_is_painted_before_the_first_image(monkeypatch):
    """2026-12-11, tour 8 bis (les deux testeurs : 127 et 165 ms d'image figee
    a l'ouverture des Savoirs ; 61 a 88 ms ici, la toile de l'arbre et tous ses
    textes peints d'un bloc). Sous l'ecran de chargement, app.play fait peindre
    l'arbre d'avance (Play.warm_screens), tel qu'il s'ouvrira : ouvert la meme
    semaine, la toile peinte d'avance est posee, pas refaite ; l'ecran n'a pas
    change (ses zones de clic, l'onglet ouvert)."""
    from src.kora import render_tech

    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: FAR)
    st = new_game(make_filled_world(40, 24, Terrain.VALLEE, wrap_x=True))
    play = _play(st)
    render_tech.forget()
    hits = play.renderer.side_hits
    play.warm_screens()
    assert play.renderer.side_hits is hits and play.side_panel is None
    painted = render_tech._CANVAS.get("toile")
    assert painted is not None, "la toile peinte d'avance"
    _frames(play, 3)
    play.open_savoirs()
    _frames(play)
    assert play.side_panel == "savoirs"
    assert render_tech._CANVAS.get("toile") is painted, "la toile d'avance, posée telle quelle"
