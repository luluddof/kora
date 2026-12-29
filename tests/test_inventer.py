"""Le moteur de l'arbre qui pousse (src/kora/inventer.py) : des regles, pas une liste."""
import json
import random

import pytest

from src.kora import inventer as iv
from src.kora.gestes import APRES, CONTRE, FOYERS, GESTES, JAMAIS, PAS_AU_BOUT, PAS_POUR, SOURCES, USAGES
from tools.essai_universel import AN, PLUS, TERRES, direction


def vie(terre: str, dire: str, graine: int, ans: int = 12, n0: int = 60, n1: int = 200):
    pays = frozenset(TERRES[terre])
    s, d = iv.Savoir(), direction(dire, pays)
    rng = random.Random(f"{terre}:{dire}:{graine}")
    c = iv.Contexte(n0, d, pays, iv.matieres_de(pays))
    iv.origine(s, c)
    faits = []
    for m in range(1, ans * AN + 1):
        n = n0 + (n1 - n0) * m / (ans * AN)
        c = c._replace(gens=n, vie=iv.vie_de(d, n))
        faits += [(m, g, x.n) for g, x in iv.quinzaine(s, c, rng, m)]
    return s, c, faits


@pytest.fixture(scope="module")
def mondes():
    return {(t, d): vie(t, d, 1) for t in list(TERRES)[:3] for d in list(PLUS)[:3]}


def test_la_meme_graine_redonne_la_meme_histoire():
    t, d = list(TERRES)[0], list(PLUS)[0]
    a, b = vie(t, d, 7, ans=4), vie(t, d, 7, ans=4)
    assert a[0] == b[0] and a[2] == b[2]


def test_les_chaines_se_tiennent(mondes):
    """Chaque geste prend ce que donne le precedent ; jamais deux fois le meme ; la derniere etape rend ce que le metier demande."""
    for s, c, _f in mondes.values():
        for t in s.techniques:
            assert t.chaine[0] in SOURCES and len(t.chaine) <= iv.LONG + 1
            ch = iv.plat(t.chaine)  # les specialites, geste par geste
            assert len(set(ch)) == len(ch), ch
            assert iv.rend(t.chaine) in USAGES[t.usage].prend, t.chaine
            q = SOURCES[t.chaine[0]].sort
            for l in ch[1:]:
                assert q in GESTES[l].prend, (ch, l)
                q = GESTES[l].rend


def test_un_geste_ne_vient_pas_avant_ce_qu_il_demande(mondes):
    for s, _c, _f in mondes.values():
        for t in s.techniques:
            ch = iv.plat(t.chaine)
            for k, l in enumerate(ch):
                if l in APRES:
                    assert set(APRES[l]) & set(ch[:k]), (l, ch)
                assert not set(JAMAIS.get(l, ())) & set(ch[:k]), (l, ch)
            assert not set(ch) & PAS_POUR.get(t.usage, set()), (t.usage, ch)


def test_les_parts_d_un_metier_font_un(mondes):
    for s, _c, _f in mondes.values():
        for u in USAGES:
            lot = [t.part for t in s.techniques if t.usage == u and not t.morte]
            if lot:
                assert 0.999 < sum(lot) < 1.0 + 3 * iv.NEUVE, (u, lot)  # une idee du jour s'ajoute, le pas suivant remet a un


def test_des_directions_differentes_donnent_des_arbres_differents(mondes):
    terres = {t for t, _d in mondes}
    for terre in terres:
        arbres = [{x.chaine for x in s.techniques if x.ne > 0} for (t, _d), (s, _c, _f) in mondes.items() if t == terre]
        for i, a in enumerate(arbres):
            for b in arbres[i + 1:]:
                assert len(a & b) < 0.7 * len(a | b)


def test_la_sauvegarde_rend_le_meme_arbre(mondes):
    for s, _c, _f in mondes.values():
        assert iv.de_json(json.loads(json.dumps(iv.en_json(s)))) == s


def test_une_autre_version_relit_l_arbre(mondes):
    """Un champ retire du code, et tout l'arbre du monde disparaissait sans un mot (2026-12-29)."""
    s, _c, _f = next(iter(mondes.values()))
    d = json.loads(json.dumps(iv.en_json(s)))
    d["champs"][0] = "vieux " + d["champs"][0].removesuffix(" ici")  # un champ d'avant, que cette version ne connait plus ; un autre, qu'elle a en plus
    d["techniques"] = [["x"] + t[:-1] for t in d["techniques"]]
    lu = iv.de_json(d)
    assert [(t.n, t.chaine, t.nom) for t in lu.techniques] == [(t.n, t.chaine, t.nom) for t in s.techniques] and all(t.ici == "" for t in lu.techniques)
    assert lu.facons == s.facons


def test_copier_ne_touche_pas_l_original(mondes):
    s, c, _f = next(iter(mondes.values()))
    avant = json.dumps(iv.en_json(s), sort_keys=True)
    z = iv.copie(s)
    rng = random.Random(3)
    for m in range(1000, 1026):
        iv.quinzaine(z, c, rng, m)
    assert json.dumps(iv.en_json(s), sort_keys=True) == avant


def test_ce_qu_une_invention_change_ne_touche_pas_l_arbre(mondes):
    s, c, _f = next(iter(mondes.values()))
    avant = json.dumps(iv.en_json(s), sort_keys=True)
    neuves = [t for t in s.techniques if t.ne > 0 and not t.morte]
    assert neuves
    assert any(iv.change(s, c, t) for t in neuves)
    assert json.dumps(iv.en_json(s), sort_keys=True) == avant


def test_les_generations(mondes):
    """Un geste bien connu se refait meilleur : ses generations se suivent, dans la main de gens qui le font, et valent quelque chose."""
    vues = 0
    for s, c, _f in mondes.values():
        for l, lot in s.refaits.items():
            assert [x.gen for x in lot] == list(range(2, len(lot) + 2)) and s.maitrise.get(l, 0.0) > 0
            assert all(x.trait in iv.TRAITS and x.geste == l for x in lot)
            z = iv.copie(s)
            del z.refaits[l]
            assert iv._seul(s, c, l) > iv._seul(z, c, l)
            assert s.refaits[l] is lot  # la copie n'a pas touche l'original
            vues += len(lot)
    assert vues >= len(mondes)


def test_plusieurs_generations_ouvrent_un_chemin():
    """Refaire un geste pousse plus loin la grandeur qu'il donne : ce qui etait hors d'atteinte s'approche."""
    s = iv.Savoir(maitrise={"polir": 3.0})
    avant = iv.grandeurs(s)["fin"]
    s.refaits["polir"] = [iv.Generation(k, "polir", k + 1, "precis", "chasser", k) for k in range(1, 5)]
    assert iv.grandeurs(s)["fin"] > 1.3 * avant


def test_des_gestes_naissent_pendant_la_partie(mondes):
    """Une specialite : deux gestes que l'on fait toujours l'un apres l'autre. Son nom dit ses morceaux, et rien d'autre n'est a sauver."""
    par = [set(s.specialites) for s, _c, _f in mondes.values()]
    nees = set.union(*par)
    assert len(nees) > 10
    for l in nees:
        m = l.split("+")
        assert 2 <= len(m) <= iv.MORCEAUX and len(set(m)) == len(m) and all(x in GESTES for x in m)
        assert all(GESTES[a].rend in GESTES[b].prend for a, b in zip(m, m[1:])), l
        assert iv.rend((l,)) == GESTES[m[-1]].rend
    assert len(nees) > 1.8 * max(map(len, par))  # chacun a les siennes


def test_les_nombres_ne_s_envolent_pas():
    """Les aides s'aident en rond : sans borne, ce que rend un metier atteignait dix puissance 39 en 120 ans."""
    s, c, _f = vie("fleuve", "paysans", 8, 120, 300, 1500)
    assert max(iv.force(s, c, u) for u in USAGES) < 80


def test_la_vie_dit_ce_qui_vaut_la_peine_pas_combien_on_produit():
    for d in ("guerriers", "paysans", "pasteurs"):
        vie = iv.vie_de(direction(d, frozenset(TERRES["steppe"])), 300)
        assert abs(sum(iv.convient(l, vie) for l in GESTES) / len(GESTES) - 1.0) < 1e-9


def test_on_s_arme_contre_quelqu_un(mondes):
    """Une muraille en face, et les machines valent plus ; des guerriers en metal, et la fleche vaut moins."""
    s, _c, _f = next(iter(mondes.values()))
    t = iv.reine(s, "proteger")
    face = iv.en_face(s)
    assert ("frapper" in face) == (iv.rend(t.chaine) in CONTRE["frapper"])
    assert all(q in USAGES[u].prend for u, d in CONTRE.items() for x in d.values() for q in x)


def test_changer_de_vie_se_voit():
    s, c, _f = vie("fleuve", "paysans", 4, 20)
    assert iv.mue(s, c) < 0.1
    assert iv.mue(s, c._replace(vie=iv.vie_de(direction("guerriers", c.pays), 600))) > 0.5


def test_un_geste_qui_ne_convient_pas_tire_peu_de_ses_aides():
    """Des guerriers gardaient le conseil des anciens pour ses beaux comptes : l'aide ne vaut que si le geste va a la vie que l'on mene (2026-12-29)."""
    vie = iv.vie_de({"frapper": 0.4, "proteger": 0.2, "chasser": 0.4}, 300)
    assert iv.convient("juger", vie) < 0.5 < 1.0 < iv.convient("ranger", vie)


def test_le_feu_est_partout():
    """La steppe n'avait pas de feu du tout, faute de bois : elle brule la bouse seche. C'est le charbon qui veut du bois."""
    assert not iv.SOURCES["*feu"].pays and iv.GESTES["charbon"].mat == "bois"


# ----------------------------------------------------------------------------------------------------------------------
# CE QU'UN JOUEUR NEUF A TROUVE FAUX (2026-12-29)
# ----------------------------------------------------------------------------------------------------------------------


def test_la_laine_vient_des_betes_que_l_on_garde():
    """57 peuples sur 69 portaient du feutre, sans un troupeau."""
    pays = frozenset({"chevres"})
    sans, avec = iv.Savoir(), iv.Savoir()
    avec.maitrise["parquer"] = 1.0
    assert "poil" not in iv.matieres_de(pays, sans) and "poil" in iv.matieres_de(pays, avec)


def test_ce_qui_n_a_pas_de_sens_ne_nait_pas(mondes):
    """« Voile en feutre », « Foin du champ sur brulis », « Enclos a tentes », « Feu au foyer » invente l'an 7, la peche a la fronde."""
    for s, _c, _f in mondes.values():
        for t in s.techniques:
            assert not (t.usage == "pecher" and "fronder" in iv.plat(t.chaine))
        for f in [f for lot in s.facons.values() for f in lot.values()] + s.passees:
            assert f.chaine[-1] not in PAS_AU_BOUT.get((f.hote, f.sorte), ()), (f.hote, f.sorte, f.chaine)
            assert not (f.hote in FOYERS and f.chaine == ("*feu",))


def test_on_n_adopte_un_etranger_que_si_l_on_en_connait():
    """Et l'impot commence chez ceux qui vivent serres."""
    d = direction(list(PLUS)[0], frozenset())
    seul = iv.Contexte(60, d, frozenset(), iv.matieres_de(frozenset()))
    entoure = seul._replace(pays=frozenset({"voisins", "village"}))
    for l in ("adopter", "part_due", "solder"):
        assert iv.sans(l, seul) and not iv.sans(l, entoure), l


def test_retirer_un_geste_ne_fait_jamais_moins_bien(mondes):
    """« Couteau de silex » (-5 %) avait remplace « Couteau de silex poli »."""
    for s, _c, _f in mondes.values():
        for t in s.techniques:
            if t.d_ou == "moins" and t.effet:
                assert dict(t.effet).get(t.usage, 0) >= 0, (t.chaine, t.effet)


def test_se_fixer_ne_fait_pas_oublier_ce_que_l_on_savait():
    """Le quatrieme joueur neuf (2026-12-29) a fonde son village : TOUS ses metiers ont perdu 15 a 45 % le jour meme, et les reserves qu'il
    encourageait sont passees de +8 a +3 semaines. L'habitude tient, le temps que la nouvelle vie la remplace ; et le neuf paie tout de suite."""
    marche = {"mobile": 0.7, "guerre": 0.0, "echange": 0.0, "sacre": 0.0, "foule": 0.0}
    assis = {**marche, "mobile": -0.5}
    c = iv.Contexte(150, {u: 1 / len(iv.USAGES) for u in iv.USAGES}, frozenset(), iv.matieres_de(frozenset()), vie=marche, habitude=dict(marche))
    fonde = c._replace(vie=assis)  # le jour ou l'on plante sa hutte
    for l in ("secher", "tente", "suivre", "ecorcher"):
        assert iv.sied(l, fonde) == iv.sied(l, c) == iv.convient(l, marche), l
        assert iv.sied(l, fonde._replace(habitude=dict(assis))) < iv.sied(l, c), "des années apres, si"
    for l in ("engranger", "labourer", "terre_crue"):
        assert iv.sied(l, fonde) > iv.sied(l, c), "ce qui va au village rapporte dès le premier jour"
    assert iv.sied("secher", c._replace(habitude={})) == iv.convient("secher", marche), "sans habitude connue, la vie d'aujourd'hui"


def test_une_idee_impossible_ne_compte_pas_comme_essayee():
    """Le bateau de planches attendait dix ans de plus parce qu'on y avait pense un an trop tot (2026-12-29) ; ce qui a perdu de peu revient en deux ans."""
    s, c, _f = vie(list(TERRES)[0], list(PLUS)[0], 1, ans=6)
    par = {}
    for t in s.techniques:
        if not t.morte:
            par.setdefault(t.usage, []).append(t)
    gr = iv.grandeurs(s)
    t = par["frapper"][0]
    ch = next(x for x in (("*main", "marteler", "aiguiser"), ("*main", "marteler", "aiguiser", "emmancher")) if not iv.tient(s, c, gr, x))
    vues = dict(s.vues)
    assert iv._filiere(s, c, gr, random.Random(1), t, (ch, "essai", ch[-1], "frapper"), [[x, 1.0] for x in par["frapper"]], 500, iv.Etabli(s, c, gr)) is None
    assert s.vues == vues, "on ne peut pas encore la faire : rien n'est juge"


def test_vivre_de_l_eau_est_une_facon_de_vivre():
    """La mer n'etait pas une vie : un peuple de pecheurs inventait comme les autres (le cinquieme joueur neuf)."""
    d = {u: 0.05 for u in USAGES}
    mer, terre = iv.vie_de({**d, "pecher": 0.35}, 150), iv.vie_de({**d, "cultiver": 0.35}, 150)
    assert mer["eau"] > 0.8 and terre["eau"] == 0.0
    c = iv.Contexte(150, d, frozenset(), {}, vie=mer)
    assert iv.sied("nasse", c) > iv.sied("nasse", c._replace(vie=terre))
    assert iv.sied("labourer", c) < iv.sied("labourer", c._replace(vie=terre))


def test_un_grand_metier_reprend_plus_tot_ses_vieilles_idees():
    s, c, _f = vie(list(TERRES)[0], list(PLUS)[0], 1, ans=2)
    e = iv.Etabli(s, c, iv.grandeurs(s))
    e.mue = 0.0
    petit, grand = (iv._patience(c._replace(direction={**c.direction, "pecher": x}), "pecher", e) for x in (0.05, 0.40))
    assert petit == iv.OUBLI_IDEE and grand < petit / 3


def test_ce_qui_devient_possible_s_essaie_et_reste():
    """L'ecran annoncait un geste, il devenait possible, et 18 fois sur 100 seulement vos gens l'avaient dans l'annee (le sixieme joueur neuf : « le barrage a
    poissons, 99 % trois ans de suite, puis plus rien »). Ce qui devient possible s'essaie la ou cela servirait ; sinon c'est juge, et cela se sait."""
    vus = {"essaye": 0, "juge": 0}
    for g in (1, 2, 3):
        s, c, _f = vie(list(TERRES)[0], list(PLUS)[g % 3], g, ans=8)
        for l, date in s.prets.items():
            # (Juge il y a REJUGE quinzaines, il se rejuge ces jours-ci : son tour vient.)
            if max(0, 8 * AN - iv.REJUGE) < date < 8 * AN - 3 * AN and l not in s.juges and s.maitrise.get(l, 0.0) <= 0.05:
                assert iv.ou_sert(s, c, l), "ce qui ne sert nulle part est juge"
        vus["juge"] += len(s.juges)
        vus["essaye"] += sum(d_ou == "naissance" for d_ou in (t.d_ou for t in s.techniques + s.passees))
        assert not set(s.juges) & {l for l, x in s.maitrise.items() if x > 0.05}
    assert vus["essaye"] > 0


def test_deux_inventions_a_un_geste_pres_n_en_font_qu_une():
    a, b = ("*bras", "coque", "balancier"), ("*bras", "coque", "ramer", "balancier")
    assert iv._meme(a, b) and iv._meme(b, a)
    assert not iv._meme(a, ("*bras", "coque")) and not iv._meme(a, ("*bras", "radeau", "ramer", "balancier"))


def test_recharger_ne_change_pas_l_ordre_des_places(mondes):
    """Une place laissee vide gardait son rang dans la partie qui tourne et le perdait dans celle que l'on rouvre : deux histoires differentes."""
    for s, _c, _f in mondes.values():
        assert all(s.facons.values()), "aucune place vide ne reste"
        assert list(iv.de_json(json.loads(json.dumps(iv.en_json(s)))).facons) == list(s.facons)


def test_on_ne_repart_pas_de_ce_qui_est_depasse(mondes):
    """« Courants appris en radeau, l'an 11 », chez des pecheurs en pirogue depuis l'an 1 (le septieme joueur neuf)."""
    s, c, _f = next(iter(mondes.values()))
    s = iv.copie(s)
    a, b = [t for t in s.techniques if not t.morte][:2]
    s.techniques, s.facons = [a, b], {}
    a.chaine, b.chaine = ("*bras", "radeau"), ("*bras", "radeau")
    assert ("*bras", "radeau") in iv.bouts_de(s, c)["nage"]
    b.chaine = ("*bras", "radeau", "coque")
    assert list(iv.bouts_de(s, c)["nage"]) == [("*bras", "radeau", "coque")]


def _sans_bois(graine: int):
    """Huit ans avec du bois, un an sans : (le peuple, ce qu'il a perdu, les deux mondes, la date)."""
    s, c, _f = vie("foret", "marchands", graine, ans=8)
    sec = c._replace(pays=c.pays - {"bois"})
    sec = sec._replace(matieres=iv.matieres_de(sec.pays, s))

    def tenues():
        return {(t.usage, t.chaine) for t in s.techniques if not t.morte and t.part > 0.05} | {(f.hote, f.chaine) for h in s.facons.values() for f in h.values() if f.part >= 1.0}
    vives = {x for x in tenues() if iv.demande(x[1], c, sec)}
    rng, date = random.Random(5), 8 * AN
    s.hier = {"pays": sorted(c.pays)}
    for _ in range(AN):
        date += 1
        iv.quinzaine(s, sec, rng, date)
    s.hier = {"pays": sorted(sec.pays)}
    return s, vives - tenues(), c, date, rng, tenues


def test_la_matiere_revient_on_reprend():
    """Un an dans une terre sans bois, et la pirogue de quatre ans d'efforts etait perdue pour de bon (le huitieme joueur neuf, 2026-12-29)."""
    vus = 0
    for graine in range(1, 9):
        s, perdues, c, date, rng, tenues = _sans_bois(graine)
        if not perdues:
            continue
        reprises = [x for g, x in iv.quinzaine(s, c, rng, date + 1) if g == "reprise"]
        vus += bool(perdues & tenues())
        # Une chose reprise n'est plus parmi les mortes, et elle se sauve.
        assert all(not getattr(x, "morte", 0) and not getattr(x, "fin", 0) for x in reprises)
        assert iv.de_json(json.loads(json.dumps(iv.en_json(s)))) == s
    assert vus >= 2, vus


def test_ce_qui_a_precede_un_geste_depasse_n_est_plus_dans_la_chose():
    """« Pirogue : on prépare une peau, on la tend, on creuse une coque » (le huitieme joueur neuf)."""
    assert iv.pieces(("*main", "ecorcher", "coracle", "coque")) == ("coque",)
    assert iv.pieces(("*bras", "radeau", "coque", "voile")) == ("coque", "voile")
    assert iv.pieces(("*main", "ecorcher", "coracle")) == ("ecorcher", "coracle")
