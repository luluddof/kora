"""L'INTERFACE AUTOUR DE LA CARTE, VITE ET PAREILLE (2026-12-02).

Une image au repos coutait 12 ms d'interface (les memes 66 textes recomposes
lettre a lettre, les degrades des boutons retraces ligne a ligne), et la
premiere ouverture des Savoirs 134 ms (l'arbre replace a chaque ouverture).
Ce qui protege ces gains :
- la memoire des textes (theme.Police) : un texte deja ecrit n'est plus
  recompose ; sa surface est PARTAGEE, donc jamais modifiee (verifie sur
  tous les ecrans) ; la memoire est bornee ;
- la memoire des boutons : le meme bouton, garde ou refait, au pixel pres ;
- l'arbre des savoirs place une fois (au premier tour de la partie), pas a
  chaque ouverture ;
- la preparation pendant l'ecran titre se termine, par petits pas ;
- le trait de charbon des titres garde, au pixel pres ; la planete du titre
  arretee derriere la fenetre de creation du peuple (40 ms par image, 4).

Et ce qu'un testeur a vu le meme jour (corrige ici) :
- un « % » seul en debut de ligne (« +10 / % ») : les espaces insecables ;
- l'icone de « Lever le camp » hors du bouton ;
- une bande de carte entre la barre du haut et les grands ecrans ;
- la carte coupee au bord a l'ouverture des Savoirs ;
- la legende des ressources sous le journal.
"""

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame

from src.kora import app, layout, partie, partie_carte, render_menu, render_tech, theme, tree_graph
from src.kora.layout import HUD_HEIGHT, map_mode_layout
from src.kora.render import Renderer
from src.kora.sim import new_game
from src.kora.theme import C
from src.kora.types import Terrain
from src.kora.world import make_filled_world

W, H = 1280, 720
SCREENS = "tbpjawmgnd"


def _play():
    pygame.init()
    renderer = Renderer(pygame.display.set_mode((W, H)))
    st = new_game(make_filled_world(40, 24, Terrain.VALLEE, wrap_x=True))
    st.clock.paused = True
    boot = app._start_view(st, partie_carte.first_player_band(st), W, H)
    play = partie.Play(renderer, None, boot)
    play._frame(1 / 60)
    return st, play


def _key(play, k) -> None:
    play._on_event(pygame.event.Event(pygame.KEYDOWN, key=k, mod=0, unicode="", scancode=0))
    play._on_event(pygame.event.Event(pygame.KEYUP, key=k, mod=0, unicode="", scancode=0))


def _frames(play, n: int) -> None:
    for _ in range(n):
        play.now += 1 / 60
        play._frame(1 / 60)


def test_a_shared_text_surface_is_never_changed_on_any_screen(monkeypatch):
    """Chaque surface de texte gardee a encore, apres tous les ecrans, les
    pixels qu'elle avait a sa naissance : personne ne dessine dessus."""
    monkeypatch.setattr(theme, "TEXT_CHECK", True)
    _st, play = _play()
    _frames(play, 3)
    for name in SCREENS:
        _key(play, getattr(pygame, "K_" + name))
        _frames(play, 3)
        _key(play, pygame.K_ESCAPE)
        _frames(play, 2)
    assert theme._TEXT_SUMS, "la memoire des textes n'a rien vu"
    assert theme.changed_texts() == []


def test_the_same_text_is_written_once_and_looks_the_same():
    pygame.init()
    pygame.display.set_mode((10, 10))
    f = theme.font("petit")
    a = f.render("Chasse à l'épieu", True, (239, 228, 204))
    b = f.render("Chasse à l'épieu", True, (239, 228, 204))
    assert a is b
    assert f.render("Chasse à l'épieu", True, (200, 228, 204)) is not a
    fresh = pygame.font.Font.render(f, "Chasse à l'épieu", True, (239, 228, 204))
    assert pygame.image.tobytes(a, "RGBA") == pygame.image.tobytes(fresh, "RGBA")
    assert f.size("Chasse à l'épieu") == pygame.font.Font.size(f, "Chasse à l'épieu")


def test_the_text_memory_is_bounded(monkeypatch):
    pygame.init()
    pygame.display.set_mode((10, 10))
    monkeypatch.setattr(theme, "TEXT_PIXELS", 40_000)
    f = theme.font("petit")
    for i in range(400):
        f.render(f"ligne numéro {i}", True, (200, 200, 200))
    assert theme._text_area[0] <= 40_000
    assert len(theme._TEXTS) < 400


def test_an_idle_frame_writes_no_new_text():
    """Au repos, une image ne recompose plus ses textes (4,4 ms sur 12) :
    tout ce qu'elle ecrit est deja dans la memoire."""
    _st, play = _play()
    _frames(play, 5)
    before = set(theme._TEXTS)
    _frames(play, 3)
    new = [key[1] for key in theme._TEXTS if key not in before]
    assert len(new) <= 2, new


def test_a_kept_button_is_the_same_as_a_new_one():
    """Le fond d'un bouton garde, pose sur un fond opaque, transparent ou
    a demi : le meme qu'un bouton fait a neuf, dans tous ses etats."""
    pygame.init()
    pygame.display.set_mode((10, 10))
    states = [(rank, on, hover, active) for rank in ("principal", "second", "discret") for on in (True, False) for hover in (False, True) for active in (False, True)]
    for back in ((36, 27, 21, 255), (0, 0, 0, 0), (60, 40, 20, 128)):
        for rank, on, hover, active in states:
            shots = []
            for clear in (True, False):
                if clear:
                    theme._BUTTONS.clear()
                surf = pygame.Surface((200, 60), pygame.SRCALPHA)
                surf.fill(back)
                theme.button(surf, (10, 10, 150, 32), "Apprendre", rank, on, hover, icon_key="savoir", key_hint="T", active=active)
                shots.append(pygame.image.tobytes(surf, "RGBA"))
            assert shots[0] == shots[1], (back, rank, on, hover, active)


def test_a_button_keeps_its_content_inside():
    """« Lever le camp » et sa touche : l'icone s'efface, le texte se
    resserre ; rien ne sort du cadre, la touche reste."""
    pygame.init()
    pygame.display.set_mode((10, 10))
    for label, hint in (("Lever le camp", "C"), ("Un texte bien trop long pour ce bouton", "X"), ("Camper", "C")):
        surf = pygame.Surface((160, 50))
        surf.fill((255, 0, 255))
        rect = (30, 10, 95, 30)
        theme.button(surf, rect, label, "second", True, False, icon_key="feu", key_hint=hint, role="bouton_petit")
        for x in range(160):
            for y in range(50):
                inside = rect[0] <= x < rect[0] + rect[2] and rect[1] <= y < rect[1] + rect[3]
                if not inside:
                    assert surf.get_at((x, y))[:3] == (255, 0, 255), (label, x, y)
        # La touche est dessinee : la colonne de droite du bouton a de l'encre.
        right = [surf.get_at((x, y))[:3] for x in range(rect[0] + rect[2] - 16, rect[0] + rect[2] - 2) for y in range(rect[1] + 8, rect[1] + 22)]
        assert len(set(right)) > 3, label


def test_a_unit_never_starts_a_line_alone():
    """« +10 % », « -1 %) », « influence : » : jamais coupes a l'espace
    insecable, a aucune largeur."""
    pygame.init()
    pygame.display.set_mode((10, 10))
    f = theme.font("petit")
    texts = (
        "Défense sur vos terres (votre influence) : +10 %",
        "Marche : 9 (ordinaire pour ce terrain, -1 %)",
        "Réserves : 14 semaines de stock par personne (au départ 10)",
        "Vue : 11 lieues autour de vos bandes",
    )
    for text in texts:
        for width in range(40, f.size(text)[0] + 10, 3):
            for wrap in (theme.wrap, render_tech._wrap):
                lines = wrap(f, text, width)
                assert " ".join(lines) == text
                for line in lines[1:]:
                    assert not line.startswith(("%", ":", ")", "semaines", "lieues")), (text, width, lines)
    assert theme.glue("a +10 % b".split(" ")) == ["a", "+10 %", "b"]


def test_the_title_screen_prepares_in_small_steps():
    """La preparation (polices, grains, grands fonds) se fait pendant
    l'ecran titre, par pas de quelques millisecondes, et se termine."""
    pygame.init()
    pygame.display.set_mode((W, H))
    theme.reset()
    steps = 0
    while not theme.prepare_step((W, H), budget=0.003):
        steps += 1
        assert steps < 2000
    assert theme.prepare_step((W, H)) is True


def test_opening_the_savoirs_does_not_place_the_tree_again(monkeypatch):
    st, play = _play()
    calls = []
    real = tree_graph.build

    def counted(*args, **kw):
        calls.append(1)
        return real(*args, **kw)

    monkeypatch.setattr(tree_graph, "build", counted)
    for _ in range(2):
        _key(play, pygame.K_t)
        _frames(play, 2)
        _key(play, pygame.K_ESCAPE)
        _frames(play, 1)
    assert calls == []


def test_big_screens_hide_the_map_between_the_bar_and_the_window():
    """Pas de bande de carte entre la barre du haut et la fenetre (le
    testeur : une bande verte sous la barre, au-dessus des Savoirs). (Un
    peuple connu : sans aucun, Peuples est une petite fenetre contre les
    onglets, sans fond sur l'ecran ; 2026-12-10, septieme tour.)"""
    from src.kora import diplo
    _st, play = _play()
    diplo.make_contact(_st, _st.viewer, next(t for t in _st.tribes if t != _st.viewer), quiet=True)
    for name in "tp":
        _key(play, getattr(pygame, "K_" + name))
        _frames(play, 2)
        screen = play.renderer.screen if hasattr(play, "renderer") else None
        screen = screen or pygame.display.get_surface()
        for x in (40, W // 2, W - layout.TAB_W - 12):
            assert screen.get_at((x, HUD_HEIGHT + 2))[:3] == C.nuit, (name, x)
        _key(play, pygame.K_ESCAPE)
        _frames(play, 1)


def test_the_savoirs_open_on_whole_cards():
    """A l'ouverture, la vue glisse pour couper le moins de cartes au bord
    (jamais plus qu'avant), et le savoir vise reste entier."""
    world = layout.tech_world()
    view = layout.tech_panel_frame(1536, 864, layout.TAB_W + 4)["view"]

    def cuts(cam) -> int:
        x, y, z = cam
        vw, vh = view[2] / z, view[3] / z
        rows = [n for n in world["nodes"].values() if n[1] >= y and n[1] + n[3] <= y + vh]
        return sum(1 for nx, _y, nw, _h in rows if nx < x + vw and nx + nw > x and (nx < x or nx + nw > x + vw))

    better = 0
    for tid in sorted(world["nodes"])[:60]:
        cam = layout.cam_on(view, world, tid, 1.0)
        framed = render_tech.framed(cam, view, world, tid)
        assert cuts(framed) <= cuts(cam)
        nx, _ny, nw, _nh = world["nodes"][tid]
        assert framed[0] <= nx and nx + nw <= framed[0] + view[2] / framed[2]
        assert framed[2] >= 0.9 * cam[2] - 1e-9
        better += cuts(framed) < cuts(cam)
    assert better > 0


def test_the_map_legend_steps_aside_for_an_open_panel():
    journal = (1536 - 66 - 340 - 8, HUD_HEIGHT + 14, 340, 560)
    x, _y, w = map_mode_layout(1536, 864, panel=journal)["legend"]
    assert x + w <= journal[0] - 12
    assert map_mode_layout(1536, 864)["legend"] == map_mode_layout(1536, 864, panel=(0, 0, 0, 0))["legend"]


def test_a_kept_stroke_is_the_same_as_one_laid_column_by_column():
    """Le trait garde (sur l'ecran, opaque) et le trait pose colonne par
    colonne (sur une surface transparente) : les memes pixels."""
    pygame.init()
    pygame.display.set_mode((10, 10))
    for w, thick, color in ((340, 3, C.ocre), (1, 3, C.os), (57, 1, (200, 30, 10)), (140, 5, C.ocre)):
        for x, y in ((10, 12), (-6, 1), (300, 28)):
            flat = pygame.Surface((420, 30))
            deep = pygame.Surface((420, 30), pygame.SRCALPHA)
            for surf in (flat, deep):
                for yy in range(30):
                    surf.fill((40 + yy * 3, 30 + yy, 20), (0, yy, 420, 1))
                theme.stroke(surf, x, y, w, color, thick)
            assert pygame.image.tobytes(flat, "RGB") == pygame.image.tobytes(deep, "RGB"), (w, thick, x, y)


def test_the_title_planet_waits_behind_the_people_window():
    """Derriere la fenetre de creation du peuple, la planete ne tourne pas
    (elle coutait 31 ms par image, pour rien : on ne la voit pas)."""
    render_menu._SPIN.update(last=None, paused=0.0, covered=None)
    turning = [render_menu._title_yaw(t / 60) for t in range(1, 4)]
    assert turning[0] < turning[1] < turning[2]
    shown = []
    for t in range(4, 10):
        shown.append(render_menu._title_yaw(t / 60))
        render_menu.cover_title(t / 60)
    assert len(set(round(v, 9) for v in shown[1:])) == 1
    after = [render_menu._title_yaw(t / 60) for t in range(11, 13)]
    assert after[0] < after[1], "la fenêtre fermée, la planète repart"
    assert abs(after[0] - shown[-1]) < 0.01, "sans sauter"
