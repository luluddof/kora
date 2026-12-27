"""Assemble ce que les agents ont ecrit : matieres, procedes, schemas, principes, fonctions."""
from __future__ import annotations

import importlib


class Nature:
    FREQ_PROC = 0.004  # par an, pour mille personnes qui font le geste, un accident utile

    def __init__(self, guerre=True, vie=True, poudre=False):
        self.M = {m.id: m for m in importlib.import_module("matieres").MATIERES}
        self.P = list(importlib.import_module("procedes").PROCEDES)
        self.PROC = {p.id: p for p in self.P}
        mods = [importlib.import_module(n) for n, on in (("schemas_vie", vie), ("schemas_guerre", guerre), ("poudre", poudre)) if on]
        self.S = [s for m in mods for s in m.SCHEMAS]
        self.SCH = {s.id: s for s in self.S}
        self.PRI, self.F, self.POUR = {}, {}, {}
        for m in mods:
            self.PRI |= m.PRINCIPES
            self.F |= getattr(m, "FONCTIONS", {})
            self.POUR |= getattr(m, "POUR", {})
        self.SERT = {}
        for s in self.S:
            for f in s.sert:
                self.SERT.setdefault(f, []).append(s)
        self.PAR_GESTE, self.PROC_PAR_GESTE = {}, {}
        for pid, (phrase, gestes, cond) in self.PRI.items():
            for g, freq in gestes.items():
                self.PAR_GESTE.setdefault(g, []).append((pid, (phrase, freq, self._cond(cond))))
        for p in self.P:
            for g in p.voisins:
                self.PROC_PAR_GESTE.setdefault(g, []).append(p)

    @staticmethod
    def _cond(cond):
        """Les conditions d'un phenomene : matieres presentes, capacites."""
        if callable(cond):
            return cond
        cond = dict(cond or {})
        mats = tuple(cond.get("matieres", ()))
        caps = dict(cond.get("caps", cond.get("capacites", {})))
        return lambda monde, p: all(monde.a(p, s) for s in mats) and all(p.caps.get(k, 0) >= v for k, v in caps.items())

    def controle(self):
        """Ce qui ne colle pas entre les fichiers."""
        out = []
        for s in self.S:
            if s.principe not in self.PRI:
                out.append(f"{s.id} : principe inconnu {s.principe}")
            for f in s.sert:
                if f not in self.F:
                    out.append(f"{s.id} : fonction sans valeur {f}")
        for p in self.P:
            if p.sortie not in self.M:
                out.append(f"{p.id} : sortie inconnue {p.sortie}")
            for sel, _k in p.entree:
                if ":" not in sel and sel not in self.M:
                    out.append(f"{p.id} : entree inconnue {sel}")
        return out
