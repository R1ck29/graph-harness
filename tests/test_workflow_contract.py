from __future__ import annotations

import re
import unittest
from pathlib import Path

WORKFLOWS = Path(__file__).resolve().parents[1] / ".github" / "workflows"
STEP = re.compile(r"^(\s*)-\s")
CHECKOUT = re.compile(r"^\s*(?:-\s+)?uses:\s*[\"']?actions/checkout@", re.IGNORECASE)
WITH = re.compile(r"^(\s*)(?:-\s+)?with:\s*(?:#.*)?$")
PERSIST_OFF = re.compile(r"^\s*persist-credentials:\s*[\"']?false[\"']?\s*(?:#.*)?$")


def _indent(line: str) -> int:
    return len(line) - len(line.lstrip())


def _steps(lines: list[str]) -> list[tuple[int, list[str]]]:
    """Each workflow step as (first line number, its lines)."""
    steps: list[tuple[int, list[str]]] = []
    start = -1
    for number, line in enumerate(lines):
        match = STEP.match(line)
        if match and (start < 0 or len(match.group(1)) <= _indent(lines[start])):
            if start >= 0:
                steps.append((start + 1, lines[start:number]))
            start = number
    if start >= 0:
        steps.append((start + 1, lines[start:]))
    return steps


def _persist_credentials_off(step: list[str]) -> bool:
    """True when `persist-credentials: false` sits under the step's `with:`."""
    for number, line in enumerate(step):
        match = WITH.match(line)
        if not match:
            continue
        key_indent = _indent(line) + (2 if line.lstrip().startswith("- ") else 0)
        for child in step[number + 1 :]:
            if child.strip() and _indent(child) <= key_indent:
                break
            if PERSIST_OFF.match(child):
                return True
    return False


def unpersisted_checkouts(text: str) -> list[int]:
    """Line numbers of checkout steps that do not set persist-credentials: false."""
    return [
        number
        for number, step in _steps(text.splitlines())
        if any(CHECKOUT.match(line) for line in step)
        and not _persist_credentials_off(step)
    ]


class WorkflowContractTests(unittest.TestCase):
    """CI jobs only read the repository, so no step needs its token on disk."""

    def test_workflows_are_found(self) -> None:
        self.assertTrue(list(WORKFLOWS.glob("*.y*ml")))

    def test_every_checkout_drops_the_token(self) -> None:
        for path in sorted(WORKFLOWS.glob("*.y*ml")):
            with self.subTest(workflow=path.name):
                text = path.read_text(encoding="utf-8")
                self.assertEqual(unpersisted_checkouts(text), [])

    def test_the_detector_sees_a_checkout_that_keeps_the_token(self) -> None:
        steps = "steps:\n  - uses: actions/checkout@abc\n  - run: ls\n"
        named = "steps:\n  - name: Get code\n    uses: actions/checkout@abc\n"
        quoted = "steps:\n  - uses: 'actions/checkout@abc'\n"
        in_env = (
            "steps:\n  - uses: actions/checkout@abc\n    env:\n"
            "      persist-credentials: false\n"
        )
        for workflow in (steps, named, quoted, in_env):
            with self.subTest(workflow=workflow):
                self.assertEqual(len(unpersisted_checkouts(workflow)), 1)

    def test_the_detector_accepts_a_checkout_that_drops_the_token(self) -> None:
        first = (
            "steps:\n  - uses: actions/checkout@abc\n    with:\n"
            "      persist-credentials: false # read-only job\n  - run: ls\n"
        )
        later = (
            "steps:\n  - name: Get code\n    uses: actions/checkout@abc\n"
            "    with:\n      fetch-depth: 0\n      persist-credentials: false\n"
        )
        for workflow in (first, later):
            with self.subTest(workflow=workflow):
                self.assertEqual(unpersisted_checkouts(workflow), [])


if __name__ == "__main__":
    unittest.main()
