from plugins.workflow.tests.flowchart_page import Step, read_page
from plugins.workflow.tests.temporary_repo import TemporaryRepo

AWKWARD = 'echo "a" <b> && c & d </script><script>alert(1)</script> <!--<script>'


def test_shows_the_commands_of_this_repo(repo: TemporaryRepo) -> None:
    repo.configure("make lint", "make types", team_pipeline="make ci")
    commands = read_page(repo).chart["commands"]
    assert commands["quick_checks"] == ["make lint", "make types"]
    assert commands["team_pipeline"] == ["make ci"]
    assert commands["install_command"] == []


def test_shows_commands_with_special_characters(repo: TemporaryRepo) -> None:
    repo.configure(AWKWARD, team_pipeline="make '\\''a\\n'\\''")
    page = read_page(repo)
    assert page.chart["commands"]["quick_checks"] == [AWKWARD]
    assert page.chart["commands"]["team_pipeline"] == ["make 'a\\n'"]
    assert page.tags.count("script") == 2


def test_treats_a_blank_setting_as_not_set(repo: TemporaryRepo) -> None:
    repo.configure("make lint", team_pipeline=" \n")
    assert read_page(repo).chart["commands"]["team_pipeline"] == []


def test_loads_nothing_from_the_internet(repo: TemporaryRepo) -> None:
    page = read_page(repo)
    text = (repo.config.parent / "workflow.html").read_text()
    assert page.loaded == []
    assert "@import" not in text
    assert "url(" not in text


def test_covers_each_route(repo: TemporaryRepo) -> None:
    routes = [route["id"] for route in read_page(repo).chart["routes"]]
    assert routes == ["ticket", "spec", "finish", "subagent", "review", "push"]


def test_every_step_can_be_reached(repo: TemporaryRepo) -> None:
    for route in read_page(repo).chart["routes"]:
        targets = {arrow["to"] for step in route["steps"] for arrow in step["next"]}
        first, *others = [step["id"] for step in route["steps"]]
        assert first == f"{route['id']}-start"
        assert targets - {first} == set(others)


def test_every_check_says_what_happens_if_it_fails(repo: TemporaryRepo) -> None:
    for step in list_steps(repo):
        assert step["runs"]
        assert step["kind"] != "check" or step.get("fails")


def test_puts_each_step_in_its_own_place(repo: TemporaryRepo) -> None:
    places = [
        (step["id"].split("-")[0], step["column"], step["row"])
        for step in list_steps(repo)
    ]
    assert len(places) == len(set(places))


def test_names_only_known_settings_kinds_and_routes(repo: TemporaryRepo) -> None:
    chart = read_page(repo).chart
    routes = {route["id"] for route in chart["routes"]}
    steps = list_steps(repo)
    assert {step["kind"] for step in steps} == set(chart["kinds"])
    assert {step["see"] for step in steps if "see" in step} <= routes
    names = {name for step in steps for name in step.get("commands", [])}
    assert names == set(chart["commands"])


def list_steps(repo: TemporaryRepo) -> list[Step]:
    return [step for route in read_page(repo).chart["routes"] for step in route["steps"]]
