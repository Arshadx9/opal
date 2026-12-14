<div align="center">

# 🔮 Opal

**A minimal coding agent, built from first principles.**

![Python](https://img.shields.io/badge/python-3.13-3776AB?logo=python&logoColor=white)
![Model](https://img.shields.io/badge/model-gpt--5--mini-412991)
![Platform](https://img.shields.io/badge/sandbox-macOS%20Seatbelt-555)
![Status](https://img.shields.io/badge/status-work%20in%20progress-orange)

</div>

---

## What it is

Opal is a coding agent in a few hundred lines of Python. You give it a folder and a task; it reads files, writes code, runs commands and tests, and loops until the job is done or it hits its step limit.

No framework, no hidden magic. Every piece (the loop, the tools, the session log, the sandbox, compaction) is a small file you can read top to bottom.

## How it works

1. You type a task.
2. The model either replies or asks for a tool call.
3. Opal runs the tool, appends the result to the chat, and calls the model again.
4. Every user message, model output and tool result is written to a crash-safe diary.
5. The loop ends when the model stops asking for tools, or after 40 steps.

## Features

| Area | What's there | Status |
|---|---|---|
| **Agent loop** | Responses API loop, 40-step cap, multi-turn chat | ✅ Working |
| **Tools** | `read_file`, `write_file`, `edit_file` (targeted replace), `run_command`, `start_server` / `stop_server` | ✅ Working |
| | `grep`, `list_files` | 🔌 Defined, not yet dispatched |
| **Path safety** | All paths resolved inside the workspace; escapes are refused | ✅ Working |
| **Session diary** | Append-only JSONL, `fsync` on every write, linked event ids | ✅ Working |
| | Load diary (skips a torn last line), rebuild chat with call/result checks | ✅ Built · resume not wired |
| **Sandbox** | macOS Seatbelt, deny-by-default | ✅ Built · not wired |
| **Permissions** | allow / ask / deny rules for commands and file tools | ✅ Built · not wired |
| **Compaction** | Token gauge, safe cut points, structured summaries | 🚧 Core written · not wired |
| **Evals** | Harness skeleton, first fixture with hidden tests | 🚧 Scaffolding |

## Project layout

```
opal/
├── agent.py              # the loop: chat → model → tools → repeat
├── tools.py              # tool schemas + implementations + dispatcher
├── session.py            # JSONL diary: save, load, rebuild chat
├── security/
│   ├── sandbox.py        # Seatbelt profile + sandboxed subprocess
│   └── permissions.py    # allow / ask / deny decisions
├── Compaction/
│   ├── settings.py       # window, reserve, keep-recent budgets
│   ├── tokens.py         # size estimates + "should we compact?"
│   ├── cut.py            # where to cut without breaking tool pairs
│   ├── summary.py        # summary prompts + the summarize call
│   ├── compact.py        # puts it together → new chat + diary record
│   └── files.py          # (planned) files read/modified list
└── evals/
    ├── runs.py           # (planned) run tasks headless
    ├── graders.py        # (planned) hidden tests + probe checks
    ├── cases/            # eval cases
    └── fixtures/task_01/ # repo/ + hidden_tests/
```

## Quick start

```bash
git clone <your-repo-url> opal && cd opal
python3 -m venv .venv && source .venv/bin/activate
pip install openai python-dotenv
echo "OPENAI_API_KEY=sk-..." > .env
python3 agent.py workspace
```

Then type a task at the `>` prompt, for example:

```
> build a todo app with add, delete and mark-done
```

Type `exit` to quit. Any server Opal started is stopped on the way out.

## Design notes

### 🔒 Security: two layers

**Sandbox (`security/sandbox.py`).** Shell commands run under macOS `sandbox-exec` with a deny-by-default profile:
- reads allowed everywhere **except any `.env*` file**
- writes allowed only in the workspace, the temp dir and `/dev/null`
- **no network**
- a minimal environment (`PATH`, `HOME`, `USER`, `LANG`, `TERM`, `TMPDIR`), so API keys never reach the child process
- **fail-closed**: on a non-macOS system it refuses to run commands instead of running them unsandboxed

**Permissions (`security/permissions.py`).** Before a tool runs, `check(name, args)` returns `allow`, `ask` or `deny`:
- compound commands are split on `&&`, `||`, `;`, `|`, and the **strictest verdict wins**
- read-only commands (`ls`, `cat`, `grep`, `git status`, `pytest`…) are allowed; `rm`, `sudo`, `git push/reset/clean` are denied; everything else asks
- redirects, backticks and `$(…)` force an ask; so do write flags hidden in "read-only" tools (`find -delete`, `rg --pre`)
- file tools can't touch `.env*`; writes inside `.git` ask first

### 📓 Sessions: lossless on disk

Each run writes `sessions/<uuid>.jsonl`. One line per event, each with `id`, `parent_id`, `type` and `data`, flushed and `fsync`ed. A crash mid-write leaves at most one torn line, which the loader skips. `project_chat` rebuilds the model's chat from events and refuses inconsistent history (a tool result without its call, or a call without its result).

### 🗜️ Compaction: lossy in context, lossless on disk

Long tasks outgrow the context window. Opal's plan:
- **Measure**: the exact token count from the last API call, plus a chars ÷ 4 guess for anything added since.
- **Trigger**: when the chat would exceed `window − reserve` (400k − 16k).
- **Cut**: walk back from the newest item until ~20k tokens are kept, never separating a tool call from its result.
- **Summarize**: send the older part to the model with a fixed template (Goal · Constraints · Progress · Decisions · Next steps · Critical context). Later compactions *update* the previous summary instead of re-summarizing.
- **Mid-turn cuts** keep the current user message word for word.
- **Record**: the summary is saved as a diary event, so the full history stays on disk and resume can rebuild the compacted chat.

