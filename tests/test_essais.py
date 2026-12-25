"""tools/essais.py (ne lancer que les tests touches, 2026-12-25) : il choisit
PLUS dans le doute, jamais moins. Un petit depot de papier : une carte ecrite a
la main, un changement, les tests a relancer. Et la suite de GitHub, coupee en
parts : chaque fichier y est, une fois."""

import json
import pathlib
import re
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import essais  # noqa: E402
import essais_code  # noqa: E402

RULES = '''"""Des regles."""
import functools

SEUIL = 3
DOUBLE = SEUIL * 2
_VU = {}


def compte(n):
    """Une docstring."""
    return n + 1


def assez(n):
    return n >= DOUBLE


@functools.lru_cache(maxsize=None)
def table():
    return [compte(k) for k in range(9)]


def lit(world, k):
    if k not in _VU:
        _VU[k] = compte(k)
    return _VU[k]


class Fiche:
    BORD = 4

    def large(self):
        return self.BORD


def seule():
    return 0
'''
TESTS = '''import pytest


def test_compte():
    pass


def test_assez():
    pass


def test_table():
    pass


def test_fiche():
    pass


def test_lit():
    pass


def test_image():
    pass


@pytest.mark.parametrize("n", (1, 2))
def test_cas(n):
    pass
'''


@pytest.fixture
def depot(tmp_path, monkeypatch):
    """Un depot de papier et sa carte : tout a reussi."""
    monkeypatch.setattr(essais, "_git", lambda root, *args: "la même histoire")
    for rel, text in {"src/kora/regles.py": RULES, "tests/test_regles.py": TESTS, "tests/conftest.py": "", "pytest.ini": "[pytest]\n", "requirements.txt": "", "data/image.png": "abc"}.items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    carte = essais.Carte(tmp_path, tmp_path / ".essais")
    ran = {
        "test_compte": ["compte"], "test_assez": ["assez"], "test_table": ["table", "compte"], "test_fiche": ["Fiche.large"],
        # Un voisin avait deja rempli la memoire : on ne voit pas `compte`.
        "test_lit": ["lit"], "test_image": ["seule"], "test_cas[1]": ["seule"], "test_cas[2]": ["seule"],
    }
    for t, names in ran.items():
        bits = carte.pack([f"src/kora/regles.py:{n}" for n in names] + [f"tests/test_regles.py:{t.split('[')[0]}"])
        carte.d["tests"][f"tests/test_regles.py::{t}"] = {"fonctions": f"{bits:x}", "fichiers": ["data/image.png"] if t == "test_image" else [], "dossiers": [], "duree": 1.0, "etat": "ok"}
    carte.d["gardes"] = {f"src/kora/regles.py:{g}": [["src/kora/regles.py:compte"], []] for g in ("table", "lit")}
    carte.d["index"] = carte.index()
    carte.d.update(fichiers=carte.digests(), dossiers=carte.listings(), machine=essais._machine(), git=carte.git())
    carte.save()

    def after(rel, old, new):
        """Changer une ligne ; les tests a relancer, sans leur fichier."""
        p = tmp_path / rel
        text = p.read_text(encoding="utf-8") if p.exists() else ""
        assert old in text
        p.write_text(text.replace(old, new, 1) if old else new, encoding="utf-8")
        again = essais.Carte(tmp_path, tmp_path / ".essais")
        why = again.compare()
        again.save()
        return {t.split("::", 1)[1] for t in why}

    after.root = tmp_path
    return after


ALL = {"test_compte", "test_assez", "test_table", "test_fiche", "test_lit", "test_image", "test_cas[1]", "test_cas[2]"}


def test_a_comment_or_a_moved_line_starts_nothing(depot):
    assert depot("src/kora/regles.py", '    """Une docstring."""\n', '    """Une autre."""\n\n    # un mot\n') == set()


def test_a_function_starts_the_tests_that_ran_it_and_what_kept_its_result(depot):
    """test_lit ne l'a pas vue tourner (son resultat etait garde) : il part aussi."""
    assert depot("src/kora/regles.py", "return n + 1", "return n + 2") == {"test_compte", "test_table", "test_lit"}


def test_a_constant_starts_its_readers_even_through_another(depot):
    assert depot("src/kora/regles.py", "SEUIL = 3", "SEUIL = 4") == {"test_assez"}
    assert depot("src/kora/regles.py", "BORD = 4", "BORD = 5") == {"test_fiche"}


OTHERS = '''from . import regles
from .regles import SEUIL as BAS

INSCRITS = {}
for k in range(3):
    INSCRITS[k] = k


def inscrire():
    INSCRITS["x"] = 1


inscrire()


def bas():
    return BAS


def haut():
    return regles.DOUBLE


def loin(module):
    return module.DOUBLE


def texte(module):
    return getattr(module, "DOUBLE")


def inscrits():
    return INSCRITS


def autre(n):
    return n
'''


@pytest.mark.parametrize("rel, old, new, want", [
    ("src/kora/regles.py", "SEUIL = 3", "SEUIL = 4", {"bas", "haut", "loin", "texte"}),
    ("src/kora/regles.py", "DOUBLE = SEUIL * 2", "DOUBLE = SEUIL * 3", {"haut", "loin", "texte"}),
    ("src/kora/autres.py", "range(3)", "range(4)", {"bas", "haut", "loin", "texte", "inscrits", "autre"}),
    ("src/kora/autres.py", '["x"] = 1', '["x"] = 2', {"inscrits"}),
    ("tools/outil.py", "DOUBLE = 1", "DOUBLE = 2", set()),
    ("src/kora/regles.py", "def seule():", "BAS = n = 5\n\n\ndef seule():", set()),
], ids=("importe", "deux chemins", "boucle", "inscription", "outil", "même nom"))
def test_a_name_belongs_to_its_file(depot, rel, old, new, want):
    """Une constante se suit par ses imports (« as » aussi), par le nom de son
    module, par un attribut dont on ne sait rien, par un nom ecrit en texte, et
    par la fonction qui remplit un tableau au chargement ; jamais jusqu'a une
    variable du meme nom ailleurs."""
    root = depot.root
    (root / "src/kora/autres.py").write_text(OTHERS, encoding="utf-8")
    (root / "tools").mkdir()
    (root / "tools/outil.py").write_text("DOUBLE = 1\n", encoding="utf-8")
    names = ("bas", "haut", "loin", "texte", "inscrits", "autre")
    (root / "tests/test_autres.py").write_text("".join(f"def test_{n}():\n    pass\n\n\n" for n in names), encoding="utf-8")
    carte = essais.Carte(root, root / ".essais")
    for n in names:
        bits = carte.pack([f"src/kora/autres.py:{n}", f"tests/test_autres.py:test_{n}"])
        carte.d["tests"][f"tests/test_autres.py::test_{n}"] = {"fonctions": f"{bits:x}", "fichiers": [], "dossiers": [], "duree": 1.0, "etat": "ok"}
    carte.d.update(index=carte.index(), **{"import": ["src/kora/autres.py:inscrire"]})
    carte.save()
    got = {t.removeprefix("test_") for t in depot(rel, old, new)}
    assert got & set(names) == want


def test_a_test_of_the_loading_waits_for_a_change_that_loads(depot):
    """Un test qui lance un autre programme part a chaque changement ; marque
    « chargement » (il ne fait que charger les modules), seulement si ce qui
    s'execute au chargement a change, pas le corps d'une fonction."""
    p = depot.root / ".essais" / "carte.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    d["tests"]["tests/test_regles.py::test_image"].update(sous_processus=True)
    d["tests"]["tests/test_regles.py::test_fiche"].update(sous_processus=True, chargement=True)
    p.write_text(json.dumps(d), encoding="utf-8")
    assert depot("src/kora/regles.py", "return n + 1", "return n + 2") >= {"test_image"}
    assert depot("src/kora/regles.py", "return n + 2", "return n + 3").isdisjoint({"test_fiche"})
    assert "test_fiche" in depot("src/kora/regles.py", "def compte(n)", "def compte(n=0)")


def test_what_loads_with_the_module_starts_all_who_use_it(depot):
    """Une ligne qui s'execute au chargement : le module entier."""
    assert depot("src/kora/regles.py", "def seule():", "print(1)\n\n\ndef seule():") == ALL


def test_a_data_file_starts_its_readers_and_an_unknown_one_everything(depot):
    assert "test_image" in depot("data/image.png", "abc", "abd")
    assert depot("data/neuve.png", "", "x") == ALL


@pytest.mark.parametrize("rel", essais.TOUT)
def test_what_every_test_depends_on_starts_everything(depot, rel):
    old = (depot.root / rel).read_text(encoding="utf-8")
    assert depot(rel, old, old + "\n# autre chose\n") == ALL


def test_a_new_a_changed_and_a_removed_test(depot):
    assert depot("tests/test_regles.py", "def test_compte", "def test_neuf():\n    pass\n\n\ndef test_compte") == {"test_neuf"}
    assert depot("tests/test_regles.py", "def test_cas(n):\n    pass", "def test_cas(n):\n    assert n") == {"test_cas[1]", "test_cas[2]"}
    depot("tests/test_regles.py", "def test_fiche():\n    pass\n", "")
    left = json.loads((depot.root / ".essais" / "carte.json").read_text(encoding="utf-8"))["tests"]
    assert "tests/test_regles.py::test_fiche" not in left
    # Rien n'a encore ete relance : rien ne s'oublie.
    assert {t.split("::")[1] for t, r in left.items() if r.get("a_lancer")} == {"test_neuf", "test_cas[1]", "test_cas[2]"}


def test_another_python_or_pygame_starts_everything(depot, monkeypatch):
    monkeypatch.setattr(essais, "_machine", lambda: "un autre Python")
    assert depot("src/kora/regles.py", "return n + 1", "return n + 1") == ALL


def test_a_code_that_does_not_read_starts_its_module(depot):
    """Une faute de frappe en cours de travail : jamais « rien a lancer »."""
    assert depot("src/kora/regles.py", "return n + 1", "return (n + 1") == ALL


def test_vite_keeps_to_its_budget_and_takes_who_names_the_function(depot):
    depot("src/kora/regles.py", "return n + 1", "return n + 2")
    carte = essais.Carte(depot.root, depot.root / ".essais")
    due = [t for t, r in carte.d["tests"].items() if r.get("a_lancer")]
    assert len(due) == 3
    assert 1 <= len(carte.vite(due, 1.0)) <= 2 and set(carte.vite(due, 60.0)) == set(due)


def test_what_keeps_a_result_is_known():
    kept = essais_code.index_source(RULES)["g"]
    assert kept == {"table": "cache", "lit": "memo"}


# --- GitHub : toute la suite, en parts ---------------------------------------------


def test_the_parts_of_github_are_the_whole_suite_once():
    """release.yml : les parts de la matrice, et le nombre apres la barre, sont
    les memes ; ensemble, elles sont toute la suite, chaque fichier une fois ;
    et l'exe attend toutes les parts."""
    text = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
    row = [int(k) for k in re.search(r"part: \[([\d, ]+)\]", text)[1].split(",")]
    of = int(re.search(r"essais\.py tout --part \$\{\{ matrix\.part \}\}/(\d+)", text)[1])
    assert row == list(range(1, of + 1))
    assert re.search(r"^  windows:\n(?:    #.*\n)*    needs: tests\n", text, re.M)
    files = [p.relative_to(ROOT).as_posix() for p in sorted((ROOT / "tests").glob("test_*.py"))]
    parts = essais.parts(ROOT, files, of)
    assert sorted(f for part in parts for f in part) == files and all(parts)


def test_every_test_file_is_where_pytest_and_the_parts_look():
    """Un fichier de tests ailleurs (un sous-dossier, un nom en _test) serait
    lance par pytest seul, pas par les parts."""
    stray = [p.relative_to(ROOT).as_posix() for d in ("tests", "src", "tools") for pat in ("test_*.py", "*_test.py") for p in (ROOT / d).rglob(pat)]
    assert all(re.fullmatch(r"tests/test_\w+\.py", rel) for rel in stray), stray
