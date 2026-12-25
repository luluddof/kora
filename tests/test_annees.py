"""LES ANNEES D'UNE REGION (annees.py), LA FAIM QUI FAIT PARTIR, LE GRENIER
DU VILLAGE POUR SES CLANS, LES SECOURS A TEMPS (la spec 2026-12-21, la terre
et les annees)."""

import os
import re

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import json

import pytest

from src.kora import ai, annees, bands, chiefdom, chiefs, decisions, draws, events, familles, nouvelles, objectifs, orders, persist, planets, population, sim, sites, situations, systems, villages
from src.kora import log as gamelog
from src.kora.clock import Clock
from src.kora.gamestate import GameState
from src.kora.types import Band, Season, Terrain
from src.kora.world import MOVE_COST, make_filled_world, offset_to_axial
from test_hivers import _state as _camp_state, _winter
from test_ost_siege import _state as _village_state, _village

KINDS = (annees.TERRIBLE, annees.MAIGRE, annees.ORDINAIRE, annees.BONNE)


def _all_year(monkeypatch, k):
    """La meme annee partout, tous les ans."""
    monkeypatch.setattr(annees, "kind_in", lambda state, h, year: k)


@pytest.fixture(scope="module")
def planet():
    return planets.load(planets.default_id())


@pytest.fixture
def game(planet):
    st = GameState(world=planet, clock=Clock(), tribes={}, bands={})
    draws.set_seed(st, 23)
    planet.fill_season(st.clock.season())
    return st


def _small_game():
    return sim.new_game(make_filled_world(240, 120, Terrain.VALLEE, wrap_x=True), minor_peoples=0, setup={"seed": 5})


def _again(st):
    """La meme partie, sauvee puis rechargee."""
    text = json.dumps(persist.game_to_json(st))
    return persist.game_from_json(json.loads(text), None if st.world.width > 300 else st.world)[0]


def _lands(world, step=6):
    return [
        offset_to_axial(c, r) for r in range(2, world.height, step) for c in range(0, world.width, step)
        if MOVE_COST.get(world.terrain(offset_to_axial(c, r))) is not None
    ]


# --- 1. le champ : certain, d'une region, ni trop dur ni trop doux ----------------------------


def test_the_years_come_from_the_seed_alone(game):
    """Meme graine, meme monde ; rien d'autre n'y entre : ni l'ordre des
    questions, ni un tirage, ni ce qui est garde en memoire."""
    lands = _lands(game.world, 9)
    rng, story = game.rng.getstate(), game.story_rng.getstate()
    first = [annees.kind_in(game, h, 7) for h in lands]
    game.world.__dict__.pop("_annees", None)
    for y in range(20, 26):
        annees.kind_in(game, lands[0], y)
    assert [annees.kind_in(game, h, 7) for h in reversed(lands)] == first[::-1]
    assert (game.rng.getstate(), game.story_rng.getstate()) == (rng, story)
    assert first != [annees.kind_in(game, h, 8) for h in lands]


def test_the_field_is_made_of_whole_numbers(game):
    for h in _lands(game.world, 25):
        assert type(annees._field(game.world, 3, 5, *game.world._index(h))) is int


def test_a_year_is_that_of_a_region_not_of_a_place(game):
    """A trois lieues, la meme annee presque toujours ; et jamais tout le
    monde a la fois."""
    world = game.world
    lands = _lands(world)
    same = total = 0
    for y in range(2, 12):
        kinds = {h: annees.kind_in(game, h, y) for h in lands}
        bad = sum(k < annees.ORDINAIRE for k in kinds.values()) / len(kinds)
        assert bad < 0.6, (y, bad)
        for h in lands[::5]:
            for spot in annees.ring(world, h, 3):
                total += 1
                same += annees.kind_in(game, spot, y) == kinds[h]
    assert same / total > 0.93, same / total


def test_how_often_the_years_are_bad(game):
    """Une annee maigre sur cinq ou six, une terrible sur vingt-cinq, une
    bonne sur six (a peu pres : quarante ans, tout le monde)."""
    lands = _lands(game.world, 10)
    count = dict.fromkeys(KINDS, 0)
    for y in range(2, 42):
        for h in lands:
            count[annees.kind_in(game, h, y)] += 1
    total = sum(count.values())
    part = {k: n / total for k, n in count.items()}
    assert 0.02 <= part[annees.TERRIBLE] <= 0.07, part
    assert 0.13 <= part[annees.MAIGRE] <= 0.24, part
    assert 0.11 <= part[annees.BONNE] <= 0.23, part


def test_the_first_year_is_never_bad(game):
    """Le premier hiver ne tue pas un debutant."""
    lands = _lands(game.world, 12)
    for seed in range(1, 9):
        draws.set_seed(game, seed)
        assert not any(annees.bad(game, h) for h in lands), seed


def test_the_two_years_after_are_lean_at_worst(game):
    """2026-12-21 : pas d'année terrible avant l'an 4 (un débutant)."""
    lands = _lands(game.world)
    for y in (2, 3):
        kinds = {annees.kind_in(game, h, y) for h in lands}
        assert annees.TERRIBLE not in kinds and annees.MAIGRE in kinds


def test_a_year_begins_with_the_spring_of_the_place():
    st, band = _camp_state()
    st.clock.year = 5
    st.clock.week = 2
    st.world.fill_season(Season.HIVER)
    assert annees.year_at(st, band.position) == 4, "l'hiver d'avant dure encore ici"
    st.world.fill_season(Season.PRINTEMPS)
    assert annees.year_at(st, band.position) == 5
    st.clock.week = 50
    st.world.fill_season(Season.HIVER)
    assert annees.year_at(st, band.position) == 5


def test_an_old_game_has_years_too_and_a_reload_keeps_them():
    st = _small_game()
    st.clock.year = 9
    again = _again(st)
    lands = _lands(st.world, 3)
    assert len({annees.kind(st, h) for h in lands}) > 1
    assert [annees.kind(st, h) for h in lands] == [annees.kind(again, h) for h in lands]


# --- ce que l'annee change : prevoir et faire, la meme regle -----------------------------------


@pytest.mark.parametrize("k", KINDS)
def test_the_week_and_its_forecast_count_the_same_year(monkeypatch, k):
    """Ce que la bande cueille vraiment est ce que sa fiche annonce."""
    st, band = _camp_state(stock=200.0, pop=30)
    plain = bands.forage_now(st, band)
    _all_year(monkeypatch, k)
    said = bands.forage_now(st, band)
    assert said == pytest.approx(plain * annees.WILD[k])
    prov = bands.forecast(st, band)
    assert prov["now"] == pytest.approx(said) and prov["year"] == k
    before = band.stock
    sim.collect_food(st)
    assert band.stock - before == pytest.approx(said - 30, abs=0.01)


def test_a_bad_year_is_counted_until_the_next_spring_only(monkeypatch):
    """Personne ne connait l'annee d'apres : au-dela, une annee ordinaire."""
    line = [Season.ETE] * 5 + [Season.AUTOMNE] * 13 + [Season.HIVER] * 13 + [Season.PRINTEMPS] * 13
    assert annees.known_weeks(line, Season.ETE) == 31
    assert annees.known_weeks([Season.PRINTEMPS] * 4 + line, Season.PRINTEMPS) == 35, "le printemps en cours est de cette année"
    assert annees.known_weeks([Season.PRINTEMPS] * 4, Season.HIVER) == 0
    assert annees.known_weeks([Season.ETE] * 9, Season.ETE) == 9


def test_a_lean_year_shows_in_the_winter_of_a_band(monkeypatch):
    """Elle ne passe pas l'hiver, et sa fiche dit que c'est l'annee."""
    st, band = _camp_state(stock=120.0, pop=30)
    for h in st.world.hexes_in_radius(band.position, 4):
        st.world.set_exhaustion(h, 0.8)
    fine = bands.forecast(st, band)
    _all_year(monkeypatch, annees.TERRIBLE)
    hard = bands.forecast(st, band)
    assert hard["dead"] > fine["dead"], (fine["dead"], hard["dead"])
    cause = objectifs.food_cause(hard)
    assert cause["kind"] == "annee" and "Année terrible" in cause["sentence"], cause


@pytest.mark.parametrize("k", KINDS)
def test_the_harvest_is_the_one_the_village_expected(monkeypatch, k):
    """La recolte attendue compte l'annee, la moisson la meme (au hasard
    d'une moisson pres)."""
    st = _village_state()
    band, site = _village(st, 1, 1, pop=120)
    plain = villages.expected_harvest(st, site, band)
    _all_year(monkeypatch, k)
    said = villages.expected_harvest(st, site, band)
    assert said == pytest.approx(plain * annees.CROP[k])
    got = villages.harvest(st, site, band)
    assert abs(got / said - 1.0) <= villages.HARVEST_LUCK + 1e-9


def test_a_village_foresees_its_gathering_in_a_bad_year(monkeypatch):
    """Ce que le village a note en annee ordinaire, il le prevoit moindre en
    annee maigre ; ce qu'il note en annee maigre ne gache pas l'annee
    d'apres."""
    st = _village_state()
    band, site = _village(st, 1, 1, pop=120)
    band.stock = 1200.0
    season = st.world.hex_season(site.hex).value
    site.data.forage = {s.value: 90.0 for s in Season}
    plain = villages.food_low(st, site, band)[1]
    _all_year(monkeypatch, annees.MAIGRE)
    assert villages.food_low(st, site, band)[1] < plain
    for _ in range(60):
        villages.note_forage(st, site, 90.0 * annees.WILD[annees.MAIGRE])
    assert site.data.forage[season] == pytest.approx(90.0, abs=0.1)


def test_a_dry_year_has_no_flood_and_no_rust(monkeypatch):
    """Pas deux malheurs contraires la meme annee."""
    heard = []
    monkeypatch.setattr(events, "hook", lambda state, name, **k: heard.append(name) or False)
    monkeypatch.setattr(villages, "FLOOD_CHANCE", 1.0)
    st = _village_state()
    band, site = _village(st, 1, 1, pop=120)
    col, row = st.world._index(site.hex)
    st.world._terrains[row][col] = Terrain.VALLEE
    for k, floods in ((annees.MAIGRE, 0), (annees.ORDINAIRE, 1)):
        heard.clear()
        _all_year(monkeypatch, k)
        st.world.fill_season(Season.PRINTEMPS)
        site.data.season = Season.HIVER.value
        villages._turn_season(st, site, band)
        assert heard.count("crue") == floods, (k, heard)
        # Le risque annonce suit la crise : des la premiere semaine de l'an,
        # la ou le printemps n'est pas encore arrive.
        st.clock.week = 5
        st.world.fill_season(Season.HIVER)
        assert bool(situations.SPECS["crue"].candidates(st)) == bool(floods)
        assert bool(situations.SPECS["crue"].risk(st, 1)) == bool(floods)


# --- on la voit venir ---------------------------------------------------------------------------


def test_the_journal_says_a_bad_year_once(monkeypatch):
    st = _small_game()
    st.clock.year = 6
    _all_year(monkeypatch, annees.MAIGRE)
    n = len(st.log.entries)
    for _ in range(3):
        annees.weekly(st)
        st.tick_count += 1
    said = [e.text for e in st.log.entries[n:]]
    assert len(said) == 1 and said[0].startswith("Année maigre "), said
    assert "cueillette −30 %" in said[0] and "jusqu'au prochain printemps" in said[0]
    assert nouvelles.verdict(said[0]) == nouvelles.ECRAN
    _all_year(monkeypatch, annees.BONNE)
    st.clock.year = 7
    annees.weekly(st)
    assert len(st.log.entries) == n + 1, "une année généreuse ne se crie pas"


def test_every_bad_season_has_its_sign():
    for k in (annees.TERRIBLE, annees.MAIGRE):
        assert set(annees.SIGNS[k]) == set(Season)
        assert not set(annees.SIGNS[k].values()) & set(annees.SIGNS[annees.BONNE].values())


def test_the_ground_says_its_year(monkeypatch):
    """La bulle du sol : sa nourriture compte l'annee, et la dit."""
    st = _small_game()
    here = next(b for b in st.bands.values() if b.tribe_id == st.viewer).position
    plain = sim.hex_inspect(st, here)
    assert plain["year"] == ""
    st.clock.year = 4
    _all_year(monkeypatch, annees.MAIGRE)
    lean = sim.hex_inspect(st, here)
    assert lean["food"] == pytest.approx(plain["food"] * annees.WILD[annees.MAIGRE], abs=0.06)
    assert lean["year"] == "année maigre" and "cueillette −30 %" in lean["year_effect"] and lean["season_fr"] in annees.SIGNS[annees.MAIGRE].values()


def test_the_region_shown_as_better_is_better(game):
    """La recherche d'une region meilleure : le lieu trouve n'est pas en
    mauvaise annee, et se marche."""
    game.clock.year = 11
    found = 0
    for h in _lands(game.world, 8):
        if annees.bad(game, h):
            spot = annees.better(game, h)
            if spot is not None:
                found += 1
                assert not annees.bad(game, spot[0]) and MOVE_COST.get(game.world.terrain(spot[0])) is not None
                assert 0 < spot[1] <= annees.LOOK and "−" in annees.effect(game, h)
    assert found > 3


# --- l'IA ---------------------------------------------------------------------------------------


def test_a_band_of_the_world_flees_a_bad_year(monkeypatch):
    """Une bande de l'IA, sa region mauvaise et ses vivres bas : elle part
    vers la region ou l'annee est meilleure."""
    st, band = _camp_state(stock=60.0, pop=30, player=False)
    here = band.position
    world = st.world
    cut = world._index(here)[0] + 8

    def kinds(state, h, year):
        at = world._index(h)
        return annees.ORDINAIRE if at is None or at[0] >= cut else annees.TERRIBLE

    monkeypatch.setattr(annees, "kind_in", kinds)
    assert systems.drive(ai._flee_year_steps(st, band, 2.0)) is True
    assert band.path and world._index(band.path[-1])[0] >= cut
    band.path = []
    assert systems.drive(ai._flee_year_steps(st, band, 20.0)) is False, "bien pourvue, elle reste"
    # Le joueur, lui, le lit : au bout du plan d'hiver, quand rien d'autre ne
    # la sauve.
    tip = situations._flee_tips(st, band)[0]
    assert tip["text"].startswith("menez-") and "à l'est" in tip["text"] and tip["text"].endswith("l'année y est meilleure"), tip
    _all_year(monkeypatch, annees.TERRIBLE)
    assert situations._flee_tips(st, band) == [], "partout mauvaise : rien à dire"


# --- 2. la faim fait partir avant de tuer tout le monde -------------------------------------------


def _everyone(st):
    return sum(b.population for b in st.bands.values()) + sum(st.familles.gens)


def test_a_famine_makes_half_of_them_leave_and_no_one_vanishes():
    st, band = _camp_state(stock=0.0, pop=40)
    familles.create(st)
    _winter(st, band)
    for h in st.world.hexes_in_radius(band.position, 4):
        st.world.set_exhaustion(h, 0.1)
    before, pop = _everyone(st), band.population
    sim.collect_food(st)
    lost = pop - band.population
    row = band.famine_dead[-1]
    assert lost >= 4 and row[1] + row[2] == lost and row[2] == lost // 2, (lost, row)
    assert _everyone(st) == before - row[1], "les partis sont au pays"
    assert population.famine_gone(band, st.tick_count) == row[2]
    said = [e.text for e in st.log.entries if e.text.startswith("Famine")]
    assert said and f"{row[1]} mort" in said[-1] and "chercher à manger" in said[-1], said


def test_a_slow_hunger_makes_people_leave_too():
    """Joue (2026-12-21) : « Ilta : 22 morts de faim, 1 parti ». Un perdu par
    semaine : tous mouraient."""
    st, band = _camp_state(stock=0.0, pop=30)
    familles.create(st)
    dead = left = 0
    for _ in range(10):
        gone = sim.famine_leave(st, band, 1)
        population.record_famine(band, st.tick_count, 1 - gone, gone)
        dead, left, st.tick_count = dead + 1 - gone, left + gone, st.tick_count + 1
    assert (dead, left) == (5, 5)
    # La fiche ne dit pas « 0 mort cette semaine ».
    assert population.famine_line(band, st.tick_count - 1) == "Faim : 1 mort il y a 1 sem., 5 en un an, 5 partis"


def test_a_week_when_people_only_leave_is_told(monkeypatch):
    """Personne ne part sans que le Journal le dise."""
    st, band = _camp_state(stock=0.0, pop=30)
    familles.create(st)
    _winter(st, band)
    for h in st.world.hexes_in_radius(band.position, 4):
        st.world.set_exhaustion(h, 0.1)
    band.famine_dead = [[st.tick_count - 1, 1]]
    monkeypatch.setattr(sim, "famine_loss", lambda pop, part: 1)
    monkeypatch.setattr(sim, "famine_leave", lambda state, b, loss: familles.leave(state, b, loss))
    sim.collect_food(st)
    assert band.population == 29 and population.famine_gone(band, st.tick_count) == 1
    said = [e.text for e in st.log.entries if e.text.startswith("Famine")]
    assert said and "aucun mort" in said[-1] and "1 parti chercher à manger" in said[-1], said


def test_the_total_lost_is_still_the_one_foreseen(monkeypatch):
    """Partir ne change pas le compte annonce : le meme nombre de perdus que
    si personne ne partait."""
    lost = []
    for share in (sim.FAMINE_LEAVE, 10_000):
        monkeypatch.setattr(sim, "FAMINE_LEAVE", share)
        st, band = _camp_state(stock=0.0, pop=40)
        familles.create(st)
        _winter(st, band)
        sim.collect_food(st)
        lost.append(40 - band.population)
    assert lost[0] == lost[1] > 0


def test_famine_lines_add_up_in_the_journal():
    a = gamelog.famine_text(5, 6, "dans le clan de Diar")
    assert a == "Famine : 5 morts dans le clan de Diar, 6 partis chercher à manger."
    b = gamelog.famine_text(1, 0, "dans le clan de Diar")
    assert b == "Famine : 1 mort dans le clan de Diar."
    c = gamelog.famine_text(0, 1, "dans le clan de Diar")
    assert c == "Famine : aucun mort dans le clan de Diar, 1 parti chercher à manger."
    assert gamelog.merged_text([b, c]) == "Famine : 1 mort dans le clan de Diar, 1 parti chercher à manger."
    assert gamelog.merged_text([a, b, gamelog.famine_text(2, 1, "dans le clan de Diar")]) == "Famine : 8 morts dans le clan de Diar, 7 partis chercher à manger."


# --- 3. un clan affame mange au grenier de son village ----------------------------------------------


def _village_and_clan(far=4, stock=8000.0, clan_stock=0.0, pop=40):
    """Un village et un clan de son peuple a `far` lieues, sur un pays use
    (il y nourrit 20 personnes, pas 40)."""
    st = _village_state()
    band, site = _village(st, 1, 1, pop=120)
    band.stock = stock
    from src.kora.types import Band

    clan = Band(7, 1, offset_to_axial(20 + far, 15), pop, clan_stock)
    st.bands[7] = clan
    for h in st.world.hexes_in_radius(clan.position, 6):
        st.world.set_exhaustion(h, 0.1)
    return st, site, band, clan


def test_a_hungry_clan_eats_at_the_granary_of_its_village():
    """Le testeur aveugle : 43 personnes mouraient de faim a quatre lieues
    d'un village plein."""
    st, site, band, clan = _village_and_clan()
    assert villages.spare(st, site, band) > 1000
    pop, stock = clan.population, band.stock
    need = clan.population - bands.forage_now(st, clan)
    assert need > 10
    sim.collect_food(st)
    assert clan.population == pop and not clan.famine_dead
    assert site.data.guests == pytest.approx(need, abs=0.5)
    assert band.stock < stock


def test_a_village_with_an_empty_granary_eats_with_its_clans():
    """2026-12-22, le quatrieme testeur : 32 morts de faim a l'an 19, 1 600
    vivres chez les clans d'a cote, qui mangeaient, eux, a son grenier."""
    st, site, band, clan = _village_and_clan(stock=40.0, clan_stock=2000.0, pop=20)
    pop = band.population
    spare = sum(more for more, _b in sites.givers(st, site))
    assert 0 < spare <= bands.own_forecast(st, clan)["low"] - sites.GIVER_KEEP * clan.population
    lost = villages.hunger_toll(st, site, band)[1]
    sim.collect_food(st)
    assert band.population == pop and not band.famine_dead
    assert clan.stock < 2000.0 and site.data.fed == st.tick_count
    assert any("vos clans proches le nourrissent" in e.text for e in st.log.entries)
    # La prevision les compte : sans eux, elle annonce plus de pertes.
    clan.stock = 0.0
    assert villages.hunger_toll(st, site, band)[1] > lost
    # Un clan garde de quoi vivre : 4 semaines, et son hiver (40 personnes sur
    # ce pays use n'ont rien de trop : mesure, il donnait au printemps et
    # mourait l'hiver d'apres).
    clan.stock = sites.KEEP_WEEKS * clan.population
    assert sites.givers(st, site) == []
    st2, site2, _band2, _clan2 = _village_and_clan(clan_stock=2000.0)
    assert sites.givers(st2, site2) == []
    st, site, _band, clan = _village_and_clan(far=sites.GRANARY_REACH + 2, clan_stock=2000.0)
    assert sites.givers(st, site) == []


def test_the_seed_card_leaves_as_soon_as_the_food_is_poured():
    """2026-12-22, le quatrieme testeur, en pause : la carte disait « Le
    grenier sera vide », et son choix « il restera 32 semaines »."""
    st, site, band, clan = _village_and_clan(stock=300.0, clan_stock=2000.0, pop=20)
    site.data.forage = {s.value: 115.0 for s in Season}
    site.data.seed = 600.0
    band.stock = 0.0
    before = villages.food_low(st, site, band)[1]
    inst = events._new_instance(st, events.EVENTS["semences"], 1, band.id, {"tribe_id": 1, "band_id": band.id})
    st.events.pending.append(inst)
    assert before < 0 and not events.over_reason(st, inst)
    assert sites.deposit(st, clan.id) > 0
    assert villages.food_low(st, site, band)[1] >= 0
    assert inst not in st.events.pending


def test_the_harvest_graph_counts_the_hunt_and_the_gathering():
    """2026-12-22, le quatrieme testeur : huit ans sous « ce que mange le
    village en un an » ; la chasse et la cueillette n'y etaient pas."""
    st, site, band, _clan = _village_and_clan()
    site.data.forage = {s.value: 60.0 for s in Season}
    assert villages.crop_needed(st, site, band) == pytest.approx(52 * (band.population - 60.0))
    site.data.forage = {s.value: 500.0 for s in Season}
    assert villages.crop_needed(st, site, band) == 0.0


def test_going_far_from_the_village_says_what_it_costs():
    """2026-12-22, le quatrieme testeur : « Scinder : une moitie a chaque
    repere », suivi ; l'attachement tombe de 65 a 21 et les deux s'en vont."""
    st, site, _band, clan = _village_and_clan()
    st.bands[8] = Band(8, 1, clan.position, 30, 500.0)
    st.tribes[1].chief_band = 8
    st.tribes[1].settled_at = 0
    st.tick_count = 52 * 5
    far, near = {"hex": offset_to_axial(20 + 14, 15)}, {"hex": offset_to_axial(20 + 5, 15)}
    # (2026-12-25 : ou il tombe a la longue et quand il part, les mots de la
    # bulle du lieu, au lieu du seul ecart d'aujourd'hui)
    assert situations._apart_cost(st, clan, [far]) == f" ; {chiefs.far_words(st, clan, far['hex'])}"
    assert re.search(r"trop loin .+ : attachement \d+ → \d+, départ en \d+ mois$", situations._apart_cost(st, clan, [near, far]))
    assert situations._apart_cost(st, clan, [near]) == ""
    st.tribes[1].settled_at = -1
    assert situations._apart_cost(st, clan, [far]) == ""


def test_a_clan_near_the_village_pours_its_food_into_the_granary():
    """2026-12-21, le troisieme testeur : le village mourait de faim (23 morts)
    a cote d'un clan qui portait 727 vivres ; Deposer creusait une cache."""
    st, site, band, clan = _village_and_clan(stock=300.0, clan_stock=2000.0, pop=20)
    site.data.forage = {s.value: 60.0 for s in Season}
    assert sites.granary_for(st, clan) is site
    assert not sites.deposit_block(st, clan.id)
    assert "Verse au grenier" in orders.hints(st, clan.id)["deposit"]
    # La bulle de l'alerte le dit, le bouton s'allume.
    assert villages.food_low(st, site, band)[1] < villages.GUEST_KEEP
    assert objectifs.deposit_now(st, clan)
    before, low = band.stock, villages.food_low(st, site, band)[1]
    # Ce qu'il a de trop pour son hiver, pas plus (2026-12-22, le quatrieme
    # testeur : cinq clans versent tout, 22 y meurent de faim l'annee d'apres).
    more = sites.surplus(st, clan)
    assert 0 < more <= bands.own_forecast(st, clan)["low"] - sites.GIVER_KEEP * clan.population
    given = sites.deposit(st, clan.id)
    assert given == pytest.approx(more) and bands.own_forecast(st, clan)["out"] is None
    assert band.stock == pytest.approx(before + given) and not sites.of_tribe(st, 1, "cache")
    assert villages.food_low(st, site, band)[1] > low
    said = next(e.text for e in st.log.entries if "verse" in e.text and "au grenier" in e.text)
    # ce que cela donne (le quatrieme testeur : l'alerte s'eteint, puis 3 morts)
    assert villages.weeks_left(villages.food_low(st, site, band)[1]) in said and "Avant la récolte" in said, said
    # Plein, il le dit ; trop loin, une cache comme avant.
    band.stock = bands.stock_max(band, st)
    clan.stock = 2000.0
    assert sites.deposit_block(st, clan.id) == "Le grenier est plein"
    st, site, band, clan = _village_and_clan(far=sites.GRANARY_REACH + 2, clan_stock=2000.0)
    assert sites.granary_for(st, clan) is None


def test_the_rationing_sheet_says_the_same_people_as_the_alert():
    """2026-12-22, joue : l'alerte disait « environ 46 perdus », la decision
    « Moins de morts de faim » sans un nombre."""
    st, band, site = _short_village(14)
    lost = villages.hunger_toll(st, site, band)[1]
    kept = villages.hunger_toll(st, site, band, villages.ration_weeks(st, site, band))[1]
    line = decisions.DECISIONS["rationner"].effects(st, 1, None)[1]
    assert f"environ {lost} perdus avant la récolte sans rationner, environ {kept} en rationnant" in line, line
    assert f"environ {lost} perdus" in objectifs.village_way_out(st, site, band)["tip"]
    st, band, site = _short_village(14)
    site.data.forage = {s.value: 400.0 for s in Season}  # la terre nourrit tout le monde
    assert "perdus" not in " ".join(decisions.DECISIONS["rationner"].effects(st, 1, None))


def test_a_hunger_to_come_never_says_only_the_dead():
    """2026-12-22, joue : la bulle annoncait « 12 morts », et la moitie s'en
    va (sim.famine_leave). Une troupe, elle, meurt."""
    from types import SimpleNamespace as NS
    clan, troop = NS(kind="bande"), NS(kind="armee")
    assert population.lost_words(12, clan) == "12 morts ou partis"
    assert population.lost_words(1, clan) == "1 mort ou parti"
    assert population.lost_words(12, troop) == "12 morts"


def test_the_founding_says_where_the_food_goes():
    """Le troisieme testeur : 728 vivres, 368 au grenier, le reste sans un mot."""
    st = _village_state()
    band, site = _village(st, 1, 1, pop=120)
    said = [e.text for e in st.log.entries if "est fondé" in e.text]
    assert said and f"Grenier : {band.stock:.0f} vivres ; " in said[0] and "mis de côté pour les semences." in said[0], said
    assert nouvelles.verdict(said[0]) != nouvelles.JOURNAL


def test_the_hunger_said_in_people_falls_near_the_truth():
    """Le compte en gens (villages.hunger_toll) suit la regle de la semaine :
    la meme semaine de faim, pas loin du meme nombre."""
    for stock in (14, 22):
        st, band, site = _short_village(stock)
        site.data.seed = 900.0
        site.data.forage = {s.value: 0.0 for s in Season}
        st.clock.paused = False
        empty, lost = villages.hunger_toll(st, site, band)
        first = None
        for week in range(villages.harvest_in(st, site) - 1):
            sim.tick(st)
            st.clock.paused = False
            if first is None and band.famine_tick == st.tick_count - 1:
                first = week
        real = sum(population.famine_dead(band, st.tick_count)[:1]) + population.famine_gone(band, st.tick_count)
        assert first is not None and abs(first - empty) <= 3, (stock, first, empty)
        assert real * 0.8 <= lost <= real * 1.8, (stock, real, lost)


def test_the_clan_and_the_village_both_foresee_it():
    st, site, band, clan = _village_and_clan()
    prov = bands.forecast(st, clan)
    assert prov["larder_kind"] == "village" and prov["larder"] > 0 and prov["dead"] == 0, prov
    alone = villages.food_low(st, site, band)[1]
    sim.collect_food(st)
    assert villages.food_low(st, site, band)[1] < alone, "ses hôtes comptent dans son creux"
    # La semaine d'apres, sans hotes, le compte repart de rien.
    clan.population, clan.stock = 40, 4000.0
    sim.collect_food(st)
    assert site.data.guests == 0


def test_a_village_keeps_enough_for_itself():
    """Pas un vivre de ce qu'il lui faut jusqu'a la recolte ; et trop loin,
    rien."""
    st, site, band, clan = _village_and_clan(stock=300.0)
    site.data.forage = {s.value: 60.0 for s in Season}
    assert villages.food_low(st, site, band)[1] < villages.GUEST_KEEP
    assert villages.spare(st, site, band) == 0 and sites.larder(st, clan) is None
    pop = clan.population
    sim.collect_food(st)
    assert clan.population < pop and site.data.guests == 0
    st, site, band, clan = _village_and_clan(far=sites.GRANARY_REACH + 2)
    assert sites.larder(st, clan) is None


def test_the_guests_are_saved():
    st, site, band, clan = _village_and_clan()
    sim.collect_food(st)
    again = _again(st)
    assert again.sites[site.id].data.guests == site.data.guests > 0


# --- 4. les secours arrivent a temps -----------------------------------------------------------------


def _short_village(stock):
    st = _village_state()
    band, site = _village(st, 1, 1, pop=200)
    st.clock.week = 40
    st.world.fill_season(Season.AUTOMNE)
    site.data.season = Season.AUTOMNE.value
    site.data.season_at = st.tick_count
    site.data.fields = []
    site.data.seed = 5000.0
    site.data.forage = {s.value: 40.0 for s in Season}
    band.stock = stock * band.population
    return st, band, site


def test_the_seeds_are_asked_for_before_the_famine(monkeypatch):
    heard = []
    monkeypatch.setattr(events, "hook", lambda state, name, **k: heard.append(name) or True)
    st, band, site = _short_village(villages.SEED_ASK_PLAYER + 6)
    assert villages.food_low(st, site, band)[1] < 0
    villages.update(st)
    assert "semences" not in heard, "le grenier est encore haut"
    band.stock = 5.0 * band.population
    villages.update(st)
    assert heard.count("semences") == 1 and not band.famine_dead, "avant le premier mort"
    villages.update(st)
    assert heard.count("semences") == 1, "une fois l'an"
    st.clock.year, st.clock.week = st.clock.year + 1, 3
    st.world.fill_season(Season.HIVER)
    villages.update(st)
    assert heard.count("semences") == 1, "le même hiver, l'an tourné"


def test_the_chief_gives_what_is_missing_as_soon_as_it_is_foreseen(monkeypatch):
    st, band, site = _short_village(14)
    tribe = st.tribes[1]
    assert chiefdom.has_chiefdom(st, 1)
    tribe.granary = 20_000.0
    # La place dans les jarres du village (ce qui n'y tient pas viendrait le
    # mois d'apres).
    for module in (chiefdom, villages):
        monkeypatch.setattr(module, "stock_max", lambda band, state: 1e6)
    low = villages.food_low(st, site, band)[1]
    assert low < 0
    n = len(st.log.entries)
    chiefdom.monthly(st)
    assert villages.food_low(st, site, band)[1] >= chiefdom.RELIEF_WEEKS - 1.0
    assert tribe.granary < 20_000.0
    said = [e.text for e in st.log.entries[n:] if "grenier du chef" in e.text]
    assert len(said) == 1, "dit au premier don"


def test_the_alert_names_the_gesture_that_saves_and_leads_to_it():
    st, band, site = _short_village(14)
    out = objectifs.village_way_out(st, site, band)
    low = villages.food_low(st, site, band)[1]
    saved = villages.low_if_rationed(st, site, band)
    assert saved > low
    assert decisions.status(st, 1, "rationner")[0] == "possible"
    assert out["action"] == "dec_open:rationner"
    # En gens (2026-12-21, le troisieme testeur : « il manquera 1 sem. », puis
    # 12 morts et 12 partis) : ce que la faim prendra, et avec Rationner.
    empty, lost = villages.hunger_toll(st, site, band)
    _e, kept = villages.hunger_toll(st, site, band, villages.ration_weeks(st, site, band))
    assert lost > kept > 0
    assert f"La faim dans {empty} sem. : environ {lost} perdus" in out["tip"], out
    assert f"Rationner : environ {kept} perdus." in out["tip"], out
    # Ce qu'elle promet est ce que Rationner fait.
    assert decisions.take(st, 1, "rationner") is not None
    assert villages.food_low(st, site, band)[1] == pytest.approx(saved, abs=1.0)
    assert objectifs.village_way_out(st, site, band)["action"] != "dec_open:rationner"
    # On rationne : elle nomme les bras a rendre aux champs, s'il y en a.
    site.data.teams = {"bucherons": 1}
    out = objectifs.village_way_out(st, site, band)
    assert "On rationne déjà. Rendez les équipes de métier aux champs" in out["tip"], out
    assert out["action"] == f"vil_open:{site.id}"
    site.data.teams = {"pecheurs": 1}
    assert "équipes de métier" not in objectifs.village_way_out(st, site, band)["tip"], "les pêcheurs nourrissent"


def test_the_alert_says_what_the_fields_gain_with_the_craftsmen(monkeypatch):
    """Joué (2026-12-21) : les bûcherons rendus au printemps sauvent tout le
    monde, à l'automne il est trop tard ; l'alerte ne le disait pas."""
    st = _village_state()
    band, site = _village(st, 1, 1, pop=150)
    site.data.forage = {s.value: 40.0 for s in Season}
    band.stock = 300.0
    n = 1
    while villages.field_hands_mult(site, band) >= 1.0:
        n += 1
        site.data.fields = [[site_c, 5] for site_c in range(4, 4 + n)]
    site.data.sown_ratio = 1.0
    site.data.teams = {"bucherons": 1, "pecheurs": 1}
    before, gain = villages.expected_harvest(st, site, band), villages.hands_gain(st, site, band)
    assert gain > 0
    tip = objectifs.village_way_out(st, site, band)["tip"]
    assert (f"récolte +{round(gain)}." in tip) == (gain >= band.population), tip
    monkeypatch.setattr(villages, "hands_gain", lambda *_a: 700.0)
    assert "Équipes de métier aux champs : récolte +700. Clic : Rationner." in objectifs.village_way_out(st, site, band)["tip"]
    monkeypatch.undo()
    # Ce qu'elle promet est ce que le geste fait.
    site.data.teams = {"pecheurs": 1}
    assert villages.expected_harvest(st, site, band) == pytest.approx(before + gain)
    assert villages.hands_gain(st, site, band) == 0.0


def test_a_bad_year_can_be_prepared_for(monkeypatch):
    """Le grenier d'avant la moisson nourrira apres elle : on rationne des
    qu'on la voit venir ; l'onglet, lui, n'appelle que si le grenier manque."""
    st = _village_state()
    band, site = _village(st, 1, 1, pop=150)
    site.data.forage = {s.value: 100.0 for s in Season}
    assert villages.food_low(st, site, band)[1] > 4
    assert decisions.status(st, 1, "rationner")[0] != "possible"
    _all_year(monkeypatch, annees.MAIGRE)
    decisions.forget()
    assert villages.food_low(st, site, band)[1] > 4
    assert decisions.status(st, 1, "rationner")[0] == "possible"
    assert not decisions.soudure_alert(st, 1)


def test_the_chief_leaves_the_harvest_to_a_village_it_will_not_feed(monkeypatch):
    """Il prenait sa part, puis la rendait au village affame."""
    taken = []
    real = chiefdom.take_from_harvest
    monkeypatch.setattr(chiefdom, "take_from_harvest", lambda state, band, left: taken.append(left) or real(state, band, left))
    for k, many in ((annees.TERRIBLE, 0), (annees.BONNE, 1)):
        taken.clear()
        _all_year(monkeypatch, k)
        st = _village_state()
        band, site = _village(st, 1, 1, pop=150)
        site.data.forage = {s.value: 40.0 for s in Season}
        band.stock = 100.0 if not many else 9000.0
        villages.harvest(st, site, band)
        assert len(taken) == many, (k, taken)
