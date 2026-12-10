"""Reads the flat `key: value` frontmatter used by skills and roles."""

from __future__ import annotations


def parse(text: str) -> tuple[dict[str, str], str]:
    """Return the frontmatter and the body. Nested YAML is rejected instead of misread."""
    lines = text.splitlines()
    if not lines or lines[0] != "---" or "---" not in lines[1:]:
        raise ValueError("frontmatter is missing")
    end = lines.index("---", 1)
    meta: dict[str, str] = {}
    for line in lines[1:end]:
        key, separator, value = line.partition(": ")
        # ': ' and ' #' inside a plain YAML value mean something else to a real YAML parser.
        if not separator or key != key.strip() or ": " in value or " #" in value:
            raise ValueError(f"unsupported frontmatter line: {line!r}")
        if value[:1] in tuple("\"'[]{}>|*&!%@`"):
            raise ValueError(f"only plain values are supported: {line!r}")
        meta[key] = value.strip()
    return meta, "\n".join(lines[end + 1 :]).strip() + "\n"
