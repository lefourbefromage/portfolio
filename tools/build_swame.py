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
centre (ou vers le haut, `top`) AVANT la réduction. Il ne sert qu'aux deux vues
desktop de la couverture, rognées en 16:10 : une plaque ne montre que le haut de
l'écran. Partout ailleurs les écrans ne sont jamais rognés ici : quand la page
n'en montre que le haut, c'est le CSS qui le décide (`object-fit`), et la
visionneuse ouvre l'écran entier.
"""

import os
import shutil
import subprocess
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFilter

SRC = "assets/swame/src"
OUT = "assets/swame"
DENSITY = 2

# Interfaces : un artefact de compression se lit tout de suite sur du texte.
CRISP, SOFT = 90, 82

# nom de sortie → (source, largeur d'affichage max en px CSS, qualité, crop)
MANIFEST = {
    # La couverture : trois plaques, comme celles de Beepz — deux vues desktop
    # rognées par le haut en 16:10 (le profil côté fan, le Creator Studio côté
    # créateur) et le fil mobile entier, devant. Largeurs relevées sur la
    # colonne des plaques à 1512 px de fenêtre (≈ 600 px de cadre).
    "cover/desktop.webp": ("screens/profil-medias.png", 440, CRISP, (16 / 10, "top")),
    "cover/studio.webp":  ("screens/studio.png",        330, CRISP, (16 / 10, "top")),
    "cover/mobile.webp":  ("screens/m-flow.png",        180, CRISP, None),

    # La refonte : l'arborescence et un userflow (le design system est un collage,
    # voir build_ds_collage()).
    "refonte/arborescence.webp":  ("screens/arbo.png",     1288, CRISP, None),
    "refonte/userflow.webp":      ("screens/userflow.png",  560, CRISP, None),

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
    "createur/live-mobile.webp": ("screens/m-live-studio.png", 250, CRISP, None),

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
    # « visibilite » n'est plus servie seule : elle est la moitié droite de
    # l'avant / après (`build_vis_before_after`).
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



# --- Le collage du design system -------------------------------------------------
# Demandé par Vincent : plusieurs vues du design system posées comme des feuilles
# qui se chevauchent, et non sa seule couverture. Les vues sont des sections de
# la page « Design System » du Figma, exportées à l'échelle 2 dans src/ds/ :
# la couverture, les couleurs primitives, les icônes, l'échelle typographique et
# la fiche du bouton. Le cadre fait 2800 px, la sortie 1600 (800 px affichés,
# densité 2). Positions et largeurs en px du cadre ; l'ordre est l'ordre de
# peinture.
DS_PIECES = (
    # (vue,        largeur, x,    y)
    ("couverture", 1300,    110,  110),
    ("couleurs",   1340,    1350, 240),
    ("icones",     1250,    150,  1480),
    ("typo",       1000,    1690, 1180),
    ("bouton",     1150,    960,  2020),
)


def build_ds_collage():
    S, BG = 2800, (236, 236, 240)
    board = Image.new("RGBA", (S, S), BG + (255,))
    for name, w, x, y in DS_PIECES:
        im = Image.open(os.path.join(SRC, "ds", name + ".png")).convert("RGB")
        pad = 0 if name == "couverture" else 56    # la couverture a son fond
        iw = w - 2 * pad
        im = im.resize((iw, round(im.height * iw / im.width)), Image.LANCZOS)
        h = im.height + 2 * pad
        card = Image.new("RGBA", (w, h), (255, 255, 255, 255))
        card.paste(im, (pad, pad))
        m = Image.new("L", (w, h), 0)
        ImageDraw.Draw(m).rounded_rectangle((0, 0, w - 1, h - 1), 40, fill=255)
        card.putalpha(m)
        sh = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle((x, y + 30, x + w, y + h + 30), 40, fill=(20, 20, 40, 70))
        board.alpha_composite(sh.filter(ImageFilter.GaussianBlur(45)))
        board.alpha_composite(card, (x, y))
    out = os.path.join(OUT, "refonte", "design-system.webp")
    board.convert("RGB").resize((1600, 1600), Image.LANCZOS).save(out, "WEBP", quality=CRISP, method=6)
    print(f"  refonte/design-system.webp  1600 × 1600  {os.path.getsize(out) / 1024:6.1f} Ko")


# --- Avant / après : choisir qui voit un post --------------------------------
# Demandé par Vincent pour le bloc « Simplifier le quotidien ». Une VIDÉO :
# à droite le vrai Swame, la vidéo source `04-visibilite.webm` rognée sur son
# téléphone (le panneau s'ouvre, on choisit, il se ferme) ; à gauche un FAUX
# « avant », fixe, qui n'a jamais existé : une V1 correcte mais moins bonne
# (demandé par Vincent : « pas trop mal », la V2 bien meilleure). Vincent en a donné la liste, et elle est à tenir — le texte du post,
# le fichier en puce, trois boutons de type trop petits, le menu de
# tarification, le prix ET sa conversion en points (1 point = 0,005 €),
# l'alerte, puis Annuler en rouge, Programmer et Publier. Une première version
# en faisait trop (onglets, TVA, six cases) : ne la fais pas revenir.
VIS_T = 5.2                           # l'affiche : le panneau, « Payant · 12 € »
VIS_PHONE = (537, 49, 1063, 1151)     # le téléphone dans la vidéo source
VIS_SCREEN = (13, 13, 513, 1087)      # son écran, dans ce cadre
VIS_PRICE, VIS_POINT = 12.00, 0.005   # 12 € = 2 400 points


def _chevron(d, x, y, col, s=6):
    d.line((x, y, x + s, y + s, x + 2 * s, y), fill=col, width=2)


def _coin(d, x, y, r):
    """L'icône des points : une pièce dorée frappée d'un P."""
    d.ellipse((x, y, x + 2 * r, y + 2 * r), fill=(240, 186, 40), outline=(196, 140, 20), width=2)
    d.ellipse((x + 4, y + 4, x + 2 * r - 4, y + 2 * r - 4), outline=(255, 222, 120), width=1)
    f = _font(True, round(r * 1.2))
    tw = d.textlength("P", font=f)
    d.text((x + r - tw / 2, y + r * .28), "P", font=f, fill=(150, 100, 10))


def _vis_before(phone):
    """Le même téléphone, l'écran remplacé par le formulaire mal conçu."""
    X0, Y0s, X1, Y1 = VIS_SCREEN
    Y0 = 80                                        # sous la barre d'état
    # La barre d'état est sous le voile du panneau dans la vidéo : on le lève
    # (le voile assombrit de moitié, le noir reste noir).
    ph = phone.copy()
    bar = ph.crop((X0, Y0s, X1, Y0)).point(lambda v: min(255, v * 2))
    bm = Image.new("L", bar.size, 0)
    ImageDraw.Draw(bm).rounded_rectangle((0, 0, bar.width - 1, bar.height + 80), 70, fill=255)
    ph.paste(bar, (X0, Y0s), bm)
    d = ImageDraw.Draw(ph)
    d.rounded_rectangle((X0, Y0, X1, Y1), 70, fill=(255, 255, 255))
    d.rectangle((X0, Y0, X1, Y0 + 80), fill=(255, 255, 255))
    # Une V1 CORRECTE, pas une caricature (demandé par Vincent) : un dessin
    # propre, mais tout à plat sur un seul écran — sept réglages au lieu d'une
    # question, des choix trop petits, deux devises, une alerte qui inquiète,
    # Annuler en rouge et deux actions finales.
    f = lambda b, z: _font(b, z)
    ink, mute, fill, line = (28, 28, 32), (128, 128, 136), (244, 244, 247), (226, 226, 232)
    red, acc = (220, 53, 69), (99, 91, 255)
    x, w = X0 + 24, X1 - X0 - 48
    y = Y0 + 20

    d.text((x, y + 2), "Annuler", font=f(False, 16), fill=red)
    t = "Nouveau post"
    d.text((x + (w - d.textlength(t, font=f(True, 18))) / 2, y), t, font=f(True, 18), fill=ink)
    y += 44
    d.line((X0, y, X1, y), fill=line, width=1)
    y += 24

    def label(t):
        nonlocal y
        d.text((x, y), t, font=f(True, 13), fill=mute)
        y += 22

    label("TEXTE")
    d.rounded_rectangle((x, y, x + w, y + 118), 12, fill=fill)
    d.text((x + 14, y + 12), "Nouvelle série au coucher du soleil.", font=f(False, 15), fill=ink)
    d.text((x + 14, y + 33), "Dispo maintenant !", font=f(False, 15), fill=ink)
    d.text((x + w - 72, y + 96), "45 / 2200", font=f(False, 11), fill=mute)
    y += 140

    label("MÉDIAS")
    chip = "IMG_4821_final_v2.HEIC"
    cw = d.textlength(chip, font=f(False, 13)) + 48
    d.rounded_rectangle((x, y, x + cw, y + 30), 15, fill=(236, 235, 255))
    d.text((x + 14, y + 7), chip, font=f(False, 13), fill=acc)
    d.line((x + cw - 24, y + 10, x + cw - 14, y + 20), fill=acc, width=2)
    d.line((x + cw - 24, y + 20, x + cw - 14, y + 10), fill=acc, width=2)
    d.text((x + cw + 14, y + 7), "+ Ajouter", font=f(True, 13), fill=acc)
    y += 54

    label("VISIBILITÉ")
    sw = 228                                       # un contrôle segmenté, trop petit
    d.rounded_rectangle((x, y, x + sw, y + 26), 8, fill=fill)
    seg = sw // 3
    for i, t in enumerate(("Public", "Abonnés", "Payant")):
        sx = x + i * seg
        if i == 2:
            d.rounded_rectangle((sx + 2, y + 2, sx + seg - 2, y + 24), 6, fill=acc)
        tw = d.textlength(t, font=f(i == 2, 11))
        d.text((sx + (seg - tw) / 2, y + 6), t, font=f(i == 2, 11), fill="white" if i == 2 else mute)
    y += 50

    label("TARIFICATION")
    d.rounded_rectangle((x, y, x + w, y + 40), 10, fill=fill)
    d.text((x + 14, y + 11), "Prix fixe unitaire", font=f(False, 14), fill=ink)
    _chevron(d, x + w - 30, y + 16, mute)
    y += 62

    hw = (w - 12) // 2
    d.text((x, y), "PRIX", font=f(True, 13), fill=mute)
    d.text((x + hw + 12, y), "EN POINTS", font=f(True, 13), fill=mute)
    y += 22
    for cx in (x, x + hw + 12):
        d.rounded_rectangle((cx, y, cx + hw, y + 40), 10, fill=fill)
    d.text((x + 14, y + 11), f"{VIS_PRICE:.2f}".replace(".", ","), font=f(False, 14), fill=ink)
    d.text((x + hw - 24, y + 11), "€", font=f(False, 14), fill=mute)
    _coin(d, x + hw + 24, y + 10, 10)
    pts = f"{round(VIS_PRICE / VIS_POINT):,}".replace(",", " ")
    d.text((x + hw + 52, y + 11), pts, font=f(False, 14), fill=ink)
    y += 46
    d.text((x + hw + 12, y), "1 point = 0,005 €", font=f(False, 11), fill=mute)
    y += 34

    d.rounded_rectangle((x, y, x + w, y + 62), 12, fill=(255, 241, 242))
    d.ellipse((x + 12, y + 12, x + 32, y + 32), fill=red)
    d.text((x + 19, y + 13), "!", font=f(True, 13), fill="white")
    d.text((x + 44, y + 11), "Une commission de 20 % et des frais de", font=f(False, 13), fill=(170, 40, 52))
    d.text((x + 44, y + 32), "traitement s’appliquent à chaque vente.", font=f(False, 13), fill=(170, 40, 52))

    by = Y1 - 118
    hw2 = (w - 12) // 2
    d.rounded_rectangle((x, by, x + hw2, by + 46), 12, outline=acc, width=2)
    d.rounded_rectangle((x + hw2 + 12, by, x + w, by + 46), 12, fill=acc)
    for bx, t, col in ((x, "Programmer", acc), (x + hw2 + 12, "Publier", (255, 255, 255))):
        tw = d.textlength(t, font=f(True, 15))
        d.text((bx + (hw2 - tw) / 2, by + 12), t, font=f(True, 15), fill=col)
    d.rounded_rectangle((180, Y1 - 22, 346, Y1 - 16), 3, fill=(20, 20, 22))   # barre d'accueil
    return ph


def build_vis_before_after():
    import tempfile
    if not shutil.which("ffmpeg"):
        print("\n  ffmpeg introuvable : avant / après sauté.")
        return
    src = os.path.join(SRC, "videos", "04-visibilite.webm")
    W, H, k, top = 1600, 1200, .9, 112
    pw, ph_ = round((VIS_PHONE[2] - VIS_PHONE[0]) * k), round((VIS_PHONE[3] - VIS_PHONE[1]) * k)
    lx, rx = W // 2 - 380 - pw // 2, W // 2 + 380 - pw // 2
    with tempfile.TemporaryDirectory() as tmp:
        frame = os.path.join(tmp, "frame.png")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(VIS_T), "-i", src,
                        "-frames:v", "1", frame], check=True)
        phone = Image.open(frame).convert("RGB").crop(VIS_PHONE)
        # Détouré sur sa silhouette : l'ombre de la vidéo est rognée par le bord
        # de l'image, on en refait une entière.
        mask = Image.new("L", phone.size, 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, phone.width - 1, phone.height - 1), 84, fill=255)
        m = mask.resize((pw, ph_), Image.LANCZOS)
        m.save(os.path.join(tmp, "mask.png"))

        def board(right):
            b = Image.new("RGB", (W, H), (255, 255, 255))
            d = ImageDraw.Draw(b)
            for left, img, label, col in ((lx, _vis_before(phone), "Avant", (150, 150, 158)),
                                          (rx, right, "Après", ORANGE_UI)):
                sh = Image.new("L", (W, H), 0)
                sh.paste(m, (left, top + 24))
                sh = sh.filter(ImageFilter.GaussianBlur(36)).point(lambda v: v * 50 // 255)
                b.paste((40, 40, 50), (0, 0), sh)
                if img is not None:
                    b.paste(img.resize((pw, ph_), Image.LANCZOS), (left, top), m)
                fnt = _font(True, 30)
                cx = left + pw // 2
                tw = d.textlength(label, font=fnt)
                d.rounded_rectangle((cx - tw / 2 - 24, 30, cx + tw / 2 + 24, 80), 25, fill=col)
                d.text((cx - tw / 2, 36), label, font=fnt, fill="white")
            return b

        base = os.path.join(OUT, "refonte", "visibilite-avant-apres")
        board(phone).save(base + ".webp", "WEBP", quality=CRISP, method=6)   # l'affiche
        board(None).save(os.path.join(tmp, "bg.png"))
        x0, y0, x1, y1 = VIS_PHONE
        dur = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                              "-of", "csv=p=0", src], capture_output=True, text=True, check=True).stdout.strip()
        graph = (f"[1:v]crop={x1 - x0}:{y1 - y0}:{x0}:{y0},scale={pw}:{ph_},format=rgba[p];"
                 f"[2:v]format=gray[m];[p][m]alphamerge[pm];"
                 f"[0:v][pm]overlay={rx}:{top}:shortest=1,format=yuv420p")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-loop", "1", "-i", os.path.join(tmp, "bg.png"),
                        "-i", src, "-loop", "1", "-i", os.path.join(tmp, "mask.png"),
                        "-filter_complex", graph, "-t", dur,   # sans quoi les images fixes bouclent sans fin
                        "-an", "-c:v", "libx264", "-preset", "slow",
                        "-crf", "24", "-movflags", "+faststart", base + ".mp4"], check=True)
    sizes = "  ".join(f"{e} {os.path.getsize(base + '.' + e) / 1024:5.0f} Ko" for e in ("mp4", "webp"))
    print(f"  refonte/visibilite-avant-apres  {W} × {H}  {sizes}")

# --- Les illustrations des quatre principes -------------------------------------
# Quatre carrés, un par principe du design system (section 02) : un téléphone
# recadré sur un fond pastel, à la manière des vignettes de Dribbble que Vincent
# a données en exemple. Composées ICI à partir des écrans du Figma, jamais à la
# main : changer un cadrage, c'est changer un nombre et relancer.
#
#   1. le média d'abord — une story plein écran, RECOMPOSÉE : le Figma n'a qu'un
#      écran de story, et c'est la photo de Léa, déjà dans l'illustration 4.
#      L'interface (heure, barres, auteur, champ) est redessinée sur une autre
#      photo de la campagne. Police système (Segoe UI sous Windows, DejaVu
#      ailleurs) : Inter n'existe qu'en woff2 ici, que PIL ne lit pas ;
#   2. hiérarchie — la fenêtre du pourboire, centrée et posée ;
#   3. feedback — une VIDÉO, voir build_like_video() plus bas ;
#   4. accessibilité — la barre d'onglets en haut, annotée comme une maquette
#      (cibles tactiles en pointillé), et la fiche de trois contrôles WCAG /
#      RGAA en dessous, sur le fond.
#
# La cible : la carte fait ~340 px à 1512 de fenêtre, donc 680 en densité 2.

TILE = 1200
TILE_OUT = 680
ORANGE_UI = (255, 90, 31)


def _font(bold, size):
    from PIL import ImageFont
    for path in (("C:/Windows/Fonts/segoeuib.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf"),
                 ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold
                  else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
                 ("/System/Library/Fonts/Supplemental/Arial Bold.ttf" if bold
                  else "/System/Library/Fonts/Supplemental/Arial.ttf")):
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default(size)


def _phone(screen, w):
    """Un téléphone : l'écran arrondi dans une coque sombre, liseré de tranche."""
    sc = screen.convert("RGBA").resize((w, round(screen.height * w / screen.width)), Image.LANCZOS)
    b = round(w * 0.035)
    W, H = sc.width + 2 * b, sc.height + 2 * b
    ro, ri = round(w * 0.15), round(w * 0.12)
    body = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(body)
    dr.rounded_rectangle((0, 0, W - 1, H - 1), ro, fill=(18, 18, 22, 255))
    dr.rounded_rectangle((1, 1, W - 2, H - 2), ro, outline=(70, 70, 78, 255), width=max(2, b // 6))
    m = Image.new("L", sc.size, 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, sc.width - 1, sc.height - 1), ri, fill=255)
    body.paste(sc, (b, b), m)
    return body


def _tile(bg, screen, w, x, y):
    S = TILE
    t = Image.new("RGBA", (S, S), bg + (255,))
    ph = _phone(screen, w)
    pad = 400
    sh = Image.new("RGBA", (S + 2 * pad, S + 2 * pad), (0, 0, 0, 0))
    blk = Image.new("RGBA", ph.size, (20, 20, 40, 255))
    blk.putalpha(ph.split()[3].point(lambda v: v * 0.22))
    sh.alpha_composite(blk, (x + pad, y + pad + 30))
    t.alpha_composite(sh.filter(ImageFilter.GaussianBlur(40)).crop((pad, pad, pad + S, pad + S)))
    cx, cy = max(0, -x), max(0, -y)
    t.alpha_composite(ph.crop((cx, cy, ph.width, ph.height)), (max(0, x), max(0, y)))
    return t.convert("RGB")


def _docked(bg, screen, pad):
    """Le téléphone centré, posé à `pad` du bas et des côtés ; le haut déborde."""
    S = TILE
    w = round((S - 2 * pad) / 1.07)
    b = round(w * 0.035)
    ph_h = round(screen.height * w / screen.width) + 2 * b
    return _tile(bg, screen, w, (S - (w + 2 * b)) // 2, S - pad - ph_h)


def _story_screen(photo, avatar, name, parts=(1, .45, 0), zoom=1.0, cx=.5):
    """Un écran de story au format des écrans mobiles du Figma (780 × 1688).
    `parts` remplit les barres de progression ; `zoom` resserre la photo sur
    son centre (le lent travelling de la vidéo des stories) ; `cx` dit où
    couper en largeur, de 0 (à gauche) à 1 (à droite)."""
    W, H = 780, 1688
    pw, ph = photo.size
    cw, chh = round(ph * W / H), ph
    if cw > pw:                                  # photo plus étroite que l'écran
        cw, chh = pw, round(pw * H / W)
    cw, chh = round(cw / zoom), round(chh / zoom)
    x = round(min(pw - cw, max(0, pw * cx - cw / 2)))
    y = (ph - chh) // 2
    im = photo.crop((x, y, x + cw, y + chh)).resize((W, H), Image.LANCZOS).convert("RGBA")
    g = Image.new("L", (1, H))
    for yy in range(H):
        v = max(0, 1 - yy / 360) * 150 + max(0, (yy - (H - 380)) / 380) * 130
        g.putpixel((0, yy), round(min(255, v)))
    shade = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    shade.putalpha(g.resize((W, H)))
    im.alpha_composite(shade)
    d = ImageDraw.Draw(im)
    d.text((64, 34), "9:41", font=_font(True, 32), fill="white")
    x0, gap, n = 36, 10, 3
    bw = (W - 2 * x0 - gap * (n - 1)) / n
    for i, part in enumerate(parts):
        a = x0 + i * (bw + gap)
        d.rounded_rectangle((a, 110, a + bw, 116), 3, fill=(255, 255, 255, 110))
        if part:
            d.rounded_rectangle((a, 110, a + bw * part, 116), 3, fill="white")
    av = avatar.resize((64, 64), Image.LANCZOS)
    m = Image.new("L", (64, 64), 0)
    ImageDraw.Draw(m).ellipse((0, 0, 63, 63), fill=255)
    d.ellipse((34, 140, 102, 208), fill="white")
    im.paste(av, (36, 142), m)
    d.text((120, 154), name, font=_font(True, 30), fill="white")
    nw = d.textlength(name, font=_font(True, 30))
    d.text((120 + nw + 14, 157), "1 h", font=_font(False, 26), fill=(255, 255, 255, 170))
    d.text((W - 150, 146), "···", font=_font(True, 34), fill="white")
    d.line((W - 70, 158, W - 44, 184), fill="white", width=4)
    d.line((W - 70, 184, W - 44, 158), fill="white", width=4)
    yy = H - 150
    d.rounded_rectangle((36, yy, W - 190, yy + 84), 42, outline=(255, 255, 255, 150), width=3)
    d.text((76, yy + 22), f"Répondre à {name.split()[0]}…", font=_font(False, 28),
           fill=(255, 255, 255, 200))
    d.ellipse((W - 96, yy + 6, W - 24, yy + 78), fill=ORANGE_UI)
    d.rounded_rectangle((W / 2 - 120, H - 26, W / 2 + 120, H - 16), 5, fill="white")
    return im


# Les cibles de la barre d'onglets, en px de l'ÉCRAN source (m-flow, 780 de
# large) : Flow, Notifs, Messages, et le « + ». Elles suivent le téléphone tout
# seules, quel que soit son cadrage.
A11Y_TARGETS = [(43, 1533, 240, 1646), (263, 1533, 410, 1646),
                (440, 1533, 611, 1646), (626, 1530, 742, 1650)]


def _a11y_tile(screen):
    """Accessibilité : le BAS du téléphone en haut du carré (la barre d'onglets,
    ses cibles en pointillé), et la fiche de trois contrôles EN DESSOUS, sur le
    fond — elle ne masque plus rien de l'écran."""
    S, pad, bottom = TILE, 90, 560
    w = round((S - 2 * pad) / 1.07)
    b = round(w * 0.035)
    k = w / screen.width
    ph_h = round(screen.height * k) + 2 * b
    px, py = (S - (w + 2 * b)) // 2, bottom - ph_h
    t = _tile((221, 236, 222), screen, w, px, py).convert("RGBA")
    ox, oy = px + b, py + b                      # l'origine de l'écran dans le carré

    over = Image.new("RGBA", t.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(over)
    blue = (37, 99, 235, 255)
    for sx0, sy0, sx1, sy1 in A11Y_TARGETS:
        x0, y0 = round(ox + sx0 * k), round(oy + sy0 * k)
        x1, y1 = round(ox + sx1 * k), round(oy + sy1 * k)
        r = 26
        d.rounded_rectangle((x0, y0, x1, y1), r, outline=blue, width=4)
        for x in range(x0 + r, x1 - r, 28):       # les tirets
            d.line((x + 14, y0, x + 26, y0), fill=(0, 0, 0, 0), width=6)
            d.line((x + 14, y1, x + 26, y1), fill=(0, 0, 0, 0), width=6)
        for y in range(y0 + r, y1 - r, 28):
            d.line((x0, y + 14, x0, y + 26), fill=(0, 0, 0, 0), width=6)
            d.line((x1, y + 14, x1, y + 26), fill=(0, 0, 0, 0), width=6)
    # l'étiquette de taille, accrochée à la deuxième cible
    x0, y0 = round(ox + A11Y_TARGETS[1][0] * k), round(oy + A11Y_TARGETS[1][1] * k)
    tag, f = "≥ 44 px", _font(True, 30)
    tw = d.textlength(tag, font=f)
    d.rounded_rectangle((x0, y0 - 58, x0 + tw + 32, y0 - 10), 24, fill=blue)
    d.text((x0 + 16, y0 - 53), tag, font=f, fill="white")
    t.alpha_composite(over)

    # la fiche, centrée dans l'espace sous le téléphone
    lines = ["Contraste AA, 4,5:1 minimum", "Cibles tactiles de 44 px et plus",
             "Un libellé sous chaque icône"]
    cw, step = 820, 84
    ch = 96 + step * len(lines)
    cx = (S - cw) // 2
    cy = bottom + (S - bottom - ch) // 2 + 10
    sh = Image.new("RGBA", t.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((cx, cy + 16, cx + cw, cy + ch + 16), 36, fill=(20, 20, 40, 60))
    t.alpha_composite(sh.filter(ImageFilter.GaussianBlur(24)))
    dc = ImageDraw.Draw(t)
    dc.rounded_rectangle((cx, cy, cx + cw, cy + ch), 36, fill=(255, 255, 255, 255))
    dc.text((cx + 48, cy + 36), "WCAG 2.2 · RGAA 4", font=_font(True, 30), fill=blue)
    for i, txt in enumerate(lines):
        y = cy + 100 + step * i
        dc.ellipse((cx + 48, y, cx + 98, y + 50), fill=(34, 160, 90))
        dc.line((cx + 61, y + 26, cx + 70, y + 35), fill="white", width=6)
        dc.line((cx + 70, y + 35, cx + 86, y + 16), fill="white", width=6)
        dc.text((cx + 122, y + 2), txt, font=_font(False, 36), fill=(23, 23, 23))
    return t.convert("RGB")


def build_principles():
    scr = lambda n: Image.open(os.path.join(SRC, "screens", n))
    raw = lambda n: Image.open(os.path.join(SRC, "raw", n)).convert("RGB")
    S = TILE
    tiles = {
        "principe-hierarchie": lambda: _docked((236, 225, 246), scr("m-pourboire.png"), 90),
        "principe-a11y":       lambda: _a11y_tile(scr("m-flow.png")),
    }
    for name, make in tiles.items():
        im = make()
        if os.environ.get("PREVIEW"):
            im.save(os.path.join(os.environ["PREVIEW"], name + ".png"))
        out = os.path.join(OUT, "refonte", name + ".webp")
        im.resize((TILE_OUT, TILE_OUT), Image.LANCZOS).save(out, "WEBP", quality=CRISP, method=6)
        print(f"  refonte/{name + '.webp':19s} {TILE_OUT} × {TILE_OUT}  "
              f"{os.path.getsize(out) / 1024:6.1f} Ko")


# --- Les médias : les stories qui défilent ---------------------------------------
# L'illustration de « Médias » est une VIDÉO, demandée par Vincent : trois
# stories de la même créatrice qui s'enchaînent, la barre de progression qui
# avance, la photo qui se resserre lentement. Même écran que l'image fixe
# d'avant (`_story_screen`), même cadrage, même encodage que le like.
# (photo, où la couper en largeur) : la plage, son portrait, Paris cadré sur la
# tour Eiffel (la photo est un panoramique 3:1)
STORY_PHOTOS = (("p6.png", .5), ("h92efa8.jpg", .5), ("p9.png", .75))
STORY_FRAMES = 48                                     # 1,6 s par story


def build_media_video():
    if not shutil.which("ffmpeg"):
        print("\n  ffmpeg introuvable : vidéo des stories sautée.")
        return
    import tempfile
    raw = lambda n: Image.open(os.path.join(SRC, "raw", n)).convert("RGB")
    photos = [(raw(n), cx) for n, cx in STORY_PHOTOS]
    avatar = raw("h92efa8.jpg").crop((200, 60, 860, 720))
    S, n = TILE, len(STORY_PHOTOS)
    base = os.path.join(OUT, "refonte", "principe-media")
    with tempfile.TemporaryDirectory() as tmp:
        for f in range(n * STORY_FRAMES):
            i, u = divmod(f, STORY_FRAMES)
            u /= STORY_FRAMES
            parts = [1] * i + [u] + [0] * (n - i - 1)
            scr = _story_screen(photos[i][0], avatar, "Sofia Reyes", parts, 1 + .06 * u, photos[i][1])
            fr = _tile((247, 226, 211), scr, 900, (S - 963) // 2, 70)
            fr = fr.resize((TILE_OUT, TILE_OUT), Image.LANCZOS)
            fr.save(os.path.join(tmp, f"{f:03d}.png"))
            if f == STORY_FRAMES // 2:
                fr.save(base + ".webp", "WEBP", quality=CRISP, method=6)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(LIKE_FPS),
                        "-i", os.path.join(tmp, "%03d.png"), "-c:v", "libx264",
                        "-preset", "slow", "-crf", "25", "-pix_fmt", "yuv420p",
                        "-movflags", "+faststart", base + ".mp4"], check=True)
    print(f"  refonte/principe-media     mp4 {os.path.getsize(base + '.mp4') / 1024:5.0f} Ko  "
          f"webp {os.path.getsize(base + '.webp') / 1024:5.0f} Ko")


# --- Le feedback : l'animation du like -------------------------------------------
# L'illustration de « Feedback » est une VIDÉO, demandée par Vincent : le like
# d'une publication. La publication est CELLE DU FIGMA (écran « recherche ») et
# pas un dessin refait : l'en-tête, la légende, la ligne d'actions et son cœur
# sont découpés dans l'export. Seule la photo change — une autre de la même
# série, pour ne pas montrer deux fois celle de l'écran d'Accessibilité — et
# elle est raccourcie pour que la carte tienne dans le carré.
#
# Le cœur rempli est tiré du cœur vide du Figma (son contour, rempli), donc il
# garde le dessin de l'icône. 3 s en boucle ; l'affiche est l'état « aimé ».

LIKE_FPS, LIKE_FRAMES = 30, 90
POST_X = (682, 1960)            # la colonne du post, dans recherche.png
POST_HEAD = (836, 1090)         # l'en-tête et la légende
POST_PHOTO = (730, 1912)        # la photo, en largeur
POST_ACTIONS = (2569, 2697)     # la ligne d'actions
POST_HEART = (728, 2608, 781, 2655)   # le cœur vide
POST_PHOTO_H = 860              # la hauteur de la photo, raccourcie
POST_PHOTO_Y = 0.12             # où la couper : 0 garde le haut, 1 le bas
POST_RADIUS = 40


def _ease_back(t):
    c = 1.9
    t -= 1
    return 1 + (c + 1) * t ** 3 + c * t ** 2


def _clamp01(v):
    return max(0.0, min(1.0, v))


def _post_parts():
    """Découpe la publication du Figma : la carte au repos, la boîte de la
    photo et du cœur dans la carte, et le cœur rempli en orange."""
    src = Image.open(os.path.join(SRC, "screens", "recherche.png")).convert("RGB")
    x0, x1 = POST_X
    head = src.crop((x0, POST_HEAD[0], x1, POST_HEAD[1]))
    acts = src.crop((x0, POST_ACTIONS[0], x1, POST_ACTIONS[1]))
    W = x1 - x0
    H = head.height + POST_PHOTO_H + acts.height
    card = Image.new("RGB", (W, H), "white")
    card.paste(head, (0, 0))
    # la photo, une autre de la série, avec la pastille 1/4 et les points du Figma
    pw = POST_PHOTO[1] - POST_PHOTO[0]
    px, py = POST_PHOTO[0] - x0, head.height
    photo = Image.open(os.path.join(SRC, "raw", "p3.png")).convert("RGB")
    nh = round(photo.width * POST_PHOTO_H / pw)          # cadrée sur le visage
    y = round((photo.height - nh) * POST_PHOTO_Y)
    photo = photo.crop((0, y, photo.width, y + nh)).resize((pw, POST_PHOTO_H), Image.LANCZOS)
    m = Image.new("L", photo.size, 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, pw - 1, POST_PHOTO_H - 1), POST_RADIUS, fill=255)
    over = Image.new("RGBA", photo.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(over)
    bw, bh = 114, 52                                   # la pastille 1/4
    od.rounded_rectangle((pw - 28 - bw, 28, pw - 28, 28 + bh), bh // 2, fill=(40, 40, 40, 150))
    badge = src.crop((1770, 1118, 1884, 1170)).convert("L")
    badge = badge.point(lambda v: max(0, min(255, (v - 205) * 6)))
    od.bitmap((pw - 28 - bw, 28), badge, fill=(255, 255, 255, 255))
    cx = pw // 2                                       # les quatre points
    for i in range(4):
        x = cx - 36 + 24 * i
        od.ellipse((x - 6, POST_PHOTO_H - 44, x + 6, POST_PHOTO_H - 32),
                   fill=(255, 255, 255, 255 if i == 0 else 140))
    photo = Image.alpha_composite(photo.convert("RGBA"), over).convert("RGB")
    card.paste(photo, (px, py), m)
    ay = head.height + POST_PHOTO_H
    card.paste(acts, (0, ay))
    # le cœur : son contour, et son intérieur rempli à la main
    hx0, hy0, hx1, hy1 = POST_HEART
    box = (hx0 - x0, hy0 - POST_ACTIONS[0] + ay, hx1 - x0, hy1 - POST_ACTIONS[0] + ay)
    ink = card.crop(box).convert("L").point(lambda v: 255 - v)
    solid = ink.point(lambda v: 255 if v > 90 else 0)
    ImageDraw.floodfill(solid, (solid.width // 2, solid.height // 2), 255)
    alpha = ImageChops.lighter(ink, solid)
    # rogné à son dessin : la boîte du Figma a plus de marge d'un côté, et
    # c'est ce qui décentrait le cœur
    bb = alpha.getbbox()
    alpha = alpha.crop(bb)
    # le grand cœur est le TRACÉ du picto, pas son agrandissement : 44 px ne
    # tiennent pas 300 px sans marches
    heart = _heart_mask(800)
    centre = (box[0] + (bb[0] + bb[2]) / 2, box[1] + (bb[1] + bb[3]) / 2)
    return card, (px, py, pw, POST_PHOTO_H), box, (heart, bb[2] - bb[0]), centre


def _heart_mask(w):
    """Le cœur de Lucide — l'icône de la ligne d'actions du Figma, avec la bulle
    et le signet de la même famille —, plein et à son trait de 2, en masque de
    `w` px de large. Son tracé est en unités de 24 ; il occupe 22 × 20 avec le
    trait. Rendu ×4 puis réduit, pour des bords nets."""
    import math

    def cubic(p0, p1, p2, p3, n=24):
        return [tuple((1 - t) ** 3 * a + 3 * (1 - t) ** 2 * t * b + 3 * (1 - t) * t * t * c + t ** 3 * d
                      for a, b, c, d in zip(p0, p1, p2, p3)) for t in (i / n for i in range(1, n + 1))]

    def arc(cx, cy, r, a0, a1, n=24):
        return [(cx + r * math.cos(a0 + (a1 - a0) * i / n), cy + r * math.sin(a0 + (a1 - a0) * i / n))
                for i in range(1, n + 1)]

    pts = [(19, 14)]
    pts += cubic((19, 14), (20.49, 12.54), (22, 10.79), (22, 8.5))
    pts += arc(16.5, 8.5, 5.5, 0, -math.pi / 2)
    pts += cubic((16.5, 3), (14.74, 3), (13.5, 3.5), (12, 5))
    pts += cubic((12, 5), (10.5, 3.5), (9.26, 3), (7.5, 3))
    pts += arc(7.5, 8.5, 5.5, -math.pi / 2, -math.pi)
    pts += cubic((2, 8.5), (2, 10.8), (3.5, 12.55), (5, 14))
    pts += [(12, 21)]
    k = w * 4 / 22
    poly = [((x - 1) * k, (y - 2) * k) for x, y in pts]
    m = Image.new("L", (round(22 * k), round(20 * k)), 0)
    d = ImageDraw.Draw(m)
    d.polygon(poly, fill=255)
    d.line(poly + [poly[0]], fill=255, width=round(2 * k), joint="curve")
    for x, y in poly:                      # les jonctions arrondies du trait
        r = k
        d.ellipse((x - r, y - r, x + r, y + r), fill=255)
    return m.resize((w, round(w * 20 / 22)), Image.LANCZOS)


def _glyph(alpha, w, colour, opacity=1.0):
    """Le cœur du pictogramme, plein, à `w` px de large."""
    h = round(alpha.height * w / alpha.width)
    a = alpha.resize((max(1, round(w)), max(1, h)), Image.LANCZOS)
    if opacity < 1:
        a = a.point(lambda v: round(v * opacity))
    g = Image.new("RGBA", a.size, colour + (255,))
    g.putalpha(a)
    return g


def _post_frame(parts, f):
    import math
    card, (px, py, pw, ph), box, (heart, hw), (hx, hy) = parts
    im = card.convert("RGBA")
    W, H = im.size
    cxp, cyp = px + pw / 2, py + ph * .62      # centré en largeur, sous le visage
    for t0 in (14, 19):                               # le double tap
        u = (f - t0) / 8
        if 0 <= u <= 1:
            r = 36 + 80 * u
            ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            ImageDraw.Draw(ov).ellipse((cxp - r, cyp - r, cxp + r, cyp + r),
                                       fill=(255, 255, 255, round(120 * (1 - u))))
            im.alpha_composite(ov)
    if 20 <= f <= 52:                                 # le grand cœur : celui du picto
        grow = _ease_back(_clamp01((f - 20) / 10))
        fade = 1 - _clamp01((f - 40) / 12)
        w = 300 * max(0.02, grow)
        lift = 46 * _clamp01((f - 40) / 12)
        g = _glyph(heart, w, (255, 255, 255), fade)
        x, y = round(cxp - g.width / 2), round(cyp - lift - g.height / 2)
        sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        sh.alpha_composite(_glyph(heart, w, (0, 0, 0), 0.25 * fade), (x, y + 10))
        im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(16)))
        im.alpha_composite(g, (x, y))
    liked_at = 24
    reset = _clamp01((f - 78) / 10)
    if f >= liked_at and reset < 1:                   # le cœur de la ligne d'actions
        pop = 1 + 0.45 * math.sin(math.pi * _clamp01((f - liked_at) / 12)) if f <= liked_at + 12 else 1
        x0, y0, x1, y1 = box
        ImageDraw.Draw(im).rectangle((x0, y0, x1, y1), fill="white")
        if reset > 0:                                 # retour au cœur vide, en fondu
            im.paste(card.crop(box), (x0, y0))
        g = _glyph(heart, hw * pop, ORANGE_UI, 1 - reset)
        im.alpha_composite(g, (round(hx - g.width / 2), round(hy - g.height / 2)))
        if f <= liked_at + 14:                        # la gerbe
            u = (f - liked_at) / 14
            d = ImageDraw.Draw(im)
            for i in range(8):
                ang = math.tau * i / 8 + 0.3
                r, rr = 34 + 50 * u, 8 * (1 - u) + 1
                col = ORANGE_UI if i % 2 else (255, 180, 120)
                d.ellipse((hx + r * math.cos(ang) - rr, hy + r * math.sin(ang) - rr,
                           hx + r * math.cos(ang) + rr, hy + r * math.sin(ang) + rr), fill=col)
    return im


def build_like_video():
    if not shutil.which("ffmpeg"):
        print("\n  ffmpeg introuvable : animation du like sautée.")
        return
    import tempfile
    parts = _post_parts()
    card = parts[0]
    S = TILE
    k = (S - 2 * 90) / max(card.size)
    cw, ch = round(card.width * k), round(card.height * k)
    cx, cy = (S - cw) // 2, (S - ch) // 2
    bg = Image.new("RGBA", (S, S), (255, 231, 220, 255))
    sh = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((cx, cy + 24, cx + cw, cy + ch + 24), 36, fill=(20, 20, 40, 55))
    bg.alpha_composite(sh.filter(ImageFilter.GaussianBlur(36)))
    mask = Image.new("L", (cw, ch), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, cw - 1, ch - 1), 36, fill=255)
    base = os.path.join(OUT, "refonte", "principe-feedback")
    with tempfile.TemporaryDirectory() as tmp:
        for f in range(LIKE_FRAMES):
            fr = bg.copy()
            fr.paste(_post_frame(parts, f).resize((cw, ch), Image.LANCZOS), (cx, cy), mask)
            fr = fr.convert("RGB").resize((TILE_OUT, TILE_OUT), Image.LANCZOS)
            fr.save(os.path.join(tmp, f"{f:03d}.png"))
            if f == 64:
                fr.save(base + ".webp", "WEBP", quality=CRISP, method=6)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(LIKE_FPS),
                        "-i", os.path.join(tmp, "%03d.png"), "-c:v", "libx264",
                        "-preset", "slow", "-crf", "22", "-pix_fmt", "yuv420p",
                        "-movflags", "+faststart", base + ".mp4"], check=True)
    print(f"  refonte/principe-feedback  mp4 {os.path.getsize(base + '.mp4') / 1024:5.0f} Ko  "
          f"webp {os.path.getsize(base + '.webp') / 1024:5.0f} Ko")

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

    build_ds_collage()
    build_vis_before_after()
    build_principles()
    build_like_video()
    build_media_video()
    build_videos()
    home_sources()


if __name__ == "__main__":
    main()
