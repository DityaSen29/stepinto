import pytest

from stepinto.tool import Parameter, Tool, ToolError

GREET = Tool(
    name="greet",
    description="",
    activity="Greeting",
    parameters=(
        Parameter("name", str, "", is_required=True),
        Parameter("times", int, ""),
    ),
    run=lambda name, times=1: f"Hi {name}! " * times,
)


def test_runs_with_the_given_arguments():
    assert GREET.call({"name": "Ada", "times": 2}) == "Hi Ada! Hi Ada! "


@pytest.mark.parametrize(
    ("arguments", "problem"),
    [
        ({}, "needs name"),
        ({"name": 5}, "name must be str"),
        ({"name": "Ada", "times": "2"}, "times must be int"),
        ({"name": "Ada", "times": True}, "times must be int"),
        ({"name": "Ada", "shout": 1}, "no argument called shout"),
    ],
)
def test_explains_wrong_arguments(arguments, problem):
    with pytest.raises(ToolError, match=problem):
        GREET.call(arguments)
