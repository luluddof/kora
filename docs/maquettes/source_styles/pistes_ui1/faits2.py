from donnees import *
from src.kora import goods, sites as S, orders, points, bands as B, events, sim, globe
from src.kora.layout import *
from src.kora.render import view_params
import copy
st,play,r=jeu("an20"); me=1
s,v=village(st); n=st.bands[63]; play.selected=63
print("lieues",points.lieux(st.world,n,v),"sem",B.home_weeks(st,n,v))
a=serie(st,s,v); print(a["vide"],a["perdus"],a["recolte"],[(w,round(f*116)) for w,f,*_ in a["points"]][::4], round(villages.expected_harvest(st,s,v)))
c=serie(st,s,v,stock=v.stock+923); print("avec don",c["vide"],c["perdus"], c["creux"])
print({k:orders.__dict__[k] for k in ()}, [x for x in dir(orders) if x[0]!="_"][:60])
print("hints",orders.hints(st,63))
sp=carte(st,play,r,s,800,470)
gcx,gcy,focal,dist=view_params(play.zoom,W,H,render.HUD_HEIGHT)
def hexa(x,y): return globe.pixel_to_hex_globe(x,y,play.globe_yaw,play.globe_pitch,play.globe_roll,gcx,gcy,focal,dist,st.world) 
import inspect; print(inspect.signature(globe.pixel_to_hex_globe))
