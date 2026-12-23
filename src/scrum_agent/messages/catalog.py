"""One catalog for every user-facing message (errors, warnings, empty states, toasts).

Wording lives only in ``messages/<locale>.json``; code refers to stable keys such as
``error.key_invalid``. Add a language by adding a file with the same keys and placeholders.
"""

import json
import re
from functools import cache
from pathlib import Path
from typing import TypedDict

DEFAULT_LOCALE = "en"
_DIR = Path(__file__).parent
_PLACEHOLDER = re.compile(r"\{(\w+)\}")


class Message(TypedDict):
    code: str
    title: str
    detail: str
    action: str


@cache
def load_catalog(locale: str = DEFAULT_LOCALE) -> dict[str, dict[str, str]]:
    path = _DIR / f"{locale}.json"
    if not path.exists():
        path = _DIR / f"{DEFAULT_LOCALE}.json"
    data: dict[str, dict[str, str]] = json.loads(path.read_text(encoding="utf-8"))
    return {k: v for k, v in data.items() if k != "_meta"}


def _fill(text: str, values: dict[str, object]) -> str:
    return _PLACEHOLDER.sub(
        lambda m: str(values[m.group(1)]) if m.group(1) in values else m.group(0), text
    )


def msg(code: str, locale: str = DEFAULT_LOCALE, **values: object) -> Message:
    catalog = load_catalog(locale)
    entry = catalog.get(code) or load_catalog(DEFAULT_LOCALE).get(code) or catalog["error.unknown"]
    return Message(
        code=code if code in catalog else "error.unknown",
        title=_fill(entry["title"], values),
        detail=_fill(entry["detail"], values),
        action=_fill(entry["action"], values),
    )


def placeholders(text: str) -> list[str]:
    return sorted(_PLACEHOLDER.findall(text))
