#!/usr/bin/env python3
"""Prépare les sources du groupement Beepz de l'accueil.

    python3 tools/build_beepz_home.py && python3 tools/build_projects.py

Jumeau de `home_sources()` dans build_swame.py : on ne fait ici que PRÉPARER des
PNG pleine définition dans assets/home/src/projects/ (hors dépôt), arrondis cuits
dans l'alpha ; c'est build_projects.py qui les réduit à la taille lue dans le CSS.

Les sources de Beepz ont disparu au ménage du 11 septembre 2026 : on repart donc
des fichiers SERVIS, ce qui suffit — tous sont au moins deux fois plus grands que
leur affichage dans le groupement.

LES BORDS SONT CEUX DES DEUX AUTRES GROUPEMENTS : coins arrondis, aucun cadre. La
photo portait un cadre crème façon polaroïd à angles droits, le seul du genre dans
la section ; on le rogne. Les rayons sont en proportion de la largeur, aux mêmes
rapports que Swame (≈ 2 % pour un écran desktop, ≈ 5 % pour une photo).
"""

import os

from PIL import Image, ImageDraw

HOME_SRC = "assets/home/src/projects"


def rounded(im, radius):
    im = im.convert("RGBA")
    mask = Image.new("L", im.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, im.width - 1, im.height - 1), radius, fill=255)
    im.putalpha(mask)
    return im


def original(path):
    """Le fichier servi, copié UNE fois dans src/ avant que build_projects.py ne
    le réécrive : c'est cette copie qu'on relit ensuite, sans quoi une seconde
    passe rognerait le cadre d'une photo qui n'en a déjà plus."""
    keep = os.path.join(HOME_SRC, "orig-" + os.path.basename(path).replace(".webp", ".png"))
    if not os.path.exists(keep):
        Image.open(path).save(keep)
    return Image.open(keep)


def main():
    os.makedirs(HOME_SRC, exist_ok=True)

    # La landing desktop : le hero de la refonte, coupé au filet qui le sépare de
    # la section suivante (y = 820) pour ne garder que le premier écran.
    landing = Image.open("assets/beepz/hero-after.webp").convert("RGB")
    landing = landing.crop((0, 0, landing.width, 812))
    rounded(landing, round(landing.width * 0.021)).save(os.path.join(HOME_SRC, "beepz-landing.png"))

    # La photo, sans son cadre crème de 13 px (mesuré).
    photo = original("assets/home/projects/beepz-picture.webp").convert("RGB")
    photo = photo.crop((14, 14, 632, 784))
    rounded(photo, round(photo.width * 0.053)).save(os.path.join(HOME_SRC, "beepz-picture.png"))

    # Le téléphone et la voiture sont des détourages : rien à arrondir.
    for name in ("beepz-iphone", "beepz-car"):
        original(f"assets/home/projects/{name}.webp").convert("RGBA").save(
            os.path.join(HOME_SRC, name + ".png"))

    print(f"4 sources écrites dans {HOME_SRC}/")


if __name__ == "__main__":
    main()
