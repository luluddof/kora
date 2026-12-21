"""LES FAMILLES DU PAYS (familles.py ; la spec 2026-12-21, les
generations) : une reserve finie, qui ne perd ni n'invente personne ; qui
attire, et ce qui retient ; le partage ; la sauvegarde ; les textes."""

import json

import pytest

from src.kora import battle, chiefdom, chiefs, diplo, events, familles, guerre, nouvelles, persist, planets, points, population, sim, sites, systems, tech, villages
from src.kora.clock import Clock
from src.kora.gamestate import GameState
from src.kora.session import sync_digest
from src.kora.types import Band, Terrain, Tribe
from src.kora.world import make_filled_world, offset_to_axial


def _state(places_=((30, 15),), pop=40, weeks=12, width=120, height=60, tribes=None, order=1):
    """Des bandes nourries sur une grande vallee, chacune son peuple."""
    world = make_filled_world(width, height, Terrain.VALLEE, wrap_x=True)
    n = len(places_)
    know = set(tech.START_KNOWLEDGE) | {"huttes", "semis", "sedentarite"}
    peoples = {t: Tribe(t, f"Peuple {t}", 30, t == 1, knowledge=set(know), culture="joueur") for t in range(1, (tribes or n) + 1)}
    bands = {}
    for i in list(range(n))[::order]:
        tid = i + 1 if tribes is None else 1
        bands[i + 1] = Band(i + 1, tid, offset_to_axial(*places_[i]), pop, float(pop * weeks))
    st = GameState(world=world, clock=Clock(), tribes=peoples, bands=bands, next_band_id=n + 1)
    world.fill_season(st.clock.season())
    chiefs.ensure(st)
    familles.create(st)
    return st


def _all(st) -> int:
    """Tout le monde : les peuples et le pays."""
    return sum(b.population for b in st.bands.values()) + sum(st.familles.gens)


def _months(st, n: int, fed=12) -> None:
    for _ in range(n):
        for b in st.bands.values():
            b.stock = float(b.population * fed)
        st.tick_count += 4
        familles.monthly(st)


def _village(pop=60):
    st = _state(pop=pop)
    assert sites.make_camp(st, 1) is not None
    site = villages.found(st, 1)
    assert site is not None
    band = st.bands[1]
    band.stock = 40.0 * pop
    site.data.buildings["huttes"] = 40
    return st, site, band


# --- la reserve ------------------------------------------------------------------------


def test_a_planet_carries_some_twelve_thousand_people():
    """Le contrat : 12 000 gens sur la planete, dans des foyers separes."""
    world = planets.load(planets.default_id())
    homes = familles._settle(world)
    assert 10_000 <= sum(p for _u, _v, p in homes) <= 14_000
    assert 150 <= len(homes) <= 500
    assert all(isinstance(x, int) for home in homes for x in home)
    index = familles._Index(world, homes)
    for k in range(0, len(homes), 7):
        u, v, _p = homes[k]
        for j in index.near((u, v)):
            if j != k:
                assert points.length(world, (u, v), homes[j][:2]) > (familles.APART - 1) * points.FINE
        assert world.passable(points.cell_of(world, u, v))


def test_the_sea_keeps_families_apart():
    world = make_filled_world(120, 40, Terrain.VALLEE, wrap_x=False)
    for row in world._terrains:
        for col in range(56, 64):
            row[col] = Terrain.EAU
    index = familles._Index(world, familles._settle(world))
    west = index.near(points.center(offset_to_axial(50, 20)))
    assert west and all(index.lieux[k][0] < 56 * 2 * points.FINE for k in west)
    assert index.near(points.center(offset_to_axial(70, 20)))


def test_the_reserve_starts_with_what_the_land_bears_less_who_is_there():
    st = _state()
    empty = _state(places_=())
    porte = sum(p for _u, _v, p in st.familles.lieux)
    assert sum(empty.familles.gens) == porte
    assert porte - 40 - len(st.familles.gens) <= sum(st.familles.gens) <= porte - 40 + len(st.familles.gens)
    crowd = _state(pop=5000)
    near = familles._index(crowd).near(points.point_of(crowd.world, crowd.bands[1]))
    assert near and all(crowd.familles.gens[k] == 0 for k in near), "là où un grand peuple vit, il ne reste personne"


def test_nobody_is_lost_nor_invented(monkeypatch):
    """Ce qui arrive sort du pays, au compte pres ; vide, plus personne."""
    monkeypatch.setattr(familles, "REGROW", 0)
    st = _state(places_=((30, 15), (40, 20), (90, 40)))
    start = _all(st)
    folk = sum(st.familles.gens)
    for _ in range(26):
        _months(st, 1)
        assert _all(st) == start and min(st.familles.gens) >= 0
    assert sum(st.familles.gens) < folk
    _months(st, 13 * 120)
    assert _all(st) == start
    for b in st.bands.values():
        assert familles.around(st, b) <= 1, "le pays s'est vide"
        had = b.population
        _months(st, 6)
        assert b.population == had
        assert "plus personne" in familles.line(st, b)


def test_a_whole_game_never_makes_people_out_of_nothing(monkeypatch):
    """La vraie semaine du monde, sans une naissance : peuples et pays ensemble
    ne font que baisser (les morts)."""
    for name in ("BIRTHS_NOMAD", "BIRTHS_VILLAGE"):
        monkeypatch.setattr(population, name, 0.0)
    monkeypatch.setattr(familles, "REGROW", 0)
    st = sim.new_game(make_filled_world(120, 60, Terrain.VALLEE, wrap_x=True))
    before = _all(st)
    first = sum(st.familles.gens)
    for _ in range(80):
        sim.tick(st)
        st.clock.paused = False
        assert st.last_error is None, st.last_trace
        now = _all(st)
        assert now <= before, st.tick_count
        before = now
    assert sum(st.familles.gens) < first, "des familles sont venues"


def test_the_country_grows_back_slowly_up_to_what_it_bears():
    st = _state(places_=())
    porte = [p for _u, _v, p in st.familles.lieux]
    st.familles.gens = [0] * len(porte)
    _months(st, 13 * 10)
    grown, total = sum(st.familles.gens), sum(porte)
    assert 0.035 * total <= grown <= 0.055 * total, "0,5 % par an"
    _months(st, 13 * 250)
    assert st.familles.gens == porte, "et jamais plus"
    st.bands[1] = Band(1, 1, offset_to_axial(30, 15), 4000, 0.0)
    st.familles.gens = [0] * len(porte)
    _months(st, 13 * 10, fed=0)
    near = familles._index(st).near(points.point_of(st.world, st.bands[1]))
    assert all(st.familles.gens[k] == 0 for k in near), "un grand peuple y vit : la terre ne porte plus rien"


# --- qui attire, ce qui retient -----------------------------------------------------------


def _year(st, bid=1) -> int:
    had = st.bands[bid].population
    _months(st, 13)
    return st.bands[bid].population - had


def test_a_fed_camp_grows_by_twelve_percent_a_nomad_band_by_half():
    camp = _state(pop=200)
    assert sites.make_camp(camp, 1) is not None
    camp.familles.gens = [4000] * len(camp.familles.gens)
    band = _state(pop=200)
    band.familles.gens = [4000] * len(band.familles.gens)
    a, b = _year(camp), _year(band)
    assert 20 <= a <= 31 and 8 <= b <= 17, (a, b)


def test_families_come_whole_with_both_sexes():
    st = _state(pop=100)
    was = population.counts(st.bands[1])
    _months(st, 13 * 4)
    now = population.counts(st.bands[1])
    more = {c: now[c] - was[c] for c in population.CLASSES}
    assert more["hommes"] >= 4 and more["femmes"] >= 4 and more["enfants"] >= 4 and abs(more["anciens"]) <= 1, more
    assert abs(more["hommes"] - more["femmes"]) <= 1


def test_what_holds_them_back():
    st, site, band = _village(pop=120)
    assert familles.holds(st, band) == ""
    assert "par an" in familles.line(st, band)
    band.famine_tick = st.tick_count - 3
    assert familles.holds(st, band) == familles.HUNGER and _year_kept(st, band)
    band.famine_tick = -1000
    site.data.siege = 2
    assert familles.holds(st, band) == familles.WAR
    site.data.siege = 0
    site.data.buildings["huttes"] = 0
    assert familles.holds(st, band) == familles.ROOFS and "les toits manquent" in familles.line(st, band)
    site.data.buildings["huttes"] = 40
    band.stock = 0.0
    assert familles.holds(st, band) == familles.HUNGER


def _year_kept(st, band) -> bool:
    """Une annee ou rien ne vient (la semaine ne passe pas : la meme raison) ;
    ce qui attend a la porte ne s'entasse pas."""
    had = band.population
    for _ in range(13):
        familles.monthly(st)
    assert band.coming <= familles.FAMILY * 1000
    return band.population == had


def test_an_unruly_village_keeps_nobody(monkeypatch):
    st, site, band = _village()
    monkeypatch.setattr(villages, "stability", lambda *_a: 12.0)
    assert familles.holds(st, band) == familles.UNREST and _year_kept(st, band)


def test_war_and_hunger_stop_a_band_and_only_that_one():
    st = _state(places_=((30, 15), (40, 15), (50, 15)))
    st.tribes[2].knowledge.add("diplomatie")
    diplo.of(st).contacts.add((1, 2))
    guerre.declare_war(st, 1, 2)
    assert familles.at_war(st) == {1, 2}
    st.bands[3].famine_tick = 0
    had = [st.bands[i].population for i in (1, 2, 3)]
    _months(st, 5)
    assert [st.bands[i].population for i in (1, 2, 3)] == had
    assert "la guerre" in familles.line(st, st.bands[1]) and "la faim" in familles.line(st, st.bands[3])
    st.bands[3].famine_tick = -1000
    assert familles.holds(st, st.bands[3]) == ""


def test_an_army_calls_nobody():
    st = _state()
    st.bands[1].kind = "armee"
    had = st.bands[1].population
    _months(st, 26)
    assert st.bands[1].population == had and familles.line(st, st.bands[1]) == ""


# --- le partage ------------------------------------------------------------------------------


def test_two_peoples_share_a_small_country_evenly():
    """Deux bandes au meme lieu, un pays trop petit pour elles : la meme part,
    quel que soit leur numero et l'ordre ou elles sont rangees."""
    ends = []
    for order in (1, -1):
        st = _state(places_=((30, 15), (30, 15)), pop=300, order=order)
        st.familles.gens = [20 if g else 0 for g in st.familles.gens]
        familles.monthly(st)
        a, b = st.bands[1], st.bands[2]
        assert a.coming == b.coming > 0 or abs((a.coming + 1000 * a.population) - (b.coming + 1000 * b.population)) == 0
        _months(st, 13 * 12)
        ends.append([(st.bands[i].population, st.bands[i].coming) for i in (1, 2)] + st.familles.gens)
    assert ends[0] == ends[1], "l'ordre du tableau ne compte pas"


def test_the_last_families_do_not_always_go_to_the_first_people():
    first = []
    for seed in range(40):
        st = _state(places_=((30, 15), (30, 15)))
        st.tick_count = 4000 + 4 * seed
        near = familles._index(st).near(points.point_of(st.world, st.bands[1]))
        st.familles.gens = [0] * len(st.familles.gens)
        st.familles.gens[near[0]] = 2
        for i in (1, 2):
            st.bands[i].coming = 9000
        familles.monthly(st)
        first.append([st.bands[i].population for i in (1, 2)].index(42))
    assert 8 <= sum(first) <= 32, "au sort, pas au plus petit numéro"


def test_a_country_gives_at_most_a_quarter_of_its_people_a_year(monkeypatch):
    monkeypatch.setattr(familles, "REGROW", 0)
    st = _state(places_=((30, 15), (30, 15), (31, 15)), pop=3000)
    st.familles.gens = [100] * len(st.familles.gens)
    near = familles._index(st).near(points.point_of(st.world, st.bands[1]))
    before = sum(st.familles.gens[k] for k in near)
    _months(st, 13)
    gone = before - sum(st.familles.gens[k] for k in near)
    assert 0.17 * before <= gone <= 0.27 * before, (gone, before)


def test_splitting_does_not_bring_more_people(monkeypatch):
    """Dix bandes de 20 ne recoivent pas plus qu'une de 200 (en moyenne)."""
    monkeypatch.setattr(familles, "REGROW", 0)
    got = {}
    for n in (1, 10):
        st = _state(places_=((30, 15),) * n, pop=200 // n, tribes=1)
        st.familles.gens = [3000] * len(st.familles.gens)
        had = sum(b.population for b in st.bands.values())
        _months(st, 13 * 6)
        got[n] = sum(b.population for b in st.bands.values()) - had
    assert abs(got[1] - got[10]) <= 0.25 * got[1], got


# --- ceux qui partent, ceux qui arrivent -------------------------------------------------------


def test_who_leaves_goes_to_the_country():
    st, site, band = _village(pop=100)
    all_, folk = _all(st), sum(st.familles.gens)
    fam = {"id": 1, "village": site.id, "name": "Ourak", "favour": 0.0}
    st.tribes[1].families = [fam]
    chiefdom._family_leaves(st, st.tribes[1], fam)
    assert band.population == 92 and sum(st.familles.gens) == folk + 8 and _all(st) == all_


def test_an_unruly_village_at_its_cap_sends_them_to_the_country(monkeypatch):
    st, site, band = _village(pop=100)
    monkeypatch.setattr(villages, "stability", lambda *_a: 0.0)
    monkeypatch.setattr(villages, "civ_band_count", lambda *_a: 99)
    all_ = _all(st)
    for _ in range(30):
        villages._unrest(st, site, band)
        if band.population < 100:
            break
    assert band.population < 100 and _all(st) == all_
    assert any("se dispersent" in e.text for e in st.log.entries)


def test_the_survivors_of_a_lost_band_live_in_the_country(monkeypatch):
    """Une bande aneantie loin des siens : ses morts sont morts, ses survivants
    vont au pays."""
    st = _state(places_=((30, 15), (30, 15)), pop=60)
    st.bands[2].population = 9
    dead = []
    for name in ("kill", "kill_fighters", "lose_wounded"):
        real = getattr(population, name)
        monkeypatch.setattr(population, name, lambda *a, _f=real, **k: dead.append(_f(*a, **k)) or dead[-1])
    monkeypatch.setattr(battle, "WIPE_MIN", 9)
    all_ = _all(st)
    battle.fight(st, st.bands[1], st.bands[2], st.bands[1].position)
    assert st.bands[2].population == 0
    assert _all(st) == all_ - sum(dead)


def test_events_take_their_people_from_the_country():
    st = _state()
    band = st.bands[1]
    all_ = _all(st)
    assert familles.come(st, band, 6) == 6 and band.population == 46 and _all(st) == all_
    c = population.counts(band)
    assert c["hommes"] >= 11 and c["femmes"] >= 12
    st.familles.gens = [0] * len(st.familles.gens)
    st.familles.gens[0] = 3
    assert familles.come(st, band, 6) <= 3 and min(st.familles.gens) >= 0
    st.familles.gens = [0] * len(st.familles.gens)
    assert familles.come(st, band, 6) == 0 and not familles.found(st, band, 4)


def test_a_wandering_family_needs_a_family():
    st = _state()
    st.story = True
    event = events.EVENTS["visiteurs"]
    inst = events.Instance(1, "visiteurs", 1, 1)
    assert events.conds_ok(st, inst, event.conds)
    st.familles.gens = [0] * len(st.familles.gens)
    assert not events.conds_ok(st, inst, event.conds)
    assert events.void_reason(st, inst, ("pop", 4, 7)) == "plus personne aux alentours"
    assert events.void_reason(st, inst, ("pop", -3, -1)) == ""


# --- la sauvegarde, les machines ---------------------------------------------------------------


def _game():
    return sim.new_game(make_filled_world(120, 60, Terrain.VALLEE, wrap_x=True))


def _play(st, weeks: int):
    for _ in range(weeks):
        sim.tick(st)
        st.clock.paused = False
        assert st.last_error is None, st.last_trace
    return st


def _reload(st, drop=False):
    data = json.loads(json.dumps(persist.game_to_json(st)))
    if drop:
        del data["familles"]
        for raw in data["bands"]:
            for key in ("coming", "came", "came_told"):
                raw.pop(key, None)
    world = make_filled_world(120, 60, Terrain.VALLEE, wrap_x=True)
    world.planet = st.world.planet
    return persist.game_from_json(data, world)[0]


def test_the_same_country_on_two_machines_and_after_a_save():
    a, b = _play(_game(), 30), _play(_game(), 30)
    assert a.familles.gens != _game().familles.gens
    assert sync_digest(a) == sync_digest(b)
    back = _reload(a)
    assert back.familles == a.familles
    # (Une reserve de vivres pleine est un entier dans la partie en cours, un
    # nombre a virgule relue : on compare les deux relues.)
    assert sync_digest(_reload(_play(back, 30))) == sync_digest(_reload(_play(a, 30))), "la suite est la même"


def test_an_old_game_gets_its_country():
    st = _play(_game(), 20)
    a, b = _reload(st, drop=True), _reload(st, drop=True)
    assert a.familles == b.familles and sync_digest(a) == sync_digest(b)
    assert a.familles.lieux == st.familles.lieux and sum(a.familles.gens) > 0
    assert sum(a.familles.gens) <= sum(p for _u, _v, p in a.familles.lieux)
    _play(a, 8)


def test_a_failed_week_gives_the_families_back(monkeypatch):
    st = _play(_game(), 3)
    was = familles.copy(st.familles)
    real = systems.run_steps

    def broken(path, *args):
        yield from real(path, *args)
        if path == "familles.monthly":
            st.familles.gens[0] += 500
            raise RuntimeError("panne")

    monkeypatch.setattr(systems, "run_steps", broken)
    sim.tick(st)
    assert st.last_error and st.familles == was


def test_a_state_made_by_hand_has_no_country():
    st = _state()
    st.familles = None
    band = st.bands[1]
    familles.monthly(st)
    assert familles.line(st, band) == "" and familles.coming(st, band) == 0
    assert familles.leave(st, band, 5) == 5 and band.population == 35
    assert familles.come(st, band, 4) == 4 and band.population == 39
    assert _reload(st).familles is None


# --- ce que l'ecran dit ----------------------------------------------------------------------------


def test_the_ground_bubble_says_the_families_and_stays_short():
    st = _game()
    band = st.bands[1]
    info = sim.hex_inspect(st, band.position)
    n = familles.count(st.familles.gens[familles._index(st).nearest(points.center(band.position))])
    assert n > 0 and f"Familles du pays : {n}" in sim.inspect_lines(info)
    rows = sim.hover_lines(info)
    assert len(rows) <= 3 and rows[-1] == f"Familles du pays : {n}"
    st.familles.gens = [0] * len(st.familles.gens)
    info = sim.hex_inspect(st, band.position)
    assert "Familles du pays : plus personne" in sim.inspect_lines(info)
    assert not any("Familles" in row for row in sim.hover_lines(info)), "rien a dire : rien dans la bulle courte"


def test_out_of_sight_one_knows_the_land_not_the_people():
    st = _game()
    from src.kora.vision import is_visible, vision_of

    far = next(h for h in (offset_to_axial(c, 30) for c in range(120)) if not is_visible(st, h, 1))
    assert sim.hex_inspect(st, far) is None, "jamais vu : rien"
    vision_of(st, 1).explored.add(far)
    k = familles._index(st).nearest(points.center(far))
    st.familles.gens[k] = 0
    line = next(row for row in sim.inspect_lines(sim.hex_inspect(st, far)) if row.startswith("Familles"))
    assert "environ" in line, line


def test_the_sea_says_nothing():
    world = make_filled_world(200, 60, Terrain.EAU, wrap_x=False)
    for row in world._terrains:
        row[0:20] = [Terrain.VALLEE] * 20
    st = GameState(world=world, clock=Clock(), tribes={}, bands={})
    familles.create(st)
    # Au large, et tout pres de la cote (joue : « Eau, Familles du pays : 20 »).
    for col in (150, 40, 21):
        assert familles.here(st, offset_to_axial(col, 30), True)[0] == -1, col
    assert familles.here(st, offset_to_axial(10, 30), True)[0] > 0


def test_the_journal_tells_a_notable_group_once_a_season():
    st = _state(places_=((30, 15), (90, 40)), pop=60)
    st.familles.gens = [2000] * len(st.familles.gens)
    _months(st, 13 * 8)
    said = [e for e in st.log.entries if "familles du pays" in e.text]
    assert 1 <= len(said) <= 8, [e.text for e in said]
    assert all(e.text.startswith("Des familles du pays ont rejoint ") for e in said)
    # Un total de plusieurs mois le dit (le testeur : « 19 personnes d'un coup »).
    assert all(e.text.endswith((" mois.", " en un an.")) for e in said), [e.text for e in said]
    assert not any("Peuple 2" in e.text for e in said), "celles des autres ne le regardent pas"
    for e in said:
        assert nouvelles.verdict(e.text) == nouvelles.JOURNAL, "jamais de nouvelle à l'écran"
    assert st.bands[2].came_told > 0


def test_the_lines_are_short_and_in_words():
    st, site, band = _village()
    line = familles.line(st, band)
    assert line.startswith("Familles à portée : ") and "par an" in line and len(line) <= 48
    for why in (familles.HUNGER, familles.WAR, familles.ROOFS, familles.UNREST):
        assert len(f"Familles à portée : 120 · {why}") <= 48


@pytest.mark.parametrize("n", [1, 2, 3, 5, 8, 13])
def test_a_group_always_has_adults_of_both_sexes(n):
    st = _state(pop=300)
    st.familles.gens = [40] * len(st.familles.gens)
    was = population.counts(st.bands[1])
    assert familles.come(st, st.bands[1], n) == n
    now = population.counts(st.bands[1])
    adults = now["hommes"] + now["femmes"] - was["hommes"] - was["femmes"]
    assert adults >= max(1, n // 2) - 1
