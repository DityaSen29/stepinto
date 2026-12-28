<div align="center">

# StepInto

**Understand code one step at a time, from your terminal.**

[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-0e7490)](https://www.python.org/downloads/)
[![Licence: MIT](https://img.shields.io/badge/licence-MIT-1d4ed8)](LICENSE)
[![Status: early development](https://img.shields.io/badge/status-early%20development-6d28d9)](#status)
[![Code style: Ruff](https://img.shields.io/badge/code%20style-ruff-be185d)](https://github.com/astral-sh/ruff)

[Quick start](#quick-start) · [Explore](#explore) · [Walk](#walk) · [How it works](#how-it-works) · [Privacy](#privacy-and-safety) · [Contributing](#contributing)

</div>

<br>

AI tools can explain any codebase, but reading an explanation isn't the same as understanding the code. StepInto makes you do the thinking: you follow a real path through a project and **guess where the code goes next** before it shows you.

It only reads. It never edits your files, runs the project or writes your code for you.

<div align="center">
<img src="docs/images/walk.svg" alt="A walk through python-dotenv. StepInto asks what load_dotenv calls next, the user picks find_dotenv, and it reveals the code with a short explanation." width="760">
</div>

## What it does

- **Explore:** ask about a repo in plain language. Every answer points to files and lines, and StepInto checks that each one exists before showing it.
- **Walk:** step through real Python code like a debugger, guessing each call first. Code decides if you're right, not the AI.
- **Honest:** when reading the code isn't enough to know where a call goes, it says so.
- **Private by default:** it stays inside the folder you open and skips common secret files.

## Quick start

You need [Python 3.11 or newer](https://www.python.org/downloads/), Git and a free [Gemini API key](https://aistudio.google.com/apikey).

**1. Install it**

```bash
pip install git+https://github.com/DityaSen29/stepinto
```

**2. Open a project and start StepInto**

```bash
cd path/to/a/project
stepinto
```

**3. Add your key.** The first time, StepInto creates a file for your key and shows you where it is. Paste the key in, save the file and run `stepinto` again.

**4. Ask something**, or type `/walk`.

> [!TIP]
> No project in mind? Clone [python-dotenv](https://github.com/theskumar/python-dotenv), the small library in the screenshots, and try `/walk load_dotenv`.

## Explore

Ask a question and press Enter. StepInto lets the AI search and read the repo until it can answer.

<div align="center">
<img src="docs/images/explore.svg" alt="StepInto answers a question about python-dotenv, with a file and line for each claim." width="760">
</div>

The files and lines are checked, but the explanation is still written by an AI. Open the lines it points to before relying on something important.

## Walk

Type `/walk` to choose from suggested starting points, or name a function, such as `/walk load_dotenv`. After an Explore answer, `/walk` suggests the functions it mentioned first.

```mermaid
flowchart LR
    start([Pick a function]) --> guess{What does it<br/>call next?}
    guess -->|Guess or skip| reveal[See the code<br/>and why]
    reveal -->|into, over or out| guess
    reveal -->|After 8 steps, or<br/>when the path ends| finish([Walk finished])
```

| Move | Where it takes you |
|---|---|
| `into` | Inside the function that was just called |
| `over` | On to the next call in the same function |
| `out` | Back to the function you came from |

Nearly all code has branches, and StepInto can't know which one would run without running it. So a walk goes through all of them from top to bottom and labels the ones that only happen sometimes, such as "only happens if `lazy`".

## Commands

| Command | What it does |
|---|---|
| `/walk [name]` | Step through real code |
| `/model [name]` | See or change the Gemini model |
| `/theme [name]` | Switch between `dark`, `light` and `basic` colours |
| `/help` | List the commands |
| `/exit` | Leave |

Ctrl-C stops an answer or leaves a walk. For a version without colours, borders or special symbols, run `stepinto --plain`.

## How it works

**Code decides, the AI explains.** Anything that can be checked is checked by ordinary code.

```mermaid
flowchart TD
    you([You]) <--> terminal[Terminal]
    terminal --> explore[Explore]
    terminal --> walk[Walk]
    explore --> loop[Agent loop]
    explore --> checker[Reference checker]
    loop --> tools[Read-only tools<br/>list, search, read, git history]
    walk --> finder[Path finder<br/>which function calls which]
    loop --> sender[Request sender<br/>time limits and retries]
    walk --> sender
    sender <--> gemini[(Gemini)]
    tools --> repo[(Your repo)]
    finder --> repo
    checker --> repo
```

- The **path finder** reads Python's syntax tree to work out where each call goes. It never runs the code or uses the AI. If there is more than one possible answer, it says it doesn't know.
- The **agent loop** is written from scratch, without an agent framework.

Here is what happens when you ask Explore a question:

```mermaid
sequenceDiagram
    actor You
    participant StepInto
    participant Gemini
    participant Repo
    You->>StepInto: Where are the variables set?
    loop Until it can answer, up to 15 tool calls
        StepInto->>Gemini: Question and what was found so far
        Gemini->>StepInto: Search for "environ"
        StepInto->>Repo: Search, skipping secret files
        Repo->>StepInto: Matching lines
    end
    Gemini->>StepInto: Answer with files and lines
    StepInto->>Repo: Do these lines exist?
    Note over StepInto,Gemini: One chance to fix a wrong reference,<br/>then it is removed
    StepInto->>You: Checked answer
```

### How accurate is it?

Both parts are tested on [Click](https://github.com/pallets/click) and [python-dotenv](https://github.com/theskumar/python-dotenv), against answers written by hand beforehand.

| Check | Result |
|---|---|
| [Path finder](evals/pathfinder/README.md): calls found in 20 random functions | 26 of 28, none wrong |
| [Path finder](evals/pathfinder/README.md): compared with 627 calls recorded from real runs | 84% found, 1.3% of its certain answers wrong |
| [Explore](evals/explore/README.md): questions marked right in the latest run | 9 of 10 |

Explore's instructions were improved using the same ten questions, so expect a lower score on new ones.

## Privacy and safety

> [!IMPORTANT]
> Your questions, and the code needed to answer them, are sent to Google's Gemini. On the free tier, Google may use them to improve its products, so **open public repos only**.

- StepInto reads files only inside the folder you open. It skips common secret files, such as `.env` and private keys, but it can't spot a password written inside ordinary code.
- It asks Google not to store the conversation.
- Your key, settings and logs stay in a `.stepinto` folder in your home folder. Logs include your questions and the answers, but not your key.

## Limits

- **Walk is Python only**, and skips folders such as `tests` and `docs`. Projects with few type hints have more calls it can't follow.
- **Gemini's free tier is small.** We saw 15 requests a minute in December 2026, plus a daily limit. A question takes about 6 requests and a guess in Walk takes 1. StepInto shows a countdown for short waits, and Walk carries on without explanations if the limit runs out.
- **Time limits:** a question stops after 3 minutes.

## Status

StepInto is in early development. It isn't on PyPI yet.

- [x] Path finder
- [x] Terminal chat
- [x] Explore
- [x] Walk
- [ ] Hints, recap and saved progress
- [ ] Testing with students and a first release

## Contributing

Bug reports and ideas are welcome in [Issues](https://github.com/DityaSen29/stepinto/issues). To work on the code:

```bash
git clone https://github.com/DityaSen29/stepinto.git
cd stepinto
python -m venv .venv
.venv\Scripts\activate             # macOS or Linux: source .venv/bin/activate
pip install --upgrade pip          # --group needs pip 25.1 or newer
pip install -e . --group dev
pytest                             # fast tests, no key needed
ruff check . && ruff format --check .
```

`pytest -m live` talks to the real Gemini, using a key from `.env` in the project folder. Git ignores that file.

<details>
<summary><b>Where things are</b></summary>

| Folder or file | What it holds |
|---|---|
| `src/stepinto/pathfinder/` | Works out which function calls which |
| `src/stepinto/walk/` | Walk: position, options, turns and explanations |
| `src/stepinto/agent_loop.py`, `toolbox.py` | The agent loop and its limits |
| `src/stepinto/repo/` | Safe file reading, search and git history |
| `src/stepinto/models/` | Gemini, time limits and retries |
| `src/stepinto/terminal/` | Everything you see and type |
| `evals/` | Accuracy checks |

</details>

## Licence

[MIT](LICENSE) © 2026 Ditya
