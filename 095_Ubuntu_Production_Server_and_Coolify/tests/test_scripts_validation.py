"""Automated verification suite for 095_Ubuntu_Production_Server_and_Coolify.

Validates:
1. All expected numbered modular scripts (001 through 012), library, config
   template, and bootstrap orchestrator exist.
2. Every shell script and env template uses Unix LF line endings (zero CRLF),
   which prevents `$'\r': command not found` errors on Ubuntu servers.
3. Zero Persian/Arabic characters exist in any script, config, or Python test.
4. Critical production and Coolify safety guards are present (PermitRootLogin
   prohibit-password, sshd -t validation, Ubuntu 24.04 ssh.socket blank
   ListenStream= override, SSH-2.0 banner check, automatic rollback).
5. When a working Bash interpreter is available (Git Bash or WSL), runs
   `bash -n` syntax validation on every shell script and executes
   `bootstrap.sh --dry-run` end-to-end asserting a clean final terminal report.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import unittest
from pathlib import Path


TOPIC_ROOT = Path(__file__).resolve().parent.parent
FA_RE = re.compile(r"[\u0600-\u06FF]")

EXPECTED_SCRIPTS = [
    "001_preflight_check.sh",
    "002_system_base.sh",
    "003_swap_and_journald.sh",
    "004_kernel_sysctl.sh",
    "005_user_and_ssh_hardening.sh",
    "006_firewall_ufw.sh",
    "007_fail2ban_setup.sh",
    "008_docker_setup.sh",
    "009_install_coolify.sh",
    "010_change_ssh_port.sh",
    "011_post_install_audit.sh",
    "012_lockdown_after_domain.sh",
]


def find_working_bash() -> str | None:
    """Return a working bash executable path if Git Bash or Unix bash is available."""
    candidates = [
        r"C:\Program Files\Git\usr\bin\bash.exe",
        r"C:\Program Files\Git\bin\bash.exe",
    ]
    which_bash = shutil.which("bash")
    if which_bash and "system32" not in which_bash.lower() and "windowsapps" not in which_bash.lower():
        candidates.insert(0, which_bash)

    for candidate in candidates:
        if os.path.isfile(candidate):
            proc = subprocess.run(
                [candidate, "-c", "echo OK"],
                capture_output=True,
                text=True,
                timeout=10,
            )
            if proc.returncode == 0 and proc.stdout.strip() == "OK":
                return candidate
    return None


class TestUbuntuCoolifyScripts(unittest.TestCase):
    """Static, hygiene, syntax, and dry-run tests for the Ubuntu/Coolify toolkit."""

    def test_expected_files_exist(self) -> None:
        self.assertTrue((TOPIC_ROOT / "bootstrap.sh").is_file())
        self.assertTrue((TOPIC_ROOT / "lib" / "common.sh").is_file())
        self.assertTrue((TOPIC_ROOT / "config" / "server.env.example").is_file())
        for name in EXPECTED_SCRIPTS:
            self.assertTrue(
                (TOPIC_ROOT / "scripts" / name).is_file(),
                f"Missing modular script: scripts/{name}",
            )

    def test_unix_lf_line_endings_and_english_only_code(self) -> None:
        files = [
            TOPIC_ROOT / "bootstrap.sh",
            TOPIC_ROOT / "lib" / "common.sh",
            TOPIC_ROOT / "config" / "server.env.example",
            *[TOPIC_ROOT / "scripts" / name for name in EXPECTED_SCRIPTS],
        ]
        for path in files:
            rel = path.relative_to(TOPIC_ROOT).as_posix()
            raw = path.read_bytes()
            with self.subTest(file=rel):
                self.assertNotIn(
                    b"\r\n",
                    raw,
                    f"CRLF line endings detected in {rel}; Ubuntu Bash requires Unix LF!",
                )
                text = raw.decode("utf-8")
                self.assertIsNone(
                    FA_RE.search(text),
                    f"Non-English Persian/Arabic character detected in {rel}",
                )

    def test_critical_coolify_and_zero_disconnect_safety_guards(self) -> None:
        ssh_harden = (TOPIC_ROOT / "scripts" / "005_user_and_ssh_hardening.sh").read_text(encoding="utf-8")
        self.assertIn("00-production-hardening.conf", ssh_harden)
        self.assertIn("PermitRootLogin prohibit-password", ssh_harden)
        self.assertIn("has_valid_authorized_key", ssh_harden)

        ssh_port = (TOPIC_ROOT / "scripts" / "010_change_ssh_port.sh").read_text(encoding="utf-8")
        self.assertIn("00-ssh-port.conf", ssh_port)
        self.assertIn("ListenStream=", ssh_port)
        self.assertIn("verify_ssh_port_banner", ssh_port)
        self.assertIn("rollback_ssh_port_config", ssh_port)
        self.assertIn("Phase A", ssh_port)
        self.assertIn("Phase B", ssh_port)

        common = (TOPIC_ROOT / "lib" / "common.sh").read_text(encoding="utf-8")
        self.assertIn("sshd -t", common)
        self.assertIn("SSH-*", common)
        self.assertIn("FINAL EXECUTION REPORT", common)

        sysctl = (TOPIC_ROOT / "scripts" / "004_kernel_sysctl.sh").read_text(encoding="utf-8")
        self.assertIn("net.ipv4.ip_forward = 1", sysctl)

    def test_bash_syntax_and_bootstrap_dry_run(self) -> None:
        bash_bin = find_working_bash()
        if bash_bin is None:
            self.skipTest("No native Git Bash or POSIX bash binary found on this host.")

        sh_files = [
            TOPIC_ROOT / "bootstrap.sh",
            TOPIC_ROOT / "lib" / "common.sh",
            *[TOPIC_ROOT / "scripts" / name for name in EXPECTED_SCRIPTS],
        ]
        for path in sh_files:
            rel = path.relative_to(TOPIC_ROOT).as_posix()
            with self.subTest(syntax_check=rel):
                res = subprocess.run(
                    [bash_bin, "-n", str(path)],
                    capture_output=True,
                    text=True,
                    timeout=15,
                )
                self.assertEqual(
                    res.returncode,
                    0,
                    f"bash -n failed for {rel}:\n{res.stderr}",
                )

        env = os.environ.copy()
        bash_dir = os.path.dirname(bash_bin)
        if bash_dir:
            env["PATH"] = bash_dir + os.pathsep + env.get("PATH", "")

        # Execute full bootstrap.sh in --dry-run mode with a custom --ssh-port override.
        dry_run = subprocess.run(
            [bash_bin, str(TOPIC_ROOT / "bootstrap.sh"), "--dry-run", "--ssh-port", "2244"],
            cwd=str(TOPIC_ROOT),
            capture_output=True,
            text=True,
            timeout=30,
            env=env,
        )
        self.assertEqual(
            dry_run.returncode,
            0,
            f"bootstrap.sh --dry-run failed:\nSTDOUT:\n{dry_run.stdout}\nSTDERR:\n{dry_run.stderr}",
        )
        self.assertIn("FINAL EXECUTION REPORT", dry_run.stdout)
        self.assertIn("PASS=11", dry_run.stdout)
        self.assertIn("FAIL=0", dry_run.stdout)
        self.assertIn("2244", dry_run.stdout)

        # Verify reserved Coolify port (8000) is safely rejected in preflight.
        bad_port = subprocess.run(
            [bash_bin, str(TOPIC_ROOT / "bootstrap.sh"), "--dry-run", "--only", "001", "--ssh-port", "8000"],
            cwd=str(TOPIC_ROOT),
            capture_output=True,
            text=True,
            timeout=20,
            env=env,
        )
        self.assertNotEqual(bad_port.returncode, 0, "Reserved Coolify port 8000 should be rejected.")
        self.assertIn("FAIL=1", bad_port.stdout)

        # Also test dry-run of standalone post-domain lockdown script.
        lockdown = subprocess.run(
            [bash_bin, str(TOPIC_ROOT / "scripts" / "012_lockdown_after_domain.sh"), "--dry-run", "--close-old-ssh"],
            cwd=str(TOPIC_ROOT),
            capture_output=True,
            text=True,
            timeout=20,
            env=env,
        )
        self.assertEqual(
            lockdown.returncode,
            0,
            f"012_lockdown_after_domain.sh --dry-run failed:\n{lockdown.stdout}\n{lockdown.stderr}",
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
