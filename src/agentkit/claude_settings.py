"""Merges a project's own Claude Code settings with the ones the guard needs."""

from __future__ import annotations

import json
from typing import Any

# A project's own settings. `.claude/settings.json` is generated from them.
SOURCE = ".agents/claude-settings.json"


def parse(text: str, name: str) -> dict[str, Any]:
    """Return the settings, or raise if they cannot be merged safely. `name` is for messages."""
    try:
        data = json.loads(text)
    except json.JSONDecodeError as error:
        raise ValueError(f"{name} is not valid JSON: {error}") from error

    def expect(value: Any, kind: type) -> Any:
        if not isinstance(value, kind):
            raise ValueError(f"{name} has an unexpected structure")
        return value

    permissions = expect(expect(data, dict).get("permissions", {}), dict)
    for kind in ("allow", "ask", "deny"):
        for rule in expect(permissions.get(kind, []), list):
            expect(rule, str)
    for groups in expect(data.get("hooks", {}), dict).values():
        for group in expect(groups, list):
            for handler in expect(expect(group, dict).get("hooks"), list):
                expect(handler, dict)
    if data.get("disableAllHooks"):
        raise ValueError(f"{name}: disableAllHooks would switch off the guard")
    result: dict[str, Any] = data
    return result


def merge(own: dict[str, Any], guard: dict[str, Any], script: str) -> dict[str, Any]:
    """Add the guard's rules and hooks to the project's settings.

    A hook of the project that runs `script` is replaced, so that a copy made by hand cannot
    run twice or in a weaker form.
    """
    permissions = dict(own.get("permissions", {}))
    for kind, rules in guard["permissions"].items():
        permissions[kind] = list(dict.fromkeys([*permissions.get(kind, []), *rules]))
    hooks = dict(own.get("hooks", {}))
    for event, groups in guard["hooks"].items():
        others = []
        for group in hooks.get(event, []):
            handlers = [
                handler
                for handler in group["hooks"]
                if script not in json.dumps(handler).replace("\\\\", "/")
            ]
            if handlers:
                others.append(group | {"hooks": handlers})
        hooks[event] = others + groups
    return own | {"permissions": permissions, "hooks": hooks}
