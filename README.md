# StepInto

Understand code one step at a time, from your terminal.

StepInto helps you learn an unfamiliar codebase. It never writes your code for you.

> **Early development.** Explore and Walk work today. Hints and saved progress come next.

| Part | What it does | Status |
|---|---|---|
| Explore | Ask about a repo and get answers with real files and lines | Works |
| Path finder | Works out which function calls which, without running the code | Works, powers Walk |
| Walk | Step through a real path like a debugger, guessing each step before you see it | Works for Python |

## Set up

You need Python 3.11 or newer and a free [Gemini API key](https://aistudio.google.com/apikey).

```bash
git clone https://github.com/DityaSen29/stepinto.git
cd stepinto
python -m venv .venv
.venv\Scripts\activate        # On macOS or Linux: source .venv/bin/activate
pip install -e .
```

Then open any project folder and run:

```bash
stepinto
```

The first time, StepInto creates a file for your key and tells you where it is.

## Use it

Type a question about the repo and press Enter, such as `Where are notes saved?`

StepInto searches and reads the code, then answers with references such as `src/notes.py:12`. It checks that each one is a real file and line before showing it. The explanation comes from an AI, so open the lines and check anything important.

### Walk through code

Type `/walk` to pick from a few starting points, or `/walk` and a function's name, such as `/walk save_note`. After an answer in Explore, `/walk` suggests the functions it pointed to first.

```text
walk · run() · step 1 of up to 8

run(ctx, override, commandline)                     src/dotenv/cli.py:207

Run command with environment variables present.
Reading from top to bottom, what does it call first?

1   DotEnv()
2   unset_key()
3   resolve_variables()

1 · 2 · 3 · skip · quit
```

Guess, and StepInto shows the real code. Then go `into` that function, `over` it, or back `out`. Code decides whether you're right, and the AI only explains why.

A walk goes through every branch from top to bottom, because StepInto never runs the code. When a call only happens sometimes, it tells you when, such as "only happens if `loud`".

### Commands

| Command | What it does |
|---|---|
| `/walk [name]` | Step through real code |
| `/model` | See or change the Gemini model |
| `/theme` | Switch between `dark`, `light` and `basic` colours |
| `/help` | List the commands |
| `/exit` | Leave |

While you wait, a small animation shows what StepInto is doing and for how long. Ctrl-C stops an answer or leaves a walk. For a version without colours or symbols, run `stepinto --plain`.

## Your data

- Your questions, and the parts of the repo needed to answer them, go to Google. On the free tier, Google may use them to improve its products, so open public repos only.
- StepInto only reads files inside the folder you open. It skips common secret files such as `.env` and private keys, but it can't spot a password written inside ordinary code.
- It never changes files or runs the repo's code.
- StepInto asks Google not to store the conversation.
- Your key, settings and logs stay in the `.stepinto` folder in your home folder. Logs include your questions and the answers. StepInto never looks for keys in the project you open.

## Limits

- Gemini's free tier allowed 15 requests a minute when we checked in December 2026. A question usually takes about 6, so after two or three quick questions StepInto waits up to a minute and shows a countdown.
- If Gemini is busy, slow or unreachable, StepInto tries up to 3 times. It gives up on one question after 3 minutes, and on one Walk explanation after 30 seconds.
- One question can use at most 15 tool calls. After that, StepInto answers with what it has found.
- Walk only follows Python, and skips folders such as `tests` and `docs`. Some calls can't be worked out by reading, and it tells you which.
- Each guess in a walk uses one request. If the limit runs out, you can keep walking without explanations.

## Develop

```bash
pip install -e . --group dev
pytest                 # Fast tests, no key needed
pytest -m live         # Talks to the real Gemini, needs a key in .env
ruff check . && ruff format --check .
```

Accuracy checks: [Explore](evals/explore/README.md) and the [path finder](evals/pathfinder/README.md).

## Licence

[MIT](LICENSE). You can use, change and share StepInto if you keep the copyright notice.
