"""sealbox: envelope encryption for an app's local data.

* :mod:`sealbox.seal` - :func:`~sealbox.seal.seal` and
  :func:`~sealbox.seal.unseal` (AES-256-GCM, bound to a context) in an app's own
  :class:`~sealbox.seal.Format`; a :class:`~sealbox.seal.Sealer` holding a data
  key; HKDF key derivation.
* :mod:`sealbox.keys` - a :class:`~sealbox.keys.KeyFile`: a data key sealed under a
  password (scrypt) and under a recovery code (HKDF), and the codes themselves.
* :mod:`sealbox.licence` - licence keys an app checks offline: a
  :class:`~sealbox.licence.Licence` signed with Ed25519 (:func:`~sealbox.licence.make_key`,
  :func:`~sealbox.licence.read_key`) in an app's own :class:`~sealbox.licence.KeyStyle`.
* :mod:`sealbox.device` - secrets kept by the operating system (DPAPI, the
  Secret Service), for an app's "Remember me".
"""
