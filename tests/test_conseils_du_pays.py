"""LES CONSEILS ET LES PHRASES DU PAYS (2026-12-25, le deuxieme joueur neuf de
l'influence) : il a suivi « envoyez-le vivre plus loin », et le clan est parti
dans l'annee ; il a clique sur « Scinder : une moitié au repère », et la carte a
seulement glisse. Un conseil mene a quelque chose de bon, un geste fait ce qu'il
dit, un prix se dit avant."""

import os
import re

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest

from src.kora import bands, chiefs, influence, influence_dite, objectifs, points, render_fiche, sim, situations, terres, theme, villages
from src.kora.places import Site
from src.kora.types import Terrain
from src.kora.vision import recompute_vision
from src.kora.world import offset_to_axial
from test_influence import HOME, _live, _riviere, _state
from test_terres import _clan, _ici, _two

# La planete n'est qu'un fond pour ces essais (conftest._planete_simple).
pytestmark = pytest.mark.planete_simple


def _pays(clan_at=(33, 20), gens=60, **more):
    """Un village, son chef, et un clan tout pres ; le pays connu alentour."""
    st, band = _state(village=True, gens=150, **more)
    st.tick_count = 52 * 12
    clan = _clan(st, 2, clan_at, gens=gens)
    clan.loyalty = 70.0
    st.tribes[1].chief_band, st.tribes[1].prestige = band.id, 100
    chiefs.ensure(st)
    band.leader.traits, clan.leader.traits = ("genereux",), ("genereux",)
    st.tribes[1].knowledge.add("chefferie")
    _live(st, 12)
    recompute_vision(st)
    st.vision.explored |= set(st.world.hexes_in_radius(offset_to_axial(*HOME), 18))
    return st, band, clan


def _mois(st, months):
    for _ in range(months):
        _live(st, 1)
        chiefs.monthly(st)
        for b in st.bands.values():
            b.stock = 100000.0


def _lieues(st, h, *others):
    at = points.center(h)
    return min(points.length(st.world, at, points.point_of(st.world, b)) for b in others) / points.FINE


# --- agrandir le pays sans perdre le clan ---------------------------------------------------


def test_the_advice_to_send_a_clan_away_keeps_the_clan_and_grows_the_country():
    """« Envoyez Nera vivre plus loin (un an) » : ni ou, ni le prix ; a deux
    semaines du village, le clan part. Le conseil suivi : il reste, et le pays
    grandit plus que sans lui."""
    st, band, clan = _pays()
    first = influence_dite.gestes(st)[0]
    said = re.fullmatch(r"envoyez Nera à (\d) lieues (au|à l').*\((\d) sem\.(, attachement \d+ → \d+)?\)", first["text"])
    assert said, first["text"]
    (mark,), spot = first["tip"]["marks"], first["tip"]["marks"][0]["hex"]
    assert first["tip"]["kind"] == "lieu" and mark["who"] == clan.id and int(said[3]) == mark["weeks"]
    assert _lieues(st, spot, band) >= influence_dite.ECART - 0.01, "ses terres sont à lui"
    assert _lieues(st, spot, band) <= villages.NEAR + 0.5, "à portée du village"
    assert influence.part_au_point(st.world, points.center(spot), 1) < influence.ZONE_MIN, "une terre neuve"
    other, _b, _c = _pays()
    clan.position = spot
    clan.fu = clan.fv = -1
    _mois(st, 24), _mois(other, 24)
    assert clan.tribe_id == 1 and clan.loyalty >= chiefs.FAITHFUL and chiefs.departure_months(st, clan) is None, clan.loyalty
    assert terres.surface(st, 1) > terres.surface(other, 1) + 3


def test_no_place_no_advice():
    """Rien de connu, ou un clan de plus qui detacherait les autres (« Beaucoup
    de clans » : -2 a chacun) : le geste ne se dit pas."""
    st, _band, clan = _pays()
    st.vision.explored = {clan.position}
    assert [g for g in influence_dite.gestes(st) if g["tip"]] == []
    st, _band, _clan2 = _pays()
    kinds = {g["tip"]["kind"] for g in influence_dite.gestes(st) if g["tip"]}
    assert kinds == {"lieu", "scinder"}
    for k in range(3):
        _clan(st, 3 + k, (33, 19 - k), gens=20, name=f"N{k}").loyalty = 70.0
    st.__dict__.pop("_grandir")
    others = [b for b in st.bands.values() if chiefs.gains_autonomy(st, b)]
    for prestige in range(100, 200):
        st.tribes[1].prestige = prestige
        if any(chiefs.FAITHFUL <= chiefs.steady(st, b) < chiefs.FAITHFUL + chiefs.CLAN_COST for b in others):
            break
    else:
        pytest.fail("aucun clan au bord de la fidelite")
    assert "scinder" not in {g["tip"]["kind"] for g in influence_dite.gestes(st) if g["tip"]}


def test_a_place_too_far_says_its_price_before_the_order():
    """La bulle du lieu ne disait que « 2 sem. » et « passe l'hiver là-bas »."""
    st, band, clan = _pays()
    far, near = offset_to_axial(HOME[0] + 14, 20), offset_to_axial(HOME[0] + 5, 20)
    said, rule = objectifs.far_lines(st, clan, far)
    got = re.fullmatch(r"Trop loin (?:de |d')\S+ : attachement 70 → (\d+), départ en (\d+) mois", said)
    assert got, said
    assert "8 lieues" in rule and "90" in rule and "54" in rule
    assert objectifs.far_lines(st, clan, near) == ("", "") and objectifs.far_lines(st, band, far) == ("", "")
    # Les nombres sont ceux de la regle : on l'y envoie, et on compte les mois.
    clan.position = far
    clan.fu = clan.fv = -1
    months = 0
    while clan.tribe_id == 1 and months < 40:
        _mois(st, 1)
        months += 1
    assert abs(months - int(got[2])) <= 1, (months, said)


def test_a_nomad_clan_too_far_from_the_chief_will_not_obey():
    st, band = _state(gens=80)
    clan = _clan(st, 2, (33, 20), gens=100)
    clan.loyalty, st.tribes[1].chief_band, st.tribes[1].prestige = 60.0, band.id, 0
    chiefs.ensure(st)
    band.leader.traits, clan.leader.traits = (), ("ambitieux",)
    _live(st, 6)
    recompute_vision(st)
    assert objectifs.far_lines(st, clan, offset_to_axial(35, 20)) == ("", "")
    said, rule = objectifs.far_lines(st, clan, offset_to_axial(66, 20))
    assert re.fullmatch(r"Trop loin du chef : attachement 60 → \d+, il n'obéira plus", said), said
    assert rule == "", "aucun village : rien a dire de lui"


def test_the_card_of_a_clan_that_leaves_says_where_it_lives():
    """« Vit hors de vos villages depuis 12 ans » pour un clan scinde ce mois-ci."""
    st, _band, clan = _pays(clan_at=(44, 20))
    st.tick_count += 52 * 12
    clan.born = st.tick_count - 4
    assert re.fullmatch(r"à 14 lieues d.+", chiefs.apart_words(st, clan))
    label = next(name for name, _v in chiefs.loyalty_parts(st, clan) if name.startswith("À l'écart du village"))
    assert " an" not in label, label
    clan.born = -1
    assert any(re.match(r"À l'écart du village \(\d+ ans, ", name) for name, _v in chiefs.loyalty_parts(st, clan))


# --- ce qui compte -------------------------------------------------------------------------


def test_time_and_ground_count_more_than_people():
    """COMPTE_D_ABORD dit la regle : si elle change, il change."""
    def size(gens, terrain, months):
        st, _band = _state(gens=gens, terrain=terrain)
        _live(st, months)
        return terres.surface(st, 1)
    two, five = size(60, Terrain.PLAINE, 24), size(60, Terrain.PLAINE, 60)
    assert two >= 0.85 * five and size(60, Terrain.PLAINE, 6) < 0.6 * five, "deux ans"
    assert 1.7 < size(30, Terrain.VALLEE, 24) / size(30, Terrain.COLLINE, 24) < 2.6, "une vallée vaut deux collines"
    assert size(120, Terrain.PLAINE, 24) < 1.45 * size(30, Terrain.PLAINE, 24), "le nombre, en dernier"
    st, _band, _clan2 = _pays()
    theme_rows = " ".join(row[0] for row in _alt(st))
    assert influence_dite.COMPTE_D_ABORD in theme_rows and chiefs.FAR_RULE in theme_rows


def _alt(st):
    real = theme.detail
    theme.detail = lambda: True
    try:
        return influence_dite.aide(st)
    finally:
        theme.detail = real


# --- des phrases ---------------------------------------------------------------------------


def test_the_bubble_says_on_which_side_of_the_line_we_are():
    st, _band = _state(gens=60)
    _live(st, 24)
    recompute_vision(st)
    seen = set()
    for k in range(0, 60):
        p = (points.center(offset_to_axial(*HOME))[0] + k * 12, points.center(offset_to_axial(*HOME))[1])
        lines = influence_dite.ici(st, points.cell_of(st.world, *p), p)
        part = influence.part_au_point(st.world, p, 1)
        if not lines:
            continue
        seen.add(lines[0].split(" : ")[0])
        if part >= influence.ZONE_MIN:
            assert lines[0].startswith(("Sur 100 personnes, ", "Chez vous, tout au bord : ")), lines
        else:
            assert re.fullmatch(r"Juste hors de votre pays : \d+ personnes? sur 100 vous sui(ven)?t \(il en faut 12\)", lines[0]), lines
    assert len([s for s in seen if not s.startswith("Sur")]) == 2, seen


def test_nobody_is_a_verb_too():
    """« 20 vous suivent, 80 personne » se lisait comme une faute."""
    st, _band = _state(gens=60)
    said = influence_dite._cent(st, {1: 0.2}, "", False)
    assert said == "Sur 100 personnes, 20 vous suivent, 80 ne suivent personne"
    assert influence_dite._cent(st, {1: 0.99}, "", False).endswith("1 ne suit personne")
    assert influence_dite._cent(st, {1: 0.2}, "À votre dernière visite", True).endswith("80 ne suivaient personne")


def _foyer(st, was, now, bid=1):
    f = [1, bid, "Armae", 0, 0, 0, -1, 0, [60] * 12, [now] * 3 + [was] * 9, [0] * 12]
    st.foyers = {1: [f]}
    return f


def test_better_fed_is_not_said_under_a_hunger_alert(monkeypatch):
    st, _band = _state(gens=60)
    monkeypatch.setattr(bands, "provisions", lambda state, band: {"x": 1})
    for verdict, was, text in (("tient", 80, "mieux nourris chez Armae"), ("juste", 80, "autour du clan d'Armae"), ("juste", 50, "moins faim chez Armae")):
        monkeypatch.setattr(bands, "food_verdict", lambda prov, v=verdict: v)
        assert influence_dite._pousse(st, _foyer(st, was, 100), True)[0] == text
    assert influence_dite._pousse(st, _foyer(st, 100, 60), False)[0] == "peu de vivres chez Armae"
    assert influence_dite._pousse(st, _foyer(st, 100, 100), False)[0] == "trop de terres pour le clan d'Armae"


@pytest.mark.parametrize("size, words", ((3, "suit le fleuve"), (2, "suit la rivière"), (1, "coule vite")))
def test_the_ground_line_knows_the_river(size, words):
    """« L'influence coule vite ici (une vallée) » ou le bord s'arrete."""
    st, _band = _state(gens=60, terrain=Terrain.VALLEE, edit=lambda w: _riviere(w, 21, size=size))
    _live(st, 6)
    recompute_vision(st)
    for row in (20, 21):
        info = influence_dite.mettre(st, sim.hex_inspect(st, offset_to_axial(30, row)))
        assert words in info["zone"][-1], info["zone"]
    info = influence_dite.mettre(st, sim.hex_inspect(st, offset_to_axial(30, 18)))
    assert "coule vite" in info["zone"][-1], info["zone"]


def test_a_field_says_whose_it_is(monkeypatch):
    """« Champ de Taane » : qui est Taane ?"""
    st = _two()
    recompute_vision(st)
    st.diplo.contacts.clear()
    mine, theirs = (Site(id=70 + t, kind="village", tribe_id=t, hex=offset_to_axial(30, 10 + t), founded=0, name=name) for t, name in ((1, "Anmae"), (2, "Taane")))
    st.seen_enemy_tribes.clear()
    st.vision.sites.clear()
    assert sim._field_words(st, mine, 1) == "Champ d'Anmae"
    assert sim._field_words(st, theirs, 1) == "Champ d'un peuple inconnu"
    st.seen_enemy_tribes.add(2)
    assert sim._field_words(st, theirs, 1) == "Champ des u"
    st.vision.sites[theirs.id] = (30, 12, "village", 2)
    assert sim._field_words(st, theirs, 1) == "Champ de Taane (les u)"


def test_a_sentence_is_never_cut_inside_a_parenthesis():
    pygame.font.init()
    font = theme.font("mini")
    text = "Conseil : scindez-le en quatre (Scinder, puis Scinder encore chaque moitié) : un quart au repère ; toutes passeraient l'hiver."
    for width in range(120, 520, 10):
        for rows in (1, 2):
            said = " ".join(theme.fit_wrap(font, text, width, rows))
            assert said.count("(") == said.count(")") or said.endswith("…"), (width, said)
        said = theme.fit_clauses(font, text, width)
        assert said.count("(") == said.count(")") or said.endswith("…"), (width, said)


# --- a l'ecran, par la vraie boucle ----------------------------------------------------------


def _ecran():
    from test_donnees_et_etiquettes import _two_bands
    st, play, band, other = _two_bands()
    play.renderer.map_mode = "zones"
    _loin_de_tout(play, 3)
    return st, play, band, other


def _loin_de_tout(play, n):
    from test_corrections_testeur import _frames
    pygame.mouse.set_pos((1100, 160))
    _frames(play, n)


def test_the_tab_of_a_hidden_clan_never_covers_the_country_line():
    """Joue : la pastille « 20 » d'un clan sous la fiche, posee sur le nombre de
    « Votre pays »."""
    from test_donnees_et_etiquettes import _pawn_at
    st, play, _band, other = _ecran()
    r, seen = play.renderer, 0
    x, y, w, h = r.band_hits["box"]
    for k in range(1, 6):
        _pawn_at(play, other, (x + k * w // 6, y + h - 8))
        _loin_de_tout(play, 3)
        assert r.pays_rect is not None
        for rect, kind, what in r.under_tabs:
            seen += (kind, what) == ("band", other.id)
            assert not any(theme.overlap(rect, c) for c in (r.pays_rect, r.mode_hits["button"], r.band_hits["box"])), (rect, r.pays_rect)
    assert seen >= 3, "il a son onglet quand même"


def _scinde(st, clan, marks) -> bool:
    goals = {m["hex"] for m in marks}
    halves = [b for b in st.bands.values() if b.tribe_id == clan.tribe_id and b.path and b.path[-1] in goals]
    return len(halves) == len(marks) and all(b.population < 0.7 * 60 for b in halves)


@pytest.mark.parametrize("where", ("pastille", "repere"))
def test_the_split_advice_splits(where):
    """« Scinder : une moitié au repère » : la pastille ne faisait que glisser la
    carte ; le clic sur le repere « ½ » y envoyait la bande entiere."""
    from test_corrections_testeur import _click
    from test_nombres import _starving_next_to_the_chief
    st, play, _band, clan = _starving_next_to_the_chief()
    tip = situations.plan_of(st, clan)[0]
    assert tip["kind"] == "scinder" and all(m["half"] for m in tip["marks"])
    before = len(st.bands)
    play.now += 2.0
    _loin_de_tout(play, 3)
    if where == "pastille":
        rect, _tip = play.renderer.band_hits["advice"]
        _click(play, (int(rect[0] + rect[2] / 2), int(rect[1] + rect[3] / 2)))
    else:
        play.renderer.my_marks = [{"kind": "advice", "at": (900, 400), "text": "", "hex": tip["marks"][0]["hex"], "band": clan.id}]
        play.click_map(900, 400, False)
    assert len(st.bands) == before + 1 and _scinde(st, clan, tip["marks"])


def test_the_folded_tip_of_an_advice_says_what_the_chip_does_not():
    """La pastille dit le geste ; sa bulle, le gain (et le prix), en entier."""
    from test_nombres import _starving_next_to_the_chief
    st, play, _band, clan = _starving_next_to_the_chief()
    tip = situations.plan_of(st, clan)[0]
    _loin_de_tout(play, 3)
    rect, _tip = play.renderer.band_hits["advice"]
    pygame.mouse.set_pos((int(rect[0] + rect[2] / 2), int(rect[1] + rect[3] / 2)))
    said = []
    real = theme.tooltip
    theme.tooltip = lambda surf, lines, *a, **k: said.append([row[0] for row in lines]) or real(surf, lines, *a, **k)
    try:
        from test_corrections_testeur import _frames
        _frames(play, 3)
    finally:
        theme.tooltip = real
    rows = next(rows for rows in said if any("l'hiver" in row for row in rows))
    assert tip["gain"].lower().startswith(rows[0].rstrip(".").lower()[:20]) and len(rows) <= render_fiche.TIP_ROWS, rows
    assert rows[-1] == render_fiche.ADVICE_HINTS["scinder"] and "Conseil" not in rows[0], rows


def test_a_click_on_the_country_line_shows_the_place_and_a_click_there_sends(monkeypatch):
    from test_corrections_testeur import _click, _frames
    st, play, band, other = _ecran()
    col, row = st.world._index(other.position)
    spot = offset_to_axial(col + 4, row)
    mark = {"hex": spot, "weeks": 1, "dead": 0, "who": other.id, "half": False, "verdict": "tient"}
    tip = {"kind": "lieu", "band": other.id, "from": other.position, "until": st.tick_count + 9, "marks": [mark], "goes": [], "short": "x", "text": "x"}
    monkeypatch.setattr(influence_dite, "gestes", lambda state: [{"text": "envoyez Nera à 4 lieues à l'est (1 sem.)", "band": other.id, "tip": tip}])
    r = play.renderer
    _loin_de_tout(play, 3)
    x, y, w, h = r.pays_rect
    pygame.mouse.set_pos((x + 40, y + h // 2))
    _frames(play, 3)
    assert r.grow_hover is tip and play.selected == band.id, "le survol le montre, sans rien choisir"
    play.now += 2.0
    _click(play, (x + 40, y + h // 2))
    assert play.selected == other.id and not other.path and objectifs.marked_tip(st, other) is tip
    _frames(play, 90)
    at = next(m["at"] for m in r.my_marks if m["kind"] == "advice" and m["hex"] == spot)
    play.now += 2.0
    _click(play, at)
    assert other.path and other.path[-1] == spot and objectifs.marked_tip(st, other) is None


def test_the_bubble_of_a_place_carries_the_warning(monkeypatch):
    from test_corrections_testeur import _frames
    st, play, band, _other = _ecran()
    text = "Trop loin d'Anmae : attachement 70 → 9, départ en 10 mois"
    monkeypatch.setattr(objectifs, "far_lines", lambda state, b, goal: (text, chiefs.FAR_RULE))
    said = []
    real = theme.text
    monkeypatch.setattr(theme, "text", lambda surf, t, *a, **k: said.append(t) or real(surf, t, *a, **k))
    pygame.mouse.set_pos((1000, 420))
    for _ in range(12):
        play.now += 0.5
        _frames(play, 3)
    info = play.renderer._hover_card[0]
    assert info["go"] and info["loin"] == text
    assert text in " ".join(said), "elle tient, entiere, dans la bulle courte"
    bare = {k: v for k, v in info.items() if k != "loin"}
    assert play.renderer._short_card(info)[1] == play.renderer._short_card(bare)[1] + 17
    assert play.renderer._full_card_size(info)[1] > play.renderer._full_card_size(bare)[1]


def test_the_clan_just_settled_is_left_in_peace():
    """2026-12-25, le troisieme joueur neuf : quinze semaines apres avoir suivi
    le conseil, il fallait deplacer le meme clan ; la bulle disait en meme temps
    de rester deux ans sur place."""
    st, _band, clan = _pays()
    first = influence_dite.gestes(st)[0]
    assert first["band"] == clan.id and first["tip"]["kind"] == "lieu"
    clan.position = first["tip"]["marks"][0]["hex"]
    _mois(st, 4)
    st.__dict__.pop("_grandir", None)
    after = influence_dite.gestes(st)
    assert not any(g["tip"] and g["tip"]["kind"] == "lieu" and g["band"] == clan.id for g in after), after
    assert any(g["tip"] and g["tip"]["kind"] == "scinder" for g in after) or any("laissez le temps à Nera (ses terres grandissent encore 2" in g["text"] for g in after), after


def test_the_title_of_a_land_is_never_cut(monkeypatch):
    """« Savane · nourriture environ 1,8 · année maigre · à cult... » : la fin
    d'un titre trop long passe dessous."""
    play = next(x for x in _ecran() if hasattr(x, "renderer"))
    r = play.renderer
    info = {"terrain_fr": "Savane", "food": 1.8, "year": "année maigre", "farm": True}
    said = []
    real = theme.text
    monkeypatch.setattr(theme, "text", lambda surf, text, font, color, at, max_w=None, **more: said.append((text, font, max_w)) or real(surf, text, font, color, at, max_w, **more))
    r._short_card(info, (20, 100))
    assert "à cultiver" in " ".join(t for t, _f, _w in said).lower(), said
    for text, font, wide in said:
        assert wide is None or theme.font(font).size(text)[0] <= wide, (text, wide)
