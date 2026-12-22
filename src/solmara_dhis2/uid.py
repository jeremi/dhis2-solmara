"""Stable DHIS2 ids: the same atlas code always gives the same id."""

import hashlib
import string

LETTERS = string.ascii_uppercase + string.ascii_lowercase
ALPHABET = LETTERS + string.digits


def uid(kind, code):
    number = int.from_bytes(hashlib.sha256(f"solmara/{kind}/{code}".encode()).digest())
    number, first = divmod(number, len(LETTERS))
    rest = ""
    for _ in range(10):
        number, digit = divmod(number, len(ALPHABET))
        rest += ALPHABET[digit]
    return LETTERS[first] + rest
