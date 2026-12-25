"""LA VALEUR EN UN POINT : la regle et le dessin lisent la meme influence, et
elle ne laisse deviner aucune case (2026-12-22)."""

import math

from src.kora import influence, points
from src.kora.points import FINE
from src.kora.types import Terrain
from src.kora.world import make_filled_world, offset_to_axial


def _world(cells, size=(24, 16), wrap=False):
    world = make_filled_world(size[0], size[1], Terrain.PLAINE)
    world.wrap_x = wrap
    world._influence = cells
    return world


def _exact(world, point, tribe):
    """Le contrat, ecrit naivement : la moyenne des releves a moins de PORTEE
    rangees SUR LA PLANETE (une colonne se resserre vers les poles, jamais
    comptee moins de SERRE), chacun compte (1 - (d / PORTEE)^2)^3."""
    num = den = 0.0
    x, y = point[0] / (2 * FINE), point[1] / FINE
    wide = max(influence.SERRE, round(points.largeur(world.width, world.height, y), 3))
    for row in range(-6, world.height + 6):
        for col in range(-9, world.width + 9):
            d = math.hypot((x - col - 0.5 * (row & 1)) * wide, y - row)
            if d < influence.PORTEE:
                w = (1.0 - (d / influence.PORTEE) ** 2) ** 3
                # (rien n'est lu au-dela des bords, mais le poids compte)
                key = (col % world.width if world.wrap_x else col, row)
                num += w * world._influence.get(key, {}).get(tribe, 0.0)
                den += w
    return num / den


def test_the_value_at_a_point_is_the_one_of_the_contract():
    cells = {(c, r): {1: ((c * 7 + r * 3) % 10) / 10, 2: 0.1} for c in range(6, 15) for r in range(4, 11) if (c + r) % 4}
    world = _world(cells)
    for u in range(8 * FINE, 34 * FINE, 97):
        for v in range(2 * FINE, 13 * FINE, 61):
            assert abs(influence.part_au_point(world, (u, v), 1) - _exact(world, (u, v), 1)) < 1e-9
            assert abs(influence.parts_au_point(world, (u, v)).get(2, 0.0) - _exact(world, (u, v), 2)) < 1e-9


def test_it_goes_around_the_world_and_stops_at_its_edges():
    cells = {(0, 5): {1: 0.8}, (23, 5): {1: 0.4}, (3, 0): {1: 0.9}}
    world = _world(cells, wrap=True)
    for point in ((10, 5 * FINE), (47 * FINE, 5 * FINE + 9), (6 * FINE, 0), (6 * FINE, 30)):
        assert abs(influence.part_au_point(world, point, 1) - _exact(world, point, 1)) < 1e-9
    # Partout la meme part : la meme part en tout point.
    full = _world({(c, r): {1: 0.5} for c in range(24) for r in range(16)}, wrap=True)
    for u in range(0, 48 * FINE, 311):
        assert abs(influence.part_au_point(full, (u, 7 * FINE + u % 60), 1) - 0.5) < 1e-9


def test_two_steps_away_the_value_is_almost_the_same():
    """Aucune case ne se devine : de part et d'autre de la limite de deux
    releves, la valeur est presque la meme."""
    world = _world({(c, r): {1: 0.9} for c in range(6, 12) for r in range(4, 11)})
    last = None
    for u in range(8 * FINE, 34 * FINE):
        here = influence.part_au_point(world, (u, 7 * FINE), 1)
        if last is not None:
            assert abs(here - last) < 0.008
        last = here
    assert influence.part_au_point(world, (18 * FINE, 7 * FINE), 1) > 0.85


def test_home_is_judged_at_the_point_not_in_the_cell():
    """Deux unites dans le meme lieu, de part et d'autre du bord : l'une est
    chez elle, l'autre non."""
    world = _world({(c, r): {1: 0.6} for c in range(4, 12) for r in range(2, 14)})
    v = 8 * FINE
    edge = next(u for u in range(16 * FINE, 34 * FINE) if influence.part_au_point(world, (u, v), 1) < influence.ZONE_MIN)
    assert points.cell_of(world, edge - 2, v) == points.cell_of(world, edge + 2, v)
    assert influence.chez_soi(world, (edge - 2, v), 1) and not influence.chez_soi(world, (edge + 2, v), 1)
    assert influence.chez_un_autre(world, (edge - 2, v), 2) == 1 and influence.chez_un_autre(world, (edge + 2, v), 2) == 0


def test_the_strongest_people_at_a_point():
    world = _world({(10, 8): {1: 0.5, 2: 0.5}, (11, 8): {2: 0.4}})
    at = points.center(offset_to_axial(10, 8))
    assert influence.dominant_au_point(world, at)[0] == 2
    world._influence = {(10, 8): {1: 0.5, 2: 0.5}}
    assert influence.dominant_au_point(world, at)[0] == 1, "à égalité, le plus petit numéro, comme dominant"
    assert influence.dominant_au_point(world, points.center(offset_to_axial(2, 2))) == (0, 0.0)
