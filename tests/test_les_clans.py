"""LES CLANS ET LE COMPTE (2026-12-21, le testeur aveugle des generations) :
un clan « 100 fidèle » s'en allait, Honorer ne disait pas ce qu'il faisait, un
clan partait sans qu'on ait rien decide, Reunir donnait une raison fausse, la
fievre revenait tous les trois ans. Voir aussi test_emancipation (les clans qui
s'eloignent) et test_les_ages (le compte de l'annee)."""

import json

from src.kora import bands, batiments, chiefs, diplo, events, guerre, objectifs, orders, partie_carte, population, render_fiche, sim, villages
from src.kora.events import EVENTS
from src.kora.persist import dumps_game, loads_game
from src.kora.types import Band, OrderKind, Season, Tribe
from src.kora.world import offset_to_axial
from test_corrections_contenu import _plain_state
from test_emancipation import _tribe
from test_ost_siege import _village


def _asked(st, band_id=3):
    """La carte du clan, posee comme le jeu la pose."""
    st.story = True
    band = st.bands[band_id]
    band.autonomy, band.loyalty = 100.0, 30.0
    st.tick_count = 52 * 6
    chiefs.monthly(st)
    return next((c for c in events.pending(st) if c.event_id == "clan_depart"), None)


# --- 1. un seul mot, et il dit vrai -----------------------------------------------------


def test_one_word_and_the_delay_everywhere():
    st = _tribe()
    far = st.bands[3]
    far.loyalty = 100.0
    st.tribes[1].prestige = 90
    st.tick_count = 1
    view = chiefs.clan_view(st, far)
    assert view["word"] == ("fidèle" if view["months"] is None else "s'éloigne")
    for loyalty, autonomy, word, risk in ((50, 0, "distant", 1), (30, 0, "indocile", 2), (50, 99, "distant", 3), (45, 100, "au départ", 3)):
        far.loyalty, far.autonomy = float(loyalty), float(autonomy)
        view = chiefs.clan_view(st, far)
        assert (view["word"], view["risk"]) == (word, risk), (loyalty, autonomy, view)
        assert view["short"] or view["months"] is None
        told = " ".join(render_fiche.chiefs_words(view))
        assert "%" not in told and "indépendance" not in told, told
        assert ("il n'obéit plus" in told) or loyalty >= chiefs.OBEY


def test_the_memo_of_a_clan_follows_the_game():
    st = _tribe()
    far = st.bands[3]
    far.loyalty = 90.0
    first = chiefs.clan_view(st, far)["loyalty"]
    far.loyalty = 30.0
    assert (first, chiefs.clan_view(st, far)["word"]) == (90.0, "indocile")


def test_an_answer_given_during_a_pause_is_seen_at_once():
    """Joue le 2026-12-21 : « Qu'ils viennent vivre au village », en pause, et
    « 3 clans vont partir » devenait « 4 clans vont partir »."""
    st = _tribe()
    st.tribes[1].player = True
    clan = st.bands[2]
    clan.loyalty, clan.autonomy = 30.0, 97.0
    assert chiefs.clan_view(st, clan)["word"] == "indocile" and chiefs.clan_view(st, clan)["risk"] == 3
    assert bands.set_march_to_band(st, 2, 1)
    view = chiefs.clan_view(st, clan)
    assert view["word"] == "en route" and view["risk"] == 0 and view["when"] == ""


def test_an_old_game_does_not_lose_its_clans_at_once():
    """Une partie d'avant : l'eloignement commence a son ouverture."""
    st = _tribe()
    st.tick_count = 52 * 48
    raw = json.loads(dumps_game(st))
    for row in raw["bands"]:
        row.pop("apart")
    old, _v = loads_game(json.dumps(raw), st.world)
    assert old.bands[3].apart == st.tick_count and old.bands[1].apart == -1
    heart = [(lab, v) for lab, v in chiefs.loyalty_parts(old, old.bands[3]) if lab.startswith("Le chef vit au village")]
    assert heart == [(f"Le chef vit au village (au plus −{chiefs.HEART_MAX:.0f})", -chiefs.HEART_BASE)], heart


# --- 2. Honorer -------------------------------------------------------------------------


def test_the_honor_button_tells_its_whole_effect():
    st = _tribe()
    far = st.bands[3]
    far.loyalty, far.autonomy = 60.0, 40.0
    text = orders.hints(st, far.id)["honor"]
    assert text == chiefs.honor_text(st, far) and "attachement 60 → 80" in text and "départ : dans " in text
    # Honorer un clan qui ne partait pas : pas de depart a dire.
    nomads = _tribe(settled=False)
    assert chiefs.departure_months(nomads, nomads.bands[2]) is None
    assert "départ" not in chiefs.honor_text(nomads, nomads.bands[2])


# --- 3. la carte ------------------------------------------------------------------------


def test_a_clan_that_wants_to_leave_asks_first_one_at_a_time():
    st = _tribe()
    st.clock.paused = False
    st.bands[2].autonomy, st.bands[2].loyalty = 100.0, 30.0
    card = _asked(st)
    assert card is not None and st.bands[2].tribe_id == st.bands[3].tribe_id == 1
    assert not st.clock.paused, "le temps ne s'arrête jamais seul"
    for _ in range(3):
        st.tick_count += 4
        chiefs.monthly(st)
    assert sum(1 for c in events.pending(st) if c.event_id == "clan_depart") == 1
    assert {b.tribe_id for b in st.bands.values()} == {1}
    # Sa fiche le dit.
    band = st.bands[card.band_id]
    assert chiefs.departure_text(st, band) == "attend votre réponse pour partir"
    # Redevenu fidele, il ne demande plus rien.
    band.loyalty, band.autonomy = 90.0, 0.0
    assert events.over_reason(st, card)


def test_they_leave_as_brothers():
    st = _tribe()
    card = _asked(st)
    band = st.bands[card.band_id]
    chips = [c[0] for c in events.summary_chips(st, card, EVENTS["clan_depart"].options[0])]
    assert chips[0].startswith("30 personnes") and "peuple frère" in chips[1]
    events.choose(st, card.uid, 0)
    kin = band.tribe_id
    assert kin != 1 and st.tribes[kin].origin == 1
    assert diplo.relation(st, 1, kin) >= 40 and any(p.kind == "treve" for p in diplo.of(st).pacts[diplo.pair(1, kin)])


def test_they_come_to_live_in_the_village_if_there_are_roofs():
    st = _tribe()
    card = _asked(st)
    band, home = st.bands[card.band_id], st.bands[1]
    site = villages.site_of(st, home)
    site.data.buildings["huttes"] = 1
    home.population, band.population = batiments.housing(site), 30
    opts = events.options_for(st, card)
    assert "manque" in opts[1]["blocked"] and "toits" in opts[1]["blocked"]
    site.data.buildings["huttes"] = 12
    before = home.population
    events.choose(st, card.uid, 1)
    assert band.order.kind is OrderKind.MARCH_TO_BAND and bands.going_home(st, band)
    assert chiefs.mood(st, band) == "en route" and chiefs.departure_months(st, band) is None
    bid = band.id
    band.position, band.path = home.position, []
    band.fu = band.fv = -1
    for _ in range(4):
        if bid not in st.bands:
            break
        sim.tick(st)
    assert bid not in st.bands and home.population >= before + 28


def test_they_stay_for_a_price():
    st = _tribe()
    st.tribes[1].prestige = 60
    card = _asked(st)
    band = st.bands[card.band_id]
    said = [c[0] for c in events.summary_chips(st, card, EVENTS["clan_depart"].options[2])]
    assert any("attachement" in s and "→ 80" in s for s in said) and any("départ" in s or "ne part plus" in s for s in said), said
    events.choose(st, card.uid, 2)
    assert st.tribes[1].prestige == 60 - 15 and band.tribe_id == 1
    assert band.loyalty >= chiefs.STAY_LOYALTY and band.autonomy == 0.0
    months = chiefs.departure_months(st, band)
    assert months >= 10 and f"départ : dans {chiefs.when_short(months)}" in said, (months, said)


def test_an_unanswered_card_keeps_their_people():
    """Sans reponse, le plus prudent (le troisieme testeur, N0382 : d'office
    « Qu'ils partent en freres », 31 personnes perdues) : au village s'il y a
    des toits et du grain ; sinon ils restent, si le prestige le paie ; sinon
    ils partent en freres."""
    st = _tribe()
    card = _asked(st)
    band = st.bands[card.band_id]
    st.tick_count = card.deadline + 1
    events.weekly(st)
    assert band.tribe_id == 1 and (bands.going_home(st, band) or band.loyalty >= chiefs.STAY_LOYALTY)
    said = [e.text for e in st.log.entries if e.text.startswith("Décidé d'office")]
    assert said and "Plus prudent que « Qu'ils partent en frères »" in said[-1], said
    # Ni toit, ni prestige : ils partent en freres.
    st = _tribe()
    st.tribes[1].prestige = 0
    card = _asked(st)
    band = st.bands[card.band_id]
    site = villages.site_of(st, st.bands[1])
    site.data.buildings["huttes"] = 0
    st.tick_count = card.deadline + 1
    events.weekly(st)
    assert band.tribe_id != 1


def test_a_small_ai_clan_goes_home_and_the_others_found_their_people():
    st = _tribe()
    st.tribes[1].is_player = False
    site = villages.site_of(st, st.bands[1])
    site.data.buildings["huttes"] = 12
    near, far = st.bands[2], st.bands[3]
    near.population = villages.MIN_FOUND_POP - 5
    for b in (near, far):
        b.autonomy, b.loyalty = 100.0, 30.0
    for month in (1, 2):
        st.tick_count = 4 * month
        chiefs.monthly(st)
    assert bands.going_home(st, near) and near.tribe_id == 1
    assert far.tribe_id != 1


# --- 4. Reunir pres du village -----------------------------------------------------------


def test_a_clan_near_its_village_can_go_and_live_there():
    """Le testeur : « Les bandes proches sont en marche » quand il n'y avait que
    son village."""
    st = _tribe()
    near, home = st.bands[2], st.bands[1]
    assert orders.band_actions(st, 2)["merge"] == ""
    hint = orders.hints(st, 2)["merge"]
    assert f"{home.population} → {home.population + near.population} habitants" in hint and "marche" in hint
    bands.merge_bands(st, 2)
    assert bands.going_home(st, near) and orders.band_actions(st, 2)["merge"] == "Il est déjà en route vers le village"
    total = home.population + near.population
    for _ in range(12):
        if 2 not in st.bands:
            break
        sim.tick(st)
    assert 2 not in st.bands and home.population >= total - 5


def test_the_village_says_what_will_be_missing_with_them():
    """2026-12-21, mesure : tous les clans appeles au village neuf, 279 gens, puis
    124 deux ans apres ; la bulle disait « grenier 13 -> 16 semaines »."""
    st = _tribe()
    near, home = st.bands[2], st.bands[1]
    site = villages.site_of(st, home)
    sim.tick(st)  # le village sait ce que sa cueillette donne (note_forage)
    near.stock, home.stock = 0.0, 20.0 * home.population
    alone, with_them = villages.food_low(st, site, home)[1], villages.low_with(st, site, home, [near])
    assert with_them < alone
    assert villages.weeks_left(with_them) in orders.hints(st, 2)["merge"]
    assert villages.weeks_left(with_them) in orders.hints(st, 1)["merge"]
    # La meme regle que le creux du village une fois qu'ils y vivent.
    near.fu, near.fv, near.position = home.fu, home.fv, home.position
    bands.merge_bands(st, 2)
    assert abs(villages.food_low(st, site, home)[1] - with_them) < 1.0


def test_the_screen_follows_the_clan_into_the_village():
    """Joue le 2026-12-21 : le clan entrait au village, et l'ecran choisissait
    un autre clan, au loin."""
    st = _tribe()
    st.bands[2].fu, st.bands[2].fv, st.bands[2].position = st.bands[1].fu, st.bands[1].fv, st.bands[1].position
    bands.merge_bands(st, 2)
    assert 2 not in st.bands
    assert partie_carte.refresh_selection(st, 2) == 1


def test_a_clan_on_its_way_home_is_not_said_to_starve():
    """Joue le 2026-12-21 : « Qu'ils viennent vivre au village », et la colonne
    de gauche disait « Diansen : −17 au printemps » : il mangera au village."""
    st = _tribe()
    clan = st.bands[2]
    clan.stock = 3.0 * clan.population
    before = dict(objectifs.provisions(st, clan))
    before.update(out=20, short=40, low=0, low_at=20, winter_in=10)
    assert bands.food_verdict(before) == "vide"
    bands.merge_bands(st, 2)
    assert bands.going_home(st, clan)
    after = objectifs.provisions(st, clan)
    assert after["home"] and bands.food_verdict({**before, "home": True}) == "tient"
    view = objectifs.band_food(st, clan)
    assert view["note"] == "mangera au village" and "grenier du village" in view["line"]
    # A jeun avant d'arriver : la faim se dit toujours.
    clan.stock = 0.0
    if objectifs.provisions(st, clan)["out"]:
        assert not objectifs.provisions(st, clan)["home"]


def test_reunir_tells_the_true_reason():
    st = _tribe()
    why = orders.band_actions(st, 3)["merge"]
    assert why.startswith("Aucun clan à 5 lieues ; votre village est à ") and "Maj + clic" in why
    nomads = _tribe(settled=False)
    assert orders.band_actions(nomads, 3)["merge"] == "Aucune bande de votre peuple à 5 lieues"


# --- 5. la fondation ----------------------------------------------------------------------


def test_the_foundation_says_the_nomad_clans_will_drift_away():
    st = _tribe(settled=False)
    assert villages.found_preview(st, 1)["clans"] == 2
    del st.bands[2], st.bands[3]
    assert villages.found_preview(st, 1)["clans"] == 0


# --- 7. la fievre ---------------------------------------------------------------------------


def _fever(pop=100, huts=12, well=0):
    st = _plain_state(tribes=(1,))
    st.story = True
    me, site = _village(st, 1, 1, pop=pop, col=20)
    site.data.buildings["huttes"] = huts
    if well:
        site.data.buildings["puits"] = well
    return st, me, site


def test_a_fever_comes_every_ten_years_more_when_crowded_less_with_a_well():
    st, me, site = _fever()
    plain = villages.fever_years(st, site, me)
    assert 7 <= plain <= 9
    crowded, big, tight = _fever(pop=160)
    housed = villages.fever_years(crowded, tight, big)
    tight.data.buildings["huttes"] = 0
    assert housed <= plain and villages.fever_years(crowded, tight, big) <= housed * 0.7
    good, _me, wet = _fever(well=1)
    assert plain * 1.4 <= villages.fever_years(good, wet, good.bands[1]) <= 13
    small, _me, tiny = _fever(pop=60)
    assert villages.fever_years(small, tiny, small.bands[1]) == 0 and villages.fever_line(small, tiny, small.bands[1]) == ""
    assert villages.fever_line(st, site, me) == f"Une fièvre tous les {plain} ans environ"


def test_the_fever_said_is_the_fever_lived(monkeypatch):
    st, me, site = _fever()
    said = villages.fever_years(st, site, me)
    seen = []
    monkeypatch.setattr(events, "hook", lambda state, trig, **kw: trig == "fievre_village" and seen.append(state.tick_count))
    for month in range(13 * 600):
        st.tick_count = 4 * month
        if st.tick_count - site.data.fever >= villages.FEVER_REST and st.story_rng.random() < villages.fever_risk(st, site, me):
            site.data.fever = st.tick_count
            seen.append(st.tick_count)
    assert abs(600 / len(seen) - said) <= 1.5, (600 / len(seen), said)
    assert min(b - a for a, b in zip(seen, seen[1:])) >= villages.FEVER_REST


def test_each_answer_to_the_fever_is_the_best_one_day():
    """Le grenier plein : soigner (peu de morts, des vivres). Les savoirs du
    sacre : prier. La belle saison, loin des champs : s'ecarter."""
    from src.kora.events import Instance

    st, me, site = _fever(pop=200)
    feed, pray, away = EVENTS["fievre_village"].options
    inst = Instance(uid=1, event_id="fievre_village", tribe_id=1, band_id=1)
    me.stock = 2.0 * me.population
    assert not events.check(st, inst, ("stock_ge", 4)), "grenier pauvre : on ne peut pas nourrir les malades"

    def mean(option):
        return sum(o.chance * o.effects[0][1] for o in option.outcomes)

    # Sans les savoirs, prier tue plus que soigner ; avec les deux, moins (et
    # ne coute pas de grain).
    sure, risk = feed.effects[1][1], [o.effects[0][1] for o in pray.outcomes]
    st.tribes[1].knowledge -= {"rites", "ancetres"}
    assert mean(pray) > sure
    st.tribes[1].knowledge |= {"rites", "ancetres"}
    odds = [events._chance(st, inst, o) for o in pray.outcomes]
    assert abs(odds[0] - 0.9) < 0.01 and sum(p * d for p, d in zip(odds, risk)) < sure
    # S'ecarter : le moins de morts, sauf l'hiver ; et les bras manquent.
    share = away.effects[0][3]
    assert share < sure and villages._camp_dead(st, me, share) == 4
    me_season = st.world.hex_season
    st.world.hex_season = lambda h: Season.HIVER
    try:
        assert villages._camp_dead(st, me, share) == 10 > villages._fever_dead(me, sure)
    finally:
        st.world.hex_season = me_season


def test_campers_are_never_lost_when_their_village_dies():
    from src.kora import familles

    st, me, site = _fever()
    familles.create(st)
    before = sum(st.familles.gens)
    population.camp_out(me, 20, st.tick_count + 8)
    population.kill(me, me.population)
    sim.remove_dead_bands(st)
    assert 1 not in st.bands and sum(st.familles.gens) == before + 20


# --- 8. les mots ------------------------------------------------------------------------------


def test_buildings_are_finished_in_good_french():
    said = {b.name.lower(): b.done for b in batiments.BUILDINGS.values()}
    assert said["puits"] == "achevé" and said["autel des ancêtres"] == "achevé" and said["claies de séchage"] == "achevées"
    for name, done in said.items():
        first = name.split()[0]
        plural = first.endswith("s") and first not in ("puits", "enclos")
        assert done.endswith("s") == plural, name
        if first in ("maison", "tour", "place", "pierre", "maisons", "huttes", "fosses", "claies"):
            assert "ée" in done, name


def test_a_clan_of_ours_is_not_sighted_like_a_stranger(monkeypatch):
    st = _tribe()
    st.story = True
    new = chiefs.secede(st, 2)
    st.seen_enemy_tribes.discard(new)
    before = len(st.log.entries)
    st.bands[2].position = offset_to_axial(21, 15)
    monkeypatch.setattr(sim, "is_visible", lambda state, h, me: True)
    sim._note_spotted_enemies(st)
    told = [e.text for e in st.log.entries[before:]]
    assert not any("aperçu" in t for t in told), told
    st.tribes[9] = Tribe(9, "Sannar", 10, False)
    st.bands[9] = Band(9, 9, offset_to_axial(22, 15), 30, 100.0)
    sim._note_spotted_enemies(st)
    assert any("Des Sannar ont été aperçus" in e.text for e in st.log.entries[before:])


def test_the_prowling_nomads_are_strangers_without_a_village(monkeypatch):
    st = _plain_state(tribes=(1, 2, 3))
    me, _site = _village(st, 1, 1, pop=100, col=20)
    st.bands[2] = Band(2, 2, offset_to_axial(23, 15), 40, 300.0)
    chiefs.ensure(st)
    monkeypatch.setattr(guerre, "at_peace", lambda state, a, b: False)
    inst = events.Instance(uid=1, event_id="nomades", tribe_id=1, band_id=1)
    near = lambda: events.check(st, inst, ("foreign_near", 8))  # noqa: E731
    assert near(), "des étrangers sans village"
    st.tribes[2].origin = 1
    assert not near(), "un ancien clan"
    st.tribes[2].origin, st.tribes[2].settled_at = 0, 0
    assert not near(), "un peuple qui a son village"


def test_the_well_tells_the_fever_in_years():
    from src.kora import render_batiments

    st, me, site = _fever()
    lines = render_batiments._effects_here(st, site, "puits", 1)
    assert any("Une fièvre tous les" in line and "sans puits" in line for line in lines), lines
    assert not any("x0," in line for line in lines), lines
    # Sa carte et son panneau aussi (joue : « fièvres x0,6 → x0,48 »).
    said = render_batiments.gain_here(st, site, "puits", 1)
    assert said.startswith("une fièvre tous les ") and "→" in said and "tabilité" in said, said
