"""La croissance des bandes : une bande nourrie grandit, une bande affamee non."""

from src.kora.clock import Clock
from src.kora.sim import update_population
from src.kora.gamestate import GameState
from src.kora.types import Band, Terrain, Tribe
from src.kora.world import make_filled_world, offset_to_axial


def test_fed_band_grows():
    world = make_filled_world(8, 8, Terrain.VALLEE)
    b = Band(id=1, tribe_id=1, position=offset_to_axial(3, 3), population=40, stock=160)
    b.famine_in_period = False
    st = GameState(
        world=world,
        clock=Clock(),
        tribes={1: Tribe(1, "t", 20, True)},
        bands={1: b},
        tick_count=4,
    )
    # Des naissances vraies (2026-12-21, les ages) : 0,2 par an et par femme
    # de 15 a 44 ans, au hasard de la partie ; 9 femmes sur 40 gens : pres de
    # quatre en deux ans, et non plus un de plus tous les deux mois.
    for month in range(1, 27):
        st.tick_count = 4 * month
        update_population(st)
    assert 41 <= b.population <= 48


def test_famine_band_does_not_grow():
    world = make_filled_world(8, 8, Terrain.VALLEE)
    b = Band(id=1, tribe_id=1, position=offset_to_axial(3, 3), population=40, stock=0)
    b.famine_in_period = True
    st = GameState(
        world=world,
        clock=Clock(),
        tribes={1: Tribe(1, "t", 20, True)},
        bands={1: b},
    )
    update_population(st)
    assert b.population == 40
    assert b.famine_in_period is False
