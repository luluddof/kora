"""Les bugs trouves en passant par le brainstorming du 2026-11-29 (corriges le
2026-12-02), un test par bug :
  1. le motif "succession disputee" ne naissait jamais (le chef vu etait range
     dans Tribe.flags, purge chaque semaine comme une date de fin) ;
  2. les clans bloques pour toujours quand le monde est plein (la releve des
     peuples, la file des clans qui attendent, le village frere) ;
  3. la carte "Le premier grand depart" promettait un depart qui ne venait pas ;
et un bug de la meme famille que le 1 : l'alerte de vivres d'une troupe
revenait chaque semaine (son drapeau etait purge aussitot)."""

from src.kora import bands, casus, chiefdom, chiefs, diplo, events, guerre, peoples, places, records, releve, tech, troupes
from src.kora.persist import load_game, save_game
from src.kora.types import Band, Tribe
from src.kora.world import offset_to_axial
from test_emancipation import _tribe
from test_ost_siege import _state, _village
from test_war_goals import _three


# --- 1. la succession disputee ------------------------------------------------------------


def test_a_dead_chief_opens_a_disputed_succession_even_after_the_weekly_purge(monkeypatch):
    st = _three()
    diplo.add_pact(st, 1, 2, "alliance")
    # Bien apres le numero de chaque chef (31 a 480 dans sa partie, an 48 :
    # semaine 2 454) : un numero range dans flags y etait purge.
    st.tick_count = 2454
    casus._successions(st)
    seen = st.tribes[2].chief_seen
    assert seen and "chef_pid" not in st.tribes[2].flags
    for _ in range(4):
        st.tick_count += 1
        events.weekly(st)
    assert st.tribes[2].chief_seen == seen, "la purge des drapeaux ne l'efface plus"
    chiefs.leader_dies(st, chiefs.chief_band(st, 2), "de maladie")
    monkeypatch.setattr(casus, "SUCCESSION_CLAIM", 1.1)
    story = st.story_rng.getstate()
    casus._successions(st)
    assert guerre.casus_of(st, 1, 2).startswith("Succession disputée")
    assert st.tribes[2].chief_seen == chiefs.chief_of(st, 2).pid != seen
    assert st.story_rng.getstate() == story, "le tirage est à part : le hasard du recit ne bouge pas"
    assert any("succession" in e.text for e in st.log.entries)


def test_the_seen_chief_is_saved_and_an_old_save_claims_nothing(tmp_path):
    st = _three()
    diplo.add_pact(st, 1, 2, "alliance")
    casus._successions(st)
    path = tmp_path / "kora.json"
    save_game(st, path, {})
    loaded, _view = load_game(path, st.world)
    assert loaded.tribes[2].chief_seen == st.tribes[2].chief_seen != 0
    # Une partie d'avant : pas de champ, 0 ; le premier mois ne voit qu'un chef.
    old = records.to_json(st.tribes[2])
    old.pop("chief_seen")
    assert records.from_json(Tribe, old).chief_seen == 0
    st.tribes[2].chief_seen = 0
    casus._successions(st)
    assert not guerre.casus_of(st, 1, 2)


# --- 2. les clans bloques : la releve des peuples --------------------------------------------


def test_a_clan_without_room_waits_in_line_and_keeps_its_march(monkeypatch):
    st = _tribe()
    monkeypatch.setattr(peoples, "MAX_LIVING_TRIBES", 1)
    far = st.bands[3]
    far.autonomy = 99.5
    assert bands.set_goto(st, 3, offset_to_axial(66, 15))
    st.tick_count = 4
    chiefs.monthly(st)
    assert far.tribe_id == 1 and far.autonomy == 100.0 and far.loyalty <= 30.0
    assert far.waits_since == 4 and chiefs.waiting_clans(st) == [far]
    # secede l'arretait chaque mois (et coupait un repli) : il garde sa marche.
    assert far.path, "sa marche n'est plus coupée chaque mois"
    assert any("le monde est plein" in e.text for e in st.log.entries)
    assert "attend une place (1er" in chiefs.band_lines_extra(st, far)[1]
    st.tick_count = 8
    chiefs.monthly(st)
    assert far.waits_since == 4, "il garde son rang"


def test_the_clan_sheets_never_promise_a_departure_in_zero_months(monkeypatch):
    """Le panneau des clans disait "depart dans ~0 mois" d'un clan qui attend
    une place : ses deux fiches disent la meme phrase (chiefs.autonomy_text)."""
    st = _tribe()
    far = st.bands[3]
    far.autonomy = 40.0
    # "environ", jamais "~" (on lisait "-20 mois" : 2026-12-03).
    assert "départ dans environ" in chiefs.autonomy_text(st, far) and "environ 0 mois" not in chiefs.autonomy_text(st, far)
    assert "~" not in chiefs.autonomy_text(st, far)
    monkeypatch.setattr(chiefs, "autonomy_rate", lambda state, band: 0.0)
    assert chiefs.autonomy_text(st, far) == "indépendance 40 % (elle ne grandit plus)"
    monkeypatch.undo()
    far.autonomy = 100.0
    assert chiefs.autonomy_text(st, far) == "indépendance 100 % : prêt à partir"
    monkeypatch.setattr(peoples, "MAX_LIVING_TRIBES", 1)
    far.autonomy = 99.5
    st.tick_count = 4
    chiefs.monthly(st)
    st.tick_count = 16
    text = chiefs.autonomy_text(st, far)
    assert text == "indépendance 100 % : attend une place (1er de la file, depuis 3 mois)"
    assert text in chiefs.band_lines_extra(st, far)[1], "la fiche de l'unité dit la même chose"


def test_the_clan_that_waited_longest_takes_the_first_free_place(monkeypatch):
    st = _tribe()
    ai = Tribe(5, "Steppe", 0, False, knowledge=set(st.tribes[1].knowledge), culture="steppe", settled_at=0)
    st.tribes[5] = ai
    st.bands[20] = Band(20, 5, offset_to_axial(70, 5), 60, 400.0)
    st.bands[21] = Band(21, 5, offset_to_axial(70, 25), 30, 300.0)
    chiefs.ensure(st)
    younger, older = st.bands[3], st.bands[21]
    for band, since in ((younger, 2), (older, 0)):
        band.autonomy, band.loyalty, band.waits_since = 100.0, 30.0, since
    living = len(peoples.living_tribe_ids(st))
    # Une seule place : le peuple 1 passe avant dans le mois, mais son clan
    # attend depuis moins longtemps.
    monkeypatch.setattr(peoples, "MAX_LIVING_TRIBES", living + 1)
    assert not chiefs.has_room(st, younger) and chiefs.has_room(st, older)
    st.tick_count = 4
    chiefs.monthly(st)
    assert older.tribe_id not in (5,) and st.tribes[older.tribe_id].origin == 5
    assert younger.tribe_id == 1 and younger.waits_since == 2


def test_nobody_waits_when_the_world_has_room():
    """Sans monde plein, rien ne change : le clan part le mois meme."""
    st = _tribe()
    st.bands[3].autonomy = 99.5
    st.tick_count = 4
    chiefs.monthly(st)
    assert st.bands[3].tribe_id != 1 and st.bands[3].waits_since == -1


def _realm_with_a_waiting_clan():
    """Le suzerain 2, son tributaire de toujours 3 (meme civilisation), et un
    clan du suzerain qui attend une place ; le monde est plein."""
    st = _state()
    lord, lsite = _village(st, 2, 2, pop=300, col=10)
    vas, vsite = _village(st, 3, 3, pop=60, col=22)
    st.tribes[3].civ = 2
    for a, b in ((2, 3),):
        diplo.make_contact(st, a, b, quiet=True)
    chiefdom.make_vassal(st, 2, 3, "fondation")
    st.tick_count = 1200
    for p in diplo.pacts_between(st, 2, 3):
        p.since = 0
    clan = Band(40, 2, offset_to_axial(45, 15), 50, 300.0)
    st.bands[40] = clan
    chiefs.ensure(st)
    clan.autonomy, clan.loyalty, clan.waits_since = 100.0, 30.0, 1100
    st.tribes[2].prestige = 0
    st.tribes[3].granary = 40.0
    return st, lord, lsite, vas, vsite, clan


def test_an_old_tributary_fuses_into_its_lord_and_the_waiting_clan_takes_its_place(monkeypatch):
    st, lord, lsite, vas, vsite, clan = _realm_with_a_waiting_clan()
    monkeypatch.setattr(peoples, "MAX_LIVING_TRIBES", len(peoples.living_tribe_ids(st)))
    monkeypatch.setattr(releve, "CHANCE", 1.0)
    pops = {2: lord.population + clan.population, 3: vas.population}
    assert releve.candidates(st, pops) == [(3, 2, "tribut")]
    before = lord.population
    chief3 = vas.leader
    granary = st.tribes[2].granary
    releve.monthly(st)
    assert 3 not in peoples.living_tribe_ids(st), "les Ennemis se sont fondus"
    assert lord.population == before + 60 and vsite.id not in st.sites and vas.id not in st.bands
    assert chief3.pid in [p.pid for p in lord.notables], "leur chef devient un ancien du village"
    assert st.tribes[2].granary == granary + 40.0
    assert chiefdom.overlord_of(st, 3) == 0 and not chiefdom.vassals_of(st, 2)
    # La place liberee : le clan qui attendait fonde son peuple le mois meme.
    chiefs.monthly(st)
    assert clan.tribe_id not in (2, 3) and st.tribes[clan.tribe_id].origin == 2
    assert clan.waits_since == -1


def test_the_relief_never_touches_a_player_nor_a_people_at_war(monkeypatch):
    st, lord, lsite, vas, vsite, clan = _realm_with_a_waiting_clan()
    pops = {2: 350, 3: 60}
    st.tribes[3].is_player = True
    assert releve.candidates(st, pops) == [], "un joueur ne se fond jamais"
    st.tribes[3].is_player = False
    st.tribes[2].is_player = True
    assert releve.candidates(st, pops) == [], "le tributaire d'un joueur reste le sien"
    st.tribes[2].is_player = False
    guerre.declare_war(st, 3, 1)
    assert releve.candidates(st, pops) == [], "pas en guerre"


def test_a_very_small_people_for_years_fuses_into_a_neighbour(monkeypatch):
    st = _state()
    big, bsite = _village(st, 2, 2, pop=300, col=10)
    small, ssite = _village(st, 3, 3, pop=40, col=22)
    diplo.make_contact(st, 2, 3, quiet=True)
    st.tick_count = 100
    pops = {2: 300, 3: 40}
    releve._track_small(st, pops)
    assert st.tribes[3].small_since == 100 and st.tribes[2].small_since == -1
    assert releve.candidates(st, pops) == []
    st.tick_count = 100 + releve.SMALL_YEARS * 52
    assert releve.candidates(st, pops) == [(3, 2, "petit")]
    # Il regrandit : il n'est plus "tres petit".
    releve._track_small(st, {2: 300, 3: 80})
    assert st.tribes[3].small_since == -1


def test_after_years_without_room_a_clan_joins_a_brother_village(monkeypatch):
    st = _tribe()
    monkeypatch.setattr(peoples, "MAX_LIVING_TRIBES", 1)
    far = st.bands[3]
    far.autonomy = 99.5
    st.tick_count = 4
    chiefs.monthly(st)
    assert far.waits_since == 4
    # Un village frere : un autre peuple de sa civilisation, a portee.
    kin = Tribe(7, "Frères", 20, False, knowledge=set(st.tribes[1].knowledge), culture="souche", civ=1, origin=1)
    st.tribes[7] = kin
    st.bands[70] = Band(70, 7, offset_to_axial(52, 15), 120, 900.0)
    chiefs.ensure(st)
    from src.kora import sites, villages

    sites.make_camp(st, 70)
    village = villages.found(st, 70)
    home = st.bands[70]
    before = home.population
    st.tick_count = 4 + releve.WAIT_JOIN_YEARS * 52 - 4
    releve._kin_join(st)
    assert 3 in st.bands, "pas encore : il attend son tour"
    st.tick_count = 4 + releve.WAIT_JOIN_YEARS * 52
    releve._kin_join(st)
    assert 3 not in st.bands and home.population == before + 30
    assert any("rejoint" in e.text and places.name(village) in e.text for e in st.log.entries)


def test_waiting_and_smallness_are_saved(tmp_path):
    st = _tribe()
    st.bands[3].waits_since = 12
    st.tribes[1].small_since = 40
    path = tmp_path / "kora.json"
    save_game(st, path, {})
    loaded, _view = load_game(path, st.world)
    assert loaded.bands[3].waits_since == 12 and loaded.tribes[1].small_since == 40
    old = records.to_json(st.bands[3])
    old.pop("waits_since")
    assert records.from_json(Band, old).waits_since == -1


# --- 3. la carte qui mentait ------------------------------------------------------------


def test_the_steppe_card_no_longer_promises_a_departure_that_never_comes():
    ev = events.EVENTS["voie_steppe"]
    assert "tout le peuple part" not in ev.text and "maisons. Derrière" not in ev.text
    assert "Le village, lui, reste" in ev.text
    # Ce qu'elle fait vraiment : du prestige et de l'attachement, ou des vivres.
    kinds = {eff[0] for opt in ev.options for eff in opt.effects}
    assert kinds == {"prestige", "loyalty_all", "stock_all"}
    assert "tout le peuple" not in tech.TECHS["steppe"].about


# --- la meme famille que le 1 : l'alerte des vivres d'une troupe ----------------------------


def test_the_troop_food_warning_comes_once_every_few_weeks_not_every_week():
    from test_wars_screen import _war

    st, mine, theirs = _war()
    mine.position = offset_to_axial(40, 15)
    mine.stock = mine.population * 1.0
    troupes.warn_supply(st)
    n = len([e for e in st.log.entries if "n'a plus que" in e.text])
    assert n == 1
    for _ in range(troupes.SUPPLY_WARN_EVERY - 1):
        st.tick_count += 1
        events.weekly(st)
        mine.stock = mine.population * 1.0
        troupes.warn_supply(st)
    assert len([e for e in st.log.entries if "n'a plus que" in e.text]) == 1, "le drapeau n'est plus purge la semaine d'apres"
    st.tick_count += 1
    events.weekly(st)
    troupes.warn_supply(st)
    assert len([e for e in st.log.entries if "n'a plus que" in e.text]) == 2
