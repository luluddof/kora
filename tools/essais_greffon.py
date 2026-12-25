"""GREFFON PYTEST DE tools/essais.py : pour chaque test, les fonctions du jeu
qu'il a VRAIMENT executees, les fichiers et les dossiers qu'il a lus, sa duree
et son resultat.

    python -m pytest -p essais_greffon ...     (lance par tools/essais.py)
    KORA_RACINE : le dossier du jeu ; KORA_CARTE : le fichier a ecrire ;
    KORA_IDS : les tests a lancer (un par ligne) ; KORA_GARDES : les fonctions
    qui gardent un resultat (essais_code.keepers).

sys.monitoring (Python 3.12 et plus) previent au premier passage dans chaque
fonction, puis se tait jusqu'au test suivant : presque gratuit.
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(os.environ.get("KORA_RACINE") or Path.cwd()).resolve()
_ROOT = str(ROOT).replace("\\", "/").lower() + "/"
TOOL = 4
WATCHED = ("src/", "tools/", "tests/", "main.py")
# Le contenu d'une fonction qui garde un resultat se releve a ses premiers
# appels (le calcul) ; ensuite elle ne fait que le rendre. Celles des tests (une
# fixture, une partie preparee) : a chaque appel, il y en a peu.
FIRST_CALLS = 5

mon = sys.monitoring
_names: dict = {}      # code -> identifiant, ou None (pas a nous)
_now: set = set()      # les fonctions du test en cours
_files: set = set()
_dirs: set = set()
_sub = [False]
_tests: dict = {}
_import: dict = {}
_gardes: set = set()   # les identifiants des fonctions qui gardent un resultat
_calls: dict = {}
_inside: dict = {}     # garde -> [fonctions, fichiers] de son calcul


def _rel(path) -> str | None:
    try:
        p = os.path.abspath(os.fspath(path)).replace("\\", "/")
    except (TypeError, ValueError):
        return None
    return p[len(_ROOT):] if p.lower().startswith(_ROOT) else None


def _code_id(code) -> str | None:
    rel = _rel(code.co_filename)
    if rel is None or not rel.startswith(WATCHED) or rel.startswith("tools/essais_greffon"):
        return None
    return f"{rel}:{code.co_qualname.split('.<locals>')[0]}"


def _name(code) -> str | None:
    try:
        return _names[code]
    except KeyError:
        name = _names[code] = _code_id(code)
        return name


def _under(frame, k: int, what: str) -> None:
    """`what` s'execute sous ces appels : le noter chez ceux qui gardent."""
    while frame is not None:
        name = _name(frame.f_code)
        if name in _gardes:
            _inside.setdefault(name, (set(), set()))[k].add(what)
        frame = frame.f_back


def _started(code, _offset):
    name = _name(code)
    if name is None:
        return mon.DISABLE
    _now.add(name)
    if _gardes:
        _under(sys._getframe(1).f_back, 0, name)
        if name in _gardes:
            n = _calls[name] = _calls.get(name, 0) + 1
            if n <= FIRST_CALLS or name.startswith("tests/"):
                # Ce qu'il appelle a pu deja tourner dans ce test (et se taire).
                mon.restart_events()
                return None
    return mon.DISABLE


def _audit(event, args):
    if event == "open":
        rel = _rel(args[0]) if isinstance(args[0], (str, bytes, os.PathLike)) else None
        if not rel or rel.endswith(".pyc") or rel.startswith((".git/", ".essais", ".pytest")) or "__pycache__" in rel:
            return
        if any(c in str(args[1] or "") for c in "wax"):
            return
        frame = sys._getframe(1)
        if rel.endswith(".py") and "importlib" in frame.f_code.co_filename:
            return      # un module qui se charge : ses fonctions sont suivies une a une
        _files.add(rel)
        if _gardes:
            _under(frame, 1, rel)
    elif event in ("os.listdir", "os.scandir"):
        rel = _rel(args[0] if args and args[0] is not None else ".")
        if "importlib" in sys._getframe(1).f_code.co_filename:
            return
        if rel and not rel.startswith((".git/", ".essais", ".pytest")) and "__pycache__" not in rel:
            _dirs.add(rel)
    elif event == "subprocess.Popen":
        _sub[0] = True


def pytest_configure(config):
    path = os.environ.get("KORA_GARDES")
    if path:
        _gardes.update(Path(path).read_text(encoding="utf-8").split("\n"))
    mon.use_tool_id(TOOL, "kora-essais")
    mon.register_callback(TOOL, mon.events.PY_START, _started)
    mon.set_events(TOOL, mon.events.PY_START)
    sys.addaudithook(_audit)


def pytest_sessionstart(session):
    # Les images que pygame lit lui-meme (en C : pas d'evenement « open »).
    try:
        import pygame
    except ImportError:
        return
    for name in ("load", "load_extended"):
        real = getattr(pygame.image, name, None)
        if real is None:
            continue

        def seen(what, *args, _real=real):
            rel = _rel(what) if isinstance(what, (str, os.PathLike)) else None
            if rel:
                _files.add(rel)
                if _gardes:
                    _under(sys._getframe(1), 1, rel)
            return _real(what, *args)

        setattr(pygame.image, name, seen)


def pytest_collection_modifyitems(config, items):
    """KORA_IDS : un identifiant de test par ligne ("fichier::test[cas]", sans
    son cas pour tous ses cas, ou le fichier entier) ; les autres ne se
    lancent pas."""
    path = os.environ.get("KORA_IDS")
    if not path:
        return
    want = set(Path(path).read_text(encoding="utf-8").split("\n"))
    keep, drop = [], []
    for it in items:
        ok = it.nodeid in want or it.nodeid.split("[")[0] in want or it.nodeid.split("::")[0] in want
        (keep if ok else drop).append(it)
    items[:] = keep
    if drop:
        config.hook.pytest_deselected(items=drop)


def pytest_collection_finish(session):
    # Ce qui a tourne pendant les imports (les tableaux batis au chargement).
    _import["fonctions"] = sorted(_now)
    _import["fichiers"] = sorted(f for f in _files if not f.endswith(".py"))
    _import["dossiers"] = []


@pytest.hookimpl(wrapper=True, tryfirst=True)
def pytest_runtest_protocol(item, nextitem):
    _now.clear()
    _files.clear()
    _dirs.clear()
    _sub[0] = False
    mon.restart_events()
    t0 = time.perf_counter()
    try:
        return (yield)
    finally:
        rec = _tests.setdefault(item.nodeid, {})
        rec["duree"] = round(time.perf_counter() - t0, 4)
        rec["fonctions"] = sorted(_now)
        rec["fichiers"] = sorted(_files)
        rec["dossiers"] = sorted(_dirs)
        rec["sous_processus"] = _sub[0]
        rec["lent"] = item.get_closest_marker("slow") is not None
        rec["chargement"] = item.get_closest_marker("chargement") is not None


def pytest_runtest_logreport(report):
    rec = _tests.setdefault(report.nodeid, {})
    if report.failed:
        rec["etat"] = "echec"
        crash = getattr(getattr(report.longrepr, "reprcrash", None), "message", None) or str(report.longrepr)
        rec["pourquoi"] = crash.strip()[:300]
    elif report.skipped:
        rec.setdefault("etat", "saute")
    elif report.when == "call":
        rec.setdefault("etat", "ok")


def pytest_sessionfinish(session, exitstatus):
    mon.set_events(TOOL, 0)
    mon.free_tool_id(TOOL)
    out = os.environ.get("KORA_CARTE")
    if out:
        inside = {k: [sorted(a), sorted(b)] for k, (a, b) in _inside.items()}
        Path(out).write_text(json.dumps({"import": _import, "tests": _tests, "gardes": inside}, ensure_ascii=False), encoding="utf-8")
