"""L'influence qui coule (influence.py) : elle part des gens, suit l'eau et les
chemins, s'arrete aux montagnes, change un peu chaque mois ; jamais de case."""

import copy
import math

import pytest

from src.kora import influence, persist, points, population, sim, sites, tech, terres, villages
from src.kora.battle import defense_force
from src.kora.clock import Clock
from src.kora.gamestate import GameState
from src.kora.sim import collect_food, update_influence
from src.kora.types import Band, Person, Terrain, Tribe
from src.kora.world import make_filled_world, offset_to_axial
from test_approach import NEO

HOME = (30, 20)


def _state(known=(), size=(80, 40), terrain=Terrain.PLAINE, gens=60, at=HOME, village=False, edit=None):
    """Un peuple d'une bande, sur un sol egal partout ; edit(world) le change."""
    world = make_filled_world(size[0], size[1], terrain)
    world._cost_pct = [[100] * size[0] for _ in range(size[1])]
    if edit is not None:
        edit(world)
    band = Band(id=1, tribe_id=1, position=offset_to_axial(*at), population=gens, stock=100000.0)
    tribe = Tribe(1, "t", 20, True, knowledge=(set(NEO) if village else set(tech.START_KNOWLEDGE) | {"huttes"}) | set(known))
    st = GameState(world=world, clock=Clock(), tribes={1: tribe}, bands={1: band})
    world.fill_season(st.clock.season())
    if village:
        sites.make_camp(st, 1)
        villages.found(st, 1)
        assert band.village
        band.stock = 100000.0
    tech.invalidate()
    return st, band


def _live(st, months):
    for _ in range(4 * months):
        st.tick_count += 1
        update_influence(st)


def _surface(st, tid=1):
    return st.suivi[tid][0][1] if tid in st.suivi else 0.0


def _part(st, col, row, tid=1):
    return influence.part_au_point(st.world, points.center(offset_to_axial(col, row)), tid)


def _bord(st, angle, tid=1, at=HOME):
    """A combien de lieues est le bord dans cette direction, au vingtieme."""
    u, v = points.center(offset_to_axial(*at))
    last = 0.0
    for k in range(1, 400):
        d = k / 20.0
        p = (round(u + 2 * points.FINE * d * math.cos(angle)), round(v + 2 * points.FINE * d * math.sin(angle) / math.sqrt(3.0)))
        if influence.part_au_point(st.world, p, tid) < influence.ZONE_MIN:
            return last
        last = d
    return last


def _riviere(world, row, size=3, first=2, last=57):
    """Un cours vers l'est sur toute une rangee."""
    layer = bytearray(world.width * world.height)
    for col in range(first, last):
        layer[row * world.width + col] = 1 | (size << 3)
    world.set_rivers(bytes(layer))


# --- rond sur la planete ---------------------------------------------------------------


def _tour(st, at, tid=1):
    """Les bords d'un pays dans 24 directions, en lieues SUR LA PLANETE."""
    wide = points.largeur(st.world.width, st.world.height, at[1])
    u, v = points.center(offset_to_axial(*at))
    out = []
    for n in range(24):
        c, s = math.cos(math.radians(15 * n)), math.sin(math.radians(15 * n))
        a, b = 0.0, 12.0
        for _ in range(12):
            m = (a + b) / 2
            p = (round(u + 2 * points.FINE * m * c / wide), round(v + points.FINE * m * s))
            a, b = (m, b) if influence.part_au_point(st.world, p, tid) >= influence.ZONE_MIN else (a, m)
        out.append(a)
    return out


def test_a_lone_clan_is_round_at_every_latitude():
    """(Un clan : un village penche vers ses champs.) Un releve n'est pas un hexagone regulier : une colonne se resserre vers
    les poles. Le flux qui l'ignorait faisait des oeufs debout, une fois et
    demie plus hauts que larges a 40 degres, avec les angles de la grille."""
    areas = []
    for row in (32, 24, 18, 12):   # 0, 22, 39 et 56 degres
        at = (30, row)
        st, _b = _state(gens=60, size=(128, 64), at=at)
        _live(st, 60)
        r = _tour(st, at)
        assert 0.88 < (r[6] + r[18]) / (r[0] + r[12]) < 1.12, (row, "ni debout ni couche")
        assert max(r) < 1.18 * min(r), (row, "ni angle ni côté plat")
        areas.append(_surface(st))
    assert max(areas) < 1.10 * min(areas), "la même terre à toutes les latitudes"


def test_the_flow_keeps_its_measure_near_the_poles():
    """Rien ne se cree et le calcul reste stable, du pole a l'equateur."""
    for row in range(64):
        flat, slant, most = influence._rond(128, 64, row)
        assert 0.0 < flat and 0.0 < slant
        assert influence.COULE_MAX * most * (2 * flat + 4 * slant) < 0.999, "un lieu ne donne jamais plus que ce qu'il a"
        # Rond : le flux porte aussi loin (en lieues) a l'est qu'au nord.
        k = max(influence.SERRE, points.largeur(128, 64, row))
        assert (2 * flat + slant) * k * k == pytest.approx(4 * slant, rel=0.01)


def test_a_path_has_no_elbow():
    """Le chemin entre deux clans va droit, comme on marche ; de lieu en lieu il
    allait en biais puis a plat (une lieue et demie d'ecart sur dix), et le
    pays s'y etirait en equerre."""
    st, _b = _state()
    width = st.world.width

    def at(col, row):
        return col + 0.5 * (row & 1), row

    x0, y0 = at(12, 10)
    for col, row in ((22, 12), (24, 18), (20, 22), (16, 20), (26, 15), (14, 24), (4, 20), (2, 14)):
        step = influence._chemin_steps(st, 1, 10 * width + 12, row * width + col)
        while True:
            try:
                next(step)
            except StopIteration as end:
                way = end.value
                break
        assert {way[0], way[-1]} == {10 * width + 12, row * width + col}
        x1, y1 = at(col, row)
        for i in way:
            x, y = at(i % width, i // width)
            assert abs((x1 - x0) * (y - y0) - (y1 - y0) * (x - x0)) < 0.7 * math.hypot(x1 - x0, y1 - y0), "sur la ligne droite"
        for i, j in zip(way, way[1:]):
            assert st.world.distance(offset_to_axial(i % width, i // width), offset_to_axial(j % width, j // width)) == 1, "sans trou"


# --- pas de case ---------------------------------------------------------------------


def test_the_border_and_the_area_move_without_a_jump():
    """SA DEMANDE : « coule et évolue plus fluidement et sans ses semblant de
    case arbitraire ». Un village grandit, puis perd la moitie de ses gens :
    d'un mois a l'autre, la surface et le bord changent d'un peu, jamais d'un
    lieu entier d'un coup."""
    st, band = _state(village=True, gens=80)
    _live(st, 12)
    angles = [k * math.pi / 8 for k in range(16)]
    area, edge = _surface(st), [_bord(st, a) for a in angles]
    moved = 0.0
    for month in range(48):
        band.population = 300 if month < 24 else 60
        _live(st, 1)
        now, there = _surface(st), [_bord(st, a) for a in angles]
        assert abs(now - area) < 2.5, f"mois {month} : {area} -> {now}"
        assert max(abs(x - y) for x, y in zip(there, edge)) <= 0.35, f"mois {month}"
        moved = max(moved, abs(now - area))
        area, edge = now, there
    assert moved > 0.2, "elle vit"


def test_a_walking_clan_carries_its_country_along_bit_by_bit():
    """Un clan qui fait dix pas deplace un peu de son influence : la valeur
    sous ses pieds change peu entre deux points voisins de sa marche."""
    st, band = _state()
    start = points.center(band.position)
    _live(st, 6)
    values = []
    for k in range(17):
        there = copy.deepcopy(st)
        point = (start[0] + 16 * k, start[1])
        there.bands[1].position = points.cell_of(there.world, *point)
        there.bands[1].fu, there.bands[1].fv = point
        _live(there, 1)
        values.append(influence.part_au_point(there.world, start, 1))
    steps = [abs(a - b) for a, b in zip(values, values[1:])]
    assert max(steps) < 0.03, values


def test_two_neighbour_points_have_neighbour_values():
    st, _band = _state(village=True, gens=200, edit=lambda w: _riviere(w, 23, 2))
    _live(st, 24)
    u, v = points.center(offset_to_axial(20, 19))
    line = [influence.part_au_point(st.world, (u + 8 * k, v + k // 2), 1) for k in range(330)]
    assert max(line) > 0.4 and min(line) < 0.02, "elle traverse le pays"
    assert max(abs(a - b) for a, b in zip(line, line[1:])) < 0.03


# --- d'ou elle vient -----------------------------------------------------------------


def test_a_few_weeks_make_it_home_and_it_fades_when_you_leave():
    st, band = _state()
    _live(st, 2)
    here = points.center(band.position)
    assert influence.chez_soi(st.world, here, 1)
    _live(st, 10)
    peak = influence.part_au_point(st.world, here, 1)
    band.position = offset_to_axial(5, 5)
    _live(st, 12)
    left = influence.part_au_point(st.world, here, 1)
    assert left < peak * 0.6, "un an apres, on ne parle plus guère d'eux"
    _live(st, 36)
    assert influence.part_au_point(st.world, here, 1) < 0.01


def test_more_people_hold_more_land_but_not_as_much_more():
    small, _b = _state(village=True, gens=60)
    big, _b = _state(village=True, gens=600)
    _live(small, 60)
    _live(big, 60)
    assert 1.25 * _surface(small) < _surface(big) < 2.5 * _surface(small)


def test_landmarks_knowledge_holds_more_land():
    base, _b = _state(village=True)
    wise, _b = _state(village=True, known=("reperes",))
    _live(base, 48)
    _live(wise, 48)
    assert _surface(wise) > _surface(base) * 1.02
    lines = tech.effect_lines(tech.TECHS["reperes"], tech.bonuses(base.tribes[1]))
    assert any("terres en plus" in line for line in lines)


def test_hunger_makes_people_turn_away_but_never_below_the_floor():
    """La faim : le pays recule par le bord ; il garde au moins la moitie de
    ce que les memes gens, nourris, tiendraient."""
    st, band = _state(village=True, gens=200)
    _live(st, 60)
    full = _surface(st)
    site = next(iter(st.sites.values()))
    seen = [full]
    for _ in range(60):
        band.stock = site.store = 0.0
        band.famine_tick = st.tick_count
        _live(st, 1)
        seen.append(_surface(st))
    assert seen[12] < full * 0.92, "en un an, cela se voit"
    assert seen[-1] > full * 0.4, "jamais presque rien"
    assert max(a - b for a, b in zip(seen, seen[1:])) < 0.08 * full, "sans saut"


def test_the_fields_pull_the_country_toward_them():
    """Les champs d'un village (les vrais) tirent son pays de leur cote."""
    st, _b = _state(village=True, gens=250)
    site = next(iter(st.sites.values()))
    site.data.fields = [[col, row] for col in (31, 32, 33) for row in (19, 20, 21)]
    _live(st, 60)
    east, west = _bord(st, 0.0), _bord(st, math.pi)
    assert east > west + 0.8


def test_a_vanished_people_leaves_traces_that_fade():
    st, _band = _state(village=True)
    _live(st, 24)
    here = points.center(offset_to_axial(*HOME))
    del st.tribes[1]
    st.bands.clear()
    st.sites.clear()
    _live(st, 1)
    assert influence.part_au_point(st.world, here, 1) > 0.05, "pas d'un coup"
    _live(st, 24)
    assert not st.world._influence and not st.poids


# --- comme elle coule ----------------------------------------------------------------


def test_every_soil_has_its_ease_and_a_mountain_country_is_small():
    for soil in Terrain:
        assert soil in influence.AISE
    size = {}
    for soil in (Terrain.PLAINE, Terrain.FORET, Terrain.COLLINE, Terrain.MONTAGNE):
        st, _b = _state(terrain=soil)
        _live(st, 48)
        size[soil] = _surface(st)
    assert size[Terrain.PLAINE] > size[Terrain.FORET] > size[Terrain.COLLINE] > 2 * size[Terrain.MONTAGNE]


def test_a_mountain_ridge_holds_the_border():
    """Une vallee bordee d'une chaine : le bord s'arrete a la crete, et le
    pays s'allonge dans la vallee."""

    def ridge(world):
        for row in range(world.height):
            for col in (33, 34):
                world._terrains[row][col] = Terrain.MONTAGNE

    st, _b = _state(terrain=Terrain.VALLEE, village=True, gens=300, edit=ridge)
    _live(st, 60)
    east, west = _bord(st, 0.0), _bord(st, math.pi)
    assert east < 3.8 and west > east + 1.0
    assert _part(st, 36, 20) < 0.02, "rien derriere la chaine"


def test_a_country_stretches_along_its_water():
    st, _b = _state(village=True, gens=200, at=(30, 20), edit=lambda w: _riviere(w, 20, 1))
    _live(st, 60)
    along = _bord(st, 0.0) + _bord(st, math.pi)
    across = _bord(st, math.pi / 2) + _bord(st, -math.pi / 2)
    assert along > 1.3 * across


def test_a_great_river_between_two_villages_is_the_limit():
    """« Une rivière entre deux villages devrait souvent devenir la limite » :
    le village du nord a deux fois plus de gens. Sans rien entre eux, la limite
    passe au milieu ; un fleuve la tire a lui, au nord comme au sud. (Six fois
    plus nombreux, on tient aussi une lieue de l'autre rive.)"""

    def two(size, row=20):
        st, _b = _state(village=True, gens=300, at=(30, 16), edit=(lambda w: _riviere(w, row, size)) if size else None)
        st.tribes[2] = Tribe(2, "u", 20, False, knowledge=set(st.tribes[1].knowledge))
        st.bands[2] = Band(id=2, tribe_id=2, position=offset_to_axial(30, 22), population=150, stock=100000.0)
        sites.make_camp(st, 2)
        villages.found(st, 2)
        st.bands[2].stock = 100000.0
        _live(st, 60)
        u, v = points.center(offset_to_axial(30, 16))
        for k in range(0, 6 * points.FINE, 4):
            if influence.dominant_au_point(st.world, (u, v + k))[0] == 2:
                return 16 + k / points.FINE
        raise AssertionError("pas de limite")

    free = two(0)
    assert 19.0 < free < 20.0
    # Les rives du fleuve sont a une demi-lieue de son lit.
    for row in (18, 21):
        limit = two(3, row)
        assert abs(limit - row) < 0.9, "sur le fleuve"
        assert abs(limit - free) > 0.6, "c'est lui qui la tient"


def test_a_path_that_is_walked_carries_the_influence():
    """Un clan installe a dix lieues : le chemin du village au clan se marque,
    et les deux pays se rejoignent ; sans chemin, ils restent separes."""
    st, _b = _state(village=True, gens=100, at=(22, 20))
    st.bands[2] = Band(id=2, tribe_id=1, position=offset_to_axial(33, 20), population=45, stock=100000.0)
    _live(st, 48)
    assert st.sentiers[1], "le sentier existe"
    middle = max(st.sentiers[1].get(20 * st.world.width + col, 0.0) for col in (27, 28))
    assert middle > 0.5
    low = min(_part(st, col, 20) for col in range(22, 34))
    assert low >= influence.ZONE_MIN, "un seul pays, du village au clan"
    # Le clan parti, le sentier s'efface peu a peu.
    st.bands[2].population = 0
    _live(st, 1)
    assert max(st.sentiers[1].values()) > middle * 0.9
    _live(st, 36)
    assert max(st.sentiers.get(1, {0: 0.0}).values()) < middle * 0.6


# --- la rencontre --------------------------------------------------------------------


def _two(kind=None, gap=5):
    from src.kora import diplo, guerre

    st, _b = _state(village=True, gens=200, at=(26, 20))
    st.tribes[2] = Tribe(2, "u", 20, False, knowledge=set(st.tribes[1].knowledge))
    st.bands[2] = Band(id=2, tribe_id=2, position=offset_to_axial(26 + gap, 20), population=200, stock=100000.0)
    sites.make_camp(st, 2)
    villages.found(st, 2)
    st.bands[2].stock = 100000.0
    diplo.make_contact(st, 1, 2, quiet=True)
    if kind == "guerre":
        guerre.declare_war(st, 1, 2)
    elif kind:
        diplo.add_pact(st, 1, 2, kind)
    _live(st, 48)
    return st


def test_two_peoples_share_the_people_of_a_place():
    st = _two()
    for cell in st.world._influence.values():
        assert sum(cell.values()) <= 1.0 and all(0.0 < v < 1.0 for v in cell.values())
    assert st.overlap[1, 2] > 0 and influence.touchent(st, 2, 1)
    u, v = points.center(offset_to_axial(26, 20))
    line = [(u + 8 * k, v) for k in range(80)]
    middle = next(p for p in line if influence.dominant_au_point(st.world, p)[0] == 2)
    st.viewer = 1
    lines = " ".join(influence.zone_lines(st, middle))
    assert "partagée" in lines and "vous" in lines and "sur 100" in lines
    assert "case" not in lines.lower()


def test_war_empties_the_land_between_and_the_limit_does_not_beat():
    """La guerre vide l'entre-deux ; et la limite tient en place : elle ne bat
    pas d'un mois a l'autre."""
    peace, war = _two("alliance"), _two("guerre")
    assert war.overlap.get((1, 2), 0.0) < 0.5 * peace.overlap[1, 2]
    # (la surface dans le bord, elle, ne change guere : le trait passe toujours
    # entre les deux ; c'est la terre partagee, ses rayures, qui s'en va.)
    assert _surface(war) == pytest.approx(_surface(peace), rel=0.05)
    for st in (peace, war):
        point = points.center(offset_to_axial(28, 20))
        seen = []
        for _ in range(12):
            _live(st, 1)
            seen.append((st.overlap.get((1, 2), 0.0), influence.part_au_point(st.world, point, 1)))
        for values in zip(*seen):
            assert max(abs(a - b) for a, b in zip(values, values[1:])) <= max(0.2, 0.06 * max(values)), values


# --- ce que le jeu en fait ------------------------------------------------------------


def test_landmarks_feed_more_at_home_only():
    plain, pb = _state(gens=20)
    wise, wb = _state(gens=20, known=("reperes",))
    for st in (plain, wise):
        _live(st, 4)
        st.bands[1].stock = 0.0
        collect_food(st)
    assert wb.stock > pb.stock
    for st, b in ((plain, pb), (wise, wb)):
        b.position = offset_to_axial(5, 5)
        b.stock = 0.0
        collect_food(st)
    assert abs(wb.stock - pb.stock) < 1e-6


def test_lookouts_defend_better_at_home():
    st, band = _state(known=("guetteurs",))
    away = defense_force(st, band)
    _live(st, 4)
    assert defense_force(st, band) > away * 1.1


def test_the_journal_names_the_neighbour_who_pushes():
    st, _band = _state(village=True, gens=150, at=(24, 20))
    _live(st, 60)
    st.tribes[2] = Tribe(2, "Mundi", 20, False, knowledge=set(st.tribes[1].knowledge))
    st.bands[2] = Band(id=2, tribe_id=2, position=offset_to_axial(28, 20), population=600, stock=100000.0)
    sites.make_camp(st, 2)
    villages.found(st, 2)
    st.bands[2].stock = 100000.0
    before = len(st.log.entries)
    _live(st, 16)
    told = [e.text for e in list(st.log.entries)[before:] if "gagnent du terrain" in e.text]
    assert len(told) == 1, "une fois, pas chaque mois"
    assert "lieues carrées" in told[0]


def test_the_journal_tells_the_clan_joined_to_the_country_once():
    st, _band = _state(village=True, gens=150, at=(24, 20))
    clan = st.bands[2] = Band(id=2, tribe_id=1, position=offset_to_axial(40, 20), population=40, stock=100000.0)
    clan.leader = Person(9, "Diar", -30)
    said = lambda: [e.text for e in st.log.entries if "n'est plus isolé" in e.text]
    _live(st, 8)
    assert clan.isole >= 0 and not said()
    # Il se rapproche : ses terres et celles du village se rejoignent.
    clan.position = offset_to_axial(29, 20)
    _live(st, 24)
    assert clan.isole == -1 and len(said()) == 1


# --- le mois etale, la sauvegarde ------------------------------------------------------


def test_the_month_comes_in_pieces_and_the_map_changes_at_once():
    st = _two()
    gen, whole = st.world._influence_gen, 0
    for _ in range(8):
        st.tick_count += 1
        before = st.world._influence
        for _piece in influence.week_steps(st):
            assert st.world._influence is before or st.world._influence_gen == gen + whole + 1
        if st.world._influence is not before:
            whole += 1
            assert st.tick_count % 4 == 0
    assert whole == 2 and st.world._influence_gen == gen + 2


def test_a_snapshot_gives_the_influence_back():
    st = _two()
    saved = sim.snapshot(st)
    was = {k: copy.deepcopy(getattr(st, k)) for k in ("poids", "sentiers", "voies", "suivi", "foyers", "presence", "overlap")}
    cells = copy.deepcopy(st.world._influence)
    _live(st, 3)
    assert st.poids != was["poids"]
    sim._restore(st, saved)
    assert {k: getattr(st, k) for k in was} == was and st.world._influence == cells


def test_the_influence_survives_a_save_exactly():
    st = _two()
    text = persist.dumps_game(st)
    back, _view = persist.loads_game(text, copy.deepcopy(st.world))
    for name in ("poids", "sentiers", "voies", "suivi", "foyers", "presence", "overlap"):
        assert getattr(back, name) == getattr(st, name), name
    assert back.world._influence == st.world._influence
    for s in (st, back):
        _live(s, 6)
    assert back.world._influence == st.world._influence and back.poids == st.poids


def _vieille(st, cells) -> dict:
    """La partie st, telle que l'enregistrait une version d'avant la regle, avec
    cette carte en cases : {(colonne, rangee): {peuple: part}}."""
    data = persist.game_to_json(st)
    for key in ("poids", "sentiers", "voies", "suivi", "foyers"):
        data.pop(key)
    data["influence"] = [[c, r, {str(t): v for t, v in cell.items()}] for (c, r), cell in cells.items()]
    data["presence"] = [[1, [[0, 0, 1.0]]]]
    return data


def test_an_old_game_opens_with_the_shapes_of_the_rule():
    """2026-12-25 : une partie d'avant la regle s'ouvrait sur sa carte en cases,
    et la gardait deux ans (un bord droit, un rond de terre sans personne)."""
    st = _two()
    # Un pays carre autour du village, et une terre au loin sans personne.
    square = {(c, r): {1: 0.9} for c in range(20, 33) for r in range(14, 27)}
    empty = {(c, r): {1: 0.6} for c in range(66, 70) for r in range(4, 8)}
    old, _view = persist.game_from_json(_vieille(st, square | empty), copy.deepcopy(st.world))
    assert old.poids and max(old.world._influence.get(k, {}).get(1, 0.0) for k in empty) < influence.ZONE_MIN, "une terre sans personne a séché"
    side, corner = _bord(old, math.pi, at=(26, 20)), _bord(old, 3 * math.pi / 4, at=(26, 20))
    assert abs(side - corner) < 1.0, ("plus de coin", side, corner)
    area = terres.bilan(old, 1)["surface"]
    _live(old, 1)
    assert _surface(old) == pytest.approx(area, rel=0.06), "pas de saut le mois d'après"
    _live(old, 6)
    assert {kind for kind, _who, _v in terres.bilan(old, 1)["mouvements"]} <= {"foyer", "front", "avance", "recule"}, "rien d'inventé"


def test_an_old_game_remembers_the_shapes_of_the_rule():
    """Les pays vus de memoire gardaient leur ancienne carte en cases tant
    qu'on n'y retournait pas : des hexagones pour toujours. Les memes peuples,
    la ou il a explore ; aucun de plus."""
    st = _two()
    cells = {(c, r): {2: 0.8} for c in range(28, 38) for r in range(14, 27)}
    data = _vieille(st, cells)
    data["memory"] = {"sites": [], "zones": [[c, r, 2, 0.8] for c, r in cells]}
    data["explored"] = [[h.q, h.r] for h in (offset_to_axial(c, r) for c in range(80) for r in range(40) if r != 3)]
    old, _view = persist.game_from_json(data, copy.deepcopy(st.world))
    zones = old.vision.zones
    seen = {k for k, entry in zones.items() if entry[0] == 2 and entry[1] >= influence.ZONE_MIN}
    held = {k for k, cell in old.world._influence.items() if max(cell, key=cell.get) == 2 and cell[2] >= influence.ZONE_MIN}
    assert seen and seen == {k for k in held if k[1] != 3}
    assert {t for entry in zones.values() for t in entry[::2]} <= {1, 2}


def test_the_land_around_a_clan_follows_it_to_its_new_people():
    """2026-12-25 : un clan partait fonder son peuple, et son village restait
    trois mois au milieu de la couleur de ceux qu'il avait quittes."""
    st, _band = _state(village=True, gens=120)
    clan = Band(id=2, tribe_id=1, position=offset_to_axial(HOME[0] + 9, HOME[1]), population=40, stock=100000.0)
    st.bands[2] = clan
    _live(st, 24)
    there = points.center(clan.position)
    before = sum(st.poids[1].values())
    assert influence.dominant_au_point(st.world, there)[0] == 1
    st.tribes[2] = Tribe(2, "u", 20, False, knowledge=set(st.tribes[1].knowledge))
    influence.suivre(st, clan, 2)
    population.change_people(st, clan, 2)
    assert sum(st.poids[1].values()) + sum(st.poids[2].values()) == pytest.approx(before, rel=0.01), "rien ne se perd"
    assert list(st.poids[1]) == sorted(st.poids[1]) and list(st.poids[2]) == sorted(st.poids[2])
    _live(st, 1)
    assert influence.dominant_au_point(st.world, there)[0] == 2, "chez lui dès le mois suivant"
    assert influence.dominant_au_point(st.world, points.center(offset_to_axial(*HOME)))[0] == 1


def test_more_people_hold_clearly_more_land():
    """2026-12-25 : un village de 400 tenait un quart de terres de plus qu'un
    village de 30 ; grandir ne servait presque a rien."""
    held = []
    for gens in (30, 120, 400):
        st, _band = _state(village=True, gens=gens)
        _live(st, 40)
        held.append(_surface(st))
    assert held[0] * 1.2 < held[1] and held[1] * 1.2 < held[2] and 1.5 < held[2] / held[0] < 2.2, held
