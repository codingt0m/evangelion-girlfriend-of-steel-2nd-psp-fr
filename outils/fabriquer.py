"""Fabrique l'ISO francaise a partir de l'ISO de base et de texte/*.tsv.

python -X utf8 outils/fabriquer.py                    -> travail/evagos2_fr.iso
python -X utf8 outils/fabriquer.py --essai t6101b     -> travail/essai.iso, le jeu demarre par ce script
                                                         (sauvegardes separees : identifiant ULJM95477)
                              --essai t2106:countTOILE_TOJI=2:TOILE_TOJI     pose une variable, appelle un repere

texte/<script>.tsv : identifiant<tab>francais
  v17003     replique qui porte cette voix ; MG001.2 : 2e replique sans voix sous l'etiquette #MG001
  choix1     1er « select » du script, reponses separees par |
Dans une replique, | separe les morceaux affiches l'un apres l'autre (autant que dans le script d'origine).
Les retours a la ligne sont calcules. On tape ' et ... simplement.
"""
import collections, glob, math, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import construire, images, pgf, programme, thfs

U = '/PSP_GAME/USRDIR/'
EBOOT = '/PSP_GAME/SYSDIR/EBOOT.BIN'
CODAGE = 'shift_jisx0213'          # Shift-JIS etendu : contient les lettres accentuees, comme jis2ucs.bin
ERREURS = []
# Illustrations retouchees par le patch anglais : reprises telles quelles du jeu japonais.
D_ORIGINE = re.compile(r'(c013|c075|c075b|c075b2|c077|c078|c140|c143b|c144|c173)_\d_\d\.gim')
LIGNES, LARGE, LARGE3 = 3, 452, 436    # points ; la 3e ligne laisse la place de la fleche
LARGE_CHOIX = 250                 # le jeu coupe le texte d'un choix a 254 points
PRINT = re.compile(rb'^([ \t]*print[ \t]*")(.*?)("[ \t]*\r?)$')
SELECT = re.compile(rb'^([ \t]*select[ \t]+)(".*")([ \t]*\r?)$')
LIEU = re.compile(rb'^([ \t]*select\.ic[ \t]+)(".*")([ \t]*\r?)$')


def typo(t):
    return t.replace("'", '\u2019')


class Reperes(collections.OrderedDict):
    suites = ()                                     # identifiants affiches a la suite d'une page deja commencee


def reperes(b):
    """Lignes du script et {identifiant: [numeros des lignes print]} ; les choix sont a part."""
    L = b.split(b'\n')
    R, C, compte, vus = Reperes(), collections.OrderedDict(), collections.Counter(), collections.Counter()
    voix, etiquette, cle, R.suites = None, 'debut', None, set()
    for i, l in enumerate(L):
        m = re.match(rb'\s*#(\w+)', l)
        if m:
            etiquette, cle = m[1].decode(), None
        m = re.match(rb'\s*voice\.play\s+(\w+)', l)
        if m:
            voix = m[1].decode()
        if re.match(rb'\s*(text\.(open|close|clear)|return|goto|load)\b', l):
            cle = None                              # nouvelle page, meme sans @c
        m = PRINT.match(l)
        if m:
            if m[2].startswith(b'@c') or cle is None or voix:
                suite = cle is not None and not m[2].startswith(b'@c')
                if voix:
                    vus[voix] += 1
                    cle = voix if vus[voix] == 1 else '%s.%d' % (voix, vus[voix])
                else:
                    compte[etiquette] += 1
                    cle = '%s.%d' % (etiquette, compte[etiquette])
                voix = None
                if suite:
                    R.suites.add(cle)
            R.setdefault(cle, []).append(i)
        if SELECT.match(l):
            C['choix%d' % (len(C) + 1)] = i
    return L, R, C


class Texte:
    def __init__(s, police):
        s.p, s.larg = police, {}

    def largeur(s, t):
        for c in t:
            if c not in s.larg:
                c.encode(CODAGE)
                assert s.p.numero(c) is not None, 'caractere absent de la police : %r' % c
                s.larg[c] = s.p.avance(c)
        return sum(s.larg[c] for c in t)

    def replique(s, t):
        """Decoupe en morceaux, retours a la ligne poses. Ponctuation double collee au mot d'avant."""
        if t.startswith('='):                       # morceaux assembles par le script : poses tels quels
            m = typo(t[1:]).split('|')
            assert s.largeur(''.join(m)) <= LARGE, 'morceaux trop longs'
            return ['@c' + m[0]] + m[1:]
        mots = []                                   # [texte, numero du morceau]
        for k, m in enumerate(typo(t).split('|')):
            for x in m.split():
                if mots and (x in ('!', '?', ':', ';', '\u00bb', '?!') or mots[-1][0].endswith('\u00ab')) and mots[-1][1] == k:
                    mots[-1][0] += ' ' + x
                else:
                    mots.append([x, k])
        sortie = [''] * (t.count('|') + 1)
        ligne, n = '', 1
        for i, (x, k) in enumerate(mots):
            if not i:
                sortie[k], ligne = '@c' + x, x
            elif s.largeur(ligne + ' ' + x) <= (LARGE3 if n == LIGNES else LARGE):
                sortie[mots[i - 1][1]] += ' '       # l'espace part avec le morceau precedent
                sortie[k] += x
                ligne += ' ' + x
            else:
                sortie[k] += '@n' + x
                ligne, n = x, n + 1
        assert n <= LIGNES, '%d lignes' % n
        return sortie

    def option(s, t):
        """Texte d'un choix, complete par des espaces : le cadre mesure 7,6 points par octet."""
        l = s.largeur(typo(t))
        assert l <= LARGE_CHOIX, 'choix trop long : ' + t
        return typo(t).encode(CODAGE).ljust(math.ceil((l + 8) / 7.6))


def lire_lieux():
    return dict(l.split('=', 1) for l in open('texte/lieux.txt', encoding='utf8').read().splitlines() if l)


def options(q):
    return re.findall(rb'"(.*?)"', q)


def poser_lieux(b, T, X):
    """Menus de deplacement (select.ic). Renvoie aussi {texte anglais: octets francais} pour le programme."""
    L, vus = b.split(b'\n'), {}
    for i, l in enumerate(L):
        q = LIEU.match(l)
        if q:
            for x in options(q[2]):
                vus[x] = T.option(X[x.decode('cp932').strip()])
            L[i] = q[1] + b','.join(b'"%s"' % vus[x] for x in options(q[2])) + q[3]
    return b'\n'.join(L), vus


def traduire(b, tsv, T):
    """Script francais et choix {anglais: francais}. Ce qui manque reste en anglais."""
    fr = {}
    for l in open(tsv, encoding='utf8').read().splitlines():
        if l.strip():
            k, t = l.split('\t')
            assert k not in fr, 'en double : ' + k
            fr[k] = t
    L, R, C = reperes(b)
    faux = set(fr) - set(R) - set(C)
    assert not faux, '%s : identifiants inconnus : %s' % (tsv, sorted(faux))
    for k, nums in R.items():
        if k not in fr:
            continue
        try:
            colle = k in R.suites and fr[k][0] == '+'         # suite sur la meme ligne
            t = fr[k][colle:].split('|')
            t[len(nums) - 1:] = [('' if fr[k][0] == '=' else ' ').join(t[len(nums) - 1:])]     # morceaux en trop : reunis dans le dernier
            m = T.replique('|'.join(t))
            m += [''] * (len(nums) - len(m))
            avant = PRINT.match(L[nums[0]])[2][:2]
            if avant != b'@c':
                m[0] = (' ' if colle else '@n' if avant == b'@n' or k in R.suites else '') + m[0][2:]
        except (AssertionError, UnicodeEncodeError) as e:
            ERREURS.append('%s %s : %s : %s' % (os.path.basename(tsv), k, e, fr[k]))
            continue
        for i, x in zip(nums, m):
            L[i] = PRINT.sub(lambda q: q[1] + x.encode(CODAGE) + q[3], L[i])
    choix = {}
    for k, i in C.items():
        if k not in fr:
            continue
        q = SELECT.match(L[i])
        r = [T.option(x) for x in fr[k].split('|')]
        assert len(r) == len(options(q[2])), k
        choix.update(zip(options(q[2]), r))
        L[i] = q[1] + b','.join(b'"%s"' % x for x in r) + q[3]
    return b'\n'.join(L), choix, len(set(fr) & set(R)), len(set(R) | set(C)) - len(fr)


def deborde(nom, b, T):
    """Pages affichees en plusieurs fois (une suite sans @c) : signale celles qui depassent le cadre."""
    page, faites = '', set()
    for l in b.split(b'\n'):
        if re.match(rb'\s*(#\w|text\.(open|close|clear)|return|goto|load|else)', l):
            page = ''
        m = PRINT.match(l)
        if not m:
            continue
        t = m[2].decode(CODAGE, 'replace')
        page = t[2:] if t.startswith('@c') else page + t
        lignes = page.split('@n')
        if (len(lignes) > LIGNES or any(T.largeur(x) > LARGE + 8 for x in lignes)) and page not in faites:
            faites.add(page)
            print('trop long ?', nom, len(lignes), 'lignes :', page)


def main(essai=None):
    b = construire.lire_iso()
    police = construire.fichier(b, U + 'FONT.THFS')
    p = pgf.PGF(thfs.contenu(police, next(e for e in thfs.table(police) if e[1] == 'JAP8.PGF')))
    neuve = p.changer_avance('\u2019', 4)           # l'apostrophe courbe avait la largeur d'un caractere japonais
    T = Texte(pgf.PGF(neuve))
    d = construire.fichier(b, U + 'SCRIPT.THFS')
    S = {e[1]: thfs.contenu(d, e) for e in thfs.table(d)}
    N, noms, tot, X = {}, {}, [0, 0], lire_lieux()
    for f in sorted(glob.glob('texte/*.tsv')):
        s = os.path.basename(f)[:-4]
        N[s], noms[s], r, c = traduire(S[s], f, T)
        tot = [tot[0] + r, tot[1] + c]
    for s in sorted(noms):
        deborde(s, N[s], T)
    if ERREURS:
        raise SystemExit('\n'.join(ERREURS))
    for s in S:
        N[s], vus = poser_lieux(N.get(s, S[s]), T, X)
        noms.setdefault(s, {}).update(vus)
    prog = programme.Programme(construire.fichier(b, EBOOT))
    prog.lieux(lambda s, x: noms[s][x] if x in noms.get(s, {}) else T.option(X[x.decode('cp932').strip()])
               if x.decode('cp932').strip() in X else x)
    prog.messages()
    prog.boutons()
    di = construire.fichier(b, U + 'IMAGE.THFS')
    I = images.refaire({e[1]: thfs.contenu(di, e) for e in thfs.table(di)})
    refaites = len(I)
    dj = construire.fichier(construire.lire_iso(construire.JAPON), U + 'IMAGE.THFS')
    I.update({e[1]: thfs.contenu(dj, e) for e in thfs.table(dj) if D_ORIGINE.fullmatch(e[1])})
    if essai:
        essai, *suite = essai.split(':')
        N['start'] = b'isFullScreen=1\r\nselect.preloadimage\r\nload %s\r\n' % essai.encode()
        if suite:                                   # variables a poser, puis repere a appeler
            L = N.get(essai, S[essai]).split(b'\n')
            k = next(i for i, l in enumerate(L) if l[:1] != b'.')       # apres les variables
            N[essai] = b'\n'.join(L[:k] + [(x if '=' in x else 'call ' + x).encode() + b'\r' for x in suite] + L[k:])
    F = {U + 'SCRIPT.THFS': construire.archive(d, N), U + 'FONT.THFS': construire.archive(police, {'JAP8.PGF': neuve}), EBOOT: bytes(prog.d),
         U + 'IMAGE.THFS': construire.archive(di, I)}
    for c, x in F.items():
        construire.remplacer(b, c, x)
    if essai:                                       # le jeu sauvegarde seul : autre identifiant, donc autres sauvegardes
        for x, y in ((b'ULJM05477', b'ULJM95477'), (b'ULJM-05477', b'ULJM-95477')):
            b = b.replace(x, y)
        titre = b'GoS 2nd - ESSAI FR'
        for q in [m.start() for m in re.finditer(b'\0PSF', b)]:
            i = b.find(b'Girlfriend of Steel 2nd -portable-', q, q + 472)
            if i > 0:
                b[i:i + 34] = titre.ljust(34, b'\0')
    sortie = 'travail/essai%s.iso' % os.environ.get('INSTANCE', '') if essai else 'travail/evagos2_fr.iso'
    construire.ecrire_iso(b, sortie)
    relu = open(sortie, 'rb').read()
    for c, x in F.items():
        assert essai or construire.fichier(relu, c) == x
    d2 = construire.fichier(relu, U + 'SCRIPT.THFS')
    assert all(thfs.contenu(d2, e) == N.get(e[1], S[e[1]]) for e in thfs.table(d2))
    d3 = construire.fichier(relu, U + 'IMAGE.THFS')
    avant = {e[1]: thfs.contenu(di, e) for e in thfs.table(di)}
    assert all(thfs.contenu(d3, e) == I.get(e[1], avant[e[1]]) for e in thfs.table(d3))
    print('%d images refaites, %d reprises du jeu japonais' % (refaites, len(I) - refaites))
    print('OK : %s, %d scripts, %d repliques, %d textes manquants dans ces scripts' % (sortie, len(glob.glob('texte/*.tsv')), *tot))


if __name__ == '__main__':
    if len(sys.argv) not in (1, 3) or len(sys.argv) == 3 and sys.argv[1] != '--essai':
        sys.exit(__doc__)
    main(sys.argv[2] if len(sys.argv) == 3 else None)
