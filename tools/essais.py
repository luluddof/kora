"""NE LANCER QUE LES TESTS QUE TOUCHE UN CHANGEMENT (2026-12-25).

    python tools/essais.py vite       pendant le travail : les plus parlants, une
                                      minute de calcul (vite 120 : un autre budget)
    python tools/essais.py            avant un commit : tous les tests de CODE
                                      touches, et ceux des notes
    python tools/essais.py liste      lesquels et pourquoi, sans rien lancer
    python tools/essais.py jeu        les tests du JEU touches (equilibre, longues
                                      parties : test_balance, et ceux marques slow)
    python tools/essais.py tout       toute la suite ; refait la carte
    python tools/essais.py verifier   ne lance rien : sort en 1 s'il reste un test
                                      pas reussi sur le code d'aujourd'hui
    options : -n 3 (programmes en meme temps ; sans elle, selon les coeurs et la
              memoire libre) ; --part 2/4 avec tout : le quart 2 de la suite, sans
              carte (GitHub Actions)

LA CARTE (.essais/, jamais dans git) garde, pour chaque test, les fonctions
qu'il a VRAIMENT executees (essais_greffon.py), les fichiers et les dossiers
qu'il a lus, et son resultat. Un test est a relancer quand a change : une de ces
fonctions, ou une fonction qui lit une constante changee, un calcul qu'un autre
test avait garde en memoire (essais_code.keepers), un fichier qu'il lit.
DANS LE DOUTE, PLUS DE TESTS, JAMAIS MOINS, et la raison se dit : conftest,
pytest.ini, requirements, une autre version de Python ou de pygame, une donnee
que personne n'est connu lire : tout.
Pas de carte : celle d'une autre copie de travail se reprend (elle se compare
par le contenu du code, pas par la branche) ; sinon, elle se fait (toute la
suite, une fois).
GitHub Actions lance toujours TOUTE la suite : c'est le dernier garde-fou.
Bibliotheque standard seulement.
"""
from __future__ import annotations

import ctypes
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from importlib import metadata
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
import essais_code as code  # noqa: E402

# (l'index du code a change de forme : tout se relance une fois aussi).
VERSION = f"1.{code.VERSION}"
FOLDERS = ("src/kora", "tools", "tests")
# LES TESTS DU JEU : ils jugent le jeu (l'equilibre, de longues parties), pas une
# fonction. Aussi : tout test marque « slow ».
JEU = ("test_balance.py",)
NOTES = ("test_notes.py",)
# Ce qui change tout.
TOUT = ("tests/conftest.py", "pytest.ini", "requirements.txt")
PAQUETS = ("pygame-ce", "numpy", "moderngl", "pytest")
# Une donnee sans lecteur connu relance tout (une image lue en C ne se voit pas toujours).
DONNEES = "data/"
# La duree supposee d'un test jamais lance, et ce que coute l'ouverture d'un programme.
INCONNU = 0.5
OUVERTURE = 2.0
# Un lot de tests vise cette duree : assez court pour que les programmes finissent
# ensemble, assez long pour ne pas payer trop d'ouvertures.
LOT = 25.0
# Un programme de tests bloque s'arrete (rien dans la suite ne dure autant).
PATIENCE = 1800


def famille(nodeid: str, rec: dict) -> str:
    name = nodeid.split("::")[0].rsplit("/", 1)[-1]
    if name in NOTES:
        return "notes"
    return "jeu" if name in JEU or rec.get("lent") else "code"


def fonction(nodeid: str) -> str:
    """"tests/test_x.py::Classe::test_y[cas]" -> "tests/test_x.py:Classe.test_y"."""
    rel, _s, rest = nodeid.partition("::")
    return f"{rel}:{rest.split('[')[0].replace('::', '.')}"


def _empreinte(path: Path) -> str:
    try:
        return hashlib.blake2b(path.read_bytes().replace(b"\r\n", b"\n"), digest_size=8).hexdigest()
    except OSError:
        return ""


def _git(root: Path, *args: str) -> str:
    try:
        return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
    except OSError:
        return ""


def _machine() -> str:
    """Un autre Python, un autre pygame : les resultats d'avant ne valent plus."""
    out = [".".join(map(str, sys.version_info[:3]))]
    for name in PAQUETS:
        try:
            out.append(f"{name} {metadata.version(name)}")
        except metadata.PackageNotFoundError:
            out.append(f"{name} absent")
    return ", ".join(out)


class Carte:
    def __init__(self, root: Path, where: Path) -> None:
        self.root, self.where = root, where
        self.path = where / "carte.json"
        self.vide()
        if self.path.exists():
            try:
                d = json.loads(self.path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                d = {}
            if d.get("version") == VERSION:
                self.d = d
                self.names = d["noms"]
                self.at = {n: i for i, n in enumerate(self.names)}

    def vide(self) -> None:
        self.d = {"version": VERSION, "tests": {}, "import": [], "gardes": {}, "fichiers": {}, "dossiers": {}, "index": {}, "machine": "", "git": "", "en_cours": []}
        self.names: list = []
        self.at: dict = {}

    # Un ensemble de fonctions : un nombre dont chaque bit est une fonction.
    def pack(self, names) -> int:
        bits = 0
        for n in names:
            i = self.at.get(n)
            if i is None:
                i = self.at[n] = len(self.names)
                self.names.append(n)
            bits |= 1 << i
        return bits

    def save(self) -> None:
        self.where.mkdir(parents=True, exist_ok=True)
        self.d["noms"] = self.names
        tmp = self.path.with_suffix(f".{os.getpid()}.tmp")
        tmp.write_text(json.dumps(self.d, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        os.replace(tmp, self.path)

    # --- le depot d'aujourd'hui ---

    def index(self) -> dict:
        return code.index_tree(self.root, FOLDERS, self.where / "index.json")

    def digests(self) -> dict:
        """L'empreinte de chaque fichier lu par un test, et de data/ entier."""
        want = {f for r in self.d["tests"].values() for f in r.get("fichiers", ())} | set(TOUT)
        want |= {f for _fn, fs in self.d["gardes"].values() for f in fs}
        want |= {p.relative_to(self.root).as_posix() for p in (self.root / DONNEES).rglob("*") if p.is_file()}
        old = self.d.get("dates", {})
        out, dates = {}, {}
        for rel in sorted(want):
            p = self.root / rel
            try:
                s = p.stat()
            except OSError:
                out[rel] = ""
                continue
            key = [str(self.root), s.st_mtime_ns, s.st_size]
            was = old.get(rel)
            out[rel] = was[3] if was and was[:3] == key else _empreinte(p)
            dates[rel] = key + [out[rel]]
        self.d["dates"] = dates
        return out

    def listings(self) -> dict:
        """Les noms que contient chaque dossier parcouru par un test."""
        want = {d for r in self.d["tests"].values() for d in r.get("dossiers", ())}
        out = {}
        for rel in sorted(want):
            p = self.root / rel
            names = sorted(q.name for q in p.iterdir() if not q.name.startswith((".", "__pycache__")) and not q.name.endswith(".pyc")) if p.is_dir() else []
            out[rel] = hashlib.blake2b("\n".join(names).encode("utf-8"), digest_size=6).hexdigest()
        return out

    def git(self) -> str:
        """La version et les etiquettes : les notes les lisent dans git."""
        return hashlib.blake2b((_git(self.root, "rev-parse", "HEAD") + _git(self.root, "tag")).encode("utf-8"), digest_size=6).hexdigest()

    # --- ce qui a change ---

    def compare(self) -> dict:
        """{test: pourquoi} : les tests que touche ce qui a change depuis la
        carte. La carte passe au code d'aujourd'hui ; les tests touches y
        restent « a_lancer » tant qu'ils n'ont pas reussi."""
        d, tests, old = self.d, self.d["tests"], self.d["index"]
        new, files, dirs, machine, git = self.index(), self.digests(), self.listings(), _machine(), self.git()
        why: dict = {}
        imports = set(d["import"])
        funcs, names, whole, imps = code.changed(old, new) if old else (set(), set(), set(), {})
        touched = {f: f"{f.split('/')[-1].replace('.py:', '.')} a changé" for f in funcs}
        was = d["fichiers"]
        moved = {f for f in files.keys() & was.keys() if files[f] != was[f]}
        if was:
            # Une donnee neuve ou retiree (un autre fichier lu depuis peu n'a pas d'« avant »).
            moved |= {f for f in files.keys() ^ was.keys() if f.startswith(DONNEES) and files.get(f, "") != was.get(f, "")}
        # Une fonction du chargement (un tableau bati a l'import) : ce qu'elle fait passe par des noms.
        for f in funcs & imports:
            names |= code.au_chargement(old, f) | code.au_chargement(new, f)
        for idx in (old, new):
            for rel, gone in imps.items():
                for k, (_e, reads) in idx.get(rel, {"f": {}})["f"].items():
                    if not gone.isdisjoint(reads):
                        touched.setdefault(f"{rel}:{k}", "un import a changé")
        # UN RESULTAT GARDE D'UN TEST A L'AUTRE : son calcul a change, donc aussi
        # la fonction qui le garde, et (si son corps ne tourne qu'une fois) qui la nomme.
        kinds = code.keepers(old) | code.keepers(new)
        size = -1
        while size != len(touched) + len(names):
            size = len(touched) + len(names)
            for idx in (old, new):
                for f in code.readers(idx, names, imports):
                    touched.setdefault(f, "lit une valeur changée")
            for g, (inside, read) in d["gardes"].items():
                if g in touched or not touched.keys().isdisjoint(inside) or not moved.isdisjoint(read):
                    touched.setdefault(g, "garde un calcul changé")
                    if kinds.get(g) == "cache":
                        names.add(code.nom(g))
        mask = self.pack(touched)
        # Ce qui a change et dont tous les tests n'ont pas encore reussi (le mode vite).
        d["en_cours"] = sorted(set(d["en_cours"]) | set(touched))
        whole_mask = 0
        for i, n in enumerate(self.names):
            if n.split(":")[0] in whole:
                whole_mask |= 1 << i
        new_dirs = {k for k in dirs if dirs[k] != d["dossiers"].get(k, dirs[k])}
        readers_of: dict = {}
        for t, r in tests.items():
            for f in r.get("fichiers", ()):
                readers_of.setdefault(f, set()).add(t)
        for _fn, fs in d["gardes"].values():
            for f in fs:
                readers_of.setdefault(f, set())
        every = ""
        if d["machine"] and d["machine"] != machine:
            every = "une autre version de Python ou d'un paquet"
        for f in sorted(moved & set(TOUT)):
            every = f"{f} a changé"
        orphan = sorted(f for f in moved if f.startswith(DONNEES) and f not in readers_of)
        if orphan:
            every = every or f"{orphan[0]} : une donnée sans lecteur connu"
        # UNE DONNEE LUE UNE FOIS PAR PROGRAMME (une planete gardee en memoire) :
        # tout le fichier de tests de son premier lecteur.
        cached = {t.split("::")[0] for f in moved if f.startswith(DONNEES) for t in readers_of.get(f, ())}
        source = old != new
        loading = bool(funcs & imports) or {f: t.get("c") for f, t in old.items()} != {f: t.get("c") for f, t in new.items()}
        for t, r in tests.items():
            bits = int(r.get("fonctions") or "0", 16)
            hit = bits & mask
            seen = moved.intersection(r.get("fichiers", ()))
            listed = new_dirs.intersection(r.get("dossiers", ()))
            if every:
                why[t] = every
            elif hit:
                n = self.names[(hit & -hit).bit_length() - 1]
                why[t] = touched[n] if n in funcs else f"{n.split('/')[-1].replace('.py:', '.')} {touched[n]}"
            elif bits & whole_mask:
                why[t] = f"le corps d'un module a changé ({sorted(whole)[0]})"
            elif r.get("sous_processus") and (loading if r.get("chargement") else source or moved):
                why[t] = "lance un autre programme (on ne voit pas ce qu'il lit)"
            elif seen:
                why[t] = f"lit {sorted(seen)[0]}"
            elif listed:
                why[t] = f"parcourt {sorted(listed)[0]}/"
            elif t.split("::")[0] in cached:
                why[t] = "lit une donnée changée (gardée en mémoire)"
            elif d["git"] != git and famille(t, r) == "notes":
                why[t] = "lit l'histoire de git"
        # UNE FIXTURE GARDEE POUR TOUT LE FICHIER, et on n'a pas vu ce qu'elle
        # calcule : un test touche, tout le fichier l'est.
        shared = {g.split(":")[0] for g, kind in kinds.items() if kind == "cache" and g.startswith("tests/") and g not in d["gardes"]}
        hit_files = {t.split("::")[0] for t in why} & shared
        for t in tests:
            if t.split("::")[0] in hit_files:
                why.setdefault(t, "son fichier garde un résultat d'un test à l'autre")
        # Les tests nouveaux, ceux qui ont disparu.
        known = {fonction(t) for t in tests}
        for rel, tab in new.items():
            if rel.startswith("tests/test_"):
                for k in tab["f"]:
                    if k.rsplit(".", 1)[-1].startswith("test") and f"{rel}:{k}" not in known:
                        why[f"{rel}::{k.replace('.', '::')}"] = "un test nouveau"
        for t in [t for t in tests if fonction(t).split(":")[1] not in new.get(t.split("::")[0], {"f": {}})["f"]]:
            tests.pop(t)
            why.pop(t, None)
        d.update(index=new, fichiers=files, dossiers=dirs, machine=machine, git=git)
        for t, w in why.items():
            tests.setdefault(t, {})["a_lancer"] = w
            if fonction(t) in touched:
                # Le test lui-meme a change : ses cas aussi, peut-etre (tous a relancer).
                tests[t]["ses_cas"] = True
        return why

    def vite(self, ids: list, budget: float) -> list:
        """LE MODE VITE : pour chaque fonction changee, tour a tour, d'abord les
        tests qui la NOMMENT, puis les plus courts qui l'executent ; un test
        qui echouait passe avant tout. Jamais plus que le budget (secondes de
        calcul), sauf le premier test de chaque fonction : jusqu'a la moitie
        en plus."""
        tests, idx = self.d["tests"], self.d["index"]
        dur = {t: tests[t].get("duree", INCONNU) for t in ids}
        first = [t for t in ids if tests[t].get("etat") == "echec" or "nouveau" in tests[t]["a_lancer"]]
        reads = {}
        for t in ids:
            rel, _s, k = fonction(t).partition(":")
            row = idx.get(rel, {"f": {}})["f"].get(k)
            reads[t] = {r.lstrip(".").rsplit(":", 1)[-1] for r in row[1]} if row else set()
        rows, left = [], []
        for f in self.d["en_cours"]:
            i = self.at.get(f)
            mine = [t for t in ids if i is not None and int(tests[t].get("fonctions") or "0", 16) >> i & 1]
            if mine:
                name = f.rsplit(":", 1)[1].rsplit(".", 1)[-1]
                rows.append(sorted(mine, key=lambda t: (name not in reads[t], dur[t])))
                left.append(f)
        self.d["en_cours"] = left
        # La fonction que le moins de tests executent d'abord.
        rows.sort(key=len)
        out, spent = dict.fromkeys(first), sum(dur[t] for t in first)
        turn = 0
        while rows and (turn == 0 or spent < budget):
            for row in rows:
                while row and row[0] in out:
                    row.pop(0)
                if row:
                    t = row.pop(0)
                    if spent + dur[t] <= budget * (1.5 if turn == 0 else 1):
                        out[t] = None
                        spent += dur[t]
            rows = [row for row in rows if row]
            turn += 1
        # Ce qui n'est touche que par une donnee, une note, un module : les plus courts.
        for t in sorted((t for t in ids if t not in out), key=dur.get):
            if spent + dur[t] > budget:
                break
            out[t] = None
            spent += dur[t]
        return list(out)

    # --- ce qu'un programme de tests a montre ---

    def record(self, out: dict, asked: list, alone: bool) -> None:
        """alone : un programme par fichier (la vraie liste de fonctions) ;
        sinon la liste s'ajoute a l'ancienne (une valeur gardee par un test
        d'un autre fichier cache des fonctions)."""
        tests = self.d["tests"]
        self.d["import"] = sorted(set(self.d["import"]) | set(out["import"].get("fonctions", ())))
        for g, (inside, read) in out["gardes"].items():
            a, b = self.d["gardes"].get(g, ((), ()))
            self.d["gardes"][g] = [sorted(set(a) | set(inside)), sorted(set(b) | set(read))]
        ran = set()
        for t, r in out["tests"].items():
            if "duree" not in r:
                continue
            was = tests.get(t, {})
            bits, files, dirs = self.pack(r["fonctions"]), set(r["fichiers"]), set(r["dossiers"])
            if not alone:
                bits |= int(was.get("fonctions") or "0", 16)
                files |= set(was.get("fichiers", ()))
                dirs |= set(was.get("dossiers", ()))
            rec = {"fonctions": f"{bits:x}", "fichiers": sorted(files), "dossiers": sorted(dirs), "duree": r["duree"], "etat": r.get("etat", "echec")}
            for k in ("lent", "sous_processus", "chargement"):
                if r.get(k):
                    rec[k] = True
            if rec["etat"] not in ("ok", "saute"):
                rec["a_lancer"] = "a échoué la dernière fois"
                rec["pourquoi"] = r.get("pourquoi", "")
            tests[t] = rec
            ran.add(fonction(t))
        # Un cas qui n'existe plus (ou le nom sans cas d'un test neuf) : ses autres cas ont tourne.
        for t in asked:
            if t in tests and t not in out["tests"] and fonction(t) in ran:
                tests.pop(t)


# --- lancer --------------------------------------------------------------------------


def _memoire_libre() -> float:
    """En Go (Windows, Linux) ; sinon beaucoup."""
    try:
        if sys.platform == "win32":
            class Etat(ctypes.Structure):
                _fields_ = [("taille", ctypes.c_ulong), ("charge", ctypes.c_ulong)] + [(k, ctypes.c_ulonglong) for k in ("total", "libre", "a", "b", "c", "d", "e")]

            etat = Etat(taille=ctypes.sizeof(Etat))
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(etat))
            return etat.libre / 2**30
        for line in Path("/proc/meminfo").read_text(encoding="ascii").splitlines():
            if line.startswith("MemAvailable"):
                return int(line.split()[1]) / 2**20
    except (OSError, ValueError, AttributeError):
        pass
    return 64.0


def programmes() -> int:
    """Combien de programmes de tests en meme temps : la moitie des coeurs, et
    un par Go libre (chacun prend 0,2 a 0,8 Go) ; quatre au plus."""
    return max(1, min(4, (os.cpu_count() or 2) // 2, int(_memoire_libre())))


def _lots(by_file: dict, cost: dict, n: int, alone: set) -> list:
    """Des lots de fichiers, les plus longs d'abord."""
    order = sorted(by_file, key=lambda f: -cost[f])
    out = [[f] for f in order if f in alone or cost[f] >= LOT]
    small = [f for f in order if f not in alone and cost[f] < LOT]
    if small:
        k = min(len(small), max(min(n, 2), round(sum(cost[f] for f in small) / LOT)))
        bins: list = [[] for _ in range(k)]
        load = [0.0] * k
        for f in small:
            i = load.index(min(load))
            bins[i].append(f)
            load[i] += cost[f]
        out += [b for b in bins if b]
    return sorted(out, key=lambda b: -sum(cost[f] for f in b))


class Bilan:
    """Ce qu'un lancement a donne : les tests lances, la duree, les echecs
    {test: pourquoi}, et ce qui a casse (un programme qui n'a pas pu finir, un
    fichier qui ne se charge pas)."""

    def __init__(self) -> None:
        self.ran, self.took, self.bad, self.broken = 0, 0.0, {}, []

    def ok(self) -> bool:
        return not self.bad and not self.broken

    def dire(self, log: Path) -> None:
        print(f"{self.ran} tests lancés en {self.took:.0f} s ; {len(self.bad)} en échec.")
        for t, why in list(self.bad.items())[:40]:
            print(f"  ÉCHEC {t}")
            if why:
                print(f"        {why.splitlines()[0][:160]}")
        if len(self.bad) > 40:
            print(f"  ... et {len(self.bad) - 40} autres.")
        for text in self.broken:
            print("  CASSÉ", text)
        if not self.ok():
            print(f"Le détail : {log}")


def lancer(carte: Carte, ids: list, n: int, alone: set, greffon: bool = True) -> Bilan:
    """Lance ces tests, n programmes a la fois ; la carte note ce que chacun a
    montre, au fur et a mesure. greffon=False : pytest seul, sans carte (GitHub).
    ids : des tests, ou des fichiers entiers."""
    root, tests = carte.root, carte.d["tests"]
    whole: dict = {}
    for t, r in tests.items():
        whole[t.split("::")[0]] = whole.get(t.split("::")[0], 0.0) + r.get("duree", INCONNU)
    by_file: dict = {}
    for t in ids:
        by_file.setdefault(t.split("::")[0], []).append(t)
    cost = {f: sum(tests[t].get("duree", INCONNU) if t in tests else whole.get(t, INCONNU) for t in ts) for f, ts in by_file.items()}
    lots = _lots(by_file, cost, n, alone)
    work = carte.where / f"travail-{os.getpid()}"
    shutil.rmtree(work, ignore_errors=True)
    (work / "appdata").mkdir(parents=True)
    # Jamais les parties ni les reglages du joueur.
    env = dict(os.environ, APPDATA=str(work / "appdata"))
    for k, v in (("SDL_VIDEODRIVER", "dummy"), ("SDL_AUDIODRIVER", "dummy"), ("PYTHONIOENCODING", "utf-8")):
        env.setdefault(k, v)
    if greffon:
        keep = work / "gardes.txt"
        keep.write_text("\n".join(code.keepers(carte.d["index"])), encoding="utf-8")
        env.update(KORA_RACINE=str(root), KORA_GARDES=str(keep), PYTHONPATH=str(ICI))

    def one(k: int):
        lot = sorted(lots[k])
        res = work / f"carte{k}.json"
        e, cmd = env, [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--no-header", "-rfE", "--continue-on-collection-errors", f"--basetemp={work / f'tmp{k}'}"]
        if greffon:
            want = work / f"ids{k}.txt"
            want.write_text("\n".join(t.split("[")[0] if tests.get(t, {}).get("ses_cas") else t for f in lot for t in by_file[f]), encoding="utf-8")
            e = dict(env, KORA_IDS=str(want), KORA_CARTE=str(res))
            cmd += ["-p", "essais_greffon"]
        try:
            r = subprocess.run(cmd + lot, cwd=root, env=e, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=PATIENCE)
            status, text = r.returncode, r.stdout + r.stderr
        except subprocess.TimeoutExpired as exc:
            status, text = -1, f"plus de {PATIENCE} s : arrêté\n{str(exc.stdout or '')[-3000:]}"
        shutil.rmtree(work / f"tmp{k}", ignore_errors=True)
        return lot, status, text, json.loads(res.read_text(encoding="utf-8")) if res.exists() else None

    out, t0, last, logs = Bilan(), time.time(), time.time(), []
    try:
        with ThreadPoolExecutor(max(1, n)) as ex:
            for job in as_completed([ex.submit(one, k) for k in range(len(lots))]):
                lot, status, text, got = job.result()
                failed = {}
                if got is not None:
                    out.ran += sum("duree" in r for r in got["tests"].values())
                    failed = {t: r.get("pourquoi", "") for t, r in got["tests"].items() if r.get("etat") == "echec"}
                    carte.record(got, [t for f in lot for t in by_file[f]], lot[0] in alone)
                elif not greffon:
                    out.ran += sum(int(c) for c in re.findall(r"(\d+) (?:passed|failed|skipped|xfailed|xpassed)", text.strip().rsplit("\n", 1)[-1]))
                    failed = {m[0]: m[1] for m in re.findall(r"^(?:FAILED|ERROR) (\S+)(?: - (.*))?$", text, re.M)}
                out.bad.update(failed)
                if status != 0:
                    logs.append(text)
                # PYTEST DIT SI TOUT PASSE (0). 1 : des tests echouent, on doit savoir
                # lesquels. 5 : aucun test retenu ; pour un fichier entier, c'est un trou
                # (sauf s'il se saute lui-meme). Tout le reste a casse.
                empty = status == 5 and (any("::" in t for f in lot for t in by_file[f]) or " skipped" in text)
                if not (status == 0 or (status == 1 and failed) or empty) or (greffon and got is None):
                    out.broken.append(f"{' '.join(lot)} : pytest sort en {status}\n{text[-2500:]}")
                if greffon and time.time() - last > 30:
                    carte.save()
                    last = time.time()
    finally:
        out.took = time.time() - t0
        carte.where.mkdir(parents=True, exist_ok=True)
        if greffon:
            carte.save()
        (carte.where / "dernier.log").write_text("\n".join(logs), encoding="utf-8")
        shutil.rmtree(work, ignore_errors=True)
    return out


def _voisine(root: Path) -> Path | None:
    """Une copie de travail neuve : la carte de la copie dont le code ressemble
    le plus au notre. Elle se compare par le contenu : un test qu'elle dit
    reussi l'a ete sur le meme code que celui d'ici."""
    best, least = None, 0
    mine = None
    for line in _git(root, "worktree", "list", "--porcelain").splitlines():
        if not line.startswith("worktree "):
            continue
        path = Path(line[9:]) / ".essais" / "carte.json"
        if not path.exists() or path.parent.parent.resolve() == root:
            continue
        other = Carte(path.parent.parent, path.parent)
        if not other.d["tests"]:
            continue
        mine = mine or code.index_tree(root, FOLDERS)
        theirs = other.d["index"]
        far = sum(mine.get(f) != theirs.get(f) for f in mine.keys() | theirs.keys()) + sum(bool(r.get("a_lancer")) for r in other.d["tests"].values())
        if best is None or far < least:
            best, least = path, far
    return best


# --- les commandes -------------------------------------------------------------------


def _raisons(ids: list, tests: dict, most: int = 6) -> None:
    """Pourquoi : les raisons qui coutent le plus."""
    rows: dict = {}
    for t in ids:
        row = rows.setdefault(tests[t]["a_lancer"], [0, 0.0])
        row[0] += 1
        row[1] += tests[t].get("duree", INCONNU)
    ranked = sorted(rows.items(), key=lambda x: -x[1][1])
    for w, (c, s) in ranked[:most]:
        print(f"    {c:4} tests {s:6.0f} s  {w}")
    if len(ranked) > most:
        print(f"    ... et {len(ranked) - most} autres raisons (essais.py liste)")


def tout(carte: Carte, n: int, part: str) -> int:
    root, log = carte.root, carte.where / "dernier.log"
    files = [p.relative_to(root).as_posix() for p in sorted((root / "tests").glob("test_*.py"))]
    if part:
        k, of = (int(x) for x in part.split("/"))
        files = parts(root, files, of)[k - 1]
        print(f"La part {k} sur {of} de la suite : {len(files)} fichiers, {n} programmes à la fois.")
        done = lancer(carte, files, n, set(files), greffon=False)
        done.dire(log)
        return 0 if done.ok() and done.ran else 1
    # Les plus gros d'abord (sans durees connues, l'ordre d'arrivee est garde).
    files = parts(root, files, 1)[0]
    old = {t: r.get("duree", INCONNU) for t, r in carte.d["tests"].items()}
    carte.vide()
    carte.d.update(index=carte.index(), machine=_machine(), git=carte.git())
    # L'ordre de lancement : les plus longs d'abord ; coupee en route, la carte sait ce qui manque.
    carte.d["tests"] = {t: {"duree": s, "a_lancer": "pas encore relancé"} for t, s in old.items()}
    done = lancer(carte, files, n, set(files))
    for t in [t for t, r in carte.d["tests"].items() if "etat" not in r]:
        carte.d["tests"].pop(t)     # ce que l'ancienne carte disait et qui n'existe plus
    carte.d.update(fichiers=carte.digests(), dossiers=carte.listings())
    late = carte.compare()
    carte.save()
    done.dire(log)
    if late:
        print(f"Le code a changé pendant les tests : {len(late)} tests sont à relancer (essais.py).")
    return 0 if done.ok() and done.ran else 1


def parts(root: Path, files: list, of: int) -> list:
    """La suite en `of` parts de meme poids (le poids d'un fichier : ses tests,
    un essai qui dessine compte plus) ; toute la suite y est, une fois."""
    def weight(rel: str) -> float:
        text = (root / rel).read_text(encoding="utf-8")
        tests = text.count("\ndef test_") + text.count("\n    def test_")
        return 1.0 + tests * (3.0 if "Renderer(" in text or "_play(" in text or "app" in text else 1.0)

    out: list = [[] for _ in range(of)]
    load = [0.0] * of
    for rel in sorted(files, key=lambda f: (-weight(f), f)):
        i = load.index(min(load))
        out[i].append(rel)
        load[i] += weight(rel)
    return out


def main(argv: list) -> int:
    opts = {"-n": "", "--part": "", "--racine": str(ICI.parent), "--cartes": ""}
    words, i = [], 0
    while i < len(argv):
        if argv[i] in opts:
            if i + 1 >= len(argv):
                print(__doc__)
                return 2
            opts[argv[i]] = argv[i + 1]
            i += 2
        else:
            words.append(argv[i])
            i += 1
    what = words[0] if words else "code"
    if what not in ("vite", "code", "liste", "jeu", "tout", "verifier") or (opts["--part"] and what != "tout"):
        print(__doc__)
        return 2
    root = Path(opts["--racine"]).resolve()
    where = Path(opts["--cartes"]).resolve() if opts["--cartes"] else root / ".essais"
    n = int(opts["-n"] or programmes())
    carte = Carte(root, where)
    if what == "tout":
        return tout(carte, n, opts["--part"])
    if not carte.d["tests"]:
        near = _voisine(root)
        if near is not None:
            print(f"Pas encore de carte ici : je reprends celle de {near.parent.parent} et je la compare au code d'ici.")
            where.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(near, carte.path)
            carte = Carte(root, where)
        elif what in ("liste", "verifier"):
            print("Pas encore de carte des tests : python tools/essais.py tout (toute la suite, une fois).")
            return 1
        else:
            print(f"Pas encore de carte des tests : je la fais (toute la suite, une fois ; {n} programmes à la fois).")
            return tout(carte, n, "")
    t0 = time.time()
    carte.compare()
    carte.save()
    tests = carte.d["tests"]
    if what != "verifier":
        # Un test saute n'a rien prouve (la carte graphique etait prise) : il se retente.
        for r in tests.values():
            if r.get("etat") == "saute":
                r.setdefault("a_lancer", "sauté la dernière fois")
    due = [t for t, r in tests.items() if r.get("a_lancer")]
    fam = {k: [t for t in due if famille(t, tests[t]) == k] for k in ("code", "notes", "jeu")}
    cost = {k: sum(tests[t].get("duree", INCONNU) for t in v) for k, v in fam.items()}
    print(
        f"{len(tests)} tests ; à relancer : {len(fam['code'])} de code (~{cost['code']:.0f} s de calcul), "
        f"{len(fam['notes'])} des notes (~{cost['notes']:.0f} s), {len(fam['jeu'])} du jeu (~{cost['jeu']:.0f} s). [choisis en {time.time() - t0:.1f} s]"
    )
    if what == "verifier":
        if due:
            print("PAS PRÊT À PUBLIER : ces tests n'ont pas réussi sur le code d'aujourd'hui.")
            _raisons(due, tests)
            for t in due[:20]:
                print(f"  {t}")
            return 1
        skipped = sum(r.get("etat") == "saute" for r in tests.values())
        print("Prêt : chaque test a réussi sur le code d'aujourd'hui." + (f" ({skipped} sautés sur cette machine.)" if skipped else ""))
        return 0
    if what == "liste":
        for k in ("code", "notes", "jeu"):
            count: dict = {}
            for t in fam[k]:
                row = count.setdefault((t.split("::")[0], tests[t]["a_lancer"]), [0, 0.0])
                row[0] += 1
                row[1] += tests[t].get("duree", INCONNU)
            for (f, w), (c, s) in sorted(count.items(), key=lambda x: -x[1][1]):
                print(f"  {k:5} {f:46} {c:4} tests {s:6.1f} s  {w}")
        return 0
    ids = fam["jeu"] if what == "jeu" else fam["code"] + fam["notes"]
    if not ids:
        print("Rien à lancer." + (f" Avant de publier : essais.py jeu ({len(fam['jeu'])} tests)." if fam["jeu"] and what != "jeu" else ""))
        return 0
    if what == "vite":
        ids = carte.vite(ids, float(words[1]) if len(words) > 1 else 60.0)
        carte.save()
        print(f"Vite : {len(ids)} tests sur {len(fam['code']) + len(fam['notes'])}, {n} programmes à la fois.")
    else:
        _raisons(ids, tests)
    # Un test jamais lance : son fichier dans un programme a lui (la vraie liste de ses fonctions).
    alone = {t.split("::")[0] for t in ids if "fonctions" not in tests[t]}
    done = lancer(carte, ids, n, alone)
    late = carte.compare()
    carte.save()
    done.dire(where / "dernier.log")
    lost = [t for t in ids if t in tests and tests[t].get("a_lancer") and t not in late and tests[t].get("etat") != "echec"]
    if lost:
        print(f"  PAS LANCÉS : {len(lost)}, dont {lost[0]}")
    if late:
        print(f"Le code a changé pendant les tests : {len(late)} tests sont à relancer.")
    left = [t for t, r in tests.items() if r.get("a_lancer")]
    if left:
        game = sum(famille(t, tests[t]) == "jeu" for t in left)
        print(f"Reste, avant de publier : {len(left) - game} tests de code et de notes, {game} du jeu (essais.py ; essais.py jeu ; essais.py verifier).")
    return 0 if done.ok() and not lost else 1


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
    raise SystemExit(main(sys.argv[1:]))
