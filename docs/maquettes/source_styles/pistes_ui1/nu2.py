from donnees import *
st,play,r=jeu("an48"); s,b=village(st)
sp=carte(st,play,r,s,768,470); z=play.zoom
from src.kora.render import view_params
for k in (1.3,1.8,2.4):
    try:
        play.zoom=z*k
        for a in ("zoom_goal","zoom_to"):
            if hasattr(play,a): setattr(play,a,z*k)
        r._gpu_key=None; image(play,r,2); print(k,play.zoom,z,view_params(play.zoom,W,H,52),r.pawn_spots.get(b.id))
        import socle; socle._NUE=True; image(play,r,2); socle._NUE=False
        pygame.image.save(r.screen,str(ICI/f"nu_z{k}.png"))
    except Exception as e: print(k,repr(e))
