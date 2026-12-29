"""L'arbre qui pousse dans la partie (src/kora/arbre.py, arbre_lu.py) : il remplace la recherche."""
import pytest

from src.kora import approach, arbre, arbre_lu, batiments, chiefs, commands, learning, persist, planets, sim, tech
from src.kora.gestes import USAGES


def _partie(ans: int = 0, graine: int = 11, vivant: bool = True):
    st = sim.new_game(planets.load("ondesie"), setup={"seed": graine, "vivant": vivant})
    for _ in range(round(52 * ans)):
        sim.tick(st)
        assert not st.last_error, st.last_trace
    return st


@pytest.fixture(scope="module")
def jouee():
    return _partie(1)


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
    assert arbre.direction_de(st, t)["echanger"] > 2 * avant["echanger"]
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
        assert h.manque and h.mene and 0.0 <= h.a < 1.0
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
