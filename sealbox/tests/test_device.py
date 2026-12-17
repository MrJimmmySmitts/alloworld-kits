"""Tests for sealbox.device: secrets kept by the operating system, and hostile ones refused."""

from __future__ import annotations

import base64
import sys
from pathlib import Path

import pytest

from sealbox import device
from sealbox.device import (
    MAX_SECRET,
    DeviceKeyError,
    KeyringDeviceKeys,
    WindowsDeviceKeys,
    check_name,
    check_secret,
    device_keys,
)

windows = pytest.mark.skipif(sys.platform != "win32", reason="DPAPI is only on Windows")


def test_names_and_secrets_are_checked() -> None:
    assert check_name("a1b2c3d4e5f60708") == "a1b2c3d4e5f60708"
    for bad in ("", "../keys", "a/b", "x" * 65, "name with space"):
        with pytest.raises(ValueError, match="name"):
            check_name(bad)
    assert check_secret(b"k" * 32) == b"k" * 32
    for secret in (b"", b"k" * (MAX_SECRET + 1)):
        with pytest.raises(ValueError, match="secret"):
            check_secret(secret)


@windows
def test_windows_keeps_a_secret_sealed(tmp_path: Path) -> None:
    keys = WindowsDeviceKeys(tmp_path / "kept", "test app")
    assert keys.load("one") is None
    keys.save("one", b"\x01" * 32)
    written = (tmp_path / "kept" / "one.dpapi").read_bytes()
    assert b"\x01" * 32 not in written  # never in plain
    assert keys.load("one") == b"\x01" * 32
    keys.save("one", b"\x02" * 32)
    assert keys.load("one") == b"\x02" * 32
    keys.forget("one")
    keys.forget("one")  # forgetting twice is fine
    assert keys.load("one") is None


@windows
def test_windows_refuses_a_moved_damaged_or_foreign_secret(tmp_path: Path) -> None:
    keys = WindowsDeviceKeys(tmp_path, "test app")
    keys.save("one", b"\x01" * 32)
    blob = (tmp_path / "one.dpapi").read_bytes()
    (tmp_path / "two.dpapi").write_bytes(blob)  # moved to another name
    with pytest.raises(DeviceKeyError, match="damaged"):
        keys.load("two")
    with pytest.raises(DeviceKeyError, match="damaged"):
        WindowsDeviceKeys(tmp_path, "another app").load("one")
    damaged = bytearray(blob)
    damaged[-5] ^= 0xFF
    (tmp_path / "one.dpapi").write_bytes(bytes(damaged))
    with pytest.raises(DeviceKeyError, match="damaged"):
        keys.load("one")
    (tmp_path / "one.dpapi").write_bytes(b"")
    with pytest.raises(DeviceKeyError, match="size"):
        keys.load("one")
    (tmp_path / "one.dpapi").write_bytes(b"\0" * (10 * MAX_SECRET))
    with pytest.raises(DeviceKeyError, match="size"):
        keys.load("one")


def test_windows_refuses_names_that_leave_its_folder(tmp_path: Path) -> None:
    keys = WindowsDeviceKeys(tmp_path, "test app")
    with pytest.raises(ValueError, match="name"):
        keys.load("../outside")
    with pytest.raises(ValueError, match="name"):
        keys.forget("..")


class _Keyring:
    """A stand-in for the ``keyring`` module: a dictionary."""

    def __init__(self) -> None:
        self.kept: dict[tuple[str, str], str] = {}

    def set_password(self, service: str, name: str, text: str) -> None:
        self.kept[service, name] = text

    def get_password(self, service: str, name: str) -> str | None:
        return self.kept.get((service, name))

    def delete_password(self, service: str, name: str) -> None:
        from keyring.errors import PasswordDeleteError

        if self.kept.pop((service, name), None) is None:
            raise PasswordDeleteError("none")


@pytest.fixture
def fake_keyring(monkeypatch: pytest.MonkeyPatch) -> _Keyring:
    keyring = pytest.importorskip("keyring")
    fake = _Keyring()
    for name in ("set_password", "get_password", "delete_password"):
        monkeypatch.setattr(keyring, name, getattr(fake, name))
    return fake


def test_keyring_keeps_a_secret(fake_keyring: _Keyring) -> None:
    keys = KeyringDeviceKeys("test app")
    assert keys.load("one") is None
    keys.save("one", b"\x01" * 32)
    assert fake_keyring.kept["test app", "one"] == base64.b64encode(b"\x01" * 32).decode()
    assert keys.load("one") == b"\x01" * 32
    keys.forget("one")
    keys.forget("one")
    assert keys.load("one") is None


def test_keyring_refuses_damaged_or_oversized_secrets(fake_keyring: _Keyring) -> None:
    keys = KeyringDeviceKeys("test app")
    for text, reason in (
        ("not base64!", "damaged"),
        ("é", "damaged"),
        ("", "size"),
        ("A" * (4 * MAX_SECRET), "size"),
    ):
        fake_keyring.kept["test app", "one"] = text
        with pytest.raises(DeviceKeyError, match=reason):
            keys.load("one")


def test_the_device_picks_its_own_store(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(device.sys, "platform", "win32")
    assert isinstance(device_keys(tmp_path, "app"), WindowsDeviceKeys)
    for keyring_system in ("linux", "darwin"):  # the Secret Service; macOS's Keychain
        monkeypatch.setattr(device.sys, "platform", keyring_system)
        monkeypatch.setattr(device, "_secure_keyring", lambda: False)
        assert device_keys(tmp_path, "app") is None
        monkeypatch.setattr(device, "_secure_keyring", lambda: True)
        assert isinstance(device_keys(tmp_path, "app"), KeyringDeviceKeys)
    monkeypatch.setattr(device.sys, "platform", "freebsd14")
    assert device_keys(tmp_path, "app") is None, "nothing known protects secrets there"


def test_a_plain_or_failing_keyring_does_not_count(monkeypatch: pytest.MonkeyPatch) -> None:
    keyring = pytest.importorskip("keyring")
    from keyring.backends import fail

    monkeypatch.setattr(keyring, "get_keyring", fail.Keyring)
    assert not device._secure_keyring()
