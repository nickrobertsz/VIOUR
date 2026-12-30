import re
from pathlib import Path


def chosen(text: str) -> str:
    m = re.search(r'\[([^\]]*)\]', text)
    if m:
        return m.group(1)
    return text.strip()


def choices(text: str) -> list[str]:
    m = re.search(r'\[([^\]]*)\]', text)
    if not m:
        return []
    return m.group(1).split()


def read(patterns, root: str = '/') -> dict[str, str]:
    root = Path(root)
    result: dict[str, str] = {}
    for pattern in patterns:
        matches = list(root.glob(pattern))
        for match in matches:
            if match.is_file():
                try:
                    rel = str(match.relative_to(root))
                    content = match.read_text(encoding='utf-8', errors='ignore')
                    result[rel] = chosen(content)
                except (OSError, UnicodeDecodeError):
                    continue
    return dict(sorted(result.items()))


def differ(a: dict[str, str], b: dict[str, str]) -> dict[str, tuple]:
    keys = sorted(set(a) | set(b))
    return {k: (a.get(k), b.get(k)) for k in keys if a.get(k) != b.get(k)}


def back(before: dict[str, str], now: dict[str, str]) -> list[tuple[str, str]]:
    keys = sorted(set(before) | set(now))
    return [(k, before[k]) for k in keys if before.get(k) != now.get(k)]
