"""APRES LE TROISIEME TESTEUR AVEUGLE : LE VILLAGE ET LES NAISSANCES (2026-12-21,
docs/superpowers/specs/2026-12-21-les-generations.txt section 10). La fiche du
village ne dit le grenier qu'une fois, par son creux ; le mot de la stabilite ne
ment pas pendant une famine ; la croissance dit sa cause ; une vieille partie a
des meres comme une neuve ; le compte de l'annee passe la sauvegarde ; une
decision dit son cout, pas son refus, et aucun conseil ne pousse vers un achat
impossible ; le Journal n'est pas rempli par le calendrier ; le nom d'un peuple
se lit dans une phrase juste."""

import json
from pathlib import Path

import pygame

from src.kora import decisions, francais, grain, objectifs, population, render, render_village, villages
from src.kora.log import FILTER_ALL, GameLog, LogKind
from src.kora.persist import dumps_game, loads_game
from src.kora.sim import hunger_line
from test_deuxieme_testeur import _fever
from test_grain import _two

pygame.init()


# --- D4. la fiche du village : une seule verite du grenier ---------------------------------


def test_the_granary_tile_says_the_low_point_and_nothing_else_says_the_granary():
    """N0315 : « 0 / 4982 · Disette » et plus bas « Grenier : 53 semaines de
    réserve » (la taille du grenier) ; N0362 : « 12 semaines » (le jour) et
    « 56 semaines de réserve »."""
    st, me, site = _fever(stock=2.0, pop=120)
    site.data.forage = {k: 40.0 for k in ("printemps", "ete", "automne", "hiver")}
    at, low = villages.food_low(st, site, me)
    assert low < -0.5, "un grenier qui ne tiendra pas jusqu'à la récolte"
    view = render_village.granary_view(st, site, me)
    assert view["sub"] == f"au plus bas : manque {round(-low)} sem.", view["sub"]
    told = " ".join(t for t, _c in view["rows"])
    assert villages.weeks_left(low) in told and "Aujourd'hui" in told
    # Le reste de la fiche ne redit ni le grenier ni la stabilite.
    today = " ".join(t for t, _c in render_village.today_rows(st, site, me))
    for gone in ("réserve", "Grenier", "Stabilité", "naissances x", "Grain gâte"):
        assert gone not in today, (gone, today)


def test_the_word_of_stability_is_calm_not_prosperity():
    """« Stabilité 77 (florissant), naissances x1,08 » pendant que les gens
    mouraient de faim."""
    assert villages.stability_word(77) == "soudé"
    assert [villages.stability_word(v) for v in (60, 40, 10)] == ["stable", "fragile", "agité"]


def test_the_tile_never_offers_a_purchase_that_cannot_be_made():
    """N0316 : « Disette : clic, acheter du grain », puis « Il faut un trésor
    (Valeurs d'échange) »."""
    st, me, site = _fever(stock=1.0, pop=120)
    view = render_village.granary_view(st, site, me)
    assert not view["buy"] and "clic" not in view["sub"].lower()
    assert not any("Clic" in t for t, _c in view["rows"])
    # Un vendeur qui a du grain de trop : le clic, et ce qu'il fera.
    st, buyer, bsite, _seller, _ssite = _two()
    view = render_village.granary_view(st, bsite, buyer)
    assert view["buy"] and any(t.startswith("Clic : acheter") for t, _c in view["rows"])


# --- D10. la fiche d'une decision : le cout, pas le refus ; un conseil possible ------------


def test_the_cost_of_buying_grain_is_a_price_never_the_reason_of_a_refusal():
    """V0044 : « Ce que ça coûte : Personne à portée n'a de grain de trop » ;
    V0019 : « Pas de disette… » sur la ligne du vendeur et du cout."""
    st, buyer, bsite, seller, _ssite = _two()
    seller.stock = 5.0 * seller.population  # moins que KEEP_WEEKS : rien a vendre
    why = grain.quote(st, 1, bsite.id)["why"]
    assert why == "Personne à portée n'a de grain de trop"
    cost = decisions.DECISIONS["acheter_grain"].cost(st, 1, None)
    assert why not in cost and "sicles" in cost, cost
    needs = decisions.needs(st, 1, "acheter_grain")
    assert any("personne à portée" in text and not ok for text, ok in needs), needs
    # Pas de disette : la ligne du vendeur ne redit pas la premiere.
    st, buyer, bsite, seller, _ssite = _two(stock=4000.0)
    needs = decisions.needs(st, 1, "acheter_grain")
    assert not needs[0][1] and needs[1][1] and "disette" not in needs[1][0].lower(), needs


def test_no_advice_sends_to_a_purchase_nobody_can_make():
    """V0004 et V0010 : « achetez du grain » conseille, quatre accords de
    commerce, et personne n'avait de grain de trop."""
    st, buyer, bsite, seller, _ssite = _two(stock=1.0)
    assert "achetez du grain (fiche du village)" in objectifs.village_tips(st, 1)
    st, buyer, bsite, seller, _ssite = _two(stock=1.0)
    seller.stock = 5.0 * seller.population
    assert grain.sellers(st, 1), "un partenaire, mais rien a vendre"
    assert not any("grain" in tip for tip in objectifs.village_tips(st, 1))
    buyer.famine_in_period = True
    assert "grain" not in hunger_line(st, buyer, "famine")


# --- D5. les naissances --------------------------------------------------------------------


def test_an_old_save_has_as_many_births_as_a_new_people_of_its_size():
    """V0024 a V0070 : 0 a 3 naissances par an pour un village de 200 ; S0009 a
    S0044 : 1 a 4 pour 70 a 90 nomades. Leurs classes (55 % d'enfants) lues comme
    des ages ne laissaient que 16 meres pour 100 gens."""
    st, buyer, bsite, seller, _ssite = _two(stock=4000.0)
    fresh = villages.births_due(st, buyer)
    raw = json.loads(dumps_game(st))
    for row in raw["bands"]:
        if row["id"] == buyer.id:
            row.pop("males", None)
            row.pop("females", None)
            row["demo"] = {"enfants": 0.55, "hommes": 0.18, "femmes": 0.20, "anciens": 0.07}
    old, _view = loads_game(json.dumps(raw), st.world)
    born = villages.births_due(old, old.bands[buyer.id])
    assert population.mothers(old.bands[buyer.id]) >= 0.2 * old.bands[buyer.id].population
    assert abs(born - fresh) <= 0.1 * fresh, (born, fresh)


def test_the_growth_line_names_its_heaviest_cause():
    """V0011, V0040, V0071 : « −0,6 % », « −2,3 % », « +1,3 % » d'une visite a
    l'autre ; la bulle qui disait pourquoi ne se voyait pas."""
    st, me, site = _fever(stock=2.0, pop=120)
    site.data.forage = {k: 40.0 for k in ("printemps", "ete", "automne", "hiver")}
    line = render_village.growth_line(st, me)
    first = villages.growth_causes(st, me)["causes"][0]
    assert line.startswith("Croissance : ") and line.endswith(f" % : {first[1]}") and " · surtout " in line, line


# --- D11. le compte de l'annee passe la sauvegarde -----------------------------------------


def test_the_bubble_of_the_people_is_the_same_after_a_reload():
    """S0002, V0005 : « comptées depuis l'ouverture de cette partie » apres un
    chargement. Une partie sauvee par ce jeu garde son compte."""
    st, me, site = _fever(stock=30.0, pop=120)
    st.viewer = 1
    for _month in range(14):
        population.grow(me, 2)
        population.kill(me, 1, why=population.SICK)
        st.tick_count += 4
        population.sweep(st)
    assert population.year_months(st, 1) >= 12

    def tip(state):
        acc = next(a for a in render._hud_accounts(state) if a["key"] == "gens")
        return [row[0] for row in acc["tip"]]

    before = tip(st)
    assert "ouverture" not in " ".join(before) and "nés" in " ".join(before), before
    again, _view = loads_game(dumps_game(st), st.world)
    assert tip(again) == before
    # Une partie d'avant ce compte : ce qu'attend la regle, en nombres.
    again.tribes[1].vital = []
    again.tribes[1].counted = -1
    told = tip(again)
    born, dead = villages.year_due(again, 1)
    assert born > 1 and told[-1] == f"Attendu en un an, sans famine : environ {round(born)} naissances, {francais.nombre(round(dead), 'mort')}.", told


# --- D13. le Journal et les noms --------------------------------------------------------------


def test_the_journal_is_not_filled_by_the_calendar():
    """N0342, S0021 : « L'hiver commence aux pôles ; il gagne l'équateur… »
    entre les nouvelles, a chaque saison."""
    log = GameLog()
    log.add(LogKind.SAISON, "Hiver commence.", 1, 40)
    log.add(LogKind.SURVIE, "Famine : 3 morts.", 1, 41)
    assert [e.text for e in log.filtered(FILTER_ALL)] == ["Famine : 3 morts."]
    assert [e.text for e in log.filtered(LogKind.SAISON.value)] == ["Hiver commence."]


def test_a_people_name_reads_well_after_a_noun():
    """V0010 : « Les villages des Utopie »."""
    assert francais.du_peuple("Utopie") == "du peuple Utopie"
    root = Path(render.__file__).resolve().parent
    for name in ("render_panels", "render_country", "render_trade", "render_treasury", "render_village"):
        text = (root / f"{name}.py").read_text(encoding="utf-8")
        assert "des {tribe.name}" not in text, name
