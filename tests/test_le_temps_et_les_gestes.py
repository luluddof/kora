"""Le temps et les gestes (2026-12-04, ce que des testeurs de la 0.34 ont vu),
verifies sur ce qui est DESSINE (ajouter-un-systeme 4.10) :
  - une partie chargee demarre en pause, a la vitesse qu'elle avait (avant :
    le temps repartait a la vitesse 5 avant qu'on ait regarde) ;
  - la vitesse en cours se distingue seule (avant : en vitesse 5, les cinq
    boutons s'allumaient) et la pause se voit (une etiquette sous la barre,
    qu'un clic relance) ;
  - Echap ferme ce qui est ouvert, puis deselectionne la bande, puis ouvre
    le menu (avant : il ouvrait le menu, la bande choisie) ;
  - les fleches deplacent la vue de tout loin (avant : leur butee lisait 9 x
    5 points de l'ecran ; la petite tache exploree quittait celui du milieu
    et la vue s'arretait apres deux images) ;
  - la carte choisie (Relief, Ressources...) reste celle de la partie quand
    on y revient du menu titre (avant : Influence a chaque fois)."""

import math
import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from types import SimpleNamespace

import pygame

from src.kora import app, partie, partie_carte, persist
from src.kora.globe import hex_to_globe_screen, view_params
from src.kora.layout import HUD_HEIGHT, map_mode_layout, menu_layout, min_zoom_for
from src.kora.render import Renderer
from src.kora.sim import _default_world, new_game
from src.kora.types import Terrain
from src.kora.world import make_filled_world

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
    assert "pause_tag" in hud, "la pause se voit (l'étiquette sous la barre)"
    assert play.state.tick_count == week, "le temps ne passe pas tout seul"
    colors = _speed_colors(play)
    assert not any(_orange(c) for c in colors.values()), "en pause, aucune vitesse n'est pleine"
    assert hud["shown"]["speeds"][5] == "choisie", "la vitesse qui reprendra reste marquée"
    # Espace : le temps repart, a la vitesse 5, seul le 5 est plein.
    _key(play, pygame.K_SPACE)
    _frames(play, 60)
    assert "pause_tag" not in renderer.hud_hits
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


def test_a_click_on_the_pause_tag_resumes_and_gives_no_order(monkeypatch):
    """L'etiquette "En pause" se clique (elle relance le temps) et le clic ne
    traverse pas vers la carte (la bande choisie ne part pas)."""
    play = _play(new_game(make_filled_world(40, 24, Terrain.VALLEE, wrap_x=True)))
    play.state.clock.paused = True
    _frames(play)
    tag = play.renderer.hud_hits["pause_tag"]
    at = (tag[0] + tag[2] // 2, tag[1] + tag[3] - 4)
    assert at[1] > HUD_HEIGHT, "l'étiquette pend sous la barre"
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
    assert lit > 0, "et ils sont dessinés (pas le noir de l'inconnu)"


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
