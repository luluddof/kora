"""Les controles de la carte (2026-12-02 ; sa demande : "rendre les controles
bien plus fluides", il perdait sa bande des le debut). Le point saisi reste
SOUS la souris quand on glisse la planete (avant : de pres, le sol filait 20
fois plus vite qu'elle) ; la molette zoome VERS la souris, par crans egaux ;
un clic gauche sur la carte donne son ordre, un clic gauche qui glisse fait
tourner la planete ; les fleches deplacent la vue ; un leger elan qu'un clic
arrete ; la camera ne saute pas apres un ordre."""

import math
import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from types import SimpleNamespace

import pygame

from src.kora import app, globe, partie, partie_carte
from src.kora.globe import PITCH_LIMIT, ZOOM_NOTCH, dist_from_zoom, limb_radius, view_params, zoom_step
from src.kora.layout import HUD_HEIGHT, max_zoom_for, min_zoom_for
from src.kora.render import Renderer
from src.kora.sim import new_game
from src.kora.types import Terrain
from src.kora.world import make_filled_world

W, H = 1280, 720
# Une planete de la taille des vraies (1536 x 768 : les zooms de la 0.20).
BIG = SimpleNamespace(width=1536, height=768)


class _Cam(partie_carte.MapInput):
    """La camera seule, sans dessin : les gestes de MapInput."""

    def __init__(self, world=BIG, zoom=3.0, yaw=0.4, pitch=0.2):
        self.state = SimpleNamespace(world=world)
        self.sw, self.sh = W, H
        self.zoom, self.globe_yaw, self.globe_pitch = zoom, yaw, pitch
        self.now = 0.0
        self.dragging, self.drag_button, self.last_mouse = False, 0, (0, 0)
        self.menu_open, self.side_panel, self.chat_text = False, None, None
        self.ui = {"event_open": None, "found": None, "situation_open": None}
        self.cam_init()

    def _land_in_view(self, yaw, pitch, roll):
        """Cette planete n'a pas de carte : toute est connue (la butee des
        fleches se juge sur une vraie partie, plus bas)."""
        return True

    def frames(self, n=1, dt=1 / 60):
        for _ in range(n):
            self.now += dt
            self.camera_step(dt)

    def under(self, at):
        """(longitude, latitude) du sol sous ce pixel."""
        cx, cy, f, d = view_params(self.zoom, W, H, HUD_HEIGHT)
        return globe.lonlat_under((at[0] - cx) / f, (cy - at[1]) / f, *self.cam(), d)

    def where(self, lonlat):
        """Ce point du sol a l'ecran (None : derriere la planete)."""
        cx, cy, f, d = view_params(self.zoom, W, H, HUD_HEIGHT)
        x, y, z = globe.rotate_xyz(*globe.xyz_from_lonlat(*lonlat), *self.cam())
        return globe.project_xyz(x, y, z, cx, cy, f, d)


def _gap(a, b) -> float:
    return math.inf if a is None or b is None else math.hypot(a[0] - b[0], a[1] - b[1])


def test_the_grabbed_ground_stays_under_the_mouse_at_every_zoom():
    """Glisser : le monde colle a la souris, de tout pres comme de tres loin
    (avant, au zoom du depart, 72 pixels de souris en faisaient 1483)."""
    for zoom in (min_zoom_for(BIG, W, H), 0.6, 1.5, 3.0, 5.16, max_zoom_for(BIG)):
        cam = _Cam(zoom=zoom)
        a = (W // 2 - 40, H // 2 + 30)
        ground = cam.under(a)
        cam.start_drag(3, a)
        for i in range(1, 13):
            at = (a[0] + 7 * i, a[1] - 4 * i)
            cam.drag_to(at)
            assert _gap(cam.where(ground), at) < 1.0, (zoom, i, cam.where(ground), at)
        cam.end_drag(fling=False)


def test_the_view_never_jumps_near_a_pole():
    """Pres d'un pole, un petit geste ne fait jamais bouger la vue d'un
    coup : son centre au plus DRAG_SWING fois la souris (globe.camera_moved),
    plus le nord qui revient (NORTH_SPEED par seconde) ; l'image tourne sur
    elle-meme d'au plus NORTH_TURN_MAX par pas."""
    for pitch in (1.25, 1.45, PITCH_LIMIT, -1.45):
        cam = _Cam(zoom=1.0, pitch=pitch)
        cx, cy, f, d = view_params(cam.zoom, W, H, HUD_HEIGHT)
        at = (W // 2 - 560, HUD_HEIGHT + 60)
        cam.start_drag(3, at)
        scale = globe.ground_scale(d, f)
        for i in range(60):
            nxt = (at[0] + (3 if i % 2 else -2), at[1] + 3)
            before = cam.cam()
            cam.now += 1 / 60
            cam.drag_to(nxt)
            swing = scale * globe.camera_moved(before, cam.cam())
            north = scale * (globe.NORTH_SPEED / 60 + globe.TURN_PER_MOVE * swing / scale)
            assert swing <= partie_carte.DRAG_SWING * math.hypot(nxt[0] - at[0], nxt[1] - at[1]) + 2.01 + north, (pitch, i, swing)
            m0, m1 = globe.camera_matrix(*before), globe.camera_matrix(*cam.cam())
            d_ = globe._mul(m1, tuple(zip(*m0)))
            assert abs(math.atan2(d_[1][0] - d_[0][1], d_[0][0] + d_[1][1])) <= globe.NORTH_TURN_MAX + 1e-6
            assert abs(cam.globe_pitch) <= PITCH_LIMIT + 1e-9
            at = nxt


def test_the_wheel_zooms_toward_the_mouse_smoothly():
    """Un cran de molette : le sol sous la souris y reste (moins de deux
    pixels), et le zoom y va en quelques images, pas d'un coup."""
    for at in ((W // 2 + 260, H // 2 - 130), (W // 2 - 300, H // 2 + 150)):
        for notch in (1, -1):
            cam = _Cam(zoom=2.0)
            ground = cam.under(at)
            start = cam.zoom
            cam.wheel_zoom(notch, at)
            cam.frames(1)
            assert cam.zoom != start and cam.zoom != cam.zoom_goal, "le zoom glisse vers son but"
            cam.frames(40)
            assert cam.zoom == cam.zoom_goal
            assert _gap(cam.where(ground), at) < 2.0, (at, notch, cam.where(ground))


def test_every_notch_does_the_same_and_the_range_is_short():
    """Chaque cran change la hauteur de la camera du meme facteur ; du plus
    loin au plus pres, une douzaine de crans (avant : 45, dont sept morts ;
    24 a 1,2 ; 2026-12-03, sa remarque "zoomer, dezoomer, c'est si lent" :
    1,4 par cran)."""
    zmin, zmax = min_zoom_for(BIG, W, H), max_zoom_for(BIG)
    z, n, ratios = zmin, 0, []
    while z < zmax and n < 100:
        nz = zoom_step(z, 1, zmin, zmax)
        ratios.append((dist_from_zoom(z) - 1) / (dist_from_zoom(nz) - 1))
        z, n = nz, n + 1
    assert 10 <= n <= 16, n
    assert all(abs(r - ZOOM_NOTCH) < 1e-6 for r in ratios[:-1]), ratios
    assert zoom_step(zmin, -1, zmin, zmax) == zmin and zoom_step(zmax, 1, zmin, zmax) == zmax
    # Au plus loin, toute la planete tient a l'ecran ; le premier cran agit.
    cx, cy, f, d = view_params(zmin, W, H, HUD_HEIGHT)
    assert f * limb_radius(d) < (H - HUD_HEIGHT) / 2
    assert dist_from_zoom(zoom_step(zmin, 1, zmin, zmax)) < dist_from_zoom(zmin)


def test_a_fling_glides_a_little_and_a_click_stops_it():
    cam = _Cam(zoom=3.0)
    a = (W // 2, H // 2)
    cam.start_drag(3, a)
    for i in range(1, 5):
        cam.now += 1 / 60
        cam.drag_to((a[0] + 25 * i, a[1]))
    cam.end_drag()
    assert cam.spin is not None, "lache en mouvement : un élan"
    yaw = cam.globe_yaw
    cam.frames(5)
    assert cam.globe_yaw != yaw
    cam.frames(120)
    assert cam.spin is None, "l'élan s'éteint"
    # Lache immobile : pas d'elan.
    cam.start_drag(3, a)
    cam.now += 1 / 60
    cam.drag_to((a[0] + 80, a[1]))
    cam.now += 0.3
    cam.end_drag()
    assert cam.spin is None
    # Un clic arrete l'elan.
    cam.spin = (0.0, 2.0, 0.0)
    cam._cam_stop()
    yaw = cam.globe_yaw
    cam.frames(10)
    assert cam.globe_yaw == yaw


def test_the_arrows_move_the_view_at_a_steady_speed():
    cam = _Cam(zoom=3.0, pitch=0.0)
    cx, cy, f, d = view_params(cam.zoom, W, H, HUD_HEIGHT)
    center = cam.under((cx, cy))
    cam.held.add(pygame.K_LEFT)
    cam.frames(30)
    moved = _gap(cam.where(center), (cx, cy))
    assert 0.8 * partie_carte.KEY_SPEED * 0.5 < moved < 1.2 * partie_carte.KEY_SPEED * 0.5, moved
    assert cam.where(center)[0] > cx, "la fleche gauche montre ce qui est à gauche"
    cam.held.clear()
    yaw = cam.globe_yaw
    cam.frames(10)
    assert cam.globe_yaw == yaw, "relachee : la vue s'arrête"
    # Dans l'arbre des savoirs, les fleches sont a l'arbre.
    cam.side_panel = "savoirs"
    cam.held.add(pygame.K_UP)
    cam.frames(10)
    assert cam.globe_yaw == yaw


def test_arrows_and_plus_minus_take_no_key_already_used():
    used = set(partie_carte.ACTION_KEYS) | set(partie_carte.PANEL_KEYS)
    assert not used & (set(partie_carte.PAN_KEYS) | set(partie_carte.ZOOM_KEYS))


def _real_play():
    pygame.init()
    renderer = Renderer(pygame.display.set_mode((W, H)))
    st = new_game(make_filled_world(40, 24, Terrain.VALLEE, wrap_x=True))
    st.clock.paused = True
    boot = app._start_view(st, partie_carte.first_player_band(st), W, H)
    play = partie.Play(renderer, None, boot)
    # La premiere image sans run() : la taille de l'ecran est connue des la
    # creation (un essai, tools/moteur.py, appellent _frame directement).
    assert (play.sw, play.sh) == (W, H)
    play._frame(1 / 60)
    return st, play


def _send(play, *events):
    for e in events:
        play._on_event(e)
    play.now += 1 / 60
    play._frame(1 / 60)


def _down(at, button=1):
    return pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=at, button=button)


def _up(at, button=1):
    return pygame.event.Event(pygame.MOUSEBUTTONUP, pos=at, button=button)


def _move(at):
    return pygame.event.Event(pygame.MOUSEMOTION, pos=at, rel=(0, 0), buttons=(1, 0, 0))


def test_the_game_starts_on_the_band_token(monkeypatch):
    st, play = _real_play()
    cx, cy, f, d = view_params(play.zoom, W, H, HUD_HEIGHT)
    spot = partie_carte.band_screen_positions(st, *play.cam(), cx, cy, f, d)[play.selected]
    assert _gap(spot, (cx, cy)) < 1.0, "la camera de départ est sur le jeton, pas sur le centre du lieu"


def test_a_left_click_orders_a_left_drag_turns_and_the_camera_never_jumps(monkeypatch):
    st, play = _real_play()
    sent = []
    real = partie.commands.apply
    monkeypatch.setattr(partie.commands, "apply", lambda state, cmd: sent.append(list(cmd)) or real(state, cmd))
    a = (W // 2 + 180, H // 2 - 120)
    # Glisser au clic gauche : la planete tourne, aucun ordre.
    yaw = play.globe_yaw
    _send(play, _down(a))
    for i in range(1, 6):
        _send(play, _move((a[0] + 16 * i, a[1])))
    _send(play, _up((a[0] + 80, a[1])))
    assert play.globe_yaw != yaw
    assert not [c for c in sent if c[1] == "goto"], sent
    play.spin = None
    # Un clic (la main tremble un peu) : l'ordre part au relachement, la
    # camera ne bouge pas.
    cam = (play.globe_yaw, play.globe_pitch, play.zoom)
    _send(play, _down(a))
    _send(play, _move((a[0] + 2, a[1] + 1)))
    assert not [c for c in sent if c[1] == "goto"], "pas avant le relachement"
    _send(play, _up((a[0] + 2, a[1] + 1)))
    for _ in range(20):
        _send(play)
    assert [c for c in sent if c[1] == "goto"], "le clic envoie la bande"
    assert (play.globe_yaw, play.globe_pitch, play.zoom) == cam, "la camera ne saute pas apres un ordre"


def test_a_wheel_notch_in_the_real_loop_keeps_the_ground_under_the_mouse(monkeypatch):
    st, play = _real_play()
    at = (W // 2 + 200, H // 2 - 100)
    cx, cy, f, d = view_params(play.zoom, W, H, HUD_HEIGHT)
    ground = globe.lonlat_under((at[0] - cx) / f, (cy - at[1]) / f, *play.cam(), d)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: at)
    _send(play, pygame.event.Event(pygame.MOUSEWHEEL, x=0, y=-1, flipped=False, precise_x=0.0, precise_y=-1.0))
    for _ in range(30):
        _send(play)
    cx, cy, f, d = view_params(play.zoom, W, H, HUD_HEIGHT)
    x, y, z = globe.rotate_xyz(*globe.xyz_from_lonlat(*ground), *play.cam())
    assert _gap(globe.project_xyz(x, y, z, cx, cy, f, d), at) < 2.0


def test_arrow_keys_in_the_real_loop(monkeypatch):
    st, play = _real_play()
    yaw = play.globe_yaw
    _send(play, pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RIGHT, mod=0, unicode="", scancode=0))
    for _ in range(10):
        _send(play)
    _send(play, pygame.event.Event(pygame.KEYUP, key=pygame.K_RIGHT, mod=0, unicode="", scancode=0))
    turned = play.globe_yaw
    assert turned < yaw, "la fleche droite montre ce qui est à droite"
    for _ in range(5):
        _send(play)
    assert play.globe_yaw == turned


def test_an_arrow_held_stops_before_the_known_lands_leave_the_screen():
    """La butee (le testeur, 2026-12-02 : la fleche droite tenue partait loin
    dans le noir) : la vue avance tant qu'une terre connue reste a l'ecran,
    puis s'arrete ; la fleche opposee repart aussitot."""
    st, play = _real_play()
    yaw = play.globe_yaw
    assert play._land_in_view(*play.cam())
    play.held.add(pygame.K_RIGHT)
    for _ in range(900):
        play.camera_step(1 / 60)
    assert play.globe_yaw != yaw, "la fleche a fait avancer la vue"
    assert play._land_in_view(*play.cam()), "une terre connue reste à l'écran"
    stopped = play.globe_yaw
    for _ in range(30):
        play.camera_step(1 / 60)
    assert play.globe_yaw == stopped, "la vue est à la butée"
    play.held.clear()
    play.held.add(pygame.K_LEFT)
    for _ in range(10):
        play.camera_step(1 / 60)
    assert play.globe_yaw > stopped, "la fleche opposee repart"
    play.held.clear()
