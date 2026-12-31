"""Automated validation suite for 097_OpenWrt_Networking_and_VPN.

Verifies repository standards defined in AGENTS.md:
- Bilingual _Persian.md / _English.md documentation parity
- <div dir="rtl"> wrapper on every Markdown file containing Persian text
- Zero Persian/Arabic characters inside English Markdown, configs, and scripts
- Zero Persian/Arabic characters inside fenced code blocks in all Markdown files
- All relative Markdown links resolve to existing files
- Shell scripts have valid POSIX #!/bin/sh shebangs and no CRLF line endings
- Critical production directives (multihome, mark 65536, list device 'tun1') exist
"""

from pathlib import Path
import re

import pytest

TOPIC_ROOT = Path(__file__).resolve().parent.parent
PERSIAN_CHAR_RE = re.compile(r"[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]")
MD_LINK_RE = re.compile(r"\[[^\]]+\]\(([^)]+)\)")
CODE_FENCE_RE = re.compile(r"```[^\n]*\n(.*?)```", re.DOTALL)


def all_markdown_files() -> list[Path]:
    return sorted(TOPIC_ROOT.rglob("*.md"))


def all_code_and_config_files() -> list[Path]:
    files: list[Path] = []
    for folder in ("configs", "scripts", "tests"):
        target = TOPIC_ROOT / folder
        if target.exists():
            for path in sorted(target.rglob("*")):
                if path.is_file() and "__pycache__" not in path.parts:
                    files.append(path)
    return files


def test_bilingual_markdown_pairs_exist() -> None:
    persian_files = sorted(TOPIC_ROOT.rglob("*_Persian.md"))
    english_files = sorted(TOPIC_ROOT.rglob("*_English.md"))

    assert len(persian_files) >= 11, "Expected root docs + 8 lessons in Persian"
    assert len(persian_files) == len(english_files), "Persian and English doc counts must match"

    for fa_path in persian_files:
        en_path = fa_path.with_name(fa_path.name.replace("_Persian.md", "_English.md"))
        assert en_path.exists(), f"Missing English counterpart for {fa_path.relative_to(TOPIC_ROOT)}"

    for en_path in english_files:
        fa_path = en_path.with_name(en_path.name.replace("_English.md", "_Persian.md"))
        assert fa_path.exists(), f"Missing Persian counterpart for {en_path.relative_to(TOPIC_ROOT)}"


def test_persian_markdown_wrapped_in_rtl_div() -> None:
    for md_path in all_markdown_files():
        text = md_path.read_text(encoding="utf-8")
        if PERSIAN_CHAR_RE.search(text):
            stripped = text.strip()
            assert stripped.startswith('<div dir="rtl">'), (
                f"{md_path.relative_to(TOPIC_ROOT)} contains Persian text and must start with <div dir=\"rtl\">"
            )
            assert stripped.endswith("</div>"), (
                f"{md_path.relative_to(TOPIC_ROOT)} contains Persian text and must end with </div>"
            )


def test_english_markdown_has_no_persian_characters() -> None:
    for en_path in sorted(TOPIC_ROOT.rglob("*_English.md")):
        text = en_path.read_text(encoding="utf-8")
        assert not PERSIAN_CHAR_RE.search(text), (
            f"English doc {en_path.relative_to(TOPIC_ROOT)} must not contain Persian characters"
        )


def test_code_and_config_files_are_strictly_english() -> None:
    code_files = all_code_and_config_files()
    assert len(code_files) >= 14, "Expected 8 configs, 5 scripts, and 1 test file"

    for path in code_files:
        text = path.read_text(encoding="utf-8")
        assert not PERSIAN_CHAR_RE.search(text), (
            f"Code/config file {path.relative_to(TOPIC_ROOT)} contains non-English Persian characters"
        )


def test_fenced_code_blocks_in_markdown_have_no_persian_characters() -> None:
    for md_path in all_markdown_files():
        text = md_path.read_text(encoding="utf-8")
        for match in CODE_FENCE_RE.finditer(text):
            block = match.group(1)
            assert not PERSIAN_CHAR_RE.search(block), (
                f"Fenced code block in {md_path.relative_to(TOPIC_ROOT)} contains Persian characters"
            )


def test_all_relative_markdown_links_resolve() -> None:
    for md_path in all_markdown_files():
        text = md_path.read_text(encoding="utf-8")
        for match in MD_LINK_RE.finditer(text):
            href = match.group(1).strip()
            if href.startswith(("http://", "https://", "#", "mailto:")):
                continue
            target_part = href.split("#", 1)[0]
            resolved = (md_path.parent / target_part).resolve()
            assert resolved.exists(), (
                f"Broken link '{href}' in {md_path.relative_to(TOPIC_ROOT)} -> {resolved}"
            )


def test_shell_scripts_use_posix_shebang_and_lf_newlines() -> None:
    scripts = sorted((TOPIC_ROOT / "scripts").glob("*.sh"))
    assert len(scripts) == 5, "Expected 5 numbered operational scripts"

    for script_path in scripts:
        raw = script_path.read_bytes()
        assert b"\r\n" not in raw, (
            f"OpenWrt script {script_path.name} must use LF line endings, not CRLF"
        )
        first_line = raw.splitlines()[0].decode("utf-8")
        assert first_line == "#!/bin/sh", (
            f"OpenWrt BusyBox script {script_path.name} must start with #!/bin/sh"
        )


def test_critical_production_directives_present() -> None:
    server_conf = (TOPIC_ROOT / "configs" / "001_openvpn_server.conf").read_text(encoding="utf-8")
    assert "multihome" in server_conf
    assert "mark 65536" in server_conf
    assert "tls-crypt-v2" in server_conf
    assert "dh none" in server_conf
    assert "verb 3" in server_conf

    firewall_cfg = (TOPIC_ROOT / "configs" / "005_uci_firewall.example").read_text(encoding="utf-8")
    assert "list device 'tun1'" in firewall_cfg
    assert "option dest_port '1194'" in firewall_cfg

    pbr_cfg = (TOPIC_ROOT / "configs" / "006_uci_pbr.example").read_text(encoding="utf-8")
    assert "option name 'OVPN-Server-Out'" in pbr_cfg
    assert "option chain 'output'" in pbr_cfg
