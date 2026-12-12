from __future__ import annotations

import re
import unittest
from pathlib import Path

WORKFLOWS = Path(__file__).resolve().parents[1] / ".github" / "workflows"
CHECKOUT = re.compile(r"^(\s*)-\s+uses:\s+actions/checkout@", re.IGNORECASE)


def _unpersisted_checkouts(text: str) -> list[int]:
    """Line numbers of checkout steps that do not set persist-credentials: false."""
    lines = text.splitlines()
    found = []
    for number, line in enumerate(lines):
        match = CHECKOUT.match(line)
        if not match:
            continue
        step_indent = len(match.group(1)) + 2
        step = []
        for following in lines[number + 1 :]:
            if (
                following.strip()
                and len(following) - len(following.lstrip()) < step_indent
            ):
                break
            step.append(following)
        if not any(
            re.fullmatch(r"\s*persist-credentials:\s*false\s*", s) for s in step
        ):
            found.append(number + 1)
    return found


class WorkflowContractTests(unittest.TestCase):
    """CI jobs only read the repository, so no step needs its token on disk."""

    def test_workflows_are_found(self) -> None:
        self.assertTrue(list(WORKFLOWS.glob("*.y*ml")))

    def test_every_checkout_drops_the_token(self) -> None:
        for path in sorted(WORKFLOWS.glob("*.y*ml")):
            with self.subTest(workflow=path.name):
                text = path.read_text(encoding="utf-8")
                self.assertEqual(_unpersisted_checkouts(text), [])

    def test_the_detector_sees_a_checkout_that_keeps_the_token(self) -> None:
        kept = "steps:\n  - uses: actions/checkout@abc\n  - run: ls\n"
        dropped = (
            "steps:\n  - uses: actions/checkout@abc\n    with:\n"
            "      persist-credentials: false\n  - run: ls\n"
        )
        self.assertEqual(_unpersisted_checkouts(kept), [2])
        self.assertEqual(_unpersisted_checkouts(dropped), [])


if __name__ == "__main__":
    unittest.main()
