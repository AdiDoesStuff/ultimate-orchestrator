import json
import re
import sys
from collections.abc import Sequence
from pathlib import Path

_HEADING_RE = re.compile(r"^\s{0,3}#{1,6}\s+(?P<title>.+?)\s*$")
_CHECKBOX_RE = re.compile(r"^\s*[-*]\s+\[(?P<mark>[ xX])\]\s*(?P<text>.*)$")

SAFETY_PATTERNS: dict[str, re.Pattern[str]] = {
    "auth/session/crypto": re.compile(
        r"\b(auth|authentication|authorization|authorize|oauth|jwt|session|sessions|crypto|cryptographic|cryptography|encryption)\b",
        re.IGNORECASE,
    ),
    "secrets/credentials": re.compile(
        r"\b(secret|secrets|api[_\s-]?keys?|tokens?|credentials?|passwords?|\.env|env(?:ironment)?\s+variables?)\b",
        re.IGNORECASE,
    ),
    "data deletion/db": re.compile(
        r"\b(deletes?|deleted|deleting|deletion|drop\s+(?:table|schema)|drops\s+schemas|migrations?|migrate|truncate)\b",
        re.IGNORECASE,
    ),
    "dependencies": re.compile(
        r"\b(deps?|dependency|dependencies|lockfile|uv\.lock|pyproject\.toml|package\.json|uv\s+(?:add|remove)|pip\s+install|(?:upgrade|bump|pin)\s+[a-z0-9_.-]+)\b",
        re.IGNORECASE,
    ),
    "CI/workflows": re.compile(
        r"\b(ci|cd|workflows?|github\s+actions|rulesets?)\b",
        re.IGNORECASE,
    ),
}


def _extract_scannable_text(body: str) -> tuple[str, bool]:
    """Filter out unticked template checkboxes and autonomy-mode options.

    Returns the remaining text to scan and whether any safety checkbox was ticked.
    """
    kept_lines: list[str] = []
    section = ""
    ticked_safety_box = False

    for line in body.splitlines():
        heading_match = _HEADING_RE.match(line)
        if heading_match:
            section = heading_match.group("title").strip().lower()
            if "safety downgrade" not in section and "autonomy mode" not in section:
                kept_lines.append(line)
            continue

        checkbox_match = _CHECKBOX_RE.match(line)
        if "autonomy mode" in section:
            if checkbox_match:
                continue
        elif "safety downgrade" in section:
            if checkbox_match:
                if checkbox_match.group("mark").lower() == "x":
                    ticked_safety_box = True
                    kept_lines.append(checkbox_match.group("text"))
                continue
            if line.strip().lower().startswith("ticking any of these"):
                continue

        kept_lines.append(line)

    return "\n".join(kept_lines), ticked_safety_box


def downgrade_reasons(title: str, body: str, labels: list[str]) -> list[str]:
    """Return safety downgrade reasons for an issue's title, body, and labels."""
    scannable_body, ticked_safety_box = _extract_scannable_text(body or "")
    combined = "\n".join([title or "", scannable_body, *(labels or [])])

    reasons = [
        category
        for category, pattern in SAFETY_PATTERNS.items()
        if pattern.search(combined)
    ]

    if ticked_safety_box and not reasons:
        reasons.append("safety checkbox ticked")

    return reasons


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint reading issue JSON from stdin or a file path."""
    args = list(sys.argv[1:] if argv is None else argv)
    try:
        if len(args) == 0:
            raw = sys.stdin.read()
        elif len(args) == 1:
            raw = Path(args[0]).read_text(encoding="utf-8-sig")
        else:
            print("Usage: python -m src.safety [json-file]", file=sys.stderr)
            return 1

        payload = json.loads(raw)
        if not isinstance(payload, dict):
            raise TypeError("Issue payload must be a JSON object")

        title = str(payload.get("title") or "")
        body = str(payload.get("body") or "")
        raw_labels = payload.get("labels") or []
        labels = [
            str(item["name"])
            if isinstance(item, dict) and "name" in item
            else str(item)
            for item in raw_labels
        ]
    except (OSError, TypeError, ValueError) as exc:
        print(f"Invalid issue payload: {exc}", file=sys.stderr)
        return 1

    print(json.dumps(downgrade_reasons(title, body, labels)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
