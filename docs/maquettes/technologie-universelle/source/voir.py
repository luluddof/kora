"""Les mondes en court, pour choisir et raconter : voir.py première combien -> ../mondes_courts.json"""
import json, os, sys
from concurrent.futures import ProcessPoolExecutor
import exporter
G = ["nôtre", "îles", "sec", "vert"]
if __name__ == "__main__":
    a, n = int(sys.argv[1]), int(sys.argv[2])
    with ProcessPoolExecutor(4) as ex:
        R = list(ex.map(exporter.resume, [(a + i, G[i % 4]) for i in range(n)]))
    json.dump(R, open("./mondes_courts.json", "w", encoding="utf-8"), ensure_ascii=False)
    for r in R:
        m = {}
        for an, n_, _ in r["mondes"]:
            m.setdefault(n_, an)
        print(r["graine"], r["genre"], "| mondes", m, "| séparés", [(x[0], x[1], x[2]) for x in r["separes"]], "| ciel", r["premiers"].get("sortir_ciel"), "| chutes", len(r["chutes"]), "| profonds", len(r["profonds"]))
