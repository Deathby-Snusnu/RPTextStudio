"""Maintainer-reviewed optional support links, bundled with the app.

Add only intentionally public URLs here. No remote configuration, analytics
or sponsor preference is loaded by the application.
"""
from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import urlsplit


@dataclass(frozen=True)
class SupportLink:
    label: str
    url: str

    def __post_init__(self):
        # All current and future destinations are fixed, explicitly reviewed
        # HTTPS pages. No tracking parameters or embedded credentials.
        parts = urlsplit(self.url)
        if (not self.label.strip() or parts.scheme != "https" or not parts.hostname
                or parts.username is not None or parts.password is not None
                or parts.port is not None or parts.query or parts.fragment
                or any(c.isspace() or ord(c) < 32 for c in self.url)):
            raise ValueError("Ungültiger Unterstützungslink.")


SUPPORT_LINKS = (
    SupportLink("Amazon-Wunschliste", "https://www.amazon.de/hz/wishlist/ls/29KQ4RBSWTMXE"),
    SupportLink("PayPal.Me", "https://www.paypal.me/RPTextStudio"),
)
