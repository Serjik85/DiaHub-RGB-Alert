import hashlib

import keyring
from keyring.backends.Windows import WinVaultKeyring

from diahub_rgb.providers.nightscout import normalize_url


class Credentials:
    SERVICE = "DiaHub RGB Alert"

    def __init__(self, backend=None):
        # Explicit Windows backend: never fall back to a plaintext backend.
        self.backend = backend if backend is not None else WinVaultKeyring()

    def account(self, url: str) -> str:
        return hashlib.sha256(normalize_url(url).encode()).hexdigest()

    def get(self, url: str) -> str:
        return self.backend.get_password(self.SERVICE, self.account(url)) or ""

    def save(self, url: str, token: str) -> None:
        if not token.strip():
            raise ValueError("Enter an access token")
        self.backend.set_password(self.SERVICE, self.account(url), token.strip())

    def remove(self, url: str) -> None:
        try:
            self.backend.delete_password(self.SERVICE, self.account(url))
        except keyring.errors.PasswordDeleteError:
            pass
