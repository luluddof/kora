"""python planche.py SORTIE.png cols image1 image2 ... : une planche-contact pour relire vite."""
import sys, pygame
out, cols, *ims = sys.argv[1:]; cols = int(cols); w = 1536 // 1 if cols == 1 else 1000; h = w * 864 // 1536
rows = (len(ims) + cols - 1) // cols; s = pygame.Surface((cols * w, rows * h))
for i, p in enumerate(ims): s.blit(pygame.transform.smoothscale(pygame.image.load(p), (w, h)), (i % cols * w, i // cols * h))
pygame.image.save(s, out)
