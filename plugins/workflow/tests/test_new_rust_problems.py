from pathlib import Path

import pytest

from plugins.workflow.tests.results import assert_silent, read_notice
from plugins.workflow.tests.temporary_repo import TemporaryRepo

CARGO = '[package]\nname = "app"\nversion = "0.1.0"\nedition = "2021"\n'
CALLS = "    call();\n" * 40
RUST = f"#![deny(warnings)]\npub fn call() {{}}\npub fn old_long() {{\n{CALLS}}}\n"
NESTED_RUST = (
    "pub fn deep(b: bool) {\n    if b {\n        for _ in 0..2 {\n"
    "            if b {\n                call();\n            }\n        }\n    }\n}\n"
)


@pytest.fixture
def rust(tmp_path: Path, plugin_data: Path) -> TemporaryRepo:
    repo = TemporaryRepo(tmp_path / "rust", plugin_data)
    repo.write("app/Cargo.toml", CARGO)
    repo.write("app/src/lib.rs", RUST)
    repo.write(".gitignore", "target\nCargo.lock\n")
    repo.start_branch()
    return repo


def test_exempts_old_problems(rust: TemporaryRepo) -> None:
    grown = RUST.replace("old_long() {", "old_long() {\n    call();")
    rust.write("app/src/lib.rs", grown + "pub fn small() {}\n")
    assert_silent(rust.check_rust("app"))


def test_reports_only_new_problems(rust: TemporaryRepo) -> None:
    fresh = "pub fn fresh() {\n" + "    call();\n" * 11 + "}\n"
    rust.write("app/src/lib.rs", RUST + fresh + NESTED_RUST)
    errors = rust.check_rust("app").stdout
    assert (
        "app/src/lib.rs: this function has too many lines (limit 10): fn fresh"
        in errors
    )
    assert "app/src/lib.rs: this block is too nested" in errors
    assert "old_long" not in errors


def test_only_new_problems_block_at_finish(rust: TemporaryRepo) -> None:
    fresh = "pub fn fresh() {\n" + "    call();\n" * 11 + "}\n"
    rust.write("app/src/lib.rs", RUST + fresh)
    result = rust.finish()
    assert result.returncode == 2
    assert "too many lines (limit 10): fn fresh" in result.stderr
    assert "old_long" not in result.stderr


def test_reports_code_that_does_not_compile_as_skipped(rust: TemporaryRepo) -> None:
    rust.write("app/src/lib.rs", "pub fn broken() -> u8 {}\n")
    reason = "cargo clippy in app could not run: error: could not compile `app`"
    assert reason in rust.check_rust("app").stderr


def test_reports_a_workspace_that_cannot_be_read(rust: TemporaryRepo) -> None:
    rust.write("app/Cargo.toml", "[\n")
    rust.write("app/src/lib.rs", RUST + "pub fn small() {}\n")
    assert "cargo clippy in ./app/src/ could not run: " in read_notice(rust.finish())
    rust.commit()
    result = rust.push("git push")
    assert result.returncode == 2
    assert "cargo clippy in ./app/src/ could not run: " in result.stderr
