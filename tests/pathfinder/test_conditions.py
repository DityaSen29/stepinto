import pytest


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        ("helper()", None),
        ("if helper(): pass", None),
        ("if ready:\n        helper()", "if `ready`"),
        ("if ready: pass\n    else: helper()", "unless `ready`"),
        ("if a: pass\n    elif b: helper()", "if `b`"),
        ("if a:\n        if b: helper()", "if `b`"),
        ("if a: pass\n    helper()", None),
        ("x = helper() if ready else 1", "if `ready`"),
        ("x = 1 if ready else helper()", "unless `ready`"),
        ("try: pass\n    except OSError: helper()", "after `OSError` is raised"),
        ("try: pass\n    except: helper()", "after an error is raised"),
        ("match x:\n        case 1: helper()", "if `x` matches `1`"),
    ],
)
def test_says_when_a_call_happens(calls_from, body, expected):
    code = f"def helper(): ...\ndef start(x, a, b, ready):\n    {body}\n"
    [call] = calls_from(code)
    assert call.condition == expected
