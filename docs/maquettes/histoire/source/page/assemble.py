"""assemble.py DONNEES.json SORTIE.html : met les donnees et les gestes de jeu dans la page (un seul fichier, rien a installer)."""
import sys, os, json, runpy
ICI = os.path.dirname(os.path.abspath(__file__)); d = json.load(open(sys.argv[1], encoding="utf-8")); g = runpy.run_path(os.path.join(ICI, "..", "donnees", "gestes.py"))
d["gestes"] = {x["id"]: dict(n=x["nom"], l=x["vie"], o=x["oblige"], v=x["ouvre"], x=x["expose"], w=x["veulent"], c=x["craignent"]) for x in g["GESTES"]}
tr = lambda t: dict(n=t["nom"], c=t["change"], k=t["contrepartie"], o=t["ouvre"], f=t["ferme"])
d["gen"] = [dict(i=x["id"], n=x["nom"], r=x["noms"], t=[tr(t) for t in x["traits"]], p=x["passage"]) for x in g["GENERATIONS"]]
t = json.dumps(d, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/"); m = open(os.path.join(ICI, "modele.html"), encoding="utf-8").read()
open(sys.argv[2], "w", encoding="utf-8", newline="\n").write(m.replace("/*DONNEES*/", t)); print(round(os.path.getsize(sys.argv[2]) / 1e6, 2), "Mo")
