import sys; sys.stdout.reconfigure(encoding="utf-8")
from donnees import *
from src.kora import bands as B, events, population, familles
for nom in ("an20","an48"):
    st,play,r=jeu(nom); me=1
    print("=====",nom, population.year_row(st,me), "du", villages.year_due(st,me))
    for i in events.pending(st,me):

        from src.kora import events_data as D
        ev=D.EVENTS[i.event_id]
        print(ev.title,"|",ev.text)
        for o in ev.options: print("  -",o.label, events.summary_chips(st,i,o))
    s,v=village(st)
    print(villages.occupation_lines(st,v)); print(s.data.teams,s.data.buildings)
    print("chef",v.leader.name, "tribe chief", [ (b.leader.name,b.village) for b in st.bands.values() if b.tribe_id==me])
    print(familles.__doc__[:200])
    try: print([ (f.name if hasattr(f,"name") else f) for f in st.familles.values()][:8])
    except Exception as e: print(e)
    from src.kora import batiments as bt
    if nom=="an48":
        print([x for x in dir(bt) if x[0]!="_"][:80])
