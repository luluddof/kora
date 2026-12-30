"""L'arbre qui pousse dans la partie (src/kora/arbre.py, arbre_lu.py) : il remplace la recherche."""
import dataclasses
import copy
import types

import pytest

from src.kora import approach, arbre, arbre_lu, batiments, chiefs, commands, diplo, events, inventer as iv, learning, noms, persist, planets, sim, systems, tech
from src.kora.gestes import GESTES, USAGES
from test_villages import _village


def _partie(ans: int = 0, graine: int = 11, vivant: bool = True):
    st = sim.new_game(planets.load("ondesie"), setup={"seed": graine, "vivant": vivant})
    for _ in range(round(52 * ans)):
        sim.tick(st)
        assert not st.last_error, st.last_trace
    return st


@pytest.fixture(scope="module")
def jouee():
    return _partie(1)


def _nomade_qui_seme():
    """Un peuple qui seme un peu et seche ses vivres, a qui il manque de quoi fonder un village."""
    st = _partie(3)
    t = st.tribes[1]
    s = iv.copie(t.savoir)
    s.semes = [k for k in arbre.MARQUES if k != "sedentarite"][:8]
    s.techniques = [x for x in s.techniques if x.usage != "cultiver"] + [iv.Technique(9001, "cultiver", ("*sol", "semer"), part=0.5), iv.Technique(9002, "cultiver", ("*sol", "semer", "fumer_terre"), part=0.5)]
    s.maitrise.update({"semer": 0.8 * arbre.besoin(s, "sedentarite"), "tente": 5.0})
    s.maitrise.pop("secher", None), s.maitrise.pop("enfouir", None)
    t.savoir = s
    return st, t


def test_ce_que_l_on_encourage_ne_recule_plus():
    """Trois ans a suivre le conseil de l'ecran, et « Fonder un village » reculait de 84 a 78 % : d'autres savoirs relevaient la barre plus vite que
    les mains n'apprenaient (le troisieme joueur neuf, 2026-12-29)."""
    st, t = _nomade_qui_seme()
    s = t.savoir
    avant = arbre.ou_en_est(s, "sedentarite", "semer", arbre.elan_de(s))
    arbre._tenir_la_barre(s, "cultiver")
    s.semes = s.semes + ["roue", "cite", "steppe"]
    assert arbre.ou_en_est(s, "sedentarite", "semer", arbre.elan_de(s)) == avant, "trois savoirs de plus : la barre de ce que l'on encourage reste"
    s.vise = ()
    assert arbre.ou_en_est(s, "sedentarite", "semer", arbre.elan_de(s)) < avant - 0.05, "sans encourager, elle monte comme les autres"
    # Et ce que l'on encourage ne s'oublie pas, le temps que les mains arrivent.
    c = arbre.contexte(st, t)._replace(direction={u: 0.0 for u in arbre.USAGES})
    s.vise, x = ("cultiver", 16, ()), s.maitrise["semer"]
    iv.pratiquer(s, c)
    assert s.maitrise["semer"] == x
    s.vise = ()
    iv.pratiquer(s, c)
    assert s.maitrise["semer"] < x


def test_changer_de_facon_ne_fait_pas_reculer_ce_que_l_on_encourage():
    """Ses gens passaient de l'impot a une facon plus neuve de s'accorder : ce que le chef encourageait tombait de 86 a 57 % en une saison."""
    st, t = _nomade_qui_seme()
    s = t.savoir
    s.semes = [k for k in arbre.MARQUES if k != "sedentarite"][:18]  # assez de savoirs pour que la barre ait monte
    s.techniques[-2].part, s.techniques[-1].part = 1.0, 0.0  # tous sement, comme leurs parents
    arbre._tenir_la_barre(s, "cultiver")
    avant = arbre.ou_en_est(s, "sedentarite", "semer", arbre.elan_de(s))
    s.techniques[-2].part, s.techniques[-1].part = 0.2, 0.8  # la terre engraissee les gagne : « semer » n'est plus le dernier geste
    arbre._tenir_la_barre(s, "cultiver")
    assert arbre.ou_en_est(s, "sedentarite", "semer", arbre.elan_de(s)) == avant
    relu = iv.de_json(iv.en_json(s))
    assert relu.vise == s.vise and "semer" in relu.vise[2], "la partie rechargée dit pareil"
    arbre._tenir_la_barre(s, "")
    assert arbre.ou_en_est(s, "sedentarite", "semer", arbre.elan_de(s)) < avant


def test_le_conseil_se_calcule_et_se_tient():
    """L'ecran disait « encourager les champs », et c'etaient les reserves qui menaient au village. Le conseil suit la regle du jeu : le suivre y mene,
    dans le temps annonce."""
    st, t = _nomade_qui_seme()
    u, l, ans = arbre.qui_y_mene(st, t, t.savoir, "sedentarite", arbre._GROUPES["sedentarite"][0])
    assert (u, l) == ("cultiver", "semer") and 0.0 < ans < arbre.LOIN_DEVANT, (u, l, ans)
    t.encourage = u
    fait = 0
    while "sedentarite" not in t.savoir.tenus and not arbre.sait_faire(t.savoir, "sedentarite") and fait < 2 * ans * arbre.AN + arbre.AN:
        s = iv.copie(t.savoir)
        vise = arbre.direction_de(st, t, dans=fait / arbre.AN)
        s.direction = {k: (1 - arbre.HABITUDE) * s.direction.get(k, vise[k]) + arbre.HABITUDE * vise[k] for k in arbre.USAGES}
        arbre._tenir_la_barre(s, u)
        iv.pratiquer(s, arbre.contexte(st, t, s.direction))
        t.savoir = s
        fait += 1
    assert arbre.sait_faire(t.savoir, "sedentarite") and abs(fait / arbre.AN - ans) < 0.25 + 0.25 * ans, (fait / arbre.AN, ans)
    # Personne ne fait ces gestes : aucun metier n'y mene encore.
    assert arbre.qui_y_mene(st, t, t.savoir, "sedentarite", ("parquer",))[0] == ""


def test_ce_que_l_arbre_montre_se_demande_par_son_nom():
    """Le jeu demandait « les semailles » a qui avait un champ sous les yeux (le troisieme joueur neuf : cinq « contradictions »)."""
    st, t = _nomade_qui_seme()
    a = arbre_lu.ancien(st, 1, "sedentarite")
    mot, fait, part = a.besoins[0]
    assert not fait and mot.startswith(arbre_lu.ENCORE) and 0.7 < part < 1.0, a.besoins
    assert arbre_lu.manque(st, 1, "sedentarite").startswith(arbre_lu.ENCORE)
    assert "il faut" not in mot and "les semailles" not in mot, mot


def test_eteint_rien_ne_change():
    st = _partie(0.1, vivant=False)
    assert not arbre.allume(st) and all(t.savoir is None for t in st.tribes.values())
    assert arbre_lu.lire(st, 1) is None and arbre.cran(st.tribes[1]) is None


def test_chaque_peuple_a_son_arbre_des_le_premier_jour():
    st = _partie()
    for t in st.tribes.values():
        if arbre.gens_de(st, t.id):
            assert t.savoir is not None and abs(sum(t.savoir.direction.values()) - 1.0) < 1e-6


def test_la_direction_vient_de_la_vie(jouee):
    """Des soldats partis, une guerre, des routes : la part des mains bouge ; encourager un metier aussi."""
    moi = jouee.tribes[1]
    avant = arbre.direction_de(jouee, moi)
    assert arbre.encourager(jouee, 1, "garder")
    apres = arbre.direction_de(jouee, moi)
    assert apres["garder"] > 1.3 * avant["garder"] and apres["chasser"] < avant["chasser"]
    assert arbre.encourager(jouee, 1, "garder") and moi.encourage == ""


def test_ce_qu_un_peuple_choisit_pousse_son_arbre(jouee):
    """Le caractere du chef, son approche des autres, la fete, une bataille recente : chacun deplace les mains, et dit pourquoi."""
    st, _ = persist.loads_game(persist.dumps_game(jouee), planets.load("ondesie"))
    t = next(t for t in st.tribes.values() if t.id != 1 and arbre.gens_de(st, t.id) > 20)
    t.approach, t.feast_until = "", -1
    t.terre.pop("combat", None)
    chiefs.chief_of(st, t.id).traits = ()
    avant = arbre.direction_de(st, t)
    pays = arbre.pays_de(st, t)

    t.approach = "conquerant"
    assert arbre.direction_de(st, t)["frapper"] > 2 * avant["frapper"]
    t.approach = "marchand"
    assert arbre.direction_de(st, t)["echanger"] > 2 * avant["echanger"] or "voisins" not in pays, "sans voisin, un marchand n'a personne (le neuvieme joueur neuf)"
    t.approach = ""

    chiefs.chief_of(st, t.id).traits = ("sage",)
    assert arbre.direction_de(st, t)["retenir"] > 1.5 * avant["retenir"]
    chiefs.chief_of(st, t.id).traits = ()

    t.feast_until = st.tick_count + 10
    assert arbre.direction_de(st, t)["croire"] > avant["croire"]
    t.feast_until = -1

    t.terre["combat"] = st.tick_count  # une bataille d'aujourd'hui : on s'en souvient trois ans, puis plus
    assert arbre.direction_de(st, t)["frapper"] > 1.5 * avant["frapper"]
    assert arbre.pays_de(st, t) == pays, "un souvenir n'est pas une chose de la terre"
    t.terre["combat"] = st.tick_count - arbre.SOUVENIR
    assert arbre.direction_de(st, t) == avant


def test_ce_que_l_on_batit_pousse_l_arbre():
    """Tout batiment du jeu pousse un metier qui existe."""
    assert set(arbre.BATI) == set(batiments.BUILDINGS)
    assert all(u in USAGES for lot in (arbre.BATI, arbre.APPROCHE) for v in lot.values() for u, _x in v)
    assert set(arbre.APPROCHE) == set(approach.APPROACHES)
    assert all(u in USAGES and t in chiefs.TRAITS for t, (u, _x) in arbre.CHEF.items())


def test_plus_rien_a_etudier(jouee):
    assert learning.available(jouee, 1) == []
    assert all(t.learning is None for t in jouee.tribes.values())


def test_l_ordre_encourager(jouee):
    r = commands.apply(jouee, commands.make(1, "encourager", "porter"))
    assert r["msg"] == "" and jouee.tribes[1].encourage == "porter"
    assert commands.apply(jouee, commands.make(1, "encourager", "nimporte"))["msg"]
    commands.apply(jouee, commands.make(1, "encourager", "porter"))
    assert jouee.tribes[1].encourage == ""


def test_les_inventions_changent_les_nombres(jouee):
    """Un metier qui rend plus change les nombres du jeu ; une marque seule n'ouvre que ce qu'elle ouvre."""
    a = tech.bonuses_of(frozenset(), tuple(0.0 for _ in USAGES))
    b = tech.bonuses_of(frozenset(), tuple(0.6 for _ in USAGES))
    assert b.combat > a.combat and b.field_yield > a.field_yield and b.stock_weeks > a.stock_weeks
    assert all(b.food[k] > a.food.get(k, 1.0) for k in b.food)
    for u, noms in arbre.NOMBRES.items():
        assert noms and all(n in arbre.PLEINS for n in noms), u


def test_l_ecran_lit_l_arbre(jouee):
    vue = arbre_lu.lire(jouee, 1)
    assert [m.id for m in vue.metiers] == list(USAGES)
    for n, nd in vue.noeuds.items():
        assert nd.n == n and nd.nom and nd.dit and vue.de <= max(nd.an, vue.de) <= vue.a
        assert nd.parent == 0 or nd.parent in vue.noeuds
        assert nd.vient == 0 or nd.vient in vue.noeuds
        f = arbre_lu.detail(jouee, 1, n)
        assert f is not None and f.chaine and f.raison
    for h in arbre_lu.horizon(jouee, 1):
        assert h.ouvert or h.essaye or h.manque and h.mene and 0.0 <= h.a < 1.0
    assert arbre_lu.lire(jouee, 1) is vue  # garde tant que rien ne bouge


def test_lire_ne_change_pas_la_partie(jouee):
    avant = persist.dumps_game(jouee)
    arbre_lu._GARDE.clear()
    arbre_lu.lire(jouee, 1), arbre_lu.horizon(jouee, 1), arbre_lu.ailleurs(jouee, 1)
    assert persist.dumps_game(jouee) == avant


def test_sauver_puis_continuer_donne_la_meme_partie():
    st = _partie(0.5)
    texte = persist.dumps_game(st)
    autre, _vue = persist.loads_game(texte, planets.load("ondesie"))
    for _ in range(8):
        sim.tick(st), sim.tick(autre)
    for t in st.tribes.values():
        assert t.savoir == autre.tribes[t.id].savoir, t.name


def test_une_vieille_partie_garde_ce_qu_elle_savait():
    """Une partie d'avant l'arbre s'ouvre : ses savoirs restent, et ses nombres ne s'effondrent pas."""
    st = _partie(0.1, vivant=False)
    moi = st.tribes[1]
    for tid in ("epieu", "peaux", "arc", "troupeau", "semis", "fumage", "peche"):
        tech.grant(moi, tid)
    tech.invalidate()
    avant, savait = tech.bonuses(moi), set(moi.knowledge)
    arbre.allumer(st)
    tech.invalidate()
    apres = tech.bonuses(moi)
    assert savait <= moi.knowledge
    assert apres.combat > 0.9 * avant.combat and apres.stock_weeks >= 0.7 * avant.stock_weeks


def test_plus_on_porte_de_savoirs_plus_le_suivant_demande(jouee):
    """L'allure de l'histoire : les huit premiers savoirs au prix ecrit, puis chacun demande plus de maitrise."""
    s = arbre.iv.copie(jouee.tribes[1].savoir)
    s.semes = ["x"] * arbre.LIBRES
    prix = arbre.besoin(s, "poterie")
    assert prix == arbre.MARQUES["poterie"][1]
    s.semes = ["x"] * (arbre.LIBRES + 10)
    assert arbre.besoin(s, "poterie") > 2 * prix


# ----------------------------------------------------------------------------------------------------------------------
# CE QU'UN JOUEUR NEUF A TROUVE FAUX (2026-12-29)
# ----------------------------------------------------------------------------------------------------------------------


def _noms(st) -> dict:
    return {(t.id, x.n): (x.nom, x.dit, x.chaine) for t in st.tribes.values() if t.savoir for x in t.savoir.techniques}


def test_le_passe_ne_change_pas():
    """« Chasse avec des rennes », nee l'an 1, s'appelait un an plus tard « Chasse avec des chevaux ». Un nom de naissance reste, sauf si ses pieces
    ont change : alors l'ancien se lit encore."""
    st = _partie(0.6)
    avant = _noms(st)
    assert avant and all(nom and dit for nom, dit, _ch in avant.values())
    for t in st.tribes.values():
        t.terre.clear()
    for _ in range(40):
        sim.tick(st)
    vus = 0
    for t in st.tribes.values():
        for x in t.savoir.techniques if t.savoir else ():
            if (t.id, x.n) in avant:
                nom, _dit, chaine = avant[t.id, x.n]
                vus += 1
                assert x.nom == nom, (nom, x.nom, chaine, x.chaine)
    assert vus > 20


def test_ce_qui_est_fait_reste_fait(jouee):
    """« Les semailles : fait », puis « 99 % » vingt-huit semaines apres : le besoin monte avec le nombre de savoirs, pas ce qui est acquis."""
    moi = jouee.tribes[1]
    s = iv.copie(moi.savoir)
    tid = next(k for k in arbre.MARQUES if not arbre.sait_faire(s, k))
    s.tenus.append(tid)
    assert arbre.sait_faire(s, tid)
    assert iv.de_json(iv.en_json(s)).tenus == s.tenus


def test_l_age_se_lit_dans_ce_que_l_on_fait(jouee):
    """« Age du bronze » chez 128 nomades sans village."""
    st, _ = persist.loads_game(persist.dumps_game(jouee), planets.load("ondesie"))
    moi = st.tribes[1]
    moi.knowledge -= {"fonte", "bronze", "sedentarite", "steppe", "champs", "messagers", "cite", "horde"}
    assert tech.age_of(moi) == 0
    moi.knowledge.add("sedentarite")
    assert tech.age_of(moi) == 1
    moi.knowledge.add("fonte")
    assert tech.age_of(moi) == 2


def test_il_faut_dit_ou_l_on_en_est(jouee):
    """Une croix rouge sur un geste que l'arbre montrait deja : le texte dit combien il en manque, ou ce qu'il reste a vivre."""
    moi = jouee.tribes[1]
    dits = {k: arbre_lu.manque(jouee, 1, k) for k in arbre.MARQUES if k not in moi.knowledge}
    assert dits and all(d.startswith(("savoir faire", "faire encore mieux", "encore")) or not d for d in dits.values()), dits
    anciens = {tech.TECHS[k].name for k in arbre.MARQUES}
    for k, d in dits.items():
        assert tech.TECHS[k].name not in d or tech.TECHS[k].name in {arbre_lu.noms.geste(l) for g in arbre._GROUPES[k] for l in g}, (k, d)
    assert anciens


def test_le_journal_ne_dit_plus_les_anciens_noms():
    """« DEUX LISTES » : la vieille liste ne se montre plus ; un geste dit ce qu'il ouvre, ou rien."""
    st = _partie(2.5)
    lignes = [e.text for e in st.log.entries if "un nouveau savoir" in e.text.lower() or e.text.startswith(arbre.OUVRE)]
    assert not [x for x in lignes if "nouveau savoir" in x.lower()], lignes
    assert all(len(x) > len(arbre.OUVRE) + 5 for x in lignes)


def test_les_armes_de_l_arbre_sont_celles_des_guerriers(jouee):
    assert arbre_lu.arme(jouee, 1) == iv.reine(jouee.tribes[1].savoir, "frapper").nom


def test_un_nombre_du_village_ne_se_dit_qu_a_qui_en_a_un(jouee):
    """« Naissances au village +19 % », chez des nomades ; et « défense +15 % » dans l'arbre, x1,43 dans la fiche du village."""
    dit = {m.id: m.effet for m in arbre_lu._lire(jouee, jouee.tribes[1]).metiers}
    village = any(x.kind == "village" and x.tribe_id == 1 for x in jouee.sites.values())
    assert village or not any("village" in x for x in dit.values())
    assert arbre_lu._effet_jeu("proteger", 1.0) == "défense du village +43 %" and arbre_lu._effet_jeu("proteger", 1.0, village=False) == "défense chez soi +15 %"


def test_un_nombre_qui_bouge_dit_pourquoi(jouee):
    """« Mes nombres baissent sans un mot : aucune fleche, aucune raison »."""
    moi = jouee.tribes[1]
    s = iv.copie(moi.savoir)
    c = arbre.contexte(jouee, moi)
    s.hier = {"rend": dict(s.rend), "pays": sorted(c.pays), "vie": dict(c.vie), "maitrise": dict(s.maitrise), "reines": {}}
    assert arbre_lu.tendance(s, c, "chasser") == (0, "", "")
    s.hier["maitrise"] = {l: x * 3 for l, x in s.maitrise.items()}  # l'an dernier, tout le monde chassait
    s.hier["rend"]["chasser"] = iv.force_si(s, c, "chasser", s.hier["maitrise"]) * 2
    s.rend["chasser"] = iv.force_si(s, c, "chasser")
    sens, hier, cause = arbre_lu.tendance(s, c, "chasser")
    assert sens == -1 and "%" in hier and cause
    s.hier = {}
    assert arbre_lu.tendance(s, c, "chasser") == (0, "", "")  # une vieille partie : rien a comparer encore


def test_revenir_a_une_vieille_chose_n_est_pas_une_invention(jouee):
    s = iv.copie(jouee.tribes[1].savoir)
    t = iv.reine(s, "chasser")
    s.techniques.append(iv.Technique(9000, "chasser", t.chaine, ne=t.ne, morte=max(1, t.ne + 4), nom="x"))
    s.techniques.append(iv.Technique(9001, "chasser", t.chaine, ne=t.ne + 10, nom="y"))
    assert arbre_lu._laissee(s, s.techniques[-1]) == max(1, t.ne + 4)
    assert arbre_lu._laissee(s, s.techniques[-2]) == 0


def test_partager_un_debut_ne_change_pas_l_invention(jouee):
    """Une « Fronde de chasse » nee l'an 1 devenait « Javelot a crochet », a la meme date, chez le peuple parti."""
    s = iv.Savoir()
    s.techniques = [iv.Technique(1, "chasser", ("*main", "tailler", "lancer")), iv.Technique(2, "frapper", ("*main", "tailler", "emmancher", "lancer"))]
    iv._partage(s, ("*main", "tailler", "lancer"), ("*main", "tailler", "propulser"))
    assert s.techniques[0].chaine[-1] == "lancer"


def test_une_voie_se_vit_et_se_quitte(jouee):
    """Un paysan recevait « la voie des steppes », pour tout l'age ; des nomades sans village, celle des cites."""
    st, _ = persist.loads_game(persist.dumps_game(jouee), planets.load("ondesie"))
    moi = st.tribes[1]
    s = iv.copie(moi.savoir)
    moi.savoir = s
    s.direction["elever"], s.coutume["mobile"] = 0.15, 0.8
    assert arbre.vit(st, moi, s, "steppe") == 1 and arbre.vit(st, moi, s, "cite") == -1
    s.coutume["mobile"] = 0.2
    assert arbre.vit(st, moi, s, "steppe") == 0 and not arbre._penche(st, moi, s, "steppe", {})
    s.coutume["mobile"] = 0.8
    moi.knowledge.add("cite")  # des nomades « citadins »
    assert arbre.quitter_sa_voie(st, moi, s) == "cite" and "cite" not in moi.knowledge
    moi.knowledge.add("steppe")
    assert arbre.quitter_sa_voie(st, moi, s) == "" and "steppe" in moi.knowledge
    assert not tech.closed(moi, tech.TECHS["cite"])  # rien ne se ferme : on peut changer de vie


def test_la_direction_paie(jouee):
    """Donner quatre fois plus d'efforts aux armes n'y gagnait rien : +47 % contre +50 %."""
    s = iv.copie(jouee.tribes[1].savoir)
    for u in arbre.NOMBRES:
        s.direction = {**s.direction, u: arbre.ORDINAIRE[u]}
        ordinaire = arbre.progres(s, u)
        s.direction[u] = 3 * arbre.ORDINAIRE[u]
        fort = arbre.progres(s, u)
        s.direction[u] = 0.3 * arbre.ORDINAIRE[u]
        assert ordinaire == 0 or fort > 1.4 * ordinaire and arbre.progres(s, u) < 0.75 * ordinaire
    # et la bulle dit pourquoi le nombre a bouge
    c = arbre.contexte(jouee, jouee.tribes[1])
    s.direction["chasser"] = arbre.ORDINAIRE["chasser"]
    s.rend["chasser"] = 5.0
    s.avant = {**s.direction, "chasser": 0.1}
    s.hier = {"rend": dict(s.rend), "pays": sorted(c.pays), "vie": dict(c.vie), "maitrise": dict(s.maitrise), "reines": {}}
    sens, _hier, cause = arbre_lu.tendance(s, c, "chasser")
    assert sens == 1 and cause == "vos gens s'y donnent davantage"


def test_recharger_une_partie_ne_donne_rien(jouee):
    """Chaque chargement donnait « la cite » ou « la steppe » a qui savait un de leurs suivants : une partie rechargee n'etait plus la meme."""
    st, _ = persist.loads_game(persist.dumps_game(jouee), planets.load("ondesie"))
    pan = next(t.id for t in tech.TECHS.values() if tech.VOIES["cite"].tournant in t.prereqs)
    for t in st.tribes.values():
        t.knowledge.discard("cite")
        t.knowledge.add(pan)
    avant = {i: set(t.knowledge) for i, t in st.tribes.items()}
    st, _ = persist.loads_game(persist.dumps_game(st), planets.load("ondesie"))
    assert {i: set(t.knowledge) for i, t in st.tribes.items()} == avant


def test_le_passe_d_une_vieille_partie(tmp_path):
    """Une partie de 44 ans tenait en un point au bord de l'arbre, et ses voisins avaient tous le meme. Ses nombres, eux, ne bougent pas."""
    st = sim.new_game(planets.load("ondesie"), setup={"seed": 5})
    st.tick_count, st.clock.year = 30 * 52, 31  # une partie d'avant l'arbre, trente ans plus tard
    for t in st.tribes.values():
        t.knowledge |= {"epieu", "arc", "peaux", "huttes", "semis", "poterie", "troupeau", "rites", "palabres"}
    enfant = next(t for t in st.tribes.values() if t.id != 1)
    enfant.origin, enfant.founded = 1, 20
    tech.invalidate()
    diplo.of(st).contacts.add((1, enfant.id))
    veille = {}
    fait = systems.fn("arbre_passe.raconter")
    systems._FN["arbre_passe.raconter"] = lambda state, say=None: None
    try:
        arbre.allumer(st)
        veille = {u: arbre.progres(st.tribes[1].savoir, u) for u in arbre.NOMBRES}
    finally:
        systems._FN["arbre_passe.raconter"] = fait
    dits = []
    fait(st, lambda texte, part: dits.append(texte))
    s = st.tribes[1].savoir
    assert dits and "31 ans" in dits[0]
    assert all(abs(arbre.progres(s, u) - x) < 0.02 for u, x in veille.items())  # ouvrir sa partie ne la change pas
    dates = sorted(t.ne for t in s.techniques) + sorted(f.ne for f in s.passees)
    assert dates and max(dates) <= arbre.date_de(st) and len({d // (5 * arbre.AN) for d in dates}) >= 4  # une vraie histoire, sur trente ans
    assert set(s.semes) >= st.tribes[1].knowledge - {"feu", "outils"}
    # celui qui est parti a l'an 20 a le meme passe jusque-la, et sa vie a lui ensuite
    z = st.tribes[enfant.id].savoir
    parti = 19 * arbre.AN
    assert {(t.n, t.usage, t.ne) for t in z.techniques if t.ne < parti - 20} <= {(t.n, t.usage, t.ne) for t in s.techniques}  # (la chaine change, l'invention reste : _partage, _souder)
    assert iv.empreinte(z) != iv.empreinte(s)
    # trois peuples, trois arbres, et quatorze nombres egaux : chacun a les siens, et la moyenne ne bouge pas
    eux = [t for t in st.tribes.values() if t.id != 1 and t.savoir is not None and t.id not in st.research["a_raconter"]]
    if len(eux) > 1:
        assert len({tuple(round(arbre.progres(t.savoir, u), 2) for u in arbre.NOMBRES) for t in eux}) > 1
    # les inconnus : un par semaine
    restent = list(st.research["a_raconter"])
    for _ in systems.fn("arbre_passe.semaine_steps")(st):
        pass
    assert st.research["a_raconter"] == restent[1:]


def test_les_champs_comptent_l_annee_entiere(monkeypatch):
    """Les champs allaient de 12 % l'hiver a 34 % l'ete dans tous les villages du monde a la fois (2026-12-29)."""
    st, _band, site = _village()
    st.research["vivant"] = True
    monkeypatch.setattr(arbre, "pays_de", lambda *_a: {"terre", "bois"})

    def part():
        return {u: sum(p for v, p, _w in arbre.situation(st, st.tribes[1]) if v == u) for u in ("cultiver", "chasser")}

    semes, site.data.fields, site.data.champs = site.data.fields, [], 0
    sans = part()
    site.data.champs = len(semes)
    hiver = part()
    site.data.fields = semes
    ete = part()
    assert hiver["cultiver"] > sans["cultiver"] + 0.05
    assert all(abs(ete[u] - hiver[u]) < 0.02 for u in ete)


def test_ce_que_tout_le_monde_fait_ouvre_ce_qui_en_depend(jouee):
    """L'impot etait la facon principale de s'accorder, et la maison du conseil restait fermee : « il faut savoir faire l'impot »."""
    s = iv.copie(jouee.tribes[1].savoir)
    s.tenus, s.semes = [], [f"x{k}" for k in range(20)]
    s.maitrise = {"jurer": 1.0, "part_due": 1.05 * arbre.MARQUES["chefferie"][1] ** 0.3 * arbre.besoin(s, "chefferie") ** 0.7}
    s.techniques = [iv.Technique(9001, "accorder", ("*voix", "jurer", "part_due"), 0, 1, "geste", part=0.63)]
    assert arbre.sait_faire(s, "chefferie")
    s.techniques[0].part = 0.3  # quelques-uns seulement : il faut mieux le savoir
    assert not arbre.sait_faire(s, "chefferie") and arbre.ou_en_est(s, "chefferie", "part_due", arbre.elan_de(s)) < 0.8


def test_une_idee_neuve_nourrit_l_arbre(jouee):
    """« Une idee neuve » demandait un savoir a l'etude : avec l'arbre, l'evenement n'arrivait plus jamais, et disait « choisissez-en un (touche T) »."""
    st = persist.loads_game(persist.dumps_game(jouee), planets.load("ondesie"))[0]
    moi = st.tribes[1]
    assert events._cond_learning(st, None, moi, None)
    l, usage = arbre.idee(st, moi)
    assert l and moi.savoir.maitrise.get(l, 0.0) <= 0.05 and iv.peut(moi.savoir, arbre.contexte(st, moi), iv.grandeurs(moi.savoir), l)  # a leur portee : jamais « le chariot » l'an 3
    inst = types.SimpleNamespace(tribe_id=1, data={}, other=0, band_id=None)
    assert events._void_idee(st, moi) == "" and events._said(st, inst, ("learn_boost", 0.3)) == f"vos gens apprennent {noms.geste(l)}"
    avant = {x.n for x in arbre_lu.lire(st, 1).noeuds.values()}
    events._eff_learn_boost(st, inst, moi, None, 0.3)
    assert inst.data["savoir"].startswith(f"{noms.geste(l)} (") and moi.savoir.maitrise[l] >= 1.0
    neufs = [x for n, x in arbre_lu.lire(st, 1).noeuds.items() if n not in avant]  # l'arbre le montre le jour meme
    assert len(neufs) == 1 and neufs[0].metier == usage and neufs[0].nom and dict(neufs[0].effet)[USAGES[usage].nom] > 0
    for _ in range(26):
        sim.tick(st)
    n = arbre_lu.lire(st, 1).noeuds.get(neufs[0].n)
    assert n is not None and n.etat != "abandonnee", "six mois plus tard, on le fait encore"


def test_ce_qui_s_ouvre_se_dit_pendant_un_an():
    """« Fonder un village » disparaissait de « Ce qui approche » le jour ou il devenait possible, sans un mot (le quatrieme joueur neuf, 2026-12-29)."""
    st, _t = _nomade_qui_seme()
    t = st.tribes[1]
    tid = next(k for k in arbre.OUVRIRA if k not in t.knowledge and (a := arbre_lu.ancien(st, 1, k)) is not None and a.ouvre)
    assert all(h.marque != tid or not h.ouvert for h in arbre_lu.prochains(st, 1, 9))
    t.savoir.ouverts = ((tid, arbre.date_de(st)),)
    t.knowledge = t.knowledge | {tid}
    arbre_lu._GARDE.clear()
    h = arbre_lu.prochains(st, 1, 9)[0]
    assert h.marque == tid and h.ouvert == arbre.an_de(st, arbre.date_de(st)) and h.monte
    t.savoir.ouverts = ((tid, arbre.date_de(st) - arbre.AN),)
    arbre_lu._GARDE.clear()
    assert all(h.marque != tid for h in arbre_lu.prochains(st, 1, 9)), "un an plus tard, c'est connu"
    arbre_lu._GARDE.clear()


def test_une_barre_que_rien_ne_fera_monter_ne_se_montre_pas():
    """« Le cuir » : 99 % trois ans de suite (le quatrieme joueur neuf). S'il suffit de mieux faire, la barre et le metier se calculent ; s'il faut
    d'abord inventer autre chose, on le dit, sans barre."""
    st, _t = _nomade_qui_seme()
    s, vus = st.tribes[1].savoir, set()
    for h in arbre_lu.horizon(st, 1, 30):
        if h.manque.startswith(arbre_lu.DABORD):
            vus.add("inventer")
            assert not h.a and h.mene[0].startswith("encourager : ")
        elif h.manque.startswith(arbre_lu.PLUS):
            vus.add("mieux")
            # La barre est celle du geste que l'on pousse : PROCHE juge le meilleur de tous leurs gestes, qui peut etre un autre (0,599 pour 0,6, 2026-12-30).
            assert 0.0 < h.a < 1.0 and h.mene[0].endswith((" ans environ)", "(un an environ)", "(quelques mois)")), "sa barre peut finir"
    assert vus
    gr = iv.grandeurs(s)
    for k in gr:
        for l, m in iv.pour_atteindre(s, k, 1.05 * gr[k]).items():
            assert s.maitrise[l] < m <= iv.PLEIN + 1e-9, "il ne la tient pas encore, et il peut la tenir"


def test_une_direction_tenue_pese_de_plus_en_plus():
    """Onze ans a encourager les champs : 7 % des efforts (le cinquieme joueur neuf, 2026-12-29 : « ma direction ne marque pas l'arbre »)."""
    st, t = _nomade_qui_seme()
    t.encourage = "cultiver"
    parts = [arbre.direction_de(st, t, dans=a)["cultiver"] for a in (0.0, 2.0, 4.0, arbre.TENU_ANS, 30.0)]
    assert parts[0] < parts[1] < parts[2] < parts[3] == parts[4]
    assert parts[3] > parts[0] + 0.06
    for _ in range(3 * arbre.AN):
        arbre._vouloir(t.savoir, "cultiver")
    assert abs(arbre.tenu_de(t) - 3.0) < 0.01 and arbre.direction_de(st, t)["cultiver"] > parts[1]
    # Suivre six mois un autre conseil coute six mois, pas trois ans (le sixieme joueur neuf).
    for _ in range(arbre.AN // 2):
        arbre._vouloir(t.savoir, "elever")
    assert abs(t.savoir.voulu["cultiver"] - 2.5) < 0.05 and abs(t.savoir.voulu["elever"] - 0.5) < 0.01
    t.encourage = "elever"
    assert arbre.direction_de(st, t)["cultiver"] > arbre.direction_de(st, t, dans=3.0)["cultiver"], "l'ancienne direction s'efface doucement"
    for _ in range(3 * arbre.AN):
        arbre._vouloir(t.savoir, "")
    assert t.savoir.voulu == {}


def test_un_geste_que_l_on_attendait_se_dit():
    """« Le cuir, le fromage, atteints en suivant le conseil : personne ne me dit que c'est arrive » (le cinquieme joueur neuf)."""
    st, t = _nomade_qui_seme()
    date, vus = arbre.date_de(st), arbre_lu.horizon(st, 1, 8)
    l = next(g for g in arbre.GESTES if g not in t.savoir.maitrise and any(noms.geste(g) == h.geste for h in vus))
    autre = next(g for g in arbre.GESTES if g not in t.savoir.maitrise and all(noms.geste(g) != h.geste for h in vus))
    s = iv.copie(t.savoir)
    s.maitrise.update({l: 0.2, autre: 0.2})
    r = iv.reine(s, "vetir")
    s.techniques = [*s.techniques, dataclasses.replace(r, n=max(x.n for x in s.techniques) + 1000, quoi=l, part=0.1)]  # l'invention qui l'a mis dans leurs mains
    assert arbre._attendus(st, t, s, date) == [l], "un geste que l'écran ne montrait pas ne se dit pas"
    n = len(st.log.entries)
    arbre._dire(st, t, s, [], [], [l])
    assert len(st.log.entries) == n + 1 and st.log.entries[-1].text.startswith(f"Vos gens savent faire : {noms.geste(l)}")
    t.savoir = s
    arbre_lu._GARDE.clear()
    h = arbre_lu.horizon(st, 1, 4)[0]
    assert h.geste == noms.geste(l) and h.ouvert and h.monte
    s.techniques[-1].morte = date
    arbre_lu._GARDE.clear()
    assert all(not h.ouvert for h in arbre_lu.horizon(st, 1, 30) if h.geste == noms.geste(l)), "ce que l'on a laisse ne se dit plus « c'est appris » (le huitieme joueur neuf)"
    s.techniques[-1].morte = 0
    s.ouverts = ((l, date - arbre.AN),)
    arbre_lu._GARDE.clear()
    assert all(not h.ouvert for h in arbre_lu.horizon(st, 1, 30)), "un an plus tard, c'est connu"
    arbre_lu._GARDE.clear()


def test_fonder_un_village_reste_annonce_tant_qu_il_n_est_pas_fonde():
    st, t = _nomade_qui_seme()
    t.knowledge = t.knowledge | {"sedentarite"}
    t.savoir.ouverts = (("sedentarite", arbre.date_de(st) - 5 * arbre.AN),)
    arbre_lu._GARDE.clear()
    assert not arbre_lu.a_un_village(st, 1)
    assert any(h.marque == "sedentarite" and h.ouvert for h in arbre_lu.prochains(st, 1, 9))
    arbre_lu._GARDE.clear()


def test_la_peche_se_dit_sur_la_fiche(jouee):
    """27 % des efforts a la peche, et la fiche ne parlait que de chasse et de cueillette (le cinquieme joueur neuf)."""
    from src.kora import villages
    st = copy.deepcopy(jouee)
    t = st.tribes[1]
    band = next(b for b in st.bands.values() if b.tribe_id == 1 and b.population > 0)
    t.savoir = iv.copie(t.savoir)
    t.savoir.direction = {**t.savoir.direction, "pecher": 0.0}
    sans = " ".join(villages.occupation_lines(st, band))
    assert "à la pêche" not in sans
    if "rive" in arbre.pays_de(st, t):
        t.savoir.direction = {**t.savoir.direction, "pecher": 0.4, "chasser": 0.1, "elever": 0.0}
        assert "à la pêche" in " ".join(villages.occupation_lines(st, band))


def test_chacun_cherche_a_manger_la_ou_il_est():
    """« 4 à la pêche » dans la savane, « 0 aux champs » sous une flamme des champs (le sixieme joueur neuf, 2026-12-29) : la part de chaque bande suit SA terre."""
    st, t = _nomade_qui_seme()
    for u, x in (("pecher", 0.2), ("cultiver", 0.2), ("chasser", 0.3)):
        t.savoir.direction[u] = x
    lot = [b for b in st.bands.values() if b.tribe_id == t.id and b.population > 0]
    for b in lot:
        d = arbre.dehors(st, b)
        assert ("pecher" in d) == arbre.pres_de_l_eau(st, b)
        assert d.get("cultiver", 0.0) > 0.0 and sum(d.values()) < 1.0
    lot[0].village = True
    assert "cultiver" not in arbre.dehors(st, lot[0]), "les champs du village se comptent ailleurs"


def test_les_betes_et_les_semis_nourrissent_aussi_les_bandes():
    """Onze ans de flamme sur les champs, et rien a manger de plus tant qu'il n'y a pas de village (le sixieme joueur neuf) : une direction paie partout."""
    st, t = _nomade_qui_seme()
    avant = tech.bonuses(t).camp_food
    t.savoir = iv.copie(t.savoir)
    t.savoir.rend["cultiver"] = arbre.ETALON["cultiver"][1]
    t.savoir.direction["cultiver"] = 0.3
    tech.invalidate()
    assert tech.bonuses(t).camp_food > avant
    assert "vivres des bandes" in arbre_lu.dans_le_jeu("cultiver", 40, village=False) and "récoltes" in arbre_lu.dans_le_jeu("cultiver", 40)


def test_la_part_d_une_invention_ne_depasse_pas_le_tout(jouee):
    """« Force au combat +62 %, surtout par : Arc (+1261 %) » (le sixieme joueur neuf) : les parts, puis ce qui reste, font le tout."""
    for t in jouee.tribes:
        vue = arbre_lu.lire(jouee, t)
        if vue is None:
            continue
        for m in vue.metiers:
            tout = arbre_lu.effet_en_deux(m.effet)[1]
            for _nom, dit in m.apports:
                n = [float(x.strip("+−% ").replace(",", ".") or 0) for x in (arbre_lu.effet_en_deux(dit)[1], tout)]
                assert not tout or n[0] <= n[1] + 0.6, (m.nom, dit, tout)


def test_essaye_sans_suite_cela_se_dit(jouee):
    st = copy.deepcopy(jouee)
    t = st.tribes[1]
    t.savoir = iv.copie(t.savoir)
    l = next(l for l in ("rail", "vapeur", "loi") if t.savoir.maitrise.get(l, 0.0) <= 0.05)
    t.savoir.juges = {l: arbre.date_de(st)}
    dits = [h for h in arbre_lu.horizon(st, 1, 30) if h.essaye]
    assert [h.manque for h in dits] == [arbre_lu.SANS_SUITE]
    t.savoir.juges[l] -= arbre.AN + 1
    st = copy.deepcopy(st)
    assert not [h for h in arbre_lu.horizon(st, 1, 30) if h.essaye]


def test_encourager_un_metier_fait_essayer_ce_qui_y_servirait():
    """« Le grenier : rien ne manque », et des annees de flamme sur les reserves ne le faisaient essayer a personne : ce qui etait possible depuis toujours
    attend que son metier soit encourage. L'ecran le dit, et cela arrive dans l'annee (ou c'est juge, et l'ecran le dit aussi)."""
    st = _partie(3)
    dit = next((h for h in arbre_lu.horizon(st, 1, 30) if h.manque == arbre_lu.SUFFIT), None)
    assert dit is not None and dit.mene[0].startswith("encourager : ")
    t = st.tribes[1]
    l = next(l for l in GESTES if noms.geste(l) == dit.geste)
    assert t.savoir.prets[l] == 0
    t.encourage = next(u for u, x in USAGES.items() if x.nom == dit.metier)
    for _ in range(78):
        sim.tick(st)
        s = st.tribes[1].savoir
        if s.maitrise.get(l, 0.0) > 0.05 or l in s.juges:
            break
    else:
        raise AssertionError(f"{dit.geste} : ni appris ni juge en dix-huit mois")


def test_un_moyen_pousse_sur_ce_qui_s_en_sert(jouee):
    """« Radeau lié à la corde tressée », pousse sur la pirogue de 65 % des pecheurs (le septieme joueur neuf) : la pirogue n'a plus de troncs a lier."""
    assert iv.pieces(("*bras", "radeau", "coque", "balancier")) == ("coque", "balancier") and iv.pieces(("*bras", "radeau")) == ("radeau",)
    for t in jouee.tribes.values():
        v = arbre_lu.lire(jouee, t.id)
        for x in v.noeuds.values() if v is not None else ():
            if x.genre == "moyen" and x.parent in v.noeuds and v.noeuds[x.parent].genre == "filiere":
                f = next(f for f in t.savoir.passees + [f for lot in t.savoir.facons.values() for f in lot.values()] if f.n == x.n)
                hote = next((o for o in t.savoir.techniques if o.n == x.parent), None)
                assert hote is None or f.hote == hote.usage or f.hote in iv.pieces(hote.chaine) or f.hote in iv.plat(hote.chaine), (x.nom, hote.nom)


def test_avant_de_choisir_une_direction_on_sait_ce_qu_elle_ouvre(jouee):
    """La peche de 2 a 45 % en trois ans, puis trois ans de plat, sans un mot (le septieme joueur neuf) : ce qu'un metier attend se dit, et qu'il plafonne aussi."""
    st = copy.deepcopy(jouee)
    t = st.tribes[1]
    dits = {u: arbre_lu.en_vue(st, 1, u) for u in USAGES}
    assert any(dits.values()) and t.encourage == jouee.tribes[1].encourage  # demander n'encourage pas
    for u, e in dits.items():
        if e is None:
            continue
        assert e.metier == USAGES[u].nom and dict(e.effet)[e.metier] > 0, (u, e)
        t.encourage = u
        assert any(h.cle == e.cle for h in arbre_lu.horizon(st, 1, 14)), f"{u} : annonce avant de choisir, absent apres ({e.geste})"


def test_une_etape_faite_le_reste():
    """« Le village est un piège : j'encourage les champs, la maison retombe ; j'encourage les maisons, les graines retombent » (le huitieme joueur neuf)."""
    s = iv.Savoir()
    e = arbre.elan_de(s)
    a, b = arbre._GROUPES["sedentarite"]
    s.maitrise = {a[0]: 2.0}
    assert arbre.etape(s, "sedentarite", 0, e) >= 1.0 > arbre.etape(s, "sedentarite", 1, e)
    s.tenus.append("sedentarite:0")  # arbre.marquer le note
    s.maitrise = {b[-1]: 2.0}
    assert arbre.etape(s, "sedentarite", 0, e) == 1.0 and arbre.sait_faire(s, "sedentarite", e)
    assert not arbre.sait_faire(iv.Savoir(maitrise={b[-1]: 2.0}), "sedentarite", e)
