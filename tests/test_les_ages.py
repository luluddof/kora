"""LES AGES (2026-12-21) : les gens d'une bande par age et par sexe.

En nombres entiers (population.py) : la somme des ages est toujours
Band.population ; personne ne change d'age ni de sexe en route ; les hommes
tues ne sont pas refaits ; les naissances viennent des femmes de 15 a 44
ans ; un peuple sans crise grandit de 1 a 2,5 % par an ; prevoir et faire
suivent la meme regle ; une vieille partie s'ouvre ; deux machines donnent la meme partie."""

import copy
import json
import random

import pytest

from src.kora import bands, chiefs, population, render, sites, systems, tech, troupes, units, villages
from src.kora.bands import split_band
from src.kora.clock import Clock
from src.kora.gamestate import GameState
from src.kora.persist import dumps_game, loads_game
from src.kora.sim import _default_world, new_game, tick, update_population
from src.kora.types import Band, Terrain, Tribe
from src.kora.world import make_filled_world, offset_to_axial


def _state(terrain=Terrain.PLAINE, player=True):
    world = make_filled_world(40, 24, terrain, wrap_x=True)
    know = set(tech.START_KNOWLEDGE) | {"huttes", "semis", "sedentarite"}
    st = GameState(
        world=world, clock=Clock(),
        tribes={1: Tribe(1, "Kora", 30, player, knowledge=set(know), culture="joueur"), 2: Tribe(2, "Steppe", 30, False, knowledge=set(know))},
        bands={}, next_band_id=50,
    )
    st.clock.week = 20
    world.fill_season(st.clock.season())
    return st


def _band(st, bid, tid, pop, col=20, row=12, kind="", stock=600.0):
    b = Band(bid, tid, offset_to_axial(col, row), pop, stock, kind=kind)
    st.bands[bid] = b
    return b


def _village(st, tid, bid, pop=120, col=20, row=12):
    b = _band(st, bid, tid, pop, col, row, stock=4000.0)
    chiefs.ensure(st)
    sites.make_camp(st, bid)
    return b, villages.found(st, bid)


def _written(b) -> tuple:
    """Les ages ECRITS de la bande (pas sous-entendus), et leur somme juste."""
    assert sum(b.males) + sum(b.females) == b.population, (b.id, b.population)
    assert all(isinstance(n, int) and n >= 0 for n in b.males + b.females)
    assert 0 <= b.wounded <= b.population
    return list(b.males), list(b.females)


def _all_ages(*bands_) -> list:
    """Tous ces gens, par age et par sexe (la foule, ou qu'ils soient)."""
    out = [0] * (2 * population.AGES)
    for b in bands_:
        for k, cells in enumerate(population.people(b)):
            for a, n in enumerate(cells):
                out[k * population.AGES + a] += n
    return out


# --- la structure, et la somme -------------------------------------------------------


@pytest.mark.parametrize("n", [0, 1, 2, 3, 7, 20, 41, 80, 333, 2500])
def test_an_empty_structure_is_the_ordinary_one_and_sums_to_the_people(n):
    b = Band(1, 1, offset_to_axial(3, 3), n, 0.0)
    males, females = population.people(b)
    assert sum(males) + sum(females) == n
    assert not b.males and not b.females, "lire n'ecrit pas"
    assert population.people(b) == (males, females), "sans tirage : la même deux fois"
    c = population.counts(b)
    assert sum(c[k] for k in population.CLASSES) == n
    if n >= 80:
        assert 0.38 < c["enfants"] / n < 0.46 and 0.24 < c["hommes"] / n < 0.31 and 0.03 < c["anciens"] / n < 0.08


def test_every_gesture_keeps_the_sum_of_the_ages():
    st = _state()
    b, other = _band(st, 1, 1, 90), _band(st, 2, 1, 37, 22)
    gestures = (
        lambda: population.grow(b, 5),
        lambda: population.add(b, 7, "familles"),
        lambda: population.add(b, 3, "hommes", 1),
        lambda: population.add(b, 6, ""),
        lambda: population.wound(b, 6),
        lambda: population.kill(b, 9, population.FAMINE_WEIGHTS),
        lambda: population.kill_fighters(b, 4),
        lambda: population.lose_wounded(b, 2),
        lambda: population.join(other, population.leave(b, 8)),
        lambda: population.split(b, other, 21),
        lambda: population.take_men(b, 5, to=other),
        lambda: population.die_at(b, 50),
        lambda: population.new_year(st),
        lambda: population.monthly(st),
        lambda: population.mix(b, other),
    )
    for g in gestures:
        g()
        _written(b)
        if other.males:
            _written(other)
    assert population.kill(b, 10_000) == b.population + population.kill(b, 0) or b.population == 0
    assert b.population == 0 and not b.males and not b.females


def test_nobody_changes_age_or_sex_when_a_band_splits_and_meets_again():
    st = _state()
    b = _band(st, 1, 1, 83)
    population.grow(b, 6)
    b.wounded = 6
    crowd = _all_ages(b)
    nid = split_band(st, 1)
    new = st.bands[nid]
    _written(b), _written(new)
    assert _all_ages(b, new) == crowd, "chacun a gardé son âge et son sexe"
    assert b.wounded + new.wounded == 6 and abs(b.wounded - new.wounded) <= 1
    # Une part de chaque age : les deux moities se ressemblent.
    one, two = population.counts(b), population.counts(new)
    assert all(abs(one[c] - two[c]) <= 4 for c in population.CLASSES)
    bands._absorb(st, b, new)
    assert _all_ages(b) == crowd and b.population == 89 and b.wounded == 6


def test_a_troop_carries_its_ages_there_and_back():
    st = _state()
    vb, site = _village(st, 1, 1, pop=160)
    crowd = _all_ages(vb)
    army = troupes.raise_army(st, 1, troupes.LEVY_SHARE["masse"])
    _written(vb), _written(army)
    assert _all_ages(vb, army) == crowd
    assert not any(army.females) and not any(army.males[:population.ADULT]), "que des hommes"
    assert sum(u[1] for u in army.units) == army.population == population.fit_men(army)
    young = sum(army.males[population.ADULT:population.MOTHER_END])
    assert young > 0.8 * army.population, "les jeunes partent d'abord"
    # Une part de la troupe se detache, puis tout le monde rentre.
    army.position = site.hex
    troupes.disband(st, army.id)
    assert _all_ages(vb) == crowd and vb.population == 160


def test_deserters_and_a_scattered_clan_keep_their_ages():
    st = _state(player=False)
    vb, site = _village(st, 1, 1, pop=160)
    army = troupes.raise_army(st, 1, troupes.LEVY_SHARE["masse"])
    crowd = _all_ages(vb, army)
    population.take_men(army, 3, to=vb)
    assert _all_ages(vb, army) == crowd and sum(u[1] for u in army.units) == army.population


def test_men_killed_are_not_made_again_by_time():
    st = _state()
    b = _band(st, 1, 1, 400)
    c = population.counts(b)
    population.kill_fighters(b, c["hommes"] * 3 // 4)
    few = population.counts(b)["hommes"]
    ratio = few / population.counts(b)["femmes"]
    assert ratio < 0.35
    # Deux ans : l'ancienne regle les refabriquait a partir des femmes.
    for week in range(2 * 13):
        population.monthly(st)
    population.new_year(st)
    after = population.counts(b)
    assert after["hommes"] < few + 12, "seuls des garcons qui grandissent"
    assert after["hommes"] / after["femmes"] < 0.45


def test_the_new_year_makes_everyone_one_year_older():
    st = _state()
    b, empty = _band(st, 1, 1, 60), _band(st, 2, 1, 60, 22)
    population.grow(b, 4)
    males, females = _written(b)
    population.new_year(st)
    assert b.males == [0, *males] and b.females == [0, *females] and b.population == 64
    assert not empty.males, "la structure ordinaire reste sous-entendue"
    # Un enfant est adulte dans quinze ans, pas avant.
    c = _band(st, 3, 1, 0, 24)
    population.grow(c, 10)
    for year in range(population.ADULT):
        assert population.workers(c) == 0, year
        population.new_year(st)
    assert population.workers(c) == 10
    for _ in range(200):
        population.new_year(st)
    assert c.population == 10 and len(c.males) <= population.AGES


# --- naitre et mourir ----------------------------------------------------------------


def test_no_mothers_or_no_men_no_births():
    st = _state()
    men, women, both = _band(st, 1, 1, 40), _band(st, 2, 1, 40, 22), _band(st, 3, 1, 80, 24)
    # Des classes posees a la main (old_classes : prises a la lettre).
    population.old_classes(men, {"hommes": 1.0})
    population.old_classes(women, {"femmes": 1.0})
    population.old_classes(both, {"hommes": 0.5, "femmes": 0.5})
    assert villages.births_due(st, men) == 0.0 and villages.births_due(st, women) == 0.0
    assert villages.births_due(st, both) > 0.0
    for _ in range(60):
        update_population(st)
    assert men.population == 40 and women.population == 40 and both.population > 80
    # Moins d'un homme pour deux femmes : moins de naissances.
    alone = _band(st, 4, 1, 100, 26)
    population.old_classes(alone, {"hommes": 0.1, "femmes": 0.9})
    assert population.mothers(alone) == pytest.approx(sum(alone.females[15:45]) * 2 * 10 / 90)
    # Une troupe : jamais.
    army = _band(st, 5, 1, 30, 28, kind="armee")
    assert villages.births_due(st, army) == 0.0


def _alone(pop, years, rate=1.0, seed=3, village=False, monkeypatch=None):
    """Un peuple seul, sans faim ni guerre, par les vraies regles du mois."""
    st = _state()
    st.rng = random.Random(seed)
    if village:
        b, _site = _village(st, 1, 1, pop=pop)
        monkeypatch.setattr(villages, "growth_mult", lambda *a, **k: rate)
    else:
        b = _band(st, 1, 1, pop)
    sizes = []
    for _y in range(years):
        for _m in range(13):
            b.stock = 1e9
            population.monthly(st)
            update_population(st)
        population.new_year(st)
        _written(b)
        sizes.append(b.population)
    return b, sizes


def test_a_quiet_people_grows_one_to_two_and_a_half_percent_a_year():
    b, sizes = _alone(4000, 60)
    late = (sizes[-1] / sizes[29]) ** (1 / 30) - 1
    assert 0.010 < late < 0.025, late
    c = population.counts(b)
    n = b.population
    # Les classes d'un peuple d'avant les villes (contrat, section 2), au
    # premier jour de l'an : personne encore dans la case 0 (3 % des gens).
    assert 0.36 < c["enfants"] / n < 0.47 and 0.03 < c["anciens"] / n < 0.08
    assert 0.24 < c["hommes"] / n < 0.31 and 0.24 < c["femmes"] / n < 0.31


def test_a_village_grows_a_little_faster_and_its_helps_are_bounded(monkeypatch):
    _b, plain = _alone(4000, 40, village=True, monkeypatch=monkeypatch)
    _b, helped = _alone(4000, 40, rate=villages.BIRTH_HELP, village=True, monkeypatch=monkeypatch)
    slow, fast = ((s[-1] / s[14]) ** (1 / 25) - 1 for s in (plain, helped))
    assert 0.015 < slow < 0.027 and slow < fast < 0.032, (slow, fast)


def test_all_the_birth_helps_together_give_fifteen_percent_at_most():
    st = _state()
    vb, _site = _village(st, 1, 1)
    st.tribes[1].knowledge |= set(tech.TECHS)
    tech.invalidate()
    assert villages._bonus(st, 1).growth * villages._bonus(st, 1).village_growth > 1.15
    assert villages.growth_mult(st, vb, granary=False) <= villages.BIRTH_HELP + 1e-9
    clan = _band(st, 9, 1, 40, 30)
    assert villages.growth_mult(st, clan) <= villages.BIRTH_HELP + 1e-9


def test_the_yearly_risks_are_the_contract_ones():
    for age, risk in ((0, 0.20), (2, 0.045), (10, 0.008), (30, 0.011), (50, 0.028), (65, 0.07), (80, 0.16)):
        assert population.yearly_risk(age) == risk
        months = population.INFANT_DRAWS if age == 0 else 13
        assert 1 - (1 - population.RISK[age] / 1e6) ** months == pytest.approx(risk, abs=1e-4)
    # Un chef meurt comme ses gens.
    st = _state()
    _band(st, 1, 1, 40)
    chiefs.ensure(st)
    chief = st.bands[1].leader
    chief.traits = []
    chief.born = st.clock.year - 50
    assert chiefs._death_risk(st, chief) == pytest.approx(0.028 / 13)


def test_a_dead_chief_was_one_of_his_people(monkeypatch):
    st = _state()
    st.story = True
    b = _band(st, 1, 1, 60)
    chiefs.ensure(st)
    b.leader.born = st.clock.year - 47
    monkeypatch.setattr(chiefs, "_death_risk", lambda _st, person: 1.0 if person is b.leader else 0.0)
    before = _all_ages(b)
    chiefs._deaths(st)
    after = _all_ages(b)
    gone = [i for i, (x, y) in enumerate(zip(before, after)) if x != y]
    assert b.population == 59 and len(gone) == 1 and abs(gone[0] % population.AGES - 47) <= 3
    # Tue a la bataille : il est deja parmi les morts comptes ; renverse par
    # les siens : un mort de plus.
    chiefs.leader_dies(st, b, "au combat", counted=True)
    assert b.population == 59
    chiefs.leader_dies(st, b, "renversé par les siens")
    assert b.population == 58
    # Le dernier d'une bande ne meurt pas ainsi.
    last = _band(st, 2, 1, 1, 24)
    assert population.die_at(last, 47) == 0 and last.population == 1


def test_famine_takes_the_weak_first_and_combat_only_men():
    b = Band(1, 1, offset_to_axial(3, 3), 500, 0.0)
    before = population.counts(b)
    population.kill(b, 100, population.FAMINE_WEIGHTS)
    after = population.counts(b)
    lost = {k: (before[k] - after[k]) / before[k] for k in population.CLASSES}
    assert lost["anciens"] > lost["enfants"] > lost["femmes"] and lost["enfants"] > lost["hommes"]
    c = population.counts(b)
    assert population.kill_fighters(b, 20) == 20
    d = population.counts(b)
    assert c["hommes"] - d["hommes"] == 20 and d["femmes"] == c["femmes"] and d["enfants"] == c["enfants"]


# --- le grenier : un village nourri ne se vide pas -------------------------------------


def test_a_fed_village_never_shrinks_from_its_brakes(monkeypatch):
    st = _state()
    vb, site = _village(st, 1, 1, pop=300)
    # Tout va mal, mais on mange : instable, entasse, le grenier juste vide.
    monkeypatch.setattr(villages, "food_low", lambda *_a: (4, 0.0))
    monkeypatch.setattr(villages, "stability", lambda *_a, **_k: 0.0)
    monkeypatch.setattr(villages, "crowd_share", lambda *_a, **_k: 0.5)
    assert villages.crowd_growth(st, site, vb) == villages.CROWD_GROWTH_MIN, "bien trop de monde"
    assert villages.growth_mult(st, vb) == pytest.approx(villages.BIRTH_KEEP)
    assert 0.0 <= villages.year_growth(st, vb) < 0.8
    # Il ne mangera plus : la, il se vide.
    monkeypatch.setattr(villages, "food_low", lambda *_a: (4, -9.0))
    assert villages.year_growth(st, vb) < -1.0


def test_a_short_granary_slows_births_without_emptying_the_village(monkeypatch):
    st = _state()
    vb, site = _village(st, 1, 1, pop=200)
    seen = {}
    for margin in (16.0, 13.0, 6.0, 3.0, 0.0, -3.0, -6.0, -20.0):
        monkeypatch.setattr(villages, "food_low", lambda *_a, m=margin: (4, m))
        seen[margin] = villages.granary_growth(st, vb)
    assert seen[16.0] == seen[villages.BIRTH_FULL_WEEKS] == 1.0 and seen[0.0] == villages.FOOD_LOW_GROWTH
    assert 1.0 > seen[6.0] > seen[3.0] > seen[0.0] > seen[-3.0] > seen[-6.0] == seen[-20.0] == 0.0
    # Un grenier juste vide a la recolte : le village grandit encore.
    monkeypatch.setattr(villages, "food_low", lambda *_a: (4, 0.0))
    assert villages.year_growth(st, vb) > 0.5


# --- prevoir comme on fait -------------------------------------------------------------


def test_the_forecast_and_the_month_use_one_rule():
    st = _state()
    b = _band(st, 1, 1, 200)
    # La prevision (bands), l'ecran (year_growth) et le mois lisent ceci.
    assert systems.total(systems.BIRTHS, st, b) == villages.births_due(st, b)
    born = dead = 0
    due = villages.births_due(st, b)
    dying = population.deaths_due(b)
    for k in range(3000):
        c = copy.copy(b)
        s2 = copy.copy(st)
        s2.bands, s2.rng = {1: c}, random.Random(k)
        population.monthly(s2)
        dead += 200 - c.population
        n = c.population
        update_population(s2)
        born += c.population - n
    assert dead / 3000 == pytest.approx(dying, rel=0.1)
    assert born / 3000 == pytest.approx(due, rel=0.1)
    assert not b.males, "la bande du jeu n'a pas bouge"


# --- le compte de l'annee ---------------------------------------------------------------


def test_the_year_is_counted_and_told_in_one_line():
    line = population.year_line
    # Un compte qui ne dit pas l'age des morts (une vieille partie) : « autres ».
    assert line((14, 9, 2, 4, 0)) == "14 nés, 9 morts (2 de faim, 7 autres), 4 arrivés"
    assert line((1, 1, 1, 1, 1)) == "1 né, 1 mort de faim, 1 arrivé, 1 parti"
    assert line((0, 3, 0, 0, 0)) == "3 morts"
    assert line((0, 0, 0, 0, 0)) == ""
    # LES CAUSES, seulement celles qui ont tue ; un clan entier, a part des
    # familles ; pourquoi personne ne vient (2026-12-21, le testeur : « 35
    # morts (24 de faim) », et onze morts sans cause ; « 178 partis »).
    full = (12, 35, 24, 0, 40, 6, 2, 1, 1, 38)
    assert line(full) == "12 nés, 35 morts (24 de faim, 6 de fièvre, 2 au combat, 3 autres), 2 partis, 1 clan parti (38 personnes)"
    assert line((3, 0, 0, 0, 0), "la faim les retient") == "3 nés, aucune famille n'arrive (la faim les retient)"
    assert line((3, 0, 0, 2, 0), "la faim les retient") == "3 nés, 2 arrivés"


def test_those_who_die_in_peace_have_a_name():
    """Le deuxieme testeur (2026-12-21) : « 11 de leur belle mort » melangeait
    les nouveau-nes, les adultes et les vieux ; il a cru que personne ne mourait
    petit. Quatre causes au plus, et la somme est toujours le nombre des morts."""
    line = population.year_line
    row = [14, 11, 2, 0, 0, 0, 0, 0, 0, 0, 6, 2, 1]
    assert line(row) == "14 nés, 11 morts (2 de faim, 6 enfants, 2 de maladie, 1 de vieillesse)"
    assert line([0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0]) == "1 enfant mort"
    assert line([0, 2, 0, 0, 0, 0, 0, 0, 0, 0, 2, 0, 0]) == "2 enfants morts"
    assert line([0, 3, 0, 0, 0, 0, 0, 0, 0, 0, 1, 2, 0]) == "3 morts (1 enfant, 2 de maladie)"
    crowded = [0, 40, 1, 0, 0, 9, 3, 2, 0, 0, 12, 8, 5]
    got = population.death_causes(crowded)
    assert got == [(1, "de faim"), (9, "de fièvre"), (12, "enfants"), (18, "autres")]
    # Une vraie population, vingt mois : chacun est compte a son age.
    st = _state()
    b = _band(st, 1, 1, 400)
    for k in range(20):
        population.monthly(st)
        st.tick_count += 1
    row = population.year_row(st, 1)
    assert row[population.DEAD] == row[population.YOUNG] + row[population.ILL] + row[population.OLD] == 400 - b.population
    assert row[population.YOUNG] and row[population.ILL] and row[population.OLD]
    assert row[population.YOUNG] > row[population.ILL], "les petits meurent le plus"
    # Le chef qui meurt compte a son age, avec les mots du journal.
    before = population.year_row(st, 1)[population.OLD]
    population.die_at(b, 64)
    assert population.year_row(st, 1)[population.OLD] == before + 1


def test_every_death_has_its_cause():
    st = _state()
    b = _band(st, 1, 1, 90)
    army = _band(st, 2, 1, 20, 24, kind="armee")
    army.units = [["guerriers", 20, 0]]
    population.kill(b, 4, why=population.SICK)
    population.kill_fighters(b, 2, population.MISHAP)
    population.kill_fighters(army, 3)
    population.wound(army, 4)
    population.lose_wounded(army, 1)
    population.kill(b, 5)
    row = population.year_row(st, 1)
    assert [row[k] for k in (population.DEAD, population.SICK, population.MISHAP, population.FOUGHT)] == [15, 4, 2, 4]


def test_a_clan_that_leaves_is_a_clan_not_families():
    st = _state()
    b, c = _band(st, 1, 1, 90), _band(st, 2, 1, 40, 22)
    st.tribes[2] = Tribe(2, "Sannar", 10, False)
    population.sweep(st)
    population.grow(c, 3)
    population.leave(b, 2)
    population.change_people(st, c, 2)
    assert population.year_line(population.year_row(st, 1)) == "3 nés, 2 partis, 1 clan parti (43 personnes)"
    row = population.year_row(st, 2)
    assert row[population.CAME] == 43 and c.tribe_id == 2 and c.apart == st.tick_count
    year = population.year_of(st, 1)
    assert year[0] - year[1] + year[3] - year[4] == b.population - 130


def test_those_who_camp_away_have_neither_left_nor_arrived():
    """Le testeur : la fievre, « 10 partis » puis « 10 arrives »."""
    st = _state()
    b = _band(st, 1, 1, 100)
    population.sweep(st)
    st.tick_count += 4
    ages = population.people(b)
    assert population.camp_out(b, 20, st.tick_count + 8) == 20
    assert b.population == 80 and population.camped(b) == 20
    assert population.year_of(st, 1) == (0, 0, 0, 0, 0)
    chiefs.ensure(st)
    acc = next(a for a in render._hud_accounts(st) if a["key"] == "gens")
    assert acc["value"] == "100" and "20 au loin" in acc["tip"][0][0]
    # Sauves et relus, ils vieillissent et reviennent, les memes.
    loaded, _v = loads_game(dumps_game(st), st.world)
    assert population.camped(loaded.bands[1]) == 20 and loaded.bands[1].away_until == b.away_until
    population.sweep(st)
    assert population.camp_back(b) == 20 and b.population == 100 and not b.away
    assert [population.together(x, []) for x in population.people(b)] == [list(x)[: len(y)] for x, y in zip(ages, population.people(b))]
    assert population.year_of(st, 1) == (0, 0, 0, 0, 0)


def test_the_year_adds_up_to_what_the_people_gained():
    st = _state()
    b, c = _band(st, 1, 1, 90), _band(st, 2, 1, 40, 22)
    population.sweep(st)
    start = 130
    population.grow(b, 6)
    population.kill(c, 3)
    population.record_famine(c, st.tick_count, 3)
    population.add(b, 5, "familles")
    population.leave(b, 2)
    assert population.year_of(st, 1) == (6, 3, 3, 5, 2)
    population.sweep(st)
    assert population.year_of(st, 1) == (6, 3, 3, 5, 2) and not b.tally
    # Un clan prend son independance, un autre arrive : le total reste juste.
    st.tick_count += 4
    st.tribes.setdefault(2, Tribe(2, "Sannar", 10, False))
    population.change_people(st, c, 2)
    now = population.year_of(st, 1)
    assert now[0] - now[1] + now[3] - now[4] == b.population - start and now[4] == 2 + 37
    # Une bande disparue laisse son compte a son peuple.
    d = _band(st, 3, 1, 4, 24)
    population.kill(d, 4)
    population.bury(st, d)
    del st.bands[3]
    now = population.year_of(st, 1)
    assert now[0] - now[1] + now[3] - now[4] == b.population - start
    # Au bout d'un an, l'ancien s'en va.
    for _ in range(14):
        population.sweep(st)
        st.tick_count += 4
    assert population.year_of(st, 1) == (0, 0, 0, 0, 0)


def test_the_bar_tells_the_year_and_ordinary_lives_make_no_news(monkeypatch):
    st = _state()
    st.story = True
    b = _band(st, 1, 1, 90)
    chiefs.ensure(st)
    population.grow(b, 14)
    population.kill(b, 9)
    population.record_famine(b, st.tick_count, 2)
    population.add(b, 4, "familles")
    acc = next(a for a in render._hud_accounts(st) if a["key"] == "gens")
    assert acc["value"] == str(b.population) == "99" and acc["trend"] == 1
    lines = [row[0] for row in acc["tip"]]
    assert lines == ["Vos gens : 99, 9 de plus depuis le début", "14 nés, 9 morts (2 de faim, 7 autres), 4 arrivés"]
    news = len(st.log.entries)
    for _ in range(26):
        population.monthly(st)
        update_population(st)
        population.sweep(st)
        st.tick_count += 4
    assert len(st.log.entries) == news, "ni nouvelle, ni Journal, pour une vie ordinaire"
    acc = next(a for a in render._hud_accounts(st) if a["key"] == "gens")
    assert "en un an" in acc["tip"][0][0]


def test_an_old_game_says_its_count_starts_today():
    """Le testeur : une partie de l'an 48 disait « Aucune naissance, aucun
    mort » comme un fait."""
    st = _state()
    b = _band(st, 1, 1, 90)
    chiefs.ensure(st)
    st.tick_count = 52 * 48
    tip = lambda: [row[0] for row in next(a for a in render._hud_accounts(st) if a["key"] == "gens")["tip"]]  # noqa: E731
    # Et ce qu'attend la regle, en nombres (2026-12-21, le troisieme testeur).
    assert tip()[:2] == ["Vos gens : 90", "Naissances et morts : comptées depuis l'ouverture de cette partie."]
    assert tip()[2].startswith("Attendu en un an, sans famine : environ ")
    population.grow(b, 2)
    assert tip()[:2] == ["Vos gens : 92, 2 de plus ce mois-ci", "2 nés"]


# --- la partie : dix ans, la sauvegarde, deux machines -----------------------------------


def _check_world(st) -> None:
    for b in st.bands.values():
        if b.males or b.females:
            _written(b)
        if b.kind == "armee":
            assert not any(b.females) and sum(u[1] for u in b.units) == b.population
    for tid in st.tribes:
        year = population.year_of(st, tid)
        assert all(n >= 0 for n in year) and year[2] <= year[1], (tid, year)


@pytest.mark.slow
def test_ten_years_of_a_real_game_keep_the_ages_right_and_save_them():
    st = new_game(_default_world(), setup={"seed": 5})
    twin = None
    for week in range(520):
        if week == 260:
            # Une autre machine ouvre la partie sauvee et continue la sienne,
            # sur SON monde (le meme monde pour les deux : chacune cueillait
            # deux fois la terre, 2026-12-21).
            twin, _v = loads_game(dumps_game(st), _default_world())
        tick(st)
        assert not st.last_error, st.last_error
        if week % 13 == 0:
            _check_world(st)
    _check_world(st)
    for week in range(260):
        tick(twin)
    ages = lambda s: {b.id: (b.males, b.females, b.population, b.wounded, b.tally) for b in s.bands.values()}  # noqa: E731
    assert ages(twin) == ages(st)
    assert {t.id: t.vital for t in twin.tribes.values()} == {t.id: t.vital for t in st.tribes.values()}


def test_an_old_save_opens_with_an_ordinary_pyramid_and_keeps_its_adults():
    """2026-12-21, le troisieme testeur : les classes d'une vieille partie (55 %
    d'enfants partout, un modele ou ils s'entassaient), lues comme des ages,
    laissaient 16 meres pour 100 gens : 0 a 3 naissances par an pour un village
    de 200. Elle s'ouvre avec la structure ordinaire ; l'equilibre de ses adultes
    reste (une guerre qui a pris les hommes se voit). Une troupe garde ses classes."""
    st = _state()
    b, plain = _band(st, 1, 1, 200), _band(st, 2, 1, 50, 22)
    army = _band(st, 3, 1, 20, 24, kind="armee")
    army.units = [["guerriers", 20, 0]]
    widows = _band(st, 4, 1, 100, 26)
    raw = json.loads(dumps_game(st))
    for row in raw["bands"]:
        for key in ("males", "females", "tally"):
            row.pop(key, None)
        row["growth_acc"] = 0.4
        row["demo"] = {}
        if row["id"] == 1:
            row["demo"] = {"enfants": 0.55, "hommes": 0.18, "femmes": 0.20, "anciens": 0.07}
            row["wounded"] = 3
        if row["id"] == 3:
            row["demo"] = {"hommes": 1.0}
        if row["id"] == 4:
            row["demo"] = {"enfants": 0.5, "hommes": 0.05, "femmes": 0.40, "anciens": 0.05}
    for row in raw["tribes"]:
        for key in ("vital", "counted", "tally"):
            row.pop(key, None)
    text = json.dumps(raw)
    old, _v = loads_game(text, st.world)
    again, _v = loads_game(text, st.world)
    lb = old.bands[1]
    _written(lb)
    c = population.counts(lb)
    m, f = population.ordinary(200)
    usual = {"enfants": sum(m[:15]) + sum(f[:15]), "anciens": sum(m[60:]) + sum(f[60:]), "hommes": sum(m[15:60]), "femmes": sum(f[15:60])}
    assert lb.population == 200 and lb.wounded == 3
    assert c["enfants"] == usual["enfants"] and c["anciens"] == usual["anciens"], "la structure ordinaire, pas 55 % d'enfants"
    assert c["hommes"] + c["femmes"] == usual["hommes"] + usual["femmes"]
    assert abs(c["hommes"] / (c["hommes"] + c["femmes"]) - 18 / 38) < 0.01, "l'équilibre de ses adultes"
    assert population.mothers(lb) >= 0.2 * lb.population, "des meres comme ailleurs"
    kids = [m + f for m, f in zip(lb.males[:15], lb.females[:15])]
    assert min(kids[1:]) >= 4, "repartis de 1 à 14 ans"
    assert (lb.males, lb.females) == (again.bands[1].males, again.bands[1].females), "sans tirage"
    assert not old.bands[2].males and population.counts(old.bands[2]) == population.counts(plain)
    assert population.fit_men(old.bands[3]) == 20 and population.counts(old.bands[3])["enfants"] == 0, "une troupe : ses classes"
    w = population.counts(old.bands[4])
    assert w["hommes"] < w["femmes"] // 5, "la guerre a pris les hommes : cela reste"
    tick(old)
    assert not old.last_error


def test_ages_are_saved_and_come_back():
    st = _state()
    b = _band(st, 1, 1, 100)
    population.grow(b, 10)
    population.sweep(st)
    population.grow(b, 2)
    loaded, _v = loads_game(dumps_game(st), st.world)
    lb = loaded.bands[1]
    assert (lb.males, lb.females, lb.population, lb.tally) == (b.males, b.females, 112, b.tally)
    assert population.year_of(loaded, 1) == population.year_of(st, 1) == (12, 0, 0, 0, 0)


def test_the_companies_follow_the_men():
    st = _state()
    vb, site = _village(st, 1, 1, pop=160)
    army = troupes.raise_army(st, 1, troupes.LEVY_SHARE["masse"])
    n = army.population
    population.wound(army, 2)
    assert population.kill_fighters(army, 3) == 3
    assert army.population == n - 3 == sum(u[1] for u in army.units) == sum(army.males)
    assert population.lose_wounded(army, 2) == 2 and army.wounded == 0
    assert sum(u[1] for u in units.normalize(army)) == army.population
