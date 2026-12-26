"""Dit quels caracteres existent dans une police PSP (.PGF).

python -X utf8 outils/pgf.py travail/font/JAP8.PGF "éèêœ"
"""
import struct, sys


class PGF:
    def __init__(s, d):
        assert d[4:8] == b'PGF0'
        s.d = d
        p = struct.unpack_from('<H', d, 2)[0]
        s.nmap, s.nptr, s.bmap, s.bptr = struct.unpack_from('<4I', d, 0x10)
        s.premier, s.dernier = struct.unpack_from('<2H', d, 0xB6)
        nb = d[0x102:0x106]                                  # dimensions, decalages x et y, avances
        p += 8 * sum(nb[:3])
        s.avances = [struct.unpack_from('<i', d, p + 8 * i)[0] / 64 for i in range(nb[3])]
        p += 8 * nb[3]
        nomb, bomb = struct.unpack_from('<2I', d, 0x16C)
        p += (nomb * bomb + 31) // 32 * 4
        n = (s.nmap * s.bmap + 31) // 32 * 4
        s.bits = d[p:p + n]
        p += n
        s.ptrs = d[p:p + (s.nptr * s.bptr + 31) // 32 * 4]
        s.dessins = d[p + len(s.ptrs):]

    @staticmethod
    def _bits(b, q, n):
        return int.from_bytes(b[q // 8:q // 8 + n // 8 + 2], 'little') >> q % 8 & (1 << n) - 1

    def _avance(s, c):
        """Ou se trouve l'avance : (position en bits dans les dessins, vrai si c'est un numero de table)."""
        g = s.numero(c)
        q = s._bits(s.ptrs, g * s.bptr, s.bptr) * 4 * 8 + 14 + 7 * 4   # taille, l, h, gauche, haut
        f = s._bits(s.dessins, q, 6)
        q += 6 + 7 + 9                                                 # drapeaux, ombre
        for bit in (4, 8, 16):
            q += 8 if f & bit else 64
        return q, bool(f & 32)

    def avance(s, c):
        """Largeur d'avance du caractere, en points de l'ecran."""
        q, table = s._avance(c)
        return s.avances[s._bits(s.dessins, q, 8)] if table else s._bits(s.dessins, q, 32) / 64

    def changer_avance(s, c, largeur):
        """Police modifiee : seul le numero de largeur de ce caractere change (meme taille de fichier)."""
        q, table = s._avance(c)
        assert table
        n = min(range(len(s.avances)), key=lambda i: abs(s.avances[i] - largeur))
        d = bytearray(s.d)
        o = len(d) - len(s.dessins) + q // 8
        v = int.from_bytes(d[o:o + 2], 'little')
        v = v & ~(255 << q % 8) | n << q % 8
        d[o:o + 2] = v.to_bytes(2, 'little')
        return bytes(d)

    def numero(s, c):
        """Numero du dessin, ou None si le caractere manque."""
        i = ord(c) - s.premier
        if not 0 <= i < s.nmap:
            return None
        g = s._bits(s.bits, i * s.bmap, s.bmap)
        return g if g < s.nptr else None


if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    p = PGF(open(sys.argv[1], 'rb').read())
    for c in sys.argv[2]:
        print(c, 'U+%04X' % ord(c), p.numero(c), p.numero(c) is not None and p.avance(c))
