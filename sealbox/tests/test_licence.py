"""Tests for sealbox's licence keys: making, reading, and refusing hostile keys."""

from __future__ import annotations

import base64
import unittest
from datetime import date

from sealbox.licence import (
    EPOCH,
    KeyStyle,
    Licence,
    LicenceError,
    lock_signing_key,
    make_key,
    new_signing_key,
    public_key_of,
    read_key,
    unlock_signing_key,
)

STYLE = KeyStyle(prefix="TST1", product="test-app")
OTHER_PRODUCT = KeyStyle(prefix="TST1", product="other-app")
OTHER_PREFIX = KeyStyle(prefix="OTH1", product="test-app")
PRIVATE, PUBLIC = new_signing_key()
LICENCE = Licence("full", 42, date(2026, 12, 10))


class MakeAndReadTests(unittest.TestCase):
    def test_round_trip(self) -> None:
        key = make_key(PRIVATE, LICENCE, STYLE)
        self.assertRegex(key, r"^TST1(-[A-Z2-7]{1,5})+$")
        self.assertLess(len(key), 160)
        self.assertEqual(read_key(PUBLIC, key, STYLE), LICENCE)

    def test_loose_copies_still_read(self) -> None:
        key = make_key(PRIVATE, LICENCE, STYLE)
        messy = "  " + key.lower().replace("-", " ") + "\n"
        self.assertEqual(read_key(PUBLIC, messy, STYLE), LICENCE)
        self.assertEqual(read_key(PUBLIC, key.replace("-", ""), STYLE), LICENCE)

    def test_public_key_of(self) -> None:
        self.assertEqual(public_key_of(PRIVATE), PUBLIC)

    def test_licence_facts_are_checked(self) -> None:
        for edition, serial, issued in [
            ("", 1, EPOCH),
            ("Full", 1, EPOCH),
            ("x" * 17, 1, EPOCH),
            ("full; DROP TABLE", 1, EPOCH),
            ("full", 0, EPOCH),
            ("full", 2**32, EPOCH),
            ("full", 1, date(2025, 12, 31)),
        ]:
            with self.subTest(edition=edition, serial=serial), self.assertRaises(ValueError):
                Licence(edition, serial, issued)

    def test_prefix_is_checked(self) -> None:
        for prefix in ["", "a1", "TOO-LONG", "ABCDEFGHI"]:
            with self.subTest(prefix=prefix), self.assertRaises(ValueError):
                KeyStyle(prefix=prefix, product="x")


class HostileKeyTests(unittest.TestCase):
    def assert_refused(self, text: object, style: KeyStyle = STYLE) -> None:
        with self.assertRaises(LicenceError):
            read_key(PUBLIC, text, style)

    def test_not_text_or_too_long(self) -> None:
        for text in [None, 42, b"TST1-AAAA", ["TST1"], "TST1-" + "A" * 500]:
            with self.subTest(text=repr(text)[:20]):
                self.assert_refused(text)

    def test_wrong_shape(self) -> None:
        for text in ["", "TST1", "TST1-", "hello", "TST1-!!!!!", "TST1-AAAAA", "TST1-1890"]:
            with self.subTest(text=text):
                self.assert_refused(text)

    def test_for_another_app_or_product(self) -> None:
        key = make_key(PRIVATE, LICENCE, STYLE)
        self.assert_refused(key, OTHER_PRODUCT)
        self.assert_refused(key, OTHER_PREFIX)
        self.assert_refused(make_key(PRIVATE, LICENCE, OTHER_PRODUCT))

    def test_signed_by_someone_else(self) -> None:
        forger, _ = new_signing_key()
        self.assert_refused(make_key(forger, LICENCE, STYLE))

    def test_every_changed_character_is_refused(self) -> None:
        key = make_key(PRIVATE, LICENCE, STYLE)
        for at, char in enumerate(key):
            if char in "-" or at < len(STYLE.prefix):
                continue
            swapped = "B" if char != "B" else "C"
            with self.subTest(at=at):
                self.assert_refused(key[:at] + swapped + key[at + 1 :])

    def test_cut_short(self) -> None:
        key = make_key(PRIVATE, LICENCE, STYLE)
        for length in [len(key) - 1, len(key) - 6, len(key) // 2]:
            with self.subTest(length=length):
                self.assert_refused(key[:length])

    def test_signed_newer_version_is_refused_with_a_reason(self) -> None:
        key = make_key(PRIVATE, LICENCE, STYLE)
        raw = bytearray(base64.b32decode(_body(key) + "=" * (-len(_body(key)) % 8)))
        raw[0] = 2  # a newer version byte, so the signature no longer matches either
        forged = "TST1-" + base64.b32encode(bytes(raw)).decode().rstrip("=")
        self.assert_refused(forged)


class SigningKeyFileTests(unittest.TestCase):
    def test_lock_and_unlock(self) -> None:
        locked = lock_signing_key(PRIVATE, "a long password")
        self.assertNotIn(PRIVATE, locked)
        self.assertEqual(unlock_signing_key(locked, "a long password"), PRIVATE)

    def test_wrong_password_or_damaged(self) -> None:
        locked = lock_signing_key(PRIVATE, "a long password")
        for blob, password in [
            (locked, "wrong"),
            (locked, ""),
            (locked[:-40], "a long password"),
            (b"not a key", "a long password"),
        ]:
            with self.subTest(password=password), self.assertRaises(LicenceError):
                unlock_signing_key(blob, password)

    def test_needs_a_password(self) -> None:
        with self.assertRaises(ValueError):
            lock_signing_key(PRIVATE, "")


def _body(key: str) -> str:
    """Return a key's base32, without its prefix or dashes."""
    return key.replace("-", "")[len(STYLE.prefix) :]


if __name__ == "__main__":
    unittest.main()
