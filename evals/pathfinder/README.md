# Path finder checks

The path finder reads Python code and works out which function each call reaches. These two checks measure how often it's right, using Click and python-dotenv at fixed versions.

| Check | Calls inside the repos found | Wrong when it was certain |
|---|---|---|
| Hand-written answers, 20 random functions | 26 of 28 (93%) | 0 of 26 |
| Calls recorded from the repos' own tests | 527 of 627 (84%) | 7 of 534 (1.3%) |

Our limits were at least 80% found and at most 5% wrong.

- **Hand-written answers:** the functions were picked at random, and the answers were committed before the path finder existed.
- **Recorded calls:** this runs the two repos' tests and notes every real call. StepInto itself never runs a repo's code.

## What it gets wrong

All 7 wrong answers come from Click's testing helper. It replaces a function and the output streams while the program runs, which can't be seen by reading the code.

## What it doesn't know

It answers "unknown" when several answers are possible. Common reasons are a function passed in as a value, a method that a subclass replaces, an unfamiliar decorator, or a value with no type hint. Repos with few type hints will have more unknown steps than these two.

The recorded check matches calls by the name written in the code, so it skips calls made through a variable with a different name.

## Run them

```bash
python evals/pathfinder/check_answers.py
python evals/pathfinder/check_recorded_calls.py
```

The second one needs [uv](https://docs.astral.sh/uv/).
