"""APRES LE TROISIEME TESTEUR AVEUGLE (2026-12-21,
docs/superpowers/specs/2026-12-21-les-generations.txt section 9) : LES CARTES ET
LES CLANS. Le choix d'office est le plus prudent DANS LA SITUATION (il ne
depense pas les vivres qu'on n'a pas, ne perd personne quand un choix ne perd
personne, n'eloigne pas un clan de son village) ; une carte dit ce que sa
marche coute a un clan, une nouvelle dit pourquoi la reserve n'a pas tout pris ;
une carte de bonheur vient quand le bonheur est vrai ; « Le chef vit au
village » est borne ; une seule regle de l'attachement avant et apres le
village ; une carte dit depuis quand un clan vit a l'ecart."""

from types import SimpleNamespace

from src.kora import bands, chiefs, events, influence, lexique, objectifs, places, render_panels, villages
from src.kora.events import EVENTS
from src.kora.types import Band
from src.kora.world import offset_to_axial
from test_deuxieme_testeur import _dead_in, _fever, _inst
from test_emancipation import _tribe


# Ce qui perd des gens, quelle que soit l'issue (morts, partis, un clan).
KILLS = ("fievre_morts", "fievre_camp", "secede", "clan_freres", "sortie")


def _spends(band, opt) -> float:
    """Les vivres qu'un choix prend a la bande au pire, et ceux qui arrivent
    (des bouches), lus dans ses effets : la lecture du joueur, pas celle du
    jeu (events.option_risk)."""

    def cost(effects):
        out = 0.0
        for kind, *a in effects:
            if kind in ("stock", "stock_all", "stock_near") and a[0] < 0:
                out += min(band.stock, -a[0] * band.population)
            elif kind == "stock_pct" and a[0] < 0:
                out += band.stock * -a[0]
            elif kind == "pop" and a[0] > 0:
                out += a[1] if len(a) > 1 else a[0]
        return out

    return cost(opt.effects) + max((cost(o.effects) for o in opt.outcomes), default=0.0)


def _loses(st, inst, opt, chips) -> bool:
    """Ce choix peut-il perdre des gens (des morts dits par ses pastilles, ou un
    effet qui en perd) ?"""
    kinds = [e for e in opt.effects] + [e for o in opt.outcomes for e in o.effects]
    return _dead_in(chips) > 0 or any(e[0] in KILLS or (e[0] in ("pop", "pop_pct") and e[1] < 0) for e in kinds)


def _settled_tribe():
    st = _tribe()
    st.story = True
    for week in range(8):
        st.tick_count = week
        influence.note_presence(st)
        influence.update(st)
    return st


# --- 1. le choix d'office : le plus prudent dans la situation ----------------------------


def test_in_a_dearth_the_office_choice_never_spends_nor_loses_when_a_choice_does_neither():
    """D3 : « Une famille errante » d'office, -73 vivres quand il en restait 73
    (V0057) ; « La fièvre au village », d'office « Veiller et nourrir » pendant
    une disette, -300 vivres et 6 morts (V0006). Tout le catalogue, toutes les
    portes fermees ou ouvertes : un village en disette ne depense rien et ne
    perd personne d'office quand un choix ouvert ne fait ni l'un ni l'autre."""
    st, me, _site = _fever(stock=1.0)
    room = events.food_room(st, _inst(st, "visiteurs", me))
    assert room is not None and room["spare"] < 0, room
    seen = 0
    for ev in EVENTS.values():
        if ev.special or len(ev.options) < 2:
            continue
        inst = _inst(st, ev.id, me)
        chips = [events.summary_chips(st, inst, opt) for opt in ev.options]
        safe = {i for i, opt in enumerate(ev.options) if _spends(me, opt) == 0 and not _loses(st, inst, opt, chips[i])}
        for closed in range(1 << len(ev.options)):
            opts = [{"label": opt.label, "blocked": "fermé" if closed >> i & 1 else ""} for i, opt in enumerate(ev.options)]
            left = [i for i, o in enumerate(opts) if not o["blocked"]]
            if not left or not safe & set(left):
                continue
            got = events.default_index(st, inst, opts)
            assert got in safe, (ev.id, closed, ev.options[got].label)
            seen += 1
    assert seen > 40


def test_with_food_the_office_choice_is_the_planned_one_when_it_risks_nothing():
    """A egalite de prudence, le choix prevu (Option.ai) : la famille errante
    est accueillie quand le grenier est plein."""
    st, me, _site = _fever(stock=30.0)
    inst = _inst(st, "visiteurs", me)
    assert events.default_index(st, inst) == 0
    me.stock = 1.0 * me.population
    assert events.default_index(st, inst) == 1


def test_a_well_fed_clan_welcomes_the_family_by_default():
    """2026-12-22, joue : un clan de 30, 406 vivres et le double de sa collecte,
    renvoyait la famille d'office : le calcul comptait 7 bouches pendant 46
    semaines, sans rien de ce qu'elles cueillent (12 morts annonces, aucun en
    vrai). Le risque est celui de la prevision avec eux."""
    st, _me, _site = _fever(stock=30.0)
    clan = Band(2, 1, offset_to_axial(24, 15), 30, 400.0)
    st.bands[2] = clan
    chiefs.ensure(st)
    inst = _inst(st, "visiteurs", clan)
    room = events.food_room(st, inst)
    with_them = events.food_room(st, inst, 7)
    assert room["spare"] > with_them["spare"] > 0, (room, with_them)
    # l'ancien compte : 7 bouches jusqu'au creux depassaient cette marge
    assert events.option_risk(st, inst, EVENTS["visiteurs"].options[0], room)["dead"] == 0
    assert events.default_index(st, inst) == 0
    assert clan.population == 30, "la prevision compte sur une copie"
    # et s'ils font manquer de plus, c'est un risque, meme quand on manque deja
    assert events.hunger_dead({"spare": -80.0}, 0.0, {"spare": -50.0}) >= 1
    assert events.hunger_dead({"spare": -50.0}, 0.0, {"spare": -50.0}) == 0


def test_the_village_fever_in_a_dearth_sends_campers_and_says_why():
    """V0006 : le choix 3 coutait 4 morts et aucun vivre. La carte annonce le
    choix, le jeu le fait, et le Journal dit pourquoi pas le prevu."""
    st, me, _site = _fever(stock=4.5)
    inst = _inst(st, "fievre_village", me)
    assert not events.light_options(st, inst)[0]["blocked"], "veiller se prend encore"
    assert events.default_index(st, inst) == 2
    assert events.fire(st, inst)
    events.decide_default(st, inst.uid)
    said = next(e.text for e in st.log.entries if e.text.startswith("Décidé d'office"))
    assert "Un cinquième du village part camper" in said and "Plus prudent que « Veiller et nourrir les malades »" in said, said


def test_the_hunt_that_can_kill_is_not_the_office_choice():
    """S0015, S0035 : d'office « Grande chasse : tout le monde », deux fois, et
    deux fois un mort."""
    st, me, _site = _fever(stock=30.0)
    clan = Band(2, 1, offset_to_axial(24, 15), 40, 400.0)
    st.bands[2] = clan
    chiefs.ensure(st)
    inst = _inst(st, "troupeau", clan)
    assert events.default_index(st, inst) != 0


def test_a_clan_is_not_sent_away_from_its_village_by_default_and_the_card_says_what_it_costs():
    """D3, D9 (N0217-N0244) : « Fuir », la carte n'annoncait que -72 vivres ;
    le clan est alle a 9 lieues, son attachement est tombe de 100 a 51. La
    carte dit la distance au village et l'attachement de la-bas ; d'office, on
    ne l'eloigne pas au point qu'il prepare son depart ; la nouvelle le dit."""
    st = _settled_tribe()
    clan = st.bands[2]
    clan.population, clan.loyalty = 60, 90.0
    inst = _inst(st, "fievre", clan)
    flee = EVENTS["fievre"].options[2]
    chips = [c[0] for c in events.summary_chips(st, inst, flee)]
    assert any("du village (ici" in c for c in chips), chips
    assert any(c.startswith("attachement vers") for c in chips), chips
    there, here = events.heart_of(st, inst, events._far_of(st, clan, 6, 12))
    assert there < here
    if there < chiefs.FAITHFUL <= here:
        assert "il préparera son départ" in chips
        assert events.default_index(st, inst) != 2
    assert events.fire(st, inst)
    events.choose(st, inst.uid, 2)
    said = st.log.entries[-1].text
    assert "du village" in said and f"son attachement ira vers {round(there)}" in said, said


def test_the_attachment_promised_over_there_is_the_one_the_clan_reaches():
    """Joue (le grand troupeau, an 20) : la carte disait « attachement vers
    44 », le clan s'est tenu a 59 la-bas (le coeur des terres : sa presence
    le fait). La promesse est ce que la clan atteint en y vivant ; et « il
    préparera son départ » vient juste apres la marche (il tombait derriere
    « … »)."""
    st = _settled_tribe()
    clan = st.bands[2]
    clan.population, clan.loyalty = 60, 90.0
    inst = _inst(st, "fievre", clan)
    target = events._far_of(st, clan, 6, 12)
    said = chiefs.steady_at(st, clan, target["hex"])
    flee = EVENTS["fievre"].options[2]
    chips = [c[0] for c in events.summary_chips(st, inst, flee)]
    walk = next(i for i, c in enumerate(chips) if c.startswith("marche"))
    assert chips[walk + 1].endswith("du village (ici " + chips[walk + 1].split("(ici ")[1]), chips
    assert chips[walk + 2].startswith("attachement vers"), chips
    clan.position = target["hex"]
    clan.fu = clan.fv = -1
    for week in range(52 * 3):
        influence.note_presence(st)
        if week % 4 == 3:
            influence.update(st)
    got = chiefs.steady(st, clan)
    assert abs(got - said) <= 2.0, (said, got, chiefs.loyalty_parts(st, clan))


def test_keeping_the_seeds_says_the_hunger_and_eating_them_says_the_food():
    """Joue (2026-12-22, an 20) : « Garder les semences : Rien de plus », puis
    6 morts de faim au village ; « Manger les semences » ne disait que son
    cout. Ne rien faire a un prix : la carte le dit, l'autre choix aussi."""
    st = _settled_tribe()
    chief = next(b for b in st.bands.values() if b.village)
    places.site_of(st, chief).data.seed = 120.0
    chief.stock = 10.0
    inst = _inst(st, "semences", chief)
    keep, eat = ([c[0] for c in events.summary_chips(st, inst, o)] for o in EVENTS["semences"].options)
    low = villages.food_low(st, places.site_of(st, chief), chief)[1]
    assert keep == [f"{villages.weeks_left(low)} avant la récolte"], keep
    assert eat[:1] == ["+120 vivres"] and "pas de champs au printemps" in eat, eat
    assert events.default_index(st, inst) == 0


def test_the_news_says_why_the_reserve_took_less():
    """D9 (N0054, N0063) : « Le grand troupeau » annoncait +72 vivres, la
    nouvelle disait +14, sans un mot de la reserve pleine."""
    st = _settled_tribe()
    clan = st.bands[2]
    clan.stock = bands.stock_max(clan, st) - 20.0
    inst = _inst(st, "troupeau", clan)
    assert events.fire(st, inst)
    events.choose(st, inst.uid, 1)
    said = next(e.text for e in reversed(st.log.entries) if "vivres" in e.text)
    assert "(la réserve est pleine)" in said, said


# --- 2. les cartes de bonheur et de commerce viennent quand c'est vrai -------------------


def test_the_peddlers_do_not_take_the_grain_a_village_needs():
    """N0292 : des colporteurs pendant « Disette en vue », d'office « Du sel
    contre du grain », -67 vivres. Ils viennent quand le village vendrait son
    grain (grain._can_give) ; venus, leurs choix se ferment s'il n'y en a plus."""
    st, me, _site = _fever(stock=9.0)
    inst = _inst(st, "colporteurs", me)
    ev = EVENTS["colporteurs"]
    spare = villages.low_unrationed(st, _site, me)
    assert me.stock >= 8 * me.population
    if spare < 6.6:
        assert not all(events.check(st, inst, c) for c in ev.conds)
    me.stock = 60.0 * me.population
    assert all(events.check(st, inst, c) for c in ev.conds if c[0] != "no_trade")
    opts = events.light_options(st, inst)
    assert not opts[0]["blocked"]
    me.stock = 2.0 * me.population
    opts = events.light_options(st, inst)
    assert opts[0]["blocked"] and opts[1]["blocked"] and events.default_index(st, inst) == 2


def test_a_magnificent_harvest_is_the_greatest_one():
    """D9 (N0254, N0260) : « Une récolte magnifique » l'annee de la rouille, la
    recolte moitie de celle de l'an 12 ; « jamais on n'a vu pareille récolte »
    se lit dans la memoire du village."""
    st, me, site = _fever(stock=10.0)
    inst = _inst(st, "bonne_recolte", me)
    site.data.history = [[12, 900], [13, 820], [14, 450]]
    assert not events.check(st, inst, ("record_harvest",))
    assert not events.hook(st, "bonne_recolte", tribe_id=1, band_id=me.id)
    site.data.history = [[12, 400], [13, 820], [14, 950]]
    assert events.check(st, inst, ("record_harvest",))
    assert events.hook(st, "bonne_recolte", tribe_id=1, band_id=me.id)


def test_a_card_never_promises_a_far_land_that_its_choice_does_not_give():
    """D12 (N0270, N0272) : « Laisser partir les jeunes » faisait un clan juste a
    cote ; le texte parlait d'« au-delà des collines ». Une carte dont un choix
    scinde sur place ne promet pas le loin dans son recit ni dans ce choix."""
    for ev in EVENTS.values():
        for opt in ev.options:
            if any(e[0] == "split" and len(e) < 3 for e in opt.effects):
                for words in (ev.text, opt.label, opt.text or ""):
                    assert not any(w in words for w in ("au-delà", "au loin", "partir")), (ev.id, words)


# --- 3. les clans ------------------------------------------------------------------------


def test_the_chief_in_the_village_weighs_no_more_than_the_other_reasons():
    """D6 (N0200, N0248, N0340, N0391) : -28 a l'an 11, -54 a l'an 20 ; le
    testeur croyait que cela ne s'arretait jamais. La raison a sa borne
    (HEART_MAX ; HEART_NEAR fois cela pres d'un village), elle la dit toujours
    (« au plus −90 ») et dit pourquoi (il vit a l'ecart du village). Elle
    reste forte : ce sont les clans partis des peuples fixes qui font les
    villages du monde (la mesure, spec 9.7)."""
    st = _settled_tribe()
    bounds = (chiefs.HEART_MAX, chiefs.HEART_MAX * chiefs.HEART_NEAR)
    for years in (1, 5, 30):
        st.tick_count = 52 * years
        for bid in (2, 3):
            label, value = next((lab, v) for lab, v in chiefs.loyalty_parts(st, st.bands[bid]) if lab.startswith("À l'écart du village"))
            most = float(label.split("au plus −")[1].rstrip(")"))
            assert any(abs(most - b) < 0.5 for b in bounds), label
            assert -most <= value < 0, (label, value)
            if years == 30:
                assert abs(value + most) < 0.5, (label, value)


def test_a_clan_said_to_leave_is_said_to_go_down():
    """N0156 : « attachement 97, monte vers 100 ; il part dans environ 12
    ans ». La ligne dit ou il va a la longue (chiefs.target_later)."""
    st = _settled_tribe()
    for bid in (2, 3):
        band = st.bands[bid]
        band.loyalty = 97.0
        head, clan = render_panels.clan_trend(st, band)
        if clan["when"]:
            assert "monte vers" not in head and "baisse vers" in head, head
    assert render_panels.clan_trend(st, st.bands[3])[1]["when"], "le clan loin part"


def test_one_rule_for_the_attachment_before_and_after_the_village():
    """D6 (S0045, N0340) : avant le village « sous 20, le clan peut partir »,
    apres « sous 60, un clan prépare son départ ». Une echelle : les textes,
    la fiche, le lexique disent les memes seuils ; et le jeu la suit. Avant le
    premier village, aucun clan ne prepare son depart (la mesure du monde :
    sinon 5 peuples de plus aux ans 5 a 8, et ses villages en retard) ; apres,
    sous 60, il le prepare ; pret, il pose sa question."""
    for rule in (render_panels.RULE, render_panels.RULE_SETTLED, lexique.define("attachement")):
        assert f"ous {chiefs.FAITHFUL:.0f}" in rule and f"ous {chiefs.OBEY:.0f}" in rule and "ous 20" not in rule, rule
    assert "premier village" in render_panels.RULE
    nomads = _tribe(settled=False)
    nomads.story = True
    far = nomads.bands[3]
    for month in range(1, 13 * 3):
        far.loyalty = 50.0
        nomads.tick_count = 4 * month
        chiefs.monthly(nomads)
    assert far.tribe_id == 1 and far.autonomy == 0.0
    assert chiefs.departure_months(nomads, far) is None and chiefs.mood(nomads, far) != "distant"
    st = _tribe()
    st.story = True
    far = st.bands[3]
    far.loyalty = 50.0
    assert chiefs.departure_months(st, far) is not None and chiefs.mood(st, far) == "distant"
    far.autonomy = 100.0
    st.tick_count = 52
    chiefs.monthly(st)
    assert next(c for c in events.pending(st) if c.event_id == "clan_depart")
    assert chiefs.departure_text(st, far) == "attend votre réponse pour partir"
    # Joue (2026-12-22) : la carte posee, sa ligne de Tribu disait « 1 mois »
    # et la colonne la redisait (« Diansen attend votre réponse pour… »).
    assert chiefs.clan_view(st, far)["short"] == ""
    assert not [a for a in objectifs.alertes(st) if a["key"].startswith("part")]


def test_the_card_says_where_the_clan_lives_and_which_village_it_would_join():
    """D6 (N0377, N0382) : « vit à l'écart du village depuis 10 ans » pour un
    clan ne d'une scission 27 semaines plus tot (2026-12-25, un autre joueur :
    « depuis 12 ans » pour celui qu'il venait de scinder ; elle dit ou il vit,
    plus depuis quand) ; le choix 2 disait « 9 lieues de marche » sans dire
    quel village."""
    st = _settled_tribe()
    old = st.bands[2]
    old.population = 60
    st.tick_count = 52 * 10
    young = st.bands[bands.split_band(st, old.id)]
    st.tick_count += 27
    young.autonomy, young.loyalty = 100.0, 30.0
    chiefs.monthly(st)
    card = next(c for c in events.pending(st) if c.event_id == "clan_depart")
    assert card.band_id == young.id
    text = events.text_for(st, card)
    home = villages.name(villages.site_of(st, st.bands[1]))
    assert " ans" not in text and " mois" not in text and "vit hors de vos villages : à " in text and home in text, text
    chips = [c[0] for c in events.summary_chips(st, card, EVENTS["clan_depart"].options[1])]
    assert chips[0].startswith(f"{home} : ") and any(c.endswith("d'ici") for c in chips), chips


def test_the_screen_office_choice_follows_the_food_while_the_card_is_held():
    """La carte tenue (le temps relance par-dessus) garde ses pastilles ; le
    choix d'office annonce, lui, suit les vivres chaque semaine (il en
    depend, events.locks ne les voit pas)."""
    st, me, _site = _fever(stock=30.0)
    inst = _inst(st, "visiteurs", me)
    assert events.fire(st, inst)
    r = SimpleNamespace(card_held=False)
    assert render_panels._event_reading(r, st, inst)[1] == 0
    r.card_held = True
    me.stock = 1.0 * me.population
    st.tick_count += 1
    assert render_panels._event_reading(r, st, inst)[1] == 1
