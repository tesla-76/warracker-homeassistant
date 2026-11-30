"""Constants for the Warracker integration."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "warracker"

CONF_URL: Final = "url"
CONF_USERNAME: Final = "username"
CONF_PASSWORD: Final = "password"
CONF_VERIFY_SSL: Final = "verify_ssl"
CONF_SCAN_INTERVAL: Final = "scan_interval"
CONF_INCLUDE_ARCHIVED: Final = "include_archived"
CONF_CURRENCY_CODE: Final = "currency_code"

DEFAULT_SCAN_INTERVAL_MINUTES: Final = 15
MIN_SCAN_INTERVAL_MINUTES: Final = 5
MAX_SCAN_INTERVAL_MINUTES: Final = 1440

DEFAULT_EXPIRING_SOON_DAYS: Final = 30
DEFAULT_CURRENCY_SYMBOL: Final = "$"
NEXT_WARRANTIES_LIMIT: Final = 5
DEFAULT_TIMEOUT_SECONDS: Final = 30

# Login failures are limited to 10 per (IP, username) in 5 minutes; Warracker
# answers 429 without a Retry-After header, so wait the whole window.
LOGIN_LOCKOUT_SECONDS: Final = 300

API_LOGIN: Final = "/api/auth/login"
API_PREFERENCES: Final = "/api/auth/preferences"
API_STATISTICS: Final = "/api/statistics"

# Warracker exposes no version in its API: the release is printed on this
# static page, which needs no authentication.
SERVER_VERSION_PAGE: Final = "/about.html"

# Mirrors CURRENCY_SYMBOL_TO_CODE in Warracker's backend/statistics_routes.py.
# Total Value is computed server-side for this code, so the map has to match
# the server exactly, including the ambiguous symbols it resolves one way
# (for example "$" is USD and "kr" is SEK).
CURRENCY_SYMBOL_TO_CODE: Final[dict[str, str]] = {
    "$": "USD",
    "€": "EUR",
    "£": "GBP",
    "¥": "JPY",
    "₹": "INR",
    "₩": "KRW",
    "CHF": "CHF",
    "C$": "CAD",
    "A$": "AUD",
    "kr": "SEK",
    "zł": "PLN",
    "Kč": "CZK",
    "Ft": "HUF",
    "₽": "RUB",
    "R$": "BRL",
    "₪": "ILS",
    "₺": "TRY",
    "NZ$": "NZD",
    "лв": "BGN",
    "lei": "RON",
    "kn": "HRK",
    "S/": "PEN",
    "Bs": "VES",
    "R": "ZAR",
    "₦": "NGN",
    "KSh": "KES",
    "₵": "GHS",
    "DH": "MAD",
    "DT": "TND",
    "AED": "AED",
    "SR": "SAR",
    "QR": "QAR",
    "KD": "KWD",
    "BD": "BHD",
    "OR": "OMR",
    "JD": "JOD",
    "LL": "LBP",
    "﷼": "IRR",
    "₨": "PKR",
    "৳": "BDT",
    "Nu": "BTN",
    "฿": "THB",
    "₫": "VND",
    "₭": "LAK",
    "៛": "KHR",
    "RM": "MYR",
    "S$": "SGD",
    "Rp": "IDR",
    "₱": "PHP",
    "NT$": "TWD",
    "HK$": "HKD",
    "MOP": "MOP",
    "₮": "MNT",
    "₸": "KZT",
    "soʻm": "UZS",
    "SM": "TJS",
    "с": "KGS",
    "T": "TMT",
    "؋": "AFN",
    "֏": "AMD",
    "₼": "AZN",
    "₾": "GEL",
    "₴": "UAH",
    "Br": "BYN",
    "дин": "RSD",
    "ден": "MKD",
    "KM": "BAM",
    "FJ$": "FJD",
    "SI$": "SBD",
    "T$": "TOP",
    "VT": "VUV",
    "WS$": "WST",
    "₣": "XPF",
}

TO_REDACT: Final = {
    "password",
    "token",
    "username",
    "email",
}
