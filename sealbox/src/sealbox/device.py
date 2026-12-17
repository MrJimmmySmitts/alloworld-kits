"""Secrets kept on one device, protected by its operating system.

An app that lets someone skip typing their password ("Remember me") has to keep
the unlocked key somewhere. This module never keeps it in plain: it hands it to
the operating system, which ties it to the person's own account on this device.

* :class:`WindowsDeviceKeys` - Windows' Data Protection API (DPAPI): a file only
  the same Windows account on the same computer can turn back into the secret.
* :class:`KeyringDeviceKeys` - through the ``keyring`` package (the ``keyring``
  extra): the Secret Service (GNOME Keyring, KWallet) on Linux, the login Keychain
  on macOS.
* :func:`device_keys` - the one this device has, or ``None`` when nothing here
  protects secrets (then an app shouldn't offer to remember anything).

Each implements :class:`DeviceKeys`, so an app can give its own (the phone's
Keystore through its toolkit, or a fake in tests). What comes back is treated as
hostile: a damaged, foreign or oversized secret raises :class:`DeviceKeyError`.
"""

from __future__ import annotations

import base64
import binascii
import ctypes
import re
import sys
from pathlib import Path
from typing import Protocol

MAX_SECRET = 1024
"""The largest secret kept, in bytes (a key is 32); anything larger is refused."""
_MAX_BLOB = 8 * MAX_SECRET  # DPAPI adds a header; anything near this is not ours
_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}\Z")
_SUFFIX = ".dpapi"


class DeviceKeyError(Exception):
    """A kept secret can't be used: damaged, from another account or device, or too big."""


class DeviceKeys(Protocol):
    """Where a device keeps secrets, by name (see :func:`check_name`)."""

    def save(self, name: str, secret: bytes) -> None:
        """Keep ``secret`` under ``name``, replacing any secret kept there."""

    def load(self, name: str) -> bytes | None:
        """Return the secret kept under ``name``, or ``None`` if there isn't one.

        Raises:
            DeviceKeyError: The kept secret can't be used.
        """

    def forget(self, name: str) -> None:
        """Remove the secret kept under ``name``, if there is one."""


def check_name(name: str) -> str:
    """Return ``name`` if it can name a secret, else raise :class:`ValueError`.

    A name is a letter or digit, then up to 63 letters, digits, ``_``, ``.`` or ``-``,
    so it never leaves a folder or names a hidden file.
    """
    if not isinstance(name, str) or not _NAME.fullmatch(name):
        raise ValueError("That can't name a secret (see check_name).")
    return name


def check_secret(secret: bytes) -> bytes:
    """Return ``secret`` if it can be kept, else raise :class:`ValueError`."""
    if not isinstance(secret, bytes) or not 0 < len(secret) <= MAX_SECRET:
        raise ValueError(f"A secret is 1 to {MAX_SECRET} bytes.")
    return secret


class WindowsDeviceKeys:
    """Secrets in files in ``folder``, each sealed by Windows (DPAPI) to this account.

    The ``purpose`` and the name are bound in as DPAPI's extra entropy, so a file
    moved to another name, or read by another app using this module, won't open.
    """

    def __init__(self, folder: Path, purpose: str) -> None:
        """Keep secrets in ``folder``, bound to ``purpose`` (an app's own words)."""
        self.folder = folder
        self._purpose = purpose

    def save(self, name: str, secret: bytes) -> None:
        """Seal ``secret`` with DPAPI and write it to ``name``'s file."""
        blob = _protect(check_secret(secret), self._entropy(name))
        self.folder.mkdir(parents=True, exist_ok=True)
        path = self._path(name)
        temporary = path.with_name(path.name + ".tmp")
        temporary.write_bytes(blob)
        temporary.replace(path)

    def load(self, name: str) -> bytes | None:
        """Read and unseal ``name``'s file (``None`` if there's none)."""
        path = self._path(name)
        try:
            with path.open("rb") as file:
                blob = file.read(_MAX_BLOB + 1)
        except FileNotFoundError:
            return None
        except OSError as error:
            raise DeviceKeyError(f"The kept secret couldn't be read: {error}") from error
        if not blob or len(blob) > _MAX_BLOB:
            raise DeviceKeyError("The kept secret is the wrong size.")
        secret = _unprotect(blob, self._entropy(name))
        if not 0 < len(secret) <= MAX_SECRET:
            raise DeviceKeyError("The kept secret is the wrong size.")
        return secret

    def forget(self, name: str) -> None:
        """Delete ``name``'s file."""
        self._path(name).unlink(missing_ok=True)

    def _path(self, name: str) -> Path:
        return self.folder / (check_name(name) + _SUFFIX)

    def _entropy(self, name: str) -> bytes:
        return f"{self._purpose}\n{check_name(name)}".encode()


class KeyringDeviceKeys:
    """Secrets in the desktop's keyring (Secret Service, or macOS's Keychain), as ``service``'s.

    Needs the ``keyring`` package (``sealbox[keyring]``).
    """

    def __init__(self, service: str) -> None:
        """Keep secrets in the keyring under ``service`` (an app's own name)."""
        self._service = service

    def save(self, name: str, secret: bytes) -> None:
        """Store ``secret`` (base64) under ``name``."""
        import keyring  # noqa: PLC0415 - optional: only where the keyring is used

        text = base64.b64encode(check_secret(secret)).decode("ascii")
        keyring.set_password(self._service, check_name(name), text)

    def load(self, name: str) -> bytes | None:
        """Return the secret stored under ``name`` (``None`` if there's none)."""
        import keyring  # noqa: PLC0415 - optional: only where the keyring is used
        from keyring.errors import KeyringError  # noqa: PLC0415 - as above

        try:
            text = keyring.get_password(self._service, check_name(name))
        except KeyringError as error:
            raise DeviceKeyError(f"The keyring couldn't be read: {error}") from error
        if text is None:
            return None
        if not isinstance(text, str) or len(text) > 2 * MAX_SECRET:
            raise DeviceKeyError("The kept secret is the wrong size.")
        try:
            secret = base64.b64decode(text.encode("ascii"), validate=True)
        except (UnicodeEncodeError, binascii.Error) as error:
            raise DeviceKeyError("The kept secret is damaged.") from error
        if not 0 < len(secret) <= MAX_SECRET:
            raise DeviceKeyError("The kept secret is the wrong size.")
        return secret

    def forget(self, name: str) -> None:
        """Remove ``name``'s secret from the keyring."""
        import keyring  # noqa: PLC0415 - optional: only where the keyring is used
        from keyring.errors import KeyringError, PasswordDeleteError  # noqa: PLC0415 - as above

        try:
            keyring.delete_password(self._service, check_name(name))
        except PasswordDeleteError:
            return  # there was none
        except KeyringError as error:
            raise DeviceKeyError(f"The keyring couldn't be changed: {error}") from error


def device_keys(folder: Path, purpose: str) -> DeviceKeys | None:
    """Return where this device keeps secrets, or ``None`` if nothing here protects them.

    Windows uses DPAPI files in ``folder``; Linux the Secret Service and macOS the
    login Keychain, when the ``keyring`` package is installed and finds one (a
    keyring that would keep secrets in plain, or none at all, counts as nothing).
    """
    if sys.platform == "win32":
        return WindowsDeviceKeys(folder, purpose)
    on_keyring_system = sys.platform.startswith("linux") or sys.platform == "darwin"
    if on_keyring_system and _secure_keyring():
        return KeyringDeviceKeys(purpose)
    return None


def _secure_keyring() -> bool:
    """Return whether ``keyring`` is installed and backed by a real secret store."""
    try:
        import keyring  # noqa: PLC0415 - optional
    except ImportError:
        return False
    backend = keyring.get_keyring()
    module = type(backend).__module__
    if module.startswith(("keyring.backends.fail", "keyring.backends.null", "keyrings.alt")):
        return False
    return float(getattr(backend, "priority", 0)) >= 1


# ----- DPAPI (Windows) -----


class _Blob(ctypes.Structure):
    """DPAPI's DATA_BLOB."""

    _fields_ = (("size", ctypes.c_uint32), ("data", ctypes.POINTER(ctypes.c_char)))


_UI_FORBIDDEN = 0x1  # CRYPTPROTECT_UI_FORBIDDEN: never show a prompt


def _blob(data: bytes) -> tuple[_Blob, ctypes.Array[ctypes.c_char]]:
    buffer = ctypes.create_string_buffer(data, len(data))
    return _Blob(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_char))), buffer


def _protect(secret: bytes, entropy: bytes) -> bytes:
    return _dpapi("CryptProtectData", secret, entropy)


def _unprotect(blob: bytes, entropy: bytes) -> bytes:
    try:
        return _dpapi("CryptUnprotectData", blob, entropy)
    except OSError as error:
        raise DeviceKeyError(
            "The kept secret is damaged, or was kept by another account or computer."
        ) from error


def _dpapi(function: str, data: bytes, entropy: bytes) -> bytes:
    """Run DPAPI's ``function`` over ``data`` with ``entropy``; ``OSError`` if it fails."""
    if sys.platform != "win32":
        raise DeviceKeyError("DPAPI is only on Windows.")
    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.LocalFree.argtypes = (ctypes.c_void_p,)
    given, given_buffer = _blob(data)
    extra, extra_buffer = _blob(entropy)
    out = _Blob()
    ok = getattr(crypt32, function)(
        ctypes.byref(given),
        None,
        ctypes.byref(extra),
        None,
        None,
        _UI_FORBIDDEN,
        ctypes.byref(out),
    )
    del given_buffer, extra_buffer
    if not ok:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        return ctypes.string_at(out.data, out.size)
    finally:
        kernel32.LocalFree(ctypes.cast(out.data, ctypes.c_void_p))
