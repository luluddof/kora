"""LA NAPPE D'INFLUENCE (nappe, nappe_gl, influence_dite, 2026-12-22 ; sa
demande : « une influence qui coule, sans semblants de cases ») : la carte
graphique et la regle lisent la meme part, le bord n'a pas de marche, la carte
glisse d'un mois a l'autre et attend en pause, la memoire garde ce qu'on a vu,
deux voisins ne se confondent pas, et l'ecran le dit en mots simples."""

import math
import os
import random

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from types import SimpleNamespace

import numpy as np
import pygame
import pytest

from src.kora import glisse, influence, influence_dite, look, nappe, nappe_gl, points, render, sim
from src.kora.clock import Clock
from src.kora.gamestate import GameState
from src.kora.globe_draw import Planet
from src.kora.influence import ZONE_MIN
from src.kora.types import Terrain, Tribe
from src.kora.vision import recompute_vision, vision_of
from src.kora.world import make_filled_world, offset_to_axial

# Deux fois plus large que haute, comme une planete ; l'equateur est a la rangee 30.
W, H = 120, 61


def _tribes(*colors):
    return {i: Tribe(i, f"Peuple {i}", 20, i == 1, color=c) for i, c in enumerate(colors, 1)}


def _bosse(col, row, wide, top=0.95):
    """La part d'un village et de son pays : haute au milieu, puis rien."""
    out = {}
    for r in range(H):
        for c in range(W):
            x = c + (0.25 if r & 1 else -0.25)
            v = top * max(0.0, 1.0 - (math.hypot(x - col, r - row) / wide) ** 2)
            if v > 0.001:
                out[(c, r)] = v
    return out


def _carte(**who):
    """{releve: {peuple: part}} ; la somme ne passe pas 1."""
    cells = {}
    for name, bump in who.items():
        for k, v in bump.items():
            cells.setdefault(k, {})[int(name[1:])] = v
    for cell in cells.values():
        total = sum(cell.values())
        if total > 1.0:
            for t in cell:
                cell[t] /= total
    return cells


def _state(cells, *colors):
    world = make_filled_world(W, H, Terrain.PLAINE)
    st = GameState(world=world, clock=Clock(), tribes=_tribes(*(colors or ((220, 50, 50), (60, 90, 220)))), bands={})
    world.fill_season(st.clock.season())
    world._influence, world._influence_gen = cells, 1
    planet = Planet(world)
    planet.fog[:] = 2
    planet.zones_on = True
    planet.sync_fog = lambda state: planet.fog_gen
    return st, planet


def _mois(st, cells):
    st.world._influence = cells
    st.world._influence_gen += 1


def _montre(n) -> dict:
    """Ce que la nappe montre a cet instant, comme une carte du monde."""
    out = {}
    for key, v in zip(n.at.tolist(), (n.a + (n.b - n.a) * n.done).tolist()):
        cell, who = divmod(key, nappe._SPAN)
        out.setdefault((cell % n.width, cell // n.width), {})[who] = v
    return out


def _rayon(cells, col, row, who, turn, far=12.0) -> float:
    """A combien de largeurs du milieu le bord passe-t-il dans cette direction."""
    a, b = 0.0, far
    for _ in range(26):
        m = (a + b) / 2
        inside = nappe.part_au_point(cells, col + m * math.cos(turn), row + m * math.sin(turn), who, W, height=H) >= ZONE_MIN
        a, b = (m, b) if inside else (a, m)
    return a


# --- la meme valeur ----------------------------------------------------------

@pytest.fixture(scope="module")
def ctx():
    try:
        import moderngl

        return moderngl.create_standalone_context(require=330)
    except Exception as exc:
        pytest.skip(f"pas de carte graphique utilisable ({exc})")


def test_la_carte_graphique_et_la_regle_lisent_la_meme_part(ctx):
    """De 24 a 69 degres de latitude (la, un releve porte sur plus de paves)."""
    import moderngl

    a, b = _carte(p1=_bosse(20, 14, 7), p2=_bosse(27, 15, 6)), _carte(p1=_bosse(20, 14, 5), p2=_bosse(26, 15, 8))
    st, planet = _state(a)
    planet.nappe.sync(st, planet)
    _mois(st, b)
    planet.nappe.sync(st, planet)
    planet.nappe.done = 0.4
    rng = random.Random(7)
    spots = [(rng.uniform(14, 34), rng.uniform(7, 22)) for _ in range(200)]
    prog = ctx.program(
        vertex_shader="#version 330\nin float n; in vec2 at_; flat out vec2 at; void main() { at = at_; gl_Position = vec4((n + 0.5) / 100.0 - 1.0, 0.0, 0.0, 1.0); }",
        fragment_shader="#version 330\nuniform int W, H; uniform usampler2D fogt; flat in vec2 at; out vec4 o;\n"
        "int wrapc(float c) { int i = int(c); return i - W * int(floor(float(i) / float(W))); }\n" + nappe_gl.CAMPS
        + "void main() { camps(at, false); o = vec4(0.0); for (int i = 0; i < c_n; i++) { if (c_who[i] == 1) o.r = c_f[i].x; if (c_who[i] == 2) o.g = c_f[i].x; } }",
    )
    gl = nappe_gl.NappeGL(ctx, moderngl)
    values = gl.bind(planet.nappe)
    nappe_gl.put(prog, W=W, H=H, **{k: v for k, v in nappe_gl.UNITS.items() if k in prog}, **values)
    fbo = ctx.framebuffer([ctx.texture((200, 1), 4, dtype="f4")])
    fbo.use()
    data = np.array([(i, x, y) for i, (x, y) in enumerate(spots)], np.float32)
    ctx.vertex_array(prog, [(ctx.buffer(data.tobytes()), "1f 2f", "n", "at_")]).render(moderngl.POINTS)
    got = np.frombuffer(fbo.read(components=4, dtype="f4"), np.float32).reshape(200, 4)
    shown = _montre(planet.nappe)
    st.world._influence = shown
    rule = getattr(influence, "part_au_point", None)
    for (x, y), drawn in zip(spots, got):
        for who in (1, 2):
            want = nappe.part_au_point(shown, x, y, who, W, height=H)
            assert abs(want - drawn[who - 1]) < 0.01, (x, y, who)
            if rule is not None:
                assert abs(rule(st.world, points.from_colrow(x, y), who) - drawn[who - 1]) < 0.01


# --- le bord -----------------------------------------------------------------

def test_le_bord_n_a_pas_de_marche():
    """Le tour d'un pays rond, degre par degre : sa distance au milieu ne fait
    jamais un ressaut (le bord des cases en faisait d'une demi-case)."""
    cells = _carte(p1=_bosse(24, 30, 7))
    r = np.array([_rayon(cells, 24, 30, 1, math.radians(d)) for d in range(360)])
    assert r.min() > 4.0
    # Ni marche d'un degre a l'autre, ni pli, ni petites vagues.
    assert np.abs(np.diff(r, append=r[:1])).max() < 0.03
    assert np.abs(np.roll(r, 1) - 2 * r + np.roll(r, -1)).max() < 0.01
    assert r.max() - r.min() < 0.35


def _calcule(ctx, prog, spots) -> np.ndarray:
    """Ce que le programme graphique dit de chaque point (x, y) : quatre nombres."""
    import moderngl

    fbo = ctx.framebuffer([ctx.texture((len(spots), 1), 4, dtype="f4")])
    fbo.use()
    data = np.array([(i, x, y) for i, (x, y) in enumerate(spots)], np.float32)
    ctx.vertex_array(prog, [(ctx.buffer(data.tobytes()), "1f 2f", "n", "at_")]).render(moderngl.POINTS)
    return np.frombuffer(fbo.read(components=4, dtype="f4"), np.float32).reshape(len(spots), 4)


_POINT = "#version 330\nin float n; in vec2 at_; flat out vec2 at; void main() { at = at_; gl_Position = vec4((n + 0.5) / N * 2.0 - 1.0, 0.0, 0.0, 1.0); }"


def _pays(ctx, slope, spots):
    """Ou le relief pousse le bord : une bosse toutes les huit colonnes, cette pente au plus."""
    prog = ctx.program(
        vertex_shader=_POINT.replace("N *", f"{len(spots)}.0 *"),
        fragment_shader="#version 330\nuniform int W, H; uniform sampler2D ground; flat in vec2 at; out vec4 o;\n"
        "vec2 uv_of(vec2 q) { return vec2((q.x + 0.5) / float(W), (q.y + 0.5) / float(H)); }\n" + nappe_gl.LAND
        + "void main() { lay(at, 0.0, 1.0); o = vec4(n_down, gap_(at.x, 0.0, max(at.y, 0.001)), 1.0); }",
    )
    w, h = 128, 64
    x = (np.arange(4 * w) + 0.5) / 4.0
    ground = np.repeat((slope * 8 / (2 * math.pi) * np.sin(2 * math.pi * x / 8)).astype(np.float32)[None], 4 * h, axis=0)
    tex = ctx.texture((4 * w, 4 * h), 1, ground.tobytes(), dtype="f4")
    tex.build_mipmaps()
    tex.use(0)
    nothing = ctx.texture((max(256, len(spots)), 1), 4, np.zeros((max(256, len(spots)), 4), np.float32).tobytes(), dtype="f4")
    nothing.use(1)
    for k, v in {"W": w, "H": h, "ground": 0, "bars": 1}.items():
        if k in prog:
            prog[k] = v
    return _calcule(ctx, prog, spots)


def test_un_sol_presque_plat_ne_taille_pas_le_bord(ctx):
    """Les bosses d'une savane (0,05) poussaient le bord autant qu'une montagne,
    dans un sens puis dans l'autre : des facettes et des angles, partout."""
    spots = [(20 + k / 4, 30.0) for k in range(64)]
    flat, hill = (np.abs(_pays(ctx, s, spots)[:, 0]).max() for s in (0.05, 0.5))
    assert flat < 0.6 * hill, "la pente compte pour ce qu'elle est"
    assert 0.4 < hill <= 1.0, "une montagne tire toujours le bord à elle, jamais plus de NEAR"


def test_le_trait_ne_s_ouvre_pas_au_col(ctx):
    """Deux clans du meme peuple qui se touchent : entre eux la pente est nulle,
    et le trait s'ouvrait. La distance au bord y tient compte de la courbure."""
    k = 0.2
    spots = [(0.5 * k * d * d, k) for d in (0.1, 0.5, 1.0, 2.0)]   # la part a la distance d du bord, sans pente
    assert _pays(ctx, 0.0, spots)[:, 2] == pytest.approx([0.1, 0.5, 1.0, 2.0], rel=0.01)
    assert "gap_(fa.x - M" in nappe_gl.PAINT


def test_la_pente_ne_manque_nulle_part():
    """Le detail du pays ne deplace pas le bord de plus de NEAR."""
    assert nappe_gl.NEAR <= 0.45


# --- le mouvement ------------------------------------------------------------

def test_la_carte_glisse_d_un_mois_a_l_autre_et_attend_en_pause():
    a, b = _carte(p1=_bosse(24, 15, 7)), _carte(p1=_bosse(24, 15, 8))
    st, planet = _state(a)
    n = planet.nappe
    n.sync(st, planet)
    assert n.done == 1.0   # une partie qui s'ouvre : la carte du moment, sans glisser
    now = 10.0
    n.advance(st, now)
    st.clock.paused = False
    _mois(st, b)
    n.sync(st, planet)
    for speed in (1, 3, 5):
        st.clock.speed = speed
        week = glisse.week_seconds(st)
        n.done = 0.0
        seen = [_rayon(_montre(n), 24, 15, 1, 0.3)]
        for _week in range(4):
            for _ in range(60):
                now += week / 60
                n.advance(st, now)
            seen.append(_rayon(_montre(n), 24, 15, 1, 0.3))
        steps = np.diff(seen)
        # Un peu a chaque semaine, du meme pas, jusqu'au bout du mois.
        assert n.done > 0.999 and steps.min() > 0.05 and steps.max() < 2.0 * steps.min(), (speed, seen)
    n.done = 0.5
    st.clock.paused = True
    for _ in range(50):
        now += 0.05
        n.advance(st, now)
    assert n.done == 0.5


def test_une_seconde_carte_repart_de_ce_qui_est_montre():
    st, planet = _state(_carte(p1=_bosse(24, 15, 7)))
    n = planet.nappe
    n.sync(st, planet)
    _mois(st, _carte(p1=_bosse(24, 15, 8)))
    n.sync(st, planet)
    n.done = 0.6
    before = _rayon(_montre(n), 24, 15, 1, 1.0)
    _mois(st, _carte(p1=_bosse(24, 15, 6)))
    n.sync(st, planet)
    assert abs(_rayon(_montre(n), 24, 15, 1, 1.0) - before) < 0.02


def test_un_peuple_disparu_se_retire():
    st, planet = _state(_carte(p1=_bosse(18, 15, 6), p2=_bosse(29, 15, 6)))
    n = planet.nappe
    n.sync(st, planet)
    tint = n.tint[2]
    del st.tribes[2]
    _mois(st, _carte(p1=_bosse(18, 15, 6)))
    n.sync(st, planet)
    r = []
    for done in (0.0, 0.25, 0.5, 0.75, 1.0):
        n.done = done
        r.append(_rayon(_montre(n), 29, 15, 2, 0.0))
    assert r[0] > 3.0 and all(x > y for x, y in zip(r[:-1], r[1:])) and r[-1] == pytest.approx(0.0, abs=1e-3)
    assert n.tint[2] == tint   # il garde sa couleur en s'en allant


def test_les_textures_ne_partent_que_si_la_carte_change():
    st, planet = _state(_carte(p1=_bosse(24, 15, 7)))
    n = planet.nappe
    n.sync(st, planet)
    gen = n.gen
    for _ in range(3):
        n.sync(st, planet)
    assert n.gen == gen


def test_deux_voisins_n_ont_jamais_le_meme_canal():
    cells = _carte(**{f"p{i}": _bosse(8 + 6 * (i % 6), 22 + 8 * (i // 6), 6) for i in range(1, 18)})
    st, planet = _state(cells, *[(20 * i % 255, 90, 200 - 9 * i) for i in range(1, 18)])
    n = planet.nappe
    n.sync(st, planet)
    assert len(n.channel) == 17
    assert all(n.channel[a] != n.channel[b] for a, b in n.neighbors)


# --- ce qu'on sait, les couleurs, les mots -----------------------------------

def test_la_memoire_garde_la_frontiere_vue():
    st, planet = _state(_carte(p1=_bosse(12, 15, 6), p2=_bosse(30, 15, 6)))
    recompute_vision(st)
    vis = vision_of(st, 1)
    old = _bosse(30, 15, 5)
    vis.zones = {k: [2, v] for k, v in old.items()}
    planet.fog[:] = 0
    planet.fog[:, :21] = 2          # chez nous : sous les yeux
    planet.fog[8:24, 24:33] = 1     # chez eux : vu autrefois, en partie
    n = planet.nappe
    n.sync(st, planet)
    shown = _montre(n)
    theirs = {k: c[2] for k, c in shown.items() if 2 in c}
    assert theirs and all(24 <= c < 33 and 8 <= r < 24 for c, r in theirs)
    assert all(v == pytest.approx(old[k], abs=1e-5) for k, v in theirs.items())
    # Ce qui change loin des yeux ne se voit pas ; un peuple jamais vu non plus.
    _mois(st, _carte(p1=_bosse(12, 15, 6), p2=_bosse(30, 15, 9)))
    n.sync(st, planet)
    n.done = 1.0
    assert {k: c[2] for k, c in _montre(n).items() if 2 in c} == pytest.approx(theirs)


def test_deux_voisins_ne_se_confondent_pas_et_le_joueur_garde_sa_couleur():
    violets = ((120, 60, 160), (125, 66, 165), (50, 25, 68), (130, 62, 158))   # (le troisieme : le meme, sombre)
    st, planet = _state(_carte(p1=_bosse(16, 12, 6), p2=_bosse(24, 12, 6), p3=_bosse(20, 19, 6), p4=_bosse(28, 19, 6)), *violets)
    planet.nappe.sync(st, planet)
    colors = {t: look.country_color(st, t) for t in st.tribes}
    assert colors[1] == violets[0]
    assert planet.nappe.neighbors
    for a, b in planet.nappe.neighbors:
        assert math.dist(look._painted(colors[a]), look._painted(colors[b])) > 0.9 * look.APART, (a, b, colors)


def test_personne_ne_porte_la_couleur_du_joueur_meme_de_loin():
    st, planet = _state(_carte(p1=_bosse(10, 10, 5), p2=_bosse(38, 22, 5)), (72, 201, 195), (70, 190, 180))
    planet.nappe.sync(st, planet)
    assert not planet.nappe.neighbors
    mine, far = look.country_color(st, 1), look.country_color(st, 2)
    assert mine == (72, 201, 195) and math.dist(look._painted(mine), look._painted(far)) > 0.9 * look.APART


def test_la_part_de_chacun_se_dit_en_mots_simples(monkeypatch):
    st, _planet = _state(_carte(p1=_bosse(18, 15, 7), p2=_bosse(26, 15, 7)))
    monkeypatch.setattr(influence_dite, "is_visible", lambda *a: True)
    known = {2}
    monkeypatch.setattr(influence_dite.diplo, "contacts_of", lambda *a: known)
    line, stripes = influence_dite.ici(st, offset_to_axial(20, 15))
    assert line.startswith("Sur 100 personnes, ") and "vous suivent" in line and " les Peuple 2" in line
    assert stripes == "Rayures : terre partagée"
    known.clear()
    assert "Peuple 2" not in influence_dite.ici(st, offset_to_axial(20, 15))[0]
    assert "un peuple inconnu" in influence_dite.ici(st, offset_to_axial(20, 15))[0]
    assert influence_dite.ici(st, offset_to_axial(40, 3)) == []


def test_la_ligne_du_pays_dit_sa_taille_sa_fleche_et_sa_cause(monkeypatch):
    st, _planet = _state(_carte(p1=_bosse(18, 15, 7)))
    said = {"surface": 63.4, "avant": 58.2, "sait": True, "mouvements": []}
    monkeypatch.setattr(influence_dite.terres, "bilan", lambda state, tid, *_a: said)
    monkeypatch.setattr(influence_dite, "raisons", lambda *_a: [(4.0, "Nera s'installe", "neuf")])
    assert influence_dite.pays(st, 1) == {"taille": "63 lieues carrées", "sens": 1, "suite": "5 de plus en 3 mois (Nera s'installe)"}
    said.update(avant=70.0)
    assert influence_dite.pays(st, 1) == {"taille": "63 lieues carrées", "sens": -1, "suite": "7 de moins en 3 mois"}   # rien ne l'explique
    said.update(avant=63.1)
    assert influence_dite.pays(st, 1)["suite"] == "stable depuis 3 mois"
    # Un autre peuple : a peu pres, et sans dire pourquoi.
    said.update(avant=55.0)
    assert influence_dite.pays(st, 2) == {"taille": "environ 60 lieues carrées", "sens": 1, "suite": "s'étend depuis 3 mois"}
    # Moins de quatre mois de comptes : rien, plutot qu'une fleche au hasard.
    said.update(sait=False)
    assert influence_dite.pays(st, 1) == {"taille": "63 lieues carrées", "sens": None, "suite": ""}


def test_une_carte_remise_a_la_pause_prend_un_numero_neuf():
    st, planet = _state(_carte(p1=_bosse(18, 15, 5)))
    planet.nappe.sync(st, planet)
    small, copy_ = planet.nappe.goal, sim.snapshot(st)
    _mois(st, _carte(p1=_bosse(18, 15, 8)))
    planet.nappe.sync(st, planet)
    gen = st.world._influence_gen
    assert len(planet.nappe.goal[0]) > len(small[0])
    sim._restore(st, copy_)
    planet.nappe.sync(st, planet)
    assert st.world._influence_gen != gen   # (ce qui se garde par lui se refait)
    assert np.array_equal(planet.nappe.goal[0], small[0]) and np.array_equal(planet.nappe.goal[1], small[1])
    gen = st.world._influence_gen
    sim._restore(st, sim.snapshot(st))   # la meme carte : rien a refaire
    assert st.world._influence_gen == gen


def test_la_bulle_ne_coupe_pas_la_part_du_voisin(monkeypatch):
    pygame.init()
    said = []
    monkeypatch.setattr(render.theme, "text", lambda surf, text, role, color, at, most=None: said.append((text, most is None or render.theme.font(role).size(text)[0] <= most)) or 0)
    who = SimpleNamespace(screen=pygame.Surface((800, 300)))
    for zone in ("Sur 100 personnes, 50 suivent les Kamuba, 32 vous, 18 ne suivent personne", "À votre dernière visite, sur 100 personnes, 46 suivaient les Kamuba, 28 les Mundi, 26 ne suivaient personne"):
        said.clear()
        info = {"terrain_fr": "Savane", "visible": True, "food": 3.7, "zone": [zone]}
        w, h = render.Renderer._short_card(who, info, (10, 10))
        assert w <= render.INSPECT_MAX_W and h < 110
        assert all(whole for _text, whole in said), said
        assert zone in " ".join(text for text, _whole in said)


def test_on_sait_toujours_ou_sont_les_siens():
    """Hors de vue, la part des siens est celle d'aujourd'hui : un campement
    quitte depuis des annees ne laisse pas un vieux rond sur la carte."""
    st, planet = _state(_carte(p1=_bosse(12, 15, 6)))
    recompute_vision(st)
    vis = vision_of(st, 1)
    vis.zones = {k: [1, v] for k, v in _bosse(38, 15, 4).items()}   # on y campait autrefois
    planet.fog[:] = 1
    planet.nappe.sync(st, planet)
    shown = {k: c[1] for k, c in _montre(planet.nappe).items() if 1 in c}
    assert shown == pytest.approx({k: v for k, v in _bosse(12, 15, 6).items() if v > nappe.NOTHING}, abs=1e-5)
    vis.visible = set()
    assert influence_dite.ici(st, offset_to_axial(38, 15)) == []
    (line,) = influence_dite.ici(st, offset_to_axial(12, 15))
    assert line == "Sur 100 personnes, 91 vous suivent, 9 ne suivent personne"


def test_un_tributaire_garde_une_vraie_couleur_loin_de_celle_du_sol():
    """Un bleu et un orange melanges faisaient un gris, perdu dans l'herbe
    (2026-12-25) : la nuance d'un tributaire reste une couleur, celle du pays."""
    lord = (143, 165, 232)
    for own in ((230, 150, 60), (90, 160, 70), (125, 107, 164), (160, 160, 160)):
        shade = look._kin(lord, own, look.VASSAL_TURN, look.VASSAL_LIFT)
        _light, a, b = look._oklab(shade)
        assert math.hypot(a, b) > 0.05, (own, shade)
        assert look._lost(shade) <= 0.02, (own, shade)


def test_un_pays_dont_on_ne_connait_pas_le_village_a_un_milieu_ou_ecrire_son_nom():
    """2026-12-25, le testeur : « les Rail, mes plus proches voisins, n'ont pas
    de nom sur la carte » (on ne nommait qu'au-dessus d'un village connu)."""
    st, planet = _state(_carte(p1=_bosse(12, 15, 6), p2=_bosse(30, 15, 6), p3={(20, 3): 0.1}))
    assert planet.nappe.coeurs() == {}
    planet.nappe.sync(st, planet)
    heart = planet.nappe.coeurs()
    assert set(heart) == {1, 2}, "à peine suivi : pas un pays à nommer"
    assert heart[2] == pytest.approx((30, 15), abs=1.0)
    assert planet.nappe.coeurs() is heart, "garde tant que la carte est la même"


def test_un_voisin_neuf_au_loin_ne_change_pas_les_couleurs_deja_montrees():
    """2026-12-25 : une paire de voisins de plus, et les Rail passaient du
    violet a l'orange. Seul celui qui se confond avec le nouveau bouge."""
    colors = {1: (202, 182, 90), 2: (122, 65, 55), 3: (98, 111, 189), 4: (197, 100, 71), 5: (124, 85, 114)}
    few, more = {(2, 4), (4, 5)}, {(2, 4), (4, 5), (3, 4)}
    kept: dict = {}
    first, after = look._apart(colors, few, 1, kept), look._apart(colors, more, 1, kept)
    assert after[5] == first[5] and after[2] == first[2], "5 n'a pas de voisin neuf"
    assert look._apart(colors, more, 1)[5] != look._apart(colors, few, 1)[5], "sans memoire, il changeait"


def test_des_pays_vus_ensemble_ne_se_ressemblent_pas_meme_sans_se_toucher():
    """2026-12-25 : cinq villages nes d'un meme peuple, autour du joueur, sans
    se toucher : cinq violets, et de memoire cinq fois le meme gris."""
    import itertools

    colors = {0: (60, 190, 190), 1: (128, 212, 212), 2: (42, 133, 133), 3: (33, 104, 104), 4: (99, 203, 203), 5: (24, 76, 76)}
    touch = {(0, 5), (2, 3)}
    sight = set(itertools.combinations(range(6), 2)) - touch

    def worst(out) -> float:
        shown = [look._painted(c) for c in out.values()]
        return min(math.dist(a, b) for a, b in itertools.combinations(shown, 2))

    assert worst(look._apart(colors, touch, 0, {})) < 0.09, "sans se voir : cousins"
    out = look._apart(colors, touch, 0, {}, sight)
    assert worst(out) >= 0.9 * look.SIGHTED and out[0] == colors[0], out
    assert max(look._lost(c) for t, c in out.items() if t) < 0.03, ("aucun ne se perd dans l'herbe", out)


def test_un_peuple_garde_sa_couleur_quand_ses_voisins_changent():
    """2026-12-25, le troisieme joueur neuf : les Rail passaient du rouge au
    bleu en pleine partie (un voisin d'un voisin avait change de suzerain) ;
    il les a crus conquis. Deux couleurs deja montrees ne bougent que si les
    deux pays se confondent vraiment."""
    rng = random.Random(7)
    moved = 0
    for _case in range(200):
        colors = {t: tuple(rng.randrange(20, 236) for _ in range(3)) for t in range(1, 9)}
        few = {(1, 2), (3, 4), (5, 6)}
        sight = {(a, b) for a in range(1, 9) for b in range(a + 1, 9)} - few
        kept: dict = {}
        first = look._apart(colors, few, 1, kept, sight)
        # Le pays 2 prend la couleur d'un suzerain ; tous se voient deja.
        colors[2] = tuple(rng.randrange(20, 236) for _ in range(3))
        after = look._apart(colors, few | {(2, 3), (4, 5)}, 1, kept, sight)
        for t in range(3, 9):
            if after[t] != first[t]:
                moved += 1
                close = min(math.dist(look._painted(first[t]), look._painted(after[n])) for n in after if n != t)
                assert close < look.HOLD, (t, first[t], after)
    assert moved <= 60, ("sur 1 200 pays", moved)


def test_un_tributaire_ne_prend_pas_la_couleur_d_un_voisin():
    """La nuance d'un tributaire s'ecarte des autres pays vus avec lui."""
    base, own = (235, 150, 120), (31, 100, 134)
    plain = look._kin(base, own, look.VASSAL_TURN, look.VASSAL_LIFT)
    beside = look._kin(base, own, look.VASSAL_TURN, look.VASSAL_LIFT, [look._painted(plain)])
    assert math.dist(look._painted(plain), look._painted(beside)) >= 0.8 * look.SIGHTED


def test_un_pays_se_mesure_autour_de_son_nom():
    """Son nom reste dans son pays (2026-12-25 : « RAIL » s'ecrivait sur le
    pays du joueur) : la nappe dit jusqu'ou il va, dans les quatre directions."""
    st, planet = _state(_carte(p1=_bosse(12, 15, 6), p2=_bosse(30, 15, 6)))
    assert planet.nappe.etendue(1, 12, 15) is None, "pas encore lue"
    planet.nappe.sync(st, planet)
    top, low, left, right = planet.nappe.etendue(1, 12, 15)
    assert 9 <= top <= 11 and 19 <= low <= 21 and 6 <= left <= 8 and 16 <= right <= 18
    assert planet.nappe.etendue(2, 12, 15) is None and planet.nappe.etendue(1, 50, 40) is None


def _place(r, box, others=(), w=60, h=14, haut=None, dist=1.2):
    from src.kora import render_gens

    at = render_gens.place_dans_le_pays(r, 1, box[0] + box[2] / 2, box[1] if haut is None else haut, w, h, box, list(others), dist)
    return at and (at[0], at[1], w, h)


def test_le_nom_s_ecrit_dans_le_pays_sinon_tout_pres_jamais_chez_un_autre():
    box = (100, 100, 120, 90)
    village = (140, 130, 44, 34)
    r = SimpleNamespace(label_board=[village])
    x, y, w, h = _place(r, box, haut=60)
    assert 100 <= x and x + w <= 220 and 100 <= y and y + h <= 130, "au-dessus de son village, chez lui"
    assert _place(r, box, haut=60)[:2] == (x, y), "la même image : il ne saute pas"
    small = (100, 100, 20, 12)
    r = SimpleNamespace(label_board=[small])
    x, y, w, h = _place(r, small, others=[(60, 60, 100, 36)])
    assert y >= 112, "le pays d'un autre au-dessus : il s'écrit dessous"
    assert _place(r, small, others=[(0, 0, 400, 400)]) is None, "nulle place à lui : rien"


def test_les_couleurs_montrees_reviennent_avec_la_partie(tmp_path):
    """Fermer puis rouvrir ne change pas la couleur des voisins."""
    from src.kora import persist
    from test_influence import _two

    st = _two()
    st.__dict__["_couleurs"] = {2: ((9, 8, 7), (120, 30, 40))}
    path = tmp_path / "p.json"
    persist.save_game(st, path)
    back, _view = persist.load_game(path, st.world)
    assert back.__dict__["_couleurs"] == {2: ((9, 8, 7), (120, 30, 40))}
