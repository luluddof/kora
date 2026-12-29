"""Les REGLES DU CODE de Kora, verifiees (docs/code/ajouter-un-systeme.txt).

Un test qui casse ici dit ce qu'un ajout a oublie : un champ qui ne se
sauve pas, un systeme mal branche, un import de pygame dans la simulation,
un texte sans accents, une icone absente..."""

import ast
import dataclasses
import importlib
import os
import pathlib
import subprocess
import sys
import typing

import pytest

from src.kora import inventer, records, screens, systems, tech
from src.kora.places import Site, VillageData
from src.kora.types import Band, Hex, Order, OrderKind, Person, Tribe

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT / "src" / "kora"
sys.path.insert(0, str(ROOT / "tools"))
import dependances  # noqa: E402

# La presentation (pygame permis) ; tout le reste est la simulation et ses
# outils, en python pur (tools/dependances.py).
PRESENTATION = dependances.presentation()


def _imports(path: pathlib.Path) -> set:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    out = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            out.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            out.add(node.module)
            if node.module == "src.kora":
                out.update(f"src.kora.{a.name}" for a in node.names)
    return out


def test_the_simulation_never_imports_pygame_nor_the_screens():
    for path in sorted(SRC.glob("*.py")):
        if path.stem in PRESENTATION or path.stem == "__init__":
            continue
        bad = {m for m in _imports(path) if m.startswith("pygame") or m.split(".")[-1] in PRESENTATION}
        assert not bad, f"{path.name} (simulation) importe {sorted(bad)}"


# --- les etages : qui peut importer qui (tools/dependances.py) -----------------------

# Les imports caches (dans une fonction) qui restent, tous justifies par un
# commentaire "# paresseux : raison". Ce nombre ne doit pas monter.
HIDDEN_BUDGET = 1


def test_every_module_has_its_floor():
    lay = dependances.layer_of()
    missing = sorted(m for m in dependances.modules() if m not in lay)
    assert not missing, f"modules sans étage : ajoutez-les à tools/dependances.LAYERS : {missing}"


def test_nobody_imports_a_higher_floor():
    """Un module n'importe que son etage ou plus bas (les etages : la base,
    la planete, l'etat de la partie, les savoirs, les systemes, l'IA, la
    semaine, les ordres, la sauvegarde, l'interface). Un systeme qui doit
    reagir a un etage plus haut passe par systems.py."""
    up = dependances.upward()
    assert not up, f"imports vers un étage plus haut : {up}"


def test_imports_stay_at_the_top_of_the_file():
    """Un import dans une fonction cache une dependance : seulement quand on
    ne peut pas faire autrement, et commente "# paresseux : raison"."""
    needless = dependances.needless_hidden()
    assert not needless, f"imports cachés qui pourraient être en tête du module : {needless}"
    hidden = []
    for path in sorted(SRC.glob("*.py")):
        text = path.read_text(encoding="utf-8")
        lines = text.splitlines()
        for f in ast.walk(ast.parse(text)):
            if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for node in ast.walk(f):
                    if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("src.kora"):
                        hidden.append((path.stem, node.lineno))
                        before = lines[node.lineno - 2] if node.lineno >= 2 else ""
                        assert "paresseux" in lines[node.lineno - 1] + before, (
                            f"{path.name}:{node.lineno} : import caché sans raison (# paresseux : ...)"
                        )
    assert len(hidden) <= HIDDEN_BUDGET, f"imports cachés : {len(hidden)} > {HIDDEN_BUDGET} : {hidden}"


def test_modules_in_a_circle_import_each_other_whole():
    """Des systemes qui s'appellent l'un l'autre (un cercle) s'importent en
    entier ("from src.kora import goods", puis goods.xxx) : un nom importe
    ("from src.kora.goods import xxx") d'un module encore en chargement
    casserait le demarrage."""
    sim = dependances.modules()
    g, names = dependances.top_edges()
    circles = dependances.cycles({k: v & sim for k, v in g.items()})
    inside = {m: c for c in circles for m in c}
    bad = sorted((a, b) for a, b in names if a in inside and b in inside.get(a, ()))
    assert not bad, f"noms importés à l'intérieur d'un cercle : {bad}"


@pytest.mark.chargement
def test_every_module_loads_on_its_own():
    """Chaque module se charge seul, en premier (aucun ordre d'import cache)."""
    code = """
import importlib, sys, pathlib
mods = sorted(p.stem for p in pathlib.Path('src/kora').glob('*.py') if p.stem != '__init__')
bad = []
for m in mods:
    for k in [k for k in sys.modules if k.startswith('src.kora')]:
        del sys.modules[k]
    try:
        importlib.import_module('src.kora.' + m)
    except Exception as e:
        bad.append((m, repr(e)))
print(bad)
"""
    env = {**os.environ, "SDL_VIDEODRIVER": "dummy"}
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=ROOT, env=env)
    assert out.stdout.strip().splitlines()[-1] == "[]", out.stdout[-3000:] + out.stderr[-3000:]


# --- les fiches : chaque champ se sauve, se relit et se copie ---------------------


def _sample(hint, i: int):
    """Une valeur de ce type, differente du defaut."""
    origin, args = typing.get_origin(hint), typing.get_args(hint)
    if hint is bool:
        return True
    if hint is int:
        return 7 + i
    if hint is float:
        return 2.5 + i
    if hint is str:
        return f"x{i}"
    if hint is typing.Any:
        return 3
    if hint is inventer.Savoir:
        return inventer.Savoir(suivant=5 + i, maitrise={"tailler": 1.5}, coutume={"mobile": 0.25})
    if hint is Hex:
        return Hex(4, i)
    if hint is Order:
        return Order(OrderKind.GOTO, Hex(1, 2), None)
    if hint is Person:
        return Person(10 + i, "Iltaur", 3, ("sage",), 2)
    if origin is typing.Union:
        return _sample([a for a in args if a is not type(None)][0], i)
    if origin is set:
        return {_sample(args[0], i), _sample(args[0], i + 1)}
    if origin is tuple:
        return (_sample(args[0], i), _sample(args[0], i + 1))
    if origin is list:
        if args and args[0] is list:
            return [["a", 1], ["b", 2]]
        if args and typing.get_origin(args[0]) is dict:
            return [{"id": 1, "name": "f", "trait": "t", "charge": "", "favour": 30.0, "village": 2}]
        return [_sample(args[0], i), _sample(args[0], i + 1)] if args else [[1, 2.5, {"k": 1.0}]]
    if origin is dict:
        return {"k": _sample(args[1], i)} if args else {"k": {"j": [1, 2]}}
    if hint is dict:
        return {"k": {"j": [1, 2]}}
    if hint is list:
        return [[1, 2.5, {"k": 1.0}]]
    if isinstance(hint, type) and dataclasses.is_dataclass(hint):
        return _filled(hint)
    raise AssertionError(f"type inconnu de records.py : {hint}")


def _filled(cls):
    hints = typing.get_type_hints(cls)
    return cls(**{f.name: _sample(hints[f.name], i) for i, f in enumerate(dataclasses.fields(cls))})


def _mutables(obj, seen=None):
    seen = set() if seen is None else seen
    out = []
    if isinstance(obj, (list, dict, set)) or dataclasses.is_dataclass(obj):
        if id(obj) not in seen:
            seen.add(id(obj))
            out.append(obj)
    if isinstance(obj, dict):
        for v in obj.values():
            out += _mutables(v, seen)
    elif isinstance(obj, (list, tuple, set)):
        for v in obj:
            out += _mutables(v, seen)
    elif dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        for f in dataclasses.fields(obj):
            if not (f.metadata or {}).get("fige"):  # jamais modifie sur place, remplace en entier : la copie peut le partager
                out += _mutables(getattr(obj, f.name), seen)
    return out


def test_every_field_survives_a_save_and_a_copy():
    """Un champ ajoute a Tribe, Band ou Site (avec son type) se sauve, se
    relit, se copie sans rien partager : rien d'autre a ecrire."""
    import json

    for cls in (Tribe, Band, Site, VillageData):
        obj = _filled(cls)
        back = records.from_json(cls, json.loads(json.dumps(records.to_json(obj))))
        for f in dataclasses.fields(cls):
            if (f.metadata or {}).get("save", True):
                assert getattr(back, f.name) == getattr(obj, f.name), f"{cls.__name__}.{f.name} ne survit pas à la sauvegarde"
        twin = records.copy(obj)
        assert twin == obj
        shared = {id(m) for m in _mutables(obj)} & {id(m) for m in _mutables(twin)}
        assert not shared, f"{cls.__name__} : la copie partage des donnees modifiables"


def test_an_old_save_without_the_new_fields_still_loads():
    t = records.from_json(Tribe, {"id": 2, "name": "Akor", "prestige": 4, "is_player": False})
    assert t == Tribe(2, "Akor", 4, False)


# --- le tableau des systemes ---------------------------------------------------------


def test_every_system_hook_exists():
    # Tous les tableaux de systems.py (un tableau ajoute est verifie d'office).
    tables = {}
    for name in dir(systems):
        value = getattr(systems, name)
        if name.isupper() and not name.startswith("_") and name != "EVENT_VOCABULARY" and isinstance(value, (tuple, dict)):
            tables[name] = tuple(value.values()) if isinstance(value, dict) else value
    assert {"MONTHLY", "STABILITY", "BAND_SPLIT", "EMANCIPATED"} <= set(tables)
    for name, table in tables.items():
        assert len(set(table)) == len(table) or name == "EFFECT_SPECS", f"systems.{name} : une ligne en double"
        for path in table:
            assert callable(systems.fn(path)), f"systems.{name} : {path} n'existe pas"
    for mod in systems.EVENT_VOCABULARY:
        m = importlib.import_module(f"src.kora.{mod}")
        assert any(hasattr(m, a) for a in ("EVENT_CONDITIONS", "EVENT_EFFECTS")), mod


# Qui ecrit les gens d'une bande : la porte (population.py), et les
# compagnies d'une troupe (units.remove : leur nombre).
PEOPLE_DOORS = ("population", "units")
PEOPLE_FIELDS = ("population", "males", "females")


def _written(node) -> list:
    targets = node.targets if isinstance(node, ast.Assign) else [node.target] if isinstance(node, (ast.AugAssign, ast.AnnAssign)) else []
    return [t for target in targets for t in ast.walk(target) if isinstance(t, ast.Attribute) and isinstance(t.ctx, ast.Store)]


def test_only_population_writes_the_people_of_a_band():
    """Band.population est la somme des ages (2026-12-21) : l'ecrire ailleurs
    ferait des gens sans age, ou en changerait l'age et le sexe. Naitre,
    arriver, partir, mourir, passer d'une bande a l'autre : un geste de
    population.py (grow, add, join, leave, split, take_men, mix, kill...)."""
    found = []
    for path in sorted(SRC.glob("*.py")):
        if path.stem in PEOPLE_DOORS:
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            found += [f"{path.name}:{t.lineno} .{t.attr}" for t in _written(node) if t.attr in PEOPLE_FIELDS]
    assert not found, f"les gens d'une bande écrits hors de population.py : {found}"
    # L'essai lui-meme voit bien une ecriture.
    probe = ast.parse("a.population -= 3\nb.x, b.population = 1, 2").body
    assert [t.attr for n in probe for t in _written(n)] == ["population", "x", "population"]


def test_every_effect_names_a_real_bonus():
    """Un effet ecrit dans un savoir, un bonus de depart, une situation, une
    base ou une operation doit exister dans tech.Bonuses (sinon il ne fait
    rien, en silence)."""
    # "base" (jeu de base), "herd" et "cabotage" (Tribe.troupeau, Tribe.cabotage,
    # poses par tech.grant) : des
    # marqueurs pour le texte des effets.
    fields = set(tech.Bonuses.__dataclass_fields__) | {"base", "herd", "cabotage"}
    sources = list(tech.TECHS.values()) + list(tech.START_BONUSES.values())
    for path in systems.EFFECT_SPECS.values():
        sources += [tech.spec_effect(k) for k in systems.fn(path)()]
    for src in sources:
        for key in src.effects:
            assert key in fields, f"{src.id} : l'effet « {key} » n'existe pas dans tech.Bonuses"


def test_every_command_has_a_handler():
    from src.kora import commands

    assert set(commands._HANDLERS) == set(commands.KINDS)


def test_every_big_screen_is_wired():
    for s in screens.SCREENS:
        mod, fn = s.draw.rsplit(".", 1)
        assert callable(getattr(importlib.import_module(f"src.kora.{mod}"), fn)), s.name
    # La classe Play (partie.py et ses bases partie_carte.py, partie_ecrans.py)
    # route le clic de chaque grand ecran vers sa methode.
    play = "".join((SRC / f"{m}.py").read_text(encoding="utf-8") for m in ("partie", "partie_carte", "partie_ecrans"))
    for s in screens.SCREENS:
        assert f'"{s.name}":' in play, f"Play : pas de fonction de clic pour l'écran {s.name}"


# --- la charte -------------------------------------------------------------------------


def test_every_shown_text_is_accented():
    out = subprocess.run([sys.executable, str(ROOT / "tools" / "accents.py"), "--dry"], capture_output=True, text=True, cwd=ROOT)
    last = out.stdout.strip().splitlines()[-1]
    assert last.split()[0] == "0", out.stdout[-2000:]


def test_every_icon_named_in_the_code_is_there():
    from src.kora.theme import ICON_FILES

    for key in ICON_FILES:
        assert (ROOT / "data" / "icons" / f"{key}.svg").exists(), f"icone {key} : tools/recuperer_assets.py"
    used = set()
    for path in SRC.glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call) and getattr(node.func, "attr", "") in ("icon", "medallion") and node.args:
                a = node.args[0]
                if isinstance(a, ast.Constant) and isinstance(a.value, str):
                    used.add(a.value)
    missing = sorted(k for k in used if k not in ICON_FILES)
    assert not missing, f"icones sans fichier (theme.ICON_FILES) : {missing}"


def test_the_exe_bundles_every_game_module():
    """Les modules appeles seulement par systems.py (import a la demande)
    manqueraient a l'exe : les deux specs PyInstaller les embarquent tous
    (le 0.14 l'a appris : casus.py manquait, l'exe plantait au premier mois)."""
    root = pathlib.Path(__file__).resolve().parents[1]
    for name in ("Kora.spec", "Kora-unfichier.spec"):
        spec = (root / name).read_text(encoding="utf-8")
        assert "hiddenimports=KORA_MODULES" in spec and '"src", "kora", "*.py"' in spec, name


def test_the_exe_bundles_the_planets_and_the_data():
    """Les planetes (data/planetes : 0.20), l'ancienne carte, les polices,
    les icones et la musique sont dans les deux exe ; chaque planete du
    catalogue a son fichier et sa vignette."""
    import json

    root = pathlib.Path(__file__).resolve().parents[1]
    for name in ("Kora.spec", "Kora-unfichier.spec"):
        spec = (root / name).read_text(encoding="utf-8")
        for data in ("data/kora_map.json", "data/planetes", "data/fonts", "data/icons", "data/music"):
            assert f"'{data}'" in spec, (name, data)
    index = json.loads((root / "data" / "planetes" / "index.json").read_text(encoding="utf-8"))
    assert len(index) >= 3
    for row in index:
        assert (root / "data" / "planetes" / f"{row['id']}.json").exists()
        assert (root / "data" / "planetes" / f"{row['id']}.png").exists()
