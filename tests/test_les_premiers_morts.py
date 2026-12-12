"""Les premiers morts de chaque bande arretent le temps ; la nouvelle « Disette »
tient sur sa ligne (2026-12-12, le testeur de non-regression 2, la 0.35.0 contre
la fusion du tour 8 quater ; spec 2026-12-04-les-nombres-qui-se-contredisent,
section 10.21) :
  - partie_an6 : le clan de Nearsen, nomme a l'arret de la faim d'un autre clan
    quatre semaines avant ses morts, perd 9 personnes en quatre semaines sans
    un arret, alors que les Reglages promettent « les premiers morts » (un
    arret qui nommait une bande dont les morts venaient dans GROUP_LEFT
    semaines valait celui de ses morts) ;
  - la meme famille : un arret promis qui se perd quand deux causes arrivent
    la meme semaine (la pause du joueur a la fin d'une semaine taisait la faim) ;
  - « Disette : Nemaemae, −13 en hiver ; Nearsen, −11… » coupee en bas a
    droite, et dans sa bulle « −11 en hiver Le clan de Nemaemae : … » (le point
    manquait).
Chaque test echoue sur le code d'avant (24327c9) et passe apres.
"""
import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame

import test_pause_et_saison as tp
from src.kora import bands, partie, partie_carte, render, situations, theme
from src.kora.bands import split_band
from src.kora.situations import drain
from test_les_gestes_et_les_comptes import _fresh
from test_nombres import _frames, _starving_next_to_the_chief


def _two_bands(monkeypatch):
    """Le desert de l'hiver : la bande du chef (vide : ses morts commencent la
    semaine qui vient) et un clan scinde d'elle (plein), sans geste."""
    st, _season = tp._desert(monkeypatch)
    band = st.bands[partie_carte.first_player_band(st)]
    nid = split_band(st, band.id)
    assert nid is not None
    clan = st.bands[nid]
    band.stock = 0.0
    clan.stock = 10_000.0
    tp._gestures(monkeypatch, set())
    return st, band, clan


def test_the_first_deaths_of_a_band_named_weeks_before_stop_time(monkeypatch):
    """DEFAUT 1 (partie_an6, le clan de Nearsen) : un arret (ici les morts de
    la bande du chef) nomme le clan, dont les morts viennent dans trois
    semaines ; ses morts, quand elles commencent, ARRETENT LE TEMPS (« la faim
    tue ») : une fois par bande et par faim. Avant : nomme dans GROUP_LEFT
    semaines, son arret etait pris d'avance, et ses morts tombaient sans un
    arret."""
    st, band, clan = _two_bands(monkeypatch)
    tp._food_by_band(monkeypatch, {clan.id: ("vide", 5, 3)})
    play = tp._play(st)
    tp._run(play, 3)
    assert st.clock.paused and play.pause_why == ("famine", band.id) and play.hunger_dying == band.id, play.pause_why
    assert play.hunger_more == 1 and clan.id in play.hunger_told, ("le clan, dont les morts viennent dans 3 semaines, nommé", play.hunger_told)
    told = st.tick_count
    tp._resume(play)
    assert tp._run(play, 2) == 2 and not st.clock.paused, "déjà nommé : pas d'arrêt avant ses morts"
    clan.stock = 0.0
    tp._run(play, 3)
    assert clan.famine_tick >= st.tick_count - 1 and st.tick_count - told >= 3, (clan.famine_tick, st.tick_count, told)
    assert st.clock.paused and play.pause_why == ("famine", clan.id), ("ses premiers morts : l'arrêt", play.pause_why)
    assert play.hunger_dying == clan.id, "« la faim tue »"
    tp._resume(play)
    assert tp._run(play, 3) == 3 and not st.clock.paused, "une fois : pas à chaque semaine de morts"


def test_the_first_deaths_the_week_after_a_stop_are_said_by_it(monkeypatch):
    """Pas deux arrets a une semaine d'ecart : un arret nomme les bandes dont
    les premiers morts viennent la semaine d'apres ; ces morts-la n'arretent
    pas le temps de nouveau. La bulle de l'arret dont la cause meurt la
    semaine d'apres le dit (« premiers morts dans 1 sem. »), plus « la faim
    s'annonce »."""
    st, band, clan = _two_bands(monkeypatch)
    band.stock = 10_000.0
    tp._food_by_band(monkeypatch, {band.id: ("vide", 4, 1)})
    play = tp._play(st)
    tp._run(play, 3)
    assert st.clock.paused and play.pause_why == ("famine", band.id), play.pause_why
    tp._frames(play, 2)
    assert play.renderer.pause_soon and not play.renderer.pause_dying
    x, y, w, h = play.renderer.hud_hits["pause_tag"]
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: (x + w // 2, y + h // 2))
    tp._frames(play, 2)
    said = [line for _rect, lines in theme.tips_seen() for line in lines]
    assert any(s.startswith("Arrêt : premiers morts dans 1 sem.") for s in said), said
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: tp.FAR)
    tp._resume(play)
    band.stock = 0.0
    assert tp._run(play, 1) == 1
    assert band.famine_tick >= st.tick_count - 1, "ses morts ont commencé"
    assert not st.clock.paused, ("nommée la semaine d'avant : pas un second arrêt", play.pause_why)
    assert play.hunger_warned[band.id].get("dying")


def test_the_stop_leads_to_the_band_whose_deaths_come_next_week(monkeypatch):
    """Joue sur partie_an6 (l'an 6 sem. 49) : l'arret de l'annonce du clan
    de Nearsen (ses morts dans quatre semaines) nommait aussi le clan de
    Nemaemae, deja averti, dont les morts commencaient la semaine d'apres ;
    la bulle et le clic menaient a Nearsen, « la faim s'annonce ». La cause
    de l'arret est la bande dont les premiers morts viennent la semaine
    d'apres : « Arrêt : premiers morts dans 1 sem. », le clic y mene ; ses
    morts n'arretent pas le temps de nouveau, celles de l'autre, oui."""
    st, band, clan = _two_bands(monkeypatch)
    band.stock = 10_000.0
    say = {clan.id: ("vide", 6, 20), band.id: ("tient", 0, None)}
    tp._food_by_band(monkeypatch, say)
    play = tp._play(st)
    tp._run(play, 3)
    assert st.clock.paused and play.pause_why == ("famine", clan.id), play.pause_why
    tp._resume(play)
    # Des semaines plus tard : les morts du clan dans une semaine, la bande
    # du chef menacee a son tour (ses morts dans quatre).
    say[clan.id] = ("vide", 6, 1)
    say[band.id] = ("vide", 9, 4)
    tp._run(play, 3)
    assert st.clock.paused and play.pause_why == ("famine", clan.id), ("la cause : le clan, ses morts la semaine d'après", play.pause_why)
    assert band.id in play.hunger_told and play.hunger_more == 1, play.hunger_told
    tp._frames(play, 2)
    assert play.renderer.pause_soon, "« premiers morts dans 1 sem. »"
    assert play.hunger_warned[band.id].get("told") == st.tick_count and not play.hunger_warned[band.id].get("dying")


def test_a_pause_the_same_week_does_not_eat_the_hunger_stop(monkeypatch):
    """La meme famille (un arret promis perdu quand deux causes arrivent
    ensemble) : un ordre donne pendant la semaine la fait finir meme le temps
    arrete (sim.TickRunner : elle ne se defait plus) ; la faim qui s'annonce a
    cette fin de semaine etait dite « avertie » et la pause du joueur la
    taisait. Elle devient « Pause : faim »."""
    st, band, clan = _two_bands(monkeypatch)
    band.stock = 10_000.0
    tp._food_by_band(monkeypatch, {band.id: ("vide", 6, 20), clan.id: ("tient", 0, None)})
    play = tp._play(st)
    st.clock.paused = True
    play.pause_why = None
    play._week_done()
    assert play.pause_why == ("famine", band.id), ("la pause du joueur ne mange pas l'arrêt de la faim", play.pause_why)
    tp._frames(play, 2)
    assert play.renderer.hud_hits.get("pause_why") == "faim", play.renderer.hud_hits.get("pause_why")


def _two_menaced():
    """La vallee de l'hiver : la bande du chef et son clan, tous deux menaces
    (des morts prevues), la nouvelle « Disette » ecrite."""
    st, play, band, clan = _starving_next_to_the_chief()
    drain(situations._risks_steps(st, only=situations.WEEKLY_RISKS))
    band.stock = 0.0
    _fresh(st)
    drain(situations._risks_steps(st, only=situations.WEEKLY_RISKS))
    return st, play, band, clan


def test_the_disette_news_of_two_bands_fits_its_line(monkeypatch):
    """DEFAUT 2 : la nouvelle « Disette » de deux bandes, en bas a droite :
    une ligne qui tient sans « … », des donnees (« Disette : 2 bandes, −N
    en hiver »), a la largeur la plus etroite du bloc aussi ; le detail, bande
    par bande, dans la bulle. Le Journal garde sa ligne qui nomme chaque
    bande."""
    st, play, band, clan = _two_menaced()
    journal = [e.text for e in st.log.entries if e.text.startswith(situations.DISETTE_HEAD)]
    assert journal and journal[-1].count("−") >= 2, journal
    _frames(play, 3)
    toast = next(t for t in play.toasts if t.get("live") == "disette")
    assert toast["text"].startswith("Disette : 2 bandes, −"), toast["text"]
    dead = sum(int(p.get("dead") or 0) for _b, p in situations.disette_hits(st, st.viewer, lambda b: bands.provisions(st, b)))
    assert f"−{dead}" in toast["text"], (toast["text"], dead)
    for who in (band, clan):
        assert situations._name(st, who)[0].lower() in toast["tip"].lower(), ("le détail de chaque bande dans la bulle", toast["tip"])
    drawn = [lines for _r, t, lines in play.renderer.toast_rects if t is toast]
    assert drawn and not any(line.endswith("…") for line in drawn[0]), drawn
    # Le bloc le plus etroit (layout.toast_box : 220 px) : la forme la plus
    # courte tient.
    f = theme.font("petit")
    assert f.size(toast["forms"][-1])[0] <= 220 - 52 - 22, toast["forms"]


def test_a_cut_line_and_its_detail_are_two_sentences():
    """DEFAUT 2 (la bulle d'une nouvelle coupee : « −11 en hiver Le clan de
    Nemaemae : … ») : la ligne finit sa phrase avant le detail."""
    said = render.sentence_then("Disette : le clan de Nearsen, −11 en hiver", "Le clan de Nemaemae : vide dans 3 semaines.")
    assert said == "Disette : le clan de Nearsen, −11 en hiver. Le clan de Nemaemae : vide dans 3 semaines.", said
    assert render.sentence_then("Risque : le mal qui court.", "Il vient.") == "Risque : le mal qui court. Il vient."
    assert render.sentence_then("Une ligne", "") == "Une ligne"


def test_the_settings_say_the_first_deaths_of_each_band():
    """Les Reglages disent ce que le jeu fait : l'annonce (geste ou non,
    depuis le tour 8 quater : « Un geste qui sauve » ne disait plus vrai), une
    faim bien pire, les premiers morts de chaque bande, ou la semaine d'avant
    si un arret vient alors (HUNGER_TOLD_BEFORE)."""
    from src.kora import render_menu

    row = next(r for r in render_menu.PAUSE_ROWS if r[1] == "famine")
    assert "chaque bande" in row[3] and "premiers morts" in row[3] and "geste qui sauve" not in row[3], row
    assert partie.HUNGER_TOLD_BEFORE == 1
    assert "1 sem. avant" in row[3], ("un arrêt la semaine d'avant les dit : la ligne le dit", row)
