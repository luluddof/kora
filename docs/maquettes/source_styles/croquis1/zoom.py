import pygame, sys
s=pygame.Surface((1536,1000))
for i,n in enumerate(("realiste","maquette","atlas","papier")):
    im=pygame.image.load(f"./docs/maquettes/styles2/{n}.png"); s.blit(pygame.transform.scale_by(im.subsurface((560,250,384,250)),2),((i%2)*768,(i//2)*500))
pygame.image.save(s,'essais/zoom.png')
