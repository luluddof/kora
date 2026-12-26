"""juge.py [graines...] : compare le moteur aux vraies dates du banc."""
import sys, statistics as st, moteur as M
from monde_reel import monde, corrige
U = lambda *ids, s=0.12: lambda p: any(p.usage(i) > s for i in ids)
A = lambda *ids, s=0.004: lambda p: any(p.a.get(i, 0) > s for i in ids)
def I(*q):
    return lambda p: sum(x for d in p.idees.values() for i, x in d.items() if i in q) > 0.25
TEST = dict(
 agriculture=lambda p: p.act.get("champ", 0) > .5, elevage=lambda p: p.act.get("elevage", 0) > .12, village=lambda p: p.dens > 3 and p.F["conserver"] >= 2,
 irrigation=U("canaux", "riziere", "roue_godets"), araire=U("araire", "charrue_versoir"), hache_polie=U("hache_polie", s=.3),
 cuivre=U("creuset_cuivre", "cuivre_arsenic", "bronze_etain"), bronze=U("bronze_etain", s=.2), fer=U("bas_fourneau", "cheminee_tirage", "fonte_precoce", "haut_fourneau", s=.2),
 fonte=U("fonte_precoce", "haut_fourneau", "fonte_coke"), charbon_de_terre=U("charbon_terre"), roue=U("chariot", "charrette_a_cheval"), char=A("chars", "char_leger"),
 cavalerie=A("archers_montes", "confederation_steppe", "cavalerie_lourde", "cataphractes", "cavaliers_empruntes", "ost_feodal", "cheval_monte", s=.008), etrier=A("etrier", s=.01),
 voile=U("voile_carree", "voile_au_vent"), haute_mer=U("navire_de_haute_mer", "pirogue_a_balancier"), boussole=U("boussole"), moulin_eau=U("roue_eau"),
 terrasses=U("terrasses", "chinampas"), rouet=U("rouet"), horloge=U("horloge_poids"), pompe_feu=U("machine_feu", "mine_a_vapeur", s=.06), acier_creuset=U("acier_creuset"),
 vapeur=U("vapeur_tournante", s=.08), ecriture=U("ecriture_comptes", "ecriture_rituelle", "alphabet"), alphabet=U("alphabet"), zero=U("zero_positionnel"), papier=U("papier"),
 imprimerie=U("planche_gravee", "presse_a_caracteres"), inoculation=U("variolisation"), monnaie=U("piece_frappee"), papier_monnaie=U("banque_billet"), quipu=U("cordes_nouees", s=.3),
 murs=A("palissade", "rempart_terre", "muraille_pierre", s=.05), ville=lambda p: p.dens > 14 and p.surplus > .3 and p.F["conserver"] >= 2 and p.F["coordonner"] >= 3, etat=lambda p: p.F["coordonner"] >= 4,
 empire=lambda p: p.F["coordonner"] >= 5, loi_ecrite=U("droit_ecrit"), poudre=A("lance_a_feu", "arquebuse", "bombarde", "canon_bronze", "canon_fonte", s=.002))
def note(D, dates, regions=None):
    """De 0 a 1 : juste quand la chose vient a son heure, ou ne vient pas la ou elle n'est jamais venue."""
    T = N = 0.0
    for i, r in D.region.items():
        if regions and i not in regions: continue
        lim = r.get('contact') or 1850
        for k, q in D.repere.items():
            if k not in TEST: continue
            v, s = q['dates'].get(i), dates[i].get(k)
            if s is not None and s > lim: s = None
            if v is not None and v > lim: v = None
            if v is not None: v = max(v, -9500)
            if v is None and s is None: T += 0.5; N += 0.5
            elif v is None or s is None: N += 1
            else: T += max(0, 1 - abs(s - v) / (2.5 * q.get('marge', 600))); N += 1
    return T / N
def suit(D, graine, fin=1850, **k):
    """Fait tourner et note la premiere date de chaque repere (deux pas de suite)."""
    m = monde(D, graine, **k); dates = {p.nom: {} for p in m.p}
    while m.an < fin:
        m.pas()
        for p in m.p:
            for r, f in TEST.items():
                if r not in dates[p.nom] and f(p): dates[p.nom][r] = m.an
    return m, dates
def compare(D, dates, detail=False):
    bon = faux = manque = jamais = 0; ecarts = []; L = []
    for i, r in D.region.items():
        lim = r.get("contact") or 1850
        for k, q in D.repere.items():
            if k not in TEST: continue
            v = q["dates"].get(i, None); s = dates[i].get(k)
            if s is not None and s > lim: s = None
            if v is not None and v > lim: v = None
            if v is not None and v < -10000: v = -10000
            if v is None and s is None: jamais += 1
            elif v is None: faux += 1; L.append((i, k, "invente a tort", s))
            elif s is None: manque += 1; L.append((i, k, "manque", v))
            else: bon += 1; ecarts.append((s - v) / q.get("marge", 600)); L.append((i, k, v, s))
    return dict(present=bon, jamais_juste=jamais, invente_a_tort=faux, manque=manque, ecart_median=round(st.median(ecarts), 2) if ecarts else None, dans_la_marge=round(sum(abs(e) <= 1 for e in ecarts) / max(1, len(ecarts)), 2), dans_deux=round(sum(abs(e) <= 2 for e in ecarts) / max(1, len(ecarts)), 2)), L
if __name__ == "__main__":
    D = M.Donnees(corrige=corrige); g = [int(x) for x in sys.argv[1:]] or [1]
    for x in g:
        m, d = suit(D, x); r, L = compare(D, d); print(x, r)
    regs = list(D.region); print(f"{'repere':16}" + "".join(f"{r[:11]:>13}" for r in regs))
    for k, q in D.repere.items():
        if k in TEST: print(f"{k:16}" + "".join(f"{str(q['dates'].get(r) if q['dates'].get(r) is not None else '.'):>6}/{str(d[r].get(k, '.')):>6}" for r in regs))
    for p in m.p: print(f"{p.nom:16} dens={p.dens:5.1f} surplus={p.surplus:.2f}", {k: round(v, 2) for k, v in p.act.items() if k in M.VIVRES}, " ".join(f"{k[:5]}{v:.1f}" for k, v in p.F.items()))
