"""Public Ed25519 trust roots compiled into RPTextStudio.

A maintainer must provision their own offline signing key and review/commit
only its 32-byte public key, encoded as 64 lowercase hex characters.
An empty tuple deliberately disables authenticated installer downloads.
Never put a private key, passphrase or downloaded key here.
See UPDATE-SIGNING.md.
"""

TRUSTED_PUBLIC_KEYS_HEX: tuple[str, ...] = (
    "4b24ecd79602e87379811ee37100ae651f6c7b7cdfec50d1270183a46cb14edb",
)
