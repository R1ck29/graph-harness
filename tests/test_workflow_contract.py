from __future__ import annotations

import re
import unittest
from pathlib import Path

WORKFLOWS = Path(__file__).resolve().parents[1] / ".github" / "workflows"
STEPS = re.compile(r"^(\s*)steps:\s*(?:#.*)?$")
ITEM = re.compile(r"^(\s*)-\s")
CHECKOUT = re.compile(r"^\s*(?:-\s+)?uses:\s*[\"']?actions/checkout@", re.IGNORECASE)
WITH = re.compile(r"^\s*(?:-\s+)?with:\s*(?:#.*)?$")
PERSIST_OFF = re.compile(r"^\s*persist-credentials:\s*[\"']?false[\"']?(?:\s+#.*)?\s*$")


def _indent(line: str) -> int:
    return len(line) - len(line.lstrip())


def _steps(lines: list[str]) -> list[tuple[int, list[str]]]:
    """Each step of every `steps:` list as (first line number, its lines)."""
    found: list[tuple[int, list[str]]] = []
    number = 0
    while number < len(lines):
        header = STEPS.match(lines[number])
        number += 1
        if not header:
            continue
        key_indent = len(header.group(1))
        first = number
        while number < len(lines) and (
            not lines[number].strip() or _indent(lines[number]) > key_indent
        ):
            number += 1
        block = lines[first:number]
        items = [i for i, line in enumerate(block) if ITEM.match(line)]
        if not items:
            continue
        item_indent = min(_indent(block[i]) for i in items)
        starts = [i for i in items if _indent(block[i]) == item_indent]
        for begin, end in zip(starts, [*starts[1:], len(block)]):
            found.append((first + begin + 1, block[begin:end]))
    return found


def _persist_credentials_off(step: list[str]) -> bool:
    """True when `persist-credentials: false` sits under the step's `with:`."""
    for number, line in enumerate(step):
        if not WITH.match(line):
            continue
        key_indent = _indent(line) + (2 if line.lstrip().startswith("- ") else 0)
        for child in step[number + 1 :]:
            if child.strip() and _indent(child) <= key_indent:
                break
            if PERSIST_OFF.match(child):
                return True
    return False


def checkout_steps(text: str) -> list[tuple[int, bool]]:
    """Line number of each checkout step and whether it drops the token."""
    return [
        (number, _persist_credentials_off(step))
        for number, step in _steps(text.splitlines())
        if any(CHECKOUT.match(line) for line in step)
    ]


def unpersisted_checkouts(text: str) -> list[int]:
    return [number for number, dropped in checkout_steps(text) if not dropped]


class WorkflowContractTests(unittest.TestCase):
    """CI jobs only read the repository, so no step needs its token on disk."""

    def test_the_detector_sees_every_checkout_in_ci(self) -> None:
        text = (WORKFLOWS / "ci.yml").read_text(encoding="utf-8")
        self.assertEqual(len(checkout_steps(text)), text.count("actions/checkout@"))

    def test_every_checkout_drops_the_token(self) -> None:
        paths = sorted(WORKFLOWS.glob("*.y*ml"))
        self.assertTrue(paths)
        for path in paths:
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
        glued = (
            "steps:\n  - uses: actions/checkout@abc\n    with:\n"
            "      persist-credentials: false#oops\n"
        )
        for workflow in (steps, named, quoted, in_env, glued):
            with self.subTest(workflow=workflow):
                self.assertEqual(len(unpersisted_checkouts(workflow)), 1)

    def test_one_safe_checkout_does_not_hide_an_unsafe_one(self) -> None:
        two_jobs = (
            "on:\n  push:\n    branches:\n      - main\n"
            "jobs:\n  a:\n    steps:\n      - uses: actions/checkout@abc\n"
            "        with:\n          persist-credentials: false\n"
            "  b:\n    steps:\n      - uses: actions/checkout@abc\n"
        )
        self.assertEqual(unpersisted_checkouts(two_jobs), [13])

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
