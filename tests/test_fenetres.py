"""LES FENETRES DEPLACABLES (2026-12-09, fenetres.py ; une idee d'un ami du
joueur : la fiche du tutoriel cachait la fenetre des Peuples).

  - toutes les fenetres posees sur la carte s'attrapent par leur barre de
    titre et se glissent : les panneaux (Savoirs, Tribu, Peuples et sa
    diplomatie, Journal), les grands ecrans, la carte d'evenement, la crise,
    la fondation, la fiche du tutoriel, la fiche d'un combat, la dalle et le
    rapport de bataille ;
  - deplacee, elle est LA MEME : ses pixels, ses clics (chaque point de la
    fenetre vise la meme chose), ses bulles, son defilement ;
  - fermee puis rouverte, elle revient a sa place de depart ;
  - elle ne sort jamais de l'ecran (sa barre reste attrapable), ni ne passe
    sur le rail des onglets ;
  - ce qui est sous elle ne s'allume pas et ne montre pas sa bulle (une
    autre fenetre, la fiche de la bande, la colonne de gauche) ;
  - le glisser ne fait glisser ni la carte ni ne donne d'ordre, ni a l'appui
    ni au relacher ;
  - ce qui etait dessous revit (les nouvelles reviennent dans leur coin) ;
  - la toile de l'arbre ne se repeint pas a chaque image du glisser ;
  - la barre se voit (une poignee), le curseur change.
Par la vraie boucle (Play._on_event, Play._frame), sur ce qui est dessine."""

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest

from src.kora import app, battle, diplo, events, fenetres, partie, partie_carte, render_tech, screens, sites, situations, tech, theme, tutoriel, villages
from src.kora.bands import split_band
from src.kora.layout import HUD_HEIGHT, side_hit, toast_box
from src.kora.render import Renderer
from src.kora.sim import new_game
from src.kora.situations import SPECS
from src.kora.types import FightMark, Terrain
from src.kora.world import make_filled_world

# La planete n'est qu'un fond pour ces essais (conftest._planete_simple).
pytestmark = pytest.mark.planete_simple

W, H = 1536, 864
AWAY = (-40, -40)  # la souris hors de l'ecran : aucun survol


def _prefs(monkeypatch):
    box: dict = {}
    monkeypatch.setattr(partie, "load_prefs", lambda: dict(box))
    monkeypatch.setattr(partie, "save_prefs", lambda prefs: box.clear() or box.update(prefs))


def _state():
    """Une partie neuve, tous les savoirs (tous les ecrans), un village et
    une bande nomade a cote (la fondation)."""
    st = new_game(make_filled_world(40, 24, Terrain.VALLEE, wrap_x=True))
    tribe = st.tribes[st.viewer]
    tribe.knowledge |= set(tech.TECHS)
    first = partie_carte.first_player_band(st)
    band = st.bands[first]
    band.population = max(band.population, 80)
    split_band(st, first)
    sites.make_camp(st, first)
    assert villages.found(st, first) is not None, villages.found_block(st, first)
    st.clock.paused = True
    return st


def _play(monkeypatch, st):
    _prefs(monkeypatch)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: AWAY)
    # Le temps de l'ecran arrete : les lueurs qui respirent ne changent pas
    # d'une image a l'autre (les pixels se comparent).
    monkeypatch.setattr(pygame.time, "get_ticks", lambda: 1000)
    pygame.init()
    renderer = Renderer(pygame.display.set_mode((W, H)))
    boot = app._start_view(st, partie_carte.first_player_band(st), W, H)
    play = partie.Play(renderer, None, boot)
    play._frame(1 / 60)
    return play


def _frames(play, n=2):
    for _ in range(n):
        play.now += 1 / 60
        play._frame(1 / 60)


def _settle(play, most=900):
    """Les images passent jusqu'a ce que la camera s'arrete (un glissement
    demande, Tab ou « Y aller », qui finit ; une fenetre qui s'ouvre ne la
    bouge plus : partie_ecrans, LA CAMERA NE BOUGE JAMAIS SEULE)."""
    last = None
    for _ in range(most):
        now = (play.globe_yaw, play.globe_pitch, play.zoom)
        if now == last:
            return
        last = now
        _frames(play, 1)


def _mouse(monkeypatch, at):
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: at)


def _nomad(st):
    return next(b.id for b in st.bands.values() if b.tribe_id == st.viewer and not b.village and b.population > 0)


def _village(st):
    return next(s.id for s in st.sites.values() if s.kind == "village" and s.tribe_id == st.viewer)


def _foreigner(st):
    return next(b for b in st.bands.values() if b.tribe_id != st.viewer and b.population > 0)


def _event(play):
    st = play.state
    inst = events._new_instance(st, events.EVENTS["loups"], st.viewer, partie_carte.first_player_band(st))
    assert events.fire(st, inst)
    play.open_event(inst.uid)
    return f"event:{inst.uid}"


def _situation(play):
    st = play.state
    inst = situations._start(st, SPECS["gibier"], None, 0, [st.viewer], {})
    play.open_situation(inst.uid)
    return f"situation:{inst.uid}"


def _mark(st, report=None):
    me = st.bands[partie_carte.first_player_band(st)]
    them = _foreigner(st)
    return FightMark(me.position, st.tick_count, st.clock.year, st.clock.week, st.viewer, them.tribe_id, "Vous", "Eux", 40, 30, 3, 9, 1.0, report)


def _open_fight(play):
    play.open_fight = _mark(play.state)
    return f"fight:{id(play.open_fight)}"


def _open_battle(play):
    st = play.state
    mine = st.bands[_nomad(st)]
    them = _foreigner(st)
    them.position = mine.position
    bt = battle.start(st, mine, them, mine.position, hunted=True)
    return f"battle:{bt.uid}"


def _panel(name):
    def opener(play):
        play.side_panel = name
        return f"panel:{name}"
    return opener


def _screen(name):
    def opener(play):
        if name == "village":
            play.open_village(_village(play.state))
        else:
            screens.open(play.ui, name)
        return f"screen:{name}"
    return opener


def _found(play):
    bid = _nomad(play.state)
    play.open_found(bid)
    return f"found:{bid}"


def _tuto(play):
    tutoriel.guide_open(play, 2)
    return "tuto:coin"


def _diplomacy(play):
    tid = _foreigner(play.state).tribe_id
    diplo.make_contact(play.state, play.state.viewer, tid, quiet=True)
    play.open_diplomacy(tid)
    return "panel:peuples"


OPENERS = {
    "savoirs": _panel("savoirs"),
    "tribu": _panel("tribu"),
    "peuples": _panel("peuples"),
    "diplomatie": _diplomacy,
    "journal": _panel("journal"),
    "village": _screen("village"),
    "commerce": _screen("commerce"),
    "tresor": _screen("tresor"),
    "pays": _screen("pays"),
    "guerres": _screen("guerres"),
    "decisions": _screen("decisions"),
    "evenement": _event,
    "crise": _situation,
    "fondation": _found,
    "tutoriel": _tuto,
    "combat": _open_fight,
    "bataille": _open_battle,
}


def _grip_point(play, key):
    """Un point de la barre de la fenetre qui l'attrape (pas un bouton)."""
    win = play.renderer.windows[key]
    bx, by, bw, bh = win.bar
    y = by + min(14, bh // 2)
    xs = [bx + bw // 2] + list(range(bx + 6, bx + bw - 6, 7))
    for x in xs:
        if 0 <= x < W and fenetres.grab_at(play.renderer, x, y) == key:
            return (x, y)
    raise AssertionError(f"rien n'attrape la barre de {key}")


def _drag(monkeypatch, play, start, end, steps=6):
    """Appuyer, glisser, relacher : par la vraie boucle, une image par pas."""
    _mouse(monkeypatch, start)
    play._on_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=start, button=1))
    last = start
    for i in range(1, steps + 1):
        p = (start[0] + (end[0] - start[0]) * i // steps, start[1] + (end[1] - start[1]) * i // steps)
        _mouse(monkeypatch, p)
        play._on_event(pygame.event.Event(pygame.MOUSEMOTION, pos=p, rel=(p[0] - last[0], p[1] - last[1]), buttons=(1, 0, 0)))
        last = p
        _frames(play, 1)
    play._on_event(pygame.event.Event(pygame.MOUSEBUTTONUP, pos=end, button=1))
    _frames(play, 1)
    _mouse(monkeypatch, AWAY)
    _frames(play, 1)


def _inner(box, pad=8):
    return pygame.Rect(box[0] + pad, box[1] + pad, box[2] - 2 * pad, box[3] - 2 * pad).clip(pygame.Rect(0, 0, W, H))


def _pixels(play, rect):
    return pygame.image.tobytes(play.renderer.screen.subsurface(rect).copy(), "RGB")


def _probe(play, key):
    """Ce que vise la souris en chaque point de la fenetre (son hit)."""
    win = play.renderer.windows[key]
    return win.hit


def _quiet_orders(monkeypatch, play):
    """Les ordres et les clics qui arrivent a la carte."""
    seen = []
    real_click, real_issue = play.click_map, play.issue
    monkeypatch.setattr(play, "click_map", lambda mx, my, shift=False: seen.append(("carte", mx, my)) or real_click(mx, my, shift))
    monkeypatch.setattr(play, "issue", lambda cmd, *a, **k: seen.append(("ordre", cmd)) or real_issue(cmd, *a, **k))
    return seen


@pytest.mark.parametrize("name", list(OPENERS))
def test_every_window_moves_by_its_title_bar_and_stays_the_same(monkeypatch, name):
    """Chaque fenetre : attrapee par sa barre, glissee, elle est la meme a
    sa nouvelle place (les memes pixels, chaque point vise la meme chose) ;
    le glisser ne donne aucun ordre et ne bouge pas la carte ; fermee puis
    rouverte, elle revient a sa place de depart."""
    st = _state()
    play = _play(monkeypatch, st)
    key = OPENERS[name](play)
    _frames(play)
    _settle(play)
    r = play.renderer
    assert key in r.windows, (name, list(r.windows))
    win = r.windows[key]
    start = win.box
    assert win.off == (0, 0) and win.box == win.start, "elle s'ouvre à sa place de départ"
    before = _pixels(play, _inner(start))
    hit = win.hit
    grid = [(x, y) for x in range(start[0] + 3, start[0] + start[2] - 3, 11) for y in range(start[1] + 3, start[1] + start[3] - 3, 11)
            if 0 <= x < W and HUD_HEIGHT <= y < H]
    aimed = {p: hit(*p) for p in grid}
    seen = _quiet_orders(monkeypatch, play)
    cam = (play.globe_yaw, play.globe_pitch, play.zoom)
    selected = play.selected
    lo_x, hi_x, lo_y, hi_y = fenetres.bounds(start, win.bar[3], W, H, fenetres.right_edge(r))
    # Vers ou elle peut aller : en bas, et du cote ou il y a de la place.
    want = (-90 if -90 >= lo_x else min(90, hi_x), min(60, hi_y))
    assert want != (0, 0), (name, "elle ne peut pas bouger", start)
    grip = _grip_point(play, key)
    _drag(monkeypatch, play, grip, (grip[0] + want[0], grip[1] + want[1]))
    win = r.windows[key]
    assert win.off == want and win.box == (start[0] + want[0], start[1] + want[1], start[2], start[3]), (name, win.off, want)
    assert not seen and play.left_press is None and not play.dragging, (name, "le glisser ne donne aucun ordre", seen)
    assert (play.globe_yaw, play.globe_pitch, play.zoom) == cam and play.selected == selected, (name, "la carte et la bande ne bougent pas")
    moved = r.windows[key].box
    inner = _inner(start)
    after = _pixels(play, inner.move(want[0], want[1]).clip(pygame.Rect(0, 0, W, H)))
    if inner.move(want[0], want[1]).clip(pygame.Rect(0, 0, W, H)).size == inner.size:
        assert after == before, (name, "deplacee, elle se dessine pareil")
    for (x, y), what in aimed.items():
        if 0 <= x + want[0] < W and HUD_HEIGHT <= y + want[1] < H:
            assert r.windows[key].hit(x + want[0], y + want[1]) == what, (name, "un point de la fenêtre vise la même chose", (x, y), what)
    assert moved[1] >= HUD_HEIGHT
    # Fermee (Echap, ou ce qui la ferme), puis rouverte : a sa place de depart.
    _close(play, key)
    _frames(play)
    assert key not in r.windows and key not in play.win_moves, (name, "fermée, son écart s'efface")
    key2 = OPENERS[name](play) if not key.startswith(("fight:", "battle:")) else key
    if key.startswith("fight:"):
        play.open_fight = _mark(play.state)
        key2 = f"fight:{id(play.open_fight)}"
    if key.startswith("battle:"):
        key2 = _open_battle(play)
    _frames(play)
    assert r.windows[key2].box == start, (name, "rouverte, elle revient à sa place de départ")


def _close(play, key):
    if key.startswith("panel:"):
        play.side_panel = None
    elif key.startswith("screen:"):
        screens.close_all(play.ui)
    elif key.startswith("event:"):
        play.close_event()
    elif key.startswith("situation:"):
        play.close_situation()
    elif key.startswith("found:"):
        play.close_found()
    elif key.startswith("tuto:"):
        tutoriel.guide_close(play)
    elif key.startswith("fight:"):
        play.open_fight = None
    elif key.startswith("battle:"):
        play.state.battles.clear()


def test_a_window_never_leaves_the_screen(monkeypatch):
    """Glissee tres loin, dans chaque direction : elle reste TOUTE ENTIERE
    dans l'ecran, sous la barre du haut (2026-12-10, tour 7 : ses boutons et
    sa poignee toujours a l'ecran), on peut toujours la rattraper. La carte
    a decider aussi : ses choix restent visibles en entier (le testeur : une
    carte glissee presque hors de l'ecran, ses choix disparus, l'ecran voile
    et bloque)."""
    st = _state()
    play = _play(monkeypatch, st)
    r = play.renderer
    for name in ("journal", "evenement"):
        key = OPENERS[name](play)
        _frames(play)
        for far in ((-3000, 0), (3000, 0), (0, -3000), (0, 3000), (-3000, 3000), (3000, 3000)):
            grip = _grip_point(play, key)
            _drag(monkeypatch, play, grip, (grip[0] + far[0], grip[1] + far[1]), steps=3)
            bx, by, bw, bh = r.windows[key].box
            assert HUD_HEIGHT <= by and by + bh <= H and 0 <= bx and bx + bw <= W, (name, far, r.windows[key].box)
            assert _grip_point(play, key)
            # Le rail des onglets reste a decouvert (on l'atteint toujours).
            rail = min(t[0] for t in r.side_hits["tabs"].values())
            assert bx + bw <= max(rail, r.windows[key].start[0] + r.windows[key].start[2]), (name, far, r.windows[key].box, rail)
            if name == "evenement":
                # Chacun de ses choix, entier, dans l'ecran.
                opts = list(r.event_hits["modal"]["options"].values())
                assert opts
                for ox, oy, ow, oh in opts:
                    assert 0 <= ox and ox + ow <= W and HUD_HEIGHT <= oy and oy + oh <= H, (far, (ox, oy, ow, oh))
        _close(play, key)
        _frames(play)


def test_a_click_in_a_moved_window_does_what_it_did(monkeypatch):
    """Le journal deplace : un clic sur un filtre filtre, la molette fait
    defiler ; la carte d'evenement deplacee : un choix se choisit ; le
    tutoriel deplace : Suivant avance."""
    st = _state()
    play = _play(monkeypatch, st)
    r = play.renderer
    key = _panel("journal")(play)
    _frames(play)
    grip = _grip_point(play, key)
    _drag(monkeypatch, play, grip, (grip[0] - 400, grip[1] + 40))
    items = r.side_hits["items"]
    x, y, w, h = items["filter_combat"]
    was = play.log_filter
    _mouse(monkeypatch, (x + w // 2, y + h // 2))
    play._on_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=(x + w // 2, y + h // 2), button=1))
    play._on_event(pygame.event.Event(pygame.MOUSEBUTTONUP, pos=(x + w // 2, y + h // 2), button=1))
    _frames(play)
    assert side_hit(r.side_hits, x + w // 2, y + h // 2) == "filter_combat" and play.log_filter != was, "le filtre du journal deplace filtre"
    box = r.side_hits["box"]
    assert box[0] < W - 400 - 300, "le journal est bien ailleurs"
    play.ui["log_scroll"] = 0
    _mouse(monkeypatch, (box[0] + box[2] // 2, box[1] + box[3] - 40))
    play._on_event(pygame.event.Event(pygame.MOUSEWHEEL, x=0, y=-1, precise_y=-1.0, flipped=False))
    assert play.ui.get("log_scroll", 0) > 0, "la molette fait defiler le journal deplace"
    play.side_panel = None
    _frames(play)
    # La carte d'evenement deplacee : son premier choix se choisit.
    key = _event(play)
    _frames(play)
    grip = _grip_point(play, key)
    _drag(monkeypatch, play, grip, (grip[0] + 120, grip[1] + 70))
    seen = _quiet_orders(monkeypatch, play)
    lay = r.event_hits["modal"]
    x, y, w, h = lay["options"][0]
    _mouse(monkeypatch, (x + w // 2, y + h // 2))
    play._on_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=(x + w // 2, y + h // 2), button=1))
    play._on_event(pygame.event.Event(pygame.MOUSEBUTTONUP, pos=(x + w // 2, y + h // 2), button=1))
    assert any(kind == "ordre" for kind, *_rest in seen), "le choix de la carte deplacee part"
    _mouse(monkeypatch, AWAY)
    play.close_event()
    _frames(play)
    # Le tutoriel deplace : Suivant avance d'une etape ; la croix a sa bulle.
    key = _tuto(play)
    _frames(play)
    grip = _grip_point(play, key)
    _drag(monkeypatch, play, grip, (grip[0] + 500, grip[1] + 200))
    lay = r.tuto_hits
    assert lay["box"][0] >= 400, lay["box"]
    cx, cy, cw, ch = lay["close"]
    _mouse(monkeypatch, (cx + cw // 2, cy + ch // 2))
    theme.tips_seen()
    _frames(play, 1)
    tips = theme.tips_seen()
    assert any("Fermer le tutoriel" in line for _rect, lines in tips for line in lines), "la bulle suit la fenetre"
    # L'etape 2 (Marcher) est a faire : Suivant attend le geste, Passer
    # (au milieu, 2026-12-13) avance.
    x, y, w, h = lay["skip"]
    step = play.ui["tuto"]["step"]
    _mouse(monkeypatch, (x + w // 2, y + h // 2))
    play._on_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=(x + w // 2, y + h // 2), button=1))
    play._on_event(pygame.event.Event(pygame.MOUSEBUTTONUP, pos=(x + w // 2, y + h // 2), button=1))
    assert play.ui["tuto"]["step"] == step + 1, "Passer, dans la fiche deplacee"
    # L'etape suivante reste ou le joueur a pose la fiche (elle ne lui
    # resaute pas dessus a chaque Suivant) ; fermee puis rouverte : au coin.
    _mouse(monkeypatch, AWAY)
    _frames(play)
    assert r.tuto_hits["box"][0] >= 400, ("l'etape suivante garde la place", r.tuto_hits["box"])
    tutoriel.guide_close(play)
    _frames(play)
    tutoriel.guide_open(play, 2)
    _frames(play)
    assert r.tuto_hits["box"][0] < 400, ("rouverte : à sa place de départ", r.tuto_hits["box"])


def test_only_the_veiling_card_can_be_grabbed(monkeypatch):
    """Une carte qui voile l'ecran (un evenement) ouverte sur un panneau :
    seule elle s'attrape ; la barre du panneau, dessous, est inerte."""
    st = _state()
    play = _play(monkeypatch, st)
    _panel("journal")(play)
    _frames(play)
    bar = play.renderer.windows["panel:journal"].bar
    _event(play)
    _frames(play)
    x, y = bar[0] + 20, bar[1] + 12
    if not fenetres._inside(play.renderer.windows[[k for k in play.renderer.windows if k.startswith("event:")][0]].box, x, y):
        assert fenetres.grab_at(play.renderer, x, y) is None


def test_the_news_come_back_when_the_panel_moves_away(monkeypatch):
    """Le journal ouvert : les nouvelles se rangent sous lui ou a sa gauche.
    Deplace loin a gauche, il ne couvre plus leur coin : elles y reviennent
    (toast_box sans panneau), et rien ne les cache."""
    st = _state()
    play = _play(monkeypatch, st)
    play.side_panel = "journal"
    _frames(play)
    r = play.renderer
    grip = _grip_point(play, "panel:journal")
    _drag(monkeypatch, play, grip, (grip[0] - 900, grip[1] + 10))
    play.toast("Une nouvelle pour voir")
    _frames(play, 3)
    box = r.side_hits["box"]
    card = (r.band_hits or {}).get("box")
    home = toast_box(W, H, None, card)
    assert r.toast_rects, "la nouvelle se dessine"
    for rect, _toast, _lines in r.toast_rects:
        assert not theme.overlap(rect, box), "aucune nouvelle sous le journal"
        assert home[0] - 30 <= rect[0] and rect[0] + rect[2] <= home[0] + home[2] + 30, ("dans son coin", rect, home)


def test_the_tree_canvas_is_not_repainted_while_the_tree_moves(monkeypatch):
    """L'arbre des savoirs, la fenetre la plus lourde : glisse, sa toile est
    posee plus loin, pas repeinte (une image figee a chaque pas, sinon)."""
    st = _state()
    play = _play(monkeypatch, st)
    play.side_panel = "savoirs"
    _frames(play, 3)
    painted = []
    real = render_tech._repaint
    monkeypatch.setattr(render_tech, "_repaint", lambda *a, **k: painted.append(1) or real(*a, **k))
    grip = _grip_point(play, "panel:savoirs")
    _drag(monkeypatch, play, grip, (grip[0] - 200, grip[1] + 120), steps=10)
    # Elle reste entiere dans l'ecran (2026-12-10, tour 7) : presque aussi
    # grande que lui, elle ne bouge que de peu, mais elle bouge.
    win = play.renderer.windows["panel:savoirs"]
    lo_x, _hi_x, _lo_y, hi_y = fenetres.bounds(win.start, win.bar[3], W, H, fenetres.right_edge(play.renderer))
    assert win.off == (max(-200, lo_x), min(120, hi_y)) and win.off != (0, 0), win.off
    assert len(painted) == 0, f"la toile repeinte {len(painted)} fois pendant le glisser"


def test_the_bar_shows_it_can_be_grabbed(monkeypatch):
    """Sur une barre qui s'attrape : la croix de deplacement ; ailleurs, la
    fleche ; la poignee s'eclaire sous la souris."""
    st = _state()
    play = _play(monkeypatch, st)
    cursors = []
    monkeypatch.setattr(pygame.mouse, "set_cursor", lambda *a: cursors.append(a[0]))
    fenetres._CURSOR["kind"] = None
    play.side_panel = "tribu"
    _frames(play)
    grip = _grip_point(play, "panel:tribu")
    _mouse(monkeypatch, grip)
    _frames(play)
    assert cursors and cursors[-1] == pygame.SYSTEM_CURSOR_SIZEALL
    assert play.renderer.window_hot == "panel:tribu"
    _mouse(monkeypatch, AWAY)
    _frames(play)
    assert cursors[-1] == pygame.SYSTEM_CURSOR_ARROW and play.renderer.window_hot is None


@pytest.mark.parametrize("name", ["savoirs", "peuples", "village", "commerce", "tresor", "pays", "guerres"])
def test_a_moved_big_window_lets_the_map_show(monkeypatch, name):
    """Un grand ecran pose un fond de nuit sous lui (theme.backdrop : pas de
    bande de carte dans ses marges) ; deplace, ce qu'il cachait se montre et
    vit : plus de fond de nuit, la carte autour de lui. (Un peuple connu :
    sans aucun, Peuples est une petite fenetre sans fond ; 2026-12-10.)"""
    from src.kora import diplo
    st = _state()
    diplo.make_contact(st, st.viewer, next(t for t in st.tribes if t != st.viewer), quiet=True)
    play = _play(monkeypatch, st)
    key = OPENERS[name](play)
    _frames(play)
    _settle(play)
    night = []
    real = theme.backdrop
    monkeypatch.setattr(theme, "backdrop", lambda surf, rect: night.append(rect) or real(surf, rect))
    _frames(play, 1)
    assert night, (name, "à sa place de départ : le fond de nuit")
    grip = _grip_point(play, key)
    _drag(monkeypatch, play, grip, (grip[0] - 60, grip[1] + 80))
    night.clear()
    _frames(play, 1)
    assert play.renderer.windows[key].off != (0, 0) and not night, (name, "deplace : la carte se voit autour")


def test_a_moved_panel_does_not_chase_the_band_card_nor_hide_the_band(monkeypatch):
    """Le journal promene par-dessus la fiche de la bande : la fiche reste a
    sa place (dessous), elle ne saute pas ni ne disparait (joue le
    2026-12-09 : elle disparaissait). « Voir » pose la bande a cote du
    panneau deplace, jamais dessous (free_spot)."""
    st = _state()
    play = _play(monkeypatch, st)
    play.selected = _nomad(st)
    _frames(play)
    _settle(play)
    assert play.renderer.band_hits["box"][2] > 0
    play.side_panel = "journal"
    _frames(play)
    _settle(play)
    # La place de la fiche, le journal ouvert (a sa place, il la range a sa
    # gauche : 2026-12-10, septieme tour, la fiche a des places fixes et
    # n'en prend jamais une qu'un panneau ouvert couvre).
    card = play.renderer.band_hits["box"]
    grip = _grip_point(play, "panel:journal")
    box = play.renderer.windows["panel:journal"].box
    _drag(monkeypatch, play, grip, (grip[0] - (box[0] - card[0]) + 40, grip[1] + card[1] - 60 - box[1]))
    moved = play.renderer.windows["panel:journal"].box
    assert theme.overlap(moved, card), "le journal est pose sur la fiche"
    assert play.renderer.band_hits.get("box") == card, ("la fiche reste à sa place", play.renderer.band_hits.get("box"), card)
    sx, sy = play.free_spot()
    assert not fenetres._inside(moved, sx, sy), ("Voir : à côté du panneau déplacé", (sx, sy), moved)
    # La bulle d'une jauge cachee sous le journal ne perce pas la fenetre.
    gauges = [g for g in play.renderer.band_hits.get("gauges", ()) if fenetres._inside(moved, g[0] + 8, g[1] + 8)]
    assert gauges, "une jauge de la fiche est sous le journal"
    tips = []
    real = theme.tooltip
    monkeypatch.setattr(theme, "tooltip", lambda *a, **k: (tips.append(k.get("avoid")), real(*a, **k))[1])
    _mouse(monkeypatch, (gauges[0][0] + 8, gauges[0][1] + 8))
    _frames(play)
    assert tuple(gauges[0]) not in [tuple(t) for t in tips if t], "la bulle de la jauge cachée perce le journal"


def test_the_left_column_does_not_light_up_through_a_moved_window(monkeypatch):
    """Le journal pose sur la colonne de gauche (ici sur une carte
    d'evenement en attente) : la garde de la colonne (render_objectifs._hover,
    dont se servent le chemin et les alertes, et leurs bulles) dit « pas
    survole » quand la souris est sur la fenetre (fenetres.under)."""
    from src.kora import render_objectifs

    st = _state()
    inst = events._new_instance(st, events.EVENTS["loups"], st.viewer, partie_carte.first_player_band(st))
    assert events.fire(st, inst)
    play = _play(monkeypatch, st)
    play.side_panel = "journal"
    _frames(play)
    _settle(play)
    cards = [rect for key, rect in play.renderer.event_hits.items() if isinstance(key, int)]
    assert cards, "la carte attend dans la colonne"
    goal = cards[0]
    grip = _grip_point(play, "panel:journal")
    box = play.renderer.windows["panel:journal"].box
    _drag(monkeypatch, play, grip, (grip[0] - (box[0] - goal[0]), grip[1] + (goal[1] - box[1])))
    moved = play.renderer.windows["panel:journal"].box
    at = (goal[0] + 20, goal[1] + 12)
    assert fenetres._inside(moved, *at), ("le journal couvre le chemin", moved, goal)
    _mouse(monkeypatch, at)
    _frames(play)
    assert not render_objectifs._hover(goal, play.renderer), "l'étape cachée s'allume à travers le journal"
    assert render_objectifs._hover(goal), "sans fenêtre, la même souris l'allumerait"


def test_the_left_column_stays_put_when_the_tutorial_box_moves(monkeypatch):
    """La colonne de gauche se range sous la fiche du tutoriel : la fiche
    promenee ne la tire pas avec elle (joue le 2026-12-09 : posee au milieu,
    la fiche avait fait descendre le chemin du premier village de 230 px)."""
    from src.kora import render_objectifs

    st = _state()
    inst = events._new_instance(st, events.EVENTS["loups"], st.viewer, partie_carte.first_player_band(st))
    assert events.fire(st, inst)
    play = _play(monkeypatch, st)
    key = _tuto(play)
    _frames(play)
    _settle(play)
    r = play.renderer
    top = render_objectifs.column_top(r)
    card = next(rect for k, rect in r.event_hits.items() if isinstance(k, int))
    grip = _grip_point(play, key)
    _drag(monkeypatch, play, grip, (grip[0] + 600, grip[1] + 250))
    assert r.windows[key].off != (0, 0)
    _frames(play)
    assert render_objectifs.column_top(r) == top, "la colonne ne suit pas la fiche"
    now = next(rect for k, rect in r.event_hits.items() if isinstance(k, int))
    assert now[1] == card[1], ("la carte d'événement garde sa place", card, now)


def test_shown_things_land_beside_a_moved_tutorial_box(monkeypatch):
    """La fiche du tutoriel posee au milieu de la carte : ce que le jeu
    montre (« Voir », une etape qui montre la bande) se pose a cote d'elle,
    jamais dessous (free_spot ; joue le 2026-12-09, l'etape 2 posait la
    bande juste sous la fiche deplacee)."""
    st = _state()
    play = _play(monkeypatch, st)
    key = _tuto(play)
    _frames(play)
    _settle(play)
    home = play.free_spot()
    grip = _grip_point(play, key)
    box = play.renderer.windows[key].box
    _drag(monkeypatch, play, grip, (grip[0] + int(home[0] - box[0] - box[2] // 2), grip[1] + int(home[1] - box[1] - box[3] // 2)))
    moved = play.renderer.tuto_hits["box"]
    assert fenetres._inside(moved, *home), ("la fiche est posée là où le jeu montrait", moved, home)
    assert not fenetres._inside(moved, *play.free_spot()), ("à côté de la fiche déplacée", moved, play.free_spot())


def test_a_card_opening_during_a_drag_ends_it_quietly(monkeypatch):
    """Joue le 2026-12-09 a la vitesse 5 : la derniere semaine d'une carte a
    decider l'ouvre pendant qu'on promene le journal. Le journal se pose
    la ; la souris tenue ne fait plus rien (ni la carte du monde, ni la
    carte a decider) jusqu'au relacher ; ensuite tout reprend."""
    st = _state()
    play = _play(monkeypatch, st)
    play.side_panel = "journal"
    _frames(play)
    _settle(play)
    grip = _grip_point(play, "panel:journal")
    _mouse(monkeypatch, grip)
    play._on_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=grip, button=1))
    p = (grip[0] - 200, grip[1] + 100)
    _mouse(monkeypatch, p)
    play._on_event(pygame.event.Event(pygame.MOUSEMOTION, pos=p, rel=(-200, 100), buttons=(1, 0, 0)))
    _frames(play)
    where = play.renderer.windows["panel:journal"].box
    key = _event(play)
    _frames(play)
    assert play.win_drag == {"key": None}, play.win_drag
    cam = (play.globe_yaw, play.globe_pitch, play.zoom)
    orders = _quiet_orders(monkeypatch, play)
    for k in range(1, 6):
        q = (p[0] + 60 * k, p[1] - 30 * k)
        _mouse(monkeypatch, q)
        play._on_event(pygame.event.Event(pygame.MOUSEMOTION, pos=q, rel=(60, -30), buttons=(1, 0, 0)))
        _frames(play, 1)
    play._on_event(pygame.event.Event(pygame.MOUSEBUTTONUP, pos=q, button=1))
    _frames(play)
    assert play.win_drag is None
    # Sa place ne bouge pas ; il grandit vers le bas de la ligne de la carte
    # (le journal a la taille de ce qu'il montre, 2026-12-10).
    assert play.renderer.windows["panel:journal"].box[:3] == where[:3], "le journal reste où il était quand la carte s'est ouverte"
    assert (play.globe_yaw, play.globe_pitch, play.zoom) == cam, "la carte du monde n'a pas bouge"
    assert play.ui["event_open"] is not None, "la carte à décider attend sa réponse"
    assert not orders, orders
    assert play.renderer.windows[key].off == (0, 0)


def test_a_window_does_not_light_up_under_a_window_moved_over_it(monkeypatch):
    """Joue (2026-12-09, une partie neuve, le tutoriel, l'arbre ouvert) : la
    fiche du tutoriel glissee sur l'arbre, la souris sur elle au-dessus d'un
    savoir cache dessous : la bulle du savoir debordait autour d'elle. Ce qui
    est sous une fenetre posee dessus ne s'allume pas et ne dit rien
    (fenetres.pointer) ; la fiche ailleurs, la meme souris l'allume."""
    st = _state()
    play = _play(monkeypatch, st)
    play.side_panel = "savoirs"
    tutoriel.guide_open(play, next(i for i, s in enumerate(tutoriel.STEPS) if s.key == "savoirs"))
    _frames(play, 3)
    r = play.renderer
    key = next(k for k in r.windows if k.startswith("tuto:"))
    lay = r.side_hits["tech"]
    tid = next(t for t in lay["visible"] if t != play.tech_pick and t in lay["nodes"])
    x, y, w, h = lay["nodes"][tid]
    at = (int(x + w / 2), int(y + h / 2))
    tips = []
    real = render_tech._hover_tip
    monkeypatch.setattr(render_tech, "_hover_tip", lambda r_, s_, t, *a: tips.append(t) or real(r_, s_, t, *a))
    _mouse(monkeypatch, at)
    _frames(play, 2)
    assert tid in tips, "sans fenêtre dessus, la souris montre le savoir"
    bx, by, bw, bh = r.windows[key].box
    play.win_moves[key] = (int(at[0] - (bx + bw / 2)), int(at[1] - (by + bh / 2)))
    _frames(play, 3)
    assert fenetres._inside(r.windows[key].box, *at), (r.windows[key].box, at)
    tips.clear()
    _frames(play, 2)
    assert tid not in tips, "le savoir caché sous la fiche du tutoriel montre sa bulle"
    play.win_moves.pop(key)
    _frames(play, 3)
    tips.clear()
    _frames(play, 2)
    assert tid in tips, "la fiche rendue à sa place, le savoir se montre de nouveau"


def test_the_band_card_does_not_light_up_under_a_moved_window(monkeypatch):
    """Joue (2026-12-09, sa partie au village, tous les savoirs) : le journal
    glisse sur la fiche de la bande, la souris sur le journal au-dessus du
    bouton Scinder cache dessous : l'aide de Scinder s'ouvrait au-dessus de la
    fiche, a moitie sous le journal. Ce qui est dessine avant les fenetres lit
    la souris par fenetres.pointer : rien ne s'allume sous une fenetre."""
    st = _state()
    play = _play(monkeypatch, st)
    play.selected = _nomad(st)
    # Depliee : ses boutons ont leur nom (2026-12-20, render_fiche.py).
    play.card_open = True
    _frames(play, 3)
    r = play.renderer
    # Le journal ouvert d'abord (a sa place, il range la fiche a sa gauche :
    # 2026-12-10, septieme tour, des places fixes, jamais sous un panneau).
    key = _panel("journal")(play)
    _frames(play, 2)
    rect = r.band_hits["buttons"]["split"]
    at = (int(rect[0] + rect[2] / 2), int(rect[1] + rect[3] / 2))
    lit = []
    real = theme.button
    monkeypatch.setattr(theme, "button", lambda s, rc, label, *a, **k: (lit.append(label) if (a[2] if len(a) > 2 else k.get("hover")) else None) or real(s, rc, label, *a, **k))
    _mouse(monkeypatch, at)
    _frames(play, 2)
    assert "Scinder" in lit, "sans fenêtre dessus, Scinder s'allume sous la souris"
    bx, by, bw, bh = r.windows[key].box
    play.win_moves[key] = (int(at[0] - (bx + bw / 2)), int(at[1] - (by + 60)))
    _frames(play, 3)
    assert fenetres._inside(r.windows[key].box, *at), (r.windows[key].box, at)
    assert r.band_hits["buttons"]["split"] == rect, "la fiche de la bande n'a pas bougé"
    lit.clear()
    _frames(play, 2)
    assert "Scinder" not in lit, "le bouton Scinder caché sous le journal s'allume"


def test_the_news_never_go_under_the_band_card():
    """Joue (2026-12-09, sa partie de l'an 9, le temps a la vitesse 5) : le
    journal glisse au-dessus de la fiche de la bande, les nouvelles allaient
    sous le journal, donc sous la fiche, qui les cachait a moitie. Elles se
    posent a cote (a droite du panneau s'il y a la place)."""
    W_, H_ = 1536, 864
    card = (487, 540, 563, 310)
    start = (1125, 62, 335, 607)
    moved = (775, 115, 335, 555)
    under_start = toast_box(W_, H_, start, card)
    assert under_start[1] >= start[1] + start[3], "à sa place de départ, les nouvelles vont sous le panneau, comme avant"
    box = toast_box(W_, H_, moved, card)
    assert box[2] > 0 and box[3] > 0, box
    hits = box[0] < card[0] + card[2] and box[0] + box[2] > card[0] and box[1] < card[1] + card[3] and box[1] + box[3] > card[1]
    assert not hits, ("les nouvelles passent sous la fiche de la bande", box, card)
    assert box[0] >= moved[0] + moved[2] or box[0] + box[2] <= moved[0], ("ni sous le journal", box, moved)


def test_the_news_go_above_a_journal_moved_down():
    """2026-12-10, tour 7 (le testeur, sa partie de l'an 6, image 0201) : le
    journal descendu couvrait le coin des nouvelles ; « L'automne
    commence » se posait a sa gauche, au milieu de la carte. Elles vont
    au-dessus de lui, dans la bande de droite qu'il a laissee libre, sous le
    bandeau des situations, ni sous lui ni sous la fiche de la bande."""
    W_, H_ = 1536, 864
    card = (487, 540, 563, 310)
    start = (1125, 62, 335, 607)
    lo_x, hi_x, lo_y, hi_y = fenetres.bounds(start, fenetres.BAR_H, W_, H_)
    moved = (start[0], start[1] + hi_y, start[2], start[3])
    assert moved[1] + moved[3] == H_, "descendu au plus bas, il touche le bas de l'écran"
    box = toast_box(W_, H_, moved, card)
    assert box[2] > 0 and box[3] > 0, box
    assert box[1] >= HUD_HEIGHT + 104 and box[1] + box[3] <= moved[1], ("au-dessus du journal", box, moved)
    assert box[0] >= moved[0] and box[0] + box[2] <= moved[0] + moved[2], ("dans la bande de droite", box, moved)


def test_a_card_grabs_by_its_whole_title(monkeypatch):
    """2026-12-11, tour 7 (joue, sa partie de l'an 1) : une carte attrapee
    par le bas de son titre ne bougeait pas (la barre s'arretait a 40
    pixels, au milieu du titre) ; le titre d'une crise etait tout entier
    dessous. La barre d'une carte va jusque sous son titre : on l'attrape
    par n'importe quel point du titre, et la carte suit."""
    from src.kora import render_panels, render_situations
    tops = {"evenement": render_panels.EVENT_TITLE_Y, "situation": render_situations.WINDOW_TITLE_Y, "fonder": 16}
    for name, top in tops.items():
        st = _state()
        play = _play(monkeypatch, st)
        key = {"evenement": _event, "situation": _situation, "fonder": _found}[name](play)
        _settle(play)
        win = play.renderer.windows[key]
        bx, by, bw, bh = win.box
        low = by + top + theme.font("h1").get_height() - 4
        x = bx + bw // 3
        assert fenetres.grab_at(play.renderer, x, low) == key, f"{name} : le bas du titre s'attrape"
        _drag(monkeypatch, play, (x, low), (x - 120, low + 90))
        moved = play.renderer.windows[key].box
        assert (moved[0], moved[1]) != (bx, by), f"{name} : attrapée par son titre, la carte suit"
        if key.startswith("event:"):
            play.close_event()


def test_a_frozen_image_is_not_a_closed_window(monkeypatch):
    """Une image figee plus longue que STILL_GONE : la fiche dessinee avant et
    apres n'est pas « ouverte sous la souris », le clic d'apres compte ;
    partie de l'ecran pendant ce meme temps, en images ordinaires, elle l'est."""
    ticks = [5000]
    monkeypatch.setattr(pygame.time, "get_ticks", lambda: ticks[0])
    monkeypatch.setattr(fenetres, "_now", fenetres._window_clock)  # la sienne, meme sous machine_rapide
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: (50, 50))
    box = (0, 0, 200, 200)

    def image(ms, draw=True):
        ticks[0] += ms
        fenetres._tick()
        if draw:
            fenetres.drawn("essai", box)

    fenetres.release_still()
    image(16)
    fenetres._STILL.clear()
    image(int(fenetres.STILL_GONE * 1000) * 4)
    assert not fenetres.still("essai"), "une image figee"
    for _ in range(int(fenetres.STILL_GONE * 1000) // 16 + 4):
        image(16, draw=False)
    image(16)
    assert fenetres.still("essai"), "fermée, puis rouverte sous la souris"
    image(10000, draw=False)
    fenetres._STILL.clear()
    image(16)
    assert fenetres.still("essai"), "un autre écran, dix secondes"
    fenetres.release_still()
