#!/usr/bin/env python3
"""Produit les visuels de la page Swame (projet-swame.html), en .webp.

    python3 tools/build_swame.py

Même règle que build_jm.py et build_jimizz.py : les originaux vivent hors dépôt,
dans assets/swame/src/, et seuls les .webp produits ici sont versionnés.

D'OÙ VIENNENT LES SOURCES. Toutes sortent du fichier Figma « Swame-Main »,
exportées par le connecteur Figma :

    src/screens/   les écrans, exportés à l'échelle 2 (1440 → 2880 px, 390 → 780)
    src/promo/     les visuels de promo de la campagne, exportés à l'échelle 1
    src/raw/       les photos de créateurs, telles qu'elles sont posées dans les
                   écrans (1024 px en général) — ce sont des images de maquette,
                   soft / lifestyle, choisies par Vincent pour la campagne

LA TAILLE CIBLE EST ÉCRITE DANS LE MANIFESTE, et c'est une entorse assumée à la
règle des autres build_* : ici aucune pièce n'est posée en `width: %` d'un cadre
de référence — la page est en grilles, et une case de grille ne porte pas sa
largeur dans le CSS. Le nombre est donc la largeur MAXIMALE d'affichage, en px
CSS, relevée sur la grille à 1512 px de fenêtre, et le script la double
(densité 2). Si tu élargis une colonne dans le CSS, reprends son nombre ici.

IL N'AGRANDIT JAMAIS. Une source plus petite que sa cible sort à sa taille, et
le script le dit en fin de passe.

LE RECADRAGE `crop` est un rapport largeur / hauteur : l'image est rognée au
centre (ou vers le haut, `top`) AVANT la réduction. Il ne sert qu'aux cartes de
la couverture, qui doivent toutes tomber en 9:16 quelle que soit leur source. Les
écrans, eux, ne sont jamais rognés ici : quand la page n'en montre que le haut,
c'est le CSS qui le décide (`object-fit`), et la visionneuse ouvre l'écran entier.
"""

import os
import shutil
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFilter

SRC = "assets/swame/src"
OUT = "assets/swame"
DENSITY = 2

# Interfaces : un artefact de compression se lit tout de suite sur du texte.
CRISP, SOFT = 90, 82

# nom de sortie → (source, largeur d'affichage max en px CSS, qualité, crop)
MANIFEST = {
    # La couverture : cinq cartes en 9:16, et l'écran de story au centre.
    "cover/c1.webp": ("raw/p3.png",       250, SOFT, (9 / 16, "center")),
    "cover/c2.webp": ("raw/h1201b7.png",  250, SOFT, (9 / 16, "center")),
    "cover/c3.webp": ("screens/m-story.png", 290, CRISP, None),
    "cover/c4.webp": ("raw/h3e486a.jpg",  250, SOFT, (9 / 16, "center")),
    "cover/c5.webp": ("raw/p7.png",       250, SOFT, (9 / 16, "center")),

    # La refonte : l'arborescence, un userflow et la couverture du design system.
    "refonte/arborescence.webp":  ("screens/arbo.png",     1288, CRISP, None),
    "refonte/userflow.webp":      ("screens/userflow.png",  560, CRISP, None),
    "refonte/design-system.webp": ("screens/ds-cover.png",  700, CRISP, None),

    # Côté fan : cinq écrans mobiles, puis deux écrans desktop.
    "fan/m-flow.webp":      ("screens/m-flow.png",      260, CRISP, None),
    "fan/m-story.webp":     ("screens/m-story.png",     260, CRISP, None),
    "fan/m-messages.webp":  ("screens/m-messages.png",  260, CRISP, None),
    "fan/m-pourboire.webp": ("screens/m-pourboire.png", 260, CRISP, None),
    "fan/m-publier.webp":   ("screens/m-publier.png",   260, CRISP, None),
    "fan/profil.webp":      ("screens/profil-medias.png", 820, CRISP, None),

    # Côté créateur : le Creator Studio et le studio de live.
    "createur/studio.webp": ("screens/studio.png",      960, CRISP, None),
    "createur/live.webp":   ("screens/live-studio.png", 820, CRISP, None),

    # La campagne : les visuels de promo (page « Campaign Visual » du Figma, et
    # la vignette de « Let's Play »). Le texte y est gros et plat : CRISP.
    "campagne/awards.webp":           ("promo/awards.jpg",           600, CRISP, None),
    "campagne/banner.webp":           ("promo/banner.png",           830, CRISP, None),
    "campagne/avatar.webp":           ("promo/avatar.png",           130, CRISP, None),
    "campagne/avatar-halloween.webp": ("promo/avatar-halloween.png", 130, CRISP, None),
    "campagne/giveaway.webp":         ("promo/giveaway.png",         420, CRISP, None),
    "campagne/letsplay.webp":         ("promo/letsplay.png",         420, CRISP, None),
}


def crop_to(im, ratio, anchor):
    w, h = im.size
    if w / h > ratio:                      # trop large : on rogne les côtés
        nw = round(h * ratio)
        x = (w - nw) // 2
        return im.crop((x, 0, x + nw, h))
    nh = round(w / ratio)                  # trop haute : on rogne en hauteur
    y = 0 if anchor == "top" else (h - nh) // 2
    return im.crop((0, y, w, y + nh))


def build(dst, src, css_w, quality, crop):
    path = os.path.join(SRC, src)
    if not os.path.exists(path):
        print(f"  {dst:28s} source absente ({src}), ignoré")
        return None
    im = Image.open(path)
    im = im.convert("RGBA") if im.mode in ("RGBA", "LA", "P") else im.convert("RGB")
    if im.mode == "RGBA" and im.getextrema()[3][0] == 255:
        im = im.convert("RGB")             # un alpha plein ne porte rien
    if crop:
        im = crop_to(im, *crop)

    want = css_w * DENSITY
    if im.width > want:
        im = im.resize((want, round(im.height * want / im.width)), Image.LANCZOS)
        how = "réduit"
    else:
        how = "tel quel"

    out = os.path.join(OUT, dst)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    im.save(out, "WEBP", quality=quality, method=6)
    print(f"  {dst:28s} {im.width:4d} × {im.height:<4d} q{quality}  "
          f"{os.path.getsize(out) / 1024:6.1f} Ko  ({how})")
    return im.size, im.width < want, want


# --- Les sources du groupement de l'accueil -----------------------------------
# La section projets de l'accueil a son propre script, build_projects.py, qui lit
# ses sources dans assets/home/src/projects/. On ne fait ici que les PRÉPARER, en
# PNG et à pleine définition — arrondis cuits dans l'alpha, comme le veut la
# section : c'est build_projects.py qui les réduit à la taille lue dans le CSS.

HOME_SRC = "assets/home/src/projects"
ORANGE = (255, 90, 31)          # l'orange de Swame, relevé sur les écrans


def rounded(im, radius):
    im = im.convert("RGBA")
    mask = Image.new("L", im.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, im.width - 1, im.height - 1), radius, fill=255)
    im.putalpha(mask)
    return im


def home_sources():
    os.makedirs(HOME_SRC, exist_ok=True)

    phone = Image.open(os.path.join(SRC, "screens/m-flow.png"))
    rounded(phone, 84).save(os.path.join(HOME_SRC, "swm-phone.png"))

    story = Image.open(os.path.join(SRC, "screens/m-story.png"))
    rounded(story, 84).save(os.path.join(HOME_SRC, "swm-story.png"))

    photo = crop_to(Image.open(os.path.join(SRC, "raw/p3.png")).convert("RGB"), 4 / 5, "center")
    rounded(photo, 48).save(os.path.join(HOME_SRC, "swm-photo.png"))

    # Le haut du Creator Studio : les quatre tuiles de chiffres et le graphe.
    studio = Image.open(os.path.join(SRC, "screens/studio.png")).convert("RGB")
    studio = studio.crop((0, 0, studio.width, round(studio.width * 0.56)))
    rounded(studio, 40).save(os.path.join(HOME_SRC, "swm-studio.png"))

    # L'icône de carte : la bulle du « a » de Swame, blanche sur un dégradé
    # orange, fond et arrondi cuits dans l'image comme les trois autres icônes.
    S = 660
    grad = Image.new("RGB", (S, S))
    top, bottom = (255, 138, 61), ORANGE
    for y in range(S):
        t = y / (S - 1)
        ImageDraw.Draw(grad).line([(0, y), (S, y)], fill=tuple(
            round(top[i] + (bottom[i] - top[i]) * t) for i in range(3)))
    icon = rounded(grad, round(S * 0.14))
    mark = bubble_mark(round(S * 0.52))
    icon.alpha_composite(mark, ((S - mark.width) // 2, (S - mark.height) // 2))
    icon.save(os.path.join(HOME_SRC, "logo-swame-left.png"))
    print(f"  sources du groupement d'accueil écrites dans {HOME_SRC}/")


# Le « a » en bulle et son point, recopiés du logo exporté de Figma
# (src/logo.svg, groupe « Group_5 »). Le tracé n'a que des M, C, L et Z absolus.
MARK_PATHS = [
    "M133.596 10.1839C133.697 10.3607 133.797 10.5404 133.894 10.7225C137.047 16.613 137.055 23.386 134.493 29.0459L136.521 32.837C137.444 34.5616 137.4 36.653 136.405 38.336C135.421 40.0012 133.571 41.0639 131.657 41.0501C127.45 41.0194 121.05 41.0426 116.842 41.0397C109.456 41.0347 102.16 37.3014 98.3995 30.2744C93.0817 20.3364 96.7164 7.88765 106.511 2.49217C112.402 -0.752542 119.186 -0.71244 124.817 1.99619C124.619 2.63127 124.513 3.30694 124.513 4.00786C124.513 7.69312 127.461 10.6849 131.093 10.6849C131.979 10.6849 132.824 10.5067 133.596 10.1839ZM126.431 33.6097C126.888 33.6102 127.311 33.3667 127.545 32.9692C127.778 32.5712 127.788 32.0777 127.57 31.6708C127.57 31.6703 127.57 31.6703 127.57 31.6703C126.716 30.0755 126.71 28.1519 127.54 26.5743C129.469 22.846 129.59 18.2406 127.463 14.2652C124.073 7.92825 116.249 5.577 110.003 9.01724C103.758 12.4575 101.44 20.3953 104.831 26.7317C107.27 31.2892 112.057 33.6117 116.847 33.6147C119.53 33.6167 123.101 33.6083 126.431 33.6097Z",
    "M131.093 8.0181C133.275 8.0181 135.044 6.22319 135.044 4.00906C135.044 1.79492 133.275 0 131.093 0C128.91 0 127.141 1.79492 127.141 4.00906C127.141 6.22319 128.91 8.0181 131.093 8.0181Z",
]


def subpaths(d):
    """Découpe un `d` (M, C, L, Z absolus) en polygones, courbes aplaties."""
    import re
    toks = re.findall(r"[MCLZ]|-?[\d.]+(?:e-?\d+)?", d)
    polys, cur, i, cmd = [], [], 0, None
    while i < len(toks):
        t = toks[i]
        if t in "MCLZ":
            cmd = t
            i += 1
            if cmd == "Z":
                polys.append(cur)
                cur = []
            continue
        if cmd == "M" or cmd == "L":
            cur.append((float(toks[i]), float(toks[i + 1])))
            i += 2
        elif cmd == "C":
            p0 = cur[-1]
            p1, p2, p3 = [(float(toks[i + k]), float(toks[i + k + 1])) for k in (0, 2, 4)]
            for n in range(1, 17):
                u = n / 16
                cur.append(tuple((1 - u) ** 3 * p0[j] + 3 * (1 - u) ** 2 * u * p1[j]
                                 + 3 * (1 - u) * u ** 2 * p2[j] + u ** 3 * p3[j] for j in (0, 1)))
            i += 6
    if cur:
        polys.append(cur)
    return polys


def bubble_mark(size):
    """Le « a » en bulle du logo Swame, rempli pair-impair, dessiné à 4x puis réduit."""
    from PIL import ImageChops
    big = size * 4
    x0, y0, span = 95.6, -0.2, 41.4          # boîte du tracé, un peu de marge
    s = big / span
    acc = Image.new("L", (big, big), 0)
    for d in MARK_PATHS:
        for poly in subpaths(d):
            m = Image.new("L", (big, big), 0)
            ImageDraw.Draw(m).polygon([((x - x0) * s, (y - y0) * s) for x, y in poly], fill=255)
            acc = ImageChops.logical_xor(acc.convert("1"), m.convert("1")).convert("L")
    acc = acc.resize((size, size), Image.LANCZOS)
    out = Image.new("RGBA", (size, size), (255, 255, 255, 0))
    out.putalpha(acc)
    return out


# --- Les vidéos des micro-interactions ----------------------------------------
# Quatre captures de 1600 × 1200 à 60 i/s, en VP9 et sans son, fournies par
# Vincent. Chacune sort en DEUX fichiers :
#   - un .mp4 H.264, SEUL format servi. Il se lit partout, et à CRF 26 il pèse
#     deux fois moins que le .webm d'origine pour un texte d'interface aussi net
#     (vérifié sur une capture agrandie). `faststart` place l'index en tête : la
#     lecture démarre avant la fin du téléchargement ;
#   - une affiche .webp, l'image qu'on voit avant la lecture, sans JS, ou en
#     mouvement réduit. L'instant est choisi par vidéo : c'est celui qui dit le
#     mieux ce que l'interaction montre.
# Il faut ffmpeg dans le PATH ; sans lui, les vidéos sont sautées.

VIDEOS = {
    # nom de sortie : (source, instant de l'affiche en s)
    "deblocage":       ("videos/01-deblocage.webm",       0.6),
    "demande-privee":  ("videos/02-demande-privee.webm",  10.4),
    "liquid-glass":    ("videos/03-liquid-glass.webm",    0.6),
    "visibilite":      ("videos/04-visibilite.webm",      5.2),
    "virement":        ("videos/05-virement.webm",        3.2),
}
VIDEO_OUT = "refonte"
VIDEO_W = 1400              # ≈ 700 px affichés en densité 2


def build_videos():
    if not shutil.which("ffmpeg"):
        print("\n  ffmpeg introuvable : vidéos sautées.")
        return
    print()
    for name, (src, at) in VIDEOS.items():
        path = os.path.join(SRC, src)
        if not os.path.exists(path):
            print(f"  {name:28s} source absente ({src}), ignoré")
            continue
        base = os.path.join(OUT, VIDEO_OUT, f"motion-{name}")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", path, "-an",
                        "-vf", f"scale={VIDEO_W}:-2", "-c:v", "libx264",
                        "-preset", "slow", "-crf", "26", "-pix_fmt", "yuv420p",
                        "-movflags", "+faststart", base + ".mp4"], check=True)
        tmp = base + ".poster.png"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(at), "-i", path,
                        "-frames:v", "1", "-vf", f"scale={VIDEO_W}:-2", tmp], check=True)
        Image.open(tmp).convert("RGB").save(base + ".webp", "WEBP", quality=CRISP, method=6)
        os.remove(tmp)
        sizes = "  ".join(f"{ext} {os.path.getsize(base + '.' + ext) / 1024:5.0f} Ko"
                          for ext in ("mp4", "webp"))
        print(f"  motion-{name:21s} {sizes}")


def main():
    # Redirigée, la sortie est en cp1252 sous Windows, qui ne sait pas écrire « → ».
    sys.stdout.reconfigure(encoding="utf-8")
    print(f"{SRC} → {OUT}   (densité {DENSITY})")
    short = []
    for dst, (src, w, q, crop) in MANIFEST.items():
        r = build(dst, src, w, q, crop)
        if r and r[1]:
            short.append((dst, r[0][0], r[2]))

    total = sum(os.path.getsize(os.path.join(root, f))
                for root, _, fs in os.walk(OUT) if "src" not in root
                for f in fs if f.endswith(".webp"))
    print(f"\n{total / 1024:.0f} Ko servis au total.")
    if short:
        print("\nSources plus petites que la densité 2 (sortent à leur taille) :")
        for dst, have, want in short:
            print(f"  {dst:28s} {have} px pour {want} voulus")

    build_videos()
    home_sources()


if __name__ == "__main__":
    main()
