# Explore checks

Ten questions about Click and python-dotenv, at the same fixed versions the path finder checks use. The answers in [questions.json](questions.json) were written by hand from the code before Explore was built.

An answer counts as right when it:

1. uses the key words we expect
2. points to a line in the right place
3. contains no reference that had to be removed

This is a simple check, not a judge. A correct answer in unexpected words is marked wrong, so read the saved answers too. A right mark doesn't prove that every sentence is true.

## Results, 28 December 2026

| Run with Gemini 3.5 Flash-Lite | Marked right |
|---|---|
| First full run | 7 of 10 |
| After asking Explore to name the function or class responsible | 10 of 10 |
| Latest run, after adding time limits and retries | 9 of 10 |

The misses, three in the first run and one in the latest, read as correct, but didn't use the words we expected. The questions and answers were not changed. The instructions were improved after seeing these same questions, and answers vary between runs, so expect a lower score on new questions.

No run had to remove a reference.

## Run it

```bash
python -m evals.explore.check_answers                     # The default model
python -m evals.explore.check_answers gemini-3.6-flash    # Another one
```

It needs a Gemini key and takes a few minutes, because the free tier allows 15 requests a minute. Answers and logs are saved in `evals/explore/results`, which git ignores.
