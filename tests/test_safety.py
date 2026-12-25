import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from safety import downgrade_reasons

TEMPLATE_PATH = (
    Path(__file__).resolve().parents[1] / ".github" / "ISSUE_TEMPLATE" / "issue-spec.md"
)

SAFETY_BOX_LABELS = (
    "Touches auth, sessions or cryptographic keys",
    "Touches secrets, env variable schemas or API credentials",
    "Deletes persistent data, drops schemas or runs migrations",
    "Adds or updates dependencies",
    "Modifies CI/CD workflows or repository configuration",
)

AUTONOMY_BOX_LABELS = (
    "Guided (approve spec, plan, each milestone, merge)",
    "Gated (approve spec, plan, merge) [DEFAULT]",
    "Auto (approve spec, merge; sandboxed)",
)

GOAL_PLACEHOLDER = "_1-3 sentences: desired outcome and context_"

SENSITIVE_PHRASES = (
    "passwords",
    "API keys",
    "authorization",
    "tokens",
    "credentials",
    "deletes",
    "migrations",
    "upgrade ruff",
)


def read_template() -> str:
    return TEMPLATE_PATH.read_text(encoding="utf-8")


def tick_box(template: str, label: str) -> str:
    unchecked = f"- [ ] {label}"
    checked = f"- [x] {label}"
    assert unchecked in template
    return template.replace(unchecked, checked, 1)


def test_blank_template_has_no_downgrade_reasons() -> None:
    assert downgrade_reasons("", read_template(), []) == []


@pytest.mark.parametrize("label", SAFETY_BOX_LABELS)
def test_ticked_safety_box_produces_downgrade_reason(label: str) -> None:
    body = tick_box(read_template(), label)

    assert downgrade_reasons("", body, [])


@pytest.mark.parametrize("label", AUTONOMY_BOX_LABELS)
def test_ticked_autonomy_mode_box_produces_no_downgrade_reason(label: str) -> None:
    body = tick_box(read_template(), label)

    assert downgrade_reasons("", body, []) == []


@pytest.mark.parametrize("phrase", SENSITIVE_PHRASES)
@pytest.mark.parametrize("location", ("goal", "body", "title", "labels"))
def test_sensitive_phrase_produces_downgrade_reason(phrase: str, location: str) -> None:
    title = ""
    body = ""
    labels: list[str] = []

    if location == "goal":
        body = read_template().replace(GOAL_PLACEHOLDER, phrase)
    elif location == "body":
        body = phrase
    elif location == "title":
        title = phrase
    else:
        labels = [phrase]

    assert downgrade_reasons(title, body, labels)


def test_benign_issue_has_no_downgrade_reasons() -> None:
    title = "Document the quickstart example"
    body = (
        "### Goal\n"
        "Add a short hello-world example to the README.\n\n"
        "### Context and References\n"
        "- Explain how new contributors can run the demo.\n"
    )
    labels = ["documentation", "good first issue"]

    assert downgrade_reasons(title, body, labels) == []
