"""Les visuels de la page Kaddy (`projet-kaddy.html`).

Lit les originaux dans `assets/kaddy/src/` (hors dépôt) et écrit les `.webp`
servis dans `assets/kaddy/<section>/`, un dossier par section du document.

Les sources viennent du dépôt de Kaddy (`C:/code/kaddy`) : les écrans de
`marketing/linkedin-2026-12/assets/`, la mascotte et les 27 rayons de
`public/illustrations/`. `--collect` les recopie avant de travailler.

Comme `build_swame.py`, les largeurs sont dans le MANIFESTE et non lues dans
le CSS : la page est faite de compositions libres, pas de pièces en `width: %`.
La cible vaut deux fois la largeur d'affichage maximale (densité 2), et le
script n'agrandit jamais : il signale les sources trop petites.

    py tools/build_kaddy.py [--collect]
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "assets" / "kaddy" / "src"
OUT = ROOT / "assets" / "kaddy"
KADDY = Path("C:/code/kaddy")

# (source dans src/, destination sous assets/kaddy/, largeur cible en px)
MANIFEST = [
    # La couverture : les trois plaques de `.case-hero`.
    ("d-menu.jpg", "cover/menu.webp", 1760),
    ("d-recettes.jpg", "cover/recettes.webp", 1320),
    ("m-courses.jpg", "cover/courses.webp", 720),
    # 01 · Le problème : le parcours d'avant et celui d'après.
    ("titre-menu.webp", "probleme/planifier.webp", 300),
    ("bring.png", "probleme/bring.webp", 96),
    ("jow.png", "probleme/jow.webp", 96),
    # 02 · Pour qui : l'architecture et les deux moments d'usage.
    ("app-icon.webp", "cible/icone.webp", 128),
    ("d-placard.jpg", "cible/placard.webp", 1600),
    ("connexion-planifier.webp", "cible/planifier.webp", 520),
    ("connexion-simplifier.webp", "cible/magasin.webp", 520),
    # 03 · Les décisions.
    ("menu-cal.jpg", "decisions/menu-calendrier.webp", 2200),
    ("au-menu.webp", "decisions/au-menu.webp", 520),
    ("recette-a-completer.webp", "decisions/a-completer.webp", 300),
    ("m-courses-coton.jpg", "decisions/courses-coton.webp", 720),
    # 04 · Du prototype au produit.
    ("inscription.jpg", "produit/inscription.webp", 1160),
    # 05 · Les détails.
    ("m-menu.jpg", "details/menu.webp", 720),
    ("m-placard.jpg", "details/placard.webp", 720),
    ("verifie-placard.jpg", "details/verifie-placard.webp", 1200),
    ("kaddy-termine.webp", "details/termine.webp", 480),
    ("logo-wordmark.webp", "details/wordmark.webp", 600),
    # 06 · Résultats.
    ("bilan-semaine-remplie.webp", "resultats/semaine.webp", 200),
    ("bilan-nouvelles-recettes.webp", "resultats/nouvelles.webp", 219),
    ("bilan-repas-differents.webp", "resultats/varier.webp", 270),
    # 07 · La méthode.
    ("connexion-cuisiner.webp", "methode/cuisiner.webp", 520),
]

# Les 27 rayons, dans l'ordre d'un supermarché (data/aisles.json de Kaddy).
AISLES = [
    "viandes-volailles", "poissonnerie", "fruits-legumes", "boulangerie",
    "lait-oeufs", "cremerie-yaourts", "desserts", "fromages", "charcuterie",
    "produits-cuisines", "surgeles", "conserves-legumes", "plats-cuisines",
    "assaisonnements-condiments", "pates-riz-feculents", "aperitif",
    "produits-du-monde", "bio-vegetal", "boissons-chaudes", "epicerie-sucree",
    "aide-cuisine", "friandises", "boissons", "hygiene", "entretien-nettoyage",
    "maison-loisirs", "autres",
]
MANIFEST += [(f"rayons/{a}.webp", f"rayons/{a}.webp", 160) for a in AISLES]
# Les gribouillis du panneau de connexion, pour sa reprise dans la planche des interactions.
MANIFEST += [
    ("connexion-gribouillis-gauche.webp", "interactions/gribouillis-gauche.webp", 320),
    ("connexion-gribouillis-droite.webp", "interactions/gribouillis-droite.webp", 480),
]

COLLECT = [
    (KADDY / "marketing/linkedin-2026-12/assets", SRC),
    (KADDY / "public/illustrations", SRC),
    (KADDY / "public/illustrations/rayons", SRC / "rayons"),
]


def collect() -> None:
    for here, there in COLLECT:
        there.mkdir(parents=True, exist_ok=True)
        for f in here.iterdir():
            if f.is_file():
                shutil.copy2(f, there / f.name)


def build() -> None:
    soft, missing = [], []
    for src, dest, width in MANIFEST:
        path = SRC / src
        if not path.exists():
            missing.append(src)
            continue
        im = Image.open(path)
        im = im.convert("RGBA") if im.mode in ("RGBA", "LA", "P") else im.convert("RGB")
        if im.width < width:
            soft.append((src, im.width, width))
        elif im.width > width:
            im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
        out = OUT / dest
        out.parent.mkdir(parents=True, exist_ok=True)
        im.save(out, "WEBP", quality=84, method=6)
        print(f"{dest:40} {im.width}x{im.height}  {out.stat().st_size // 1024} Ko")
    for src, have, want in soft:
        print(f"  ! {src} : {have} px pour {want} voulus, sortie à sa taille native")
    for src in missing:
        print(f"  ! source absente : {src}")


# Les scènes de la mascotte, générées par Vincent pour cette page (2000 x 1125,
# sur fond BLANC opaque, compressé). Tout pixel quasi blanc devient transparent,
# où qu'il soit — un remplissage depuis les bords laissait opaques les blancs
# ENCLOS (entre les jambes, sous un bras). Le corps crème de la mascotte
# (~#FFF6E5) est à 26 niveaux du blanc, au-dessus du seuil : il reste opaque.
# Entre les deux, alpha en rampe et couleur dé-prémultipliée sur le blanc, pour
# qu'aucun liseré clair ne reste sur les planches sombres. Le plancher (`NOISE`)
# efface les artefacts de compression du fond.
SCENES = ["caddie", "restaurant", "rayons", "feta", "sync", "carton", "methode"]
SCENE_WIDTH = 1200
NOISE, WHITE_T = 4, 20


def detour(im: Image.Image) -> Image.Image:
    import numpy as np

    rgb = np.asarray(im.convert("RGB")).astype(np.float32)
    d = 255 - rgb.min(axis=2)
    a = np.clip((d - NOISE) / (WHITE_T - NOISE), 0, 1)
    safe = np.maximum(a, 1e-3)[..., None]
    col = np.clip((rgb - (1 - a[..., None]) * 255) / safe, 0, 255)
    res = Image.fromarray(np.dstack([col, a * 255]).astype(np.uint8), "RGBA")
    pad = 8
    l, t, r, b = res.getbbox()
    return res.crop((max(l - pad, 0), max(t - pad, 0), min(r + pad, res.width), min(b + pad, res.height)))


def build_scenes() -> None:
    for name in SCENES:
        path = SRC / "scenes" / f"{name}.webp"
        if not path.exists():
            print(f"  ! source absente : scenes/{name}.webp")
            continue
        im = detour(Image.open(path))
        if im.width > SCENE_WIDTH:
            im = im.resize((SCENE_WIDTH, round(im.height * SCENE_WIDTH / im.width)), Image.LANCZOS)
        out = OUT / "scenes" / f"{name}.webp"
        out.parent.mkdir(parents=True, exist_ok=True)
        im.save(out, "WEBP", quality=84, method=4)
        print(f"scenes/{name + '.webp':33} {im.width}x{im.height}  {out.stat().st_size // 1024} Ko")


# Le parcours de la planche 01 (Planifier, Acheter, Cuisiner) reprend le trio
# des cartes de connexion de Kaddy, dans leurs versions ANIMÉES (WebP animés à
# fond transparent, voir design/animation-connexion.md dans Kaddy). Les fichiers
# portent une large marge transparente : toutes les images d'une animation sont
# rognées sur la MÊME boîte — l'union de leurs contenus —, sinon le personnage
# sauterait d'une image à l'autre. La première image sort aussi seule, en image
# fixe pour le mouvement réduit, sur la même boîte. Affichées à ~104 px, 220 px
# de fichier les couvrent en densité 2 ; avec un encodage avec perte, c'est ce
# qui ramène 1,3 Mo à quelques centaines de Ko.
PARCOURS_W = 220
#
# Planifier et Cuisiner ont été remplacés le 20 décembre 2026 par deux
# illustrations FIXES fournies par Vincent (l'ardoise du menu, le saladier) : une
# source d'une seule image passe par le même chemin, et sort deux fichiers
# identiques — l'« animé » et le fixe —, si bien que le HTML n'a pas bougé.
PARCOURS = [
    ("connexion-planifier-v2.webp", "planifier"),
    ("connexion-simplifier-anime.webp", "acheter"),
    ("connexion-cuisiner-v2.webp", "cuisiner"),
]


def build_parcours() -> None:
    from PIL import ImageSequence

    for src, name in PARCOURS:
        anim = Image.open(SRC / src)
        frames, durations = [], []
        for f in ImageSequence.Iterator(anim):
            durations.append(f.info.get("duration", 66))
            frames.append(f.convert("RGBA"))
        boxes = [f.getbbox() for f in frames if f.getbbox()]
        box = (min(b[0] for b in boxes), min(b[1] for b in boxes),
               max(b[2] for b in boxes), max(b[3] for b in boxes))
        w = min(PARCOURS_W, box[2] - box[0])
        h = round((box[3] - box[1]) * w / (box[2] - box[0]))
        frames = [f.crop(box).resize((w, h), Image.LANCZOS) for f in frames]
        out = OUT / "parcours" / f"{name}.webp"
        out.parent.mkdir(parents=True, exist_ok=True)
        frames[0].save(out, "WEBP", save_all=True, append_images=frames[1:], duration=durations,
                       loop=0, quality=72 if len(frames) > 1 else 84, method=4)
        fixe = OUT / "parcours" / f"{name}-fixe.webp"
        frames[0].save(fixe, "WEBP", quality=84, method=6)
        print(f"parcours/{name}.webp  {w}x{h} x{len(frames)}  {out.stat().st_size // 1024} Ko"
              f"  (fixe {fixe.stat().st_size // 1024} Ko)")


# Le groupement de la section projets de l'accueil. On ne fait ici que PRÉPARER
# ses sources, dans assets/home/src/projects/ (hors dépôt) : c'est ensuite
# tools/build_projects.py qui les réduit à leur taille d'affichage, lue dans le
# CSS — même partage que build_swame.py. Les coins arrondis sont cuits dans
# l'alpha, comme pour les pièces de Beepz et de Swame : aucun cadre en CSS.
HOME_SRC = ROOT / "assets" / "home" / "src" / "projects"
INK = (15, 18, 38, 255)  # le cadre des téléphones de la page Kaddy (#0f1226)


def _rounded(im: Image.Image, radius: int) -> Image.Image:
    from PIL import ImageDraw

    im = im.convert("RGBA")
    mask = Image.new("L", im.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, im.width - 1, im.height - 1), radius, fill=255)
    im.putalpha(mask)
    return im


def build_home_sources() -> None:
    HOME_SRC.mkdir(parents=True, exist_ok=True)
    # Le Menu sur ordinateur, à plat, coins arrondis.
    menu = Image.open(SRC / "d-menu.jpg")
    _rounded(menu, round(menu.width * .018)).save(HOME_SRC / "kdy-menu.png")
    # Mon Kaddy sur téléphone, dans le même cadre d'encre que sur la page.
    shot = _rounded(Image.open(SRC / "m-courses.jpg"), round(1170 * .11))
    pad = round(shot.width * .035)
    phone = _rounded(Image.new("RGBA", (shot.width + 2 * pad, shot.height + 2 * pad), INK),
                     round(1170 * .11) + pad)
    phone.alpha_composite(shot, (pad, pad))
    phone.save(HOME_SRC / "kdy-phone.png")
    # La mascotte au caddie, détourée comme les scènes de la page.
    detour(Image.open(SRC / "scenes" / "caddie.webp")).save(HOME_SRC / "kdy-mascotte.png")
    # L'icône de l'app : fond jaune et coins arrondis déjà dans le fichier.
    shutil.copy2(KADDY / "public" / "favicon-512.png", HOME_SRC / "logo-kaddy-left.png")
    print("sources de l'accueil prêtes dans assets/home/src/projects/")


if __name__ == "__main__":
    if "--home" in sys.argv:
        build_home_sources()
        sys.exit()
    if "--collect" in sys.argv:
        collect()
    if "--scenes" in sys.argv:
        build_scenes()
    elif "--parcours" in sys.argv:
        build_parcours()
    else:
        build()
        build_scenes()
        build_parcours()
