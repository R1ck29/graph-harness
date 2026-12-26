from __future__ import annotations

import re
import unittest
from pathlib import Path

WORKFLOWS = Path(__file__).resolve().parents[1] / ".github" / "workflows"

# The one accepted spelling, so any other use of the literal action name fails: a checkout step
# starts with `- uses:` and its `with:` begins with `persist-credentials: false`.
SAFE_CHECKOUT = re.compile(
    r"^(?P<indent> *)- uses: actions/checkout@\S+(?: +#.*)?\n"
    r"(?P=indent)  with:\n"
    r"(?P=indent)    persist-credentials: false(?: +#.*)?$",
    re.MULTILINE,
)


def unsafe_checkouts(text: str) -> list[int]:
    """Line numbers of checkout steps not written in the accepted spelling."""
    safe = {
        text.count("\n", 0, match.start()) + 1 for match in SAFE_CHECKOUT.finditer(text)
    }
    return [
        number
        for number, line in enumerate(text.splitlines(), start=1)
        if "actions/checkout" in line.casefold()
        and not line.lstrip().startswith("#")
        and number not in safe
    ]


class WorkflowContractTests(unittest.TestCase):
    """CI jobs only read the repository, so no step needs its token on disk."""

    def test_every_checkout_drops_the_token(self) -> None:
        paths = sorted(WORKFLOWS.glob("*.y*ml"))
        self.assertTrue(paths)
        for path in paths:
            with self.subTest(workflow=path.name):
                text = path.read_text(encoding="utf-8")
                self.assertEqual(unsafe_checkouts(text), [])

    def test_ci_checkouts_are_recognised(self) -> None:
        text = (WORKFLOWS / "ci.yml").read_text(encoding="utf-8")
        self.assertGreaterEqual(len(SAFE_CHECKOUT.findall(text)), 1)

    def test_checkouts_not_in_the_accepted_spelling_are_flagged(self) -> None:
        keeps_token = "steps:\n  - uses: actions/checkout@abc\n  - run: ls\n"
        named = (
            "steps:\n  - name: Get code\n    uses: actions/checkout@abc\n"
            "    with:\n      persist-credentials: false\n"
        )
        quoted = "steps:\n  - uses: 'actions/checkout@abc'\n"
        in_env = (
            "steps:\n  - uses: actions/checkout@abc\n    env:\n"
            "      persist-credentials: false\n"
        )
        glued = (
            "steps:\n  - uses: actions/checkout@abc\n    with:\n"
            "      persist-credentials: false#oops\n"
        )
        in_block_scalar = (
            "steps:\n  - uses: actions/checkout@abc\n    with:\n"
            "      sparse-checkout: |\n        persist-credentials: false\n"
        )
        for workflow in (keeps_token, named, quoted, in_env, glued, in_block_scalar):
            with self.subTest(workflow=workflow):
                self.assertNotEqual(unsafe_checkouts(workflow), [])

    def test_a_safe_checkout_does_not_hide_an_unsafe_one(self) -> None:
        two_jobs = (
            "jobs:\n  a:\n    steps:\n      - uses: actions/checkout@abc\n"
            "        with:\n          persist-credentials: false\n"
            "  b:\n    steps:\n      - uses: actions/checkout@abc\n"
        )
        self.assertEqual(unsafe_checkouts(two_jobs), [9])

    def test_accepted_spellings_pass(self) -> None:
        plain = (
            "steps:\n  - uses: actions/checkout@abc # v1\n    with:\n"
            "      persist-credentials: false # read-only job\n      fetch-depth: 0\n"
        )
        commented_out = "steps:\n  # - uses: actions/checkout@abc\n  - run: ls\n"
        for workflow in (plain, commented_out):
            with self.subTest(workflow=workflow):
                self.assertEqual(unsafe_checkouts(workflow), [])


if __name__ == "__main__":
    unittest.main()
