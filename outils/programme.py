"""Modifie le programme (EBOOT.BIN) : lieux, titres de chapitres, messages, boites systeme, croix et rond.

Appele par fabriquer.py. Adresse memoire = position dans le fichier + 0x8804000 - 0x54.
"""
import re, struct

B = 0x8804000 - 0x54
LIEUX, FIN_LIEUX = 0x8860108, 0x8862838      # entrees de 16 octets : script, nom affiche, vignette, -1
CHAPITRES = 0x885D914                        # 9 pointeurs
TITRES = ["Prologue : Le retour d'Evangelion", 'Chapitre 1 : La belle vie au collège', 'Chapitre 2 : Les aventures de Shinji et ses amis',
          "Chapitre 3 : Les jeux de l'amour", 'Chapitre 4 : Un concert avec Kaworu', 'Chapitre 5 : Une nuit à deux',
          'Chapitre 6 : Le paradis des adultes', 'Chapitre 7 : La dernière bataille', "Final : Jusqu'à nos retrouvailles"]
AUTO = "Le voyant d'accès du Memory Stick™ clignote\npendant la sauvegarde automatique.\nNe retirez pas le Memory Stick™\net n'éteignez pas la console."
MESSAGES = {     # position dans le fichier : (debut du texte anglais, francais)
    0x597D0: ('No GameTitle', 'Sans titre'), 0x597E0: ('No SavedataTitle', 'Sans titre'), 0x597F4: ('No Detail', 'Sans info'),
    0x59990: ('New Data', 'Nouvelle sauvegarde'), 0x599AC: ('Process was', 'Opération interrompue.'),
    0x599D4: ('No Memory Stick', "Aucun Memory Stick™ inséré.\nPour sauvegarder, il faut environ 576 Ko\nd'espace libre.\n\nCommencer quand même ?"),
    0x59AD4: ('This game', 'Ce jeu sauvegarde automatiquement.\n' + AUTO),
    0x59C24: ('Failed to load', 'Échec du chargement des données système.\nAnnuler le chargement ?'),
    0x5A2D4: ('System Data', 'Données système'), 0x5A2EC: ('Girlfriend of Steel 2nd Sys', 'Girlfriend of Steel 2nd : données système'),
    0x5A324: ('Save Data', 'Sauvegarde'), 0x5A7F8: ('The Memory Stick', AUTO.replace('\n', '\r\n'))}
# messages de mise au point, jamais affiches : leur place sert aux textes francais trop longs
REBUT = [0x59004, 0x59054, 0x59074, 0x590D8, 0x590FC, 0x5911C, 0x59150, 0x59174, 0x59430, 0x59490, 0x594A8, 0x594C8, 0x59544, 0x59560,
         0x59580, 0x59640, 0x5965C, 0x5967C, 0x596A4, 0x596E8, 0x59700, 0x59744, 0x5ED10, 0x5ED2C, 0x5ED4C, 0x5ED74]
ERREURS = re.compile(rb'(?<=\0)(?:\w+::(?:reserve|construction|push_back|push_front|insert) length error|cdeque max_size error|vector length error)\0')


class Programme:
    def __init__(s, d):
        s.d = bytearray(d)
        s.libres = []

    def u(s, a):
        return struct.unpack_from('<I', s.d, a - B)[0]

    def chaine(s, a):
        return bytes(s.d[a - B:s.d.index(b'\0', a - B)])

    def place(s, o):
        """Octets utilisables pour une chaine (zero final compris) : ses zeros de remplissage, jusqu'au prochain multiple de 4."""
        f = s.d.index(b'\0', o)
        while s.d[f] == 0:
            f += 1
        return f // 4 * 4 - o

    def liberer(s, o):
        n = s.place(o)
        s.d[o:o + n] = b'\0' * n
        s.libres.append((n, o))

    def loger(s, textes):
        """{texte: adresse}, chaque texte dans la plus petite place libre suffisante."""
        r = {}
        for t in sorted(set(textes), key=lambda t: (-len(t), t)):
            n, o = min(((n, o) for n, o in s.libres if n > len(t)), default=(0, 0))
            assert n, 'plus de place dans le programme pour %r' % t
            s.libres.remove((n, o))
            s.d[o:o + len(t)] = t
            r[t] = o + B
            reste = (len(t) + 4) // 4 * 4
            if n - reste >= 8:
                s.libres.append((n - reste, o + reste))
        return r

    def lieux(s, noms):
        """noms(script, texte anglais) -> octets francais, exactement ceux du script, sinon la vignette disparait."""
        E = [(a, s.chaine(s.u(a)).decode(), s.u(a + 4)) for a in range(LIEUX, FIN_LIEUX, 16)]
        assert all(re.fullmatch(r't\w+', e[1]) for e in E)
        neuf = [(a + 4, noms(sc, s.chaine(p))) for a, sc, p in E]
        titres = [(CHAPITRES + 4 * i, t.encode()) for i, t in enumerate(TITRES)]
        assert s.chaine(s.u(CHAPITRES)).startswith(b'Prologue')
        vieux = {p - B for _, _, p in E} | {s.u(a) - B for a, _ in titres} | set(REBUT)
        vieux |= {m.start() for m in ERREURS.finditer(s.d)}
        for o in sorted(vieux):
            s.liberer(o)
        ou = s.loger([t for _, t in neuf + titres])
        for a, t in neuf + titres:
            struct.pack_into('<I', s.d, a - B, ou[t])

    def messages(s):
        for o, (avant, t) in MESSAGES.items():
            assert s.d[o:].startswith(avant.encode()), hex(o)
            n, t = s.place(o), t.encode()
            assert len(t) < n, (hex(o), len(t), n)
            s.d[o:o + n] = t.ljust(n, b'\0')

    def poser(s, a, avant, code):
        assert [s.u(a + 4 * k) for k in range(len(avant))] == avant, hex(a)
        struct.pack_into('<%dI' % len(code), s.d, a - B, *code)

    def boutons(s):
        """La croix valide, le rond annule ; boites du systeme et menu Home en francais (langue 2, bouton 1).
        Echange juste apres l'unique lecture de la manette (0x884c0cc). Le code occupe une fonction que rien n'appelle (0x88132d0)."""
        zero, v0, v1, a0, a1, t0, s0, sp, ra = 0, 2, 3, 4, 5, 8, 16, 29, 31
        I = lambda op, rs, rt, im: op << 26 | rs << 21 | rt << 16 | im & 0xffff
        R = lambda rs, rt, rd, sa, fn: rs << 21 | rt << 16 | rd << 11 | sa << 6 | fn
        J = lambda op, a: op << 26 | (a & 0xfffffff) >> 2
        li, lw, sw = (lambda t, n: I(9, zero, t, n)), (lambda t, n, b: I(35, b, t, n)), (lambda t, n, b: I(43, b, t, n))
        jr = R(ra, 0, 0, 0, 8)
        trou, lecture = 0x88132D0, 0x8858E24
        touches = [I(9, sp, sp, -16), sw(ra, 12, sp), sw(a0, 8, sp), J(3, lecture), 0, lw(a0, 8, sp), lw(v1, 4, a0),
                   R(0, v1, t0, 1, 2), R(t0, v1, t0, 0, 0x26), I(12, t0, t0, 0x2000),      # t0 = rond different de croix
                   R(v1, t0, v1, 0, 0x26), R(0, t0, t0, 1, 0), R(v1, t0, v1, 0, 0x26),     # si oui, inverser les deux
                   sw(v1, 4, a0), lw(ra, 12, sp), jr, I(9, sp, sp, 16)]
        sauvegarde = [li(v1, 2), sw(v1, 4, a1), li(v1, 1), J(2, 0x8821A90), sw(v1, 8, a1)]
        message = [li(v0, 2), sw(v0, 4, s0), li(v0, 1), jr, sw(v0, 8, s0)]
        code = touches + sauvegarde + message
        assert len(code) <= 28
        s.poser(trou, [0x27BDFF70, 0x27AD007C], code)
        s.poser(0x884C0CC, [J(3, lecture)], [J(3, trou)])
        a = trou + 4 * len(touches)
        s.poser(0x8821A84, [li(v1, 1), sw(v1, 4, a1), sw(zero, 8, a1)], [J(2, a), 0, 0])
        a += 4 * len(sauvegarde)
        for q in (0x8821ED8, 0x8821FD4):
            s.poser(q, [li(v0, 1), sw(v0, 4, s0), sw(zero, 8, s0)], [J(3, a), 0, 0])
        s.poser(0x884BC34, [li(a0, 1), J(3, 0x8858F94), li(a1, 0)], [li(a0, 2), J(3, 0x8858F94), li(a1, 1)])
