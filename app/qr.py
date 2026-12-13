"""QR code (norme ISO/IEC 18004), sans bibliothèque : texte court (mode octets, correction M, versions 1 à 10).

    qr.matrice("http://192.168.1.20:8765/")  → liste de lignes de booléens (True = module noir)
    qr.svg("http://192.168.1.20:8765/")      → image SVG (avec la marge blanche de 4 modules)

Sert à la fenêtre « Accès depuis une tablette » : la tablette lit l'adresse avec son appareil photo.
D'après la description publique de la norme (et l'implémentation de référence de Project Nayuki, MIT).
"""

# correction d'erreur M : (codes de correction par bloc, [(nombre de blocs, octets de données par bloc), …])
_BLOCS_M = {
    1: (10, [(1, 16)]),
    2: (16, [(1, 28)]),
    3: (26, [(1, 44)]),
    4: (18, [(2, 32)]),
    5: (24, [(2, 43)]),
    6: (16, [(4, 27)]),
    7: (18, [(4, 31)]),
    8: (22, [(2, 38), (2, 39)]),
    9: (22, [(3, 36), (2, 37)]),
    10: (26, [(4, 43), (1, 44)]),
}
_ALIGNEMENT = {
    1: [],
    2: [6, 18],
    3: [6, 22],
    4: [6, 26],
    5: [6, 30],
    6: [6, 34],
    7: [6, 22, 38],
    8: [6, 24, 42],
    9: [6, 26, 46],
    10: [6, 28, 50],
}
_RESTE = {1: 0, 2: 7, 3: 7, 4: 7, 5: 7, 6: 7, 7: 0, 8: 0, 9: 0, 10: 0}

# corps de Galois GF(256), polynôme 0x11D
_EXP = [0] * 512
_LOG = [0] * 256
_v = 1
for _i in range(255):
    _EXP[_i] = _v
    _LOG[_v] = _i
    _v <<= 1
    if _v & 0x100:
        _v ^= 0x11D
for _i in range(255, 512):
    _EXP[_i] = _EXP[_i - 255]


def _mul(a, b):
    return 0 if a == 0 or b == 0 else _EXP[_LOG[a] + _LOG[b]]


def _reed_solomon(donnees, n):
    gen = [1]
    for i in range(n):  # produit des (x - α^i)
        g2 = [0] * (len(gen) + 1)
        for j, c in enumerate(gen):
            g2[j] ^= c
            g2[j + 1] ^= _mul(c, _EXP[i])
        gen = g2
    reste = [0] * n
    for o in donnees:
        f = o ^ reste[0]
        reste = reste[1:] + [0]
        for j in range(n):
            reste[j] ^= _mul(gen[j + 1], f)
    return reste


def _codes(texte):
    octets = texte.encode("utf-8")
    for version in range(1, 11):
        ec, blocs = _BLOCS_M[version]
        capacite = sum(nb * taille for nb, taille in blocs)
        nbits_long = 8 if version < 10 else 16
        if 4 + nbits_long + 8 * len(octets) <= capacite * 8:
            break
    else:
        raise ValueError("texte trop long pour le QR code")
    bits = [0, 1, 0, 0] + [(len(octets) >> i) & 1 for i in range(nbits_long - 1, -1, -1)]
    for o in octets:
        bits += [(o >> i) & 1 for i in range(7, -1, -1)]
    bits += [0] * min(4, capacite * 8 - len(bits))
    bits += [0] * (-len(bits) % 8)
    donnees = [int("".join(map(str, bits[i : i + 8])), 2) for i in range(0, len(bits), 8)]
    pad = 0xEC
    while len(donnees) < capacite:
        donnees.append(pad)
        pad ^= 0xEC ^ 0x11
    # blocs, correction, entrelacement
    morceaux, k = [], 0
    for nb, taille in blocs:
        for _ in range(nb):
            morceaux.append(donnees[k : k + taille])
            k += taille
    corrections = [_reed_solomon(m, ec) for m in morceaux]
    sortie = []
    for i in range(max(len(m) for m in morceaux)):
        sortie += [m[i] for m in morceaux if i < len(m)]
    for i in range(ec):
        sortie += [c[i] for c in corrections]
    return version, sortie


def _masque(n, x, y):
    return [
        (x + y) % 2 == 0,
        y % 2 == 0,
        x % 3 == 0,
        (x + y) % 3 == 0,
        (x // 3 + y // 2) % 2 == 0,
        x * y % 2 + x * y % 3 == 0,
        (x * y % 2 + x * y % 3) % 2 == 0,
        ((x + y) % 2 + x * y % 3) % 2 == 0,
    ][n]


def _penalite(m):
    n, p = len(m), 0
    lignes = m + [list(c) for c in zip(*m)]
    for ligne in lignes:  # suites de 5 modules ou plus de même couleur
        suite = 1
        for i in range(1, n):
            if ligne[i] == ligne[i - 1]:
                suite += 1
            else:
                if suite >= 5:
                    p += suite - 2
                suite = 1
        if suite >= 5:
            p += suite - 2
        s = "".join("1" if v else "0" for v in ligne)  # motifs qui ressemblent aux repères
        p += 40 * (s.count("10111010000") + s.count("00001011101"))
    for y in range(n - 1):  # carrés 2×2 d'une couleur
        for x in range(n - 1):
            if m[y][x] == m[y][x + 1] == m[y + 1][x] == m[y + 1][x + 1]:
                p += 3
    noirs = sum(sum(1 for v in l if v) for l in m)
    p += 10 * (abs(noirs * 20 - n * n * 10) // (n * n))
    return p


def matrice(texte):
    version, codes = _codes(texte)
    n = 17 + 4 * version
    mod = [[False] * n for _ in range(n)]
    fonction = [[False] * n for _ in range(n)]

    def poser(x, y, noir):
        mod[y][x] = noir
        fonction[y][x] = True

    for i in range(n):  # lignes de synchronisation
        poser(6, i, i % 2 == 0)
        poser(i, 6, i % 2 == 0)
    for cx, cy in ((3, 3), (n - 4, 3), (3, n - 4)):  # repères des coins (et leur bordure blanche)
        for dy in range(-4, 5):
            for dx in range(-4, 5):
                x, y = cx + dx, cy + dy
                if 0 <= x < n and 0 <= y < n:
                    poser(x, y, max(abs(dx), abs(dy)) not in (2, 4))
    pos = _ALIGNEMENT[version]
    for i, ax in enumerate(pos):  # motifs d'alignement
        for j, ay in enumerate(pos):
            if (i == 0 and j == 0) or (i == 0 and j == len(pos) - 1) or (i == len(pos) - 1 and j == 0):
                continue
            for dy in range(-2, 3):
                for dx in range(-2, 3):
                    poser(ax + dx, ay + dy, max(abs(dx), abs(dy)) != 1)

    def format_(masque):
        donnee = (0 << 3) | masque  # correction M = 00
        reste = donnee
        for _ in range(10):
            reste = (reste << 1) ^ ((reste >> 9) * 0x537)
        bits = ((donnee << 10) | reste) ^ 0x5412
        b = lambda i: (bits >> i) & 1 == 1
        for i in range(6):
            poser(8, i, b(i))
        poser(8, 7, b(6))
        poser(8, 8, b(7))
        poser(7, 8, b(8))
        for i in range(9, 15):
            poser(14 - i, 8, b(i))
        for i in range(8):
            poser(n - 1 - i, 8, b(i))
        for i in range(8, 15):
            poser(8, n - 15 + i, b(i))
        poser(8, n - 8, True)  # module toujours noir

    format_(0)  # (réserve la place)
    if version >= 7:
        reste = version
        for _ in range(12):
            reste = (reste << 1) ^ ((reste >> 11) * 0x1F25)
        bits = (version << 12) | reste
        for i in range(18):
            noir = (bits >> i) & 1 == 1
            a, b = n - 11 + i % 3, i // 3
            poser(a, b, noir)
            poser(b, a, noir)
    # données, en zigzag de deux colonnes depuis le coin en bas à droite
    i, total = 0, len(codes) * 8
    droite = n - 1
    while droite >= 1:
        if droite == 6:
            droite = 5
        for vert in range(n):
            for j in range(2):
                x = droite - j
                y = n - 1 - vert if ((droite + 1) & 2) == 0 else vert
                if not fonction[y][x] and i < total:
                    mod[y][x] = (codes[i >> 3] >> (7 - (i & 7))) & 1 == 1
                    i += 1
        droite -= 2
    # masque : celui qui donne la meilleure image
    meilleur = None
    for k in range(8):
        essai = [[mod[y][x] ^ (not fonction[y][x] and _masque(k, x, y)) for x in range(n)] for y in range(n)]
        sauve = [l[:] for l in mod]
        mod[:] = essai
        format_(k)
        pen = _penalite(mod)
        if meilleur is None or pen < meilleur[0]:
            meilleur = (pen, [l[:] for l in mod])
        mod[:] = sauve
    return meilleur[1]


def svg(texte, taille_module=6):
    m = matrice(texte)
    n, marge = len(m), 4
    cote = (n + 2 * marge) * taille_module
    chemin = "".join("M%d %dh1v1h-1z" % (x + marge, y + marge) for y in range(n) for x in range(n) if m[y][x])
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" shape-rendering="crispEdges">'
        '<rect width="100%%" height="100%%" fill="#fff"/><path d="%s" fill="#000"/></svg>'
    ) % (cote, cote, n + 2 * marge, n + 2 * marge, chemin)
