"""Les gestes qui ne font pas ce qu'ils disent, les comptes qui comptent deux fois
(tour 8 ter, 2026-12-12, les testeurs aveugles A et B sur la fusion du tour 8
bis ; spec 2026-12-04-les-nombres-qui-se-contredisent, section 10.19) :
  - Scinder SUR PLACE sur un campement garni « sauvait » de la faim : chaque
    moitie comptait pour elle tout ce que les autres laissaient au campement,
    et gardait l'autre moitie a son nombre d'aujourd'hui pendant qu'elle
    grandissait ; un geste qui ne change rien au fond ne change pas la
    prevision ;
  - Deposer : la barre du haut perdait les vivres mis au campement, la fiche
    ne disait pas ou etait le reste ;
  - le conseil « Scinder : une moitie au repere » : la moitie choisie gardait
    l'ancien ordre, ou recevait un autre repere apres la scission ; une marche
    qui mene a la faim quand rester passe l'hiver : jamais « Arreter » ;
  - la pointe des vivres verte a cote d'une famine ;
  - le moment de la faim dit de travers ; les bulles qui ne disent pas quand ;
    des mots secs ou qui changent pour la meme chose.
Chaque test echoue sur le code d'avant (d0a5867) et passe apres.
"""
import copy
import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pytest

from src.kora import bands, objectifs, population, sites, tech
from src.kora.types import Hex
from test_nombres import _autumn, _frames, _starving_next_to_the_chief

# La planete n'est qu'un fond pour ces essais (conftest._planete_simple).
pytestmark = pytest.mark.planete_simple


def _fresh(st) -> None:
    """Les memoires de l'ecran oubliees : la prevision d'aujourd'hui."""
    for memo in ("_objectifs", "_forecast_shown", "_forecast_next", "_winter_plan"):
        st.__dict__.pop(memo, None)


def _resize(band, n: int) -> None:
    """La bande a n personnes (des naissances, ou des morts, toutes classes)."""
    if n > band.population:
        population.grow(band, n - band.population)
    else:
        population.kill(band, band.population - n, {"enfants": 1.0})


def _camp_with_a_mate(pop: int = 24, mate_pop: int = 22, store: float = 190.0):
    """La bande sur son campement garni, un clan de son peuple sur le meme
    campement (le testeur B : la bande d'Ilta et le clan d'Arli), l'automne :
    la bande entiere manque de peu, le campement compris (190 vivres et non
    235, 2026-12-21 : elle ne gagne plus deux bouches d'ici le printemps)."""
    st, play, band = _autumn()
    st.clock.paused = True
    st.tribes[st.viewer].knowledge.add("huttes")
    tech.invalidate()
    camp = sites.make_camp(st, band.id)
    assert camp is not None
    _resize(band, pop + mate_pop)
    mate = st.bands[bands.split_band(st, band.id)]
    _resize(band, pop)
    _resize(mate, mate_pop)
    band.stock = bands.stock_max(band, st)
    mate.stock = bands.stock_max(mate, st) * 0.3
    camp.store = store
    _fresh(st)
    return st, play, band, mate, camp


def test_a_split_in_place_changes_nothing_in_the_forecast():
    """DEFAUT 1 (le testeur B, an 5 semaine 19) : la bande d'Ilta, 32, a
    l'arret sur son campement garni, « −3 au printemps » ; Scinder sur place :
    les DEUX moities « passe l'hiver (campement) », « au plus bas environ 73
    vivres, sa part du campement comprise » ; meme lieu, memes bouches, memes
    vivres. Joue (sonde t8t/sondes/scinder_place2.py, la vraie boucle) : les
    memes morts, scindee ou non. Les parts du campement font le tout, jamais
    plus ; les deux moities disent a elles deux le manque de la bande
    entiere ; aucune ne passe l'hiver si la bande entiere ne le passait pas."""
    st, play, band, mate, camp = _camp_with_a_mate()
    whole = bands.forecast(st, band)
    assert whole["larder_mates"] == 1 and whole["short"] >= 1, whole
    after = copy.deepcopy(st)
    new = bands.split_band(after, band.id)
    _fresh(after)
    halves = [bands.forecast(after, after.bands[i]) for i in (band.id, new)]
    clan = bands.forecast(after, after.bands[mate.id])
    shares = sum(h["larder"] for h in halves) + clan["larder"]
    assert shares <= camp.store + 1, (shares, camp.store, [h["larder"] for h in halves], clan["larder"])
    short = sum(h["short"] for h in halves)
    assert abs(short - whole["short"]) <= 2, (short, whole["short"])
    for bid in (band.id, new):
        view = objectifs.band_food(after, after.bands[bid])
        assert view["verdict"] != "tient", (view["note"], view["line"])


def _plan_done(st, play) -> None:
    """Le plan d'hiver refait (en morceaux, entre deux images, comme le jeu)."""
    from src.kora import situations
    for _ in range(300):
        _frames(play, 1)
        if not situations.plan_due(st, st.viewer):
            break
    _frames(play, 2)


def _split_as_advised(st, play, bid):
    """Scinder sur le conseil, comme le joueur : la touche S sur la fiche de
    la bande (MapInput.band_action « split »). Rend (le conseil, la paire)."""
    from src.kora import situations
    tip = situations.plan_of(st, st.bands[bid])[0]
    assert tip["kind"] == "scinder" and tip["goes"], tip
    before = set(st.bands)
    play.selected = bid
    play.band_action("split")
    _frames(play, 2)
    new = next(iter(set(st.bands) - before))
    return tip, (bid, new)


def test_split_on_advice_sends_the_half_to_the_mark_it_showed():
    """DEFAUT 3 (le testeur A, sa_partie, an 5 semaine 18 : clic sur l'alerte
    d'Urraur, repere « ½ · 3 sem. » a l'ouest, Scinder ; la moitie qui part
    avait un repere « 2 sem. » au SUD : le plan refait apres ne connaissait
    pas la moitie nouvelle, il lui cherchait une autre terre). Le geste fait
    le conseil : la moitie qui part marche vers LE repere montre, celle qui
    reste ne bouge pas, et aucun autre repere ne vient apres."""
    from src.kora import situations
    st, play, band, clan = _starving_next_to_the_chief()
    tip, pair = _split_as_advised(st, play, clan.id)
    going = pair[tip["goes"][0]]
    assert play.selected == going, (play.selected, pair, tip["goes"])
    goal = st.world.canonicalize(tip["marks"][0]["hex"])
    assert st.bands[going].path and st.world.canonicalize(st.bands[going].path[-1]) == goal, (st.bands[going].path[-1:], goal)
    for bid in pair:
        if bid != going and tip["goes"][1:] == []:
            assert not st.bands[bid].path, ("la moitié qui reste marche", st.bands[bid].path)
    _plan_done(st, play)
    for t in situations.plan_of(st, st.bands[going]):
        assert t["kind"] not in ("lieu", "site", "scinder"), ("un autre repere apres Scinder", t["text"])


def test_split_on_advice_of_a_marching_band_stops_the_half_that_stays():
    """DEFAUT 3 (le testeur B : le clan d'Arli envoye par erreur dans la
    savane ; « Scinder : une moitie au repere », touche S : la moitie choisie
    gardait l'ANCIEN ordre, le repere disparaissait). Le conseil compte les
    deux moities arretees (situations._split_steps), et le geste les arrete :
    la moitie qui part va au repere, l'autre reste ici."""
    from src.kora import situations
    st, play, band, clan = _starving_next_to_the_chief()
    far = st.world.canonicalize(Hex(clan.position.q + 8, clan.position.r))
    assert bands.set_goto(st, clan.id, far)
    old_goal = clan.path[-1]
    _fresh(st)
    _plan_done(st, play)
    first = situations.plan_of(st, clan)[0]
    assert first["kind"] == "scinder", first
    tip, pair = _split_as_advised(st, play, clan.id)
    going = [pair[i] for i in tip["goes"]]
    for bid in pair:
        b = st.bands[bid]
        if bid in going:
            assert b.path and b.path[-1] != old_goal, ("la moitié qui part garde l'ancien ordre", bid)
        else:
            assert not b.path, ("la moitié qui reste marche encore", bid, b.path[-1:])


def test_a_band_marching_to_hunger_is_told_to_stop_where_it_is():
    """DEFAUT 3, lie (le testeur B : quand un ordre de marche mene a la faim
    alors que rester ici passait l'hiver, le conseil ne proposait jamais le
    plus simple). Le premier conseil : « Arrêter ici [Q] » ; et le geste
    (la touche Q : MapInput.halt_band) fait ce qu'il dit : arretee, elle
    passe l'hiver."""
    from src.kora import situations
    st, play, band = _autumn()
    st.clock.paused = True
    # 36 et non 26 (2026-12-21) : elle gagnait une bouche sur quatre en un an ;
    # sur place, 36 passent l'hiver, en marche non.
    _resize(band, 36)
    _fresh(st)
    assert bands.forecast(st, band)["out"] is None
    far = st.world.canonicalize(Hex(30, 0))
    assert bands.set_goto(st, band.id, far)
    _fresh(st)
    assert bands.forecast(st, band)["short"] >= 1
    _plan_done(st, play)
    tip = situations.plan_of(st, band)[0]
    assert tip["kind"] == "arreter" and "[Q]" in tip["short"], tip
    play.selected = band.id
    play.halt_band()
    _frames(play, 2)
    assert not band.path
    _fresh(st)
    assert bands.forecast(st, band)["out"] is None


def _bar(st) -> dict:
    """Le compte des vivres de la barre du haut, tel que l'ecran le dessine."""
    from src.kora import render
    _fresh(st)
    return next(a for a in render._hud_accounts(st) if a["key"] == "vivres")


def test_the_hunger_of_the_screen_counts_its_share_of_the_camp():
    """LA MEME FAMILLE QUE LE DEFAUT 1, ailleurs : « la faim tue » (sim.
    band_hunger, la fiche, le jeton, la bulle de la case) comptait le
    campement ENTIER pour chaque bande qui s'y trouve : deux bandes a sec sur
    un campement qui ne nourrit pas les deux disaient chacune « elle mange ».
    Elle compte sa part (bands.provisions "larder"), comme la prevision."""
    from src.kora import sim
    st, play, band, clan = _starving_next_to_the_chief()
    st.tribes[st.viewer].knowledge.add("huttes")
    tech.invalidate()
    camp = sites.make_camp(st, band.id)
    assert camp is not None and clan.position == band.position
    band.stock = clan.stock = 0.0
    band.famine_tick = st.tick_count - 1
    population.record_famine(band, st.tick_count - 1, 1)
    camp.store = 0.0
    _fresh(st)
    gap = {b.id: b.population - bands.provisions(st, b)["next"] for b in (band, clan)}
    assert min(gap.values()) > 2, gap
    # Assez pour le manque de la semaine de chacune, pas des deux.
    camp.store = 1.2 * max(gap.values())
    _fresh(st)
    said = {b.id: sim.band_hunger(st, b) for b in (band, clan)}
    assert "famine" in said.values(), (said, gap, camp.store)


def test_deposit_moves_food_it_does_not_lose_it():
    """DEFAUT 2 (le testeur B : « 178 de vivres mis au campement » ; la barre
    du haut passait de 566 a 388 ; la fiche disait « +129 du campement »
    sans dire ou etaient les 49 autres). Deposer deplace des vivres : le
    nombre de la barre compte les campements (sa bulle dit combien y sont),
    et le compte de la fiche dit SA part d'un campement partage."""
    st, play, band, mate, camp = _camp_with_a_mate(store=0.0)
    before = float(_bar(st)["value"])
    put = sites.deposit(st, band.id)
    assert put >= 100, put
    after = _bar(st)
    assert abs(float(after["value"]) - before) <= 1, (before, after["value"])
    # Alt tenu (2026-12-20 : la bulle courte dit les bandes en danger).
    text = " ".join(t for t, _c, _r in after["tip_all"])
    assert f"dont {camp.store:.0f} au campement" in text, text
    _fresh(st)
    prov = bands.forecast(st, band)
    count = objectifs.food_count(prov)
    assert count is not None and count["larder"] >= 1, prov
    words = objectifs.count_words(count, prov["larder_kind"])
    assert f"sa part sur {round(camp.store)}" in words, words


def test_the_food_arrow_is_never_green_beside_a_famine():
    """DEFAUT 4 (le testeur B : « 777 ▲ » vert, 9 morts annonces ; « 751 ▼ »
    devient « 730 ▲ » vert apres une carte qui coute 21 vivres, 43 morts
    annonces). La pointe dit ou va la reserve d'ici un mois (elle monte a
    l'automne) ; a cote d'une faim annoncee, elle prend la couleur du danger,
    et la bulle dit pourquoi elle monte et combien de morts viennent."""
    from src.kora import render
    from src.kora.theme import C
    st, play, band = _autumn()
    st.clock.paused = True
    band.stock = 300.0
    _fresh(st)
    prov = bands.forecast(st, band)
    assert prov["dead"] >= 1 and bands.stock_sense(prov) > 0, prov
    acc = _bar(st)
    assert acc["trend"] > 0
    drawn = acc.get("trend_color") or (C.bon if (acc["trend"] > 0) == acc["good_up"] else C.mauvais)
    assert drawn != C.bon, "pointe verte à côté d'une famine"
    text = " ".join(t for t, _c, _r in acc["tip_all"])
    assert "D'ici un mois : en hausse" in text and "perdus annoncés" in text, text
    # La bulle courte aussi : la hausse jamais sans les morts a cote.
    short = " ".join(t for t, _c, _r in acc["tip"])
    assert "en hausse d'ici un mois" in short and f"−{prov['dead']} " in short, short
    gauge = next(g for g in render.band_gauges(st, band, {"forage": 0, "need": band.population}) if g["label"] == "Vivres")
    assert gauge["trend"] > 0 and gauge.get("trend_color") not in (None, C.bon), gauge


def test_a_band_fed_by_its_camp_is_not_told_its_reserve_empties_later():
    """DEFAUT 5 (le testeur B, an 6 semaine 1 : « vide dans 3 sem. » alors
    que sa reserve etait DEJA a 0 ; on lisait « il me reste 3 semaines »).
    A sec, nourrie par sa part du campement : la fiche le dit."""
    st, play, band, mate, camp = _camp_with_a_mate(store=120.0)
    band.stock = 0.0
    _fresh(st)
    view = objectifs.band_food(st, band)
    prov = view["prov"]
    assert prov["out"] is not None and prov["out"] >= 2 and prov["larder"] >= 1, prov
    head = view["rows"][0][0]
    assert head.startswith("Réserve à 0 : le campement"), head
    assert "vide dans" not in view["note"] and "campement" in view["note"], view["note"]


def test_winter_is_not_said_to_be_here_before_it_comes():
    """DEFAUT 5 (le testeur B : « hiver : encore 8 sem. » dans la bulle,
    l'hiver n'avait pas commence). La derniere semaine de l'automne, l'hiver
    dure N semaines ; « encore » seulement quand c'est l'hiver la."""
    from src.kora import sim
    from src.kora.types import Season
    st, play, band = _autumn()
    seen = False
    for _ in range(20):
        _fresh(st)
        prov = bands.forecast(st, band)
        cold = st.world.hex_season(band.position) is Season.HIVER
        if prov["winter_in"] == 0 and prov.get("winter_end"):
            view = objectifs.band_food(st, band)
            chips = " ".join(str(r) for r, tone in view["rows"] if tone == "pastilles")
            assert ("hiver : encore" in chips) == cold, (cold, chips)
            seen = seen or not cold
        if cold:
            break
        band.path = []
        sim.tick(st)
    assert seen, "jamais vu la dernière semaine de l'automne"


def test_the_moment_of_hunger_near_the_start_of_winter():
    """DEFAUT 5 et 7 (le testeur B : « vide dans 25 sem., en plein hiver »,
    vide une semaine plus tot, en automne ; « −43 avant l'hiver » la semaine
    20, « −43 en hiver » la 21, pour le meme manque). La premiere semaine de
    l'hiver est son entree ; les morts d'un manque qui dure l'hiver se disent
    avec lui. LE VIDE ET SES MORTS, LES MEMES MOTS (2026-12-12, tour 8 quater :
    « Vide dans 6 sem., avant même l'hiver » dans la bulle, « −54 en hiver »
    sur la fiche) : vide la derniere semaine de l'automne pour un manque qui
    dure l'hiver, c'est « à l'entrée de l'hiver » pour les deux."""
    from src.kora import situations
    base = {"out": 11, "winter_in": 10, "winter_end": 22, "lean_end": 24, "walk": 0, "stock": 100,
            "count": {"end": "short", "weeks": 20}, "lack": {"winter": 9}}
    assert situations.when_empty(base, False, short=True) == ", à l'entrée de l'hiver"
    assert situations.dead_moment(base) == "en hiver"
    autumn = {**base, "out": 10}
    assert situations.when_empty(autumn, False, short=True) == ", à l'entrée de l'hiver"
    assert situations.dead_moment(autumn) == "en hiver", "le manque dure l'hiver"
    short = {**autumn, "count": {"end": "short", "weeks": 10}, "lack": {"winter": 0}}
    assert situations.when_empty(short, False, short=True) == ", avant même l'hiver"
    assert situations.dead_moment(short) == "avant l'hiver"
    early = {**base, "out": 7}
    assert situations.when_empty(early, False, short=True) == ", avant même l'hiver"
    assert situations.dead_moment(early) == "avant l'hiver"


def test_an_alert_bubble_says_when_its_deaths_come():
    """DEFAUT 6 (le testeur A : la bulle de l'alerte d'Ilta « −2 morts »,
    la fiche et la bulle de l'arret « −2 au printemps » ; Nearsen « −5
    morts » sans dire combien de temps encore). La pastille des morts de la
    bulle dit leur moment, comme celle de la fiche."""
    import re
    st, play, band, clan = _starving_next_to_the_chief()
    view = objectifs.band_food(st, clan)
    assert view["verdict"] == "faim", view["verdict"]
    chips = " ".join(str(r) for r, tone in view["rows"] if tone == "pastilles")
    fiche = next(c[1] for c in view["chips"] if c[0] == "danger")
    assert fiche in chips, (fiche, chips)
    assert not re.search(r"−\d+ morts?\b", chips), chips


def test_the_words_say_what_they_mean():
    """DEFAUT 7 (B 11, A 9) : « 22 perdus réserve pleine » (sec) ; « au plus
    bas 210 (dans 1 sem.) » dans la bulle et « (maintenant) » sur la fiche ;
    « 15 morts depuis un an » pour un clan de 15 ; « Aucun geste sûr : …
    ni Réunir » quand Réunir est allume."""
    from src.kora import situations
    words = objectifs.count_words({"lack": 40, "lost": 22, "larder": 0, "weeks": 9, "until": "jusqu'au printemps"})
    assert "22 perdus faute de place" in words, words
    assert situations.low_when({"low_at": 0}) == "maintenant"
    assert situations.low_when({"low_at": 3}) == "dans 3 sem."
    st, play, band = _autumn()
    band.famine_dead = [[st.tick_count - 20, 14], [st.tick_count, 1]]
    line = population.famine_line(band, st.tick_count)
    assert line == "Faim : 1 mort cette semaine, 15 en un an", line
    band.famine_dead = [[st.tick_count - 1, 5]]
    assert population.famine_line(band, st.tick_count) == "Faim : 5 morts il y a 1 sem."
    # Seul : ni Réunir ; avec un clan tout pres : Réunir ne suffit pas.
    alone = objectifs.no_gesture_words(st, band)
    assert "Réunir" not in alone, alone
    bands.split_band(st, band.id)
    near = objectifs.no_gesture_words(st, band)
    assert "Réunir" in near and "ne suffi" in near, near


def test_the_food_bubble_of_the_bar_says_each_band_deaths_and_gesture():
    """DEFAUT 7 (le testeur A, partie_an6, an 6 semaine 20 : la bulle des
    vivres de la barre ne donnait qu'un conseil, celui de Diar, rien sur
    Nearsen, le pire, −20, ni les morts prevues). Sous chaque bande menacee :
    ses morts et son geste, les pastilles de sa fiche."""
    st, play, band, clan = _starving_next_to_the_chief()
    acc = _bar(st)
    text = " ".join(t for t, _c, _r in acc["tip"])
    for b in (band, clan):
        view = objectifs.band_food(st, b)
        if view["verdict"] in ("tient",) or view.get("waits"):
            continue
        dead = next((c[1] for c in view["chips"] if c[0] == "danger"), "")
        if dead:
            assert dead in text, (dead, text)
