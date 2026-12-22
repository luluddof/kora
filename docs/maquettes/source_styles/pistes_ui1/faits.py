from donnees import *
from src.kora import goods, sites as S, orders, points, bands as B, events
st,play,r=jeu("an20"); me=1
for b in st.bands.values():
    if b.tribe_id!=me: continue
    p=B.provisions(st,b) if not b.village else None
    print(b.id,b.leader.name,b.population,"stock",round(b.stock),"max",round(B.stock_max(b,st)),"collecte",round(B.forage_now(st,b)), p and {k:(round(p[k]) if isinstance(p[k],(int,float)) else p[k]) for k in ("low","low_at","winter","winter_in","winter_end","winter_weeks","need","out","ahead")}, "surplus",round(S.surplus(st,b)) if not b.village else "")
n=st.bands[63]; print(vars(n).keys())
s,v=village(st)
print("lieues Nera-Anmae",points.lieux(st.world,n,v), "semaines",B.weeks_between(st,n,v))
try: print(orders.why(st,63))
except Exception as e: print([x for x in dir(orders) if not x.startswith("__")])
print("evts",[k for k in st.__dict__ if "ev" in k])
a=serie(st,s,v); print(a["vide"],a["perdus"],a["recolte"],[(w,round(f*116)) for w,f,*_ in a["points"]][::4], round(villages.expected_harvest(st,s,v)))
low=S.surplus(st,n); c=serie(st,s,v,stock=v.stock+low); print("avec don",c["vide"],c["perdus"])
