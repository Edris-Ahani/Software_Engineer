"""Automated verification suite for all runnable examples in 094_FastAPI.

Discovers every numbered FastAPI script inside `NNN_*/examples/NNN_*.py`,
executes each script in an isolated subprocess (running its built-in
TestClient / httpx self-verification), and asserts exit code 0 and
non-empty output.
"""

from __future__ import annotations

import os
import subprocess
import sys
import unittest
from pathlib import Path


TOPIC_ROOT = Path(__file__).resolve().parent.parent


def discover_example_scripts() -> list[Path]:
    """Return sorted paths to all numbered chapter example scripts."""
    scripts: list[Path] = []
    for chapter_dir in sorted(TOPIC_ROOT.iterdir()):
        if not chapter_dir.is_dir() or not chapter_dir.name[:3].isdigit():
            continue
        examples_dir = chapter_dir / "examples"
        if not examples_dir.is_dir():
            continue
        for script in sorted(examples_dir.glob("[0-9][0-9][0-9]_*.py")):
            scripts.append(script)
    return scripts


class TestFastAPIChapterExamples(unittest.TestCase):
    """Verify every FastAPI chapter exists and every runnable example succeeds."""

    def test_expected_chapter_count(self) -> None:
        chapters = [
            d for d in sorted(TOPIC_ROOT.iterdir())
            if d.is_dir() and d.name[:3].isdigit()
        ]
        self.assertEqual(
            len(chapters),
            16,
            f"Expected 16 numbered FastAPI chapters, found {len(chapters)}",
        )

    def test_all_chapter_examples_execute_cleanly(self) -> None:
        scripts = discover_example_scripts()
        self.assertGreaterEqual(
            len(scripts),
            35,
            f"Expected at least 35 runnable FastAPI examples, found {len(scripts)}",
        )
        env = os.environ.copy()
        env["PYTHONUTF8"] = "1"
        env["PYTHONIOENCODING"] = "utf-8"

        for script in scripts:
            rel_path = script.relative_to(TOPIC_ROOT).as_posix()
            with self.subTest(example=rel_path):
                result = subprocess.run(
                    [sys.executable, str(script)],
                    cwd=str(TOPIC_ROOT),
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    timeout=30,
                    env=env,
                )
                self.assertEqual(
                    result.returncode,
                    0,
                    msg=(
                        f"FastAPI example failed: {rel_path}\n"
                        f"STDOUT:\n{result.stdout}\n"
                        f"STDERR:\n{result.stderr}"
                    ),
                )
                self.assertTrue(
                    result.stdout.strip(),
                    msg=f"FastAPI example produced empty stdout: {rel_path}",
                )


if __name__ == "__main__":
    unittest.main(verbosity=2)
