"""Ce que l'arbre dit de ce qui se perd, recule ou manque : de vraies raisons (le neuvieme joueur neuf, 2026-12-29)."""
import pytest

from src.kora.gestes import GESTES
from src.kora import arbre, arbre_lu, events, inventer as iv, learning, noms, nouvelles, persist, planets, sim, sites, tech, villages
from test_arbre import _partie
from test_villages import _state


@pytest.fixture(scope="module")
def jouee():
    return _partie(1)


def test_le_village_voit_ses_terres_des_le_premier_jour():
    """« Autour : céréales sauvages », puis « ni céréales ni racines sauvages près de vos gens », la meme semaine."""
    st, bande = _state()
    t = st.tribes[1]
    st.research = {"vivant": True, "seed": 1}
    assert sites.make_camp(st, 1) is not None
    t.terre = {}
    assert villages.found(st, 1) is not None, villages.found_block(st, 1)
    sols, ressources = villages.land_profile(st.world, bande.position)
    attendu = {m for r in ressources for m in arbre.RESSOURCE.get(r, ())} | {m for x in sols for m in arbre.DONNE.get(x.value, ())}
    assert attendu and attendu <= set(t.terre)


def test_sans_voisin_on_n_invente_rien_pour_l_echange(jouee):
    """« Marchands en pirogue », « Paiement en coquillages », chez un peuple qui ne connait personne."""
    seuls = [t for t in jouee.tribes.values() if t.savoir is not None and "voisins" not in arbre.pays_de(jouee, t)]
    assert seuls
    for t in seuls:
        assert arbre.direction_de(jouee, t)["echanger"] == 0.0
        assert "aucun peuple" in arbre.il_manque(jouee, t, "echanger")


def test_l_idee_d_une_carte_ne_change_pas(jouee):
    """« Le conseil des anciens » en automne, « les pilotis » en hiver : la meme carte, la meme jeune fille."""
    st = persist.loads_game(persist.dumps_game(jouee), planets.load("ondesie"))[0]
    t = st.tribes[1]
    inst = events.Instance(uid=9001, event_id="enfant_prodige", tribe_id=1, band_id=next(b.id for b in st.bands.values() if b.tribe_id == 1))
    assert events.fire(st, inst)
    dite = arbre_lu.idee(st, 1, inst.data["idee"])
    assert dite and inst.data["idee"][0]
    for _ in range(6):
        sim.tick(st)
        assert arbre_lu.idee(st, 1, inst.data["idee"]) == dite or t.savoir.maitrise.get(inst.data["idee"][0], 0.0) > 0.05
    rendue = persist.loads_game(persist.dumps_game(st), planets.load("ondesie"))[0]
    assert next(p for p in rendue.events.pending if p.uid == 9001).data["idee"] == inst.data["idee"]


def test_changer_de_vie_fait_laisser_et_cela_se_dit(jouee):
    """« Vos gens s'en passent » : ce n'etait pas une raison ; et le journal n'en disait rien."""
    t = jouee.tribes[1]
    s = iv.copie(t.savoir)
    f = iv.Facon(8001, "tailler", "bete", ("*main", "lancer"), usage="frapper", ne=1, fin=arbre.date_de(jouee), effet=(("frapper", 7),), nom="Cavalerie", laisse="-mobile")
    s.passees.append(f)
    dit = arbre._laisses_dits(s, arbre.date_de(jouee))
    assert dit == "Vos gens ont changé de vie. Moins de chasse et de troupeaux : ils ont laissé cavalerie."
    assert nouvelles.on_screen(dit)
    s.passees[-1] = f = iv.Facon(8001, "tailler", "bete", ("*main", "lancer"), usage="frapper", ne=1, fin=arbre.date_de(jouee) - arbre.AN, effet=(("frapper", 7),), nom="Cavalerie", laisse="-mobile")
    assert arbre._laisses_dits(s, arbre.date_de(jouee)) == "", "une seule fois"


def test_ce_qui_ne_va_plus_vient_de_ce_qui_a_change():
    avant, vie = {"mobile": 0.8, "guerre": 0.0}, {"mobile": -0.5, "guerre": 0.0}
    assert iv._ne_va_plus(("*main", "ecorcher"), vie, avant) == "-mobile"
    assert iv._ne_va_plus(("*main", "ecorcher"), avant, vie) == ""
    assert {x + p for x in "+-" for p in (*iv.vie_de({u: 0.05 for u in arbre.USAGES}, 100.0), *arbre.USAGES)} == set(arbre.CHANGE)
    assert set(iv.FAIT_LA_VIE) | {"foule"} == set(iv.vie_de({u: 0.05 for u in arbre.USAGES}, 100.0))


def test_une_barre_qui_recule_dit_une_seule_cause(jouee):
    """« Vos gens s'y appliquent moins, ou ont moins de quoi le faire » : « ce "ou" n'est pas une raison »."""
    vus = 0
    for t in jouee.tribes.values():
        if t.savoir is None:
            continue
        for e in arbre_lu.prochains(jouee, t.id, 6):
            if e.marque and not e.ouvert:
                vus += 1
                raison = arbre_lu.recule_par(jouee, t.id, e)
                assert raison and " ou ont " not in raison, raison
    assert vus > 20


def test_un_geste_se_compare_a_son_metier(jouee):
    """« L'hameçon : Javelot de chasse rend mieux. »"""
    s = jouee.tribes[1].savoir
    assert arbre_lu._rend_mieux(s, "hamecon") == f"{iv.reine(s, 'pecher').nom} rend mieux"


def test_su_au_premier_jour_ne_se_dit_que_de_ce_qui_l_etait(jouee):
    """La fronde de la premiere quinzaine : « su au premier jour », et « vos gens savent faire : la fronde »."""
    for t in jouee.tribes.values():
        if t.savoir is None:
            continue
        vue = arbre_lu.lire(jouee, t.id)
        for x in t.savoir.techniques:
            nd = vue.noeuds.get(vue.une.get(x.n, x.n))
            if nd is not None and nd.n == x.n and nd.quand <= 0:
                assert x.d_ou in ("origine", "recu"), (x.nom, x.d_ou)


def test_les_semaines_en_cote_disent_la_case():
    st = _partie(0)
    t = st.tribes[1]
    cond = next(c for c in tech.TECHS["pirogue"].conds if c.kind == "weeks")
    assert "case Côte" in learning.cond_progress(st, t, cond, False)[2]


def test_une_partie_rouverte_sait_encore_pourquoi(jouee):
    """Un champ ajoute et oublie de la sauvegarde : l'ecran disait la raison, puis ne la disait plus, une fois la partie rouverte."""
    s = iv.copie(jouee.tribes[1].savoir)
    s.passees.append(iv.Facon(8001, "tailler", "bete", ("*main", "lancer"), usage="frapper", ne=1, fin=9, effet=(("frapper", 7),), nom="Cavalerie", laisse="-mobile"))
    assert iv.de_json(iv.en_json(s)) == s
    for cls, noms in ((iv.Technique, iv._T), (iv.Facon, iv._F), (iv.Generation, iv._R), (iv.Specialite, iv._S)):
        assert set(noms) == set(cls.__dataclass_fields__), cls


def test_ce_qui_est_pret_passe_avant_ce_que_la_terre_n_a_pas():
    """« La liste montre le feutre (pas de laine ici) et cache la corde, a qui rien ne manque » (le dixieme joueur neuf)."""
    lot = [e for e in arbre_lu.horizon(_partie(0), 1, 14) if not e.ouvert and not e.essaye]
    absents = [i for i, e in enumerate(lot) if "absent de vos terres" in e.manque]
    prets = [i for i, e in enumerate(lot) if e.manque in (arbre_lu.SUFFIT, arbre_lu.PRET)]
    assert prets and (not absents or max(prets) < min(absents))


def test_une_pirogue_refaite_ne_s_appelle_pas_radeau():
    """« Pirogue de pêche à balancier : meilleure l'an 3, le radeau encore plus léger » (deux joueurs neufs)."""
    x = iv.Generation(1, "radeau", 2, "leger", "pecher", 1, 1)
    assert noms.generation(x) == "Le radeau plus léger, 2e génération"
    assert noms.generation(x, (), ("*bras", "radeau")) == "Le radeau plus léger, 2e génération"
    assert noms.generation(x, (), ("*bras", "radeau+coque", "balancier")) == "La pirogue plus légère, 2e génération"


def test_rien_ne_s_annonce_a_des_siecles_de_distance(jouee):
    """« En vue ici : le panneau solaire », chez des gens en tentes de peaux (le dixieme joueur neuf)."""
    for t in jouee.tribes.values():
        if t.savoir is None:
            continue
        gr = iv.grandeurs(t.savoir)
        for u in arbre.USAGES:
            e = arbre_lu.en_vue(jouee, t.id, u)
            if e is not None:
                assert all(v - gr[k] <= max(arbre_lu.ECART, (1 - arbre_lu.PROCHE) * v) + 1e-9 for k, v in GESTES[e.cle].veut.items()), (t.name, u, e.geste)


def test_une_cause_est_ce_que_l_on_voit_a_gauche():
    """« Vos gens marchent moins », dit d'un peuple dont cent personnes traversent le pays (le dixieme joueur neuf, 2026-12-30)."""
    avant = {u: 0.07 for u in arbre.USAGES}
    assert iv.ce_qui_change("mobile", False, {**avant, "cultiver": 0.20, "chasser": 0.05}, avant) == "+cultiver"
    assert iv.ce_qui_change("mobile", True, {**avant, "cultiver": 0.01}, avant) == "-cultiver"
    assert iv.ce_qui_change("mobile", False, avant, avant) == "" == iv.ce_qui_change("foule", True, avant, avant)
    assert arbre.CHANGE["+cultiver"] == "plus de champs" and not any("march" in x for x in arbre.CHANGE.values())


def _aux_champs(jouee):
    """Le premier peuple, qui se met tout entier aux champs apres une vie de chasse : (son savoir, sa situation, la date)."""
    t = jouee.tribes[1]
    s = iv.copie(t.savoir)
    c = arbre.contexte(jouee, t)
    d = {u: 0.02 for u in arbre.USAGES} | {"cultiver": 0.6, "garder": 0.14}
    c = c._replace(direction=d, vie=iv.vie_de(d, c.gens))
    s.coutume = {**c.vie, "mobile": 0.9}
    s.hier = {**s.hier, "vie": {**c.vie, "mobile": 0.5}}
    s.avant = {u: 0.07 for u in arbre.USAGES}
    f = iv.Facon(8100, "tailler", "bete", ("*main", "monter", "suivre"), usage="frapper", ne=arbre.date_de(jouee) - 3 * iv.AN, effet=(("frapper", 7),), nom="Cavalerie")
    s.facons["tailler"] = {**s.facons.get("tailler", {}), "bete": f}
    return s, c, arbre.date_de(jouee)


def test_ce_que_l_on_va_laisser_se_dit_avant(jouee):
    """« Personne ne m'a prévenu » : la premiere demande du dixieme joueur neuf."""
    s, c, date = _aux_champs(jouee)
    assert ("tailler", "bete") in [x for _p, x in iv.menacees(s, c, date)]
    s.facons["tailler"]["bete"].ne = date - 5
    assert ("tailler", "bete") not in [x for _p, x in iv.menacees(s, c, date)], "ce qui vient de naitre se garde un an"
    s.facons["tailler"]["bete"].ne = date - 3 * iv.AN
    s.hier["vie"] = {**c.vie, "mobile": c.vie["mobile"] - 0.1}
    assert ("tailler", "bete") not in [x for _p, x in iv.menacees(s, c, date)], "la vie y revient : on ne laisse pas cela maintenant"


def test_l_avertissement_dit_quoi_pourquoi_et_que_faire(jouee, monkeypatch):
    s, c, _date = _aux_champs(jouee)
    t = jouee.tribes[1]
    garde = t.savoir
    t.savoir = s
    monkeypatch.setattr(arbre, "contexte", lambda *a, **k: c)
    try:
        change, vont, metiers = arbre_lu._menaces(jouee, t)
    finally:
        t.savoir = garde
    assert change == "plus de champs" and "Cavalerie" in [f.nom for f in vont]
    assert metiers == ["elever", "chasser"]


def test_la_comparaison_ne_repart_pas_de_zero_au_jour_de_l_an(jouee):
    """« Les 11 points perdus a l'automne ont disparu de l'ecran en semaine 2 »."""
    st = persist.loads_game(persist.dumps_game(jouee), planets.load("ondesie"))[0]
    t, ages = st.tribes[1], []
    for _ in range(60):
        sim.tick(st)
        ages.append(arbre.date_de(st) - t.savoir.hier["date"])
    assert min(ages[30:]) >= iv.AN // 2 - 1 and max(ages[30:]) <= iv.AN + 1, ages
    assert "il y a" in arbre_lu.depuis(st, t.savoir)


def test_les_parts_d_un_nombre_font_le_nombre(jouee):
    """« 6 + 4 + 4 + 17 = 31, pas 40 »."""
    vus = 0
    for t in jouee.tribes.values():
        if t.savoir is None:
            continue
        for m in arbre_lu.lire(jouee, t.id).metiers:
            if m.effet and m.apports:
                somme = sum(arbre_lu.nombre(dit) for _nom, dit in m.apports[:3]) + arbre_lu.nombre(m.deja) + arbre_lu.nombre(m.reste)
                total = arbre_lu.nombre(m.effet)
                vus += 1
                assert abs(somme - total) < 0.15 or not m.reste and abs(somme) > abs(total), (t.id, m.id, m.effet, m.apports, m.deja, m.reste)
    assert vus
