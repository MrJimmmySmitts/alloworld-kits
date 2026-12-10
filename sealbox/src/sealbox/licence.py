"""Licence keys an app checks offline: a few facts signed with Ed25519.

The seller keeps a private signing key; the app ships only the public half, so it
can tell a real key from a made-up one without a server, but can't make keys.

A key is text: the app's prefix, then the signed facts and the signature in
base32, in groups of five (``NGU1-AEBAG-...``). The facts are packed small:
a version byte, a serial number (4 bytes), the day issued (2 bytes, counted from
:data:`EPOCH`) and the edition's name. The signature covers the prefix and the
product too, so a key for one app or product never opens another.

Keys are typed or pasted by people and synced between devices, so
:func:`read_key` treats the text as hostile: it checks the size and shape first
and refuses anything else with a reason (:class:`LicenceError`).
"""

from __future__ import annotations

import base64
import binascii
import re
import struct
from dataclasses import dataclass
from datetime import date, timedelta

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)

EPOCH = date(2026, 1, 1)
"""Day 0 for the day a key was issued."""

KEY_VERSION = 1
SIGNATURE_SIZE = 64
MAX_KEY_TEXT = 400
"""Longer text is refused before any decoding (a real key is about 130 characters)."""
MAX_EDITION = 16
MAX_SERIAL = 2**32 - 1
_FACTS = struct.Struct(">BIH")  # version, serial, day issued
_EDITION = re.compile(r"[a-z][a-z0-9-]*\Z")
_GROUP = 5


class LicenceError(ValueError):
    """A licence key is wrong: not a key, damaged, for something else, or not genuine."""


@dataclass(frozen=True)
class KeyStyle:
    """An app's licence keys: the prefix they start with and the product they're for.

    Choose these once and never change them: keys made under one style only open
    under the same one.
    """

    prefix: str  # what a key starts with, such as "NGU1" (letters and digits)
    product: str  # bound into the signature, such as "number-go-up"

    def __post_init__(self) -> None:
        """Refuse a prefix a key couldn't carry."""
        if not re.fullmatch(r"[A-Z0-9]{2,8}", self.prefix):
            raise ValueError("A key prefix is 2 to 8 capital letters or digits.")


@dataclass(frozen=True)
class Licence:
    """What a key says: its edition, its serial number and the day it was issued."""

    edition: str
    serial: int
    issued: date

    def __post_init__(self) -> None:
        """Refuse facts a key can't carry."""
        if not (len(self.edition) <= MAX_EDITION and _EDITION.match(self.edition)):
            raise ValueError("An edition is up to 16 lowercase letters, digits or dashes.")
        if not 0 < self.serial <= MAX_SERIAL:
            raise ValueError("A serial number is from 1 to 4294967295.")
        if not 0 <= (self.issued - EPOCH).days < 2**16:
            raise ValueError(f"A key can't be issued before {EPOCH.isoformat()}.")


def new_signing_key() -> tuple[bytes, bytes]:
    """Return a new ``(private, public)`` Ed25519 key pair, 32 raw bytes each."""
    private = Ed25519PrivateKey.generate()
    return _raw_private(private), _raw_public(private.public_key())


def public_key_of(private: bytes) -> bytes:
    """Return the public half of the raw private key ``private``."""
    return _raw_public(_private(private).public_key())


def lock_signing_key(private: bytes, password: str) -> bytes:
    """Return the raw private key ``private`` sealed under ``password`` (PKCS #8 PEM)."""
    if not password:
        raise ValueError("A signing key needs a password.")
    return _private(private).private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.BestAvailableEncryption(password.encode("utf-8")),
    )


def unlock_signing_key(locked: bytes, password: str) -> bytes:
    """Return the raw private key from :func:`lock_signing_key`'s output.

    Raises:
        LicenceError: The password is wrong, or it isn't a locked Ed25519 key.
    """
    try:
        key = serialization.load_pem_private_key(locked, password.encode("utf-8"))
    except (ValueError, TypeError) as error:
        raise LicenceError("The password is wrong, or this isn't a signing key.") from error
    if not isinstance(key, Ed25519PrivateKey):
        raise LicenceError("This isn't an Ed25519 signing key.")
    return _raw_private(key)


def make_key(private: bytes, licence: Licence, style: KeyStyle) -> str:
    """Return the licence key for ``licence``, signed with the raw private key ``private``."""
    facts = _pack(licence)
    signature = _private(private).sign(_signed(style, facts))
    text = base64.b32encode(facts + signature).decode("ascii").rstrip("=")
    groups = [text[at : at + _GROUP] for at in range(0, len(text), _GROUP)]
    return "-".join([style.prefix, *groups])


def read_key(public: bytes, text: object, style: KeyStyle) -> Licence:
    """Return what the key ``text`` says, if it's genuine and for ``style``.

    Spaces, dashes and lowercase letters are forgiven, so a key copied loosely
    still reads.

    Raises:
        LicenceError: With a reason a person can act on.
    """
    if not isinstance(text, str) or len(text) > MAX_KEY_TEXT:
        raise LicenceError("That isn't a licence key.")
    compact = re.sub(r"[\s-]+", "", text).upper()
    if not compact.startswith(style.prefix):
        raise LicenceError(f"That isn't a licence key for this app (they start {style.prefix}-).")
    body = compact[len(style.prefix) :]
    try:
        raw = base64.b32decode(body + "=" * (-len(body) % 8))
    except (binascii.Error, ValueError) as error:
        raise LicenceError("That key is damaged: check it was copied in full.") from error
    if len(raw) < _FACTS.size + 1 + SIGNATURE_SIZE:
        raise LicenceError("That key is damaged: check it was copied in full.")
    facts, signature = raw[:-SIGNATURE_SIZE], raw[-SIGNATURE_SIZE:]
    try:
        _public(public).verify(signature, _signed(style, facts))
    except InvalidSignature as error:
        raise LicenceError("That key isn't genuine, or it was copied wrongly.") from error
    return _unpack(facts)


def _signed(style: KeyStyle, facts: bytes) -> bytes:
    """Return the bytes a key's signature covers."""
    label = b"\x00".join([b"licence", style.prefix.encode(), style.product.encode()])
    return label + b"\x00" + facts


def _pack(licence: Licence) -> bytes:
    """Return ``licence``'s facts packed small."""
    day = (licence.issued - EPOCH).days
    return _FACTS.pack(KEY_VERSION, licence.serial, day) + licence.edition.encode("ascii")


def _unpack(facts: bytes) -> Licence:
    """Return the licence in signed ``facts`` (newer key versions are refused)."""
    version, serial, day = _FACTS.unpack_from(facts)
    if version != KEY_VERSION:
        raise LicenceError("That key is for a newer version of the app: update it first.")
    try:
        edition = facts[_FACTS.size :].decode("ascii")
        return Licence(edition, serial, EPOCH + timedelta(days=day))
    except (UnicodeDecodeError, ValueError) as error:
        raise LicenceError("That key can't be read by this version of the app.") from error


def _private(raw: bytes) -> Ed25519PrivateKey:
    """Return the Ed25519 private key with the 32 raw bytes ``raw``."""
    return Ed25519PrivateKey.from_private_bytes(raw)


def _public(raw: bytes) -> Ed25519PublicKey:
    """Return the Ed25519 public key with the 32 raw bytes ``raw``."""
    return Ed25519PublicKey.from_public_bytes(raw)


def _raw_private(key: Ed25519PrivateKey) -> bytes:
    """Return ``key``'s 32 raw bytes."""
    return key.private_bytes(
        serialization.Encoding.Raw,
        serialization.PrivateFormat.Raw,
        serialization.NoEncryption(),
    )


def _raw_public(key: Ed25519PublicKey) -> bytes:
    """Return ``key``'s 32 raw bytes."""
    return key.public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
