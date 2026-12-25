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
import copy
import os
import re

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest

from src.kora import bands, francais, learning, objectifs, partie, partie_carte, render, render_objectifs, sim, sites, theme
from src.kora.gamestate import screen_held
from src.kora.sim import band_lines, band_summary, hex_inspect, inspect_lines
from src.kora.types import Hex, Season, Terrain, stay_order
from src.kora.world import local_winter_weeks, make_filled_world
from test_corrections_testeur import _center, _click, _frames, _play

# La planete n'est qu'un fond pour ces essais (conftest._planete_simple).
pytestmark = pytest.mark.planete_simple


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
    _grown(band, AUTUMN_PEOPLE)
    band.stock = 10.0 * band.population
    play.selected = band.id
    _frames(play, 2)
    return st, play, band


# LES BOUCHES DE LA PARTIE DES TESTEURS. Les bandes grandissaient alors de 26 %
# par an : 44 gens a l'automne, deux clans de 23 en hiver. Avec les ages
# (2026-12-21), un peuple gagne moins de 2 % par an : on y remet ces gens, la
# faim que ces essais jugent en depend.
AUTUMN_PEOPLE = 44
HALF_PEOPLE = 23


def _grown(band, n: int) -> None:
    from src.kora import population
    population.add(band, n - band.population, "")


def _no_events(monkeypatch, st):
    """Sans les evenements (un cadeau de vivres, un repas offert) : la
    prevision ne les connait pas, la reserve n'en depend que pour la mesure."""
    from src.kora import events, systems
    monkeypatch.setattr(events, "weekly", lambda state: None)
    monkeypatch.setitem(systems._FN, "events.monthly", lambda state: None)
    monkeypatch.setitem(systems._STEPS, "events.monthly", None)
    events._book(st).pending.clear()


def _weeks_in(text: str) -> list[int]:
    """Les delais en semaines d'un texte ; pas "10 semaines de vivres par
    personne" (la taille de la reserve : situations.food_cause, tour 5)."""
    return [int(n) for n in re.findall(r"(\d+) sem(?!aines? de vivres)", text)]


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
    # La note dit ce qui la vide, et quand (troisieme tour : "epuises dans 30
    # sem." sous les vivres, en plein ete, se lisait comme une fuite).
    assert food["note"] in (f"vide en hiver ({prov['out']} sem.)", f"vide au printemps ({prov['out']} sem.)"), food["note"]
    # La collecte annonce l'hiver, jamais "N de plus" a l'automne seul.
    assert collect["note"] == f"l'hiver : {prov['winter']:.0f} / sem.", collect["note"]
    assert "de plus" not in collect["note"]
    drawn = " ".join(band_lines(info)) + " " + " ".join(g["note"] + " " + g["tip"] for g in gauges.values())
    assert "de quoi tenir" not in drawn and "Stock :" not in drawn
    # La place fixe le MONTRE (2026-12-09, tour 6, le joueur : "plus de
    # donnees, pas de paves") : une pastille rouge, les morts que l'hiver
    # coutera ; une ligne courte (la cause, en nombres) ; le delai dans la
    # bulle, le meme que la jauge, et jamais un autre.
    chips = render.band_chips(st, band, info)
    # Le moment de la note (2026-12-10, tour 7 : "vide apres l'hiver" et "-3
    # cet hiver" sur la meme fiche).
    moment = food["note"].split(" (")[0].removeprefix("vide ")
    assert ("danger", f"−{prov['dead']} {moment}", "perte") in chips and prov["dead"] >= 1, (chips, food["note"])
    text, _col, tip = render.band_slot(st, band, info)
    assert all(w == prov["out"] for w in _weeks_in(text)), text
    assert tip and any(row[0].startswith(f"Vide dans {prov['out']} sem.") for row in tip), tip


def test_the_same_number_everywhere():
    st, play, band = _autumn()
    out = bands.provisions(st, band)["out"]
    info = band_summary(st, band.id)
    card = next(g for g in render.band_gauges(st, band, info) if g["label"] == "Vivres")["note"]
    # La place fixe : le delai est dans sa bulle (sa ligne courte dit la cause).
    slot = " ".join(row[0] for row in render.band_slot(st, band, info)[2])
    # L'alerte : une ligne, les morts et le moment (2026-12-10, tour 7 : "une
    # ligne au plus : un nombre, son sens") ; le delai dans sa bulle.
    row = next(a for a in objectifs.alertes(st) if a["key"] == f"faim:{band.id}")
    assert not _weeks_in(row["text"]), row["text"]
    alert = row["tip"]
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
    assert text.startswith("La faim tue : ") and " mort" in text and col == theme.C.mauvais, text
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
    said = re.search(r"hiver : encore (\d+) sem\.", tip)
    assert said is not None and int(said.group(1)) == prov["winter_end"] <= winter, (tip, prov["winter_end"], winter)


def test_every_gauge_and_the_slot_have_their_tip_on_hover():
    st, play, band = _autumn()
    r = play.renderer
    # Depliee (2026-12-20, render_fiche.py) : la bulle de la prevision est
    # entiere ; repliee, ses bulles ont deux lignes (test_fiche_de_la_bande).
    play.card_open = True
    _frames(play, 2)
    slot = r.band_hits["slot"]
    for rect in r.band_hits["gauges"] + [slot]:
        # La prevision : a son bord gauche (la pastille du conseil a sa bulle).
        at = _center(rect) if rect != slot else (slot[0] + 12, slot[1] + 10)
        pygame.mouse.set_pos(at)
        play._on_event(pygame.event.Event(pygame.MOUSEMOTION, pos=at, rel=(0, 0), buttons=(0, 0, 0)))
        _frames(play)
        assert r.card_tip is not None and r.card_tip[1] == rect, rect
    # La bulle de la place fixe dit les nombres (la reserve, l'hiver, le
    # manque) : une rangee de pastilles (objectifs.food_rows).
    rows = r.card_tip[0]
    assert any(row[0].startswith("réserve ") and "hiver" in row[0] and row[2] == "pastilles" for row in rows), rows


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
    # Le chemin est plie par defaut (2026-12-20) : deplie.
    play.ui["goal_folded"] = False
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


# --- deuxieme tour (2026-12-08) : un testeur qui ne connait pas le code a joue
# l'ensemble assemble ; chacun de ses reproches garde par ce qui est DESSINE. --


def _shown(st, band) -> dict:
    """Ce que l'ecran dit des vivres de la bande, partout, tel que la
    prochaine image le dessine : la jauge, la place fixe de la fiche,
    l'alerte de la colonne de gauche, la barre du haut."""
    info = band_summary(st, band.id)
    gauge = next(g for g in render.band_gauges(st, band, info) if g["label"] == "Vivres")
    # L'alerte : sa ligne et sa bulle (le delai est dans la bulle : tour 7).
    alert = next((a["text"] + " | " + a.get("tip", "") for a in objectifs.alertes(st) if a["key"] == f"faim:{band.id}"), "")
    return {
        "jauge": gauge["note"], "fiche": render.band_slot(st, band, info)[0], "alerte": alert,
        "barre": objectifs.food_state(st, st.viewer)["text"],
    }


def test_mid_week_the_screen_shows_the_forecast_of_between_weeks(monkeypatch):
    """0153 du testeur (an 4, semaine 51) : la fiche disait "passe l'hiver tout
    juste, au plus bas 31 vivres" et l'alerte "vivres epuises dans...", dans
    la meme image ; deux semaines plus tard, 2 morts. La semaine se fait par
    morceaux (sim.TickRunner) et l'ecran dessine entre deux : une prevision
    faite apres que l'horloge a avance mais avant la collecte sautait une
    semaine de manque (38 vivres pour 48 bouches). Ici, la vraie boucle du
    jeu, un morceau de semaine par image, a la vitesse 5 : a chaque image,
    la jauge, la fiche, l'alerte et la barre disent la MEME semaine, celle de
    la prevision d'entre deux semaines. (2026-12-08, cinquieme tour : l'image
    de la semaine finie se prend en morceaux, gamestate.hold_screen ; tant
    qu'elle n'est pas prise, l'ecran dit toute la semaine d'avant.)"""
    st, play, band = _autumn()
    _no_events(monkeypatch, st)
    monkeypatch.setattr(play.runner, "budget", lambda dt, spent=None: 0.0)
    st.clock.set_speed(5)
    st.clock.paused = False
    expected = bands.forecast(st, band)
    assert bands.food_verdict(expected) == "vide", expected
    start, mid_frames, fooled = st.tick_count, 0, 0
    while st.tick_count < start + 3:
        _frames(play)
        _stay(st)
        if screen_held(st):
            # L'image de la semaine finie se prend : l'ecran dit encore celle d'avant.
            assert "_mid_step" not in st.__dict__
        elif not play.runner.in_step:
            expected = bands.forecast(st, band)
            assert "_mid_step" not in st.__dict__
        else:
            mid_frames += 1
            assert st.__dict__.get("_mid_step")
            # Ce qu'une prevision faite maintenant dirait (l'ancien defaut).
            if bands.forecast(st, band)["out"] != expected["out"]:
                fooled += 1
        shown = _shown(st, band)
        for where, text in shown.items():
            if where == "fiche":
                # Sa ligne courte dit la cause ; un delai, jamais un autre.
                assert all(w == expected["out"] for w in _weeks_in(text)), (where, expected["out"], shown)
                continue
            assert expected["out"] in _weeks_in(text) or str(expected["out"]) in text, (where, expected["out"], shown)
    assert mid_frames > 20 and fooled > 0, (mid_frames, fooled)


def test_mid_week_the_path_end_says_the_weeks_of_the_card(monkeypatch):
    """Le jeu pilote (2026-12-10, sa partie de l'an 6) : une moitie envoyee
    au repere, le temps lance ; au milieu d'une semaine, la bande deja
    avancee, le bout du chemin disait "1 semaine" et sa fiche "arrivee :
    2 sem." dans la meme image. Au milieu d'une semaine, la duree au bout du
    chemin reste celle d'entre deux semaines, comme la fiche
    (render.shown_between_weeks)."""
    from src.kora.globe import look_at_hex
    from src.kora.world import axial_to_offset, offset_to_axial
    st, play, band = _autumn()
    _no_events(monkeypatch, st)
    c, r = axial_to_offset(band.position)
    goal = offset_to_axial((c + 12) % st.world.width, r)
    assert bands.set_goto(st, band.id, goal)
    play.selected = band.id
    # Le but au milieu de l'ecran : la duree s'y pose (_route_label_place).
    play.zoom = 1.0
    play.set_cam((*look_at_hex(goal, st.world.width, st.world.height), 0.0))
    _frames(play, 2)
    assert play.renderer.route_label is not None
    monkeypatch.setattr(play.runner, "budget", lambda dt, spent=None: 0.0)
    st.clock.set_speed(5)
    st.clock.paused = False
    start, mid_frames, moved, label = st.tick_count, 0, 0, None
    while st.tick_count < start + 2:
        mid = play.runner.in_step
        pos = band.position, band.fu, band.fv
        _frames(play)
        text = play.renderer.route_label[1] if play.renderer.route_label else None
        if not mid and not screen_held(st):
            label = text
        elif mid and label is not None and text is not None:
            mid_frames += 1
            assert text == label, ("au milieu de la semaine", text, label)
            if (band.position, band.fu, band.fv) != pos:
                moved += 1
    assert mid_frames > 5 and moved > 0, (mid_frames, moved)


def test_mid_week_the_bar_its_bubble_and_the_news_agree(monkeypatch):
    """Image 0011 du jeu pilote (2026-12-08, la sauvegarde du testeur, an 6) :
    au milieu d'une semaine, la barre disait 515 vivres et sa bulle, bande par
    bande, 593 ; la dalle "Famine : 1 mort" arrivait pendant que la fiche
    disait encore "epuises dans 1 semaine". Au milieu d'une semaine, la barre,
    sa bulle, la fiche et la date ("semaine 51" quand les nombres etaient ceux
    de la fin de la 50) restent celles d'entre deux semaines (render.
    shown_between_weeks) ; une nouvelle du journal attend la fin du pas."""
    from src.kora.gamestate import note
    from src.kora.log import LogKind
    dates, real_text = [], theme.text

    def spy(surface, text, *args, **kwargs):
        if isinstance(text, str) and text.startswith("an ") and "semaine" in text:
            dates.append(text)
        return real_text(surface, text, *args, **kwargs)

    monkeypatch.setattr(theme, "text", spy)
    st, play, band = _autumn()
    _no_events(monkeypatch, st)
    # La reserve pas pleine : la collecte la change au milieu de la semaine.
    band.stock = 0.8 * band.stock
    monkeypatch.setattr(play.runner, "budget", lambda dt, spent=None: 0.0)
    st.clock.set_speed(5)
    st.clock.paused = False
    news = "Les Nomou et les Akor font la paix."
    start, mid_frames, fooled, told, shown, date = st.tick_count, 0, 0, False, None, None
    while st.tick_count < start + 3:
        mid = "_mid_step" in st.__dict__
        before = {t["seq"] for t in play.toasts}
        now = f"an {st.clock.year}  ·  semaine {st.clock.week}"
        dates.clear()
        _frames(play)
        _stay(st)
        fresh = [t for t in play.toasts if t["seq"] not in before]
        if mid:
            assert not fresh, fresh
            # La date dessinee : celle d'entre deux semaines, pas l'horloge.
            assert dates and dates[-1] == date, (dates, date, now)
        else:
            date = now
        if any(t["text"] == news for t in fresh):
            shown = st.tick_count
        food = next(a for a in render.hud_accounts(st) if a["key"] == "vivres")
        texts = [t for t, _c, _r in food["tip_all"]]
        total = int(re.search(r"En tout : (\d+) vivres", texts[-1]).group(1))
        rows = [int(m.group(1)) for t in texts[1:-1] if (m := re.search(r" : (\d+) vivres, ", t))]
        assert rows and int(food["value"]) == total and abs(total - sum(rows)) <= len(rows), (food["value"], total, rows)
        info = render.card_view(st, band)[0]
        assert abs(round(info["stock"]) - total) <= 1, (info["stock"], total)
        if play.runner.in_step:
            mid_frames += 1
            live = sum(b.stock for b in st.bands.values() if b.tribe_id == st.viewer)
            if round(live) != total:
                fooled += 1
            if not told:
                note(st, LogKind.SURVIE, news, to=st.viewer)
                told = True
    assert mid_frames > 20 and fooled > 0, (mid_frames, fooled)
    # Dite a la fin du pas ou elle est nee (pas une semaine plus tard).
    assert shown is not None and shown <= start + 1, (shown, start)


def test_the_simulation_never_reads_what_the_screen_keeps():
    """La memoire de la prevision etait partagee : le risque de disette
    (situations, dans la semaine du monde) relisait la prevision que l'ecran
    avait gardee entre deux semaines. Une partie avec fenetre et la meme sans
    fenetre ne donnaient pas le meme risque (le jeu est deterministe)."""
    from src.kora import situations
    st, play, band = _autumn()
    st.__dict__["_risk_pending"] = True
    clean = situations._risk_disette(None, st, st.viewer)
    # L'ecran garde une prevision fausse : le risque n'en tient pas compte.
    bands.provisions(st, band)
    key, value, seen = st.__dict__["_forecast_shown"][band.id]
    st.__dict__["_forecast_shown"][band.id] = (key, {**value, "out": 99, "short": 1}, seen)
    assert situations._risk_disette(None, st, st.viewer) == clean
    st.__dict__.pop("_risk_pending")


def _savanna(want: float, season=Season.AUTOMNE):
    """Une savane (l'hiver y nourrit un peu) a l'automne (ou a `season`), la
    reserve reglee pour que la prevision dise une marge de `want` semaines de
    vivres."""
    st, play = _play(make_filled_world(40, 24, Terrain.SAVANE, wrap_x=True))
    band = st.bands[partie_carte.first_player_band(st)]
    for _ in range(80):
        if st.world.hex_season(band.position) is season:
            break
        _stay(st)
        sim.tick(st)
    lo, hi = 0.0, bands.stock_max(band, st)
    for _ in range(24):
        band.stock = (lo + hi) / 2
        if bands.margin_weeks(bands.forecast(st, band)) < want:
            lo = band.stock
        else:
            hi = band.stock
    st.__dict__.pop("_objectifs", None)
    play.selected = band.id
    _frames(play, 2)
    return st, play, band


def test_at_the_limit_is_said_as_a_risk_everywhere():
    """"Tout juste" se disait comme une reussite ("passe l'hiver tout juste")
    ; une marge de moins d'une semaine est un RISQUE (bands.TIGHT_WEEKS,
    mesures) : la jauge, la fiche, la colonne de gauche, la barre (sa
    couleur) le disent. Un tout petit manque, lui, se dit avec
    ses morts (2026-12-12, tour 8 quater : test_la_faim_dite), et la limite
    sans mort n'est pas une disette (le bandeau des risques se tait)."""
    from src.kora import situations
    for want, empty in ((0.5, False),):
        st, play, band = _savanna(want, Season.AUTOMNE if not empty else Season.HIVER)
        prov = bands.provisions(st, band)
        assert bands.food_verdict(prov) == "juste", (want, prov)
        assert (prov["out"] is not None) == empty
        shown = _shown(st, band)
        assert shown["jauge"] == "à la limite", shown
        assert shown["fiche"].startswith("À la limite"), shown
        assert shown["alerte"].split(" | ")[0].endswith("réserve à la limite"), shown
        assert shown["barre"].startswith("À la limite"), shown
        if empty:
            assert "tomberait à zéro" in shown["fiche"], shown
        drawn = " ".join(shown.values())
        assert "tout juste" not in drawn and "passe l'hiver tout" not in drawn, drawn
        food = next(a for a in render.hud_accounts(st) if a["key"] == "vivres")
        assert food["color"] == theme.C.alerte and objectifs.food_account(st, st.viewer)["danger"] == 1, food
        # Pas une disette : aucun mort prevu (le bandeau des risques se tait).
        assert situations.disette_shown(st, st.viewer) == ""
        # La fiche tient dans sa place fixe (deux lignes).
        w = play.renderer.band_hits["box"][2]
        assert len(theme.wrap(theme.font("petit"), shown["fiche"], w - 40)) <= render.SLOT_ROWS, shown["fiche"]


def test_the_bubble_says_where_the_reserve_runs_out():
    """0122 du testeur : "epuises dans environ 24 semaines", "l'hiver vient
    dans environ 10 semaines, pour 12 semaines" et "Remplissez la reserve
    avant l'hiver" a 440 vivres sur 450, dans la meme bulle. Le vide tombait
    apres l'hiver, au printemps qui ne nourrit pas encore ; la reserve etait
    pleine."""
    from src.kora import situations
    st, play, band = _autumn()
    prov = {"out": 24, "short": 30, "low": 0, "low_at": 24, "winter_in": 10, "winter_end": 22, "winter_weeks": 12,
            "lean_end": 26, "winter": 10.0, "now": 53.0, "need": 45.0, "cap": 450, "stock": 440}
    text = situations.food_warning_text(st, band, prov)
    assert "24 semaines, au printemps maigre" in text, text
    # Une phrase (2026-12-09, tour 6, le joueur : la nouvelle du risque
    # faisait dix lignes) : la cause est dans la bulle (objectifs.food_rows).
    assert "emplissez" not in text and text.count(". ") <= 1, text
    # A moitie pleine : jamais "remplissez la reserve" (elle se remplit seule,
    # la prevision le compte), jamais "une terre plus riche" sans en nommer une.
    text = situations.food_warning_text(st, band, {**prov, "stock": 200})
    assert "emplissez" not in text and "plus riche" not in text and "pleine au maximum" not in text, text
    # Un vide en plein hiver le dit aussi.
    text = situations.food_warning_text(st, band, {**prov, "out": 15, "stock": 200})
    assert "15 semaines, en plein hiver" in text, text


def test_the_toast_counts_like_the_journal(monkeypatch):
    """0156 et 0164 du testeur : la dalle disait "Famine : 2 morts dans la
    bande d'Ilta (2 fois)", le journal deux fois "1 mort" : on lisait 4
    morts. La dalle dit la somme EN COMBIEN DE FOIS, comme le journal."""
    from src.kora.gamestate import note
    from src.kora.log import LogKind
    # La famine a son alerte, plus de nouvelle (2026-12-20, nouvelles.py) : la
    # regle du compte vaut pour toute ligne qui vient a l'ecran.
    monkeypatch.setattr(partie.nouvelles, "on_screen", lambda text: True)
    st, play = _play()
    for week in (5, 6):
        st.clock.week = week
        note(st, LogKind.SURVIE, "Famine : 1 mort dans la bande d'Ilta.", to=st.viewer)
        _frames(play)
    toast = next(t for t in play.toasts if "Famine" in t["text"])
    assert toast["text"] == "Famine : 2 morts dans la bande d'Ilta, en 2 fois.", toast["text"]
    assert "(2 fois)" not in toast["text"]


def test_the_food_count_of_the_bar_shows_the_band_in_danger():
    """0187 du testeur : la barre disait 923 vivres, en clair, pendant qu'un
    clan allait mourir de faim (17 morts). La couleur de la bande la plus
    menacee (son compte : l'alerte, 2026-12-20) ; la bulle la nomme d'abord, puis chaque bande et
    sa prevision, le total a la fin. DEPUIS LE 2026-12-11 (huitieme tour,
    le testeur B : huit lignes de phrases) : la plus menacee est la premiere
    ligne (sa ligne, pas sa phrase entiere), puis son conseil en peu de mots."""
    st, play, band = _autumn()
    st.__dict__.pop("_objectifs", None)
    food = next(a for a in render.hud_accounts(st) if a["key"] == "vivres")
    assert food["color"] in (theme.C.alerte, theme.C.mauvais), food
    assert [a for a in objectifs.alertes(st) if a["key"].startswith("faim:")], "l'alerte la nomme"
    # La bulle courte : la bande menacee, et elle seule ; Alt tenu, toutes.
    short = [t for t, _c, _r in food["tip"]]
    assert short[0].startswith("Vivres : ") and not any(t.startswith("En tout") for t in short), short
    texts = [t for t, _c, _r in food["tip_all"]]
    assert short[1:3] == texts[1:3], (short, texts)
    # Les memes mots que la jauge (tour 8, les nombres) : la reserve est vide ; une ligne
    # par bande puis le conseil (tour 8, l'interface).
    assert re.search(r" vivres, (vide dans|vide en hiver|vide au printemps) ", texts[1]), texts
    # Sous la bande, ses morts et son geste (tour 8 ter, A et B : la bulle ne
    # donnait qu'un conseil, rien sur la bande la plus menacee).
    assert texts[2].startswith("    ") and " en hiver · " in texts[2], texts
    assert texts[-1].startswith("En tout : "), texts


def test_a_met_people_condition_says_it_and_the_real_count():
    """0010, 0038 du testeur : "Un peuple de 30" sans dire qu'il etait
    atteint, et "Un peuple de 30 (30/30)" quand on etait 46."""
    from src.kora.tech import Cond
    cond = Cond("pop", 30)
    assert learning.shown_progress(cond, 46, 30, "Un peuple de 30") == "Un peuple de 30 : atteint, vous êtes 46"
    assert learning.shown_progress(cond, 12, 30, "Un peuple de 30", " : ") == "Un peuple de 30 : 12 sur 30"
    assert learning.shown_progress(cond, 12, 30, "Un peuple de 30") == "Un peuple de 30 (12/30)"
    st, play = _play()
    tribe = st.tribes[st.viewer]
    people = sum(b.population for b in st.bands.values() if b.tribe_id == st.viewer)
    seen = set()
    from src.kora import tech
    for tid, t in tech.TECHS.items():
        pop = next((c for c in t.conds if c.kind == "pop"), None)
        if pop is None or tid in tribe.knowledge or (pop.need <= people) in seen:
            continue
        lines = [text for text, _ok in objectifs._tech_detail(st, tribe, tid) if text.startswith("Un peuple de")]
        if not lines:
            continue
        seen.add(pop.need <= people)
        text = lines[0]
        if pop.need <= people:
            assert f"Un peuple de {pop.need} : atteint, vous êtes {people}" in text, text
        else:
            assert f"Un peuple de {pop.need} : {people} sur {pop.need}" in text, text
    assert seen == {True, False}, (people, seen)


def test_the_attachment_bubble_has_no_decimals_and_no_repeat():
    """0009 du testeur : "le clan obeit a 40.0 et plus... partir sous 20.0",
    puis la definition du lexique qui redisait la meme chose."""
    st, play = _play()
    band = st.bands[bands.split_band(st, partie_carte.first_player_band(st))]
    from src.kora import chiefs
    for loy in (80.0, 30.0, 10.0):
        band.loyalty = loy
        text = render.attachment_tip(chiefs.clan_view(st, band))
        rows = theme.with_terms([(text, theme.C.lin, "mini")])
        whole = " ".join(r[0] for r in rows)
        assert not re.search(r"\d\.\d", whole), whole
        assert whole.count("Le chef tout proche") <= 1 and whole.count("de 0 à 100") == 1, whole
        assert whole.count(f"ous {chiefs.OBEY:.0f}") + whole.count(f"ous {chiefs.FAITHFUL:.0f}") <= 3, whole


def test_the_goal_does_not_jump_when_alerts_come_and_go(monkeypatch):
    """0084 puis 0087 du testeur : le chemin du premier village, sous les
    alertes, sautait de haut en bas a chaque alerte qui venait ou partait.
    Il est en haut de la colonne : les alertes passent dessous."""
    st, play = _play()
    _frames(play, 2)
    box = play.renderer.goal_box
    assert box is not None
    fake = [{"key": f"x{i}", "text": f"Alerte {i}", "tone": "alerte", "icon": "famine", "action": "tab_tribu"} for i in range(3)]
    monkeypatch.setattr(objectifs, "alertes", lambda state: fake)
    _frames(play, 2)
    assert play.renderer.goal_box == box
    # Les alertes sont dessous, sans le chevaucher.
    first = play.renderer.alert_hits[0][0]
    assert first[1] >= box[1] + box[3], (first, box)
    monkeypatch.setattr(objectifs, "alertes", lambda state: [])
    _frames(play, 2)
    assert play.renderer.goal_box == box


def test_a_clan_card_says_clan_and_its_attachment_once():
    """0010 du testeur : la fiche d'un clan disait "Bande" et redisait
    "Attachement : 80" sous la jauge d'attachement."""
    from src.kora import chiefs
    from test_textes_et_bulles import _two_clans
    st, play = _play()
    clan = next(b for b in _two_clans(st) if not chiefs.is_chief_band(st, b))
    info = band_summary(st, clan.id)
    lines = band_lines(info)
    assert lines[0].startswith("Clan  ·  "), lines
    assert not any(line.startswith("Attachement :") for line in lines), lines
    assert any(g["label"] == "Attachement" for g in render.band_gauges(st, clan, info))


def _shown_with(st, band, **change) -> dict:
    """Ce que l'ecran dit si la prevision de l'ecran (bands.provisions)
    etait autre (change) : la memoire d'entre deux semaines est reecrite,
    les memoires de l'objectif et de la barre videes."""
    bands.provisions(st, band)
    key, value, seen = st.__dict__["_forecast_shown"][band.id]
    prov = {**value, **change}
    st.__dict__["_forecast_shown"][band.id] = (key, prov, seen)
    st.__dict__.pop("_objectifs", None)
    st.__dict__.pop("_screen_view", None)
    return prov


def test_a_tight_winter_still_far_is_said_without_an_alert():
    """Joue sur la sauvegarde du testeur (2026-12-08) : au printemps, "la
    bande d'Ilta : reserve a la limite, au plus bas 33 vivres dans 52
    semaines" (l'hiver d'APRES, tout l'ete pour remplir la reserve) ; et,
    corrige, "passe l'hiver" EN VERT a cote de "au plus bas 18 vivres" pour
    46 bouches. Une limite pour un hiver encore loin : orange, dite, sans
    alerte ni pastille ; la meme limite avec l'hiver dans 10 semaines : un
    risque (bands.near : la meme regle que le vide)."""
    st, play, band = _autumn()
    need = band.population
    prov = _shown_with(st, band, out=None, short=0, low=int(need * 0.4), low_at=50, winter_in=38)
    assert bands.food_verdict(prov) == "tient" and bands.tight_later(prov)
    shown = _shown(st, band)
    assert shown["jauge"] == "juste l'hiver prochain", shown
    assert shown["fiche"].startswith("L'hiver prochain : au plus bas environ"), shown
    assert str(int(need * 0.4)) in shown["fiche"] and "50 semaines" in shown["fiche"], shown
    assert shown["alerte"] == "", shown
    assert shown["barre"].startswith("L'hiver prochain sera à la limite pour la bande"), shown
    assert "passe l'hiver" not in " ".join(shown.values()), shown
    food = next(a for a in render.hud_accounts(st) if a["key"] == "vivres")
    assert objectifs.food_account(st, st.viewer)["danger"] == 0, food
    # L'hiver qui l'amene commence dans 10 semaines : un risque.
    assert bands.food_verdict({**prov, "winter_in": 10}) == "juste"
    # Le vide suit la meme regle : 30 semaines, l'hiver dans 22 -> une alerte.
    assert bands.food_verdict({**prov, "out": 30, "short": 80, "low": 0, "low_at": 30, "winter_in": 22}) == "vide"
    assert bands.food_verdict({**prov, "out": 30, "short": 80, "low": 0, "low_at": 30, "winter_in": 40}) == "loin"


def test_an_empty_reserve_is_said_empty():
    """Joue sur la sauvegarde du testeur (2026-12-08) : la fiche du clan
    disait "0" et "epuises dans 1 sem.", la barre "0 vivres, epuises dans 1
    sem." : deja vide, la faim vient cette semaine (bands.emptied)."""
    st, play, band = _autumn()
    band.stock = 0.0
    prov = _shown_with(st, band, out=1, short=12, low=0, low_at=1, stock=0)
    assert bands.food_verdict(prov) == "vide" and bands.emptied(prov)
    shown = _shown(st, band)
    # UNE DONNEE, LES MEMES MOTS (tour 8) : la reserve est "vide" partout.
    assert shown["jauge"] == "vide", shown
    assert shown["alerte"].split(" | ")[0].endswith(": réserve vide"), shown
    assert shown["barre"].startswith("La réserve de la bande d'Ilta est vide : la faim vient cette semaine"), shown
    assert "la faim vient cette semaine" in shown["fiche"], shown
    food = next(a for a in render.hud_accounts(st) if a["key"] == "vivres")
    texts = " ".join(t for t, _c, _r in food["tip_all"])
    assert "0 vivres, vide" in texts and "dans 1" not in texts, texts
    assert "D'ici un mois : stable" in texts, "vide : aucune pointe, ni hausse ni baisse"
    alert = next(a for a in objectifs.alertes(st) if a["key"] == f"faim:{band.id}")
    assert "réserve vide, la faim vient cette semaine" in alert["tip"], alert["tip"]
    assert alert["rows"] == objectifs.band_food(st, band)["rows"], "l'alerte et la fiche disent la même chose"


def test_the_column_and_the_bar_name_the_bands_in_the_same_order():
    """Joue sur la sauvegarde du testeur (2026-12-08) : la bulle de la barre
    nommait d'abord le clan de Nearsen (32 semaines) puis celui de Diar (30),
    sa phrase du haut celui de Diar, la colonne de gauche Nearsen d'abord.
    Partout : la reserve qui se vide le plus tot d'abord."""
    st, play, band = _autumn()
    st.clock.paused = True
    other = st.bands[bands.split_band(st, band.id)]
    # Sans plan d'hiver (« gardez-la ici » tairait l'alerte d'une moitie :
    # objectifs.waiting_on) : l'ordre seul.
    _with_plan(st, {})
    _shown_with(st, band, out=12, short=40, low=0, low_at=12)
    _shown_with(st, other, out=6, short=40, low=0, low_at=6)
    food = objectifs.food_state(st, st.viewer)
    rows = [text for text, _tone in food["rows"]]
    first = objectifs._who(st, other)
    assert rows[0].lower().startswith(first.lower()) and first.split(" ", 1)[1] in food["text"], (rows, food["text"])
    keys = [a["key"] for a in objectifs.alertes(st) if a["key"].startswith("faim:")]
    assert keys == [f"faim:{other.id}", f"faim:{band.id}"], keys


# --- troisieme tour (2026-12-08) : ce que les testeurs ont vu en jouant -------------------


def _slot_rows(text: str) -> int:
    """Le nombre de lignes de la place fixe de la fiche (render : "petit",
    la largeur de la fiche moins ses marges) : au-dela de render.SLOT_ROWS,
    la fin est coupee ("...") et ne se lit qu'au survol."""
    from src.kora.layout import BAND_CARD_W
    return len(theme.wrap(theme.font("petit"), text, BAND_CARD_W - 40))


def _two_lands(stock: float = 150.0):
    """Une steppe (l'hiver n'y donne presque rien) a l'ouest, une jungle (il y
    nourrit encore) a l'est ; la bande dans la steppe, a l'automne, a cinq
    semaines de marche de la jungle."""
    from src.kora.world import World, offset_to_axial
    grid = [[Terrain.STEPPE if c < 20 else Terrain.JUNGLE for c in range(40)] for _ in range(24)]
    st, play = _play(World(grid, wrap_x=True))
    band = st.bands[partie_carte.first_player_band(st)]
    band.position = offset_to_axial(15, 12)
    band.fu = band.fv = -1
    for _ in range(80):
        if st.world.hex_season(band.position) is Season.AUTOMNE:
            break
        _stay(st)
        # Elle n'a pas faim en attendant l'automne (la steppe l'affamerait).
        band.stock = bands.stock_max(band, st)
        sim.tick(st)
    # Trente bouches : la jungle les nourrit, l'hiver compris.
    from src.kora import population
    if band.population > 30:
        population.kill(band, band.population - 30, population.FAMINE_WEIGHTS)
    band.stock = stock
    st.__dict__.pop("_objectifs", None)
    play.selected = band.id
    _frames(play, 2)
    return st, play, band


def _map_weeks(st, band) -> int:
    """La duree que la carte ecrit au bout du chemin ("5 semaines")."""
    from src.kora import path, points
    tribe = st.tribes[band.tribe_id]
    return path.travel_weeks(
        st.world, band.position, band.path, water_ok=bool(tribe.cabotage), costs=bands.costs_of(st, band.tribe_id),
        point=points.point_of(st.world, band), aim=points.aim_of(st.world, band),
    )


def test_a_band_on_its_way_is_judged_where_it_goes(monkeypatch):
    """LE PLUS GRAVE du troisieme tour : un clan parti vers une terre plus
    riche (arrivee dans 3 semaines) se faisait dire "S'il hiverne ou il
    est... epuises... changez de terre" par la fiche, l'alerte et la barre ;
    arrive, il passait l'hiver. La prevision d'une bande en marche suit sa
    marche et lit SA DESTINATION, et le dit ; et elle se realise."""
    from src.kora import situations
    from src.kora.world import offset_to_axial
    st, play, band = _two_lands()
    _no_events(monkeypatch, st)
    stay = _shown(st, band)
    assert bands.food_verdict(bands.provisions(st, band)) == "vide"
    assert stay["alerte"] and objectifs.band_food(st, band)["rows"][0][0].startswith("Vide dans"), stay
    assert bands.set_goto(st, band.id, offset_to_axial(25, 12))
    walk = _map_weeks(st, band)
    prov = bands.provisions(st, band)
    assert prov["walk"] == walk >= 2 and bands.food_verdict(prov) == "tient", prov
    shown = _shown(st, band)
    assert shown["jauge"] == "passe l'hiver là-bas", shown
    # Montre, plutot que dit (2026-12-09, tour 6) : l'arrivee et l'hiver la-bas.
    chips = render.band_chips(st, band, band_summary(st, band.id))
    assert chips[:2] == [("pas", f"arrivée : {walk} sem.", "neutre"), ("hiver", "passe l'hiver là-bas", "gain")], chips
    assert _slot_rows(shown["fiche"]) <= render.SLOT_ROWS, shown["fiche"]
    assert shown["alerte"] == "", shown
    drawn = " ".join(shown.values())
    assert "reste où" not in drawn and "hiverne" not in drawn and "changez de terre" not in drawn, drawn
    assert situations.disette_shown(st, st.viewer) == ""
    food = next(a for a in render.hud_accounts(st) if a["key"] == "vivres")
    assert objectifs.food_account(st, st.viewer)["danger"] == 0, food
    # Et cela se realise : elle arrive, et passe l'hiver.
    low = prov["low"]
    seen = band.stock
    for _ in range(prov["low_at"]):
        if not band.path:
            band.order = stay_order()
        sim.tick(st)
        seen = min(seen, band.stock)
        assert sim.band_hunger(st, band) != "famine"
    assert seen > 0 and abs(seen - low) <= max(10, 0.3 * low), (seen, low)


def test_a_band_walking_to_a_poor_land_is_told_so():
    """L'inverse : une bande qui marche vers une terre ou l'hiver la videra
    l'entend dire, la-bas ("marche vers une terre ou ses vivres seront
    epuises"), jamais "s'il reste ou il est"."""
    from src.kora.world import offset_to_axial
    st, play, band = _two_lands()
    band.position = offset_to_axial(25, 12)
    band.fu = band.fv = -1
    assert bands.set_goto(st, band.id, offset_to_axial(12, 12))
    walk = _map_weeks(st, band)
    prov = bands.provisions(st, band)
    assert prov["walk"] == walk and bands.food_verdict(prov) == "vide", prov
    shown = _shown(st, band)
    chips = render.band_chips(st, band, band_summary(st, band.id))
    assert chips[0] == ("pas", f"arrivée : {walk} sem.", "neutre"), chips
    assert any(tone == "perte" and label.endswith("là-bas") for _i, label, tone in chips), chips
    assert _slot_rows(shown["fiche"]) <= render.SLOT_ROWS, shown["fiche"]
    assert shown["alerte"], shown
    assert f"là où elle va (arrivée dans {walk} semaines)" in shown["barre"], shown
    assert "reste où" not in " ".join(shown.values()), shown


def test_a_new_game_does_not_replay_a_winter_that_is_not_there():
    """Partie neuve (le testeur) : "au plus bas environ 84 vivres (dans 5
    semaines)" a cote de "6 de plus / sem." ; puis, a la semaine 5, "epuises
    dans environ 47 semaines" en orange. La partie commence au printemps
    PARTOUT ; la prevision rejouait l'hiver que le calendrier garde encore
    loin de l'equateur. La saison d'un lieu ne recule jamais
    (bands.season_line) : la meme que la carte, semaine apres semaine. Et un
    hiver qui videra la reserve dans plus de six mois se dit sans alarme."""
    st, play = _play(sim._default_world())
    band = st.bands[partie_carte.first_player_band(st)]
    prov = bands.provisions(st, band)
    assert prov["now"] > prov["need"]
    # Aucun creux : la reserve monte des la premiere semaine. Le plus bas est
    # le jour ou elle se vide, ou la fin du PREMIER hiver, celui du bout de
    # l'an (2026-12-21, les ages : la bande ne gagne plus 26 % de bouches, sa
    # reserve passe tout juste cet hiver-la).
    assert prov["dip_at"] == 0 and prov["low_at"] in (0, prov.get("out"), 52), prov
    play.selected = band.id
    _frames(play, 2)
    shown = _shown(st, band)
    # Le plus bas d'un hiver a un an d'ici se dit de L'HIVER PROCHAIN.
    assert "au plus bas environ" not in shown["fiche"] or prov["low_at"] == 0 or shown["fiche"].startswith("L'hiver prochain : "), shown
    if bands.food_verdict(prov) == "loin":
        gauge = next(g for g in render.band_gauges(st, band, band_summary(st, band.id)) if g["label"] == "Vivres")
        assert gauge["color"] == theme.C.lin and gauge["note"].startswith("vide "), gauge
        assert shown["alerte"] == "", shown
        assert objectifs.food_state(st, st.viewer)["tone"] == "info"
    # Les saisons prevues, contre celles de la carte, une annee durant.
    w = st.world
    spots = [band.position] + [type(band.position)(band.position.q, r) for r in (2, w.height // 5, w.height // 3)]
    lines = {h: bands.season_line(w, h, st.clock.week, 52) for h in spots}
    for k in range(52):
        st.clock.advance_week()
        sim.apply_season_spread(st)
        for h in spots:
            assert w.hex_season(h) is lines[h][k], (h, k, w.hex_season(h), lines[h][k])


def test_a_shortage_that_passes_is_said_as_such(monkeypatch):
    """Le testeur, an 4 : 27 vivres, "il manque 6 / sem." et "La collecte
    d'ici ne le nourrit pas : epuises dans environ 52 semaines" ; le pays
    trop cueilli se refaisait, la reserve remontait a 173. Le creux d'abord
    (bands.provisions "dip"), et pourquoi il passe ; pas d'alerte."""
    st, play = _play()
    band = st.bands[partie_carte.first_player_band(st)]
    _no_events(monkeypatch, st)
    for _ in range(30):
        if st.world.hex_season(band.position) is Season.PRINTEMPS and st.clock.week >= 2:
            break
        _stay(st)
        sim.tick(st)
    for h in bands.forage_hexes(st, band):
        st.world.set_exhaustion(h, 0.5)
    band.stock = 2.0 * band.population
    st.__dict__.pop("_objectifs", None)
    st.__dict__.pop("_forecast_shown", None)
    prov = bands.provisions(st, band)
    assert prov["now"] < prov["need"] - 0.5 and prov["dip_at"] > 0 and prov["back_at"] is not None, prov
    shown = _shown(st, band)
    # Vu en jouant (an 7) : le creux d'abord, l'hiver ensuite, coupe ("si
    # elle reste ici ...") sous une jauge qui disait "vide en hiver (38 sem.)".
    # La phrase dit d'abord ce que dit la jauge, puis le creux, en deux lignes.
    # (2026-12-09, tour 6 : une ligne courte, le creux d'abord ; l'hiver est
    # dans la jauge.)
    assert re.search(r"\((\d+) sem\.\)", shown["jauge"]), shown
    assert "Le pays trop cueilli se refait" in shown["fiche"] and "puis elle remonte" in shown["fiche"], shown
    assert _slot_rows(shown["fiche"]) <= render.SLOT_ROWS, shown["fiche"]
    tip = objectifs.band_food(st, band)["tip"]
    if prov["short"] >= 1:
        # UN NOMBRE ANNONCE A SON POURQUOI (2026-12-11, tour 8 bis) : la bulle
        # dit le compte du manque (« −75 vivres » : la reserve moins ce qui
        # manque a la collecte) ; le creux est sur la fiche. Jamais « dès
        # aujourd'hui » pour un creux qui passe.
        got = re.search(r"Cause : la collecte manque de (\d+) (?:d'ici \d+ sem\.|jusqu'au printemps|jusqu'à la fin de l'hiver|sur un an)", tip)
        # Ou (2026-12-21, moins de bouches) : la collecte donne assez sur un an,
        # et la reserve pleine en a perdu : le meme compte.
        lost = re.search(r"Cause : la collecte donne (\d+) de plus sur un an, (\d+) perdus faute de place", tip)
        gain = -int(got.group(1)) if got else int(lost.group(1)) - int(lost.group(2)) if lost else None
        assert gain is not None and abs(round(band.stock) + gain + prov["short"]) <= 2, (tip, prov["short"])
        assert "aujourd'hui" not in tip, tip
    else:
        assert "puis remonte (le pays trop cueilli se refait)" in tip and "Creux : " in tip, tip
    assert "La collecte d'ici ne" not in shown["fiche"] and shown["alerte"] == "", shown
    # Et cela se realise : le creux, puis la reserve remonte.
    low = band.stock
    for _ in range(prov["back_at"] + 1):
        _stay(st)
        sim.tick(st)
        low = min(low, band.stock)
    assert abs(low - prov["dip"]) <= 0.1 * band.population and band.stock >= prov["stock"] - 1, (low, prov)


def _starving_next_to_the_chief():
    """L'hiver d'une vallee : la bande du chef (300 vivres) et, a cote, un
    clan affame (0 vivres, des morts la semaine finie)."""
    from src.kora import population
    st, play, band = _autumn()
    st.clock.paused = True
    clan = st.bands[bands.split_band(st, band.id)]
    for _ in range(30):
        if st.world.hex_season(band.position) is Season.HIVER:
            break
        _stay(st)
        sim.tick(st)
    _grown(band, HALF_PEOPLE), _grown(clan, HALF_PEOPLE)
    band.stock, clan.stock = 300.0, 0.0
    clan.famine_tick = st.tick_count - 1
    population.record_famine(clan, st.tick_count - 1, 2)
    st.__dict__.pop("_objectifs", None)
    st.__dict__.pop("_forecast_shown", None)
    play.selected = clan.id
    _frames(play, 2)
    return st, play, band, clan


def _played(st, clan_id, mode, tip=None, weeks=30) -> dict:
    """LE CONSEIL JOUE SUR UNE COPIE (2026-12-09, tour 6 : "le test d'un
    conseil JOUE le conseil") : "rester" (rien), "reunir" (Reunir, la
    bande du clan), "conseil" (le conseil `tip` a la lettre : Reunir ;
    Scinder puis chaque moitie a son repere ; aller au repere), puis
    `weeks` semaines. Rend {"morts": de faim, du peuple, "gens": a la fin}."""
    import copy as _copy
    from src.kora import population
    from src.kora.gamestate import SCREEN_MEMOS
    o = _copy.deepcopy(st)
    for memo in SCREEN_MEMOS:
        o.__dict__.pop(memo, None)
    me = o.viewer
    dead = [0]
    record = population.record_famine

    def count(band, tick, n, gone=0):
        # Ce que la faim prend, comme la prevision : les morts et les partis.
        if band.tribe_id == me:
            dead[0] += n + gone
        record(band, tick, n, gone)

    population.record_famine = count
    try:
        if mode == "reunir" or (mode == "conseil" and tip["kind"] == "reunir"):
            bands.merge_bands(o, clan_id)
        elif mode == "conseil" and tip["kind"] == "scinder":
            new = bands.split_band(o, clan_id)
            for bid, mark in zip((clan_id, new), tip["marks"]):
                assert bands.set_goto(o, bid, mark["hex"])
        elif mode == "conseil":
            assert bands.set_goto(o, clan_id, tip["marks"][0]["hex"])
        o.clock.paused = False
        for _ in range(weeks):
            for b in o.bands.values():
                if b.tribe_id == me and not b.path:
                    b.order = stay_order()
            sim.tick(o)
    finally:
        population.record_famine = record
    return {"morts": dead[0], "gens": sum(b.population for b in o.bands.values() if b.tribe_id == me)}


def test_a_starving_clan_next_to_a_rich_band_is_told_to_merge():
    """Le testeur : un clan mourait de faim a cote de la bande du chef et de
    ses vivres, et l'alerte disait seulement "menez-le vers une terre plus
    riche". Reunir est propose quand la bande reunie passe l'hiver (le plan
    d'hiver du peuple : situations.winter_plan, 2026-12-09, tour 6) ; la
    fiche le MONTRE (sa pastille), sa bulle et l'alerte le disent avec les
    memes mots ; joue, il sauve le clan. Et le bouton dit qui vient. Et la
    mort de la semaine finie se dit "cette semaine"."""
    from src.kora import orders, population, situations
    st, play, band, clan = _starving_next_to_the_chief()
    # Un petit clan : 300 vivres nourrissent la bande reunie.
    population.kill(clan, clan.population - 8, population.FAMINE_WEIGHTS)
    for memo in ("_objectifs", "_forecast_shown", "_winter_plan"):
        st.__dict__.pop(memo, None)
    assert sim.band_hunger(st, clan) == "famine"
    shown = _shown(st, clan)
    assert shown["jauge"] == "la faim tue", shown
    tip = situations.plan_of(st, clan)[0]
    assert tip["kind"] == "reunir", tip
    chips = render.band_chips(st, clan, band_summary(st, clan.id))
    assert ("reunir", "Réunir à la bande d'Ilta", "conseil") in chips, chips
    view = objectifs.band_food(st, clan)
    # La bulle : le geste en une ligne (le texte entier : la nouvelle).
    assert view["rows"][-1] == ("Conseil : réunissez-le à la bande d'Ilta", "conseil"), view["rows"]
    # Les derniers morts et quand (tour 8 ter : « Faim : 2 morts cette semaine »).
    assert "morts cette semaine" in shown["fiche"] or "mort cette semaine" in shown["fiche"], shown
    assert _slot_rows(shown["fiche"]) <= render.SLOT_ROWS, shown["fiche"]
    alert = next(a for a in objectifs.alertes(st) if a["key"] == f"faim:{clan.id}")
    assert "mort" in alert["text"].split(" : ")[-1] and alert["text"].endswith("de faim") and alert["rows"] == view["rows"], alert
    assert "Conseil : réunissez-le à la bande d'Ilta" in objectifs.food_state(st, st.viewer)["text"]
    # Joue : reuni, plus personne ne meurt ; reste, il meurt.
    assert _played(st, clan.id, "conseil", tip)["morts"] == 0
    assert _played(st, clan.id, "rester")["morts"] >= 1
    # Le bouton dit QUI REJOINT QUI, comme la nouvelle qui suivra (vu en
    # jouant : "la bande d'Ilta rejoint celle-ci" au survol du clan, puis "Le
    # clan de Diar rejoint la bande d'Ilta" au journal), du clan comme de la
    # bande du chef.
    lead = clan.leader.name
    hint = orders.hints(st, clan.id)["merge"]
    want = f"Le clan {objectifs.francais.de(lead)} rejoint la bande d'Ilta tout de suite ({band.population + clan.population} personnes, 300 vivres ensemble) ; {lead} devient l'un de ses anciens."
    assert hint == want, hint
    assert orders.hints(st, band.id)["merge"] == want


def test_a_band_no_gesture_saves_is_told_so(monkeypatch):
    """AUCUN GESTE NE LA SAUVE (2026-12-09, tour 6, en jouant sa partie : la
    bande du chef, 50 bouches, l'hiver de l'an 8, 0 vivre ; le plan ne
    trouvait ni Reunir, ni une terre, ni Scinder, et la bulle se taisait) :
    la bulle le dit, la meme dans l'alerte ; avec un conseil, elle ne le dit
    pas."""
    from src.kora import situations
    st, play, band, clan = _starving_next_to_the_chief()
    # Les gestes possibles, nommes (tour 8 ter : « ni Réunir » quand Réunir
    # etait allume ; objectifs.no_gesture_words).
    nothing = "Aucun geste sûr : pas de terre à portée ; Réunir, Scinder ne suffisent pas"
    assert situations.plan_of(st, clan), "le clan reçoit un conseil"
    assert nothing not in [text for text, _tone in objectifs.band_food(st, clan)["rows"]]
    monkeypatch.setattr(situations, "plan_of", lambda _st, _b: [])
    for memo in ("_objectifs", "_forecast_shown", "_winter_plan"):
        st.__dict__.pop(memo, None)
    view = objectifs.band_food(st, clan)
    assert (nothing, "alerte") in view["rows"], view["rows"]
    alert = next(a for a in objectifs.alertes(st) if a["key"] == f"faim:{clan.id}")
    assert alert["rows"] == view["rows"], alert


def test_a_split_says_where_each_half_goes_and_comes_true():
    """2026-12-09, tour 6, le testeur : "Scindez-le" ne disait pas ou mener
    les moities ; suivi, l'une repartait vers le meme lieu que l'autre bande,
    puis la bande reunie se faisait dire "scindez", et ainsi de suite. Le
    clan affame (23 personnes) a cote de la bande du chef (23, 300 vivres) :
    reunis, il en mourrait encore ; le plan dit de le scinder, ET OU VA
    CHAQUE MOITIE (deux reperes, assez loin l'un de l'autre pour ne pas
    cueillir les memes lieux, aucun la ou une autre bande va), seulement
    parce qu'ainsi menees les deux passent l'hiver. JOUE sur des copies :
    rester et reunir tuent, le conseil ne tue personne ; scinde, chaque
    moitie se voit conseiller un repere, jamais de se reunir a l'autre."""
    from src.kora import situations
    from src.kora.world import hex_distance_wrapped
    st, play, band, clan = _starving_next_to_the_chief()
    tip = situations.plan_of(st, clan)[0]
    assert tip["kind"] == "scinder" and len(tip["marks"]) == 2, tip
    a, b = (m["hex"] for m in tip["marks"])
    assert hex_distance_wrapped(a, b, st.world.width, st.world.wrap_x) >= situations.PLAN_SPREAD
    assert "une moitié au repère (" in tip["text"] and "l'autre à l'autre repère (" in tip["text"], tip["text"]
    # La bande du chef reste : elle passe quand le clan aura suivi le sien.
    assert situations.plan_of(st, band)[0]["kind"] == "rester"
    # La fiche montre le geste (sa pastille), l'alerte et la bulle disent la meme phrase.
    view = objectifs.band_food(st, clan)
    assert ("scinder", "Scinder : une moitié à chaque repère", "conseil") in view["chips"], view["chips"]
    alert = next(a for a in objectifs.alertes(st) if a["key"] == f"faim:{clan.id}")
    assert alert["rows"] == view["rows"] and view["rows"][-1] == ("Conseil : scindez-le : une moitié au repère, l'autre à l'autre", "conseil"), view["rows"]
    # Joue.
    stay, merge, done = (_played(st, clan.id, mode, tip) for mode in ("rester", "reunir", "conseil"))
    assert stay["morts"] >= 5 and merge["morts"] >= 5, (stay, merge)
    assert done["morts"] == 0, done
    # Scinde : chaque moitie a son repere, celui que le conseil montrait.
    new = bands.split_band(st, clan.id)
    for memo in ("_objectifs", "_forecast_shown", "_winter_plan"):
        st.__dict__.pop(memo, None)
    after = {bid: situations.plan_of(st, st.bands[bid])[0] for bid in (clan.id, new)}
    assert {t["kind"] for t in after.values()} == {"lieu"}, after
    assert {t["marks"][0]["hex"] for t in after.values()} == {a, b}, after


def test_the_split_marker_hover_says_what_the_advice_promises():
    """Le jeu pilote (2026-12-10, sa partie de l'an 6) : le conseil disait
    "Scinder : une moitie au repere" et le survol du repere, qui comptait la
    bande entiere, "-28 la-bas, pire qu'ici". Le survol d'un repere de
    conseil dit ce que le conseil promet (objectifs.advice_chips) : la
    MOITIE qui y va, sa marche et l'hiver qu'elle y passe, comme le plan
    l'a jouee, et le geste a faire d'abord ; la tete de la rangee dit "Une
    moitie" (le jeu, Play : son survol). Joue : chaque moitie menee a son
    repere y passe l'hiver."""
    from src.kora import situations
    st, play, band, clan = _starving_next_to_the_chief()
    tip = situations.plan_of(st, clan)[0]
    assert tip["kind"] == "scinder", tip
    whole = []
    for mark in tip["marks"]:
        chips = objectifs.march_chips(st, clan, mark["hex"])
        texts = [label for _i, label, _t in chips]
        assert texts[0] == f"{mark['weeks']} sem.", (chips, mark)
        winter = "à la limite là-bas" if mark["verdict"] == "juste" else "passe l'hiver là-bas"
        assert winter in texts and "pire que rester" not in texts, chips
        assert not any(label.endswith("là-bas") and label.startswith("−") for label in texts), chips
        assert ("scinder", "clic : scinder", "conseil") in chips, chips
        # La bande entiere sur ce chemin (l'ancien survol) : ce qu'il disait.
        whole.append([label for _i, label, _t in objectifs.systems.drive(objectifs._march_chips_steps(st, clan, mark["hex"]))])
    assert any("pire que rester" in w or any(lb.startswith("−") for lb in w) for w in whole), whole
    # Le survol dans le jeu : "Une moitie", puis les pastilles promises.
    play.selected = clan.id
    play._go_seen = ((clan.id, tip["marks"][0]["hex"]), play.now - 1.0)
    assert play._march_hover(tip["marks"][0]["hex"]) == objectifs.march_chips(st, clan, tip["marks"][0]["hex"])
    assert objectifs.advice_mark(st, clan, tip["marks"][0]["hex"]) is not None
    # Joue : scinde, chaque moitie a son repere ; personne ne meurt.
    assert _played(st, clan.id, "conseil", tip)["morts"] == 0


def test_an_order_in_pause_does_no_whole_forecast_in_a_frame(monkeypatch):
    """Tour 6 ter (2026-12-10, le coordinateur : "une image de 38 a 91 ms se
    sent ; une fiche qui change une ou deux images plus tard, non") : apres
    un ordre en pause, le dessin refaisait la prevision de la bande envoyee
    d'un bloc (bands.SCREEN_FORECASTS 1 : 9 a 15 ms sur une machine
    chargee). Maintenant aucune : la fiche garde celle d'avant, Play.
    _plan_frame la refait en morceaux (la bande choisie d'abord), et la
    fiche dit la nouvelle quelques images plus tard. La recherche de ce que
    couterait d'y aller, la souris posee apres le clic (objectifs.
    march_chips), aussi."""
    from src.kora.world import axial_to_offset, offset_to_axial
    st, play, band, clan = _starving_next_to_the_chief()
    whole = []
    real = bands._provisions_steps

    def spy(state, b, pending=False, dry=False):
        # Une prevision qui commence pendant le dessin : entiere dans l'image.
        if "_forecast_work" in state.__dict__:
            whole.append(b.id)
        return (yield from real(state, b, pending, dry))

    monkeypatch.setattr(bands, "_provisions_steps", spy)
    before = objectifs.band_food(st, clan)
    c, r = axial_to_offset(clan.position)
    goal = offset_to_axial((c + 3) % st.world.width, r)
    assert bands.set_goto(st, clan.id, goal)
    _frames(play, 1)
    # L'image de l'ordre : rien d'entier dans le dessin (la fiche d'avant).
    assert not whole, whole
    # Quelques images (entre deux, en morceaux) : la nouvelle.
    for _ in range(40):
        _frames(play, 1)
        if not play._forecast_wanted and play._forecast_job is None:
            break
    assert not whole, whole
    after = objectifs.band_food(st, clan)
    assert after["rows"] != before["rows"] and any("arrivée" in text for text, _t in after["rows"]), after["rows"]
    # Ce que couterait d'y aller : demande pendant l'image, cherche en morceaux.
    play._go_seen = ((clan.id, goal), play.now - 1.0)
    st.__dict__["_forecast_work"] = [0, set()]
    far = offset_to_axial((c + 6) % st.world.width, r)
    play._go_seen = ((clan.id, far), play.now - 1.0)
    assert play._march_hover(far) == [] and st.__dict__.get("_march_wanted") == (clan.id, st.world.canonicalize(far), None)
    st.__dict__.pop("_forecast_work")
    for _ in range(40):
        _frames(play, 1)
        if play._go_job is None and "_march_wanted" not in st.__dict__:
            break
    st.__dict__["_forecast_work"] = [0, set()]
    got = play._march_hover(far)
    st.__dict__.pop("_forecast_work")
    assert got and got[0][0] == "pas", got
    assert got == objectifs.march_chips(st, clan, far)


def test_the_hover_counts_from_the_point_a_click_would_reach():
    """Le jeu pilote (2026-12-10, tour 6 ter, sa partie de l'an 6) : la
    souris posee sur un lieu, "Y aller [2 sem.] [-36 la-bas]" ; un clic au
    meme pixel, et la fiche de la bande envoyee disait "-22 la-bas" : le
    survol comptait du centre du lieu, le clic mene au POINT clique (le
    monde sans grille). Le survol part du meme point (partie_carte.aim_at,
    objectifs.march_chips aim) : sa marche et ses morts sont celles de la
    fiche une fois l'ordre donne a ce point."""
    import copy as _copy
    from src.kora import points
    from src.kora.gamestate import SCREEN_MEMOS
    from src.kora.world import axial_to_offset, offset_to_axial
    st, play, band, clan = _starving_next_to_the_chief()

    def numbers(chips):
        out = []
        for _i, label, _t in chips:
            label = label.removeprefix("arrivée : ")
            if label.endswith(" sem.") or label.endswith("en route") or (label.startswith("−") and label.endswith("là-bas")):
                out.append(label)
        return out

    c, r = axial_to_offset(clan.position)
    tried = 0
    for dc, dr in ((3, 0), (2, 2), (4, -1)):
        goal = st.world.canonicalize(offset_to_axial((c + dc) % st.world.width, r + dr))
        u0, v0 = points.center(goal)
        for du, dv in ((0, 0), (20, 8), (-18, -10), (10, -20)):
            aim = (u0 + du, v0 + dv)
            if points.cell_of(st.world, *aim) != goal:
                continue
            hover = objectifs.march_chips(st, clan, goal, aim)
            o = _copy.deepcopy(st)
            for memo in SCREEN_MEMOS + ("_march_hover",):
                o.__dict__.pop(memo, None)
            assert bands.set_goto(o, clan.id, goal, aim=aim, wide=True)
            card = render.band_chips(o, o.bands[clan.id], band_summary(o, clan.id))
            assert numbers(hover) == numbers(card), (goal, aim, hover, card)
            tried += 1
    assert tried >= 6, tried


def test_an_order_to_another_band_in_pause_refreshes_this_one():
    """2026-12-09, tour 6, le testeur, en pause : la moitie scindee envoyee a
    son repere, l'alerte et la fiche de l'autre moitie disaient encore ce
    qu'elles disaient avant l'ordre (elles ne cueillent plus les memes
    lieux). Ce que l'ecran garde (objectifs.band_food, bands.provisions, le
    plan d'hiver) se refait des qu'une bande du peuple recoit un ordre
    (bands.roads_of), la pause n'y change rien."""
    from src.kora import situations
    from src.kora.gamestate import SCREEN_MEMOS
    st, play, band, clan = _starving_next_to_the_chief()
    new = bands.split_band(st, clan.id)
    _frames(play, 2)
    assert st.clock.paused
    half = st.bands[clan.id]
    before = objectifs.band_food(st, half)["rows"]
    tip = situations.plan_of(st, st.bands[new])[0]
    assert tip["kind"] == "lieu", tip
    assert bands.set_goto(st, new, tip["marks"][0]["hex"])
    # Le plan se refait en morceaux entre les images (Play._plan_frame :
    # 2026-12-09, tour 6, aucune image figee par le plan) : quelques images.
    for _ in range(300):
        _frames(play, 1)
        if not situations.plan_due(st, st.viewer):
            break
    _frames(play, 1)
    shown = objectifs.band_food(st, half)["rows"]
    alert = next((a for a in objectifs.alertes(st) if a["key"] == f"faim:{half.id}"), None)
    for memo in SCREEN_MEMOS:
        st.__dict__.pop(memo, None)
    fresh = objectifs.band_food(st, half)["rows"]
    assert shown == fresh and shown != before, (before, shown, fresh)
    assert alert is None or alert["rows"] == fresh, alert


def test_an_order_in_pause_redoes_the_forecasts_between_frames(monkeypatch):
    """2026-12-10, apres le tour 6 : un ordre en pause change la marche d'une
    bande, donc la prevision de toutes les bandes du peuple (bands.roads_of) ;
    l'image de l'ordre les refaisait toutes (sur sa partie de l'an 6 : 16 ms,
    une image de 39 ms). Le dessin en refait une au plus
    (bands.SCREEN_FORECASTS) ; les autres, Play._plan_frame les refait entre
    les images ; en une demi-seconde (30 images), l'ecran dit tout a neuf."""
    from src.kora import situations
    st, play, band, clan = _starving_next_to_the_chief()
    me = st.viewer
    mine = [b for b in st.bands.values() if b.tribe_id == me and b.population > 0 and not b.village]
    for _ in range(300):
        _frames(play, 1)
        if not situations.plan_due(st, me) and not play._forecast_wanted and play._forecast_job is None:
            break
    shown = st.__dict__["_forecast_shown"]
    assert len(mine) >= 2 and all(b.id in shown for b in mine)
    at_plan = []
    real_plan_frame = play._plan_frame

    def plan_frame():
        at_plan.append(bands.forecast_rev(st))
        real_plan_frame()

    monkeypatch.setattr(play, "_plan_frame", plan_frame)
    tip = situations.plan_of(st, clan)[0]
    assert bands.set_goto(st, clan.id, tip["marks"][0]["hex"])
    # Plus de previsions a refaire que le dessin n'en refait.
    assert len(mine) > bands.SCREEN_FORECASTS
    assert all(shown[b.id][0] != bands._shown_key(st, b) for b in mine)
    drawn = []
    for frame in range(30):
        rev = bands.forecast_rev(st)
        _frames(play)
        # Ce que le dessin de cette image a refait (avant _plan_frame).
        drawn.append(at_plan[-1] - rev)
        if all(shown[b.id][0] == bands._shown_key(st, b) for b in mine) and not play._forecast_wanted:
            break
    assert max(drawn) <= bands.SCREEN_FORECASTS, drawn
    assert all(shown[b.id][0] == bands._shown_key(st, b) for b in mine), (frame, drawn)
    # Le plan d'hiver (le conseil) vient ensuite, en morceaux lui aussi.
    for _ in range(300):
        _frames(play, 1)
        if not situations.plan_due(st, me):
            break
    _frames(play, 1)
    rows = {b.id: objectifs.band_food(st, b)["rows"] for b in mine}
    alerts = {a["key"]: a.get("rows") for a in objectifs.alertes(st)}
    for memo in ("_objectifs", "_forecast_shown", "_winter_plan"):
        st.__dict__.pop(memo, None)
    assert rows == {b.id: objectifs.band_food(st, b)["rows"] for b in mine}
    assert alerts == {a["key"]: a.get("rows") for a in objectifs.alertes(st)}


def test_an_old_plan_is_not_said_past_half_a_second(monkeypatch):
    """2026-12-10, apres le tour 6 : "en pause, un conseil faux ne reste
    jamais plus d'une demi-seconde". L'ordre donne, l'ecran garde l'ancien
    plan le temps du nouveau ; si le nouveau tarde (un dessin lourd), passe
    partie.PLAN_STALE_S, l'ancien se tait (situations.hide_old_plan) : ni
    conseil dans l'alerte et la fiche, ni repere ; le nouveau fait, il se dit."""
    from src.kora import partie, situations
    st, play, band, clan = _starving_next_to_the_chief()
    me = st.viewer
    for _ in range(300):
        _frames(play, 1)
        if not situations.plan_due(st, me):
            break
    st.__dict__["_plan_later"] = True
    try:
        assert situations.winter_plan(st, me).get(clan.id)
    finally:
        st.__dict__.pop("_plan_later", None)
    advice = objectifs.band_food(st, clan)["rows"][-1]
    assert advice[0].startswith("Conseil"), advice
    # Le nouveau plan tarde (un plan qui ne finit pas).
    real_steps = situations.plan_steps

    def slow(state, tid, steady=False):
        while True:
            yield

    monkeypatch.setattr(situations, "plan_steps", slow)
    # Le temps de l'ecran, a la main (les images d'un test sont lentes).
    monkeypatch.setattr(partie, "PLAN_STALE_S", 1000.0)
    tip = situations.plan_of(st, clan)[0]
    assert bands.set_goto(st, clan.id, tip["marks"][0]["hex"])
    _frames(play, 2)
    # Pas encore le delai : l'ancien plan se montre encore.
    assert not (st.__dict__.get("_plan_hidden") or ())
    play._plan_stale_t -= 1000.0
    _frames(play, 2)
    assert me in st.__dict__["_plan_hidden"]
    st.__dict__["_plan_later"] = True
    try:
        assert situations.winter_plan(st, me) == {}
    finally:
        st.__dict__.pop("_plan_later", None)
    rows = objectifs.band_food(st, clan)["rows"]
    assert not any(r[0].startswith("Conseil") for r in rows), rows
    for a in objectifs.alertes(st):
        assert not any(r[0].startswith("Conseil") for r in (a.get("rows") or [])), a
    # Le nouveau plan se fait : il se dit, et c'est le bon.
    monkeypatch.setattr(situations, "plan_steps", real_steps)
    play._plan_job = None
    for _ in range(300):
        _frames(play, 1)
        if not situations.plan_due(st, me):
            break
    assert not situations.plan_due(st, me)
    _frames(play, 1)
    assert not st.__dict__["_plan_hidden"]
    shown = objectifs.band_food(st, clan)["rows"]
    for memo in ("_objectifs", "_forecast_shown", "_winter_plan"):
        st.__dict__.pop(memo, None)
    assert shown == objectifs.band_food(st, clan)["rows"], shown


def test_the_forecast_counts_the_deaths_and_they_come_true(monkeypatch):
    """2026-12-09, tour 6 : "combien de morts" se dit en nombre (la
    pastille "-10 cet hiver") ; ce nombre est celui de la vraie prevision
    (bands.provisions "dead" : la faim de sim, population.famine_loss, et
    les morts ne mangent plus), et le jeu le confirme."""
    st, play, band = _autumn()
    _no_events(monkeypatch, st)
    prov = bands.provisions(st, band)
    assert prov["dead"] >= 3 and prov["dead_walk"] == 0, prov
    played = _played(st, band.id, "rester", weeks=prov["out"] + 20)["morts"]
    assert abs(played - prov["dead"]) <= max(3, 0.35 * prov["dead"]), (played, prov["dead"])


def _famine_of(st, band_id, weeks) -> list[int]:
    """Les morts de faim de la bande `band_id`, semaine par semaine, sur une
    copie ou personne ne bouge (le joueur ne fait rien)."""
    import copy as _copy
    from src.kora import population
    from src.kora.gamestate import SCREEN_MEMOS
    o = _copy.deepcopy(st)
    for memo in SCREEN_MEMOS:
        o.__dict__.pop(memo, None)
    week = [0]
    dead = [0] * weeks
    record = population.record_famine

    def count(b, tick, n, gone=0):
        if b.id == band_id:
            dead[week[0]] += n + gone
        record(b, tick, n, gone)

    population.record_famine = count
    try:
        o.clock.paused = False
        for k in range(weeks):
            week[0] = k
            _stay(o)
            sim.tick(o)
    finally:
        population.record_famine = record
    return dead


def test_the_lean_spring_in_progress_counts_only_its_own_deaths(monkeypatch):
    """LA SAISON MAIGRE EN COURS (2026-12-12, tour 8 bis ; l'agent du temps,
    sa_partie, la bande d'Ilta, 49 bouches : « −3 au printemps » de la
    semaine 160 a la semaine 209, juste ; la derniere semaine de l'hiver,
    « vide dans 1 sem., −386 vivres, 35 morts », puis 31 et 28 ; 3 sont
    morts, 1 par semaine). La semaine qui vient deja au printemps, la
    prevision ne voyait plus d'hiver : elle ne s'arretait plus quand la
    collecte nourrissait de nouveau, elle courait un an et ajoutait les morts
    de l'hiver SUIVANT, dits « cette semaine ». Ici la meme chose en petit :
    la vallee des testeurs, la derniere semaine de l'hiver, 20 vivres, un
    printemps qui ne nourrit pas encore. La prevision dit les morts de CE
    printemps maigre, celles que le jeu fait ; l'hiver suivant se dit quand
    ce manque est passe."""
    st, play, band = _autumn()
    _no_events(monkeypatch, st)
    for _ in range(40):
        if st.world.hex_season(band.position) is Season.HIVER and bands.forecast(st, band)["winter_in"] != 0:
            break
        # Elle passe cet hiver-ci sans mort (comme Ilta) : le cas est le
        # printemps qui suit.
        band.stock = max(band.stock, 3.0 * band.population)
        _stay(st)
        sim.tick(st)
    assert st.world.hex_season(band.position) is Season.HIVER, "la dernière semaine de l'hiver"
    # Assez de bouches pour que l'hiver SUIVANT tue aussi (2026-12-21 : la
    # bande n'en gagne plus une sur quatre d'ici la).
    _grown(band, 56)
    band.stock = 10.0
    prov = bands.forecast(st, band)
    assert prov["out"] is not None and prov["out"] <= 2 and prov["lean_end"] is not None, prov
    assert prov["winter_in"] is None, "le manque de ce printemps, pas l'hiver suivant"
    dead = _famine_of(st, band.id, 60)
    lean = sum(dead[: prov["lean_end"] + 1])
    assert lean >= 1 and abs(prov["dead"] - lean) <= 1, (prov["dead"], dead)
    # L'hiver suivant tue aussi (le joueur ne fait rien) : ses morts ne sont
    # pas celles de ce printemps (avant : 3 + 42, dits « cette semaine »).
    assert sum(dead) >= prov["dead"] + 10, (prov["dead"], dead)
    # L'ecran dit ce printemps maigre.
    for memo in ("_objectifs", "_forecast_shown", "_screen_view"):
        st.__dict__.pop(memo, None)
    view = objectifs.band_food(st, band)
    assert view["prov"]["dead"] == prov["dead"], view["prov"]
    assert view["rows"][0][0].endswith("au printemps maigre"), view["rows"]
    from src.kora import situations
    # Le moment des morts : le printemps maigre, pas « cette semaine » (une
    # par semaine, tant que la collecte ne nourrit pas).
    assert situations.dead_moment(prov) == "au printemps", prov
    assert situations.loss_words(prov) == f"−{prov['dead']} au printemps", prov
    # Le manque passe, la prevision regarde l'hiver suivant, et le dit.
    o = _copy_week(st, prov["lean_end"] + 1)
    after = bands.forecast(o, o.bands[band.id])
    assert after["winter_in"] is not None and after["dead"] >= 10, after


def _copy_week(st, weeks):
    """Une copie de la partie, `weeks` semaines plus tard, personne ne bouge."""
    import copy as _copy
    from src.kora.gamestate import SCREEN_MEMOS
    o = _copy.deepcopy(st)
    for memo in SCREEN_MEMOS:
        o.__dict__.pop(memo, None)
    o.clock.paused = False
    for _ in range(weeks):
        _stay(o)
        sim.tick(o)
    return o


def _zero_in_winter(monkeypatch):
    """La steppe des deux terres (_two_lands), en plein hiver, la reserve
    VIDE : le cas du testeur (une marche a 0 vivre, en plein hiver)."""
    st, play, band = _two_lands()
    _no_events(monkeypatch, st)
    for _ in range(30):
        if st.world.hex_season(band.position) is Season.HIVER:
            break
        _stay(st)
        band.stock = bands.stock_max(band, st)
        sim.tick(st)
    band.stock = 0.0
    for memo in ("_objectifs", "_forecast_shown", "_winter_plan"):
        st.__dict__.pop(memo, None)
    return st, play, band


def test_the_march_cost_shows_before_leaving_and_on_the_way(monkeypatch):
    """2026-12-09, tour 6, le testeur : une bande partie sans vivres en plein
    hiver (8 semaines de marche) a perdu 4 personnes en route ; rien ne le
    disait, ni avant le depart, ni en chemin. Avant : au survol du lieu, la
    bande choisie (objectifs.march_chips) ; en chemin : la fiche (ses
    pastilles) ; le meme nombre, celui de la prevision (bands.forecast
    "dead_walk"). Joue : les morts en route sont ceux annonces."""
    from src.kora.world import offset_to_axial
    st, play, band = _zero_in_winter(monkeypatch)
    goal = offset_to_axial(25, 12)
    before = objectifs.march_chips(st, band, goal)
    cost = next((label for icon, label, tone in before if icon == "danger" and label.endswith("en route")), None)
    assert cost is not None and before[0][0] == "pas", before
    dead_walk = int(cost.removeprefix("−").split()[0])
    assert dead_walk >= 1
    # Ici, elle en perdrait plus : la pastille le compare.
    # Jamais "ici" (2026-12-10, tour 7 : "ici : -7" dans la bulle d'un autre
    # lieu) : ce que couterait de rester, l'icone des gens.
    assert any(i == "gens" and label.startswith(("si elle reste : −", "s'il reste : −")) for i, label, _t in before), before
    assert not any("ici" in label for _i, label, _t in before), before
    assert bands.set_goto(st, band.id, goal)
    for memo in ("_objectifs", "_forecast_shown", "_winter_plan"):
        st.__dict__.pop(memo, None)
    prov = bands.provisions(st, band)
    assert prov["dead_walk"] == dead_walk, (prov["dead_walk"], dead_walk)
    chips = render.band_chips(st, band, band_summary(st, band.id))
    assert ("danger", f"−{dead_walk} en route", "perte") in chips, chips
    # Joue : la marche, puis on compte.
    walk = prov["walk"]
    from src.kora import population
    dead = [0]
    record = population.record_famine

    def count(b, tick, n, gone=0):
        if b.id == band.id:
            dead[0] += n + gone
        record(b, tick, n, gone)

    monkeypatch.setattr(population, "record_famine", count)
    st.clock.paused = False
    for _ in range(walk):
        sim.tick(st)
    assert abs(dead[0] - dead_walk) <= max(2, 0.4 * dead_walk), (dead[0], dead_walk)


def test_the_sun_option_says_the_march_cost_like_the_card(monkeypatch):
    """2026-12-09, tour 6 : "Partir vers le soleil" (l'hiver terrible) disait
    la marche et l'hiver de la-bas, pas ce que la marche couterait ; a 0
    vivre en plein hiver, des morts en route. L'option le dit (sa pastille
    rouge, et la phrase de son detail) avec la MEME prevision que la fiche
    (bands.forecast de la bande sur ce chemin : "dead_walk")."""
    from src.kora import events, population
    from src.kora.events import EVENTS, Instance
    from src.kora.world import offset_to_axial
    # Une plaine, loin de l'equateur (l'hiver y dure plus qu'au sud), en plein
    # hiver, 26 bouches, la reserve vide (30 avant le 2026-12-21 : ses voisins
    # grandissent moins, ils lui prennent moins ; a 30, rester vaut mieux).
    st, play = _play(make_filled_world(40, 24, Terrain.PLAINE, wrap_x=True))
    _no_events(monkeypatch, st)
    band = st.bands[partie_carte.first_player_band(st)]
    band.position = offset_to_axial(15, 5)
    band.fu = band.fv = -1
    for _ in range(80):
        if st.world.hex_season(band.position) is Season.HIVER:
            break
        _stay(st)
        band.stock = bands.stock_max(band, st)
        sim.tick(st)
    if band.population > 26:
        population.kill(band, band.population - 26, population.FAMINE_WEIGHTS)
    band.stock = 0.0
    for memo in ("_objectifs", "_forecast_shown", "_winter_plan"):
        st.__dict__.pop(memo, None)
    target = events.warm_target(st, band)
    assert target is not None and target["dead_walk"] >= 1, target
    # La fiche, l'ordre donne vers ce lieu, dit le meme nombre.
    twin = copy.deepcopy(st)
    assert bands.set_goto(twin, band.id, target["hex"])
    assert bands.forecast(twin, twin.bands[band.id])["dead_walk"] == target["dead_walk"]
    inst = Instance(uid=1, event_id="hiver_rude", tribe_id=st.viewer, band_id=band.id)
    opt = next(o for o in EVENTS["hiver_rude"].options if o.label == "Partir vers le soleil")
    chips = events.summary_chips(st, inst, opt)
    assert (f"−{francais.nombre(target['dead_walk'], 'perdu')} en route", "perte") in chips, chips
    detail = events._said(st, inst, opt.effects[0])
    assert f"environ {francais.nombre(target['dead_walk'], 'perdu')} en route" in detail, detail


def test_leaving_a_camp_lifts_it_and_says_what_becomes_of_its_food():
    """2026-12-09, tour 6, le testeur : "rien ne previent qu'en quittant son
    campement on le perd". Ce que fait le jeu (sites._strike_camp) : plus
    aucune bande du peuple a cote, le campement se leve ; sa reserve reste
    en cache s'il y a la place (le savoir des caches), sinon elle est
    PERDUE. L'ordre le dit avant (le survol du lieu), la fiche une fois
    l'ordre donne (sa pastille, sa bulle : et Reprendre les emporte) ; joue,
    c'est ce qui arrive."""
    from src.kora import tech
    for caches in (False, True):
        st, play, band = _autumn()
        tribe = st.tribes[st.viewer]
        tribe.knowledge.add("huttes")
        if caches:
            tribe.knowledge.add("fumage")
        tech.invalidate()
        camp = sites.make_camp(st, band.id)
        assert camp is not None
        camp.store = 200.0
        assert sites.lift_on_leave(st, band) == {"store": 200, "cache": caches}
        goal = st.world.canonicalize(Hex(band.position.q + 5, band.position.r))
        want = ("cache", "campement levé : 200 en cache", "alerte") if caches else ("camp", "campement levé : −200 vivres", "perte")
        assert want in objectifs.march_chips(st, band, goal), objectifs.march_chips(st, band, goal)
        assert bands.set_goto(st, band.id, goal)
        for memo in ("_objectifs", "_forecast_shown", "_winter_plan"):
            st.__dict__.pop(memo, None)
        view = objectifs.band_food(st, band)
        assert want in view["chips"], view["chips"]
        rows = " ".join(t for t, _tone in view["rows"])
        assert want[1] in rows, rows
        # Joue : elle part, le campement se leve.
        st.clock.paused = False
        for _ in range(4):
            sim.tick(st)
        left = st.sites.get(camp.id)
        if caches:
            assert left is not None and left.kind == "cache" and left.store > 150, left
        else:
            assert left is None


def test_a_merged_band_that_can_eat_is_not_starving():
    """Le testeur : "Reunir" sur le clan affame ; la bande reunie, 47
    personnes et 198 vivres, "meurt de faim" (la fiche, l'alerte, la bulle,
    le jeton) jusqu'a la semaine suivante ; la nouvelle disait "Ilta
    rejoint les anciens du clan" quand c'etait Diar. Et pas de pause
    "famine" pour une faim qui n'est pas la sienne."""
    from src.kora import orders
    from src.kora.gamestate import log_of
    st, play, band, clan = _starving_next_to_the_chief()
    lead = clan.leader.name
    seq = log_of(st, st.viewer).seq
    play.famine_seen = play._famine_ticks()
    hint = orders.hints(st, clan.id)["merge"]
    keep_id, _msg = orders.perform(st, clan.id, "merge")
    keep = st.bands[keep_id]
    news = [e.text for e in log_of(st, st.viewer).entries if e.seq > seq]
    joins = f"le clan {objectifs.francais.de(lead)} rejoint la bande d'Ilta"
    want = f"{joins[:1].upper()}{joins[1:]} : {keep.population} personnes ; {lead} devient l'un de ses anciens."
    assert news == [want], news
    # Le survol du bouton l'avait dit avec les memes mots.
    assert hint.startswith(f"{joins[:1].upper()}{joins[1:]} tout de suite ({keep.population} personnes") and hint.endswith(f"; {lead} devient l'un de ses anciens."), hint
    assert keep.leader.name == "Ilta" and keep.stock >= 299
    assert sim.band_hunger(st, keep) != "famine"
    st.__dict__.pop("_objectifs", None)
    shown = _shown(st, keep)
    assert shown["jauge"] != "la faim tue" and "meurt de faim" not in shown["alerte"] and "se remet" not in shown["alerte"], shown
    assert "La faim tue" not in shown["fiche"], shown
    # La semaine suivante : personne n'est mort de faim, le temps ne s'arrete pas.
    st.clock.paused = False
    sim.tick(st)
    play._week_done()
    assert play.pause_why is None or play.pause_why[0] != "famine", play.pause_why


def test_the_risk_is_an_alert_that_counts_down_or_leaves():
    """Le testeur : "Risque : la disette... dans environ 34 semaines", ecrite
    a la semaine 17, encore a l'ecran a la semaine 32 quand la fiche disait
    19. Un risque n'est plus une nouvelle (2026-12-20, une chose, un endroit) :
    l'alerte de la bande dit le delai du jour, ou s'en va ; le Journal garde
    la ligne datee."""
    from src.kora import situations
    from src.kora.gamestate import note
    from src.kora.log import LogKind
    st, play, band = _autumn()
    assert situations.disette_shown(st, st.viewer)
    note(st, LogKind.SURVIE, f"{situations.DISETTE_HEAD}le texte d'il y a quinze semaines.", to=st.viewer, detail="Le détail d'alors.")
    _frames(play, 1)
    assert not any(t["text"].startswith(situations.DISETTE_HEAD) for t in play.toasts), "pas de nouvelle"
    told = [a for a in objectifs.alertes(st) if a["key"] == f"faim:{band.id}"]
    assert told and situations.loss_words(bands.provisions(st, band)) in told[0]["text"], told
    # Plus de risque (la reserve pleine sur une terre riche) : elle s'en va.
    band.stock = bands.stock_max(band, st)
    _shown_with(st, band, out=None, short=0, low=band.population * 3, low_at=10)
    assert situations.disette_shown(st, st.viewer) == ""
    assert not [a for a in objectifs.alertes(st) if a["key"] == f"faim:{band.id}"]


def test_two_halves_split_in_place_gather_the_same_places():
    """Le testeur : scindee sur place, une moitie passait l'hiver (42 vivres
    pour 25 bouches), l'autre non (27 pour 24), et la bande entiere non plus.
    La nouvelle moitie naissait au centre de la case, l'autre restait a son
    point : deux cercles de cueillette (23 lieux et 19). Au meme point, elles
    cueillent les memes lieux, chacune sa part : ce que disent les deux
    moitiees s'additionne en ce que disait la bande entiere."""
    from src.kora import points
    st, play, band = _autumn()
    st.clock.paused = True
    # La bande a un point qui n'est pas le centre de sa case, et dont le cercle
    # n'est pas celui du centre (sinon le defaut ne se verrait pas).
    cu, cv = points.center(band.position)
    centre = set(bands.forage_hexes(st, band)) if band.fu < 0 else None
    found = None
    for du in range(-30, 31, 2):
        for dv in range(-16, 17, 2):
            if points.cell_of(st.world, cu + du, cv + dv) != band.position:
                continue
            band.fu, band.fv = cu + du, cv + dv
            if centre is None or set(bands.forage_hexes(st, band)) != centre:
                found = (band.fu, band.fv)
                break
        if found:
            break
    assert found, "aucun point de la case ne donne un autre cercle que son centre"
    band.fu, band.fv = found
    st.__dict__.pop("_objectifs", None)
    whole = objectifs.band_food(st, band)["prov"]
    other = st.bands[bands.split_band(st, band.id)]
    st.__dict__.pop("_objectifs", None)
    assert (other.fu, other.fv) == (band.fu, band.fv)
    assert set(bands.forage_hexes(st, other)) == set(bands.forage_hexes(st, band))
    views = [objectifs.band_food(st, b) for b in (band, other)]
    for view in views:
        # La bulle de la collecte (dessinee au survol) : tous ses lieux partages.
        assert "tous aussi cueillis" in view["collect_tip"], view["collect_tip"]
    # Les deux moitiees ensemble : la collecte du jour de la bande entiere (a
    # un vivre pres, les arrondis ; le trait du chef ne va qu'a sa moitie).
    now = sum(v["prov"]["now"] for v in views)
    assert abs(now - whole["now"]) <= max(2.0, 0.1 * whole["now"]), (now, whole["now"])


def _texts(plan: dict) -> dict:
    return {bid: [t["text"] for t in tips] for bid, tips in plan.items()}


def test_the_winter_plan_never_freezes_a_frame(monkeypatch):
    """AUCUNE IMAGE FIGEE PAR LE PLAN (2026-12-09, tour 6 : fait d'un coup, le
    plan d'hiver coutait 125 a 180 ms, en pause apres un ordre et chaque mois
    quand le temps tourne). Il se fait en morceaux (situations.plan_steps :
    une prevision, un chemin, un paquet de lieux par morceau), le meme plan
    que d'un coup. A l'ecran (Play), un ordre en pause : aucune image ne le
    fait d'un coup ; l'ecran garde l'ancien et le demande, il se fait entre
    les images (Play._plan_frame) ; pret, l'alerte et la fiche le disent."""
    from src.kora import partie, situations
    st, play, band, clan = _starving_next_to_the_chief()
    me = st.viewer
    # Les images d'un test sont lentes : l'ancien plan ne se tait pas ici
    # (test_an_old_plan_is_not_said_past_half_a_second).
    monkeypatch.setattr(partie, "PLAN_STALE_S", 1000.0)
    # Le meme plan, d'un coup ou en morceaux ; des morceaux nombreux.
    whole = situations._winter_plan(st, me)
    steps, pieces = situations.plan_steps(st, me), 0
    while True:
        try:
            next(steps)
            pieces += 1
        except StopIteration as stop:
            made = stop.value
            break
    assert _texts(made) == _texts(whole) and pieces >= 10, (pieces, _texts(made), _texts(whole))
    assert not situations.plan_due(st, me)
    # A l'ecran : jamais d'un coup.
    real_drain = situations.drain

    def drain(steps):
        assert not (st.__dict__.get("_plan_later") and steps.gi_code.co_name == "plan_steps"), "le plan d'un coup dans une image"
        return real_drain(steps)

    monkeypatch.setattr(situations, "drain", drain)
    _frames(play, 2)
    old = _texts(situations.winter_plan(st, me))
    rev = situations.plan_rev(st)
    tip = situations.plan_of(st, clan)[0]
    # Un ordre en pause : le clan part vers le repere du conseil.
    assert bands.set_goto(st, clan.id, tip["marks"][0]["hex"])
    assert situations.plan_due(st, me)
    frames = 0
    while situations.plan_rev(st) == rev and frames < 300:
        st.__dict__["_plan_later"] = True
        try:
            # En attendant, l'ecran garde l'ancien plan.
            assert _texts(situations.winter_plan(st, me)) == old
        finally:
            st.__dict__.pop("_plan_later", None)
        _frames(play)
        frames += 1
    assert situations.plan_rev(st) > rev and not situations.plan_due(st, me), frames
    shown = objectifs.band_food(st, clan)["rows"]
    for memo in ("_objectifs", "_forecast_shown", "_winter_plan"):
        st.__dict__.pop(memo, None)
    monkeypatch.setattr(situations, "drain", real_drain)
    assert shown == objectifs.band_food(st, clan)["rows"], shown


def test_the_famine_news_makes_its_plan_only_when_it_speaks():
    """LE PLAN D'HIVER HORS DE LA SEMAINE DU MONDE (2026-12-10, tour 6 quater :
    fait chaque mois dans la semaine du monde, il coutait le quart de la
    semaine, et la vitesse 5 reculait sous celle de la 0.34). Le mois ne le
    fait plus (monthly_steps), ni le risque de chaque semaine quand il ne
    va rien dire au journal ; seule la nouvelle qui le dit (une fois par
    risk_every, a la fin de la semaine : week_end_steps) le fait, en
    morceaux, et dit son premier conseil : la meme nouvelle que _risks
    d'un coup (le plan fait par lui)."""
    from src.kora import situations
    st, play, band, clan = _starving_next_to_the_chief()
    me = st.viewer
    key = f"risque:disette:{me}"
    st.__dict__.pop("_winter_plan", None)
    st.__dict__["_plan_later"] = True
    try:
        for _ in situations.monthly_steps(st):
            pass
        assert me not in (st.__dict__.get("_winter_plan") or {}), "le mois ne fait plus le plan"
        st.situation_last[key] = st.tick_count
        for _ in situations.week_end_steps(st):
            pass
        assert me not in (st.__dict__.get("_winter_plan") or {}), "pas de nouvelle due : pas de plan"
        assert dict(situations.risks_of(st, me)).get("disette"), "le bandeau garde le risque, sans le plan"
        st.situation_last.pop(key)
        before = len(st.log.entries)
        pieces = sum(1 for _ in situations.week_end_steps(st))
    finally:
        st.__dict__.pop("_plan_later", None)
    assert me in st.__dict__.get("_winter_plan", {}) and pieces >= 10, pieces
    said = [e for e in st.log.entries[before:] if e.text.startswith(situations.DISETTE_HEAD)]
    assert len(said) == 1 and "Conseil : " in said[0].detail and "Conseil" not in said[0].text, said
    assert st.situation_last.get(key) == st.tick_count
    # La meme nouvelle d'un coup, sans ecran ni plan garde : _risks fait le plan.
    with_screen = dict(situations.risks_of(st, me))["disette"]
    st.__dict__.pop("_winter_plan", None)
    st.situation_last.pop(key)
    situations._risks(st)
    assert dict(situations.risks_of(st, me))["disette"] == with_screen, with_screen


def test_a_hunger_that_comes_back_is_said_again(monkeypatch):
    """UNE FAIM QUI REVIENT SE DIT DE NOUVEAU (2026-12-12, tour 8 ter, le
    testeur B : a l'an 5, la faim du clan d'Ilta revenait apres une semaine
    ou une marche la sauvait ; le temps s'arretait, mais ni « Disette » ni
    la ligne du journal : dits une fois par an et par peuple). Dite une
    fois tant qu'elle dure ; partie une semaine, elle se redit en revenant."""
    from src.kora import situations
    st, play, band, clan = _starving_next_to_the_chief()
    me = st.viewer
    spec = situations.SPECS["disette"]

    def said():
        return sum(1 for e in st.log.entries if e.text.startswith(situations.DISETTE_HEAD))

    situations._risks(st, situations.WEEKLY_RISKS)
    first = said()
    assert first >= 1 and dict(situations.risks_of(st, me)).get("disette")
    situations._risks(st, situations.WEEKLY_RISKS)
    assert said() == first, "tant qu'elle dure : dite une fois"
    real = spec.risk
    monkeypatch.setattr(spec, "risk", lambda state, tid: "")
    situations._risks(st, situations.WEEKLY_RISKS)
    assert "disette" not in dict(situations.risks_of(st, me)), "une semaine sans faim"
    monkeypatch.setattr(spec, "risk", real)
    situations._risks(st, situations.WEEKLY_RISKS)
    assert said() == first + 1, "revenue : dite de nouveau"
    situations._risks(st, situations.WEEKLY_RISKS)
    assert said() == first + 1


def test_the_week_end_forecast_is_the_one_the_screen_shows():
    """LA PREVISION DU RISQUE EST CELLE DE LA FICHE, FAITE UNE FOIS (2026-12-10,
    tour 6 quater : le risque de disette la faisait au milieu de la semaine,
    puis l'ecran la refaisait a la fin ; deux previsions par bande et par
    semaine). A la fin de la semaine (sim.tick_steps, systems.WEEK_END), le
    risque fait la prevision de chaque bande du joueur et la donne a
    l'ecran (bands.share_forecast) : provisions la prend sans la refaire, la
    meme qu'une prevision calculee ; un ordre (la partie change) la fait
    refaire."""
    st, play, band, clan = _starving_next_to_the_chief()
    me = st.viewer
    st.clock.paused = False
    sim.tick(st)
    st.__dict__.pop("_forecast_shown", None)
    mine = [b for b in st.bands.values() if b.tribe_id == me and b.population > 0 and not b.village and b.kind != "armee"]
    assert len(mine) >= 2
    real = bands._provisions_steps

    def never(*_a, **_k):
        raise AssertionError("la prevision de la fin de la semaine est refaite")
        yield

    bands._provisions_steps = never
    try:
        shown = {b.id: bands.provisions(st, b) for b in mine}
    finally:
        bands._provisions_steps = real
    for b in mine:
        assert shown[b.id] == bands.forecast(st, b), b.id
    # Un ordre en pause : la partie change, la prevision se refait.
    st.clock.paused = True
    _stay(st)
    clan.path = [Hex(clan.position.q + 1, clan.position.r)]
    made = []

    def counted(*a, **k):
        made.append(a[1].id)
        return (yield from real(*a, **k))

    bands._provisions_steps = counted
    try:
        bands.provisions(st, clan)
    finally:
        bands._provisions_steps = real
    assert clan.id in made


def test_the_plan_memories_keep_the_same_plan():
    """LES MEMOIRES DU PLAN D'UN PLAN A L'AUTRE (2026-12-10, tour 6 quater :
    les chemins, ce que chaque lieu donne l'hiver, gardes sur le monde) : le
    plan fait avec elles est celui fait sans, au chiffre pres, et un plan
    refait n'en recherche aucun."""
    from src.kora import situations
    st, play, band, clan = _starving_next_to_the_chief()
    me = st.viewer
    for memo in ("_plan_paths", "_winter_prods"):
        st.world.__dict__.pop(memo, None)
    searched = []
    real = situations.astar_steps

    def counted(*a, **k):
        searched.append(a[2])
        return (yield from real(*a, **k))

    situations.astar_steps = counted
    try:
        first = situations._winter_plan(st, me)
        assert first and searched, "le plan du clan affame cherche des chemins (sinon le test ne prouve rien)"
        searched.clear()
        again = situations._winter_plan(st, me)
    finally:
        situations.astar_steps = real
    assert again == first and not searched, searched
    for memo in ("_plan_paths", "_winter_prods"):
        st.world.__dict__.pop(memo, None)
    assert situations._winter_plan(st, me) == first


def test_the_famine_risk_and_its_forecasts_run_in_pieces():
    """LA PREVISION ET LE RISQUE DE DISETTE EN MORCEAUX (2026-12-09, tour 6 :
    le risque faisait une prevision par bande du joueur d'un bloc, 14 a 20 ms
    dans la semaine du monde). bands.forecast_steps : la meme prevision qu'en
    une fois, en plusieurs morceaux. situations._risks_steps (chaque semaine,
    chaque mois) : le meme risque que _risks, et "_risk_pending" n'est jamais
    pose entre deux morceaux (l'ecran qui dessine entre deux ne le voit pas :
    avec lui, l'alerte perdrait son conseil le temps d'une image)."""
    from src.kora import situations
    st, play, band, clan = _starving_next_to_the_chief()
    me = st.viewer
    for pending in (False, True):
        steps, pieces = bands.forecast_steps(st, clan, pending), 0
        while True:
            try:
                next(steps)
                pieces += 1
            except StopIteration as stop:
                made = stop.value
                break
        assert made == bands.forecast(st, clan, pending) and pieces >= 1, pieces
    for only, pending in ((None, False), (situations.WEEKLY_RISKS, True)):
        if pending:
            st.__dict__["_risk_pending"] = True
        try:
            situations._risks(st, only)
        finally:
            st.__dict__.pop("_risk_pending", None)
        at_once = situations.risks_of(st, me)
        st.situation_risks = {}
        pieces = 0
        for _ in situations._risks_steps(st, only, pending):
            assert "_risk_pending" not in st.__dict__ and "_risk_seen" not in st.__dict__
            pieces += 1
        assert situations.risks_of(st, me) == at_once and dict(at_once).get("disette"), (at_once, situations.risks_of(st, me))
        assert pieces >= 4 and "_risk_seen" not in st.__dict__ and "_risk_pending" not in st.__dict__, pieces


def test_the_food_bubble_reads_at_a_glance():
    """LA BULLE DES VIVRES, D'UN COUP D'OEIL (2026-12-09, tour 6 : l'alerte
    ouvrait sept lignes serrees, dont "Reserve 200 / 686 (14 semaines) ·
    hiver ici 12 semaines, 10 vivres / sem. pour 49."). Quatre lignes au
    plus, chacune tient sur une ligne : ce qui vient, les nombres en
    pastilles (la reserve, l'hiver, le manque, avec leur sens), la cause, le
    conseil en une ligne (son repere dit le reste). La meme dans l'alerte et
    dans la fiche ; dessinee, la bulle de l'alerte n'a pas plus de lignes."""
    from src.kora import situations
    st, play, band, clan = _starving_next_to_the_chief()
    # Le plan d'hiver se fait entre les images (Play._plan_frame) : pret.
    for _ in range(300):
        if not situations.plan_due(st, st.viewer):
            break
        _frames(play)
    view = objectifs.band_food(st, clan)
    rows = view["rows"]
    assert 2 <= len(rows) <= objectifs.FOOD_ROWS, rows
    chips = next(text for text, tone in rows if tone == "pastilles").chips
    labels = [c[1] for c in chips]
    assert any(re.fullmatch(r"réserve \d+/\d+", label) for label in labels), labels
    assert any(label.startswith("hiver") for label in labels), labels
    assert any(c[1].startswith("−") and c[2] == "perte" for c in chips), chips
    width = render_objectifs.FOOD_TIP_W - 26
    assert sum(theme.data_chip_w(c[1], c[2], c[0], arrow=c[3] if len(c) > 3 else None) + 6 for c in chips) - 6 <= width, labels
    for text, tone in rows:
        if tone != "pastilles":
            assert len(theme.wrap(theme.font("mini"), text, width)) == 1, text
    tip = situations.plan_of(st, clan)[0]
    assert rows[-1] == (f"Conseil : {tip['line']}", "conseil"), rows
    alert = next(a for a in objectifs.alertes(st) if a["key"] == f"faim:{clan.id}")
    assert alert["rows"] == rows
    # Dessinee : la souris sur l'alerte, la bulle a son titre et ces lignes.
    r = play.renderer
    rect = next(rc for rc, action in r.alert_hits if action == f"tribe_see:{clan.id}")
    pygame.mouse.set_pos(_center(rect))
    play._on_event(pygame.event.Event(pygame.MOUSEMOTION, pos=_center(rect), rel=(0, 0), buttons=(0, 0, 0)))
    _frames(play)
    seen = [lines for _rect, lines in theme.tips_seen() if any(line.startswith("réserve ") for line in lines)]
    # Quatre lignes en tout : le titre dit qui et ce qui vient (pas la phrase
    # de l'alerte puis la meme chose), la rangee des nombres tient sur une.
    assert seen and len(seen[-1]) <= objectifs.FOOD_ROWS, seen
    who = alert["who"]
    assert seen[-1][0].startswith(f"{who} : ") and seen[-1][0][len(who) + 3:].lower() in rows[0][0].lower(), (seen[-1], rows)
    assert seen[-1][-1] == rows[-1][0], seen[-1]
    # Sur la fiche (2026-12-20) : la jauge des vivres, ce qui vient et les
    # nombres, deux lignes ; la prevision, depliee, la bulle entiere.
    play.selected = clan.id
    play.card_open = True
    _frames(play)
    slot = r.band_hits["slot"]
    seen = []
    for at in [_center(g) for g in r.band_hits["gauges"]] + [(slot[0] + 12, slot[1] + 10)]:
        pygame.mouse.set_pos(at)
        play._on_event(pygame.event.Event(pygame.MOUSEMOTION, pos=at, rel=(0, 0), buttons=(0, 0, 0)))
        _frames(play)
        seen += [lines for _rect, lines in theme.tips_seen() if any(line.startswith("réserve ") for line in lines)]
    assert len(seen) == 2 and len(seen[0]) == 2, seen
    assert len(seen[-1]) <= objectifs.FOOD_ROWS and seen[-1][-1] == rows[-1][0], seen


def test_the_sight_scan_sees_what_the_whole_disk_sees():
    """LE REGARD SANS LE DISQUE (2026-12-10, tour 6 quater : chaque point neuf
    d'une bande dressait un disque de 900 lieux pour savoir si un rivage ou
    une steppe y etait, jusqu'a 200 ms par semaine) : learning._seen_from,
    par bouts de ligne, dit ce que dit le disque (points.around), point par
    point : au bord du monde, au pole, a la couture du monde replie ; un
    monde trop etroit regarde lieu par lieu (None)."""
    import random
    from src.kora import points
    from src.kora.tech import SEE_RADIUS
    from src.kora.world import World, is_inshore

    rnd = random.Random(11)
    kinds = [Terrain.EAU] * 5 + [Terrain.PLAINE] * 8 + [Terrain.STEPPE, Terrain.SAVANE, Terrain.FORET, Terrain.COLLINE]
    for width, height, wrap in ((120, 60, True), (90, 50, False)):
        # Des taches : de l'eau, des plaines, de rares steppes.
        grid = [[Terrain.PLAINE] * width for _ in range(height)]
        for _ in range(width * height // 300):
            c, r, k, size = rnd.randrange(width), rnd.randrange(height), rnd.choice(kinds), rnd.randrange(1, 4)
            for dr in range(-size, size + 1):
                for dc in range(-size, size + 1):
                    rr, cc = r + dr, c + dc
                    if 0 <= rr < height and (wrap or 0 <= cc < width):
                        grid[rr][cc % width] = k
        world = World(grid, wrap_x=wrap)
        span_u, span_v = 2 * width * points.FINE, height * points.FINE
        pts = [(rnd.randrange(span_u), rnd.randrange(span_v)) for _ in range(250)]
        pts += [(rnd.choice([0, 1, span_u - 1]), rnd.randrange(span_v)) for _ in range(40)]
        pts += [(rnd.randrange(span_u), rnd.choice([0, span_v - points.FINE])) for _ in range(40)]
        seen = [0, 0]
        for pt in pts:
            disk = points.cells_near(world, pt, SEE_RADIUS)[0]
            want = (any(is_inshore(world, h) for h in disk), any(world.terrain(h) in (Terrain.STEPPE, Terrain.SAVANE) for h in disk))
            got = (learning._seen_from(world, pt, SEE_RADIUS, 0), learning._seen_from(world, pt, SEE_RADIUS, 1))
            assert got == want, (width, wrap, pt, got, want)
            seen[0] += want[0]
            seen[1] += want[1]
        # Des points qui voient, d'autres non (sinon le test ne prouve rien).
        assert 0 < seen[0] < len(pts) and 0 < seen[1] < len(pts), seen
    narrow = make_filled_world(2 * SEE_RADIUS + 2, 40, Terrain.PLAINE, wrap_x=True)
    assert learning._seen_from(narrow, (10, 600), SEE_RADIUS, 0) is None


# --- tour 7 (2026-12-10) : le testeur qui ne connait pas le code -------------------------


def test_split_on_advice_shows_the_half_that_goes():
    """Le testeur, quatre fois sur quatre : apres "Scinder" sur conseil, la
    fiche montrait la moitie qui reste ; celle a envoyer etait un jeton colle
    a l'autre. La moitie choisie est celle que le conseil envoie (situations.
    _split_steps "goes"), et le plan refait apres le confirme : son premier
    conseil est d'aller a un repere."""
    from src.kora import situations
    st, play, band, clan = _starving_next_to_the_chief()
    tip = situations.plan_of(st, clan)[0]
    assert tip["kind"] == "scinder" and tip["goes"], tip
    before = set(st.bands)
    play.selected = clan.id
    play.band_action("split")
    _frames(play, 2)
    new = next(iter(set(st.bands) - before))
    assert play.selected == (clan.id, new)[tip["goes"][0]], (play.selected, clan.id, new, tip["goes"])
    for _ in range(300):
        _frames(play, 1)
        if not situations.plan_due(st, st.viewer):
            break
    _frames(play, 2)
    # LE GESTE FAIT CE QU'IL MONTRE (2026-12-12, tour 8 ter) : la moitie
    # choisie marche deja au repere du conseil (situations.split_orders) ; le
    # plan refait ne lui propose rien d'autre (avant : « réunissez-le »).
    going = st.bands[play.selected]
    assert going.path and going.path[-1] == tip["marks"][0]["hex"], (going.path[-1:], tip["marks"])
    assert not situations.plan_of(st, going), situations.plan_of(st, going)


def test_tab_goes_from_one_half_to_the_other_before_moving_on():
    """Les deux moities d'une scission, au meme point : Tab passe de l'une a
    l'autre avant d'aller a une autre bande (avant : par numero, l'autre
    moitie venait en dernier) ; chaque bande une fois par tour."""
    st, play, band, clan = _starving_next_to_the_chief()
    half = bands.split_band(st, clan.id)
    for start, other in ((half, clan.id), (clan.id, half)):
        # Dans le jeu : la touche Tab (MapInput.band_action "next").
        play.selected, play.tab_trail = start, []
        seen = []
        for _ in range(6):
            play.band_action("next")
            seen.append(play.selected)
        # Ici les trois bandes sont au meme point (aucune n'a bouge) : Tab
        # les passe toutes, l'autre moitie comprise, et tourne en rond.
        assert other in seen[:2], (start, seen)
        assert sorted(seen[:3]) == sorted([band.id, clan.id, half]) == sorted(seen[3:]), seen
    # La bande du chef partie ailleurs : de l'une des moities, Tab va a l'autre.
    band.fu, band.fv = band.fu + 40, band.fv
    for start, other in ((half, clan.id), (clan.id, half)):
        play.selected, play.tab_trail = start, []
        play.band_action("next")
        assert play.selected == other, (start, play.selected)


def test_neighbour_tokens_leave_a_gap_you_can_see():
    """Deux jetons au meme point (les moities d'une scission) : un vide entre
    leurs disques (layout.TOKEN_GAP), pas deux ronds colles."""
    from src.kora.layout import TOKEN_GAP, spread_tokens
    out = spread_tokens({1: (400.0, 300.0, 9.0), 2: (400.0, 300.0, 9.0)})
    (ax, ay, ar), (bx, by, br) = out[1], out[2]
    assert abs(by - ay) - ar - br >= TOKEN_GAP - 0.5, out


def test_the_place_bubble_follows_the_week_while_time_runs():
    """Le testeur : "Y aller 6 sem." pendant que le temps tournait, "4 sem."
    a la pause, la meme semaine. A chaque semaine montree, ce que couterait
    d'aller au lieu sous la souris se refait, en morceaux, entre deux
    semaines : un travail du moteur (objectifs.march_redo_steps, confie par
    Play._week_done) ; pendant ce temps, la bulle garde ce qu'elle montrait.
    Pas dans l'image de la semaine (2026-12-11, la fusion avec le temps :
    l'ecran tenu attendait le chemin, les bandes glissaient en retard ;
    tests/test_pause_et_saison::test_a_pause_that_comes_alone_lets_the_week_
    glide_to_its_end)."""
    from src.kora.gamestate import hold_screen
    from src.kora.world import offset_to_axial, axial_to_offset
    st, play, band = _autumn()
    c, r = axial_to_offset(band.position)
    goal = st.world.canonicalize(offset_to_axial((c + 5) % st.world.width, r))
    st.clock.paused = True
    first = objectifs.march_chips(st, band, goal)
    assert first and st.__dict__["_march_last"] == (band.id, goal, None), first
    _stay(st)
    sim.tick(st)
    hold_screen(st)
    box = st.__dict__["_march_hover"]
    stale = box[(band.id, goal)][0]
    for _piece in play.renderer.remember_week_steps(st, band.id):
        # Pendant l'image de la semaine : ce qui se montrait ; elle ne le
        # refait pas (elle tiendrait l'ecran).
        assert objectifs.march_chips(st, band, goal) == first
    assert box[(band.id, goal)][0] == stale
    st.__dict__.pop("_screen_hold", None)
    # Entre deux semaines, le travail du moteur ; la bulle garde l'ancien.
    redo = objectifs.march_redo_steps(st)
    assert redo is not None
    for _piece in redo:
        assert objectifs.march_chips(st, band, goal) == first
    assert "_march_redo" not in st.__dict__
    assert box[(band.id, goal)][0] != stale and box[(band.id, goal)][0] == objectifs._march_stamp(st, band)
    assert objectifs.march_chips(st, band, goal) == box[(band.id, goal)][1]
    # Dans le jeu : la fin de la semaine le confie au moteur (Play._week_done).
    play.selected = band.id
    jobs = []
    play.runner.job = lambda steps, done=None: jobs.append(steps)
    play._week_done()
    assert len(jobs) == 1


def test_a_dry_reserve_shows_next_weeks_collect():
    """Le testeur : le clan d'Illi, 0 vivres, "il manque 1 / sem." et "a la
    limite". A sec, la collecte qui decide de la faim est celle de la semaine
    qui vient (bands.forecast "next"), celle de la prevision : la jauge et
    sa note la disent."""
    st, play, band = _autumn()
    band.stock = 0.0
    prov = bands.provisions(st, band)
    assert "next" in prov
    need = prov["need"]
    _shown_with(st, band, stock=0, now=need - 1.0, next=need + 0.2, out=None, short=0, low=0, low_at=1)
    info = band_summary(st, band.id)
    collect = {g["label"]: g for g in render.band_gauges(st, band, info)}["Collecte"]
    assert "il manque" not in collect["note"] and collect["value"].startswith(f"{need + 0.2:.0f} /"), collect
    _shown_with(st, band, stock=0, now=need + 3.0, next=need - 2.0, out=1, short=2, low=0, low_at=1, dead=1)
    collect = {g["label"]: g for g in render.band_gauges(st, band, info)}["Collecte"]
    assert collect["note"] == "il manque 2 / sem.", collect


def test_dead_chip_and_note_say_the_same_moment():
    """Le testeur : "vide apres l'hiver" sous la jauge (rassurant) et "-3 cet
    hiver" a cote. La note et la pastille disent le meme moment
    (situations.dead_moment) ; a sec, "de nouveau"."""
    from src.kora import situations
    st, play, band = _autumn()
    prov = bands.provisions(st, band)
    spring = _shown_with(st, band, out=prov["winter_end"] + 1 if prov.get("winter_end") else 30, dead=3, short=40)
    if spring.get("winter_end") is None or spring.get("winter_in") is None:
        return
    view = objectifs.band_food(st, band)
    assert situations.dead_moment(spring) == "au printemps", spring
    assert view["note"].startswith("vide au printemps"), view["note"]
    assert ("danger", "−3 au printemps", "perte") in view["chips"], view["chips"]
    band.stock = 0.0
    _shown_with(st, band, stock=0, out=spring["out"], dead=3, short=40)
    assert objectifs.band_food(st, band)["note"].startswith("de nouveau vide au printemps"), objectifs.band_food(st, band)["note"]


def test_a_news_with_a_detail_is_one_line_and_the_detail_is_kept():
    """Le testeur : "Risque : la disette..." en cinq lignes dans les nouvelles
    et le journal. Une ligne ; le detail dans la bulle (log.LogEntry
    "detail"), garde par la sauvegarde."""
    from src.kora import persist
    from src.kora.gamestate import note
    from src.kora.log import LogKind
    st, play, band = _autumn()
    long = "Le détail : " + "une phrase longue qui dit tout, " * 8
    note(st, LogKind.SURVIE, "Le feu a pris la moitié du camp", to=st.viewer, detail=long)
    _frames(play, 2)
    drawn = [(rect, t, lines) for rect, t, lines in play.renderer.toast_rects if t.get("tip")]
    assert drawn and len(drawn[-1][2]) == 1, drawn
    from src.kora.gamestate import log_of
    mine = log_of(st, st.viewer)
    log = persist._log_from_json(persist._log_to_json(mine))
    assert log.entries[-1].detail == mine.entries[-1].detail and log.entries[-1].detail.startswith("Le détail"), log.entries[-1]


def test_the_hunger_lines_fit_one_line():
    """Une ligne au plus (le testeur, tour 7) : la ligne de la disette dans
    les nouvelles, et l'alerte de la colonne, tiennent dans leur largeur
    (render.draw_toasts : TOAST_W, moins l'icone et le "voir" ; la colonne :
    render_objectifs.ALERT_TEXT_W), pour un nom long et chaque cas."""
    from src.kora import situations
    from src.kora.layout import TOAST_W
    from src.kora.render_objectifs import ALERT_TEXT_W
    st, play, band = _autumn()
    f = theme.font("petit")
    base = {"out": 30, "dead": 13, "short": 200, "low": 0, "low_at": 30, "winter_in": 20, "winter_end": 33, "stock": 100, "walk": 0, "need": 50}
    cases = [base, {**base, "out": 35}, {**base, "out": 1, "stock": 0}, {**base, "short": 5, "dead": 1}, {**base, "out": None, "short": 0, "low": 3, "low_at": 25}]
    bold = theme.font("petit_gras")

    def shown(font, text, width):
        # Ce que l'ecran ecrit : la ligne, ou sans "le clan de" si elle ne
        # tient pas (render.draw_toasts, render_objectifs).
        return text if font.size(text)[0] <= width else situations.short_who(text)

    # Joue le 2026-12-11 (tour 7) : "Le clan de Nemaemae : -15 cette s..." ;
    # un nom de 9 lettres au plus (peoples.make_name), des lettres larges.
    for name in ("Urraur", "Nemaemae", "Mamemamem"):
        for prov in cases:
            words = situations.loss_words(prov)
            assert words, prov
            head = shown(f, f"{situations.DISETTE_HEAD}le clan de {name}, {words}", TOAST_W - 74)
            assert f.size(head)[0] <= TOAST_W - 74, head
            # Une alerte grave s'ecrit en gras (render_objectifs.draw_alerts).
            line = shown(bold, f"Le clan de {name} : {words}", ALERT_TEXT_W)
            assert bold.size(line)[0] <= ALERT_TEXT_W, line
        # Les autres alertes de la faim (objectifs.alertes, "faim:"), la meme
        # famille : elles debordaient aussi avec un nom de 9 lettres.
        # Chacune dans sa police (render_objectifs : gras si "danger").
        for text, font in ((f"Le clan de {name} meurt de faim", bold), (f"Le clan de {name} se remet de la faim", f),
                           (f"Le clan de {name} : réserve à la limite", f), (f"La troupe de {name} : collecte insuffisante", f)):
            assert font.size(shown(font, text, ALERT_TEXT_W))[0] <= ALERT_TEXT_W, text
    assert situations.short_who("Disette : la bande d'Ilta, −9 en hiver") == "Disette : Ilta, −9 en hiver"
    assert situations.short_who("Le clan de Diar : −9 en hiver") == "Diar : −9 en hiver"



def _inner(gen):
    """Le generateur le plus profond ou une suite de morceaux est arretee."""
    while gen.gi_yieldfrom is not None:
        gen = gen.gi_yieldfrom
    return gen.gi_code.co_name


def test_a_band_born_or_gone_between_two_pieces_breaks_nothing():
    """2026-12-11, tour 7 (l'agent de l'arbre, une fois : "dictionary changed
    size during iteration" dans test_a_new_winter_that_starves_is_a_new_
    famine) : la prevision en morceaux (bands.movers_steps) parcourait
    state.bands, arretee a chaque yield ; une bande nee ou morte entre deux
    morceaux (une semaine, une scission, Reunir) la faisait planter, et
    Play._plan_frame ne rattrape rien : le jeu tombait. Ici, deux bandes en
    marche pres d'elle ; arretee au milieu, une bande nait, une autre part,
    puis la suite : pas d'erreur, rien de la bande partie, et rien de faux
    garde pour l'ecran."""
    from src.kora import systems
    from src.kora.bands import _absorb
    st, play, band, clan = _starving_next_to_the_chief()
    a = st.bands[bands.split_band(st, clan.id)]
    b = st.bands[bands.split_band(st, band.id)]
    for m in (clan, a, b):
        m.path = [Hex(m.position.q + 1, m.position.r)]
    # La boucle elle-meme : une bande nait, au morceau suivant une autre part.
    steps = bands.movers_steps(st, band)
    next(steps)
    born = copy.copy(clan)  # une bande nait (une scission, une famille qui arrive)
    born.id = bands.new_band_id(st)
    born.path = [Hex(born.position.q + 1, born.position.r)]
    st.bands[born.id] = born
    next(steps)
    _absorb(st, band, b)
    out = systems.drive(steps)
    assert b.id not in out, out
    # Dans le jeu : la prevision de l'ecran, entre deux images (Play.
    # _plan_frame), arretee dans movers_steps ; une bande part (Reunir).
    for gone_one, seen in ((born, band), (clan, clan)):
        st.__dict__.pop("_forecast_shown", None)
        st.__dict__.pop("_forecast_next", None)
        a.path = [Hex(a.position.q + 1, a.position.r)]
        job = (st, bands.provisions_steps(st, seen), seen.id, play._job_moment())
        while _inner(job[1]) != "movers_steps":
            next(job[1])
        play._forecast_job, play._forecast_wanted = job, set()
        _absorb(st, a if gone_one is clan else band, gone_one)
        for _ in range(20):
            play._plan_frame()
            if play._forecast_job is None:
                break
        assert play._forecast_job is None
        kept = st.__dict__.get("_forecast_shown", {}).get(seen.id)
        if seen.id in st.bands:
            # Gardee seulement si elle est celle de la partie d'apres.
            assert kept is None or kept[0] == bands._shown_key(st, seen), kept
        else:
            assert kept is None, "rien de la bande partie"


def _rooted_in_state(node) -> bool:
    """`state.x`, `state.x.values()`, `world._y.items()`, `state.p[t].items()` :
    une collection vivante de l'etat (pas une copie : list, sorted...)."""
    import ast
    if isinstance(node, ast.Call):
        if isinstance(node.func, ast.Attribute) and node.func.attr in ("values", "items", "keys"):
            return _rooted_in_state(node.func.value)
        if isinstance(node.func, ast.Name) and node.func.id in ("enumerate", "zip", "reversed"):
            return any(_rooted_in_state(a) for a in node.args)
        return False
    while isinstance(node, (ast.Attribute, ast.Subscript)):
        node = node.value
    return isinstance(node, ast.Name) and node.id in ("state", "world", "st")


def test_no_loop_in_pieces_walks_a_living_collection():
    """LA REGLE (2026-12-11, tour 7) : une boucle d'un calcul en morceaux (un
    generateur : la semaine du monde, les plans, les previsions, les
    pastilles, le dessin) ne parcourt jamais une collection vivante de l'etat
    (state.bands, state.tribes, state.sites, world._influence...) quand elle
    s'arrete a un yield : entre deux morceaux, une bande peut naitre ou
    mourir. Une copie (list, sorted), et les bandes disparues sautees."""
    import ast
    from pathlib import Path

    def inside(node):
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
                continue
            yield child
            yield from inside(child)

    def suspends(node):
        return any(isinstance(n, (ast.Yield, ast.YieldFrom)) for n in inside(node))

    bad = []
    for f in sorted(Path("src/kora").glob("*.py")):
        src = f.read_text(encoding="utf-8")
        for fn in ast.walk(ast.parse(src)):
            if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)) or not suspends(fn):
                continue
            for n in inside(fn):
                if isinstance(n, ast.For) and any(suspends(b) or isinstance(b, ast.Expr) and isinstance(b.value, (ast.Yield, ast.YieldFrom)) for b in n.body):
                    if _rooted_in_state(n.iter):
                        bad.append(f"{f.name}:{n.lineno} {fn.name} : {ast.get_source_segment(src, n.iter)}")
    assert not bad, "\n".join(bad)


def _picture_then_next_week(monkeypatch, setup=None):
    """LA FIN D'UNE SEMAINE ET LE DEBUT DE LA SUIVANTE DANS LA MEME IMAGE
    (sim.TickRunner.frame : a la vitesse 3 ou 5, une semaine courte finit,
    son image se prend, et la suivante commence avant que l'ecran ne
    dessine) : la semaine N se finit, son image se prend
    (Renderer.remember_week_steps), la semaine N+1 commence et avance (son
    compte des semaines aussi), sans une image dessinee entre deux. Rend
    (partie, jeu, le compte des semaines et les gens a la fin de N)."""
    import test_pause_et_saison as P
    P._prefs(monkeypatch, {"pause_decision": False})
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: P.FAR)
    st = P._valley()
    P._quiet(monkeypatch, st)
    play = P._play(st)
    P._run(play, 2)
    st.clock.paused = True
    if setup is not None:
        setup(st, play)
    P._frames(play, 2)
    runner = play.runner
    st.clock.paused = False
    runner.due = 2.0

    def drive(want_step):
        # Les travaux qui attendent (le lieu sous la souris) passent d'abord.
        while True:
            assert runner._start(False, True)
            if runner._job_done is None or not want_step:
                return
            while True:
                more, result = runner._next()
                if not more:
                    runner._end_piece(result)
                    break

    drive(True)
    while runner.steps is not None:
        more, result = runner._next()
        if not more:
            runner._end_piece(result)
    tick_n = st.tick_count
    pops = {b.id: b.population for b in st.bands.values()}
    drive(True)
    while st.tick_count == tick_n:
        more, _result = runner._next()
        assert more
    # Au milieu de la semaine N+1 : des gens nes ou morts deja comptes.
    mine = [b for b in st.bands.values() if b.tribe_id == st.viewer]
    mine[0].population += 3
    runner._set_aside()
    return st, play, tick_n, pops


def test_mid_week_the_tokens_and_the_countdowns_show_the_week_picture(monkeypatch):
    """TOUR 8 (2026-12-11), le testeur A, defaut 9 (partie_an6, an 8, semaine
    36) : le temps tournant, les jetons disaient 152 personnes et la barre
    148 ; a la pause, tous les jetons perdaient une personne d'un coup. Et
    l'ancien defaut 7a (« encore 16 sem. » puis « 15 sem. », la date restant
    a la semaine 29). La cause : l'image de la semaine (remember_week_steps)
    prenait la barre, la fiche, la date, mais pas les gens des jetons
    (render.shown_people) ni le compte des semaines (gamestate.shown_tick) ;
    quand la semaine suivante commence dans la meme image, l'ecran les
    refaisait au milieu de la semaine, sur la partie a moitie faite (que la
    pause defait). Au milieu d'une semaine, tout ce que l'ecran lit vient de
    l'image de la semaine finie."""
    from src.kora.gamestate import shown_tick
    st, play, tick_n, pops = _picture_then_next_week(monkeypatch)
    assert st.__dict__.get("_mid_step")
    shown = render.shown_people(st)
    assert {k: shown.get(k) for k in pops} == pops, "les jetons disent la semaine montrée"
    mine = [b.id for b in st.bands.values() if b.tribe_id == st.viewer]
    hud = next(a for a in render.hud_accounts(st) if a["key"] == "gens")
    assert int(hud["value"]) == sum(shown[k] for k in mine), (hud["value"], shown)
    assert shown_tick(st) == tick_n, "les décomptes comptent de la semaine montrée"


class _Reads(dict):
    """Une memoire de l'ecran qui note ce qu'on y lit (la cle, ce qu'elle
    gardait)."""

    def __init__(self, *a):
        super().__init__(*a)
        self.reads = []

    def get(self, key, default=None):
        hit = super().get(key, default)
        self.reads.append((key, hit))
        return hit


def test_mid_week_nothing_the_screen_reads_is_made_from_the_half_week(monkeypatch):
    """LA GARDE DU DEFAUT 9 (tour 8) : la semaine N finit, son image se prend,
    la suivante commence dans la meme image. Une image dessinee au milieu de
    N+1 (la fiche d'une bande qui marche, une carte a decider, la case
    survolee, la colonne, la barre, les jetons) : chaque chose que l'ecran
    lit entre deux semaines (gamestate.shown_between_weeks, les fiches de
    case) vient de l'image de la semaine, aucune n'est refaite sur la partie
    a moitie faite. Une chose nouvelle a l'ecran entre deux semaines, et
    oubliee par l'image, fait echouer ce test."""
    from src.kora.gamestate import between
    import test_pause_et_saison as P

    def setup(st, play):
        band = st.bands[partie_carte.first_player_band(st)]
        play.selected = band.id
        goal = Hex(band.position.q + 3, band.position.r)
        assert bands.set_goto(st, band.id, goal)
        P._card_at(monkeypatch, st, st.tick_count + 1)
        # La souris sur la carte (une case survolee).
        monkeypatch.setattr(pygame.mouse, "get_pos", lambda: (760, 430))

    st, play, tick_n, pops = _picture_then_next_week(monkeypatch, setup)
    views = _Reads(st.__dict__.get("_screen_view") or {})
    cases = _Reads(st.__dict__.get("_screen_cases") or {})
    # Les alertes, la fiche, la barre des vivres (objectifs._memo) et les
    # previsions (bands.provisions) : leur moment est le troisieme.
    said = _Reads(st.__dict__.get("_objectifs") or {})
    seen = _Reads(st.__dict__.get("_forecast_shown") or {})
    st.__dict__["_screen_view"], st.__dict__["_screen_cases"] = views, cases
    st.__dict__["_objectifs"], st.__dict__["_forecast_shown"] = said, seen
    monkeypatch.setattr(play.runner, "frame", lambda *a, **k: 0)
    play.now += 1 / 60
    play._frame(1 / 60)
    assert st.__dict__.get("_mid_step"), "l'image est dessinée au milieu de la semaine"
    now = between(st)
    read = {k for k, _hit in views.reads}
    assert {"tick", "date", f"comptes:{st.viewer}"} <= read, read
    stale = sorted({str(k) for k, hit in views.reads + cases.reads if hit is None or hit[0] != now})
    stale += sorted({str(k) for k, hit in said.reads + seen.reads if hit is None or hit[2] != now})
    assert said.reads
    assert not stale, ("refaits sur la semaine à moitié faite", stale)


def _reserve_arrows(st, band) -> dict:
    """La pointe de la reserve d'une bande, partout ou l'ecran la dessine :
    la jauge de la fiche, la pastille « réserve » de la bulle (celle de
    l'alerte, la meme que celle de la fiche) et la barre du haut (+1, -1,
    0)."""
    info = band_summary(st, band.id)
    gauge = next(g for g in render.band_gauges(st, band, info) if g["label"] == "Vivres")
    chip = next(c for row in objectifs.band_food(st, band)["rows"] for c in getattr(row[0], "chips", ()) if c[1].startswith("réserve"))
    food = next(a for a in render.hud_accounts(st) if a["key"] == "vivres")
    return {
        "jauge": gauge["trend"],
        # La pointe que porte la pastille (pas sa couleur : orange quand elle
        # monte a cote d'une faim annoncee, tour 8 ter).
        "bulle": {"haut": 1, "bas": -1}.get(chip[3] if len(chip) > 3 else "", 0),
        "barre": food["trend"],
    }


def test_the_reserve_arrow_is_one_and_the_same_everywhere():
    """N1 DU TOUR 8 (les testeurs A et B, la 0.35.0) : la meme semaine, pour
    la meme reserve, « ▲ réserve 38/546 » en vert dans la bulle de l'alerte
    et « ▼ 38 » en rouge sur la fiche (A) ; « ▼ réserve 220/420 » dans la
    bulle et « ▲ 220 » sur la fiche (B). La bulle lisait la collecte de la
    semaine contre le besoin, la fiche le mois passe. Une pointe : ou la
    prevision mene la reserve d'ici un mois (bands.stock_sense) ; la
    jauge, la bulle et la barre du haut la dessinent."""
    st, play, band = _autumn()
    stock = round(band.stock)
    # A : la collecte de la semaine au-dessus du besoin, mais la reserve
    # descend d'ici un mois (l'hiver, les lieux trop cueillis).
    prov = _shown_with(st, band, now=50.0, need=40.0, ahead=stock - 30)
    assert bands.stock_sense(prov) == -1
    assert _reserve_arrows(st, band) == {"jauge": -1, "bulle": -1, "barre": -1}
    # B : la collecte un peu sous le besoin, la reserve qui remonte d'ici un
    # mois (le printemps vient).
    _shown_with(st, band, now=41.0, need=42.0, ahead=stock + 30)
    assert _reserve_arrows(st, band) == {"jauge": 1, "bulle": 1, "barre": 1}
    # Ni l'un ni l'autre : aucune pointe, nulle part.
    _shown_with(st, band, now=41.0, need=42.0, ahead=stock + 1)
    assert _reserve_arrows(st, band) == {"jauge": 0, "bulle": 0, "barre": 0}


def test_the_reserve_arrow_says_where_the_reserve_goes():
    """La pointe dit ce que la reserve fait vraiment : la partie jouee un
    mois sans ordre (une bande seule, sans evenement), sa reserve finit du
    cote ou la pointe montrait, chaque semaine d'une annee."""
    import pytest
    mp = pytest.MonkeyPatch()
    st, play, band = _autumn()
    _no_events(mp, st)
    try:
        said = {}
        for _ in range(52):
            prov = bands.forecast(st, band)
            said[st.tick_count] = (band.stock, bands.stock_sense(prov), prov["ahead"])
            _stay(st)
            sim.tick(st)
        wrong = []
        for tick, (stock, sense, ahead) in said.items():
            later = said.get(tick + bands.AHEAD_WEEKS)
            if later is None:
                continue
            real = later[0] - stock
            if (sense > 0 and real < 0) or (sense < 0 and real > 0):
                wrong.append((tick, round(stock), sense, ahead, round(later[0])))
        assert not wrong, wrong
    finally:
        mp.undo()


def test_a_card_chip_and_its_bubble_draw_the_same_arrow():
    """N1 DU TOUR 8 (le testeur A) : « Un hiver terrible s'annonce », choix 2 :
    « ▼ 10 sem. (ici 12) » sur la carte (l'hiver est plus court : le chiffre
    descend, c'est mieux, en vert) et « ▲ » dans sa bulle (la bulle dessinait
    la pointe du sens, pas celle de la donnee). Chaque pastille de chaque
    choix de chaque carte : la bulle dessine la pointe de la carte."""
    from src.kora import events, render_panels
    from test_donnees_et_etiquettes import _all_cards
    st, play = _play(size=(1536, 864))
    winter = events.Chip("collecte d'hiver 20/sem. au lieu de 24", "perte", "vivres", "bas")
    cards = _all_cards(st) + [("hiver", None, [{"label": "Partir", "chips": [winter], "summary": ""}])]
    seen = 0
    for ev_id, _inst, opts in cards:
        for i, opt in enumerate(opts):
            chips = list(render_panels.option_chips(opt)) if not opt.get("blocked") else []
            drawn = [c for row in render_panels.option_tip(opt) if row[2:] == ("pastilles",) for c in row[0].chips]
            assert len(drawn) == len(chips), (ev_id, i, drawn, chips)
            for chip_, shown in zip(chips, drawn):
                card = theme._chip_marks(chip_, chip_[1])[1]
                bubble = theme.chip_arrow(shown[2], shown[3] if len(shown) > 3 else None)
                assert card == bubble, (ev_id, i + 1, chip_[0], card, bubble)
                seen += 1
    assert seen > 50


def test_the_cause_of_a_big_shortage_says_where_it_comes_from():
    """N2 DU TOUR 8 (le testeur B, an 6 semaine 19, la bande d'Ilta : 42
    bouches, 220 vivres) : « −335 vivres, 17 morts » et pour cause « la
    collecte d'ici ne la nourrit pas (41/sem. pour 42) », un vivre de moins
    par semaine. TOUR 8 BIS (le testeur B, an 4) : la fiche disait « 38
    vivres par semaine pour 42 bouches », la bulle « 34/sem. en moyenne
    pour 44 », deux nombres pour une cause. La cause dit le compte du manque
    (objectifs.food_count : 220 − 555 = −335) et, en mots, la meme cause que
    la fiche ; la fiche dit le meme compte."""
    st, play, band = _autumn()
    band.stock = 220.0
    # Le manque compte jusqu'a la semaine 38 : l'hiver (26 a 34) et le
    # printemps qui ne nourrit pas encore (« jusqu'au printemps »).
    count = {"end": "short", "weeks": 38, "gain": 1840.0, "need": 2395.0, "lost": 0.0, "larder": 0.0, "left": 0.0, "mouths": 46.0}
    _shown_with(st, band, stock=220, now=41.2, next=41.2, need=42.0, winter=21.3, winter_in=26, winter_end=34,
                winter_weeks=8, crowded=True, out=29, short=335, dead=17, low=0, low_at=29, dip=220, dip_at=0, count=count)
    view = objectifs.band_food(st, band)
    why = next(t for t, tone in view["rows"] if t.startswith("Cause"))
    assert why == "Cause : la collecte manque de 555 jusqu'au printemps (trop de bouches)", why
    # La fiche : les memes mots, sur une ligne (a cote des pastilles).
    assert view["line"] == "La collecte manque de 555 jusqu'au printemps (trop de bouches).", view["line"]
    alert = next(a for a in objectifs.alertes(st) if a["key"] == f"faim:{band.id}")
    assert why in [t for t, _tone in alert["rows"]], "l'alerte dit la même cause"
    # La collecte d'aujourd'hui manque deja (B, an 4) : la fiche ne dit plus
    # « 38 vivres par semaine pour 42 bouches » a cote de la moyenne de la
    # bulle ; les deux disent le meme compte.
    _shown_with(st, band, crowded=False, now=38.0, next=38.0, dip_at=0, back_at=None)
    view = objectifs.band_food(st, band)
    why = next(t for t, tone in view["rows"] if t.startswith("Cause"))
    assert why == "Cause : la collecte manque de 555 jusqu'au printemps (dès aujourd'hui)", why
    assert view["line"] == "La collecte manque de 555 jusqu'au printemps (dès aujourd'hui).", view["line"]
    assert "par semaine" not in view["line"] and "bouches" not in view["line"], view["line"]
    # Surtout l'hiver : l'hiver d'ici.
    _shown_with(st, band, crowded=False, now=50.0, next=50.0)
    why = next(t for t, tone in objectifs.band_food(st, band)["rows"] if t.startswith("Cause"))
    assert why == "Cause : la collecte manque de 555 jusqu'au printemps (l'hiver ici)", why
    # La reserve pleine perd ce qui deborde : le compte le dit (220 − 455 −
    # 100 = −335).
    _shown_with(st, band, count={**count, "need": 2295.0, "lost": 100.0})
    why = next(t for t, tone in objectifs.band_food(st, band)["rows"] if t.startswith("Cause"))
    assert why == "Cause : la collecte manque de 455 jusqu'au printemps, 100 perdus faute de place", why


def _cause_count(band, rows) -> tuple | None:
    """Le manque annonce par la bulle des vivres (« −N vivres ») et ce que
    font les nombres de sa cause (la reserve montree, moins ce qui manque a
    la collecte, moins ce qui se perd, plus ce que le lieu donne) ; None :
    aucun manque annonce."""
    chips = [c[1] for row in rows for c in getattr(row[0], "chips", ())]
    short = next((int(m.group(1)) for c in chips for m in [re.search(r"^(?:sinon )?−(\d+) vivres", c)] if m), None)
    if short is None:
        return None
    why = next((t for t, _tone in rows if t.startswith("Cause")), "")
    got = re.search(r"manque de (\d+) (?:d'ici \d+ sem\.|jusqu'au printemps|jusqu'à la fin de l'hiver|sur un an)(?:, (\d+) perdus faute de place)?(?:, \+(\d+) )?", why)
    made = None
    if got:
        made = round(band.stock) - int(got.group(1)) - int(got.group(2) or 0) + int(got.group(3) or 0)
    return short, made, why


def test_the_cause_makes_the_number_shown():
    """N1 DU TOUR 8 BIS (le testeur A, an 9 de sa partie : « réserve 273/658
    · −209 vivres, 18 morts · Cause : la collecte, 35/sem. en moyenne pour
    53 (sur 38 sem.) » ; son calcul : 273 − (53 − 35) × 38 = −411 ; « pour
    53 » pour un clan de 47 ; et pour un autre clan « vide dans 37 sem. »
    contre « sur 29 sem. »). Le test du tour 8 verifiait que la cause faisait
    AU MOINS le manque : −411 passait. Ici, une grande bande au printemps,
    sa reserve qui monte l'ete puis se vide : chaque semaine d'une annee, LE
    CALCUL DU JOUEUR (la reserve montree moins les nombres de la cause) fait
    le manque annonce, a deux vivres pres ; la cause ne dit aucun nombre de
    bouches autre que celui de la bande ; la ligne de la fiche dit le meme
    compte, et l'alerte la meme cause."""
    import pytest
    from src.kora import population
    mp = pytest.MonkeyPatch()
    st, play = _play(make_filled_world(40, 24, Terrain.VALLEE, wrap_x=True))
    _no_events(mp, st)
    band = st.bands[partie_carte.first_player_band(st)]
    population.grow(band, 52 - band.population)
    band.stock = 120.0
    seen = 0
    try:
        for _ in range(40):
            st.__dict__.pop("_objectifs", None)
            view = objectifs.band_food(st, band)
            got = _cause_count(band, view["rows"])
            if got is not None:
                short, made, why = got
                seen += 1
                assert made is not None and abs(made + short) <= 2, (st.clock.week, round(band.stock), short, why)
                mouths = [int(n) for n in re.findall(r"pour (\d+)", why + " " + view["line"])]
                assert all(n == band.population for n in mouths), (why, view["line"], band.population)
                if view["verdict"] in ("vide", "loin") and "remonte" not in view["line"]:
                    lack = re.search(r"manque de (\d+)", why).group(1)
                    assert view["line"] == "La" + why.removeprefix("Cause : la") + ".", (why, view["line"])
                alert = next((a for a in objectifs.alertes(st) if a["key"] == f"faim:{band.id}"), None)
                if alert is not None:
                    assert why in [t for t, _tone in alert["rows"]], (why, alert["rows"])
            _stay(st)
            sim.tick(st)
    finally:
        mp.undo()
    assert seen >= 20, seen


def test_the_count_adds_up_to_the_shortage():
    """Le compte de la prevision (bands.provisions "count") fait exactement
    le manque, ou le plus bas : la reserve d'ou elle part, plus ce que la
    collecte donne, moins ce que les bouches mangent, moins ce que le
    plafond fait perdre, plus ce que le lieu donne. Chaque semaine d'une
    annee, une bande qui passe l'hiver tout juste et une qui le manque."""
    st, play, band = _autumn()
    seen = {"short": 0, "low": 0}
    for week in range(104):
        if week == 52:
            # La moitie des bouches, la meme terre : elle passe l'hiver.
            band.population = max(2, band.population // 2)
        prov = bands.forecast(st, band)
        c = prov["count"]
        if c is not None:
            made = prov["stock"] + c["gain"] - c["need"] - c["lost"] + c["larder"]
            want = -prov["short"] if c["end"] == "short" else c["left"]
            assert abs(made - want) <= 1.0, (c, prov["short"], prov["stock"])
            seen[c["end"]] += 1
        _stay(st)
        sim.tick(st)
    assert seen["short"] and seen["low"], seen


def _with_plan(st, plan: dict) -> None:
    """Le plan d'hiver du joueur, tel que l'ecran le garde (situations.
    winter_plan), remplace par plan ({bande : [conseil]}) : a jour."""
    from src.kora import situations
    keys = situations.plan_keys(st, st.viewer)
    st.__dict__.setdefault("_winter_plan", {})[st.viewer] = (keys[0], keys[1], plan)
    st.__dict__["_plan_rev"] = situations.plan_rev(st) + 1
    st.__dict__.pop("_objectifs", None)


def test_after_split_on_advice_the_half_that_stays_says_what_the_plan_gives():
    """N4 DU TOUR 8 (le testeur A, deux fois sur quatre) : juste apres
    « Scinder » sur conseil, les morts prevus MONTAIENT (−31 devenait deux
    fois −17 ; −13 devenait −10 et −6), puis tombaient une fois la moitie
    menee au repere : la prevision de la moitie qui reste la croyait a cote
    de l'autre tout l'hiver. Le plan la voit passer l'hiver (« gardez-la
    ici ») : la fiche, la bulle, la colonne et la barre le disent, ses morts
    « sinon », aucune alerte ; la moitie qui part garde la sienne."""
    from src.kora import situations
    st, play, band = _autumn()
    prov = _shown_with(st, band, out=30, short=127, dead=7, low=0, low_at=30)
    assert bands.food_verdict(prov) == "vide"
    assert any(a["key"] == f"faim:{band.id}" for a in objectifs.alertes(st)), "seule, elle a son alerte"
    stay = situations._stay_tip(st, band, {})
    stay["names"], stay["many"] = "la bande d'Ilta", False
    _with_plan(st, {band.id: [stay]})
    st.__dict__.pop("_screen_view", None)
    view = objectifs.band_food(st, band)
    assert view["note"] == "passe si l'autre part" and view["tone"] == "info", view["note"]
    assert view["rows"][0] == ("Passe l'hiver quand la bande d'Ilta aura suivi sa fiche", "bon"), view["rows"]
    chips = [c[1] for c in view["rows"][1][0].chips]
    assert "sinon −127 vivres, 7 morts ou partis" in chips, chips
    assert not any(t.startswith(("Conseil", "Aucun geste")) for t, _tone in view["rows"]), view["rows"]
    assert any(c[1].startswith("sinon −7") for c in view["chips"]), view["chips"]
    assert not any(a["key"] == f"faim:{band.id}" for a in objectifs.alertes(st)), "le plan la fait passer : aucune alerte"
    food = objectifs.food_state(st, st.viewer)
    assert food["danger"] == 0 and food["tone"] == "bon", food


def test_an_advice_already_followed_is_not_said_again():
    """N6 DU TOUR 8 (le testeur A, image 0086) : la moitie en marche vers son
    repere, la fiche disait « arrivée : 2 sem. » et « Au repère : 2 semaines »,
    et sur la carte « 2 sem. » (la marche) et « 2 semaines » (le repere) se
    chevauchaient au but : le plan d'avant l'ordre restait le temps que le
    nouveau se fasse. Un lieu conseille ou la bande marche deja n'est plus un
    conseil (situations.plan_of) : ni sa pastille, ni sa ligne, ni son
    repere."""
    from src.kora import situations
    st, play, band = _autumn()
    goal = Hex(band.position.q + 2, band.position.r)
    land = {"hex": goal, "weeks": 2, "lieues": 2, "cap": "à l'est", "path": [goal], "dead": 0}
    tip = situations._land_tip(st, band, land)
    _with_plan(st, {band.id: [tip]})
    assert situations.plan_of(st, band) == [tip]
    view = objectifs.band_food(st, band)
    assert any(c[1] == "Au repère : 2 semaines" for c in view["chips"]), view["chips"]
    # L'ordre suivi : le plan garde (pas encore refait) ne le redit plus.
    assert bands.set_goto(st, band.id, goal)
    hit = st.__dict__["_winter_plan"][st.viewer]
    st.__dict__["_winter_plan"][st.viewer] = (situations.plan_keys(st, st.viewer)[0], hit[1], hit[2])
    st.__dict__.pop("_objectifs", None)
    assert situations.plan_of(st, band) == []
    view = objectifs.band_food(st, band)
    labels = [c[1] for c in view["chips"]]
    assert not any(label.startswith("Au repère") for label in labels), labels
    assert not any(t.startswith("Conseil : menez") for t, _tone in view["rows"]), view["rows"]
    # Une autre marche (ailleurs) : le conseil reste.
    other = Hex(band.position.q, band.position.r + 3)
    assert bands.set_goto(st, band.id, other)
    st.__dict__["_winter_plan"][st.viewer] = (situations.plan_keys(st, st.viewer)[0], hit[1], hit[2])
    assert situations.plan_of(st, band) == [tip]


def test_a_band_whose_reserve_rises_is_not_in_dearth(monkeypatch):
    """N2 DU TOUR 8 BIS (le testeur B, an 4 : apres Scinder sur conseil, la
    moitie qui reste) : sa fiche disait « ▲36, passe l'hiver » en vert, et la
    bulle de son lieu « Disette : la collecte ne suffit plus et la réserve
    baisse », la pastille de faim sur son jeton. La collecte de la semaine
    manquait de 2 ; la prevision (l'autre moitie partie) faisait monter la
    reserve. « La réserve baisse » se dit avec LA pointe de la reserve
    (bands.stock_sense) : la pastille du jeton, la bulle du lieu et la fiche
    disent la meme chose."""
    st, play, band = _autumn()
    band.stock = 1.5 * band.population
    monkeypatch.setattr(sim, "forage_now", lambda state, b: b.population - 2.0)
    stock = round(band.stock)
    _shown_with(st, band, now=band.population - 2.0, next=band.population - 2.0, ahead=stock + 30, out=None, short=0, dead=0, low=stock, low_at=0, dip=stock, dip_at=0, back_at=None)
    assert bands.stock_sense(bands.provisions(st, band)) == 1
    view = objectifs.band_food(st, band)
    assert view["verdict"] == "tient", view["verdict"]
    assert sim.band_hunger(st, band) == "", "la réserve monte : pas de disette"
    info = next(b for b in sim.hex_inspect(st, band.position)["bands"] if b["id"] == band.id)
    assert not info["hunger"] and "Disette" not in " ".join(inspect_lines(sim.hex_inspect(st, band.position))), info
    marks = play.renderer._band_marks(st)[0]
    assert band.id not in marks, marks
    # La reserve baisse d'ici un mois : la disette, partout.
    _shown_with(st, band, now=band.population - 2.0, next=band.population - 2.0, ahead=stock - 30, out=None, short=0, dead=0, low=stock - 30, low_at=4)
    play.renderer._hunger_key = None
    assert sim.band_hunger(st, band) == "disette"
    assert "Disette : la collecte ne suffit plus et la réserve baisse." in inspect_lines(sim.hex_inspect(st, band.position))
    assert play.renderer._band_marks(st)[0].get(band.id) == "disette"
    chip = next(c for row in objectifs.band_food(st, band)["rows"] for c in getattr(row[0], "chips", ()) if c[1].startswith("réserve"))
    assert chip[3] == "bas", chip


def test_the_hunger_reads_the_collect_of_the_coming_week(monkeypatch):
    """La faim se juge sur la collecte de la semaine qui vient, la meme que la
    jauge (bands.provisions "next" ; 2026-12-12, tour 8 bis, sa_partie, la
    bande d'Ilta, l'agent des nombres : l'hiver passe, les morts finies, la
    collecte de la semaine finie 44,6 pour 46, celle qui vient 50 ; la fiche,
    l'alerte et l'arret du temps disaient encore « meurt de faim » une
    semaine, personne ne mourait). Et les morts d'une bande qui meurt de faim
    se disent avec leur saison, partout (situations.starving_moment : la
    pastille de la fiche et la bulle de l'arret)."""
    from src.kora import situations
    st, play, band = _autumn()
    band.stock = 0.0
    monkeypatch.setattr(sim, "famine_recent", lambda state, b: True)
    monkeypatch.setattr(sim, "forage_now", lambda state, b: b.population - 1.5)
    _shown_with(st, band, now=band.population - 1.5, next=band.population + 4.0, out=None, short=0, dead=0)
    assert sim.band_hunger(st, band) == "", "la collecte qui vient la nourrit : elle ne meurt plus de faim"
    _shown_with(st, band, now=band.population - 1.5, next=band.population - 1.5, out=1, short=2, dead=1)
    assert sim.band_hunger(st, band) == "famine"
    # Le moment des morts : celles du printemps maigre en cours, avec lui ;
    # celles qui viennent sans saison, « a venir ».
    assert situations.starving_moment({"out": 1, "winter_in": None, "winter_end": None, "lean_end": 2}) == "au printemps"
    assert situations.starving_moment({"out": 3, "winter_in": None, "winter_end": None, "lean_end": None}) == "à venir"


def test_a_march_says_which_winter_it_compares():
    """N3 DU TOUR 8 BIS. (a) Le testeur B, « Le grand troupeau » : « ▼ 20/sem.
    (ici 24) », et la fiche du meme clan « Collecte 54/21 » : rien ne disait
    que 24 etait la collecte d'HIVER. (b) Le testeur A, « La grande louve »,
    Partir : 4 semaines de marche pour « 12 sem. (ici 12) » et « 10/sem. (ici
    10) », rien de mieux, et la carte ne le disait pas. (c) Le testeur A,
    « Un hiver terrible » : « ▼ 10 sem. (ici 12) » vert, un gain avec la
    pointe vers le bas, a cote de « ▲ 22/sem. » vert ; le README dit « un
    gain en vert avec une pointe vers le haut ». Les mots disent de quel
    hiver on parle et ou va le nombre ; aucune pastille d'aucune carte n'a
    un gain vers le bas ni une perte vers le haut ; et tout tient en deux
    lignes sur la carte."""
    from src.kora import events, render_panels
    from test_donnees_et_etiquettes import _all_cards
    st, play = _play(size=(1536, 864))
    base = {"walk": 4, "cap": 5, "weeks": 12, "here_weeks": 12, "food": 10.2, "here_food": 9.8, "need": 21}
    same = events.march_chips(base, "goto_far")
    assert [c[0] for c in same] == ["marche 4 sem.", "l'hiver comme ici : 12 sem., 10/sem."], same
    assert same[1][1] == "neutre"
    herd = events.march_chips(dict(base, walk=3, weeks=8, here_weeks=8, food=20, here_food=24), "goto_far")
    assert [c[0] for c in herd] == ["marche 3 sem.", "hiver de 8 sem., comme ici", "collecte d'hiver 20/sem. (ici 24)"], herd
    assert herd[2][1] == "perte" and herd[2].arrow == "bas" and herd[2].icon == "vivres"
    sun = events.march_chips(dict(base, walk=7, weeks=10, food=22, here_food=13, dead_walk=3), "goto_warm")
    assert [c[0] for c in sun] == ["marche 7 sem.", "−3 perdus en route", "hiver plus court : 10 sem. (ici 12)", "collecte d'hiver 22/sem. (ici 13)"], sun
    assert sun[2][1] == "gain" and theme._chip_marks(sun[2], "gain")[1] is None, "un hiver plus court : vert, sans pointe"
    assert sun[3][1] == "gain" and sun[3].arrow == "haut"
    cold = events.march_chips(dict(base, weeks=14, food=8, here_food=13, dead_walk=12), "split")
    assert cold[2][0] == "hiver plus long : 14 sem. (ici 12)" and cold[2][1] == "perte" and cold[2].arrow is None, cold
    # Le plus long (un clan qui part, des morts en route) tient en deux
    # lignes sur la carte, rien de coupe.
    width = min(760, 1536 - 80) - 56 - 60
    worst = [events.Chip("un clan de 21", "neutre", "scinder")] + cold
    placed, _frames, more, _lines = theme._effect_layout(worst, 0, 0, width, "mini_gras", 2)
    assert more is None and len(placed) == len(worst), [c[0] for c in worst]
    # LE CODE DE PARTOUT (README) : un gain jamais vers le bas, une perte
    # jamais vers le haut, sur la carte comme dans sa bulle.
    extra = [("marche", None, [{"label": "Partir", "chips": chips, "summary": ""}]) for chips in (same, herd, sun, cold)]
    seen = 0
    for ev_id, _inst, opts in _all_cards(st) + extra:
        for i, opt in enumerate(opts):
            for chip_ in render_panels.option_chips(opt) if not opt.get("blocked") else ():
                arrow = theme._chip_marks(chip_, chip_[1])[1]
                assert not (chip_[1] == "gain" and arrow == "bas"), (ev_id, i + 1, chip_[0])
                assert not (chip_[1] == "perte" and arrow == "haut"), (ev_id, i + 1, chip_[0])
                # « (ici 24) » seul ne disait pas ce qu'il comparait (tour 8
                # bis) ; « au lieu de 4 », pas a quoi (tour 8 quater, le
                # testeur A : « ici » manque) : une comparaison dit les deux,
                # « collecte d'hiver 19/sem. (ici 4) ».
                assert "au lieu de" not in str(chip_[0]), (ev_id, i + 1, chip_[0])
                assert "(ici " not in str(chip_[0]) or "hiver" in str(chip_[0]), (ev_id, i + 1, chip_[0])
                seen += 1
    assert seen > 50


def test_the_place_under_the_mouse_is_the_one_a_click_reaches(monkeypatch):
    """N4 DU TOUR 8 BIS (le testeur B, an 1) : la bulle d'un point disait
    « Vallée », Nourriture 3 ; le clan envoye au meme pixel arrivait sur la
    savane voisine, et sa fiche et la bulle du meme point disaient « Savane »,
    Nourriture 1,8, le jeton pose sur le vert de la vallee. La bulle lisait
    la case de la forme dessinee, le clic menait a la case du point (27 % des
    pixels : une autre case ; 3,7 % un autre sol). Pres du bord de deux sols :
    la bulle decrit le lieu ou mene le clic, de son nom ; c'est le sol
    dessine sous la souris ; le jeton s'y pose sur ce sol."""
    from src.kora import globe, points, render as render_mod
    from src.kora.layout import HUD_HEIGHT, band_card_hit
    from src.kora.log import terrain_fr
    from src.kora.world import axial_to_offset
    from test_corrections_testeur import W, H, _click, _frames
    from test_donnees_et_etiquettes import _pawn, _two_bands
    st, play, band, other = _two_bands()
    world = st.world
    col, row = axial_to_offset(band.position)
    for r in range(world.height):
        for c in range(col - 9, col - 3):
            world._terrains[r][c % world.width] = Terrain.SAVANE
    play.renderer._planet = None
    _frames(play, 2)
    planet = play.renderer._planet_for(world)
    cx, cy, focal, dist = globe.view_params(play.zoom, W, H, HUD_HEIGHT)
    x0, y0, _r = _pawn(play, band)
    x1, y1, _r = _pawn(play, other)
    found = []
    for mx in range(int(x0) - 400, int(x0) - 20, 2):
        for my in range(max(HUD_HEIGHT + 10, int(y0) - 150), min(H - 10, int(y0) + 150), 7):
            if min((mx - x0) ** 2 + (my - y0) ** 2, (mx - x1) ** 2 + (my - y1) ** 2) < 40 ** 2:
                continue
            if play.renderer.covered(mx, my) or band_card_hit(play.renderer.band_hits, mx, my) is not None:
                continue
            hit = globe.hit_globe((mx - cx) / focal, (cy - my) / focal, *play.cam(), dist)
            if hit is None:
                continue
            hx = globe.pixel_to_hex_globe(mx, my, world, *play.cam(), cx, cy, focal, dist)
            under = points.cell_of(world, *points.from_colrow(*globe.colrow_of_lonlat(hit[0], hit[1], world)))
            drawn = planet.terrain_at(hit[0], hit[1])
            if hx is not None and under != world.canonicalize(hx) and world.terrain(under) != drawn:
                found.append((mx, my, hx, drawn))
    assert len(found) >= 4, "pas de bord entre deux sols sous la souris"
    seen = []
    real = render_mod.Renderer.draw
    monkeypatch.setattr(render_mod.Renderer, "draw", lambda self, *a, **k: seen.append(a[12] if len(a) > 12 else k.get("hover_info")) or real(self, *a, **k))
    checked = 0
    for mx, my, hx, drawn in found[:: max(1, len(found) // 5)]:
        place, aim = play.aim_at(mx, my, hx)
        assert world.terrain(place) == drawn, (mx, my, place, drawn)
        if aim is not None:
            assert points.cell_of(world, *aim) == place
            ground = planet.terrain_at(*globe.lonlat_from_offset(*points.to_colrow(*aim), world.width, world.height))
            assert ground == drawn, "le jeton se pose sur le sol que sa fiche nomme"
        play.selected = None
        monkeypatch.setattr(pygame.mouse, "get_pos", lambda at=(mx, my): at)
        _frames(play, 2)
        info = seen[-1]
        assert info is not None and info["hex"] == place, (info and info["hex"], place)
        assert info["terrain_fr"] == terrain_fr(drawn), info["terrain_fr"]
        # Le clic y mene, au point que la bulle comptait.
        band.path, band.order = [], stay_order()
        play.selected = band.id
        _click(play, (mx, my))
        assert band.order.target_hex == place, (band.order, place)
        assert ((band.aim_u, band.aim_v) if band.aim_u >= 0 else None) == aim, (band.aim_u, band.aim_v, aim)
        checked += 1
    assert checked >= 4


def test_the_journal_groups_only_what_is_the_same(monkeypatch):
    """N5 DU TOUR 8 BIS (le testeur A, an 9 semaine 17 : deux scissions la
    meme semaine, 24 et 23, puis 12 et 12). La nouvelle disait « Le clan se
    scinde : 24 et 23 (2 fois) », le journal « an 9, semaines 17 à 17 · 2
    fois : Le clan se scinde : 12 et 12 » : deux textes differents
    regroupes, l'un perdu ; et « 17 à 17 ». Ne se regroupent que les memes
    textes, ou les comptes qui s'additionnent (« Famine : 1 mort ») ; une
    prevision signee (« −25 en hiver ») ne s'additionne pas. Sur sa partie
    (sa_partie) : six lignes « Famine : 1 mort » de deux bandes, melees,
    pas regroupees : deux series melees se regroupent chacune."""
    from src.kora import log
    from src.kora.log import LogEntry, LogKind, group_repeats, log_span, repeat_key, repeat_text
    a = LogEntry(9, 17, LogKind.POLITIQUE, "Le clan se scinde : 24 et 23.", seq=2)
    b = LogEntry(9, 17, LogKind.POLITIQUE, "Le clan se scinde : 12 et 12.", seq=3)
    assert repeat_key(a) != repeat_key(b), "deux scissions différentes : deux lignes"
    groups = group_repeats([b, a])
    assert [g["text"] for g in groups] == [b.text, a.text], groups
    same = LogEntry(9, 17, LogKind.POLITIQUE, "Le clan se scinde : 12 et 12.", seq=4)
    assert repeat_key(same) == repeat_key(b)
    assert repeat_text([b.text, same.text]) == "Le clan se scinde : 12 et 12 (2 fois)."
    # Les nouvelles (partie._journal_news) : deux dalles, chacune son texte
    # (une scission reste d'ordinaire au Journal : nouvelles.py).
    from src.kora import partie as partie_mod
    monkeypatch.setattr(partie_mod.nouvelles, "on_screen", lambda text: True)
    st, play = _play(size=(1536, 864))
    play.toasts.clear()
    news = partie_mod.log_of(st, st.viewer)
    for e in (a, b):
        news.add(e.kind, e.text, st.clock.year, st.clock.week)
    _frames(play, 3)
    said = [t["text"] for t in play.toasts if "scinde" in t["text"]]
    assert "Le clan se scinde : 24 et 23." in said and "Le clan se scinde : 12 et 12." in said, said
    assert not any("fois" in t for t in said), said
    # Un compte s'additionne ; une prevision signee non.
    f1 = LogEntry(5, 4, LogKind.SURVIE, "Famine : 1 mort dans le clan d'Urraur.", seq=10)
    f2 = LogEntry(5, 5, LogKind.SURVIE, "Famine : 2 morts dans le clan d'Urraur.", seq=11)
    assert repeat_key(f1) == repeat_key(f2)
    assert repeat_text([f1.text, f2.text]) == "Famine : 3 morts dans le clan d'Urraur, en 2 fois."
    d1 = LogEntry(5, 17, LogKind.SURVIE, "Disette : la bande d'Urar, −25 en hiver.", seq=12)
    d2 = LogEntry(5, 18, LogKind.SURVIE, "Disette : la bande d'Urar, −27 en hiver.", seq=13)
    assert repeat_key(d1) != repeat_key(d2), "deux prévisions : deux lignes, jamais −52"
    assert log.merged_text([d1.text, d1.text]) == d1.text
    # Deux series melees (sa_partie, an 5) : chacune se regroupe.
    rows = []
    seq = 30
    for week in (6, 5, 4):
        for who in ("le clan d'Urraur", "la bande d'Urar"):
            rows.append(LogEntry(5, week, LogKind.SURVIE, f"Famine : 1 mort dans {who}.", seq=seq))
            seq -= 1
    groups = group_repeats(rows)
    assert [(g["count"], g["text"]) for g in groups] == [
        (3, "Famine : 3 morts dans le clan d'Urraur."), (3, "Famine : 3 morts dans la bande d'Urar.")
    ], [(g["count"], g["text"]) for g in groups]
    assert log_span(groups[0]["first"], groups[0]["entry"]) == "an 5, semaines 4 à 6"
    # Une ligne seule entre deux ne fait pas une serie.
    lone = [rows[0], LogEntry(5, 6, LogKind.POLITIQUE, "Un clan vous rejoint.", seq=99), rows[2], LogEntry(5, 4, LogKind.POLITIQUE, "La paix.", seq=1)]
    assert [g["count"] for g in group_repeats(lone)] == [1, 1, 1, 1]
    # La meme semaine : « semaine 17 », jamais « semaines 17 à 17 ».
    assert log_span(b, same) == "an 9, semaine 17"
