import json
from collections.abc import Mapping

import pytest

from plugins.workflow.tests.results import assert_silent, read_notice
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
    result = repo.finish()
    assert result.returncode == 2
    assert f"web/a file.ts:2: {WRONG_TYPE}" in result.stderr


def test_is_strict_even_when_the_team_is_not(repo: TemporaryRepo) -> None:
    options = {"strict": False, "noImplicitAny": False, "strictNullChecks": False}
    write_config(repo, "tsconfig.json", {"compilerOptions": options})
    private = "function hide(a): void {\n  console.log(a);\n}\nhide(1);\n"
    repo.write("a.ts", private + "export const size: number = null;\n")
    errors = repo.finish().stderr
    assert "a.ts:1: Parameter 'a' implicitly has an 'any' type. (TS7006)" in errors
    assert "a.ts:5: Type 'null' is not assignable to type 'number'." in errors


def test_exempts_old_untyped_functions(repo: TemporaryRepo) -> None:
    repo.add_to_main("add.ts", OLD_ADD)
    repo.write("add.ts", SIZE + OLD_ADD.replace("a + b", "b + a"))
    assert_silent(repo.finish())


def test_reports_a_parameter_added_to_an_old_function(repo: TemporaryRepo) -> None:
    repo.add_to_main("add.ts", OLD_ADD)
    repo.write("add.ts", OLD_ADD.replace("a, b", "a, b, c"))
    errors = repo.finish().stderr
    assert "add.ts:1: Parameter 'c' implicitly has an 'any' type." in errors
    assert "Parameter 'a'" not in errors


def test_uses_the_nearest_config(repo: TemporaryRepo) -> None:
    paths = {"compilerOptions": {"paths": {"@/*": ["./src/*"]}}}
    write_config(repo, "web/tsconfig.json", paths)
    repo.write("web/src/size.ts", SIZE)
    repo.write("web/src/a.ts", 'import { size } from "@/size";\nconsole.log(size);\n')
    assert_silent(repo.finish())


def test_follows_references_between_projects(repo: TemporaryRepo) -> None:
    write_config(repo, "app/tsconfig.json", SOLUTION)
    write_config(repo, "app/tsconfig.app.json", APP)
    write_config(repo, "lib/tsconfig.json", LIBRARY)
    repo.write("lib/size.ts", SIZE)
    use = 'import { size } from "../../lib/size";\n'
    repo.write("app/src/a.ts", use + "export const name: string = size;\n")
    errors = repo.finish().stderr
    assert "app/src/a.ts:2: Type 'number' is not assignable to type 'string'" in errors
    assert "a.ts:1" not in errors


def test_accepts_options_from_older_versions(repo: TemporaryRepo) -> None:
    options = {"baseUrl": ".", "moduleResolution": "node", "target": "es5"}
    write_config(repo, "tsconfig.json", {"compilerOptions": options})
    repo.write("web/size.ts", SIZE)
    repo.write("a.ts", 'import { size } from "web/size";\nconsole.log(size);\n')
    assert_silent(repo.finish())


def test_finds_global_types_in_the_projects_packages(repo: TemporaryRepo) -> None:
    repo.write("node_modules/@types/thing/index.d.ts", "declare const thing: number;\n")
    repo.write("a.ts", "console.log(thing);\n")
    assert_silent(repo.finish())


def test_exempts_old_problems_that_involve_packages(repo: TemporaryRepo) -> None:
    repo.write("node_modules/thing/index.js", "exports.thing = 1;\n")
    use = 'import { thing } from "thing";\nconsole.log(thing);\n'
    repo.add_to_main("a.ts", use)
    repo.write("a.ts", use + "console.log(1);\n")
    assert_silent(repo.finish())


def test_skips_a_project_without_a_config(repo: TemporaryRepo) -> None:
    (repo.path / "tsconfig.json").unlink()
    repo.write("a.ts", WRONG)
    result = repo.finish()
    assert result.returncode == 0
    assert "TypeScript needs a tsconfig.json to check a.ts" in read_notice(result)


def test_skips_a_project_without_installed_packages(repo: TemporaryRepo) -> None:
    (repo.path / "node_modules").rmdir()
    repo.write("a.ts", WRONG)
    result = repo.finish()
    assert result.returncode == 0
    notice = read_notice(result)
    assert "TypeScript needs the packages for tsconfig.json in node_modules" in notice


def test_skips_a_file_that_the_config_leaves_out(repo: TemporaryRepo) -> None:
    write_config(repo, "tsconfig.json", {"include": ["src"]})
    repo.write("a.ts", WRONG)
    result = repo.finish()
    assert result.returncode == 0
    assert "TypeScript skipped a.ts: tsconfig.json leaves it out" in read_notice(result)


@pytest.mark.parametrize("config", ['{\n  "extends": "./no.json"\n}\n', "{\n  [\n}\n"])
def test_skips_a_broken_config(repo: TemporaryRepo, config: str) -> None:
    repo.add_to_main("tsconfig.json", config)
    repo.write("a.ts", WRONG)
    result = repo.finish()
    assert result.returncode == 0
    assert "TypeScript could not read tsconfig.json" in read_notice(result)


def test_reports_a_missing_compiler_without_blocking(repo: TemporaryRepo) -> None:
    repo.remove_tools()
    repo.write("a.ts", WRONG)
    result = repo.finish()
    assert result.returncode == 0
    assert "TypeScript could not run" in read_notice(result)


def test_ignores_options_that_print_extra_output(repo: TemporaryRepo) -> None:
    write_config(repo, "tsconfig.json", {"compilerOptions": {"traceResolution": True}})
    repo.write("size.ts", SIZE)
    repo.write("a.ts", 'import { size } from "./size";\nconsole.log(size);\n')
    assert_silent(repo.finish())
