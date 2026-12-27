import json
from collections.abc import Mapping
from pathlib import Path

import pytest

from plugins.workflow.tests.results import assert_silent
from plugins.workflow.tests.temporary_repo import TemporaryRepo

WRONG = 'export const size: number = "big";\n'
WRONG_TYPE = "Type 'string' is not assignable to type 'number'. (TS2322)"
OLD_ADD = "export function add(a, b) {\n  return a + b;\n}\n"
SIZE = "export const size: number = 1;\n"
SOLUTION = {"files": [], "references": [{"path": "./tsconfig.app.json"}]}
APP = {"include": ["src"], "references": [{"path": "../lib"}]}
LIBRARY = {"compilerOptions": {"composite": True, "outDir": "dist"}}


def write_config(repo: TemporaryRepo, path: str, config: Mapping[str, object]) -> None:
    repo.add_to_main(path, json.dumps(config, indent=2) + "\n")


def test_reports_a_wrong_type(repo: TemporaryRepo) -> None:
    repo.write("web/a file.ts", SIZE.replace("size", "first") + WRONG)
    result = repo.check_typescript("web/a file.ts")
    assert f"web/a file.ts:2: {WRONG_TYPE}" in result.stdout


def test_is_strict_even_when_the_team_is_not(repo: TemporaryRepo) -> None:
    options = {"strict": False, "noImplicitAny": False, "strictNullChecks": False}
    write_config(repo, "tsconfig.json", {"compilerOptions": options})
    private = "function hide(a): void {\n  console.log(a);\n}\nhide(1);\n"
    repo.write("a.ts", private + "export const size: number = null;\n")
    errors = repo.check_typescript("a.ts").stdout
    assert "a.ts:1: Parameter 'a' implicitly has an 'any' type. (TS7006)" in errors
    assert "a.ts:5: Type 'null' is not assignable to type 'number'." in errors


def test_exempts_old_untyped_functions(repo: TemporaryRepo) -> None:
    repo.add_to_main("add.ts", OLD_ADD)
    repo.write("add.ts", SIZE + OLD_ADD.replace("a + b", "b + a"))
    assert_silent(repo.check_typescript("add.ts"))


def test_reports_a_parameter_added_to_an_old_function(repo: TemporaryRepo) -> None:
    repo.add_to_main("add.ts", OLD_ADD)
    repo.write("add.ts", OLD_ADD.replace("a, b", "a, b, c"))
    errors = repo.check_typescript("add.ts").stdout
    assert "add.ts:1: Parameter 'c' implicitly has an 'any' type." in errors
    assert "Parameter 'a'" not in errors


def test_uses_the_nearest_config(repo: TemporaryRepo) -> None:
    paths = {"compilerOptions": {"paths": {"@/*": ["./src/*"]}}}
    write_config(repo, "web/tsconfig.json", paths)
    repo.write("web/src/size.ts", SIZE)
    repo.write("web/src/a.ts", 'import { size } from "@/size";\nconsole.log(size);\n')
    assert_silent(repo.check_typescript("web/src/size.ts", "web/src/a.ts"))


def test_follows_references_between_projects(repo: TemporaryRepo) -> None:
    write_config(repo, "app/tsconfig.json", SOLUTION)
    write_config(repo, "app/tsconfig.app.json", APP)
    write_config(repo, "lib/tsconfig.json", LIBRARY)
    repo.write("lib/size.ts", SIZE)
    use = 'import { size } from "../../lib/size";\n'
    repo.write("app/src/a.ts", use + "export const name: string = size;\n")
    errors = repo.check_typescript("lib/size.ts", "app/src/a.ts").stdout
    assert "app/src/a.ts:2: Type 'number' is not assignable to type 'string'" in errors
    assert "a.ts:1" not in errors


def test_accepts_options_from_older_versions(repo: TemporaryRepo) -> None:
    options = {"baseUrl": ".", "moduleResolution": "node", "target": "es5"}
    write_config(repo, "tsconfig.json", {"compilerOptions": options})
    repo.write("web/size.ts", SIZE)
    repo.write("a.ts", 'import { size } from "web/size";\nconsole.log(size);\n')
    assert_silent(repo.check_typescript("web/size.ts", "a.ts"))


def test_finds_global_types_in_the_projects_packages(repo: TemporaryRepo) -> None:
    repo.write("node_modules/@types/thing/index.d.ts", "declare const thing: number;\n")
    repo.write("a.ts", "console.log(thing);\n")
    assert_silent(repo.check_typescript("a.ts"))


def test_exempts_old_problems_that_involve_packages(repo: TemporaryRepo) -> None:
    repo.write("node_modules/thing/index.js", "exports.thing = 1;\n")
    use = 'import { thing } from "thing";\nconsole.log(thing);\n'
    repo.add_to_main("a.ts", use)
    repo.write("a.ts", use + "console.log(1);\n")
    assert_silent(repo.check_typescript("a.ts"))


def test_skips_a_project_without_a_config(repo: TemporaryRepo) -> None:
    (repo.path / "tsconfig.json").unlink()
    repo.write("a.ts", WRONG)
    result = repo.check_typescript("a.ts")
    assert result.stdout == ""
    assert "TypeScript needs a tsconfig.json to check a.ts" in result.stderr


def test_skips_a_project_without_installed_packages(repo: TemporaryRepo) -> None:
    (repo.path / "node_modules").rmdir()
    repo.write("a.ts", WRONG)
    result = repo.check_typescript("a.ts")
    assert result.stdout == ""
    notice = result.stderr
    assert "TypeScript needs the packages for tsconfig.json in node_modules" in notice


def test_skips_a_file_that_the_config_leaves_out(repo: TemporaryRepo) -> None:
    write_config(repo, "tsconfig.json", {"include": ["src"]})
    repo.write("a.ts", WRONG)
    result = repo.check_typescript("a.ts")
    assert result.stdout == ""
    assert "TypeScript skipped a.ts: tsconfig.json leaves it out" in result.stderr


@pytest.mark.parametrize("config", ['{\n  "extends": "./no.json"\n}\n', "{\n  [\n}\n"])
def test_skips_a_broken_config(repo: TemporaryRepo, config: str) -> None:
    repo.add_to_main("tsconfig.json", config)
    repo.write("a.ts", WRONG)
    result = repo.check_typescript("a.ts")
    assert result.stdout == ""
    assert "TypeScript could not read tsconfig.json" in result.stderr


def test_reports_a_missing_compiler_without_blocking(repo: TemporaryRepo) -> None:
    repo.remove_tools()
    repo.write("a.ts", WRONG)
    result = repo.check_typescript("a.ts")
    assert result.stdout == ""
    assert "TypeScript could not run" in result.stderr


def test_ignores_options_that_print_extra_output(repo: TemporaryRepo) -> None:
    write_config(repo, "tsconfig.json", {"compilerOptions": {"traceResolution": True}})
    repo.write("size.ts", SIZE)
    repo.write("a.ts", 'import { size } from "./size";\nconsole.log(size);\n')
    assert_silent(repo.check_typescript("size.ts", "a.ts"))


def test_reports_a_problem_caused_by_a_changed_sibling_package(
    repo: TemporaryRepo,
) -> None:
    (repo.path / "node_modules" / "@m").mkdir()
    (repo.path / "node_modules" / "@m" / "lib").symlink_to("../../lib")
    repo.add_to_main("lib/index.ts", SIZE)
    use = 'import { size } from "@m/lib";\nexport const width: number = size;\n'
    repo.add_to_main("app/a.ts", use)
    repo.write("lib/index.ts", SIZE.replace("number = 1", 'string = "1"'))
    repo.write("app/a.ts", use + "console.log(width);\n")
    assert (
        f"app/a.ts:2: {WRONG_TYPE}"
        in repo.check_typescript("lib/index.ts", "app/a.ts").stdout
    )


def test_reports_a_crash_without_blocking(repo: TemporaryRepo, tmp_path: Path) -> None:
    _ = (tmp_path / "node").write_text("#!/bin/sh\nexit 134\n")
    (tmp_path / "node").chmod(0o755)
    repo.env["PATH"] = f"{tmp_path}:{repo.env['PATH']}"
    repo.write("a.ts", WRONG)
    result = repo.check_typescript("a.ts")
    assert "TypeScript could not run" in result.stderr


def test_checks_declaration_files(repo: TemporaryRepo) -> None:
    repo.write("a.d.ts", "export declare const a: Missing;\n")
    assert (
        "a.d.ts:1: Cannot find name 'Missing'."
        in repo.check_typescript("a.d.ts").stdout
    )


def test_checks_types_when_the_team_turns_them_off(repo: TemporaryRepo) -> None:
    write_config(repo, "tsconfig.json", {"compilerOptions": {"noCheck": True}})
    repo.write("a.ts", WRONG)
    assert f"a.ts:1: {WRONG_TYPE}" in repo.check_typescript("a.ts").stdout


def test_accepts_importing_a_stylesheet(repo: TemporaryRepo) -> None:
    repo.add_to_main("style.css", "a {}\n")
    repo.write("a.ts", 'import "./style.css";\n')
    assert_silent(repo.check_typescript("a.ts"))


def test_exempts_old_problems_that_involve_ignored_files(repo: TemporaryRepo) -> None:
    repo.add_to_main(".gitignore", "node_modules\n.venv\nmade\n")
    repo.write("made/size.ts", SIZE)
    use = 'import { size } from "./made/size";\nexport const name: string = size;\n'
    repo.add_to_main("a.ts", use)
    repo.write("a.ts", use + "console.log(1);\n")
    assert_silent(repo.check_typescript("a.ts"))


def test_exempts_old_problems_when_the_config_is_new(repo: TemporaryRepo) -> None:
    repo.add_to_main("web/a.ts", WRONG)
    repo.write("web/tsconfig.json", "{}\n")
    repo.write("web/a.ts", WRONG + "console.log(1);\n")
    result = repo.check_typescript("web/a.ts")
    assert (result.returncode, result.stdout) == (0, "")


def test_exempts_old_problems_that_involve_deleted_files(repo: TemporaryRepo) -> None:
    repo.add_to_main("lib/size.ts", SIZE)
    use = 'import { size } from "./lib/size";\n'
    repo.add_to_main("a.ts", use + "export const name: string = size;\n")
    (repo.path / "lib" / "size.ts").unlink()
    (repo.path / "lib").rmdir()
    repo.write("a.ts", WRONG + "export const name: string = size;\n")
    errors = repo.check_typescript("a.ts").stdout
    assert f"a.ts:1: {WRONG_TYPE}" in errors
    assert "a.ts:2" not in errors


def test_skips_a_project_with_packages_missing(repo: TemporaryRepo) -> None:
    write_config(repo, "web/package.json", {"dependencies": {"express": "5"}})
    write_config(repo, "web/tsconfig.json", {})
    repo.write("web/a.ts", 'import express from "express";\nconsole.log(express);\n')
    result = repo.check_typescript("web/a.ts")
    assert result.stdout == ""
    assert "TypeScript needs the packages for web/tsconfig.json" in result.stderr


def test_follows_references_to_references(repo: TemporaryRepo) -> None:
    middle = {"files": [], "references": [{"path": "./tsconfig.app.json"}]}
    write_config(repo, "tsconfig.json", {**SOLUTION, "references": [{"path": "./b"}]})
    write_config(repo, "b/tsconfig.json", middle)
    write_config(repo, "b/tsconfig.app.json", {"include": ["../src"]})
    repo.write("src/a.ts", WRONG)
    assert f"src/a.ts:1: {WRONG_TYPE}" in repo.check_typescript("src/a.ts").stdout


def test_checks_files_that_the_config_only_imports(repo: TemporaryRepo) -> None:
    write_config(repo, "tsconfig.json", {"files": ["index.ts"]})
    repo.write("index.ts", 'import "./a";\n')
    repo.write("a.ts", WRONG)
    assert f"a.ts:1: {WRONG_TYPE}" in repo.check_typescript("index.ts", "a.ts").stdout
