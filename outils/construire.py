"""Construit une ISO a partir de l'ISO de base et de fichiers modifies. L'ISO de base n'est jamais modifiee.

Fonctions : archive(d, nouveaux), remplacer(iso, chemin, contenu), lire_iso(chemin), ecrire_iso(b, sortie).
"""
import os, struct, sys, zlib
ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import thfs

BASE = 'original/gfos.II.eng.v1.02.iso'     # ISO japonaise + patch anglais 1.02
CRC_BASE = 0xC7944E4E
JAPON = 'original/ULJM-05477.iso'
CRC_JAPON = 0xD4AA9284
S = 2048


def archive(d, nouveaux):
    """THFS refaite, nouveaux = {nom: contenu}. Les fichiers inchanges sont recopies tels quels, l'alignement garde."""
    T = thfs.table(d)
    absents = set(nouveaux) - {e[1] for e in T}
    assert not absents, absents
    al = S if all(e[2] % S == 0 for e in T) else 1
    pos = 16 + 64 * len(T)
    ent, corps = [], b''
    morceaux = []
    for e in T:
        saut = -pos % al
        pos += saut
        b, n = d[e[2]:e[2] + e[3]], e[5]
        if e[1] in nouveaux and nouveaux[e[1]] != thfs.contenu(d, e):
            n = len(nouveaux[e[1]])
            b = zlib.compress(nouveaux[e[1]], 9) if e[4] else nouveaux[e[1]]
        ent.append(e[0] + e[1].encode('latin1').ljust(40, b'\0') + struct.pack('<4I', pos, len(b), e[4], n))
        morceaux += [b'\0' * saut, b]
        pos += len(b)
    fin = -pos % al
    return b'THFS' + struct.pack('<3I', pos + fin, len(T), 0) + b''.join(ent) + b''.join(morceaux) + b'\0' * fin


def entree(b, chemin):
    """Position dans l'ISO de l'entree de repertoire du fichier."""
    u = lambda o: struct.unpack_from('<I', b, o)[0]
    sect, taille = u(16 * S + 158), u(16 * S + 166)
    for part in chemin.strip('/').split('/'):
        o, fin = sect * S, sect * S + taille
        while o < fin:
            k = b[o]
            if not k:
                o = (o // S + 1) * S
                continue
            if b[o + 33:o + 33 + b[o + 32]].split(b';')[0].decode('latin1') == part:
                break
            o += k
        else:
            raise KeyError(chemin)
        sect, taille = u(o + 2), u(o + 10)
    return o


def fichier(b, chemin):
    o = entree(b, chemin)
    sect, taille = struct.unpack_from('<I', b, o + 2)[0], struct.unpack_from('<I', b, o + 10)[0]
    return bytes(b[sect * S:sect * S + taille])


def remplacer(b, chemin, contenu):
    """Sur place si le fichier tient dans ses secteurs, sinon a la fin de l'ISO."""
    o = entree(b, chemin)
    sect, taille = struct.unpack_from('<I', b, o + 2)[0], struct.unpack_from('<I', b, o + 10)[0]
    place = (taille + S - 1) // S * S
    if len(contenu) > place:
        b.extend(b'\0' * (-len(b) % S))
        sect = len(b) // S
        b.extend(contenu + b'\0' * (-len(contenu) % S))
        n = len(b) // S
        b[16 * S + 80:16 * S + 88] = struct.pack('<I', n) + struct.pack('>I', n)
    else:
        b[sect * S:sect * S + place] = contenu.ljust(place, b'\0')
    for q, v in ((o + 2, sect), (o + 10, len(contenu))):
        b[q:q + 8] = struct.pack('<I', v) + struct.pack('>I', v)


def lire_iso(chemin=BASE):
    b = bytearray(open(chemin, 'rb').read())
    if chemin == BASE:
        assert zlib.crc32(b) == CRC_BASE, "ce n'est pas l'ISO de base attendue"
    if chemin == JAPON:
        assert zlib.crc32(b) == CRC_JAPON, "ce n'est pas l'ISO japonaise attendue"
    return b


def ecrire_iso(b, sortie):
    assert os.path.abspath(sortie) != os.path.abspath(BASE)
    open(sortie + '.partiel', 'wb').write(b)
    os.replace(sortie + '.partiel', sortie)
