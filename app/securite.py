# -*- coding: utf-8 -*-
"""
Sécurité de DF artisan (Paramètres > Général > Sécurité) :
- un mot de passe, demandé (en option) à l'ouverture du logiciel ;
- un code de récupération, donné une fois à la création du mot de passe, pour en choisir un nouveau s'il est oublié ;
- en option, les sauvegardes et les copies (dossier « sauvegardes », OneDrive, clé USB) chiffrées.

Chiffrement (bibliothèque standard de Python, sans rien à installer) :
- une clé de données de 32 octets, tirée au hasard une fois pour toutes ;
- elle est « emballée » deux fois dans l'en-tête de chaque copie chiffrée : avec le mot de passe et avec le code de
  récupération (clé dérivée par scrypt) : une copie s'ouvre ainsi sur un autre PC avec l'un ou l'autre ;
- contenu chiffré par BLAKE2b avec clé en mode compteur, et authentifié (BLAKE2b avec clé sur l'en-tête et le
  contenu : une copie modifiée ou abîmée est refusée).
"""

import hashlib
import hmac
import json
import os
import secrets
import struct

MAGIC = b"DFARTISAN-CHIFFRE-1\n"
ALPHABET_CODE = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # (sans 0/O, 1/I : pas de confusion en le recopiant)


class ErreurSecurite(Exception):
    pass


# ---------------------------------------------------------------------------
# primitives
# ---------------------------------------------------------------------------
def deriver(secret, sel):
    """Clé de 32 octets à partir d'un mot de passe ou d'un code (scrypt : lent exprès, contre les essais en série)."""
    return hashlib.scrypt(str(secret).encode("utf-8"), salt=sel, n=2**15, r=8, p=1, maxmem=96 * 1024 * 1024, dklen=32)


def _sous_cle(cle, usage):
    return hashlib.blake2b(usage, key=cle, digest_size=32).digest()


def _flux(cle, nonce, n):
    """n octets de flux pseudo-aléatoire : BLAKE2b(clé, nonce || compteur), 64 octets par bloc."""
    blocs = (n + 63) // 64
    b2 = hashlib.blake2b
    return b"".join(b2(nonce + struct.pack("<Q", i), key=cle, digest_size=64).digest() for i in range(blocs))[:n]


def _xor(a, b):
    return (int.from_bytes(a, "little") ^ int.from_bytes(b, "little")).to_bytes(len(a), "little")


def chiffrer_octets(cle, donnees, entete=b""):
    nonce = secrets.token_bytes(16)
    ce = _xor(donnees, _flux(_sous_cle(cle, b"chiffrement"), nonce, len(donnees))) if donnees else b""
    mac = hashlib.blake2b(entete + nonce + ce, key=_sous_cle(cle, b"authentification"), digest_size=32).digest()
    return nonce + ce + mac


def dechiffrer_octets(cle, paquet, entete=b""):
    if len(paquet) < 48:
        raise ErreurSecurite("Fichier chiffré abîmé.")
    nonce, ce, mac = paquet[:16], paquet[16:-32], paquet[-32:]
    attendu = hashlib.blake2b(entete + nonce + ce, key=_sous_cle(cle, b"authentification"), digest_size=32).digest()
    if not hmac.compare_digest(mac, attendu):
        raise ErreurSecurite("Mot de passe incorrect, ou fichier abîmé.")
    return _xor(ce, _flux(_sous_cle(cle, b"chiffrement"), nonce, len(ce))) if ce else b""


# ---------------------------------------------------------------------------
# clé de données emballée par un mot de passe ou un code
# ---------------------------------------------------------------------------
def emballer(cle, secret):
    sel = secrets.token_bytes(16)
    return {"sel": sel.hex(), "k": chiffrer_octets(deriver(secret, sel), cle).hex()}


def deballer(emballage, secret):
    try:
        return dechiffrer_octets(deriver(secret, bytes.fromhex(emballage["sel"])), bytes.fromhex(emballage["k"]))
    except (KeyError, ValueError):
        raise ErreurSecurite("Mot de passe incorrect.")


def nouveau_code():
    """Code de récupération : 6 groupes de 4 caractères (ex. K7QF-2MXP-…)."""
    brut = "".join(secrets.choice(ALPHABET_CODE) for _ in range(24))
    return "-".join(brut[i : i + 4] for i in range(0, 24, 4))


def normaliser_code(code):
    return "".join(ch for ch in str(code or "").upper() if ch in ALPHABET_CODE)


# ---------------------------------------------------------------------------
# fichiers (sauvegardes, copies)
# ---------------------------------------------------------------------------
def est_chiffre(chemin):
    try:
        with open(chemin, "rb") as f:
            return f.read(len(MAGIC)) == MAGIC
    except OSError:
        return False


def chiffrer_fichier(src, dst, cle, emballages):
    """Écrit dst : en-tête (emballages de la clé) puis contenu chiffré de src."""
    with open(src, "rb") as f:
        donnees = f.read()
    entete = json.dumps({"v": 1, "emballages": emballages}, sort_keys=True).encode("utf-8")
    paquet = chiffrer_octets(cle, donnees, MAGIC + entete)
    tmp = dst + ".tmp"
    with open(tmp, "wb") as f:
        f.write(MAGIC + struct.pack("<I", len(entete)) + entete + paquet)
    os.replace(tmp, dst)


def lire_entete(chemin):
    with open(chemin, "rb") as f:
        data = f.read()
    if not data.startswith(MAGIC):
        raise ErreurSecurite("Ce fichier n'est pas chiffré.")
    n = struct.unpack("<I", data[len(MAGIC) : len(MAGIC) + 4])[0]
    entete = data[len(MAGIC) + 4 : len(MAGIC) + 4 + n]
    return json.loads(entete.decode("utf-8")), entete, data[len(MAGIC) + 4 + n :]


def dechiffrer_fichier(chemin, dst, cle=None, secret=None):
    """Déchiffre chemin dans dst, avec la clé de ce PC, ou avec le mot de passe / le code de récupération
    qui valaient au moment de la copie."""
    infos, entete, paquet = lire_entete(chemin)
    cles = []
    if cle:
        cles.append(cle)
    if secret:
        for nom, emb in (infos.get("emballages") or {}).items():
            for s in (secret, normaliser_code(secret)) if nom == "code" else (secret,):
                try:
                    cles.append(deballer(emb, s))
                    break
                except ErreurSecurite:
                    pass
    for k in cles:
        try:
            donnees = dechiffrer_octets(k, paquet, MAGIC + entete)
        except ErreurSecurite:
            continue
        with open(dst, "wb") as f:
            f.write(donnees)
        return True
    raise ErreurSecurite(
        "Cette copie est chiffrée : donnez le mot de passe (ou le code de récupération) qui valait quand elle a été faite."
    )
