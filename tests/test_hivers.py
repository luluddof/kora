"""Les hivers (le testeur aveugle, 2026-12-08, tour 5) :
  - E : la bande mourait de faim sur son propre campement (Camper, Deposer
    185 vivres, puis l'hiver : 4 morts, 172 vivres au campement) ; la fiche
    conseillait "menez-la vers une terre plus riche", la prevision ne
    comptait pas le campement. Une bande mange la reserve du lieu de son
    peuple ou elle est quand la sienne est vide (sites.larder), tous les
    peuples ; la prevision la compte et la fiche le dit.
  - F : chaque hiver tuait le quart du peuple sans que le joueur voie quoi
    faire ; "hivernez sur une terre plus riche" quand aucune n'etait a portee.
    La fiche et l'alerte disent la vraie cause (la reserve pleine au maximum,
    l'hiver plus long qu'elle ; trop de bouches pour ces lieux) et des
    conseils vrais pour CETTE bande (situations.winter_tips).
"""
import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from src.kora import bands, sites, tech
from src.kora.clock import Clock
from src.kora.gamestate import GameState
from src.kora.sim import collect_food
from src.kora.types import Band, Order, OrderKind, Season, Terrain, Tribe
from src.kora.world import make_filled_world, offset_to_axial


def _state(known=("huttes",), stock=0.0, pop=40, player=True):
    world = make_filled_world(40, 20, Terrain.PLAINE)
    pos = offset_to_axial(20, 10)
    band = Band(1, 1, pos, pop, stock)
    tribe = Tribe(1, "t", 20, player, knowledge=set(tech.START_KNOWLEDGE) | set(known))
    st = GameState(world=world, clock=Clock(), tribes={1: tribe}, bands={1: band})
    world.fill_season(st.clock.season())
    return st, band


def _winter(st, band):
    st.clock.week = 45
    st.world.fill_season(Season.HIVER)
    for h in st.world.hexes_in_radius(band.position, 3):
        st.world.set_exhaustion(h, 0.5)


def test_a_band_eats_its_camp_reserve_before_it_starves():
    """Essai 1 du testeur, images 0205, 0212, 0213 : 0 vivre, 172 au
    campement, "la faim tue". Le joueur ET l'IA : la meme regle."""
    for player in (True, False):
        st, band = _state(player=player)
        camp = sites.make_camp(st, 1)
        camp.store = 300.0
        _winter(st, band)
        found = bands.forage_now(st, band)
        assert found < band.population
        collect_food(st)
        assert band.population == 40 and not band.famine_dead, (player, band.famine_dead)
        assert abs(camp.store - (300.0 - (40 - found))) < 1.0, (camp.store, found)


def test_a_band_starves_only_once_the_camp_is_empty_too():
    st, band = _state()
    camp = sites.make_camp(st, 1)
    camp.store = 5.0
    _winter(st, band)
    collect_food(st)
    assert camp.store == 0.0 and band.population < 40


def test_two_bands_on_one_camp_each_count_their_share():
    """En jouant (2026-12-08, l'an 6 de sa partie) : la bande d'Ilta et le
    clan de Diar sur le meme campement disaient chacun "(et 230 au
    campement)" : deux previsions comptaient les memes vivres ; au prorata
    des bouches, le clan disait ensuite "il manquera 20" alors que la bande,
    qui avait de quoi, n'y toucherait pas. Chacune compte ce que les autres
    n'y prendront pas (bands.larder_share) ; ensemble, jamais plus que le
    campement. LES PARTS FONT LE TOUT (2026-12-12, tour 8 ter, le testeur B :
    « ce que les autres laissent » donnait a chacune tout le reste, et deux
    moities d'une bande scindee sur place passaient l'hiver sur le meme
    reste) : au prorata de ce qui manque a chacune ; celle a qui rien ne
    manque n'en compte rien."""
    st, band = _state(pop=30)
    clan = Band(2, 1, band.position, 10, 0.0)
    st.bands[2] = clan
    camp = sites.make_camp(st, 1)
    camp.store = 200.0
    _winter(st, band)

    def short_alone(b):
        dry = bands._provisions(st, b, dry=True)
        return dry["short"] if dry["out"] is not None else 0

    # La bande a de quoi passer l'hiver : elle n'y touchera pas ; le clan
    # compte tout le campement, la bande rien (pas ce que le clan y laisse :
    # compte deux fois).
    band.stock = bands.stock_max(band, st)
    assert short_alone(band) == 0 and 0 < short_alone(clan) < 200
    one, two = bands.forecast(st, band), bands.forecast(st, clan)
    assert two["larder"] == 200 and one["larder"] == 0, (one["larder"], two["larder"])
    assert one["larder_all"] == two["larder_all"] == 200 and one["larder_mates"] == two["larder_mates"] == 1
    assert two["out"] is None, "le clan passe l'hiver : la bande lui laisse le campement"
    assert one["out"] is None and "campement" not in situations.low_words(one), situations.low_words(one)
    # Le plus bas dit le campement compris, et QUI D'AUTRE y mange (2026-12-12,
    # tour 8 quater, le testeur A : « sa part de la cache comprise », qui
    # d'autre a une part ?) : la ligne qui suit le nomme.
    assert situations.low_words(two).endswith("campement compris"), situations.low_words(two)
    assert "y mange aussi" in situations.sharers_line(st, two), situations.sharers_line(st, two)
    # Toutes les deux sans vivres : pas assez pour les deux ; le manque se
    # partage, et les deux parts font le campement.
    band.stock = 0.0
    one, two = bands.forecast(st, band), bands.forecast(st, clan)
    assert short_alone(band) + short_alone(clan) > 200
    assert abs(one["larder"] + two["larder"] - 200) <= 1 and one["larder"] > two["larder"] > 0, (one["larder"], two["larder"])
    # Seule sur le campement : tout.
    del st.bands[2]
    alone = bands.forecast(st, band)
    assert alone["larder"] == 200 and alone["larder_mates"] == 0, alone


def test_a_band_off_its_camp_does_not_eat_it():
    st, band = _state()
    camp = sites.make_camp(st, 1)
    camp.store = 300.0
    band.position = offset_to_axial(30, 10)
    band.fu = band.fv = -1
    _winter(st, band)
    collect_food(st)
    assert camp.store == 300.0 and band.population < 40


# --- ce que l'ecran en dit, et si c'est vrai (le jeu entier) ------------------------------

import pygame  # noqa: E402
import pytest

from src.kora import learning, objectifs, orders, render, situations, sim  # noqa: E402
from src.kora.sim import hex_inspect, inspect_lines  # noqa: E402
from src.kora.types import stay_order  # noqa: E402
from src.kora.world import local_winter_weeks  # noqa: E402
from test_corrections_testeur import _frames  # noqa: E402
from test_nombres import _autumn, _grown, _no_events, _shown, _slot_rows, _stay, _two_lands  # noqa: E402

# La planete n'est qu'un fond pour ces essais (conftest._planete_simple).
pytestmark = pytest.mark.planete_simple


def _said(st, band) -> str:
    """Tout ce que l'ecran dit des vivres de la bande : la jauge, la fiche et
    sa bulle, la bulle de son conseil (sa pastille : le conseil en entier,
    et les autres gestes), l'alerte et sa bulle, la barre, le risque du
    bandeau, la fiche de la case."""
    view = objectifs.band_food(st, band)
    alert = next((a for a in objectifs.alertes(st) if a["key"] == f"faim:{band.id}"), None)
    hover = inspect_lines(hex_inspect(st, band.position))
    return " | ".join([
        *_shown(st, band).values(), view["line"], view["tip"], " ".join(t for t, _tone in view["advice_rows"]), alert["tip"] if alert else "",
        situations.disette_shown(st, st.viewer), *hover,
    ])


def test_the_forecast_counts_the_camp_and_comes_true(monkeypatch):
    """Essai 1 du testeur (0205, 0212) : Camper, Deposer 185 vivres, et la
    fiche disait "epuises dans 3 semaines" sans compter le campement. La
    prevision compte ce qu'elle mangera du campement (bands.provisions
    "larder"), le dit (la fiche : "Au campement : ..."), et le vide qu'elle
    annonce arrive a la semaine dite."""
    st, play, band = _autumn()
    _no_events(monkeypatch, st)
    st.tribes[st.viewer].knowledge.add("huttes")
    tech.invalidate()
    alone = bands.forecast(st, band)
    camp = sites.make_camp(st, band.id)
    assert camp is not None
    camp.store = 200.0
    prov = bands.provisions(st, band)
    assert prov["larder"] == 200 and prov["larder_kind"] == "camp", prov
    # Seule, sa reserve tombe a zero en plein hiver ; avec le campement, elle
    # passe l'hiver, et la fiche le dit.
    assert alone["out"] is not None and prov["out"] is None and prov["larder_used"] >= 1, (alone["out"], prov)
    st.__dict__.pop("_objectifs", None)
    view = objectifs.band_food(st, band)
    assert "+200 au campement" in view["tip"], view["tip"]
    assert "campement" in view["line"] and "passe l'hiver" in view["note"], view
    # Et cela se realise : pas de faim, et le plus bas est celui annonce.
    low, opened = None, False
    for k in range(1, prov["low_at"] + 3):
        _stay(st)
        sim.tick(st)
        assert sim.band_hunger(st, band) != "famine", (k, band.stock, camp.store)
        # Le campement ne se mange qu'une fois sa reserve vide (il ne perd
        # avant que ce qui se gate : sites.CAMP_ROT par semaine).
        opened = opened or band.stock <= 0.01
        if not opened:
            assert camp.store >= 200.0 * (1 - sites.CAMP_ROT) ** k - 0.5, (k, band.stock, camp.store)
        total = band.stock + camp.store
        low = total if low is None else min(low, total)
    assert opened and abs(low - prov["low"]) <= max(10, 0.3 * prov["low"]), (low, prov["low"])


def _forget(st) -> None:
    """Les memos de l'ecran : la prochaine image les refait."""
    from src.kora.gamestate import SCREEN_MEMOS
    for memo in SCREEN_MEMOS:
        st.__dict__.pop(memo, None)


def _learn_or_not(st, tech_id: str, weeks: int):
    """Deux copies de la partie, l'une etudie tech_id, l'autre n'etudie rien,
    jouees weeks semaines, les bandes du joueur restant ou elles sont."""
    import copy
    out = []
    for study in (tech_id, None):
        other = copy.deepcopy(st)
        _forget(other)
        other.tribes[other.viewer].learning = study
        tech.invalidate()
        for _ in range(weeks):
            _stay(other)
            sim.tick(other)
        out.append(other)
    tech.invalidate()
    return out


def test_a_full_reserve_says_why_it_does_not_last_and_what_helps():
    """Le testeur : chaque hiver tuait le quart du peuple, et la fiche disait
    "a la limite", "hivernez sur une terre plus riche". La cause (la reserve
    pleine au maximum, 10 semaines par personne, pour un hiver de 12 ou 13)
    n'etait ecrite que dans l'arbre, sur Fumage et sechage."""
    st, play, band = _autumn()
    # Les bouches qu'elle avait en hiver (2026-12-21, les ages : elle n'en
    # gagne plus une sur dix d'ici le printemps).
    _grown(band, 46)
    band.stock = bands.stock_max(band, st)
    st.__dict__.pop("_objectifs", None)
    st.__dict__.pop("_screen_view", None)
    prov = bands.provisions(st, band)
    weeks = local_winter_weeks(st.world, band.position)
    assert weeks > 10 and bands.food_verdict(prov) in ("vide", "juste"), prov
    said = _said(st, band)
    # Son plafond, en vivres comme la jauge ; jamais "Reserve pleine" quand
    # elle ne l'est pas (2026-12-10, tour 7, le testeur).
    cause = f"Sa réserve tient au plus {prov['cap']} vivres, 10 semaines de vivres ; l'hiver ici en dure {weeks}"
    # La bulle dit le compte (2026-12-11, tour 8 bis : la reserve, moins ce
    # qui manque a la collecte, moins ce que la reserve pleine perd, fait le
    # manque annonce) ; la fiche, le plafond et l'hiver.
    assert cause in said and ("perdus faute de place" in said or "(réserve trop petite)" in said), said
    assert "plus riche" not in said and "emplissez" not in said, said
    # Fumage ne s'etudie pas encore (un hiver a traverser) : pas conseille
    # (avant ce tour : "Apprenez Fumage et sechage" quand meme).
    assert learning.status(st, st.viewer, "fumage") == "attente"
    assert "Fumage" not in said, said
    # Un hiver traverse : il s'etudie. Conseille avec ce qu'il garderait VRAIMENT
    # (la reserve deja pleine ne perd que prov["spill"] d'ici le manque, pas 4
    # semaines de plus), apres scinder puisqu'il ne suffit pas seul.
    st.tribes[st.viewer].practice["hivers"] = 1
    tech.invalidate()
    assert learning.status(st, st.viewer, "fumage") == "disponible"
    # Mais son etude finirait apres le manque : rien pour cet hiver ; dit pour
    # les suivants, sans promettre de vivres.
    assert learning.weeks_left(st, st.viewer, "fumage") >= prov["out"], prov
    _forget(st)
    said = _said(st, band)
    assert "apprenez Fumage et séchage (Savoirs) pour les hivers suivants" in said, said
    assert "trop tard pour celui-ci" in said and "vivres de plus pour l'hiver" not in said, said
    # LE CAS DE SA PARTIE (an 4, semaine 25, joue le 2026-12-08 : 24 semaines
    # d'etude, le manque dans 31, l'hiver dans 18) : l'etude finit AVANT le
    # manque mais APRES que la reserve a fini de deborder. Avant : "environ
    # 145 vivres de plus pour l'hiver" ; c'etait faux (le jeu le montre).
    last = max(k for k, _lost in prov["spill_weeks"])
    rate = learning.learn_rate(st, st.viewer, "fumage")
    st.tribes[st.viewer].progress["fumage"] = tech.TECHS["fumage"].cost - rate * (last + 0.5)
    tech.invalidate()
    assert last < learning.weeks_left(st, st.viewer, "fumage") < prov["out"], prov
    _forget(st)
    said = _said(st, band)
    assert "trop tard pour celui-ci" in said and "vivres de plus pour l'hiver" not in said, said
    with_it, without = _learn_or_not(st, "fumage", prov["out"] + 4)
    assert "fumage" in with_it.tribes[st.viewer].knowledge
    assert with_it.bands[band.id].population == without.bands[band.id].population, "Fumage a servi"
    # Presque appris : conseille, avec ce qu'il garde VRAIMENT (ce qui deborde
    # apres la fin de l'etude) ; et le jeu le confirme.
    st.tribes[st.viewer].progress["fumage"] = tech.TECHS["fumage"].cost - 1
    tech.invalidate()
    study = learning.weeks_left(st, st.viewer, "fumage")
    assert study < prov["out"]
    _forget(st)
    said = _said(st, band)
    gain = round(sum(lost for k, lost in prov["spill_weeks"] if k > study))
    assert 1 <= gain <= prov["spill"] < prov["short"], prov
    tip = f"apprenez Fumage et séchage (Savoirs) : 14 semaines de réserve par personne, environ {gain} vivres de plus pour l'hiver"
    assert tip in said, said
    with_it, without = _learn_or_not(st, "fumage", prov["winter_in"])
    kept = with_it.bands[band.id].stock - without.bands[band.id].stock
    assert abs(kept - gain) <= max(5.0, 0.1 * gain), (kept, gain)
    alert = situations.winter_tips(st, band, bands.provisions(st, band))
    assert alert[0].startswith("scindez") and tip in alert[1:], alert
    # La place fixe de la fiche garde ses deux lignes.
    fiche = _shown(st, band)["fiche"]
    assert _slot_rows(fiche) <= render.SLOT_ROWS, fiche
    # Fumage appris : 14 semaines, et plus de conseil de l'apprendre.
    st.tribes[st.viewer].knowledge.add("fumage")
    tech.invalidate()
    band.stock = bands.stock_max(band, st)
    _forget(st)
    prov = bands.provisions(st, band)
    if bands.food_verdict(prov) in ("vide", "juste"):
        said = _said(st, band)
        assert "Fumage" not in said and "(14 semaines de vivres par personne)" in said, said


def test_no_land_is_advised_when_none_is_in_reach():
    """Toute la steppe a la ronde (l'hiver n'y nourrit pas, il dure 12
    semaines ou plus partout) : aucune terre ou passer l'hiver n'est a
    portee, et rien ne la conseille."""
    from src.kora import population
    from src.kora.world import World, offset_to_axial
    from test_corrections_testeur import _play
    grid = [[Terrain.STEPPE for _c in range(40)] for _ in range(24)]
    st, play = _play(World(grid, wrap_x=True))
    band = st.bands[next(b.id for b in st.bands.values() if b.tribe_id == st.viewer)]
    band.position = offset_to_axial(15, 12)
    band.fu = band.fv = -1
    for _ in range(80):
        if st.world.hex_season(band.position) is Season.AUTOMNE:
            break
        _stay(st)
        band.stock = bands.stock_max(band, st)
        sim.tick(st)
    if band.population > 30:
        population.kill(band, band.population - 30, population.FAMINE_WEIGHTS)
    band.stock = 150.0
    st.__dict__.pop("_objectifs", None)
    prov = bands.provisions(st, band)
    assert bands.food_verdict(prov) == "vide", prov
    said = _said(st, band)
    assert "menez-" not in said.lower() and "plus riche" not in said and "plus douce" not in said, said
    assert situations.better_land(st, band, prov) is None
    fiche = _shown(st, band)["fiche"]
    assert _slot_rows(fiche) <= render.SLOT_ROWS, fiche


def test_a_land_in_reach_is_named_and_the_advice_comes_true(monkeypatch):
    """La steppe a l'ouest, la jungle (l'hiver y nourrit) a cinq lieues a
    l'est : la fiche nomme la terre (ou, a combien) ; suivi, le conseil la
    fait passer l'hiver. Et le risque de la semaine du monde ne lit pas ce
    que l'ecran a cherche (la memoire de better_land)."""
    st, play, band = _two_lands()
    _no_events(monkeypatch, st)
    prov = bands.provisions(st, band)
    # Ce que voit le joueur d'abord : une terre nommee (avant ce tour : "Changez
    # de terre pour une plus riche", sans dire laquelle).
    said = _said(st, band)
    assert "menez-la au repère (" in said.lower() and " lieues à l'est" in said, said
    land = situations.better_land(st, band, prov)
    assert land is not None and land["cap"] == "à l'est", land
    assert f"menez-la au repère ({land['lieues']} lieues à l'est" in said.lower(), said
    # Son repere est sur la carte (render.draw_advice_marks) : le lieu du conseil.
    tip = situations.plan_of(st, band)[0]
    assert tip["kind"] == "lieu" and tip["marks"][0]["hex"] == land["hex"], tip
    # Le monde ne relit pas la memoire de l'ecran (le plan d'hiver).
    st.__dict__["_risk_pending"] = True
    try:
        clean = situations._risk_disette(None, st, st.viewer)
        for tid, (exact, coarse, plan) in list(st.__dict__.get("_winter_plan", {}).items()):
            fake = {bid: [{**t, "text": t["text"] + " (99 lieues)"} for t in tips] for bid, tips in plan.items()}
            st.__dict__["_winter_plan"][tid] = (exact, coarse, fake)
        assert situations._risk_disette(None, st, st.viewer) == clean
        assert "99 lieues" not in clean
    finally:
        st.__dict__.pop("_risk_pending", None)
    # Le conseil suivi : elle passe l'hiver, sans mort prevu. La terre est
    # « juste » (a la limite) et, depuis le 2026-12-21, naitre et mourir se
    # tirent au hasard : une bouche de plus que prevu coute deux ou trois
    # morts (8 hasards sur 60 ; 52 sans aucun). Rester en tue une vingtaine.
    staying = bands.forecast(st, band)["dead"]
    assert bands.set_goto(st, band.id, land["hex"])
    assert bands.forecast(st, band)["dead"] == 0
    for _ in range(40):
        if not band.path:
            band.order = stay_order()
        sim.tick(st)
    # Ceux que la faim prend : les morts, et les partis (2026-12-21).
    lost = sum(sum(row[1:]) for row in band.famine_dead)
    assert lost <= 3 and staying >= 15, (lost, staying)


def test_mid_week_the_token_the_card_the_hover_and_the_tribe_say_the_same_people(monkeypatch):
    """Image 0106 du testeur : 65 sur le jeton, 75 sur la fiche, au milieu
    d'une semaine de famine (les morts de la semaine deja sur le jeton). Au
    milieu d'une semaine, le jeton, la fiche, la fiche de la case et la liste
    de Tribu disent le nombre d'entre deux semaines (render.shown_people)."""
    from src.kora import render_panels
    drawn, real = [], render.Renderer._outlined_text
    rows, real_row = [], render_panels._text

    def spy(self, font, text, *args, **kwargs):
        if font is self.tiny and text.isdigit():
            drawn.append(text)
        return real(self, font, text, *args, **kwargs)

    def spy_row(r, font, text, *args, **kwargs):
        if isinstance(text, str) and text.isdigit():
            rows.append(text)
        return real_row(r, font, text, *args, **kwargs)

    # En figures (2026-12-22) : le nombre est sur une plaque (figures.etiquette).
    from src.kora import figures
    plate = figures.etiquette
    monkeypatch.setattr(figures, "etiquette", lambda number, *args, **kwargs: (drawn.append(number), plate(number, *args, **kwargs))[1])
    monkeypatch.setattr(render.Renderer, "_outlined_text", spy)
    monkeypatch.setattr(render_panels, "_text", spy_row)
    st, play, band = _autumn()
    _no_events(monkeypatch, st)
    for _ in range(30):
        if st.world.hex_season(band.position) is Season.HIVER:
            break
        _stay(st)
        sim.tick(st)
    band.stock = 0.0
    play.side_panel = "tribu"
    monkeypatch.setattr(play.runner, "budget", lambda dt, spent=None: 0.0)
    st.clock.set_speed(5)
    st.clock.paused = False
    start, mid, fooled = st.tick_count, 0, 0
    while st.tick_count < start + 4:
        band.stock = 0.0
        drawn.clear()
        rows.clear()
        _frames(play)
        _stay(st)
        # La souris sur la bande : la fiche de la case, a chaque image (avant
        # ce tour, la partie lisait sim.hex_inspect : les gens de l'instant).
        hover = getattr(render, "shown_inspect", sim.hex_inspect)(st, band.position)
        if not play.runner.in_step:
            continue
        mid += 1
        card = render.card_view(st, band)[0]["population"]
        if band.population != card:
            fooled += 1
        assert str(card) in drawn, ("le jeton", card, band.population, drawn)
        assert str(card) in rows, ("Tribu", card, band.population, rows)
        assert f"Vous  ·  {card}" in inspect_lines(hover), ("la case", card, inspect_lines(hover))
    assert mid > 20 and fooled > 0, (mid, fooled)
    pygame.mouse.set_pos((0, 0))


def test_reunir_leaves_a_band_on_its_way_and_says_why():
    """Essai 1 du testeur : un clan envoye a 5 semaines, puis Reunir sur la
    bande du chef : le clan avale, son ordre perdu sans un mot. Reunir prend
    les bandes proches qui ne marchent pas sur leur propre ordre ; l'aide au
    survol dit qui reste a part, et pourquoi."""
    from src.kora import chiefs
    from src.kora.bands import merge_bands
    world = make_filled_world(40, 24, Terrain.PLAINE, wrap_x=True)
    tribe = Tribe(1, "Kora", 40, True, knowledge=set(tech.START_KNOWLEDGE))
    pos = offset_to_axial(20, 12)
    st = GameState(
        world=world, clock=Clock(), tribes={1: tribe},
        bands={1: Band(1, 1, pos, 40, 100.0), 2: Band(2, 1, pos, 30, 100.0, loyalty=50.0), 3: Band(3, 1, pos, 10, 100.0, loyalty=90.0)},
        next_band_id=10,
    )
    chiefs.ensure(st)
    tribe.chief_band = 1
    assert bands.set_goto(st, 2, offset_to_axial(32, 12))
    path = list(st.bands[2].path)
    hint = orders.merge_hint(st, st.bands[1])
    assert "reste à part : en marche, il garde son ordre, arrivée dans" in hint, hint
    assert orders.band_actions(st, 1)["merge"] == "", "le clan 3, à l'arrêt, se réunit encore"
    merge_bands(st, 1)
    assert 2 in st.bands and st.bands[2].population == 30 and st.bands[2].path == path
    assert st.bands[1].population == 50 and 3 not in st.bands
    # Seul le clan en marche reste proche : Reunir dit pourquoi il ne fait rien.
    assert orders.band_actions(st, 1)["merge"].endswith("est en marche : il garde son ordre")
    # Un clan qui marche VERS elle (Rejoindre) n'est pas "a part" : il vient.
    st.bands[2].order = Order(OrderKind.MARCH_TO_BAND, target_band_id=1)
    assert not bands.on_its_way(st.bands[2], {1})
    assert "reste à part" not in orders.merge_hint(st, st.bands[1])


def _steppe(stock: float = 150.0):
    """Toute la steppe a la ronde (l'hiver n'y nourrit pas), l'automne, trente
    bouches et `stock` vivres."""
    from src.kora import population
    from src.kora.world import World
    from test_corrections_testeur import _play
    grid = [[Terrain.STEPPE for _c in range(40)] for _ in range(24)]
    st, play = _play(World(grid, wrap_x=True))
    band = st.bands[next(b.id for b in st.bands.values() if b.tribe_id == st.viewer)]
    band.position = offset_to_axial(15, 12)
    band.fu = band.fv = -1
    for _ in range(80):
        if st.world.hex_season(band.position) is Season.AUTOMNE:
            break
        _stay(st)
        band.stock = bands.stock_max(band, st)
        sim.tick(st)
    if band.population > 30:
        population.kill(band, band.population - 30, population.FAMINE_WEIGHTS)
    band.stock = stock
    st.__dict__.pop("_objectifs", None)
    return st, play, band


def test_a_cache_of_her_people_in_reach_is_named_and_the_advice_comes_true(monkeypatch):
    """En jouant (an 7 de l'essai 1) : un orage fait fuir la bande du chef ;
    son campement reste en cache, 329 vivres, a quelques lieues ; rien ne le
    disait. La cache de son peuple, a portee, est conseillee d'abord, avec
    ses vivres ; suivi, le conseil la fait passer l'hiver (elle y mange la
    cache quand ses vivres sont finis : sites.larder)."""
    from src.kora.sites import Site
    st, play, band = _steppe()
    _no_events(monkeypatch, st)
    here = offset_to_axial(18, 12)
    cache = Site(900, "cache", band.tribe_id, here, founded=st.tick_count, visited=st.tick_count)
    cache.store = 900.0
    st.sites[cache.id] = cache
    prov = bands.provisions(st, band)
    assert bands.food_verdict(prov) == "vide", prov
    said = _said(st, band)
    assert "ramenez-la à la cache de votre peuple" in said.lower(), said
    land = situations.better_land(st, band, prov)
    assert land is not None and land["site"] == "cache" and land["hex"] == here, land
    assert f"ramenez-la à la cache de votre peuple, au repère ({land['lieues']} lieues" in said.lower(), said
    assert f"; {land['store']} vivres)" in said, said
    assert bands.set_goto(st, band.id, here)
    for _ in range(40):
        if not band.path:
            band.order = stay_order()
        sim.tick(st)
        assert sim.band_hunger(st, band) != "famine", (band.stock, cache.store)
    assert cache.store < 900.0 * (1 - sites.CACHE_ROT) ** 40, "elle a mange la cache"


def test_the_advice_marker_stays_while_its_land_still_works(monkeypatch):
    """2026-12-11, tour 8 bis (le testeur B : le rond du conseil a glisse de
    deux lieux entre la semaine 12 et la semaine 14, la bande immobile ;
    l'epuisement des lieux change un peu chaque semaine, et l'ordre des terres
    les moins maigres avec lui). Le plan refait essaie d'abord le lieu de son
    conseil d'avant (situations._old_aims) : s'il vaut encore, le repere ne
    bouge pas."""
    st, play, band = _two_lands()
    _no_events(monkeypatch, st)
    prov = bands.provisions(st, band)
    tid = band.tribe_id
    # Sans plan d'avant : la terre la moins maigre, la plus proche.
    st.__dict__.get("_winter_plan", {}).pop(tid, None)
    plan = situations.drain(situations.plan_steps(st, tid, steady=True))
    tip = plan[band.id][0]
    assert tip["kind"] == "lieu", tip
    first = tip["marks"][0]["hex"]
    # Une autre terre qui vaut aussi (loin de la premiere).
    other = situations.drain(situations._land_search_steps(st, band, prov, [first]))
    assert other is not None and other["hex"] != first
    kept = situations.drain(situations._land_search_steps(st, band, prov, (), (other["hex"],)))
    assert kept is not None and kept["hex"] == other["hex"], "le lieu d'avant, essayé d'abord"
    # Le plan d'avant l'envoyait a l'autre terre : le plan refait la garde.
    exact, coarse, old = st.__dict__["_winter_plan"][tid]
    moved = {**tip, "marks": [{**tip["marks"][0], "hex": other["hex"]}]}
    st.__dict__["_winter_plan"][tid] = (exact, coarse, {**old, band.id: [moved]})
    plan = situations.drain(situations.plan_steps(st, tid, steady=True))
    assert plan[band.id][0]["marks"][0]["hex"] == other["hex"], "le repère ne bouge pas tant qu'il vaut"
    # La nouvelle du monde (situations._risks_steps) fait son plan sans lire
    # celui que l'ecran a garde : la partie ne depend pas de l'ecran.
    st.__dict__["_winter_plan"][tid] = (exact, coarse, {**old, band.id: [moved]})
    plan = situations.drain(situations.plan_steps(st, tid))
    assert plan[band.id][0]["marks"][0]["hex"] == first, "le monde : la terre de son propre plan"
