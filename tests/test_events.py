"""Evenements en chaines : bien formes, choisis, suivis (ou pas)."""

import random

from src.kora import chiefs, events, learning, tech
from src.kora.clock import Clock
from src.kora.events import EVENTS, Follow
from src.kora.persist import load_game, save_game
from src.kora.sim import new_game
from src.kora.gamestate import GameState
from src.kora.types import Band, Terrain, Tribe
from src.kora.world import make_filled_world, offset_to_axial

# Les conditions et effets connus : les tables du moteur et le vocabulaire
# des systemes (events.condition_kinds / effect_kinds).
EFFECTS = events.effect_kinds()
CONDS = events.condition_kinds()


def _state(player=True):
    world = make_filled_world(60, 30, Terrain.FORET, wrap_x=True)
    tribe = Tribe(1, "Kora", 30, player, knowledge=set(tech.START_KNOWLEDGE), culture="joueur")
    other = Tribe(2, "Tavek", 30, False, knowledge=set(tech.START_KNOWLEDGE) | {"epieu"}, culture="vallee")
    band = Band(1, 1, offset_to_axial(20, 15), 40, 120.0)
    them = Band(2, 2, offset_to_axial(40, 15), 40, 120.0)
    st = GameState(world=world, clock=Clock(), tribes={1: tribe, 2: other}, bands={1: band, 2: them}, story=True)
    world.fill_season(st.clock.season())
    chiefs.ensure(st)
    return st, band


def _all_follows(ev):
    for opt in ev.options:
        yield from opt.follow
        for o in opt.outcomes:
            yield from o.follow


def test_every_event_is_well_formed():
    assert len(EVENTS) >= 30
    for ev in EVENTS.values():
        assert ev.title and ev.text
        assert ev.options or ev.special, ev.id
        for c in ev.conds:
            assert c[0] in CONDS, (ev.id, c)
        for opt in ev.options:
            assert opt.label
            for e in opt.effects:
                assert e[0] in EFFECTS, (ev.id, e)
            for o in opt.outcomes:
                for e in o.effects:
                    assert e[0] in EFFECTS, (ev.id, e)
                for cond, _delta in o.mods:
                    assert cond[0] in CONDS, (ev.id, cond)
        for f in _all_follows(ev):
            assert f.event in EVENTS, (ev.id, f.event)
            assert 0 < f.prob <= 1


def test_follow_ups_are_reachable_and_pulses_have_a_weight():
    followed = {f.event for ev in EVENTS.values() for f in _all_follows(ev)}
    # Programmee par le code de la succession (un ambitieux ecarte).
    followed.add("succession_contestee")
    for ev in EVENTS.values():
        if ev.trigger == "follow" and ev.id != "fievre_retour":
            # fievre_retour : pour les campeurs d'une partie d'avant 2026-12-21
            # (ils reviennent seuls, villages.update_steps).
            assert ev.id in followed, ev.id
        if ev.trigger == "pulse":
            # Poids 0 : devenu une decision (on choisit son moment).
            from src.kora.decisions import REPLACED

            assert ev.weight > 0 or ev.id in REPLACED, ev.id


def test_the_player_gets_a_card_and_chooses():
    st, band = _state()
    inst = events._new_instance(st, EVENTS["visiteurs"], 1, band.id)
    assert events.fire(st, inst)
    assert len(events.pending(st)) == 1
    opts = events.options_for(st, inst)
    assert opts[0]["summary"].startswith("+4 à 7 personnes")
    events.choose(st, inst.uid, 0)
    assert not events.pending(st)
    assert band.population > 40


def test_an_unanswered_card_is_decided_by_default_at_the_deadline():
    st, band = _state()
    inst = events._new_instance(st, EVENTS["visiteurs"], 1, band.id)
    events.fire(st, inst)
    st.tick_count = inst.deadline
    events.weekly(st)
    assert not events.pending(st)
    assert any("Décidé d'office" in e.text for e in st.log.entries)


def test_the_ai_decides_at_once():
    st, _band = _state()
    them = st.bands[2]
    inst = events._new_instance(st, EVENTS["visiteurs"], 2, them.id)
    assert not events.fire(st, inst)
    assert not events.pending(st)


def test_a_follow_up_is_never_certain_and_is_checked_when_it_comes():
    st, band = _state()
    inst = events._new_instance(st, EVENTS["loups"], 1, band.id)
    hits = 0
    st.story_rng = random.Random(4)
    for _ in range(200):
        before = len(events._book(st).scheduled)
        events._schedule(st, Follow("louveteaux", 1.0, (1, 1)), inst) if st.story_rng.random() < 0.35 else None
        hits += len(events._book(st).scheduled) - before
    assert 40 < hits < 110
    # Une suite dont la condition ne tient plus n'arrive pas.
    st.tribes[1].flags["louveteaux"] = -1
    st.tick_count += 2
    events.weekly(st)
    assert not events.pending(st)


def test_the_wolves_can_give_dogs():
    st, band = _state()
    inst = events._new_instance(st, EVENTS["louveteaux"], 1, band.id)
    events.fire(st, inst)
    events.choose(st, inst.uid, 0)
    assert "louveteaux" in st.tribes[1].flags
    st.tribes[1].knowledge.update(("epieu", "domestication"))
    assert learning.status(st, 1, "chiens") == "disponible"


def test_outcome_chances_follow_knowledge():
    st, band = _state()
    inst = events._new_instance(st, EVENTS["loups"], 1, band.id)
    plain = events.options_for(st, inst)[0]["summary"]
    st.tribes[1].knowledge.update(("epieu", "arc"))
    wise = events.options_for(st, inst)[0]["summary"]
    assert plain != wise
    assert int(wise.split(" %")[0]) > int(plain.split(" %")[0])


def test_succession_offers_the_candidates():
    st, band = _state()
    st.bands[3] = Band(3, 1, offset_to_axial(22, 15), 30, 90.0)
    chiefs.ensure(st)
    heart = chiefs.chief_band(st, 1)
    chiefs.leader_dies(st, heart, "de vieillesse")
    cards = events.pending(st)
    assert cards and cards[0].event_id == "succession"
    opts = events.options_for(st, cards[0])
    assert len(opts) >= 2
    events.choose(st, cards[0].uid, 1)
    assert chiefs.chief_band(st, 1).id == opts[1]["band"]


def test_pending_cards_are_saved(tmp_path):
    world = make_filled_world(40, 20, Terrain.FORET, wrap_x=True)
    st = new_game(world)
    inst = events._new_instance(st, EVENTS["visiteurs"], 1, 1)
    events.fire(st, inst)
    path = tmp_path / "kora.json"
    save_game(st, path, {})
    loaded, _ = load_game(path, world)
    assert [p.event_id for p in events.pending(loaded)] == ["visiteurs"]
    assert loaded.story


def test_a_card_waits_for_the_player_long_enough_to_be_read():
    """2026-12-20 : le temps ne s'arrete plus seul pour une carte ; a la
    vitesse 5 (dix semaines par seconde), elle attend le joueur 5 s (un an),
    une carte pressee 2,6 s (une demi-annee), au moins (events.card_weeks)."""
    from src.kora.clock import WEEKS_PER_SECOND

    fast = WEEKS_PER_SECOND[5]
    for ev in events.EVENTS.values():
        # Celles-ci ont leur delai (test_a_card_does_not_outlive_its_question).
        if len(ev.options) == 1:
            continue
        for week in range(52):
            # Aucune question a plusieurs choix ne se ferme en moins de 2,5 s,
            # meme au bout de sa saison (2026-12-21, le deuxieme testeur).
            assert events.card_weeks(ev, week) >= 2.5 * fast, (ev.id, week)
        if ev.deadline >= events.CARD_PRESSED and any(c[0] == "season" for c in ev.conds):
            continue
        weeks = events.card_weeks(ev)
        assert weeks >= (2.5 if ev.deadline < events.CARD_PRESSED else 5) * fast, (ev.id, weeks)
        assert weeks >= ev.deadline
        if ev.mood == "danger":
            assert weeks >= 3.9 * fast, (ev.id, weeks)


def test_a_card_is_decided_when_it_says_not_before():
    """Le testeur 2 de la 0.37 : deux cartes a « 8 sem. », l'une decidee la
    semaine d'apres (la cinquieme carte chassait la plus ancienne). Les cartes
    qu'un an peut apporter (PLAYER_GAP) tiennent toutes."""
    assert events.MAX_PENDING * events.PLAYER_GAP >= 2 * events.CARD_WEEKS


def test_a_card_does_not_outlive_its_question():
    """Le testeur 2 de la 0.37 : « Manger les semences ? » des mois apres la
    recolte ; un choix unique qui gardait vingt personnes dehors un an."""
    assert events.card_weeks(EVENTS["fievre_retour"]) == EVENTS["fievre_retour"].deadline
    # Une maladie n'attend pas un an (2026-12-21), et pas huit semaines non plus
    # (0,8 s a la vitesse 5 : le deuxieme testeur ne l'a pas vue) : neuf mois.
    for eid in ("fievre", "fievre_gagne", "fievre_village"):
        assert events.card_weeks(EVENTS[eid]) == events.CARD_GRAVE_WEEKS < events.CARD_WEEKS, eid
    wolves = EVENTS["loups"]
    assert events.card_weeks(wolves, 26) == 26, "de l'automne à la fin de l'hiver"
    assert events.card_weeks(wolves, 50) == events.CARD_PRESSED_WEEKS, "jamais moins : le temps de la lire"
    assert events.card_weeks(EVENTS["etrangers"], 10) == events.CARD_WEEKS


def test_a_war_withdraws_the_friendly_offers():
    """Le testeur 2 de la 0.37 : l'offre d'alliance d'avant la guerre,
    acceptee d'office, annulait sa guerre sans le dire."""
    from src.kora import diplo, guerre

    st = new_game(make_filled_world(60, 40, Terrain.VALLEE, wrap_x=True))
    other = next(t for t in st.tribes if t != st.viewer)
    diplo.make_contact(st, st.viewer, other)
    band = next(b for b in st.bands.values() if b.tribe_id == st.viewer)
    inst = events._new_instance(st, EVENTS["offre_alliance"], st.viewer, band.id, {"other": other})
    assert events.fire(st, inst)
    events.weekly(st)
    assert events.find(st, inst.uid) is not None, "en paix, elle attend"
    guerre.declare_war(st, st.viewer, other)
    events.weekly(st)
    assert events.find(st, inst.uid) is None
    assert not diplo.has_pact(st, st.viewer, other, "alliance")
    assert any("plus rien à décider (la guerre a commencé)" in e.text for e in st.log.entries)
