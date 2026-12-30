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
    assert dit == "Vos gens ont changé de vie. Moins de chasse et de troupeaux, et ils ont laissé : cavalerie."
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


def _laissee_puis(jouee, mobile: float, coutume: float, depuis: int = iv.AN):
    """Un peuple a cheval qui avait laisse sa cavalerie en se fixant : sa vie d'aujourd'hui, et celle de ces dernieres annees."""
    t = jouee.tribes[1]
    s, date = iv.copie(t.savoir), arbre.date_de(jouee)
    c = arbre.contexte(jouee, t)
    c = c._replace(vie={**c.vie, "mobile": mobile})
    s.coutume = {**c.vie, "mobile": coutume}
    for l in ("suivre", "apprivoiser", "monter"):
        s.maitrise[l] = 1.0
    f = iv.Facon(8001, "frapper", "bete", ("*gibier", "suivre", "apprivoiser", "monter"), usage="frapper", ne=1, fin=date - depuis, effet=(("frapper", 21),), nom="Cavalerie", dit="On se bat à cheval", laisse="-mobile")
    s.passees = [f]
    s.facons = {**s.facons, "frapper": {q: x for q, x in s.facons.get("frapper", {}).items() if q != "bete"}}
    return s, c, date, f


def test_revenir_a_sa_vie_d_avant_rend_ce_qu_elle_avait_fait_laisser(jouee):
    """« Après un an de troupeaux, les nombres reviennent ; la chasse à cheval et la cavalerie, non » (le onzieme joueur neuf, 2026-12-30)."""
    s, c, date, f = _laissee_puis(jouee, 0.9, 0.1)
    assert [x.nom for _v, x in iv.retrouvables(s, c, date)] == ["Cavalerie"]
    # Ni quand la vie n'a pas bouge, ni le lendemain, ni huit ans apres.
    for mobile, coutume, depuis in ((0.1, 0.1, iv.AN), (0.1, 0.9, iv.AN), (0.9, 0.1, 2), (0.9, 0.1, iv.REPRISE)):
        autre, d, quand, _f = _laissee_puis(jouee, mobile, coutume, depuis)
        assert iv.retrouvables(autre, d, quand) == [], (mobile, coutume, depuis)


def test_une_chose_reprise_garde_son_nom_et_son_passe(jouee, monkeypatch):
    s, c, date, f = _laissee_puis(jouee, 0.9, 0.1)
    monkeypatch.setattr(iv, "tient", lambda *_a: True)
    quand = date - date % 6
    ((genre, x),) = iv._retrouve(s, c, iv.grandeurs(s), quand)
    assert genre == "retrouvee" and x.nom == f.nom and x.n != f.n and x.ne == quand and not x.fin and not x.laisse
    assert s.passees == [f] and s.facons["frapper"]["bete"] is x, "l'arbre montre le temps ou on l'avait laissee"
    assert iv._retrouve(s, c, iv.grandeurs(s), quand) == [], "une seule fois"
    assert iv.de_json(__import__("json").loads(__import__("json").dumps(iv.en_json(s)))) == s
    assert nouvelles.on_screen("Vos gens reprennent : cavalerie. Cela va de nouveau avec leur vie.")


def test_la_flamme_dit_ce_que_l_on_reprendrait(jouee, monkeypatch):
    """« Rien de neuf en vue » : la flamme se taisait sur ce que l'on avait perdu."""
    from src.kora import render_arbre
    monkeypatch.setattr(arbre_lu, "a_retrouver", lambda _st, _t, u: ["Cavalerie", "Chasse à cheval"] if u == "elever" else [])
    assert any(x[0] == "Ils y reprendraient : cavalerie ; chasse à cheval." for x in render_arbre._attendre(jouee, "elever"))
    assert not any("reprendraient" in x[0] for x in render_arbre._attendre(jouee, "pecher"))


def test_trop_peu_de_mains_dit_combien_de_gens(jouee):
    """« Et plus de gens », a cote de « un peuple de 180 : atteint » : combien ?"""
    import math
    assert arbre_lu.y_mener("garder", math.inf, 883) == "encourager : les réserves (dès 890 gens)"
    assert "plus de mains" in arbre_lu.y_mener("garder", math.inf)
    # « Encourager les réserves, et être 1700 », a 386 personnes : ce n'est pas un conseil ; et « encourager » se tait quand c'est fait.
    assert arbre_lu.y_mener("garder", math.inf, 1700, 386) == arbre_lu.NOMBREUX and arbre_lu.y_mener("garder", math.inf, 700, 386) == "il faudrait être environ 700" and arbre_lu.hors_de_portee(math.inf, 1700, 386)
    assert arbre_lu.y_mener("garder", math.inf, 450, 386, deja=True) == "continuer : les réserves (dès 450 gens)"
    assert not arbre_lu.hors_de_portee(0.5, 1700, 386) and arbre_lu.y_mener("garder", 1.0, deja=True) == "continuer : les réserves (un an environ)"
    t = jouee.tribes[1]
    s = t.savoir
    l = next(l for l in iv.gestes_du_metier(s, "chasser") if s.maitrise.get(l, 0.0) > 0.3)
    n = [arbre.gens_qu_il_faut(jouee, t, "chasser", l, x) for x in (1.0, 2.0, 3.0)]
    assert 0 < n[0] < n[1] < n[2]


def test_deux_conditions_la_plus_longue_compte(jouee, monkeypatch):
    """« Le bateau de planches : la précision des mains, quelques mois » ; sept mois apres : « il y faut la dureté des outils »."""
    vues = []
    vrai = arbre.chemin

    def chemin(state, tribe, s, buts, attendu=""):
        out = vrai(state, tribe, s, buts, attendu)
        vues.append((attendu, out[2]))
        return out
    monkeypatch.setattr(arbre, "chemin", chemin)
    c, s = arbre.contexte(jouee, jouee.tribes[1]), jouee.tribes[1].savoir
    gr, bouts = iv.grandeurs(s), iv.bouts_de(s, c)
    deux = [l for l, g in GESTES.items() if s.maitrise.get(l, 0.0) <= 0.05 and any(q in bouts for q in g.prend) and not iv.sans(l, c) and sum(gr[k] < v for k, v in g.veut.items()) == 2
            and min(gr[k] / v for k, v in g.veut.items()) >= arbre_lu.PROCHE and iv.sied(l, c) >= 0.7]
    arbre_lu._horizon(jouee, jouee.tribes[1], 14)
    assert len(vues) >= 2 * len(deux)


def test_la_meme_chose_ne_nait_pas_deux_fois(jouee):
    """« Javelot de chasse à crochet », deux fois sur la meme rangee : les memes gestes, dont deux n'en faisaient plus qu'un."""
    for t in jouee.tribes.values():
        if t.savoir is None:
            continue
        lot = [(x.usage, iv.plat(x.chaine)) for x in t.savoir.techniques if not x.morte and x.part >= 0.02]
        assert len(lot) == len(set(lot)), t.name


def test_ce_qui_n_a_pas_bouge_cette_annee_vient_d_autrefois(jouee, monkeypatch):
    """« Votre vie change : moins de pêche », de 14,1 a 13,8 % (le onzieme joueur neuf, 2026-12-30) : le joueur lisait 14 et 14."""
    t = jouee.tribes[1]
    s = t.savoir
    hote, q, f = next((h, q, f) for h, fs in s.facons.items() for q, f in fs.items() if f.nom)
    monkeypatch.setattr(iv, "mue", lambda _s, _c: 0.5)
    monkeypatch.setattr(iv, "menacees", lambda _s, _c, _d: [(1.0, (hote, q))])
    monkeypatch.setattr(iv, "_ne_va_plus", lambda _ch, _v, _a: "-eau")
    monkeypatch.setattr(f, "effet", [("pecher", 20)])
    c = arbre.contexte(jouee, t)
    p = c.direction.get("pecher", 0.0)
    monkeypatch.setattr(s, "avant", {**c.direction, "pecher": p + 0.003})
    assert arbre_lu._menaces(jouee, t)[0] == "moins de pêche qu'autrefois"
    monkeypatch.setattr(s, "avant", {**c.direction, "pecher": p + 0.05})
    assert arbre_lu._menaces(jouee, t)[0] == "moins de pêche"


def test_un_detour_d_un_an_ne_coute_pas_pour_toujours(jouee):
    """Un an de troupeaux, puis le retour aux reserves : trois choses laissees, et rien ne revenait (le onzieme joueur neuf, 2026-12-30). En un an, leurs
    habitudes n'avaient pas bouge : c'est au jour ou ils l'ont laissee que la vie d'aujourd'hui se compare."""
    s, c, date, f = _laissee_puis(jouee, 0.5, 0.5)
    assert iv.retrouvables(s, c, date) == [], "une vieille partie ne sait pas comment elle allait ce jour-la : la regle d'avant"
    f.allait = sum(iv.convient(l, {**c.vie, "mobile": 0.0}) for l in iv.plat(f.chaine)[1:])
    assert [x.nom for _v, x in iv.retrouvables(s, c, date)] == ["Cavalerie"]
    f.allait = sum(iv.convient(l, c.vie) for l in iv.plat(f.chaine)[1:])
    assert iv.retrouvables(s, c, date) == [], "leur vie est celle du jour ou ils l'ont laissee"
    assert iv.de_json(__import__("json").loads(__import__("json").dumps(iv.en_json(s)))).passees == [f], "la partie s'en souvient"


def test_on_ne_laisse_pas_ce_que_le_chef_ramene(jouee):
    """« Plus de troupeaux : ils ont laissé la réserve en bois », quatre semaines apres le retour aux reserves : le conseil de l'ecran etait suivi."""
    t = jouee.tribes[1]
    s, date = iv.copie(t.savoir), 10 * iv.AN
    c = arbre.contexte(jouee, t)
    s.hier, s.vise = {}, ()
    s.coutume = {**c.vie, "mobile": -0.9}
    c = c._replace(vie={**c.vie, "mobile": 0.9})
    s.facons = {"garder": {"lieu": iv.Facon(8002, "garder", "lieu", ("*sol", "modeler", "cuire", "engranger"), usage="garder", ne=1, nom="Jarres au grenier")}}
    assert len(iv.menacees(s, c, date)) == 1
    s.vise = ("garder", 0, ())  # les reserves : une vie plus sur place
    assert iv.menacees(s, c, date) == []
    s.vise = ("elever", 0, ())
    assert len(iv.menacees(s, c, date)) == 1


def test_quand_il_ne_manque_que_des_mains_cela_se_dit(jouee, monkeypatch):
    """« La charpente » a 96 %, le métal a 85 %, chez 213 paysans d'une vieille partie, et une liste presque vide : il ne manquait que des mains (2026-12-30)."""
    import math
    vrai = arbre.chemin
    monkeypatch.setattr(arbre, "chemin", lambda *a, **k: (*vrai(*a, **k)[:2], math.inf))
    monkeypatch.setattr(iv, "peut", lambda *_a: False)
    dits = [e for e in arbre_lu._horizon(jouee, jouee.tribes[1], 30) if e.manque == arbre_lu.DES_GENS]
    assert dits and not any(e.a for e in dits), "sans barre : aucun métier ne la ferait monter jusqu'au bout"
    assert all(arbre_lu.trop_peu(e) or " (dès " in e.mene[0] for e in dits), [e.mene for e in dits]


def test_une_chose_neuve_s_essaie_la_ou_l_on_vit(jouee):
    """« La voile · 100 % · tout est prêt », en pleine steppe, onze semaines apres avoir quitte la riviere : l'eau dans la memoire de la terre, le vent
    dans la steppe (le douzieme joueur neuf, 2026-12-30). Ce que l'on fait deja, lui, ne change pas."""
    t = jouee.tribes[1]
    avant, tick = dict(t.terre), jouee.tick_count
    s = iv.copie(t.savoir)
    s.maitrise.pop("greer", None)
    try:
        t.terre.update(rive=tick, vent=tick, bois=tick)
        c = arbre.contexte(jouee, t)
        assert not iv.loin_d_ici("greer", c) and not iv.loin_d_ici("radeau", c)
        t.terre.update(rive=tick - 11, bois=tick - 11, gibier=tick, herbe=tick)
        c = arbre.contexte(jouee, t)
        assert "rive" in c.pays and iv.loin_d_ici("greer", c) and iv.loin_d_ici("radeau", c)
        assert not iv.sans("radeau", c), "la terre d'hier suffit à garder ce que l'on fait"
        s.maitrise.update(greer=0.0)
        assert not iv.peut(s, c, {k: 99.0 for k in iv.grandeurs(s)}, "greer")
        s.maitrise.update(greer=0.5)
        assert iv.peut(s, c, iv.grandeurs(s), "greer")
    finally:
        t.terre.clear()
        t.terre.update(avant)


def test_faute_d_obsidienne_la_chose_change_de_nom_et_cela_se_dit(jouee):
    """« Vos gens n'ont plus d'obsidienne », et neuf mois apres 98 % des guerriers portaient le « Javelot à pointe d'obsidienne » (le douzieme joueur neuf)."""
    t = jouee.tribes[1]
    s = iv.copie(t.savoir)
    pays = (arbre.contexte(jouee, t).pays | {"obsidienne", "silex", "bois", "gibier"}) - {"cuivre", "fer"}
    avec = arbre.contexte(jouee, t)._replace(pays=pays, matieres=iv.matieres_de(pays, s))
    x = next(y for y in s.techniques if y.usage == "frapper" and not y.morte)
    for y in s.techniques:
        y.nom = y.nom or "Autre"
    x.chaine, x.nom = ("*main", "tailler", "lancer"), ""
    arbre.nommer(s, avec)
    vieux = x.nom
    assert "obsidienne" in vieux
    sans = avec._replace(pays=pays - {"obsidienne"}, matieres=iv.matieres_de(pays - {"obsidienne"}, s))
    dits = dict(arbre.renommer(s, sans, ["obsidienne"]))
    assert "obsidienne" not in x.nom and x.jadis == vieux and dits[vieux] == x.nom
    assert not arbre.renommer(s, sans, ["obsidienne"]), "une seule fois"
    metier = next(m for m in arbre_lu.lire(jouee, 1).metiers if m.id == "frapper")
    assert any(vieux in p for p in arbre_lu._pourquoi(metier, x, False))


def test_un_enclos_n_est_pas_un_sacrifice():
    """« Vos gens savent faire : l'enclos (sacrifice de chevaux) », « le mur de pierre (pierres sacrées) » (le douzieme joueur neuf)."""
    f = iv.Facon(1, "chanter", "bete", ("*gibier", "suivre", "parquer"), usage="croire", nom="Sacrifice de chevaux")
    assert arbre._su("parquer", f) == f"{noms.geste('parquer')} (pour : sacrifice de chevaux)"
    f.nom = "Fronde de chasse"
    assert arbre._su("fronder", f) == f"{noms.geste('fronder')} (fronde de chasse)"


def test_un_village_d_une_vieille_partie_n_a_que_sa_terre():
    """Un an apres l'ouverture d'une vieille partie : « plus d'ocre, plus d'obsidienne, plus de chèvres », la meme semaine (le douzieme joueur neuf)."""
    st, bande = _state()
    t = st.tribes[1]
    assert sites.make_camp(st, 1) is not None and villages.found(st, 1) is not None
    t.practice = {**t.practice, "res:obsidienne": 40, "res:etain": 40, "jungle": 40}
    for b in [b for b in st.bands.values() if b.tribe_id == 1 and not b.village]:
        del st.bands[b.id]
    arbre.allumer(st)
    site = arbre.site_of(st, bande)
    _sols, pres = learning.autour(st, bande)
    assert site is not None
    assert "etain" in t.terre if "etain" in pres else "etain" not in t.terre
    assert ("obsidienne" in t.terre) == ("obsidienne" in pres)


def test_loin_de_l_eau_on_ne_vit_pas_pres_de_l_eau(jouee):
    """« Vos gens vivent près de l'eau », pêche 16 %, en pleine savane, sous « Bientôt plus de rive » (le douzieme joueur neuf)."""
    t = jouee.tribes[1]
    avant = dict(t.terre)
    try:
        t.terre = {**avant, "rive": jouee.tick_count}
        assert any(u == "pecher" and x > 0.02 for u, x, _p in arbre.situation(jouee, t))
        t.terre = {**avant, "rive": jouee.tick_count - 20}
        assert not any(u == "pecher" for u, _x, _p in arbre.situation(jouee, t))
        assert arbre.il_manque(jouee, t, "pecher") == "Vos gens vivent loin de l'eau."
        assert arbre.direction_de(jouee, t)["pecher"] > 0.0, "la terre s'en souvient un an : on ne desapprend pas en trois semaines"
    finally:
        t.terre = avant


def test_quand_les_gens_manquent_on_dit_le_geste_qui_en_demande_le_moins(jouee, monkeypatch):
    """« Il y faut un peuple bien plus nombreux » : la couture demandait 3 240 personnes, la peche 219, et ils etaient 204 (le douzieme joueur neuf)."""
    t = jouee.tribes[1]
    s = iv.copie(t.savoir)
    faits = [l for l in s.maitrise if s.maitrise[l] > 0.3][:12]
    u, l, ans = arbre.chemin(jouee, t, s, {m: (9.0, 9.0) for m in faits}, "vetir")
    assert ans == float("inf")
    besoins = [arbre.gens_qu_il_faut(jouee, t, v, m, 3.0) for v in arbre.USAGES for m in faits if m in iv.gestes_du_metier(s, v)]
    assert arbre.gens_qu_il_faut(jouee, t, u, l, 3.0) <= 1.6 * min(b for b in besoins if b)


def test_pas_de_bateau_sans_eau_meme_apres_un_an(jouee):
    """« Son idée fait son chemin : le balancier (on met un flotteur à côté de la pirogue) », apres un an de savane (le douzieme joueur neuf)."""
    c = arbre.contexte(jouee, jouee.tribes[1])._replace(pays=frozenset({"herbe", "bois", "gibier"}), ici=frozenset({"herbe", "gibier"}))
    assert iv.loin_d_ici("balancier", c) and iv.loin_d_ici("coque", c) and iv.loin_d_ici("radeau", c)
    assert not iv.loin_d_ici("balancier", c._replace(ici=c.ici | {"rive"})) and not iv.loin_d_ici("tailler", c)
