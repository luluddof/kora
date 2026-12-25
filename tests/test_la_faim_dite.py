"""Ce que le jeu dit de la faim, et ses conseils (tour 8 quater, 2026-12-12, les
testeurs aveugles A et B sur la fusion du tour 8 ter ; spec
2026-12-04-les-nombres-qui-se-contredisent, section 10.20) :
  - une bande de 79, « −55 en hiver », quinze semaines sans un conseil : coupee en
    deux, aucune moitie ne trouvait de terre, et le plan s'arretait la ; coupee
    en trois a la main, elle passait (le plan scinde aussi une moitie) ;
  - « une moitie a chaque repere » : le clan laisse au campement « passait »
    pour le plan, a moins d'une semaine de vivres, et retombait dans la faim la
    semaine d'apres (le plan demande une marge a qui reste, ou dit la limite) ;
  - un tout petit manque : « à la limite » dans l'alerte, la barre et le
    Journal, « −2 au printemps » en rouge sur la fiche (un manque se dit avec
    ses morts, partout) ; la nouvelle « Disette » ne nommait qu'une bande, et
    disait « à la limite » quand personne ne devait mourir ;
  - Deposer changeait la prevision sans dire que le clan voisin mangeait aussi
    au campement ; « sa part de la cache comprise » ; deux nombres pour le
    campement dans la meme bulle ; « il manque 4 / sem. » en rouge a cote de
    « passe l'hiver ».
Chaque test echoue sur le code d'avant (4a2d555) et passe apres.
"""
import copy
import os
from pathlib import Path

import pytest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from src.kora import bands, objectifs, orders, population, situations
from src.kora.situations import drain
from test_les_gestes_et_les_comptes import _camp_with_a_mate, _fresh, _plan_done, _resize
from test_nombres import _frames, _played, _savanna, _shown, _starving_next_to_the_chief

# La planete n'est qu'un fond pour ces essais (conftest._planete_simple).
pytestmark = pytest.mark.planete_simple


def _only_small_lands(monkeypatch, most: int) -> None:
    """Aucune terre a portee pour une bande de plus de `most` personnes (le
    testeur B : 79 bouches, et aucune terre pour la moitie) ; les autres
    cherchent comme avant (la vraie recherche, la vraie prevision)."""
    real = situations._land_search_steps

    def search(state, band, prov, reserved=(), prefer=()):
        if band.population > most:
            return None
        return (yield from real(state, band, prov, reserved, prefer))

    monkeypatch.setattr(situations, "_land_search_steps", search)


def _big_hungry_clan(monkeypatch, pop: int = 64):
    """Le clan affame de l'hiver d'une vallee, grandi a `pop` bouches ; une
    terre a portee seulement pour un quart ; Reunir ne le sauve pas."""
    st, play, band, clan = _starving_next_to_the_chief()
    _resize(clan, pop)
    _only_small_lands(monkeypatch, pop // 4 + 1)
    _fresh(st)
    return st, play, band, clan


def test_a_big_band_is_told_to_split_in_three_from_the_start(monkeypatch):
    """DEFAUT 1 (le testeur B, an 3 : la bande d'Ilta reunie, 79 bouches, « −55
    en hiver » ; quinze semaines sans un conseil ni un arret du temps, pas meme
    « aucun geste sûr » ; Scinder a la main, puis le conseil « une moitie a
    chaque repere » : tout le monde passait). Le plan scinde aussi une
    moitie : le conseil vient des le debut ; le premier geste (la touche S,
    comme l'ecran la joue) choisit la moitie a scinder encore, dont le
    conseil suit avec les memes reperes ; l'arret du temps a son geste ;
    joue, le conseil sauve le clan."""
    st, play, band, clan = _big_hungry_clan(monkeypatch)
    tip = situations.plan_of(st, clan)[0]
    assert tip["kind"] == "scinder" and tip.get("again") is not None, tip["text"]
    assert tip["short"].startswith("Scinder en "), tip["short"]
    assert play.hunger_gestures(clan), "l'arrêt de la faim : un geste existe"
    chips = [c[1] for c in objectifs.band_food(st, clan)["chips"]]
    assert tip["short"] in chips, chips
    marks = {st.world.canonicalize(m["hex"]) for m in tip["marks"]}
    # Le premier geste, comme le joueur : la touche S sur la fiche.
    before = set(st.bands)
    play.selected = clan.id
    play.band_action("split")
    _frames(play, 2)
    new = next(iter(set(st.bands) - before))
    pair = (clan.id, new)
    assert play.selected == pair[tip["again"]], (play.selected, pair, tip["again"])
    _plan_done(st, play)
    # Chaque moitie a scinder encore recoit son conseil : les memes reperes.
    for _round in range(3):
        todo = [b for b in sorted(st.bands.values(), key=lambda b: b.id) if b.tribe_id == st.viewer and b.id in pair + tuple(set(st.bands) - before)]
        nxt = [(b, situations.plan_of(st, b)[0]) for b in todo if situations.plan_of(st, b) and situations.plan_of(st, b)[0]["kind"] == "scinder"]
        if not nxt:
            break
        b, sub = nxt[0]
        assert {st.world.canonicalize(m["hex"]) for m in sub["marks"]} <= marks, ("un autre repere", sub["text"])
        known = set(st.bands)
        play.selected = b.id
        play.band_action("split")
        _frames(play, 2)
        before |= known
        _plan_done(st, play)
    # Toutes les parts marchent a un repere montre, ou restent.
    mine = [b for b in st.bands.values() if b.tribe_id == st.viewer and b.id != band.id]
    assert len(mine) >= 3, [b.population for b in mine]
    goals = {st.world.canonicalize(b.path[-1]) for b in mine if b.path}
    assert goals and goals <= marks, (goals, marks)


def test_the_split_in_three_played_saves_the_clan(monkeypatch):
    """Le conseil « Scinder en trois » JOUE (la regle : un test de conseil joue
    le conseil) : chaque part a son repere, trente semaines ; moins de morts
    que sans rien faire, et aucune la ou le conseil dit qu'elles passent."""
    st, play, band, clan = _big_hungry_clan(monkeypatch)
    tip = situations.plan_of(st, clan)[0]
    assert tip["kind"] == "scinder" and tip.get("again") is not None, tip["text"]
    o = copy.deepcopy(st)
    _fresh(o)
    # Les deux gestes, comme le plan les donne (le second : le plan refait).
    first = bands.split_band(o, clan.id)
    for bid, hx in situations.split_orders(o, tip, (clan.id, first)):
        if hx is not None:
            assert bands.set_goto(o, bid, hx)
    for _round in range(2):
        _fresh(o)
        plan = situations._winter_plan(o, o.viewer)
        todo = [(bid, t[0]) for bid, t in sorted(plan.items()) if t and t[0]["kind"] == "scinder"]
        if not todo:
            break
        bid, sub = todo[0]
        new = bands.split_band(o, bid)
        for b2, hx in situations.split_orders(o, sub, (bid, new)):
            if hx is not None:
                assert bands.set_goto(o, b2, hx)
    # Joue : la copie partagee du conseil (_played « rester » sur l'etat scinde).
    done = _played(o, clan.id, "rester", weeks=30)
    idle = _played(st, clan.id, "rester", weeks=30)
    assert done["morts"] < idle["morts"], (done, idle)


def _fake_forecasts(monkeypatch, verdicts: dict) -> None:
    """Des previsions faites a la main, par bande (son numero) : "vide",
    "juste" (a la limite, aucun mort), "tient" ; une bande en marche : "tient"."""
    base = {"short": 0, "low": 40, "low_at": 10, "need": 20, "winter_in": 3, "winter_end": 12, "lean_end": 14,
            "stock": 10, "next": 5, "now": 5, "walk": 0, "dead": 0, "out": None, "winter": 5}
    shapes = {
        "vide": {"out": 6, "short": 300, "low": 0, "low_at": 6, "dead": 9},
        "juste": {"low": 4, "low_at": 10},
        "tient": {"low": 120, "low_at": 10},
    }

    def forecast_steps(state, b, pending=False):
        if False:
            yield
        kind = "tient" if b.path else verdicts.get(b.id, verdicts.get("autres", "juste"))
        return {**base, **shapes[kind], "walk": len(b.path)}

    monkeypatch.setattr(situations, "forecast_steps", forecast_steps)


def test_the_half_that_stays_at_the_limit_is_said_so(monkeypatch):
    """DEFAUT 2 (le testeur B, an 3 semaine 38 : « une moitie a chaque
    repere » ; le clan de Maeeta, laisse au campement, « à la limite, au
    plus bas 12 » ; la semaine d'apres, « −2 au printemps » et un nouvel
    arret « Pause : faim »). Le plan comptait comme passant une bande a
    moins d'une semaine de vivres (_passes : aucun mort prevu) ; sa fiche
    disait « à la limite ». Une part qui reste doit passer avec sa marge
    (_safe) ; sinon le plan cherche mieux, et a defaut le dit : « l'autre
    reste ici, à la limite », jamais « les deux passeraient l'hiver »."""
    st, play, band, clan = _starving_next_to_the_chief()
    _resize(clan, 44)
    hx = st.world.canonicalize(band.position)
    land = {"hex": hx, "lieues": 3, "cap": "à l'ouest", "weeks": 1, "winter_weeks": 8, "winter": 10, "dead": 0,
            "path": [hx], "low": 30, "verdict": "tient"}

    def search(state, b, prov, reserved=(), prefer=()):
        if False:
            yield
        return dict(land) if b.id == clan.id else None

    monkeypatch.setattr(situations, "_land_search_steps", search)
    _fake_forecasts(monkeypatch, {clan.id: "vide", "autres": "juste"})
    _fresh(st)
    tip = drain(situations._split_steps(st, situations._virtual(st), clan, {"out": 6}, []))
    assert tip is not None, "le geste qui sauve une moitié reste proposé"
    assert "les deux passeraient l'hiver" not in tip["text"], tip["text"]
    assert "reste ici, à la limite" in tip["text"], tip["text"]
    # Et la bande que le plan garde ici, a la limite une fois les autres
    # partis (_stay_tip) : dit, sur la fiche et dans la bulle.
    stay = situations._stay_tip(st, band, {clan.id: tip}, {"low": 4})
    assert "sera à la limite" in stay["text"] and "passera l'hiver" not in stay["text"], stay["text"]
    wait = objectifs.waiting_on([stay])
    assert wait["tight"] and wait["low"] == 4, wait


def test_a_shortage_is_said_with_its_deaths_everywhere():
    """DEFAUT 3 a (le testeur A, sa partie, an 4 : l'alerte « Le clan
    d'Urraur : réserve à la limite », sa bulle « à la limite : au plus bas 0
    (dans 33 sem.) » puis « −10 vivres, 2 morts », et sa fiche EN ROUGE
    « −2 au printemps » ; le testeur B, le clan de Maeeta : « à la limite »,
    « 2 morts », « −2 au printemps »). Un manque prevu, si petit soit-il,
    se dit avec ses morts, partout la meme semaine : la fiche, sa bulle,
    l'alerte de gauche, la barre du haut, le risque ; « à la limite » nulle
    part."""
    st, play, band = _savanna(-0.1, situations.Season.HIVER)
    prov = bands.provisions(st, band)
    assert prov["out"] is not None and prov["short"] >= 1, prov
    assert bands.food_verdict(prov) == "vide", prov
    assert objectifs.hunger_alarm(st, band) == "morts"
    words = situations.loss_words(prov)
    assert words.startswith("−") and "limite" not in words, words
    shown = _shown(st, band)
    assert shown["alerte"].split(" | ")[0].endswith(words), (shown["alerte"], words)
    drawn = " ".join(shown.values())
    assert "à la limite" not in drawn and "À la limite" not in drawn, shown
    view = objectifs.band_food(st, band)
    assert not view["rows"][0][0].startswith("À la limite"), view["rows"]
    head, text = situations.disette_shown_parts(st, st.viewer)
    assert head.endswith(words) and "limite" not in text, (head, text)


def test_at_the_limit_without_deaths_is_no_disette():
    """DEFAUT 3 b (le testeur A, an 4 semaine 34 : « Disette : le clan
    d'Urraur, à la limite » au Journal et en nouvelle, sa fiche « au plus
    bas 27 », personne ne devait mourir). « Disette » seulement quand des
    morts sont prevues ; la limite reste dite par l'alerte et la barre."""
    st, play, band = _savanna(0.5)
    prov = bands.provisions(st, band)
    assert bands.food_verdict(prov) == "juste" and prov["out"] is None, prov
    assert situations.disette_shown(st, st.viewer) == ""
    assert situations.disette_parts(st, st.viewer, lambda b: bands.provisions(st, b)) == ("", "")
    shown = _shown(st, band)
    assert shown["alerte"].split(" | ")[0].endswith("réserve à la limite"), shown


def test_the_disette_news_names_each_band_and_a_new_one():
    """DEFAUT 3 c (le testeur A, sa partie, an 5 semaine 17 : deux bandes
    menacees, « −31 » et « −32 en hiver », le temps arrete ; la nouvelle et
    le Journal ne nommaient qu'Urar). La nouvelle nomme chaque bande
    menacee, avec ses morts et leur saison ; une bande menacee apres la
    nouvelle de l'annee se dit a son tour (le testeur B : le clan de Maeeta
    retombait dans la faim, le temps s'arretait, et rien au Journal)."""
    st, play, band, clan = _starving_next_to_the_chief()
    lines = lambda: [e.text for e in st.log.entries if e.text.startswith(situations.DISETTE_HEAD)]  # noqa: E731
    # La semaine dite : le clan affame (la bande du chef a 300 vivres).
    drain(situations._risks_steps(st, only=situations.WEEKLY_RISKS))
    said = len(lines())
    assert said >= 1 and situations._name(st, clan)[0] in lines()[-1], lines()
    assert not situations.menaced(bands.risk_forecast(st, band, False)), "la bande du chef passe"
    drain(situations._risks_steps(st, only=situations.WEEKLY_RISKS))
    assert len(lines()) == said, ("rien de nouveau, rien de plus", lines())
    # La bande du chef menacee a son tour, la meme annee : la nouvelle revient,
    # et nomme les deux, chacune avec ses morts.
    band.stock = 0.0
    _fresh(st)
    assert situations.menaced(bands.risk_forecast(st, band, False)), "la bande du chef est menacee"
    drain(situations._risks_steps(st, only=situations.WEEKLY_RISKS))
    assert len(lines()) == said + 1, lines()
    last = lines()[-1]
    for who in (band, clan):
        assert situations._name(st, who)[0] in last, last
    assert last.count("−") >= 2 and "limite" not in last, last
    drain(situations._risks_steps(st, only=situations.WEEKLY_RISKS))
    assert len(lines()) == said + 1, lines()


def test_deaths_before_six_months_one_limit_everywhere():
    """DEFAUT 4 (le testeur A, sa partie, an 5 semaine 17, l'ete : « −32 en
    hiver » rouge et « Pause : faim », 32 semaines avant les morts ; le
    README disait que des morts prevues dans plus de six mois ne font rien
    de rouge). TRANCHE : la regle reste (2026-12-08 : « loin » a l'ete quand
    l'hiver qui l'amenait venait dans 22 semaines, deux clans en sont
    morts) : un hiver qui COMMENCE d'ici six mois ; le README le dit, une
    limite pour la fiche, l'alerte, la barre, le jeton et l'arret."""
    soon = {"out": 32, "short": 300, "dead": 30, "low": 0, "low_at": 32, "need": 50, "winter_in": 22}
    far = {**soon, "winter_in": 30}
    assert bands.food_verdict(soon) == "vide" and objectifs.alarm_of("vide", soon) == "morts"
    assert bands.food_verdict(far) == "loin" and objectifs.alarm_of("loin", far) == ""
    readme = (Path(__file__).resolve().parents[1] / "README.md").read_text(encoding="utf-8")
    assert "des morts prévues dans plus de six mois ne font rien de rouge" not in readme
    assert "un hiver qui commence dans plus de six mois" in readme


def test_who_else_eats_at_the_camp_is_named():
    """DEFAUTS 5 et 6 (le testeur B : apres Deposer, la fiche d'Ilta passait
    de « au plus bas 40 » a « au plus bas 19 », rien ne disait que le clan
    voisin mangeait aussi au campement ; le testeur A : « au plus bas 277
    vivres, sa part de la cache comprise », qui d'autre a une part ?). La
    fiche nomme qui partage le lieu ; le survol de Deposer aussi."""
    st, play, band, mate, camp = _camp_with_a_mate(store=900.0)
    prov = bands.provisions(st, band)
    assert prov["larder"] >= 1 and mate.id in prov["larder_with"], prov
    who = situations._name(st, mate)[0]
    line = objectifs.band_food(st, band)["line"]
    assert "sa part" not in line and "Au plus bas" in line, line
    assert who[:1].upper() + who[1:] in line and "y mange aussi" in line, line
    hint = orders.hints(st, band.id)["deposit"]
    assert who[:1].upper() + who[1:] in hint and "se partage" in hint, hint
    # JOUE (la bande de 78 du testeur B, scindee en quatre) : celle qui reste
    # lisait « 3 autres bandes y mangent aussi », les trois en marche vers
    # leur repere. Une bande qui s'en va n'y mange pas.
    mate.path = [next(h for h in st.world.neighbors(mate.position) if st.world.passable(h))]
    _fresh(st)
    line = objectifs.band_food(st, band)["line"]
    assert "y mange" not in line, ("le clan s'en va", line)
    assert "se partage" not in orders.hints(st, band.id)["deposit"]


def test_one_number_for_the_camp_in_a_bubble():
    """DEFAUT 2, la bulle (le testeur B : « +145 au campement » puis « +138
    du campement » dans la meme bulle ; le campement se gate un peu chaque
    semaine). Un seul nombre : ce qu'il y a aujourd'hui, et ce qui s'en
    gatera dit a part ; le compte fait toujours le manque."""
    st, play, band, mate, camp = _camp_with_a_mate()
    prov = bands.provisions(st, band)
    count = objectifs.food_count(prov)
    assert count is not None and prov["larder"] >= 1 and prov["out"] is not None, prov
    rows = objectifs.band_food(st, band)["rows"]
    text = " ".join(t for t, _tone in rows)
    assert f"+{prov['larder']} au campement" in text, text
    assert f"+{count['larder']} du campement" in text and count["larder"] == prov["larder"], (count, text)
    if count["rot"]:
        assert f"dont {count['rot']} se gâtent" in text, text
    c = prov["count"]
    made = prov["stock"] + c["gain"] - c["need"] - c["lost"] + count["larder"] - count["rot"]
    assert abs(made + prov["short"]) <= 3, (made, prov["short"])


def test_a_collect_gap_is_not_red_when_the_reserve_passes(monkeypatch):
    """DEFAUT 5 b (le testeur B, apres Scinder : « Collecte 19/23, il manque
    4 / sem. » en rouge a cote de « passe l'hiver, au plus bas 220 » ; trois
    semaines plus tard, 37/23). Le rouge de la collecte suit la prevision :
    la reserve couvre ce manque, ou il ne dure pas."""
    st, play, band = _savanna(3.0)
    real = objectifs.provisions

    def short_today(state, b, *args, **kw):
        prov = real(state, b, *args, **kw)
        return {**prov, "now": prov["need"] - 4, "next": prov["need"] + 2} if prov is not None and b.id == band.id else prov

    monkeypatch.setattr(objectifs, "provisions", short_today)
    _fresh(st)
    view = objectifs.band_food(st, band)
    assert view["verdict"] == "tient", view["note"]
    assert view["collect_tone"] != "mauvais", (view["collect_note"], view["note"])
    assert "cette semaine" in view["collect_note"], view["collect_note"]


def test_a_welded_band_says_when_split_comes_back(monkeypatch):
    """DEFAUT 1, ce qui reste a essayer (le testeur B : la bande reunie,
    Scinder grise, « −55 en hiver » seul sur la fiche). Sans geste, la fiche
    le dit (« aucun geste sûr », ou « Scinder dans 3 sem. » quand la bande
    vient d'etre reunie), la bulle aussi."""
    st, play, band, clan = _starving_next_to_the_chief()
    bands.merge_bands(st, clan.id)
    whole = next(b for b in st.bands.values() if b.tribe_id == st.viewer)
    whole.stock = 0.0
    assert bands.welded_left(st, whole) > 0
    monkeypatch.setattr(situations, "plan_of", lambda _st, _b: [])
    _fresh(st)
    assert objectifs.hunger_alarm(st, whole), "la faim va tuer"
    view = objectifs.band_food(st, whole)
    left = bands.welded_left(st, whole)
    assert ("scinder", f"Scinder dans {left} sem.", "alerte") in view["chips"], view["chips"]
    assert any(f"Scinder possible dans {left} sem." in t for t, _tone in view["rows"]), view["rows"]


def test_the_split_button_says_where_the_advice_sends(monkeypatch):
    """Le survol de Scinder (le testeur B : « menez-en une ailleurs » sans
    dire ou, quand la fiche conseillait « une moitie a chaque repere ») : le
    conseil du plan, quand il y en a un."""
    st, play, band, clan = _big_hungry_clan(monkeypatch)
    tip = situations.plan_of(st, clan)[0]
    assert tip["kind"] == "scinder", tip
    hint = orders.hints(st, clan.id)["split"]
    assert "Le conseil" in hint and tip["line"] in hint, hint


# --- les deux defauts ajoutes depuis la 0.35.0 (le testeur de non-regression, partie_an6, 2026-12-12) ----


def test_a_hunger_without_gesture_stops_time_when_told_and_when_deaths_begin(monkeypatch):
    """Le testeur de non-regression (partie_an6 : Reunir Ilta et Diar, une
    faim « Aucun geste sûr ») : en 0.35.0, le temps s'arretait a l'annonce ;
    depuis le tour 8, seulement avec un geste du plan d'hiver, et 65 morts sont
    venus a la vitesse 5 sans un arret. Une faim qui va tuer arrete le temps
    a son annonce, geste ou non (la bulle dit les morts a venir), puis quand
    ses morts commencent ; pas entre les deux."""
    import pygame

    import test_pause_et_saison as tp
    from src.kora import partie, partie_carte, theme

    st, _season = tp._desert(monkeypatch)
    band = st.bands[partie_carte.first_player_band(st)]
    band.stock = 10_000.0
    tp._gestures(monkeypatch, set())
    say = {band.id: ("vide", 20, 12)}
    tp._food_by_band(monkeypatch, say)
    play = tp._play(st)
    tp._run(play, 3)
    assert st.clock.paused and play.pause_why == ("famine", band.id), ("l'annonce, sans geste : l'arrêt", play.pause_why)
    assert band.famine_tick < st.tick_count - 1, "personne n'est encore mort"
    tp._frames(play, 2)
    x, y, w, h = play.renderer.hud_hits["pause_tag"]
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: (x + w // 2, y + h // 2))
    tp._frames(play, 2)
    said = [line for _rect, lines in theme.tips_seen() for line in lines]
    from src.kora import objectifs as obj
    chip = next(c[1] for c in obj.food_chips(st, band, obj.band_food(st, band)["prov"], "vide", []) if c[0] == "danger")
    assert any(s.startswith("[Clic] y aller : ") and s.endswith(chip) for s in said), ("sans geste : les morts à venir, les mots de la fiche", chip, said)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: tp.FAR)
    tp._resume(play)
    assert tp._run(play, 3) == 3 and not st.clock.paused, "déjà dite : pas d'arrêt avant les morts"
    band.stock = 0.0
    tp._run(play, 3)
    assert st.clock.paused and play.pause_why == ("famine", band.id) and play.hunger_dying == band.id, ("les morts commencent : l'arrêt", play.pause_why)
    tp._resume(play)
    assert tp._run(play, 3) == 3 and not st.clock.paused, "une fois"
    assert isinstance(partie.HUNGER_REARM_WEEKS, int)


@pytest.mark.parametrize("dead", [2, 50])
def test_the_band_that_receives_a_warned_clan_stops_time_for_its_own_hunger(monkeypatch, dead):
    """Le meme testeur : le clan de Diar averti a deux semaines de ses morts
    (« −1 au printemps », « Pause : faim »), Reunir a la bande d'Ilta ; elle
    heritait « ses morts sont dites » : son « −50 avant l'hiver » n'a jamais
    arrete le temps, ni ses morts, vingt semaines plus tard. La bande qui
    recoit garde l'avertissement si sa faim est la meme (2 morts : pas d'arret
    pour la reunion) ; bien pire (50), c'est une nouvelle faim, annoncee la
    semaine d'apres, sans geste aussi. Ses morts a elle arretent le temps."""
    import test_pause_et_saison as tp
    from src.kora import partie_carte
    from src.kora.bands import split_band

    st, _season = tp._desert(monkeypatch)
    band = st.bands[partie_carte.first_player_band(st)]
    nid = split_band(st, band.id)
    assert nid is not None
    clan = st.bands[nid]
    band.stock = clan.stock = 10_000.0
    tp._gestures(monkeypatch, {nid})
    # La bande d'Ilta mangeait (pas d'alerte) ; le clan de Diar, a la limite.
    say = {nid: ("vide", 1, 2), band.id: ("tient", 0, None)}
    tp._food_by_band(monkeypatch, say)
    play = tp._play(st)
    tp._run(play, 3)
    assert st.clock.paused and play.pause_why == ("famine", nid), play.pause_why
    assert set(play.hunger_warned) == {nid}, play.hunger_warned
    # A deux semaines de ses morts : nommee a cet arret, mais ses premiers
    # morts arreteront le temps (2026-12-12, le testeur de non-regression 2 :
    # un arret quatre semaines avant valait celui des morts).
    assert play.hunger_warned[nid].get("told") == st.tick_count and not play.hunger_warned[nid].get("dying"), play.hunger_warned
    # Reunir, pendant l'arret : le clan rejoint la bande, qui n'a pas de geste.
    tp._gestures(monkeypatch, set())
    bands.merge_bands(st, band.id)
    assert nid not in st.bands and band.id in st.bands
    say.clear()
    say[band.id] = ("vide", dead, 12)
    tp._resume(play)
    if dead == 50:
        tp._run(play, 3)
        assert st.clock.paused and play.pause_why == ("famine", band.id), ("bien pire : une nouvelle faim, annoncée", play.pause_why)
        assert st.tick_count <= 2 + 3 + 1
        tp._resume(play)
    assert tp._run(play, 3) == 3 and not st.clock.paused, "déjà dite"
    band.stock = 0.0
    tp._run(play, 3)
    assert st.clock.paused and play.pause_why == ("famine", band.id), ("ses morts à elle commencent : l'arrêt", play.pause_why)
