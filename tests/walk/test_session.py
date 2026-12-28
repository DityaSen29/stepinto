"""Each test plays a walk. The right answer is always number 1."""

from fakes import says

from stepinto.models.base import LimitReachedError, ModelError
from stepinto.walk import walk
from stepinto.walk.explainer import Explainer

RECURSIVE = """\
def ping():
    pong()


def pong():
    ping()


def third(): ...


def fourth(): ...
"""


def test_finishes_a_walk_over_every_step(play):
    shown = play("1", "over", "1", "over", "1", "over")
    assert "[ok] Yes, clean()  notes.py:10" in shown
    assert "[ok] Walk finished. You guessed 3 of 3 right." in shown


def test_code_after_the_call_stays_hidden(play):
    shown = play("1", "quit")
    assert "text = clean(text)" in shown
    assert "print(text)" not in shown
    assert "shout" not in shown.partition("Yes, clean()")[2]


def test_wrong_guess_gives_the_answer_kindly(play):
    shown = play("2", "quit")
    assert "[~] Not quite. It goes to clean()" in shown
    assert "You guessed 0 of 1 right." in shown


def test_skipping_is_not_a_wrong_guess(play):
    shown = play("skip", "quit")
    assert "Skipped. It goes to clean()" in shown
    assert "You didn't make any guesses." in shown


def test_into_goes_deeper_and_comes_back(play):
    shown = play("1", "into", "1", "into", "quit")
    assert "`-> clean(text)" in shown
    assert "strip() doesn't call anything else in this repo." in shown
    assert "return text.strip()" in shown
    assert "clean() has nothing new left to call in this repo." in shown
    assert shown.rstrip().count("main(text, loud)") == 3


def test_out_returns_to_the_caller(play):
    assert "step 2 of" in play("1", "into", "out", "quit")
    assert "step 3 of" in play("1", "into", "1", "out", "quit")


def test_out_is_not_offered_at_the_start(play):
    assert "Type one of these:" in play("out", "quit")


def test_says_when_a_call_only_sometimes_happens(play):
    shown = play("1", "over", "1", "over", "1", "over")
    assert shown.count("This call only happens if `loud`.") == 1


def test_lists_library_calls(play):
    assert "calls on the way: print()" in play("1", "over", "1", "quit")


def test_unknown_calls_are_never_called_certain(play):
    code = (
        "def main(f):\n    f()\n    f(1).run()\n    helper()\n\n\ndef helper(): ...\n"
    )
    assert "where these go: f(), ...run()" in play("1", "over", code=code)


def test_does_not_ask_what_is_already_on_the_screen(play):
    code = "def main():\n    a(b())\n\n\ndef a(x): ...\n\n\ndef b(): ...\n"
    shown = play("1", "over", "over", code=code)
    assert "The code above also calls a()" in shown
    assert "You guessed 1 of 1 right." in shown


def test_class_without_init_cannot_be_entered(play):
    code = "class A: ...\n\n\ndef main():\n    A()\n\n\ndef other(): ...\n"
    assert "Type one of these:" in play("1", "into", "over", code=code)


def test_a_loop_of_calls_still_ends(play):
    lines = ["1", "into"] * walk.MAX_STEPS
    shown = play(*lines, code=RECURSIVE, start="ping")
    assert f"step {walk.MAX_STEPS} of up to {walk.MAX_STEPS}" in shown
    assert "Walk finished. You guessed 8 of 8 right." in shown


def test_ctrl_c_and_end_of_input_leave_the_walk(play):
    assert "Walk stopped." in play(KeyboardInterrupt())
    assert "Walk stopped." in play()


def test_explains_with_one_request_for_each_guess(play):
    assert "Because." in play("1", "over", "1", "quit")
    assert len(play.model.requests) == 2
    [question] = play.model.requests[0][0]
    assert "text = clean(text)" in question.text
    assert "return strip(text)" in question.text


def test_tells_the_model_when_the_call_happens(play):
    play("skip", "over", "skip", "quit")
    [first], [second] = (request[0] for request in play.model.requests)
    assert "This happens every time" in first.text
    assert "This happens if `loud`." in second.text


def test_walk_continues_when_explanations_fail(play):
    error = ModelError("Gemini is offline.")
    shown = play("1", "over", "1", "over", "1", "over", replies=[error])
    assert shown.count("[x] Gemini is offline.") == 1
    assert "You can keep walking without explanations." in shown
    assert "You guessed 3 of 3 right." in shown
    assert len(play.model.requests) == 1


def test_explanations_return_after_a_short_limit(play):
    error = LimitReachedError("The free limit is used up.", 30)
    shown = play("1", "over", "1", "quit", replies=[error, says("Because.")])
    assert "[~] The free limit is used up. You can keep walking" in shown
    assert "Because." in shown


def test_ctrl_c_skips_one_explanation(play, monkeypatch):
    def stop(self, caller, step, show_progress):
        raise KeyboardInterrupt

    monkeypatch.setattr(Explainer, "explain", stop)
    shown = play("1", "over", "1", "quit")
    assert shown.count("Explanation skipped.") == 2


def test_made_up_references_are_removed(play):
    shown = play("1", "quit", replies=[says("See fake.py:99.")])
    assert "fake.py" not in shown
