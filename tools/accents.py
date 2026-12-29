"""Remet les accents du francais dans les TEXTES AFFICHES du jeu (chaines
de caracteres qui ne sont ni des identifiants ni des docstrings) :
    .venv/Scripts/python.exe tools/accents.py [--dry] [fichiers...]
Sans fichiers : src/kora/*.py et tests/*.py. --dry : montre sans ecrire.

Un dictionnaire de mots sans ambiguite (MOTS), des tournures (PHRASES) pour
les mots a double sens (cote/côté, ou/où, a/à...), et la regle du « à »
(devant un article, un nombre, un infinitif...). Charte graphique, section 3 :
le francais avec ses accents, toujours.

--dry montre aussi les SUSPECTS (suspects) : un mot sans accent que le jeu
ecrit ailleurs avec un accent (« Campement leve », 2026-12-08 : le
dictionnaire ne tranchait pas « leve », lève ou levé, et se taisait).
"""
import ast
import io
import re
import sys
import tokenize
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
# Un identifiant, ou une seule majuscule (les codes des sols de la carte :
# "A" est la savane, pas un « À ») ; une chaine de gestes, qui commence par sa
# source (« *feu secher saler », arbre.MARQUES), en est un aussi.
IDENT = re.compile(r"^([a-z0-9_:+\-./%{}\[\]#|]*|[A-Z]|\*[a-z_]+( [a-z_]+)*)$")
CASE = re.compile(r"\{[a-z_]+\}")  # une case a remplir : {metal}

from src.kora import gestes  # noqa: E402
from src.kora.francais import HOMOGRAPHES, WORD, convert  # noqa: E402

GESTES = set(gestes.GESTES) | set(gestes.USAGES) | {b for g in gestes.GESTES.values() for b in (g.rend, *g.prend)}


def docstring_lines(src: str) -> set:
    out = set()
    for node in ast.walk(ast.parse(src)):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            body = getattr(node, "body", [])
            if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) and isinstance(body[0].value.value, str):
                out.update(range(body[0].lineno, body[0].end_lineno + 1))
    return out


def prose(inner: str) -> bool:
    mots = inner.split()  # une liste de gestes ou de metiers (gestes.SEULEMENT) : des noms de code
    return not IDENT.match(inner) and bool(WORD.search(inner)) and not (len(mots) > 1 and all(m.lstrip("*") in GESTES for m in mots))


def process(path: Path, dry: bool) -> list:
    src = path.read_text(encoding="utf-8")
    doc = docstring_lines(src)
    lines = src.split("\n")
    starts = [0]
    for ln in lines:
        starts.append(starts[-1] + len(ln) + 1)
    edits = []
    for tok in tokenize.generate_tokens(io.StringIO(src).readline):
        if tok.start[0] in doc:
            continue
        a = starts[tok.start[0] - 1] + tok.start[1]
        b = starts[tok.end[0] - 1] + tok.end[1]
        piece = src[a:b]
        if tok.type == tokenize.STRING:
            m = re.match(r"^([rbuRBUfF]*)('''|\"\"\"|'|\")", piece)
            if not m or "b" in m.group(1).lower():
                continue
            q = len(m.group(1)) + len(m.group(2))
            inner = piece[q:-len(m.group(2))]
            if not prose(inner):
                continue
            new = piece[:q] + convert(inner) + piece[-len(m.group(2)):]
        elif tok.type == getattr(tokenize, "FSTRING_MIDDLE", -1):
            if not prose(piece):
                continue
            new = convert(piece, src[b:b + 1])
        else:
            continue
        if new != piece:
            edits.append((a, b, piece, new, tok.start[0]))
    if not dry and edits:
        out = src
        for a, b, _old, new, _ln in sorted(edits, reverse=True):
            out = out[:a] + new + out[b:]
        compile(out, str(path), "exec")
        path.write_text(out, encoding="utf-8")
    return edits


def _texts(path: Path) -> list:
    """Les textes affiches d'un fichier : [(ligne, texte)]."""
    src = path.read_text(encoding="utf-8")
    doc = docstring_lines(src)
    out = []
    for tok in tokenize.generate_tokens(io.StringIO(src).readline):
        if tok.start[0] in doc:
            continue
        if tok.type == tokenize.STRING:
            m = re.match(r"^([rbuRBUfF]*)('''|\"\"\"|'|\")", tok.string)
            if not m or "b" in m.group(1).lower():
                continue
            inner = tok.string[len(m.group(1)) + len(m.group(2)):-len(m.group(2))]
        elif tok.type == getattr(tokenize, "FSTRING_MIDDLE", -1):
            inner = tok.string
        else:
            continue
        if prose(inner):
            out.append((tok.start[0], inner))
    return out


def _bare(word: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", word) if unicodedata.category(c) != "Mn").replace("œ", "oe")


# Les fins des verbes et des pluriels (la plus longue d'abord) : « rôdent » et
# « rôde » ont la meme racine, « rôd ».
ENDINGS = sorted("e es ent er ez ons ait aient é ée és ées ent ant era eront erait".split(), key=len, reverse=True)


def _stem(word: str) -> str:
    low = word.lower()
    for end in ENDINGS:
        if low.endswith(end) and len(low) - len(end) >= 3:
            return low[: -len(end)]
    return low


def suspects(files) -> list:
    """LES SUSPECTS (2026-12-08, cinquieme tour, le testeur : « Campement
    leve ») : convert ne change que ce qu'il sait trancher (MOTS, PHRASES) ;
    un mot a double sens qu'il ne connait pas passait sans bruit. Un mot
    sans accent, dans une phrase affichee, que le jeu ecrit AILLEURS avec un
    accent (« leve » ici, « levé » et « lève » la-bas), est un suspect, sauf
    s'il est lui-meme un mot francais (francais.HOMOGRAPHES : « chasse »,
    « chassé »). LA MEME RACINE (le joueur : « Les loups rodent », le jeu
    n'ecrit nulle part « rôdent », mais « rôde ») : un mot sans accent dont
    la racine (_stem) porte un accent ailleurs est suspect aussi. Rend
    [(fichier, ligne, mot, formes accentuees)]."""
    texts = [(p, ln, t) for p in files for ln, t in _texts(p)]
    accented: dict = {}
    roots: dict = {}
    for _p, _ln, t in texts:
        for w in WORD.findall(t):
            if _bare(w) != w:
                accented.setdefault(_bare(w).lower(), set()).add(w.lower())
                # Un accent qui tient dans toute la conjugaison (« rôder »,
                # « préparer ») ; pas « è » (« lève », mais « lever ») ni
                # « ç » (« façons » n'est pas « face »).
                root = _stem(w)
                if any(c in "âêîôûé" for c in root):
                    roots.setdefault(_bare(root), set()).add(w.lower())
    out = []
    for p, ln, t in texts:
        if " " not in t.strip():
            continue
        for w in WORD.findall(CASE.sub(" ", t)):
            low = w.lower()
            if len(low) <= 2 or _bare(w) != w or low in HOMOGRAPHES:
                continue
            forms = accented.get(low) or roots.get(_stem(w))
            if forms:
                out.append((p.name, ln, w, sorted(forms)))
    return out


def main(argv) -> None:
    # Une option inconnue n'ecrit RIEN : avant, « --help » passait pour un
    # essai sans --dry et accentuait les fichiers (2026-12-11, tour 8 :
    # une cle de reglage de tests/conftest.py changee en "pause_écran").
    unknown = [a for a in argv if a.startswith("-") and a not in ("--dry", "--montrer")]
    if unknown:
        print(__doc__)
        print("Option inconnue :", " ".join(unknown), "(rien n'est ecrit)")
        raise SystemExit(2)
    dry = "--dry" in argv
    files = [Path(a) for a in argv if not a.startswith("--")]
    if not files:
        files = sorted((ROOT / "src" / "kora").glob("*.py")) + sorted((ROOT / "tests").glob("*.py"))
    total = 0
    for p in files:
        # globe_gpu.py, reel_gl.py, nappe_gl.py : leurs chaines sont le programme de la
        # carte graphique (GLSL, sans accents), pas des textes affiches.
        if p.name in ("accents.py", "francais.py", "globe_gpu.py", "reel_gl.py", "nappe_gl.py"):
            continue
        edits = process(p, dry)
        total += len(edits)
        if dry and "--montrer" in argv:
            for _a, _b, old, new, ln in edits:
                print(f"{p.name}:{ln}: {old[:120]!r}\n{'':>{len(p.name) + len(str(ln)) + 3}}{new[:120]!r}")
    if dry:
        shown = [p for p in files if p.parent.name == "kora" and p.name not in ("francais.py", "globe_gpu.py", "reel_gl.py", "nappe_gl.py")]
        doubt = suspects(shown)
        for name, ln, w, forms in doubt:
            print(f"suspect {name}:{ln}: « {w} » (ailleurs : {', '.join(forms)})")
        if doubt:
            print(len(doubt), "mots suspects : leur tournure dans francais.PHRASES, ou le mot dans HOMOGRAPHES s'il est juste")
    print(total, "textes", "a changer" if dry else "changes")


if __name__ == "__main__":
    main(sys.argv[1:])
