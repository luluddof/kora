"""LE CODE EN MORCEAUX (une fonction, une constante, une classe), chacun avec
son empreinte : deux etats du code se comparent morceau par morceau. Un
commentaire, une docstring, une ligne deplacee ne changent aucune empreinte.

Pour tools/essais.py (ne lancer que les tests touches). Tout se lit par ast,
rien n'est importe ; bibliotheque standard seulement. L'index d'un fichier se
garde sur le disque selon son contenu.
"""
from __future__ import annotations

import ast
import hashlib
import json
from pathlib import Path

# A changer quand l'index change de forme : l'ancien se refait.
VERSION = 4


def _h(text: str) -> str:
    return hashlib.blake2b(text.encode("utf-8", "replace"), digest_size=6).hexdigest()


def _strip(tree):
    """Sans les docstrings (elles ne changent pas le jeu)."""
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Module)) and n.body:
            first = n.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
                n.body = n.body[1:] or [ast.Pass()]
    return tree


def _names(node, mods: dict) -> set:
    """Les noms que lit ce morceau :
    - "NOM" : une variable, un argument (un test demande une fixture par le nom
      d'un argument) : le nom de CE fichier ;
    - "bands:NOM" : bands.NOM, bands etant un module importe (`mods`) ;
    - ".nom" : l'attribut de n'importe quoi (une fiche, self), ou le bout d'un
      chemin ecrit en texte ("goods.monthly" ; getattr(x, "SEUIL")) : tous les
      fichiers qui ont ce nom."""
    out, hides = set(), set()
    for n in ast.walk(node):
        if isinstance(n, ast.arg):
            hides.add(n.arg)
        elif isinstance(n, ast.Name) and not isinstance(n.ctx, ast.Load):
            hides.add(n.id)   # une variable du meme nom qu'un module
    for n in ast.walk(node):
        if isinstance(n, ast.Name):
            out.add(n.id)
        elif isinstance(n, ast.Attribute):
            base = n.value.id if isinstance(n.value, ast.Name) and n.value.id not in hides else ""
            out.update(f"{m}:{n.attr}" for m in mods[base]) if base in mods else out.add("." + n.attr)
        elif isinstance(n, ast.arg):
            out.add(n.arg)
        elif isinstance(n, ast.Constant) and isinstance(n.value, str) and len(n.value) < 60:
            last = n.value.rsplit(".", 1)[-1]
            if last.isidentifier() and ("." in n.value or last.isupper()):
                out.add("." + last)
    return out


def _writes(stmt) -> set:
    """Les variables qu'ecrit cette instruction (celle d'une comprehension ne
    sort pas de sa comprehension)."""
    inner = {id(n) for c in ast.walk(stmt) if isinstance(c, ast.comprehension) for n in ast.walk(c.target)}
    return {n.id for n in ast.walk(stmt) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store) and id(n) not in inner}


def _bound(stmt, top: set, taken: set) -> set:
    """Les noms que cette instruction du module (pas une simple affectation)
    peut changer : ceux qu'elle ecrit, et les tableaux dont elle change le
    contenu ("*." devant celui d'un autre module : events.EVENTS, ou un nom
    importe, `taken`)."""
    out = _writes(stmt)
    for n in ast.walk(stmt):
        if isinstance(n, ast.Name) and n.id in top:
            out.add(n.id)
        elif isinstance(n, ast.Name) and n.id in taken and n.id.isupper():
            out.add("*." + n.id)
        elif isinstance(n, ast.Attribute) and n.attr.isupper():
            out.add("*." + n.attr)
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            out.add(n.name)
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            out.update(a.asname or a.name.split(".")[0] for a in n.names)
    return out


# --- CE QUI GARDE UN RESULTAT -----------------------------------------------------
# Une fonction qui garde ce qu'elle a calcule PLUS LONGTEMPS QU'UN TEST
# (lru_cache, un tableau du module, une table posee sur le monde, que
# tests/conftest.py prete d'un test a l'autre) : le premier test execute le
# calcul, ses voisins s'en servent sans qu'on le voie. Ce qui se pose sur la
# partie (state) nait et meurt avec le test : rien a noter.
_FILL = ("append", "add", "extend", "insert", "update", "setdefault")
_WORLD = ("world", "planet", "monde", "w")


def _on_world(node) -> bool:
    return isinstance(node, ast.Name) and node.id in _WORLD or isinstance(node, ast.Attribute) and node.attr in _WORLD


def _keeps(fn, top: set) -> str:
    """"cache" (le corps ne tourne qu'au premier appel : lru_cache, une
    fixture de module), "memo" (la fonction range elle-meme) ou ""."""
    for d in fn.decorator_list:
        text = ast.dump(d)
        if "cache" in text or ("fixture" in text and "scope" in text):
            return "cache"

    def lasts(v) -> bool:
        if isinstance(v, ast.Attribute) and v.attr == "__dict__":
            return _on_world(v.value)
        return isinstance(v, ast.Name) and v.id in top

    for n in ast.walk(fn):
        if isinstance(n, ast.Global):
            return "memo"
        if isinstance(n, ast.Subscript) and isinstance(n.ctx, ast.Store) and lasts(n.value):
            return "memo"
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in _FILL and lasts(n.func.value):
            return "memo"
        if isinstance(n, ast.Attribute) and isinstance(n.ctx, ast.Store) and n.attr.startswith("_") and _on_world(n.value):
            return "memo"
    return ""


def _fills(fn, top: set, taken: set) -> set:
    """Les tableaux que remplit cette fonction (comptent si elle tourne au
    chargement : une inscription dans EVENTS)."""
    out = {("" if g in top else "*.") + g for n in ast.walk(fn) if isinstance(n, ast.Global) for g in n.names}
    for n in ast.walk(fn):
        t = None
        if isinstance(n, ast.Subscript) and not isinstance(n.ctx, ast.Load):
            t = n.value
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in _FILL:
            t = n.func.value
        elif isinstance(n, ast.Attribute) and not isinstance(n.ctx, ast.Load):
            t = n
        if isinstance(t, ast.Name) and t.id in top | taken:
            out.add(t.id if t.id in top else "*." + t.id)
        elif isinstance(t, ast.Attribute):
            out.add("*." + t.attr)
    return out


def _imported(tree) -> dict:
    """{nom ici: [[module, nom la-bas], ...]} : tous les imports du fichier,
    ceux des fonctions aussi ; module "" : le dossier du fichier."""
    out: dict = {}
    for n in ast.walk(tree):
        if isinstance(n, ast.ImportFrom):
            for a in n.names:
                out.setdefault(a.asname or a.name, []).append([(n.module or "").rsplit(".", 1)[-1], a.name])
        elif isinstance(n, ast.Import):
            for a in n.names:
                out.setdefault(a.asname or a.name.split(".")[0], []).append([a.name if a.asname else a.name.split(".")[0], ""])
    return out


def index_source(text: str) -> dict:
    """{"f": {fonction: [empreinte, noms lus]}, "m": {nom du module: [empreinte,
    noms lus]}, "i": {nom importe: empreinte}, "a": _imported, "w": {fonction :
    _fills}, "g": {fonction qui garde un
    resultat: "cache" ou "memo"}, "x": empreinte du reste, "c": empreinte de ce
    qui s'execute au chargement (tout, sans le corps des fonctions)}"""
    tree = _strip(ast.parse(text))
    f: dict = {}
    m: dict = {}
    imports: dict = {}
    keep: dict = {}
    fills: dict = {}
    rest = []
    taken = _imported(tree)
    # Un nom qui peut etre un module : `from . import bands`, `import x.bands as b`.
    mods = {y: sorted({(x or m).rsplit(".", 1)[-1] for m, x in where}) for y, where in taken.items() if not y.isupper() and y != "*"}
    top = {n.id for s in tree.body if isinstance(s, (ast.Assign, ast.AnnAssign)) for n in ast.walk(s) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}

    def put(table, key, dump, names):
        if key in table:
            table[key] = [_h(table[key][0] + dump), sorted(set(table[key][1]) | names)]
        else:
            table[key] = [_h(dump), sorted(names)]

    def walk(body, prefix):
        for s in body:
            if isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef)):
                put(f, prefix + s.name, ast.dump(s), _names(s, mods))
                if some := _fills(s, top, set(taken)):
                    fills[prefix + s.name] = sorted(some)
                kind = _keeps(s, top)
                if kind:
                    keep[prefix + s.name] = kind
            elif isinstance(s, ast.ClassDef):
                head = ast.dump(ast.ClassDef(s.name, s.bases, s.keywords, [], s.decorator_list, []))
                names = set().union(set(), *[_names(b, mods) for b in s.bases + s.decorator_list])
                put(m, prefix + s.name, head, names)
                walk(s.body, prefix + s.name + ".")
            elif isinstance(s, (ast.Import, ast.ImportFrom)):
                for a in s.names:
                    where = getattr(s, "module", None) or ""
                    imports[a.asname or a.name.split(".")[0]] = _h(f"{where}:{a.name}:{a.asname}")
            elif isinstance(s, ast.Pass):
                continue
            elif isinstance(s, (ast.Assign, ast.AnnAssign, ast.AugAssign)) and (own := _writes(s)):
                for b in own:
                    put(m, prefix + b, ast.dump(s), _names(s, mods) - {b})
            else:
                # Un « if », une boucle, un appel au chargement : le module
                # entier, et les noms qu'il change (lus par d'autres modules).
                rest.append(ast.dump(s))
                for b in _bound(s, top, set(taken)):
                    put(m, b if b[:2] == "*." else prefix + b, ast.dump(s), _names(s, mods) - {b})

    walk(tree.body, "")
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            n.body = []
    return {"f": f, "m": m, "i": imports, "a": taken, "w": fills, "g": keep, "x": _h("".join(rest)) if rest else "", "c": _h(ast.dump(tree))}


_NONE: dict = {"f": {}, "m": {}, "i": {}, "a": {}, "w": {}, "g": {}, "x": "", "c": ""}


def index_tree(root: Path, folders: tuple, cache: Path | None = None) -> dict:
    """{chemin: index_source} pour tout le code. Un fichier qui ne se lit pas
    (une faute de frappe en cours de travail) : une empreinte de son texte."""
    kept = {}
    if cache is not None and cache.exists():
        try:
            kept = json.loads(cache.read_text(encoding="utf-8"))
        except ValueError:
            kept = {}
        if kept.pop("version", 0) != VERSION:
            kept = {}
    out, now = {}, {}
    paths = [p for d in folders for p in sorted((root / d).glob("*.py"))]
    for p in paths + [q for q in (root / "main.py",) if q.exists()]:
        raw = p.read_bytes().replace(b"\r\n", b"\n")
        key = hashlib.blake2b(raw, digest_size=12).hexdigest()
        rel = p.relative_to(root).as_posix()
        hit = kept.get(rel)
        if not (hit and hit[0] == key):
            try:
                hit = [key, index_source(raw.decode("utf-8"))]
            except (SyntaxError, ValueError):
                hit = [key, _NONE | {"x": key, "c": key}]
        now[rel] = hit
        out[rel] = hit[1]
    if cache is not None and now != kept:
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps({"version": VERSION} | now, separators=(",", ":")), encoding="utf-8")
    return out


def nom(fid: str) -> tuple:
    """Le nom d'une fonction ou d'une constante "chemin:Classe.nom", et son
    fichier ("*" : le tableau d'un autre module, on ne sait pas lequel)."""
    rel, _s, k = fid.partition(":")
    return "*" if k.startswith("*.") else rel, k.rsplit(".", 1)[-1]


def changed(old: dict, new: dict) -> tuple[set, set, set, dict]:
    """(fonctions changees, neuves ou retirees "chemin:nom", noms changes
    (fichier, nom), fichiers a reprendre en entier, {chemin: noms importes
    changes})."""
    funcs, names, whole, imps = set(), set(), set(), {}
    for rel in old.keys() | new.keys():
        a, b = old.get(rel), new.get(rel)
        if a == b:
            continue
        a, b = a or _NONE, b or _NONE
        if a["x"] != b["x"]:
            whole.add(rel)
        for k in a["f"].keys() | b["f"].keys():
            x, y = a["f"].get(k), b["f"].get(k)
            if (x and x[0]) != (y and y[0]):
                funcs.add(f"{rel}:{k}")
                if x is None or y is None:   # une fonction neuve peut en cacher une autre
                    names.add(nom(f"{rel}:{k}"))
        for k in a["m"].keys() | b["m"].keys():
            x, y = a["m"].get(k), b["m"].get(k)
            if (x and x[0]) != (y and y[0]):
                # Un champ d'une fiche : son nom, et qui construit la fiche.
                names.add(nom(f"{rel}:{k}"))
                if "." in k and k[0] != "*":
                    names.add((rel, k.split(".")[0]))
        gone = {k for k in a["i"].keys() | b["i"].keys() if a["i"].get(k) != b["i"].get(k)}
        if gone:
            imps[rel] = gone
            # Un nom repris d'ici par un autre fichier (jamais un simple attribut : state.bands).
            names.update((rel, ":" + k) for k in gone if k in a["i"])
    return funcs, names, whole, imps


def _module(rel: str) -> str:
    """Le nom sous lequel les autres importent ce fichier."""
    p = Path(rel)
    return p.parent.name if p.stem == "__init__" else p.stem


def readers(index: dict, names: set, import_time: set) -> set:
    """Les fonctions qui lisent un de ces noms (fichier, nom), meme a travers
    d'autres constantes, un import qui le reprend, ou une fonction qui ne
    tourne qu'au chargement. (fichier, ":nom") : un import seulement."""
    names = set(names)
    out: set = set()
    size = -1
    # Le jeu n'importe rien des outils ni des tests (sinon : pas de frontiere).
    stems = {_module(rel) for rel in index if not rel.startswith("src/")} - {_module(rel) for rel in index if rel.startswith("src/")}
    apart = not any(part in stems for rel, t in index.items() if rel.startswith("src/") for where in t["a"].values() for m, x in where for part in (m, x))
    while size != len(names):
        size = len(names)
        here: dict = {}
        for rel, k in names:
            here.setdefault(rel, set()).add(k.lstrip(":"))
        star = here.pop("*", set())
        loose = {"." + k for _r, k in names if k[0] != ":"}
        game = {"." + k for r, k in names if k[0] != ":" and (r == "*" or r.startswith("src/"))} if apart else loose
        known = {f"{_module(rel)}:{k}" for rel, ks in here.items() for k in ks}
        for rel, t in index.items():
            wanted = here.get(rel, set()) | star | (game if rel.startswith("src/") else loose) | known
            if rel.startswith("tests/"):
                wanted |= here.get("tests/conftest.py", set())   # une fixture
            home = Path(rel).parent.name
            for y, where in t["a"].items():
                for m, x in where:
                    m = m or home
                    if y == "*":
                        names.update((rel, ":" + k[len(m) + 1:]) for k in known if k.startswith(m + ":"))
                    elif x and (f"{m}:{x}" in known or x in star):
                        names.add((rel, ":" + y))
            for k, (_e, reads) in t["m"].items():
                if not wanted.isdisjoint(reads) or star and any(r.rsplit(":", 1)[-1] in star for r in reads):
                    names.add(nom(f"{rel}:{k}"))
            for k, (_e, reads) in t["f"].items():
                fid = f"{rel}:{k}"
                if fid not in out and (not wanted.isdisjoint(reads) or star and any(r.rsplit(":", 1)[-1] in star for r in reads)):
                    out.add(fid)
                    if fid in import_time:
                        names.update(au_chargement(index, fid))
    return out


def au_chargement(index: dict, fid: str) -> set:
    """Ce que fait une fonction du chargement passe par des noms : le sien
    (un tableau bati a l'import), et les tableaux qu'elle remplit."""
    rel, _s, k = fid.partition(":")
    return {nom(fid)} | {nom(f"{rel}:{w}") for w in index.get(rel, _NONE)["w"].get(k, ())}


def keepers(index: dict) -> dict:
    """{"chemin:fonction": "cache" ou "memo"} : ce qui garde un resultat."""
    return {f"{rel}:{k}": kind for rel, t in index.items() for k, kind in t["g"].items()}
