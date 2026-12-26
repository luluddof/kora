"""lire.py : lit un fichier de donnees sans l'executer (litteraux et dict(cle=valeur) seulement)."""
import ast
def _v(n):
    if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "dict" and not n.args:
        return {k.arg: _v(k.value) for k in n.keywords}
    if isinstance(n, ast.List): return [_v(x) for x in n.elts]
    if isinstance(n, ast.Tuple): return tuple(_v(x) for x in n.elts)
    if isinstance(n, ast.Dict): return {_v(k): _v(v) for k, v in zip(n.keys, n.values)}
    return ast.literal_eval(n)
def lire(p):
    return {n.targets[0].id: _v(n.value) for n in ast.parse(open(p, encoding="utf-8").read()).body if isinstance(n, ast.Assign)}
