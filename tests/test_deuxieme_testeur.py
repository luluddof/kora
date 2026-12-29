"""APRES LE DEUXIEME TESTEUR AVEUGLE (2026-12-21,
docs/superpowers/specs/2026-12-21-les-generations.txt section 7) : le choix
d'office annonce est celui qui se fait, et le plus prudent quand le prevu est
ferme ; un resultat dit ses morts ; une carte grave se lit ; l'alerte d'un clan
qui part dit le geste ; envoyer un clan au village dit ce qui manquera ; un
clic sur un conseil donne l'ordre ; un clan indocile ne marche pas vers la faim ;
la croissance d'un village dit ses causes."""

import re

import pygame
import pytest

from src.kora import ai, bands, chiefs, events, learning, objectifs, orders, points, population, render, render_fiche, render_village, sim, sites, tech, theme, villages
from src.kora.events import EVENTS
from src.kora.gamestate import GameState
from src.kora.sim import hover_lines
from src.kora.types import Band, Terrain, Tribe, stay_order
from src.kora.world import axial_to_offset, make_filled_world, offset_to_axial
from test_corrections_contenu import _plain_state
from test_ecran_leger import _frames, _mine, _play, _state, mouse  # noqa: F401
from test_emancipation import _tribe
from test_ost_siege import _village

# La planete n'est qu'un fond pour ces essais (conftest._planete_simple).
pytestmark = pytest.mark.planete_simple


def _inst(st, event_id, band, **names):
    return events._new_instance(st, EVENTS[event_id], band.tribe_id, band.id, {"other": 2, "rival": band.id, **names})


def _fever(stock=2.0, pop=200):
    st = _plain_state(tribes=(1,))
    st.story = True
    me, site = _village(st, 1, 1, pop=pop, col=20)
    chiefs.ensure(st)
    me.stock = stock * pop
    population.sweep(st)
    return st, me, site


def _dead_in(chips) -> int:
    """Les morts au pire que disent les pastilles d'un choix : chaque issue
    commence par sa chance ; les morts surs s'ajoutent a la pire."""
    groups, now = [0], 0
    sure = None
    for chip in chips:
        if chip[1] == "chance":
            if sure is None:
                sure = groups.pop()
            groups.append(0)
            continue
        said = re.search(r"(\d+)(?: à (\d+))? morts?", chip[0])
        pct = re.search(r"(\d+) % de la bande meurt", chip[0])
        if said:
            now = int(said.group(2) or said.group(1))
        elif pct:
            now = int(pct.group(1))
        else:
            continue
        groups[-1] += now
    return (sure or 0) + max(groups, default=0)


# --- 1. le choix d'office annonce est celui qui se fait ----------------------------------


def test_the_fever_without_food_is_answered_by_the_safest_choice():
    """V0011 et V0045 : « le choix 1 sera fait d'office », les vivres
    manquaient, et le jeu prenait les rites (30 % de 16 morts)."""
    st, me, _site = _fever(stock=10.0)
    inst = _inst(st, "fievre_village", me)
    # Les vivres y sont : le plus prudent (le camp, 2 % de morts, contre 3 %
    # pour veiller ; le troisieme testeur, V0006 : test_troisieme_testeur_cartes).
    assert events.default_index(st, inst) == 2
    me.stock = 2.0 * me.population
    assert events.light_options(st, inst)[0]["blocked"]
    assert events.default_index(st, inst) == 2
    assert events.fire(st, inst)
    events.decide_default(st, inst.uid)
    said = [e.text for e in st.log.entries]
    office = next(t for t in said if t.startswith("Décidé d'office"))
    assert "Un cinquième du village part camper" in office and "Impossible : « Veiller et nourrir les malades » (il faut 4 semaines de vivres)" in office, office
    assert population.camped(me)


def test_the_card_names_the_office_choice_whole():
    """Joue le 2026-12-21 : « ... le choix 3 (Un cinquieme du village part
    camper au loin) sera fait d'offi... »."""
    st, me, _site = _fever(stock=2.0)
    inst = _inst(st, "fievre_village", me)
    assert events.fire(st, inst)
    play = _play(st)
    play.ui["event_open"] = inst.uid
    _frames(play, 2)
    modal = play.renderer.event_hits["modal"]
    said = modal["deadline"]
    assert said.startswith("D'office dans 39 semaines : le choix 3 (Un cinquième du village part camper au loin)"), said
    font = theme.font("mini")
    label = max((opt.label for ev in EVENTS.values() for opt in ev.options), key=lambda s: font.size(s)[0])
    longest = said.replace("Un cinquième du village part camper au loin", label)
    assert label in longest and font.size(longest)[0] <= modal["box"][2] - 160, longest


def test_founding_names_what_is_really_missing():
    """Joue le 2026-12-21 : V disait « Il faut connaitre Premieres
    semailles » a un peuple qui le sait ; il manque le grand tournant."""
    st = _plain_state(tribes=(1,))
    band = Band(1, 1, offset_to_axial(20, 15), 40, 400.0)
    st.bands[1] = band
    st.tribes[1].knowledge.discard("sedentarite")
    st.tribes[1].knowledge.discard("semis")
    assert "Premières semailles" in villages.found_block(st, 1)
    st.tribes[1].knowledge.add("semis")
    assert villages.found_block(st, 1) == "Il faut adopter la sédentarité (Savoirs)"


def test_the_whole_catalogue_never_takes_the_next_choice_of_the_list():
    """Chaque carte a plusieurs choix : jamais un choix ferme ; le plus
    prudent des choix ouverts (le moins de gens perdus au pire : option_risk ;
    le troisieme testeur : test_troisieme_testeur_cartes), le prevu a egalite ; et
    les morts au pire que disent ses pastilles (comme le joueur les lit) ne
    passent jamais celles d'un choix ouvert ou personne d'autre n'est perdu."""
    st, me, _site = _fever(stock=8.0)
    st.bands[2] = Band(2, 1, offset_to_axial(24, 15), 60, 500.0)
    chiefs.ensure(st)
    seen = killers = planned = 0
    for ev in EVENTS.values():
        if ev.special or len(ev.options) < 2:
            continue
        inst = _inst(st, ev.id, me)
        chips = [events.summary_chips(st, inst, opt) for opt in ev.options]
        room = events.food_room(st, inst)
        risk = {i: events.option_risk(st, inst, opt, room) for i, opt in enumerate(ev.options)}
        rank = {i: (round(r["lost"], 2), round(r["mean"], 2), round(r["dead"], 2)) for i, r in risk.items()}
        wanted = max(range(len(ev.options)), key=lambda i: (ev.options[i].ai, -i))
        for closed in range(1 << len(ev.options)):
            opts = [{"label": opt.label, "blocked": "fermé" if closed >> i & 1 else ""} for i, opt in enumerate(ev.options)]
            left = [i for i, o in enumerate(opts) if not o["blocked"]]
            if not left:
                continue
            got = events.default_index(st, inst, opts)
            assert got in left, (ev.id, closed)
            assert rank[got] == min(rank[i] for i in left), (ev.id, closed, rank)
            if wanted in left and rank[wanted] == rank[got]:
                assert got == wanted, (ev.id, closed)
                planned += 1
            seen += 1
            killers += any(_dead_in(c) for c in chips)
            plain = [i for i in left if risk[i]["lost"] == risk[i]["dead"] and not risk[i]["hunger"]]
            if got in plain:
                assert _dead_in(chips[got]) <= min(_dead_in(chips[i]) for i in plain), (ev.id, got, chips)
    assert seen > 50 and killers > 10 and planned > 50


def test_every_loss_of_a_card_has_its_price():
    """Un effet nouveau qui coute se compte (events.toll) : sinon le choix le
    plus prudent se tromperait en silence."""
    st, me, _site = _fever(stock=8.0)
    clan = _tribe().bands[3]
    for ev in EVENTS.values():
        for opt in ev.options:
            for effect in [*opt.effects, *(e for o in opt.outcomes for e in o.effects)]:
                if events.effect_tone(effect) == "perte" or effect[0] in ("fievre_morts", "fievre_camp", "clan_freres", "clan_reste", "secede"):
                    assert sum(events.toll(st, _inst(st, ev.id, me), effect)) > 0, (ev.id, effect)
    assert clan.population


def test_a_clan_is_not_sent_by_default_to_a_village_that_will_starve(monkeypatch):
    st = _tribe()
    st.story = True
    st.tribes[1].prestige = 60
    inst = _inst(st, "clan_depart", st.bands[3])
    opts = [{"label": "", "blocked": "le monde est plein"}, {"label": "", "blocked": ""}, {"label": "", "blocked": ""}]
    monkeypatch.setattr(villages, "low_with", lambda *a: 5.0)
    assert events.default_index(st, inst, opts) == 1
    monkeypatch.setattr(villages, "low_with", lambda *a: -8.0)
    assert events.default_index(st, inst, opts) == 2


# --- 2. le resultat dit les morts ---------------------------------------------------------


def test_the_result_of_a_card_tells_its_dead():
    """N1044 : « La fièvre recule : −400 vivres » taisait 8 morts."""
    st, me, _site = _fever(stock=10.0)
    n = me.population
    text = events.resolve(st, _inst(st, "fievre_village", me), 0)
    dead = n - me.population
    assert dead == 6 and f"{dead} morts" in text and "vivres" in text, text
    # Le camp au loin n'est ni mort ni parti.
    n = me.population
    text = events.resolve(st, _inst(st, "fievre_village", me), 2)
    dead = n - me.population - population.camped(me)
    assert f"{dead} mort" in text and "personnes" not in text, text


def test_every_card_that_kills_or_sends_away_says_so():
    """Tout le catalogue, chaque choix, chaque issue : le journal dit autant de
    morts que le compte de l'annee, et autant de partis."""
    told = 0
    for ev in EVENTS.values():
        if ev.special:
            continue
        for k, opt in enumerate(ev.options):
            for o in opt.outcomes or (None,):
                kinds = {e[0] for e in (*opt.effects, *(o.effects if o is not None else ()))}
                if not kinds & {"pop", "pop_pct", "fievre_morts", "fievre_camp", "secede", "clan_freres"}:
                    continue
                st = _tribe()
                st.story = True
                st.tribes[1].prestige = 60
                me = st.bands[3]
                population.sweep(st)
                old = events._roll
                events._roll = lambda state, inst, outcomes, o=o: o
                try:
                    before = population.year_row(st, 1)
                    text = events.resolve(st, _inst(st, ev.id, me), k)
                finally:
                    events._roll = old
                now = population.year_row(st, 1)
                dead, gone = (now[i] - before[i] for i in (population.DEAD, population.LEFT))
                if dead:
                    told += 1
                    assert re.search(rf"\b{dead} morts?\b", text), (ev.id, k, dead, text)
                if gone and text:
                    told += 1
                    assert str(gone) in text, (ev.id, k, gone, text)
    assert told >= 15


# --- 3. le temps de repondre --------------------------------------------------------------


def test_the_question_of_the_seeds_comes_early_and_lasts_until_the_sowing():
    """N0503 : 1,5 seconde a la vitesse 3 pour « Manger les semences ? »."""
    st, me, site = _fever(stock=20.0)
    st.tribes[1].player = True
    site.data.seed = 500.0
    site.data.forage = {k: 40.0 for k in ("printemps", "ete", "automne", "hiver")}
    st.clock.week = 30
    left = villages.sow_in(st, site.hex)
    assert villages.food_low(st, site, me)[1] < 0 and villages.famine_near(st, site, me), "la faim est en vue : on demande déjà"
    inst = _inst(st, "semences", me)
    assert events.fire(st, inst) and inst.deadline - st.tick_count == left - 1 >= 20
    # Les semences en terre, ou mangees : plus rien a demander.
    site.data.seed = 0.0
    assert events.over_reason(st, inst)
    site.data.seed = 500.0
    # Trop pres des semailles : la carte se fermerait avant d'etre lue.
    st.clock.week = 48
    assert villages.sow_in(st, site.hex) < villages.SEED_ASK_LEAST and not villages.famine_near(st, site, me)


# --- 5. l'alerte d'un clan qui va partir --------------------------------------------------


def _leaving():
    st = _tribe()
    st.tribes[1].player = True
    clan, other = st.bands[2], st.bands[3]
    other.loyalty, other.autonomy = 95.0, 0.0
    clan.loyalty, clan.autonomy = 45.0, 100.0
    return st, clan


def test_the_alert_of_a_leaving_clan_says_the_gesture_and_opens_it():
    """N0754 : la bulle redisait le titre, et le clic montrait la bande du chef."""
    st, clan = _leaving()
    villages.site_of(st, st.bands[1]).data.buildings["huttes"] = 12
    row = next(a for a in objectifs._alertes(st, st.tribes[1]) if a["key"] == f"part:{clan.id}")
    assert row["action"] == f"clan_open:{clan.id}"
    assert "Honorer" in row["tip"] and chiefs.honor_text(st, clan) in row["tip"]
    assert "au village (Maj + clic dessus)" in row["tip"] and "avant la récolte" in row["tip"], row["tip"]


def test_the_click_on_the_alert_opens_the_tab_on_this_clan():
    st = _state()
    me = _mine(st)
    twin = Band(900, me.tribe_id, offset_to_axial(20, 20), 30, 300.0)
    twin.fu, twin.fv = points.center(twin.position)
    st.bands[900] = twin
    chiefs.ensure(st)
    play = _play(st)
    play.selected = me.id
    assert play.side_click("clan_open:900")
    _frames(play, 2)
    assert play.side_panel == "tribu" and play.selected == 900 and play.ui["tribe_pick"] == 900


def test_the_words_of_the_attachment_do_not_contradict_the_delay():
    """« à 60 et plus, il ne part pas » a cote de « attachement 65 : il part
    dans 9 mois »."""
    st, clan = _leaving()
    clan.loyalty, clan.autonomy = 65.0, 90.0
    st.tribes[1].prestige = 0
    view = chiefs.clan_view(st, clan)
    assert view["months"], view
    told = " ".join(render_fiche.chiefs_words(view))
    assert "ne part pas" not in told and "il part" in told and "baisse" in told, told


# --- 6. envoyer un clan vivre au village --------------------------------------------------


def test_shift_on_the_village_says_what_will_lack_before_the_click():
    st = _tribe()
    st.tribes[1].player = True
    home, clan = st.bands[1], st.bands[2]
    home.stock, clan.stock = 200.0, 20.0
    rows = orders.join_lines(st, clan, home)
    site = villages.site_of(st, home)
    low = villages.low_with(st, site, home, [clan])
    assert low < 0 and rows[0] == f"Maj + clic : vivre à {villages.name(site)}"
    assert rows[2].lower() == orders._village_low(st, home, [clan]).lower() and "il manquera" in rows[2], rows
    assert f"{home.population} → {home.population + clan.population} habitants" in rows[1]
    assert len(rows) <= 3
    # La bulle du lieu devient celle du geste : rien de plus a l'ecran.
    assert hover_lines({"join": rows, "terrain_fr": "Vallée"}) == rows
    clan.loyalty = 10.0
    assert orders.join_lines(st, clan, home) == [orders.INDOCILE]
    assert orders.join_lines(st, home, home) == [] and orders.join_lines(st, home, clan) == []


def test_the_bubble_comes_with_shift_and_leaves_with_it(mouse):  # noqa: F811
    st = _state()
    me = _mine(st)
    col, row = axial_to_offset(me.position)
    twin = Band(900, me.tribe_id, offset_to_axial(col + 3, row), 30, 300.0)
    twin.fu, twin.fv = points.center(twin.position)
    st.bands[900] = twin
    chiefs.ensure(st)
    play = _play(st)
    play.selected = 900
    _frames(play, 2)
    mouse.at = tuple(int(v) for v in play.renderer.pawn_spots[me.id][:2])
    mouse.mods = pygame.KMOD_LSHIFT
    _frames(play, 3)
    card = play.renderer._hover_card
    assert card is not None and card[0]["join"][0].startswith("Maj + clic : rejoindre"), card
    mouse.mods = 0
    _frames(play, 3)
    card = play.renderer._hover_card
    assert card is None or not card[0]["join"]


# --- 7. le repere du conseil ---------------------------------------------------------------


def test_a_click_on_the_mark_of_an_advice_gives_the_order_even_on_a_camp_of_mine():
    """N0341 a N0352 : le clic choisissait l'autre clan, aucun ordre, 4 morts."""
    st = _state()
    me = _mine(st)
    col, row = axial_to_offset(me.position)
    twin = Band(900, me.tribe_id, offset_to_axial(col + 4, row), 30, 300.0)
    twin.fu, twin.fv = points.center(twin.position)
    st.bands[900] = twin
    chiefs.ensure(st)
    play = _play(st)
    play.selected = me.id
    _frames(play, 2)
    at = tuple(int(v) for v in play.renderer.pawn_spots[900][:2])
    play.renderer.my_marks = [{"kind": "advice", "at": at, "text": "", "hex": twin.position, "band": me.id}]
    play.click_map(*at, False)
    assert play.selected == me.id and me.path and me.path[-1] == twin.position
    # Le repere d'une AUTRE bande que la choisie n'est pas un ordre.
    me.path, me.order = [], stay_order()
    play.renderer.my_marks = [{"kind": "advice", "at": at, "text": "", "hex": twin.position, "band": 12345}]
    play.click_map(*at, False)
    assert not me.path and play.selected == 900


def test_the_forecast_of_an_advice_counts_the_band_that_already_eats_there():
    """Le conseil se juge par bands.forecast : les bouches d'une autre bande
    au lieu conseille, et sa part de la reserve, y sont comptees."""
    import copy

    st = _tribe(settled=False)
    st.tribes[1].player = True
    goer, eater = st.bands[2], st.bands[3]
    eater.position, eater.population = offset_to_axial(34, 15), 60
    eater.fu, eater.fv = points.center(eater.position)
    spot = copy.copy(goer)
    spot.path = [offset_to_axial(c, 15) for c in range(25, 35)]
    crowded = bands.forecast(st, spot)["low"]
    eater.position = offset_to_axial(70, 15)
    eater.fu, eater.fv = points.center(eater.position)
    st.world.__dict__.pop("_prov_memo", None)
    assert bands.forecast(st, spot)["low"] > crowded


# --- 8. un clan indocile ne marche pas vers la faim ----------------------------------------


def _valley_in_the_desert(pop=40, stock=400.0):
    world = make_filled_world(60, 30, Terrain.DESERT, wrap_x=True)
    home = offset_to_axial(20, 15)
    for h in world.hexes_in_radius(home, 3):
        c, r = axial_to_offset(h)
        world._terrains[r][c] = Terrain.VALLEE
    st = GameState(
        world=world, clock=sim.Clock(),
        tribes={1: Tribe(1, "Kora", 40, True, knowledge=set(tech.START_KNOWLEDGE), culture="joueur")},
        bands={1: Band(1, 1, offset_to_axial(45, 15), 90, 300.0), 2: Band(2, 1, home, pop, stock)}, next_band_id=10,
    )
    st.tribes[1].player = True
    st.clock.week = 41
    world.fill_season(st.clock.season())
    chiefs.ensure(st)
    clan = st.bands[2]
    clan.loyalty = 10.0
    assert not chiefs.obeys(st, clan)
    return st, clan


def test_an_unruly_clan_stays_in_the_valley_that_feeds_it():
    """N0823 et N0849 : en plein hiver, il quittait seul une vallee pour un
    desert, et il y mourait."""
    st, clan = _valley_in_the_desert()
    here = clan.position
    assert bands.forecast(st, clan)["short"] < 1, "il y passe l'hiver"
    for _ in range(16):
        st.tick_count += 1
        ai.decide_ai(st)
        assert not clan.path, "il quitte la vallée qui le nourrit"
    assert clan.position == here


def test_an_unruly_clan_stops_a_march_that_leads_to_hunger():
    st, clan = _valley_in_the_desert()
    assert bands.set_goto(st, 2, offset_to_axial(30, 15)) and clan.path
    assert bands.forecast(st, clan)["dead"] >= 1
    for _ in range(4):
        st.tick_count += 1
        ai.decide_ai(st)
    assert not clan.path


# --- 9. pourquoi le village grandit ou diminue ---------------------------------------------


def test_the_growth_of_a_village_says_its_causes_by_the_same_rule():
    st, me, site = _fever(stock=30.0)
    st.tribes[1].player = True
    site.data.forage = {k: 100.0 for k in ("printemps", "ete", "automne", "hiver")}
    why = villages.growth_causes(st, me)
    assert round(villages._year(me, why["born"] / population.MONTHS, population.deaths_due(me, infants=False)), 6) == round(villages.year_growth(st, me), 6)
    # Un grenier vide avant la recolte : le frein le plus lourd, et son geste.
    me.stock = 1.0 * me.population
    st.__dict__.pop("_food_low", None)
    why = villages.growth_causes(st, me)
    assert why["causes"][0][0] < 0 and "avant la récolte, il manquera" in why["causes"][0][1], why
    assert "grenier" in why["do"]
    weights = [abs(v) for v, _t in why["causes"]]
    assert weights == sorted(weights, reverse=True) and len(weights) <= villages.CAUSES_SAID
    rows = render_village.growth_rows(st, me)
    assert rows[0][0].startswith("En un an, sans famine : ") and "naissance" in rows[0][0] and "mort" in rows[0][0]
    assert len(rows) <= 6 and rows[-1][0].startswith("Pour grandir : ")
    # Une bulle a six lignes : au-dela, « Alt : la suite » cachait le geste (joue).
    for text, _col in rows:
        assert len(theme.wrap(theme.font("petit"), text, 360 - 24)) == 1, text
    # Joue : les definitions d'Alt (stabilite, maison longue) prenaient la
    # place du geste.
    lines = [("Stabilité", theme.C.lin)] * (theme.TIP_ROWS - 1) + [("Pour grandir : remplir le grenier.", theme.C.lin)]
    assert len(theme.with_terms(lines)) > len(lines)
    assert [row[0] for row in theme._short_rows(lines, 360, True, theme.TIP_ROWS)] == [text for text, _col in lines]


def test_la_recolte_dit_d_ou_elle_vient():
    """« Récolte x3,07 » : trois ecrans et une calculette pour la retrouver (2026-12-29). La bulle dit chaque cause, par la regle meme."""
    st, _me, site = _fever(stock=30.0)
    tout = 1.0
    for _dit, m in villages.yield_parts(st, site):
        tout *= m
    assert abs(tout - villages.yield_mult(st, site)) < 1e-9
    rows = render_village.yield_rows(st, site)
    assert f"{tout:.2f}".replace(".", ",") in rows[0][0] and len(rows) == 1 + sum(abs(m - 1.0) >= 0.005 for _d, m in villages.yield_parts(st, site))


def test_the_rationing_and_the_crowd_are_named_when_they_brake():
    st, me, site = _fever(stock=30.0)
    st.tribes[1].player = True
    site.data.forage = {k: 300.0 for k in ("printemps", "ete", "automne", "hiver")}
    before = villages.year_growth(st, me)
    st.tribes[1].ration_until = st.tick_count + 20
    names = [name for name, _v in tech.sources_of(st.tribes[1], "births")]
    tech.invalidate()
    told = " ".join(t for _v, t in villages.growth_causes(st, me)["causes"])
    if names:
        assert villages.year_growth(st, me) < before and names[0][1:] in told, told
    site.data.buildings = {}
    assert villages.crowd_growth(st, site, me) < 1.0
    told = " ".join(t for _v, t in villages.growth_causes(st, me)["causes"])
    assert "sans toit" in told, told


# --- 10. les textes ------------------------------------------------------------------------


def test_a_village_founded_today_is_not_two_years_old():
    """N0400 : « Un village tenu 2 ans (2/2) » le premier jour : l'annee de la
    fondation se lisait comme une semaine."""
    st = _plain_state(tribes=(1,))
    st.tick_count, st.clock.year = 52 * 7 + 12, 8
    _me, site = _village(st, 1, 1, col=20)
    assert site.founded == 8 and sites.oldest_village_years(st, 1) == 0 == sites.oldest_camp_years(st, 1)
    cond = next(c for c in tech.TECHS["jachere" if "jachere" in tech.TECHS else "champs"].conds if c.kind == "village_years")
    assert learning.cond_progress(st, st.tribes[1], cond)[0] == 0
    st.clock.year = 11
    assert sites.oldest_village_years(st, 1) == 3


def test_a_card_never_calls_a_village_your_band():
    """W0129 et W0257 : « On murmure dans votre bande », dit d'un village."""
    st, me, site = _fever()
    inst = _inst(st, "tresor_convoite", me)
    assert events.names(st, inst)["band"] == site.name
    assert render.finder_word(st, me) == "votre village", "le repere de Tab (joue)"
    assert "votre bande" not in events.text_for(st, inst) and f"à {site.name}" in events.text_for(st, inst)
    st.bands[7] = Band(7, 1, offset_to_axial(30, 15), 30, 100.0)
    chiefs.ensure(st)
    for event_id in ("tresor_convoite", "fievre_village", "semences"):
        inst = _inst(st, event_id, me)
        told = events.text_for(st, inst) + events.who_line(st, inst)
        assert "bande du chef" not in told and "votre bande" not in told, told


def test_the_first_village_says_who_leads_the_old_band_of_the_chief():
    """N0363 et N0392 : le chef gouverne le premier village, le chef de ce clan
    prend son ancienne bande ; les deux clans, nommes par leur chef, semblaient
    echanger leurs noms, et rien ne le disait."""
    st = _tribe(settled=False)
    st.tribes[1].player = True
    heart = chiefs.chief_band(st, 1)
    settler = st.bands[2] if heart.id != 2 else st.bands[3]
    chief, local = heart.leader.name, settler.leader.name
    settler.population = 60
    sites.make_camp(st, settler.id)
    assert villages.found_preview(st, settler.id)["chief_comes"] == (chief, local)
    assert villages.found(st, settler.id)
    assert settler.leader.name == chief and heart.leader.name == local
    said = " ".join(e.text for e in st.log.entries)
    assert f"{chief} s'installe au village et y gouverne ; {local} mène maintenant son ancienne bande." in said, said
