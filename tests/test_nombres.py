"""Les nombres qui se contredisaient (les testeurs, 2026-12-04), chacun garde
par un test sur ce qui est DESSINE (regle 4.10) :
  - la fiche de la bande rassurait a tort : "de quoi tenir 10 semaines" et
    "14 de plus que le besoin" a l'automne, pour un hiver de 12 semaines ou
    la collecte tombait a 9 ; UNE prevision (bands.provisions), dite de la
    meme facon (objectifs.band_food) par la jauge, la place fixe de la fiche,
    l'alerte de la colonne de gauche et la bulle des vivres de la barre ; et
    la prevision est juste (la semaine ou la reserve se vide, a une pres) ;
  - "l'hiver durera encore environ 22 semaines" contre "hiver ici : 12
    sem./an" : l'hiver et le printemps maigre se disent a part ;
  - l'objectif "Peuple 120 : 56 sur 120" contre 54 gens dans la barre (il
    comptait les peuples nes du sien, et ne se refaisait qu'apres une action) ;
  - les etapes 3 et 4 de l'objectif ne reagissaient ni au clic ni au survol,
    et rien ne montrait "une terre a cultiver" ;
  - "il manque 2 par semaine :..." coupe sans bulle ; la fiche grandissait
    pendant la famine ; "(2/8 bandes)" ambigu.
"""
import os
import re

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame

from src.kora import bands, learning, objectifs, partie_carte, render, render_objectifs, sim, theme
from src.kora.sim import band_lines, band_summary, hex_inspect, inspect_lines
from src.kora.types import Hex, Season, Terrain, stay_order
from src.kora.world import local_winter_weeks, make_filled_world
from test_corrections_testeur import _center, _click, _frames, _play


def _stay(st):
    for b in st.bands.values():
        if b.tribe_id == st.viewer:
            b.order = stay_order()
            b.path = []


def _autumn():
    """La partie des testeurs, en petit : une vallee, l'automne (26 semaines
    apres le depart), la bande pres de sa reserve pleine, la collecte AU-DESSUS
    du besoin aujourd'hui, et un hiver de 13 semaines qui la videra."""
    st, play = _play(make_filled_world(40, 24, Terrain.VALLEE, wrap_x=True))
    band = st.bands[partie_carte.first_player_band(st)]
    for _ in range(60):
        if st.world.hex_season(band.position) is Season.AUTOMNE:
            break
        _stay(st)
        sim.tick(st)
    play.selected = band.id
    _frames(play, 2)
    return st, play, band


def _no_events(monkeypatch, st):
    """Sans les evenements (un cadeau de vivres, un repas offert) : la
    prevision ne les connait pas, la reserve n'en depend que pour la mesure."""
    from src.kora import events, systems
    monkeypatch.setattr(events, "weekly", lambda state: None)
    monkeypatch.setitem(systems._FN, "events.monthly", lambda state: None)
    monkeypatch.setitem(systems._STEPS, "events.monthly", None)
    events._book(st).pending.clear()


def _weeks_in(text: str) -> list[int]:
    return [int(n) for n in re.findall(r"(\d+) sem", text)]


def test_the_card_does_not_reassure_in_autumn():
    st, play, band = _autumn()
    prov = bands.provisions(st, band)
    assert st.world.hex_season(band.position) is Season.AUTOMNE
    # Le cas des testeurs : la collecte suffit AUJOURD'HUI, l'hiver la fera tomber.
    assert prov["now"] > prov["need"] > prov["winter"], prov
    assert bands.food_verdict(prov) == "vide", prov
    info = band_summary(st, band.id)
    gauges = {g["label"]: g for g in render.band_gauges(st, band, info)}
    food, collect = gauges["Vivres"], gauges["Collecte"]
    assert food["note"] == f"épuisés dans {prov['out']} sem.", food["note"]
    # La collecte annonce l'hiver, jamais "N de plus" a l'automne seul.
    assert collect["note"] == f"l'hiver : {prov['winter']:.0f} / sem.", collect["note"]
    assert "de plus" not in collect["note"]
    drawn = " ".join(band_lines(info)) + " " + " ".join(g["note"] + " " + g["tip"] for g in gauges.values())
    assert "de quoi tenir" not in drawn and "Stock :" not in drawn
    # La place fixe de la fiche dit la meme chose, en une phrase.
    text, _col, tip = render.band_slot(st, band, info)
    assert "hiverne ici" in text and _weeks_in(text) == [prov["out"]], text
    assert tip and str(prov["out"]) in tip[-1][0]


def test_the_same_number_everywhere():
    st, play, band = _autumn()
    out = bands.provisions(st, band)["out"]
    info = band_summary(st, band.id)
    card = next(g for g in render.band_gauges(st, band, info) if g["label"] == "Vivres")["note"]
    slot = render.band_slot(st, band, info)[0]
    alert = next(a for a in objectifs.alertes(st) if a["key"] == f"faim:{band.id}")["text"]
    top = " ".join(t for t, _c, _r in next(a for a in render.hud_accounts(st) if a["key"] == "vivres")["tip"])
    for where, text in (("la jauge", card), ("la fiche", slot), ("l'alerte", alert), ("la barre", top)):
        assert out in _weeks_in(text), (where, out, text)
    # Plus de "N semaines pour vos P personnes" (la reserve divisee par le besoin).
    assert "semaines pour vos" not in top and "semaine pour vos" not in top, top


def test_the_forecast_comes_true_and_the_card_does_not_grow(monkeypatch):
    st, play, band = _autumn()
    _no_events(monkeypatch, st)
    prov = bands.provisions(st, band)
    out = prov["out"]
    height = play.renderer.band_hits["box"][3]
    empty = famine = None
    for k in range(1, out + 8):
        _stay(st)
        sim.tick(st)
        if empty is None and band.stock <= 0.01:
            empty = k
        if sim.band_hunger(st, band) == "famine":
            famine = k
            break
    assert empty is not None and abs(empty - out) <= 1, (empty, out)
    assert famine is not None
    # La faim est la : la fiche garde sa taille (la place fixe la dit).
    _frames(play, 2)
    assert play.renderer.band_hits["box"][3] == height
    text, col, _tip = render.band_slot(st, band, band_summary(st, band.id))
    assert text.startswith("La faim tue : ") and "morts depuis un an" in text and col == theme.C.mauvais, text
    w = play.renderer.band_hits["box"][2]
    assert len(theme.wrap(theme.font("petit"), text, w - 40)) <= render.SLOT_ROWS


def test_winter_and_the_lean_spring_are_said_apart():
    st, play, band = _autumn()
    for _ in range(30):
        if st.world.hex_season(band.position) is Season.HIVER:
            break
        _stay(st)
        sim.tick(st)
    prov = bands.provisions(st, band)
    assert prov["winter_in"] == 0, prov
    winter = local_winter_weeks(st.world, band.position)
    assert f"hiver ici : {winter} sem./an" in band_lines(band_summary(st, band.id))[2]
    tip = objectifs.band_food(st, band)["tip"]
    assert "durera encore" not in tip, tip
    said = re.search(r"l'hiver finit ici dans environ (\d+) semaine", tip)
    assert said is not None and int(said.group(1)) == prov["winter_end"] <= winter, (tip, prov["winter_end"], winter)


def test_every_gauge_and_the_slot_have_their_tip_on_hover():
    st, play, band = _autumn()
    r = play.renderer
    for rect in r.band_hits["gauges"] + [r.band_hits["slot"]]:
        at = _center(rect)
        pygame.mouse.set_pos(at)
        play._on_event(pygame.event.Event(pygame.MOUSEMOTION, pos=at, rel=(0, 0), buttons=(0, 0, 0)))
        _frames(play)
        assert r.card_tip is not None and r.card_tip[1] == rect, rect
    # La bulle de la place fixe dit TOUT (la reserve, l'hiver, le manque).
    rows = r.card_tip[0]
    assert "Réserve :" in rows[-1][0] and "hiver" in rows[-1][0], rows


def test_the_band_count_is_said_in_words():
    st, play, band = _autumn()
    lines = band_lines(band_summary(st, band.id))
    assert "/" not in lines[0] and "bandes)" not in lines[0], lines[0]
    assert any(re.fullmatch(r"Votre peuple : \d+ bandes?, \d+ au plus", line) for line in lines), lines


def test_the_goal_refreshes_when_people_change_in_pause():
    st, play, band = _autumn()
    tribe = st.tribes[st.viewer]
    before = objectifs.food_state(st, st.viewer)["text"]
    stamp = objectifs._stamp(st, tribe)
    band.population += 1
    assert objectifs._stamp(st, tribe) != stamp
    band.population -= 1
    band.stock = 0.0
    assert objectifs.food_state(st, st.viewer)["text"] != before


def test_the_population_condition_names_both_counts(monkeypatch):
    """"Peuple 120 : 56 sur 120" contre 54 gens dans la barre : le libelle dit
    ce qu'il compte, vos gens (le nombre de la barre) et ceux des peuples nes
    du votre."""
    from src.kora import tech
    st, play, band = _autumn()
    tribe = st.tribes[st.viewer]
    own = sum(b.population for b in st.bands.values() if b.tribe_id == st.viewer)
    monkeypatch.setattr(learning, "_lineage_pop", lambda state, tid: own + 2)
    tid = next(t.id for t in sorted(tech.TECHS.values(), key=lambda t: t.id)
               if t.id not in tribe.knowledge and any(c.kind == "pop" and c.need > own + 2 for c in t.conds))
    need = next(c.need for c in tech.TECHS[tid].conds if c.kind == "pop")
    rows = [text for text, _ok in objectifs._tech_detail(st, tribe, tid)]
    want = f"Un peuple de {need} : {own + 2} sur {need} (vos {own} gens et 2 des peuples nés du vôtre)"
    assert want in rows, rows


def test_steps_three_and_four_lead_somewhere(monkeypatch):
    st, play = _play()
    goal = objectifs.chemin(st)
    land, found = goal["steps"][2], goal["steps"][3]
    assert land["action"].startswith("place:") and found["action"].startswith("tribe_see:")
    _frames(play, 2)
    hits = play.renderer.goal_hits
    key = f"act:{land['action']}"
    assert key in hits and f"act:{found['action']}" in hits, sorted(hits)
    # Le survol : la bulle de l'etape (ses details, ce que fait le clic).
    at = _center(hits[key])
    drawn = []
    real = render_objectifs.theme.tooltip
    monkeypatch.setattr(render_objectifs.theme, "tooltip", lambda surf, rows, *a, **k: drawn.append(rows) or real(surf, rows, *a, **k))
    pygame.mouse.set_pos(at)
    _frames(play)
    texts = [row[0] for rows in drawn for row in rows]
    assert land["title"] in texts and any(t.startswith("Clic : la carte y va") for t in texts), texts
    assert any("Terre" in t or "terre" in t for t in texts), texts
    monkeypatch.setattr(render_objectifs.theme, "tooltip", real)
    # Le clic : la camera y va, la fiche du lieu s'epingle et dit "Terre a cultiver".
    _click(play, at)
    _k, q, r = land["action"].split(":")
    assert play.pinned_hex == Hex(int(q), int(r))
    assert any(line.startswith("Terre à cultiver") for line in inspect_lines(hex_inspect(st, play.pinned_hex)))
    # L'etape 4 : la bande qui fondera est choisie.
    play.selected = None
    _frames(play, 2)
    _click(play, _center(play.renderer.goal_hits[f"act:{found['action']}"]))
    assert play.selected == int(found["action"].split(":")[1])


def test_the_detail_rows_of_a_step_are_all_readable():
    pygame.init()
    f = theme.font("mini")
    text = "La plus proche que vous connaissez : à 12 lieues au nord-est (clic : la voir)"
    rows = render_objectifs._detail_rows(f, [(text, False)], render_objectifs.COL_W - 58)
    assert "…" not in " ".join(r[0] for r in rows), rows


def test_a_clan_is_said_s_il_and_lui():
    """Vu en jouant (2026-12-04) : "Si il hiverne ici", et "les lieux autour
    d'elle" pour un clan."""
    st, play, band = _autumn()
    other = bands.split_band(st, band.id)
    assert other is not None
    from src.kora import chiefs
    clan = next(b for b in (band, st.bands[other.id] if hasattr(other, "id") else st.bands[other]) if not chiefs.is_chief_band(st, b))
    view = objectifs.band_food(st, clan)
    drawn = " ".join((view["line"], view["tip"], view["collect_tip"]))
    assert "Si il " not in drawn and "si il " not in drawn, drawn
    assert "autour d'elle" not in view["collect_tip"], view["collect_tip"]
