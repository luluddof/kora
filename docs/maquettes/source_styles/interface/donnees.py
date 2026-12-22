"""Les VRAIS nombres de la partie, dits en semaines, en gens et en liens."""
import inspect
from socle import *
from src.kora import bands, chiefs, diplo, events, population, sites, villages
_src = inspect.getsource(villages._walk).replace("def _walk(", "def _walk_trace(")
_cle = "            if food < low:\n"
assert _cle in _src
_src = _src.replace(_cle, "            _TRACE.append((week, max(0.0, real) / max(1.0, alive), lost, season.value))\n" + _cle)
villages.__dict__["_TRACE"] = []
exec(compile(_src, "trace", "exec"), villages.__dict__)
def serie(st, site, band, ration=None, stock=None):
    """[(semaine, semaines de vivres au grenier, gens perdus, saison)] jusqu'a la recolte."""
    keep = band.stock
    if stock is not None: band.stock = max(0.0, stock)
    try:
        villages.__dict__["_TRACE"] = []
        _at, low, vide, perdus = villages._walk_trace(st, site, band, ration, (), True)
        out = [(0, band.stock / band.population, 0, st.world.hex_season(site.hex).value)] + list(villages.__dict__["_TRACE"])
    finally: band.stock = keep
    return {"points": out, "creux": low, "vide": vide, "perdus": perdus, "recolte": villages.harvest_in(st, site)}
def saisons(st, h, n=52):
    """[(saison, semaines)] a venir en ce lieu."""
    ligne = bands.season_line(st.world, h, st.clock.week, n); out = []
    for s in ligne:
        if out and out[-1][0] == s.value: out[-1][1] += 1
        else: out.append([s.value, 1])
    return out
def village(st):
    s = next((s for s in st.sites.values() if s.kind == "village" and s.tribe_id == st.viewer), None)
    return (s, st.bands[s.data.band]) if s else (None, None)
if __name__ == "__main__":
    for nom in ("an20", "an48"):
        st, play, r = jeu(nom); s, b = village(st)
        print(nom, saisons(st, s.hex)); a = serie(st, s, b)
        print({k: v for k, v in a.items() if k != "points"}, [(w, round(f, 1), l) for w, f, l, _ in a["points"]][::3])
        for nomg, kw in (("ration", dict(ration=villages.ration_weeks(st, s, b))), ("+923", dict(stock=b.stock + 923)), ("-300", dict(stock=b.stock - 300)), ("+512?", dict(stock=b.stock + 512))):
            c = serie(st, s, b, **kw); print(nomg, {k: v for k, v in c.items() if k != "points"})
        print(population.counts(b), st.tribes[st.viewer].tally, population.year_line(b.tally) if b.tally else "")
        if nom == "an48":
            t = 64; me = st.viewer
            print("rel", diplo.relation(st, me, t), diplo.level(st, me, t), diplo.reasons(st, me, t), diplo.power(st, me), diplo.power(st, t), diplo.pop_of(st, t))
            for a in ("alliance", "tribut", "trade", "gift", "treve", "war"):
                try: print(a, diplo.evaluate(st, me, t, a))
                except Exception as e: print(a, "err", repr(e)[:80])
            print(diplo.gift_sizes(st, me, t))
            from src.kora import render_peuples
            for q in render_peuples.known_peoples(st):
                q = q if isinstance(q, int) else q.id
                print(q, st.tribes[q].name, round(diplo.relation(st, me, q)), round(diplo.power(st, q)), diplo.pop_of(st, q), diplo.status_line(st, me, q))
