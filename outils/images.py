"""Redessine en francais les images qui contiennent du texte (menus, reglages, titres de chapitres, generique).

Appele par fabriquer.py : refaire(images) recoit {nom: GIM} et rend {nom: nouveau GIM}.
    python -X utf8 outils/images.py       essai seul : planches PNG dans travail/fr/

Menus : lettres rondes, comme le patch anglais. Titres de chapitres : style du jeu japonais.
Polices de Windows et d'Office, avec un remplacement si elles manquent.
"""
import hashlib, os, pickle, struct, sys, unicodedata
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

W = 'C:/Windows/Fonts/'


def _police(*noms):
    return next(W + n for n in noms if os.path.exists(W + n))


ROND, FIN = _police('GOTHICB.TTF', 'arialbd.ttf'), _police('GOTHIC.TTF', 'arial.ttf')
SERIF = _police('georgiab.ttf', 'timesbd.ttf')                     # generique
ARIAL, IMPACT, TAHOMA = W + 'arialbd.ttf', W + 'impact.ttf', _police('tahomabd.ttf', 'arialbd.ttf')
_P = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'police')
# une police personnelle deposee sous police/titres.ttf ou .otf (jamais versionnee) passe avant la police libre
LIBRE = os.path.join(_P, 'NotoSerifJP-Black-latin.ttf')
MINCHO = next(p for p in (os.path.join(_P, n) for n in ('titres.otf', 'titres.ttf', 'NotoSerifJP-Black-latin.ttf')) if os.path.exists(p))
VIDE, BLANC, NOIR, ROUGE = (0, 0, 0, 0), (255, 255, 255, 255), (0, 0, 0, 255), (186, 18, 5, 255)
CRAIE = (238, 236, 230, 255)
ORANGE, VERT = (255, 165, 0, 255), (128, 255, 0, 255)


# ---------------------------------------------------------------- GIM 8 bits, palette de 256 couleurs RGBA

def _plan(d):
    assert d[:11] == b'MIG.00.1PSP'
    r, o = {}, 0x30
    while o + 16 <= len(d):
        genre, _, _, suivant, debut = struct.unpack_from('<HHIII', d, o)
        q = o + debut
        if genre in (4, 5):
            r[genre] = struct.unpack_from('<4H', d, q + 4) + (q + struct.unpack_from('<I', d, q + 28)[0],)
        if not suivant:
            break
        o += suivant
    f, ordre, w, h, px = r[4]
    fp, _, n, _, pal = r[5]
    assert f == 5 and fp == 3 and n == 256 and w % 16 == 0 and h % 8 == 0, 'format non gere'
    return w, h, ordre, px, pal


def lire(d):
    """Indices (h, w) et palette (256, 4)."""
    w, h, ordre, px, pal = _plan(d)
    a = np.frombuffer(d, np.uint8, w * h, px)
    a = a.reshape(h // 8, w // 16, 8, 16).transpose(0, 2, 1, 3).reshape(h, w) if ordre else a.reshape(h, w)
    return a, np.frombuffer(d, np.uint8, 1024, pal).reshape(256, 4)


def ecrire(modele, a, p):
    w, h, ordre, px, pal = _plan(modele)
    a = np.asarray(a, np.uint8)
    assert a.shape == (h, w)
    if ordre:
        a = a.reshape(h // 8, 8, w // 16, 16).transpose(0, 2, 1, 3)
    r = bytearray(modele)
    r[px:px + w * h] = a.tobytes()
    r[pal:pal + 1024] = np.asarray(p, np.uint8).tobytes()
    return bytes(r)


# ---------------------------------------------------------------- dessin

class Feuille:
    """Une image du jeu, faite de tuiles cote a cote. Les points inchanges gardent leur couleur exacte."""
    def __init__(s, I, *noms):
        s.noms = noms
        s.gims = [I[n + '.gim'] for n in noms]
        s.brut = [lire(g) for g in s.gims]
        for g, b in zip(s.gims, s.brut):
            assert ecrire(g, *b) == g
        s.a = np.hstack([p[i] for i, p in s.brut]).astype(float)
        s.orig = s.a.copy()

    def vider(s, x0, y0, x1, y1, ref=None):
        """Remplit de la couleur ref ou, ligne par ligne, de celle du point a gauche de la boite."""
        for y in range(y0, y1):
            s.a[y, x0:x1] = ref if ref is not None else s.a[y, x0 - 1].copy()

    def poser(s, m, coul):
        c, m = np.asarray(coul, float), m[..., None]
        ab = s.a[..., 3:] / 255
        ao = m + ab * (1 - m)
        s.a[..., :3] = np.where(ao > 0, (c[:3] * m + s.a[..., :3] * ab * (1 - m)) / np.maximum(ao, 1e-6), 0)
        s.a[..., 3:] = ao * 255

    def texte(s, boite, t, police, corps, coul, align='c', ombre=None, contour=None, pas=None, etire=1.0, force=1.1, serre=1):
        """Texte centre dans la boite (x0, y0, x1, y1) ; le corps baisse si c'est trop large.
        « | » = ligne suivante. serre : resserrer jusque-la avant de reduire le corps."""
        x0, y0, x1, y1 = boite
        L = [l.replace("'", '\u2019').replace('…', '...') for l in t.split('|')]
        P = lambda c: ImageFont.truetype(police, round(c * 16), layout_engine=ImageFont.Layout.BASIC)
        etire = max(serre, min(etire, (x1 - x0) * 16 / max(P(corps).getlength(l) for l in L))) if serre < 1 else etire
        while max(P(corps).getlength(l) for l in L) / 16 * etire > x1 - x0:
            corps -= .25
            assert corps > 6, t
        f, (h, w) = P(corps), s.a.shape[:2]
        cap = -f.getbbox('H', anchor='ls')[1] / 16
        pas = pas or corps * 1.2
        y = (y0 + y1 + cap - pas * (len(L) - 1)) / 2
        A, B = max(0, int(y0) - 24), min(h, int(y1) + 24)      # seule la bande utile est dessinee
        grand = Image.new('L', (w * 4, (B - A) * 4))
        for l in L:
            g = f.getlength(l) / 16 * etire
            x = x0 if align == 'g' else x1 - g if align == 'd' else (x0 + x1 - g) / 2
            n = Image.new('L', (int(f.getlength(l)) + 64, round(corps * 32)))
            ImageDraw.Draw(n).text((32, corps * 16 * 1.4), l, 255, f, anchor='ls')
            n = n.resize((max(1, round(n.width * etire / 4)), n.height // 4), Image.Resampling.BOX)
            grand.paste(255, (round((x * 16 - 32 * etire) / 4), round((y - A) * 4 - corps * 5.6)), n)
            y += pas
        plein = lambda im: np.pad(np.asarray(im.resize((w, B - A), Image.Resampling.BOX)) / 255, ((A, h - B), (0, 0)))
        m = plein(grand)
        if contour is not None:
            s.poser(plein(grand.filter(ImageFilter.MaxFilter(9))), contour)
        if ombre is not None:
            s.poser(np.pad(m, ((1, 0), (1, 0)))[:h, :w] * .9, ombre)
        s.poser(np.clip(m * force, 0, 1), coul)

    def points(s, x, y, t, coul, k=1):
        """Grosses lettres en points des titres de menus, agrandies k fois."""
        for l in t:
            G = LETTRES[{'É': 'E'}.get(l, l)]
            if l == 'É':
                s.a[y - 2 * k:y - k, x + 2 * k:x + 5 * k] = coul
            for j, r in enumerate(G):
                for i, c in enumerate(r):
                    if c == '#':
                        s.a[y + j * k:y + (j + 1) * k, x + i * k:x + (i + 1) * k] = coul
            x += (len(G[0]) + 1) * k
        return x

    def bouton(s, x, y, w, h, t, coul, police=None, corps=12, marge=3):
        """Interieur d'un bouton : efface l'ancien texte puis ecrit le nouveau. (x, y, w, h) = dedans du cadre."""
        s.vider(x + 1, y, x + w, y + h)
        s.texte((x + marge, y, x + w - marge, y + h - 1), t, police or ROND, corps, coul)

    def rendre(s):
        """{nom: GIM} ; les couleurs neuves prennent les cases de palette que l'ancien texte occupait."""
        R, x = {}, 0
        prem = lambda c: np.concatenate([c[..., :3] * c[..., 3:] / 255, c[..., 3:]], -1)
        for n, g, (idx, pal) in zip(s.noms, s.gims, s.brut):
            w = idx.shape[1]
            a, o = np.clip(s.a[:, x:x + w].round(), 0, 255), s.orig[:, x:x + w]
            x += w
            a[a[..., 3] == 0] = 0
            chg = (a != o).any(-1) & ~((a[..., 3] == 0) & (o[..., 3] == 0))
            if not chg.any():
                continue
            pal, idx, neuves = pal.copy(), idx.copy(), a[chg]
            libres = sorted(set(range(1, 256)) - set(np.unique(idx[~chg]).tolist()))
            u, nb = np.unique(neuves, axis=0, return_counts=True)
            fixes = pal[[i for i in range(256) if i not in libres]].astype(float)
            d = ((prem(u)[:, None] - prem(fixes)[None]) ** 2).sum(-1).min(1) if len(fixes) else np.full(len(u), 1e9)
            for i in libres:
                k = (d * np.sqrt(nb)).argmax()
                if d[k] == 0:
                    break
                pal[i] = u[k]
                d = np.minimum(d, ((prem(u) - prem(u[k])) ** 2).sum(-1))
            p = prem(pal.astype(float))
            if 0 not in idx[~chg]:
                p[0] = 1e6                   # case 0 inutilisee dans l'original : le jeu pourrait ne pas la dessiner
            v = prem(u)
            table = {tuple(c): ((p - q) ** 2).sum(-1).argmin() for c, q in zip(u.tolist(), v)}
            idx[chg] = [table[tuple(c)] for c in neuves.tolist()]
            R[n + '.gim'] = ecrire(g, idx, pal)
        return R


def _lettres(noms, bloc):
    L = [r for r in bloc.strip().split('\n')]
    R = {}
    for k, n in enumerate(noms):
        g = [r.split()[k] for r in L]
        vides = [i for i in range(len(g[0])) if n == '-' or any(r[i] == '#' for r in g)]
        R[n] = [''.join(r[i] for i in vides) for r in g]
    return R


LETTRES = _lettres('SOU-MENCHIXRGLA', """
..###. .####. ##..## .... ##...## ##### ##..## .####. ##..## ## ##..## #####. .####. ##... ..###..
.##### ###### ##..## .... ###.### ##### ###.## ###### ##..## ## ##..## ###### ###### ##... ..###..
.##... ##..## ##..## .... ####### ##... ###.## ##..## ##..## ## .####. ##..## ##.... ##... .##.##.
..###. ##..## ##..## #### ####### ##### ###### ##.... ###### ## ..##.. #####. ##.### ##... .##.##.
....## ##..## ##..## #### ##.#.## ##... ##.### ##..## ##..## ## .####. ##.##. ##..## ##... .#####.
.##### ###### ###### .... ##...## ##### ##.### ###### ##..## ## ##..## ##..## ###### ##### #######
..###. .####. .####. .... ##...## ##### ##..## .####. ##..## ## ##..## ##..## .####. ##### ##...##
""")
# ---------------------------------------------------------------- les images

def menus(I):
    F = {}

    def feuille(*n):
        F[n[0]] = Feuille(I, *n)
        return F[n[0]]

    f = feuille('cmd_look_0_0')
    for k, t in enumerate(('Regarder', 'Parler', 'Aller')):
        for x, c in ((15, ORANGE), (104, VERT)):
            f.vider(x, 17 + 39 * k, x + 58, 31 + 39 * k, NOIR)
            f.texte((x + 3, 17 + 39 * k, x + 55, 31 + 39 * k), t, FIN, 14, c, force=1.4)

    f = feuille('m_menu_0_0')
    brun = f.a[5, 6].copy() * 0 + (36, 12, 0, 255)
    f.vider(3, 3, 60, 12)
    f.points(3, 4, 'SOUS-MENU', brun)
    for k, t in enumerate(('Sauvegarder', 'Charger', 'Supprimer', 'Réglages', 'Retour')):
        f.bouton(13, 17 + 21 * k, 97, 13, t, ORANGE)
        f.bouton(128, 3 + 20 * k, 97, 13, t, VERT)

    f = feuille('title_menu_0_0')
    f.vider(4, 3, 62, 12)
    f.points(5, 4, 'MENU', brun)
    for k, t in enumerate(('Nouvelle partie', 'Charger', 'Choix des scènes', 'Réglages')):
        f.bouton(133, 3 + 20 * k, 97, 13, t, ORANGE, marge=2)
        f.bouton(3, 88 + 20 * k, 97, 13, t, VERT, marge=2)
    f.vider(8, 165, 149, 178, BLANC)
    f.texte((4, 165, 146, 178), 'APPUYEZ SUR START', TAHOMA, 13.5, ORANGE)

    f = feuille('select_up_0_0')
    f.vider(31, 2, 108, 10, f.a[3, 26].copy())
    f.points(50, 2, 'CHOIX', (150, 75, 0, 255))

    f = feuille('save_p0_0_0')
    for k, (t, c) in enumerate((('SAUVEGARDER', ORANGE), ('CHARGER', ORANGE), ('ÉCRITURE DU SYSTÈME', VERT), ('LECTURE DU SYSTÈME', VERT))):
        f.vider(0, 25 * k, 201, 25 * k + 24, NOIR)
        f.texte((4, 25 * k + (2 if k > 1 else 0), 191, 25 * k + 24), t, IMPACT, 21, c, 'd')
    f.vider(2, 102, 254, 180, NOIR)
    f.texte((6, 116, 250, 166), 'Enregistrement du système…|Ne retirez pas le Memory Stick™|et n\'éteignez pas la console.', ROND, 13.5, BLANC, pas=14.5)

    f = feuille('config_0_0', 'config_0_1')
    f.vider(14, 18, 190, 42, ORANGE)
    f.a[42, 178:190] = f.a[42, 100].copy()               # reste du « g » anglais
    f.texte((15, 15, 187, 41), 'Réglages', ROND, 25, (150, 75, 0, 255), 'g')
    B = ('Musique', 'Voix', 'Voix du système', 'Sauvegarde auto', 'Retour')
    for k, t in enumerate(B):
        f.bouton(59, 72 + 25 * k, 102, 17, t, ORANGE, ROND, 10.5)
    for y in range(198, 208):
        f.a[y, 41:106] = f.a[y, 150].copy()
    f.texte((42, 198, 150, 207), 'MESSAGE DU SYSTÈME', IMPACT, 9.5, (128, 128, 128, 255), 'g', ombre=(40, 40, 40, 255))
    f.bouton(248, 176, 56, 15, 'Activée', ORANGE, ROND, 10.5)
    f.bouton(321, 176, 56, 15, 'Désactivée', ORANGE, ROND, 10.5, marge=1)
    f.vider(209, 78, 242, 98)
    f.vider(209, 107, 242, 127)
    brique = (170, 82, 24, 255)
    f.texte((208, 78, 241, 97), 'MUSIQUE', ARIAL, 12, brique, 'd', etire=.62)
    f.texte((208, 107, 241, 126), 'VOIX', ARIAL, 12, brique, 'd', etire=.75)
    f.vider(225, 132, 264, 142, NOIR)
    f.vider(358, 132, 398, 142, NOIR)
    f.texte((225, 132, 265, 142), 'MAYA', ARIAL, 9, (176, 32, 0, 255))
    f.texte((358, 132, 398, 142), 'MAKOTO', ARIAL, 9, (176, 32, 0, 255))
    legende(f, 311, 456)

    f = feuille('config_1_0_0')
    for k, t in enumerate(B):
        f.bouton(3, 43 + 24 * k, 102, 17, t, VERT, ROND, 10.5)
    f.bouton(8, 22, 56, 15, 'Activée', VERT, ROND, 10.5)
    f.bouton(80, 22, 56, 15, 'Désactivée', VERT, ROND, 10.5, marge=1)
    for x, t, e in ((0, 'MUSIQUE', .62), (34, 'VOIX', .75)):
        for y in range(19):
            f.a[y, x:x + 33] = f.a[y, x].copy()
        f.texte((x + 1, 0, x + 32, 19), t, ARIAL, 12, ORANGE, 'd', etire=e)
    f.vider(175, 2, 212, 12, BLANC)
    f.texte((175, 2, 214, 12), 'MAYA', ARIAL, 9, (255, 40, 0, 255))
    f.vider(215, 45, 254, 55, BLANC)
    f.texte((215, 45, 254, 55), 'MAKOTO', ARIAL, 9, (255, 40, 0, 255))

    f = feuille('config_12_0_0')
    f.vider(0, 0, 256, 256, VIDE)
    for y, t in ((8, 'Régler le volume de la musique.'), (53, 'Régler le volume des voix.'), (75, 'Choisir la voix du système.'),
                 (118, 'Enregistrer et revenir au jeu.'), (163, 'Activer ou non la sauvegarde auto.')):
        f.texte((9, y - 8, 225, y + 8), t, ROND, 12, BLANC, 'g', ombre=NOIR, force=1.3)

    f = feuille('album_0_0', 'album_0_1')
    f.vider(15, 18, 201, 42, ORANGE)
    f.texte((15, 17, 202, 43), 'Choix des scènes', ROND, 26, (150, 75, 0, 255), 'g')
    legende(f, 311, 456)
    return F


def legende(f, x0, x1):
    """Croix directionnelle, croix = valider, rond = annuler (l'inverse du jeu japonais)."""
    y0, y1 = 52, 65
    fl, ro, cr = (f.orig[y0:y1, a:b].copy() for a, b in ((313, 325), (363, 376), (400, 413)))
    f.vider(312, y0, 457, y1)
    x = x0 - 15
    for im, t, g in ((fl, 'Choisir', 42), (cr, 'Valider', 42), (ro, 'Annuler', 45)):
        f.a[y0:y1, x:x + im.shape[1]] = im
        x += im.shape[1] + 1
        f.texte((x, y0 - 1, x + g, y1), t, FIN, 11.5, (240, 170, 0, 255), 'g', ombre=(20, 8, 0, 255), force=1.4)
        x += g


# Titres de chapitres : mise en page du jeu japonais (memes places, memes ecarts de taille, memes mots en rouge).
# Sa police est Matisse EB, payante ; Noto Serif JP Black (libre, licence OFL) est la plus proche.
# (x, bas des lettres, hauteur des capitales, texte, rouge) ; x negatif = centre
CHAPITRES = (
    [(122, 76, 20, 'PROLOGUE', 0), (84, 146, 38, 'LE RETOUR', 0), (84, 196, 30, "D'EVANGELION", 1)],
    [(107, 46, 20, 'CHAPITRE 1', 0), (107, 104, 32, 'LA BELLE', 0), (107, 152, 32, 'VIE AU', 0), (107, 212, 40, 'COLLÈGE', 0)],
    [(107, 46, 20, 'CHAPITRE 2', 0), (107, 104, 34, 'LES AVENTURES', 0), (107, 158, 32, 'DE SHINJI', 0), (107, 208, 32, 'ET SES AMIS', 0)],
    [(107, 46, 20, 'CHAPITRE 3', 0), (107, 108, 34, 'LES JEUX', 0), (142, 157, 32, 'DE', 0), (142, 214, 44, "L'AMOUR", 1)],
    [(107, 46, 20, 'CHAPITRE 4', 0), (107, 110, 40, 'UN CONCERT', 0), (205, 160, 32, 'AVEC', 0), (205, 210, 32, 'KAWORU', 0)],
    [(107, 46, 20, 'CHAPITRE 5', 0), (107, 152, 32, 'UNE', 0), (205, 152, 46, 'NUIT', 1), (240, 210, 32, 'À DEUX', 0)],
    [(107, 46, 20, 'CHAPITRE 6', 0), (100, 156, 32, 'LE', 0), (166, 156, 42, 'PARADIS', 1), (166, 206, 28, 'DES ADULTES', 0)],
    [(107, 46, 20, 'CHAPITRE 7', 0), (96, 134, 38, 'LA DERNIÈRE', 0), (96, 200, 46, 'BATAILLE', 1)],
    [(-240, 98, 20, 'FINAL', 0), (-240, 156, 32, "JUSQU'À NOS", 0), (-240, 204, 32, 'RETROUVAILLES', 0)],
)
BAVE = .5                                           # flou du bord des titres, en points


def lettres_titre(t):
    """Texte blanc sur noir en corps 800, bas des lettres a 1100 : (image, largeur). Les polices japonaises n'ont
    ni accents, ni apostrophe etroite : l'accent vient alors de la police libre."""
    p, q = (ImageFont.truetype(n, 800, layout_engine=ImageFont.Layout.BASIC) for n in (MINCHO, LIBRE))
    haut = lambda f: -f.getbbox('H', anchor='ls')[1]
    absent = bytes(p.getmask('\uffff'))
    n, x = Image.new('L', (900 * len(t) + 200, 1400)), 100
    D = ImageDraw.Draw(n)
    for c in t:
        nu = unicodedata.normalize('NFD', c)
        accent = len(nu) > 1 and bytes(p.getmask(c)) == absent
        g = nu[0] if accent else c
        b = p.getbbox(g, anchor='ls')
        if c == '\u2019':                           # collee a la lettre d'avant
            a = Image.new('L', (1400, 1400))
            ImageDraw.Draw(a).text((200, 1100), c, 255, p, anchor='ls', stroke_width=10)
            l, h, r, bas = a.getbbox()
            n.paste(255, (int(x), h), a.crop((l, h, r, bas)))
            x += r - l + 25
            continue
        D.text((x, 1100), g, 255, q if c == ',' else p, anchor='ls', stroke_width=10)     # un peu epaissi : Matisse EB est plus grasse
        if accent:
            a, bas = Image.new('L', (1400, 1400)), 1100 - haut(q) - 25
            ImageDraw.Draw(a).text((200, 1100), c, 255, q, anchor='ls', stroke_width=10)
            a = a.crop((0, 0, 1400, bas))
            l, h, r, _ = a.getbbox()
            a = a.crop((l, h, r, bas))
            n.paste(255, (int(x + (b[0] + b[2] - a.width) / 2), 1100 - haut(p) - 25 - a.height), a)
        x += p.getlength(g)
    return n, x - 100


def titre(f, x, base, cap, t, coul, etire=.86):
    """Une ligne de titre : capitales de hauteur cap posees sur base."""
    h, w = f.a.shape[:2]
    p = ImageFont.truetype(MINCHO, 800, layout_engine=ImageFont.Layout.BASIC)
    k = cap / -p.getbbox('H', anchor='ls')[1]
    n, lg = lettres_titre(t.replace("'", '\u2019'))
    lg *= k * etire
    x = x if x >= 0 else -x - lg / 2
    assert x + lg < 470, (t, x + lg)
    c = 1 / k
    n = n.transform((w * 4, h * 4), Image.Transform.AFFINE, (c / etire / 4, 0, 100 - x * c / etire, 0, c / 4, 1100 - base * c), Image.Resampling.BICUBIC)
    # encre qui bave, comme les cartons filmes de la serie : angles arrondis, bord doux, leger halo
    flou = lambda im, r: np.asarray(im.filter(ImageFilter.GaussianBlur(r * 4)).resize((w, h), Image.Resampling.BOX)) / 255
    rond = n.filter(ImageFilter.GaussianBlur(4)).point(lambda v: min(255, max(0, (v - 85) * 3)))
    f.poser(np.clip(np.maximum(flou(rond, BAVE), flou(rond, 2) * .28), 0, 1), coul)


def chapitres(I):
    F = {}
    for k, L in enumerate(CHAPITRES):
        f = F['dai%d' % k] = Feuille(I, 'dai%d_0_0' % k, 'dai%d_0_1' % k)
        f.a[:] = np.where(f.a[..., 3:] > 0, NOIR, f.a)
        for x, base, cap, t, r in L:
            titre(f, x, base, cap, t, ROUGE if r else CRAIE)
    f = F['dai0e'] = Feuille(I, 'dai0e_0_0', 'dai0e_0_1')
    f.vider(50, 60, 440, 170, f.a[10, 10].copy())
    f.texte((20, 72, 460, 98), "L'HISTOIRE SE POURSUIT…", ARIAL, 25, BLANC)
    f.texte((20, 122, 460, 148), 'ET NOUS VOICI LE LENDEMAIN', ARIAL, 25, BLANC)
    return F


# Cartons en cours de chapitre, blancs sur noir : (x, bas des lettres, hauteur des capitales, texte), comme CHAPITRES
CARTONS = {
    'c082': [(24, 84, 26, 'ET PUIS,'), (84, 150, 46, 'DIMANCHE')],
    'c233': [(-240, 156, 34, 'DIX ANS PLUS TARD')],
}


def cartons(I):
    F = {}
    for n, L in CARTONS.items():
        f = F[n] = Feuille(I, n + '_0_0', n + '_0_1')
        f.vider(0, 0, 480, f.a.shape[0], NOIR)
        for x, base, cap, t in L:
            titre(f, x, base, cap, t, BLANC)
    f = F['c065'] = Feuille(I, 'c065_0_0', 'c065_0_1')       # bandeau du journal televise
    for x0, y0, x1, y1 in ((70, 196, 160, 224), (172, 202, 370, 230)):
        effacer_noir(f, x0, y0, x1, y1)
    P = dict(police=ARIAL, coul=(16, 16, 16, 255), align='g', contour=(236, 238, 234, 255))
    f.texte((66, 201, 160, 217), 'EN DIRECT', corps=15, **P)
    f.texte((174, 202, 372, 230), "DEVANT L'INSTITUT DE RECHERCHE|SUR L'ÉVOLUTION ARTIFICIELLE", corps=11, pas=13.5, **P)
    return F


# Generique : {page: (bord gauche a effacer, bord droit des fonctions, [(y, fonction)], bord gauche et droit des noms, [(y, nom)])}
# Les comediens et les musiciens connus passent en lettres latines ; l'equipe, dont la lecture des noms est incertaine,
# reste en japonais. Les pages 06_2 et 20 (titres poses sur une illustration) ne sont pas modifiees.
OGATA, HAYASHIBARA, MIYAMURA, ISHIDA = 'Megumi Ogata', 'Megumi Hayashibara', 'Yuko Miyamura', 'Akira Ishida'
SEKI, IWANAGA, MITSUISHI, YAMAGUCHI = 'Tomokazu Seki', 'Tetsuya Iwanaga', 'Kotono Mitsuishi', 'Yuriko Yamaguchi'
IWAO, TACHIKI, KIYOKAWA, YAMADERA = 'Junko Iwao', 'Fumihiko Tachiki', 'Motomu Kiyokawa', 'Koichi Yamadera'
NAGASAWA, KOYASU, YUKI, MARUYAMA = 'Miki Nagasawa', 'Takehito Koyasu', 'Hiro Yuki', 'Eiji Maruyama'


def _voix(x0, xd, xn, x1, *L):
    return x0, xd, [(y, f) for y, f, _ in L], xn, x1, [(y, n) for y, _, n in L]


def _equipe(x0, xd, *L):
    return x0, xd, L, 0, 0, []


GENERIQUE = {
    '01': _voix(36, 186, 209, 312, (90, 'Shinji Ikari', OGATA), (111, 'Rei Ayanami', HAYASHIBARA),
                (132, 'Asuka Langley Soryu', MIYAMURA), (153, 'Kaworu Nagisa', ISHIDA)),
    '02': _voix(158, 315, 337, 470, (44, 'Toji Suzuhara', SEKI), (65, 'Kensuke Aida', IWANAGA), (86, 'Misato Katsuragi', MITSUISHI),
                (107, 'Ritsuko Akagi', YAMAGUCHI), (128, 'Hikari Horaki', IWAO), (170, 'Gendo Ikari', TACHIKI),
                (191, 'Kozo Fuyutsuki', KIYOKAWA), (212, 'Ryoji Kaji', YAMADERA)),
    '03': _voix(10, 144, 167, 312, (52, 'Maya Ibuki', NAGASAWA), (74, 'Shigeru Aoba', KOYASU), (95, 'Makoto Hyuga', YUKI),
                (137, 'Le vieux professeur', MARUYAMA), (179, 'Yui Ikari', HAYASHIBARA), (200, 'Pen Pen', HAYASHIBARA)),
    '04': _voix(186, 315, 337, 470, (19, 'Voix de la télé', TACHIKI), (40, 'Homme à la télé (Masatoshi)', KOYASU),
                (61, 'Homme à la télé (Kosaku)', YUKI), (82, 'Femme à la télé (Aiko)', NAGASAWA),
                (103, 'Femme à la télé (Fujitani)', YAMAGUCHI), (124, 'Étranger du téléachat', KOYASU),
                (145, 'Annonce du train', YUKI), (166, 'Annonce du train', KOYASU), (187, 'Annonce du bateau', YAMADERA),
                (208, 'Reporter', IWAO)),
    '05': _voix(8, 149, 172, 243, (24, 'Annonce téléphonique', IWAO), (45, 'Professeur Tadokoro', MARUYAMA), (66, 'Présentateur', YUKI),
                (87, 'Premier ministre Oizumi', KIYOKAWA), (108, 'Annonces du collège', NAGASAWA),
                (129, 'Toku (Big Apple Diner)', TACHIKI), (150, 'Passant distingué', KIYOKAWA), (171, 'Dame oisive', NAGASAWA),
                (192, 'Réalisateur du film A', MARUYAMA), (213, 'Denzel Washi-ton', YAMADERA), (234, 'Homme en noir', MARUYAMA)),
    '06': _voix(238, 314, 337, 470, (14, 'Narration', YAMADERA), (36, 'Professeur Kinpachi', YAMADERA), (57, 'Hanako', MITSUISHI),
                (78, 'Hitoshi', YUKI), (99, 'Hamada', KOYASU), (120, 'Fille A', NAGASAWA), (141, 'Fille B', YAMAGUCHI),
                (162, 'Pierre', MARUYAMA), (183, 'George', KIYOKAWA), (204, 'Enzo', TACHIKI), (225, 'Robot Shinji', OGATA)),
    '07': _equipe(120, 222, (82, "Direction de l'animation"), (166, 'Décors')),
    '08': _equipe(120, 200, (30, 'Dessins clés')),
    '09': _equipe(120, 200, (30, 'Intervalles')),
    '10': _equipe(120, 200, (19, 'Choix des couleurs'), (55, 'Mise en couleur'), (239, 'Storyboard')),
    '11': _equipe(10, 198, (38, 'Supervision des images de synthèse'), (80, 'Conception des écrans'), (122, 'Images de synthèse'),
                  (185, 'Photos de paysages')),
    '12': (180, 213, [(65, 'Musique')], 198, 400, [(65, '@240 Shiro Sagisu'), (123, 'Chanson : Mugen hoyo'), (144, 'Paroles : Neko Oikawa'),
                                                  (165, 'Musique : Yoko Takahashi'), (186, 'Chant : Yoko Takahashi')]),
    '13': _equipe(90, 214, (41, 'Direction audio'), (83, 'Enregistrement'), (167, 'Studio'), (209, 'Aide à la distribution')),
    '14': _equipe(130, 214, (10, 'Direction du son'), (28, 'et des bruitages'), (77, 'Bruitages'), (174, 'Morceaux du concert')),
    '15': _equipe(40, 213, (39, 'Illustration de la boîte'), (102, 'Promotion'), (144, 'Internet'), (207, 'Illustration originale')),
    '16': _equipe(95, 214, (83, 'Aide au scénario'), (125, "Dialecte d'Osaka"), (167, 'Couleur des illustrations')),
    '17': _equipe(60, 214, (47, 'Production'), (89, 'Suivi de production')),
    '18': _equipe(160, 250, (209, 'Aide commerciale')),
    '19': _equipe(130, 226, (89, 'Producteur'), (152, 'Réalisation et scénario')),
    '21': _equipe(120, 212, (47, 'Coordination'), (89, 'Programmation'), (173, 'Graphismes')),
    '22': _equipe(140, 193, (26, 'Tests')),
    '23': _equipe(2, 172, (15, 'Dessins revus pour la PlayStation 2'), (52, "Direction de l'animation"), (125, 'Dessin des personnages'),
                  (162, 'Calques des dessins')),
    '24': _equipe(166, 276, (15, 'Numérisation'), (60, 'Supervision des images'), (95, 'Graphistes')),
    '25': _equipe(60, 208, (22, 'Décors'), (232, 'Suivi de production')),
    '26': _equipe(55, 211, (130, 'Aide au développement'), (203, 'Remerciements')),
    '27': _equipe(80, 256, (24, 'Chef de produit'), (52, 'Producteur'), (79, 'Producteur exécutif')),
    '28': (145, 212, [(180, 'Aide à la production'), (210, 'Production et vente')], 266, 470, [(180, 'GAINAX'), (210, 'CYBERFRONT')]),
}
GAUCHE = {'02': 160, '24': 166}         # une illustration limite la place a gauche
CENTRES = {'00': [(180, 300, 121, 'DISTRIBUTION', 14)], '18': [(200, 290, 30, 'Tests', 12.5), (150, 340, 133, 'Merci à tous ceux qui nous ont aidés.', 10)]}


def effacer(f, x0, y0, x1, y1):
    """Efface un texte blanc a bord noir : remplit ses points par diffusion depuis l'image voisine."""
    z = f.a[y0:y1, x0:x1, :3]
    m = z.min(-1) > 175                         # l'illustration du fond est assombrie, le texte est blanc
    for _ in range(3):
        n = m.copy()
        n[1:] |= m[:-1]; n[:-1] |= m[1:]; n[:, 1:] |= m[:, :-1]; n[:, :-1] |= m[:, 1:]
        m = n
    if not m.any():
        return
    gris = (z.max(-1) - z.min(-1) < 30) & (z.max(-1) > 14)      # bord estompe des lettres, au plus 4 points plus loin
    for _ in range(4):
        n = m.copy()
        n[1:] |= m[:-1]; n[:-1] |= m[1:]; n[:, 1:] |= m[:, :-1]; n[:, :-1] |= m[:, 1:]
        m |= n & gris
    X0, Y0, X1, Y1 = max(0, x0 - 1), max(0, y0 - 1), x1 + 1, min(f.a.shape[0], y1 + 1)
    z = f.a[Y0:Y1, X0:X1, :3].copy()
    M = np.zeros(z.shape[:2], bool)
    M[y0 - Y0:y0 - Y0 + m.shape[0], x0 - X0:x0 - X0 + m.shape[1]] = m
    z[M] = z[~M].mean(0)
    for _ in range(0 if z[~M].max() < 16 else 300):
        p = np.pad(z, ((1, 1), (1, 1), (0, 0)), 'edge')
        z[M] = ((p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:]) / 4)[M]
    f.a[Y0:Y1, X0:X1, :3] = z


def effacer_noir(f, x0, y0, x1, y1):
    """Efface des lettres noires a halo clair : les points sombres cernes de clair prennent la couleur du halo."""
    z = f.a[y0:y1, x0:x1, :3]
    g = Image.fromarray(z.mean(-1).astype(np.uint8))
    clair = np.asarray(g.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.MinFilter(5)), float)     # fermeture : bouche les traits fins
    m = clair - z.mean(-1) > 25
    for _ in range(300):
        p = np.pad(z, ((1, 1), (1, 1), (0, 0)), 'edge')
        z[m] = ((p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:]) / 4)[m]


def generique(I):
    F, P = {}, dict(contour=(0, 0, 0, 255), police=SERIF, coul=BLANC)
    for k in sorted({*GENERIQUE, *CENTRES}):
        f = F['staff_' + k] = Feuille(I, 'staff_%s_0_0' % k, 'staff_%s_0_1' % k)
        for x0, x1, y, t, c in CENTRES.get(k, []):
            effacer(f, x0, y - 9, x1, y + 9)
            f.texte((x0, y - 9, x1, y + 9), t, corps=c, **P)
        if k not in GENERIQUE:
            continue
        x0, xd, L, xn, xm, N = GENERIQUE[k]
        for y, _ in L:
            effacer(f, x0, max(0, y - 11), xd + 3, y + 11)
        for y, _ in N:
            effacer(f, xn - 3, max(0, y - 11), xm, y + 11)
        for y, t in L:
            f.texte((GAUCHE.get(k, max(4, x0 - 60)), y - 9, xd, y + 9), t, corps=12, align='d', serre=.82, **P)
        for y, t in N:
            x = xn
            if t[0] == '@':
                x, t = int(t[1:4]), t[5:]
            f.texte((x, y - 9, xm, y + 9), t, corps=12, align='g', serre=.82, **P)
    return F


def feuilles(I):
    return {**menus(I), **chapitres(I), **cartons(I), **generique(I)}


def refaire(I, cache='travail/images.cache'):
    """Le resultat est garde tant que ce script, la police et les images d'origine ne changent pas."""
    h = hashlib.sha256(b''.join(open(p, 'rb').read() for p in (__file__, MINCHO)))
    for n in sorted(I):
        h.update(n.encode() + I[n])
    if os.path.exists(cache):
        cle, R = pickle.load(open(cache, 'rb'))
        if cle == h.digest():
            return R
    R = {}
    for f in feuilles(I).values():
        R.update(f.rendre())
    pickle.dump((h.digest(), R), open(cache, 'wb'))
    return R


if __name__ == '__main__':
    import construire, fabriquer, thfs
    d = construire.fichier(construire.lire_iso(), fabriquer.U + 'IMAGE.THFS')
    I = {e[1]: thfs.contenu(d, e) for e in thfs.table(d)}
    os.makedirs('travail/fr', exist_ok=True)
    F = feuilles(I)
    for n, f in F.items():
        I.update(f.rendre())
        t = [lire(I[m + '.gim']) for m in f.noms]
        im = Image.fromarray(np.hstack([p[i] for i, p in t]), 'RGBA')
        fond = Image.new('RGB', im.size, (90, 0, 90))
        fond.paste(im, (0, 0), im)
        fond.save('travail/fr/%s.png' % n)
    print(len(F), 'images dans travail/fr/')
