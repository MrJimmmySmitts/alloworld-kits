"""The guide's examples run, one after another, as someone reading it would."""

from __future__ import annotations

import re
import unittest
from pathlib import Path
from typing import Any

README = Path(__file__).resolve().parent.parent / "README.md"


class GuideTests(unittest.TestCase):
    @unittest.skipUnless(README.is_file(), "the wheel is tested away from its README")
    def test_every_example_runs(self) -> None:
        examples = re.findall(r"```python\n(.*?)```", README.read_text("utf-8"), re.DOTALL)
        self.assertGreaterEqual(len(examples), 6)
        known: dict[str, Any] = {}
        for example in examples:
            exec(compile(example, "README.md", "exec"), known)


if __name__ == "__main__":
    unittest.main()
