# sealbox

Envelope encryption for an app's local data (needs `cryptography`).

Each owner gets a random 256-bit data key. A `KeyFile` keeps it sealed twice: under the password (scrypt) and under a printable recovery code (HKDF). Changing the password re-seals the key only. Data is sealed with AES-256-GCM, bound to a context so blobs can't be swapped between owners or roles.

Pick a `Format` for your app once and never change it:

```python
from sealbox.keys import KeyFile, ScryptCost, data_context
from sealbox.seal import Format, Sealer

MINE = Format(name="My App", magic=b"MYA\x01", recovery_info=b"my app recovery key v1")
keys, data_key, code = KeyFile.create("profile-1", "a long password", ScryptCost(), MINE)
sealer = Sealer(data_key, data_context("profile-1"), MINE)
blob = sealer.seal(b"secret")
```

## Licence keys

An app that sells an unlock can check keys offline. The seller keeps a private
signing key; the app ships only the public half, so it can tell a real key from a
made-up one but can't make keys. Pick a `KeyStyle` once and never change it:

```python
from datetime import date
from sealbox.licence import KeyStyle, Licence, make_key, new_signing_key, read_key

MINE = KeyStyle(prefix="MYA1", product="my-app")
private, public = new_signing_key()  # keep private secret; ship public
key = make_key(private, Licence("full", 1, date.today()), MINE)
read_key(public, key, MINE)  # Licence(...), or LicenceError with a reason
```

`lock_signing_key` and `unlock_signing_key` keep the private key in a file under a
password. `read_key` treats its text as hostile: wrong, damaged, forged, oversized or
for another product, it refuses with a reason.

## Secrets kept by the device

To let someone skip their password on their own device ("Remember me"), keep the
unlocked key with the operating system, never in plain. `device_keys` returns where
this device keeps secrets: Windows' DPAPI (a file only the same account on the same
computer can open) or, with the `keyring` extra, the Secret Service on Linux and the
login Keychain on macOS. It
returns `None` when nothing protects secrets here, so don't offer to remember.

```python
from sealbox.device import DeviceKeyError, device_keys

keys = device_keys(folder, "My App remember me")
if keys is not None:
    keys.save("profile-1", data_key)
    keys.load("profile-1")  # the key, None, or DeviceKeyError if damaged or foreign
    keys.forget("profile-1")
```

An app can give its own `DeviceKeys` (a phone's Keystore through its toolkit).

Install for development: `python -m pip install -e sealbox`. Tests: `python -m pytest sealbox/tests`.
