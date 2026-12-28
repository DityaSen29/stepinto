# StepInto

Understand code one step at a time, from your terminal.

StepInto helps you learn an unfamiliar codebase. It never writes your code for you.

> **Early development.** You can chat about code today. StepInto can't read your repo yet.

| Part | What it does | Status |
|---|---|---|
| Chat | Ask coding questions in the terminal | Works |
| Path finder | Works out which function calls which, without running the code | Works, not connected to the chat yet |
| Explore | Ask about a repo and get answers with real files and lines | Next |
| Walk | Step through a real path like a debugger, guessing each step before you see it | Planned |

## Set up

You need Python 3.11 or newer and a free [Gemini API key](https://aistudio.google.com/apikey).

```bash
git clone https://github.com/DityaSen29/StepInto.git
cd StepInto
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

Type a question and press Enter.

| Command | What it does |
|---|---|
| `/model` | See or change the Gemini model |
| `/theme` | Switch between `dark`, `light` and `basic` colours |
| `/help` | List the commands |
| `/exit` | Leave |

Ctrl-C stops an answer. For a version without colours or symbols, run `stepinto --plain`.

## Your data

- Your messages go to Google. On the free tier, Google may use them to improve its products, so don't paste private code.
- StepInto asks Google not to store the conversation.
- Your key and settings stay in the `.stepinto` folder in your home folder. StepInto never looks for keys in the project you open.

## Develop

```bash
pip install -e . --group dev
pytest                 # Fast tests, no key needed
pytest -m live         # Talks to the real Gemini, needs a key in .env
ruff check . && ruff format --check .
```

The path finder's accuracy checks are in [evals/pathfinder](evals/pathfinder/README.md).
