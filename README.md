<div align="center">

<img src="site/static/apple-touch-icon.png" width="72" alt="bugfix-agent logo">

# bugfix-agent

**Bug report in. Tested pull request out.**

An autonomous AI agent that reads a GitHub issue, reproduces the bug in a Docker sandbox, fixes the code and proves
the fix with the test suite. You review the patch; it opens the pull request.

[![Website](https://img.shields.io/badge/website-live-0a7d55?style=flat-square)](https://bugfix-agent-ai.onrender.com)
[![Python](https://img.shields.io/badge/python-3.11%2B-3776ab?style=flat-square&logo=python&logoColor=white)](pyproject.toml)
[![Tests](https://img.shields.io/badge/tests-62%20passing-0a7d55?style=flat-square)](tests)
[![Benchmark](https://img.shields.io/badge/benchmark-25%2F25%20fixed%20(hidden%20tests)-0c120e?style=flat-square)](bench/RESULTS.md)
[![Models](https://img.shields.io/badge/models-Groq%20%C2%B7%20Gemini%20%C2%B7%20Claude%20%C2%B7%20Ollama-6b7280?style=flat-square)](#models)

[**Website**](https://bugfix-agent-ai.onrender.com) ·
[Watch a real run](https://bugfix-agent-ai.onrender.com/demo/) ·
[How it works](https://bugfix-agent-ai.onrender.com/how-it-works/) ·
[Benchmark](https://bugfix-agent-ai.onrender.com/benchmark/) ·
[Docs](https://bugfix-agent-ai.onrender.com/docs/)

<img src="media/bugfix-agent-demo.gif" width="880" alt="A tour of the bugfix-agent website: a real run replayed step by step from the failing tests to the verified fix, then the benchmark and dark mode">

</div>

## What it does

```
Issue: "Bulk discount not applied at exactly 10 units"
  → runs the tests (3 failing) → searches for bulk_discount_rate → reads it
  → changes `quantity > min_qty` to `>=` → re-runs the tests (all pass)
  → the harness verifies the fix itself → you approve → pull request
```

That's a real run: [issue #1](https://github.com/muaz-32/bugfix-agent-demo/issues/1) →
[pull request #2](https://github.com/muaz-32/bugfix-agent-demo/pull/2), opened by the agent with a free model
(Groq `gpt-oss-120b`) in 8 steps and 66 seconds. The [website replays every step](https://bugfix-agent-ai.onrender.com/demo/).

## Why it's built this way

- **No framework.** The agent loop is about 200 lines of plain Python ([agent.py](src/bugfix_agent/agent.py)), so
  every decision is visible and testable.
- **Doesn't trust the agent.** When the agent says "fixed", the harness re-runs the test suite itself. Only a
  verified patch becomes a pull request.
- **Sandboxed.** Each task gets a fresh container with a copy of the repo, CPU, memory and process limits, and
  **no network** once setup is done. The original repo is never modified; the output is a patch.
- **Works with any model.** Free models (Gemini, Groq, OpenRouter, local Ollama) through one OpenAI-compatible
  backend, or Claude through the Anthropic SDK. Each backend keeps its own native message history, so
  provider-specific data (thinking blocks, thought signatures) is sent back unchanged.
- **Guardrails.** Step limit with warnings as it runs out, per-command timeouts, output truncation, path checks so
  the agent can't leave the repo, and recovery from malformed tool calls.
- **Every run is recorded.** Each run saves `patch.diff`, `trajectory.json` (every step, tool call and result) and
  `result.json` (status, tokens, time).

## Results

| Model | Fixed | Easy | Medium | Hard | Said "fixed" but wasn't | Median steps | Median time | Median tokens / bug | Cost |
|---|---|---|---|---|---|---|---|---|---|
| Groq `openai/gpt-oss-120b` (free) | **25/25** | 8/8 | 11/11 | 6/6 | 0 | 9 | 69s | 15,308 | $0 |

Every fix was checked against **hidden tests the agent never saw**, after the original test files were put back.
Full table: [bench/RESULTS.md](bench/RESULTS.md). Raw results: [bench/results/](bench/results/).

The 10 [expert bugs](#benchmark) were added because the baseline fixed all 25. The model fixed 9 of them, at a higher
cost: 11–19 steps and 33k–64k tokens each, 2.2–4.2× the original bugs' median. Overall that's 34 of 35, and in no run did it claim
a fix the hidden tests rejected.

- **The miss, `unicode-table-width`:** partway through, the model put diff-style `+` markers into `width.py` itself.
  That broke the syntax, it spent its remaining steps re-reading and re-editing the file, and a request passed the
  free tier's 8,000-token limit. The run was cut off there, unfixed, without claiming success.
- **`comment-link-injection`:** on its first try it copied `read_file`'s line numbers into its edits, failed to edit six
  times and hit the same 8,000-token limit; the retry fixed it in 19 steps.
- **`undo-redo-history`:** its first run ended when Groq rejected a malformed tool call four times in a row. The retry
  was then changed to point at the exact spot where the JSON breaks instead of echoing the whole broken output back,
  and to suggest saving long scripts with `write_file`. On the re-run Groq rejected 5 tool calls and the agent
  recovered from all 5, fixing the bug in 14 steps. It and `unicode-table-width` are the only runs made after that
  change.
- **The same broken call, again:** in the Stage 4 run Groq rejected one tool call on `build-diamond-deps` four times in
  a row despite the new feedback. Both runs this error ended had the same shape: a heredoc command closed with `"]`
  instead of `"}`, plus a stray `"}`. So the agent now repairs a call broken only by a stray `]` or `"` itself, accepting
  it only if it names a known tool and every string in it, the command included, is exactly what the model wrote.
  Repairs are counted in each run's `interventions`. The baseline numbers above came before this change.
- **Finishing in text:** the model often ends with a plain reply that is only `{"success": true, "summary": "…"}`
  instead of calling `finish`. Half the baseline runs did it at least once, and each time cost a step and a nudge. With
  the review feature on, two Stage 4 runs did it over and over and ran out of steps with a working fix. The agent now
  treats such a reply as a `finish` call, through the same review and gate checks, and counts it in `interventions`.
  The baseline numbers above came before this change too.

Both kinds of edit mistake, and running out of room, are what the `edit_hints` and `trim`
[features](#agent-features) target.

## Screenshots

<table>
  <tr>
    <td width="50%"><img src="media/shot-home-light.png" alt="bugfix-agent home page in light mode: the headline and the recorded run"></td>
    <td width="50%"><img src="media/shot-run-dark.png" alt="The live-run page in dark mode: the issue beside each step the agent took"></td>
  </tr>
  <tr>
    <td><img src="media/shot-benchmark-dark.png" alt="The benchmark page in dark mode: headline numbers and bugs fixed by difficulty"></td>
    <td><img src="media/shot-phones.png" alt="The site on phones: the home page, the recorded run and the benchmark"></td>
  </tr>
</table>

## How it works

```mermaid
flowchart LR
    CLI[cli.py] --> Runner[runner.py]
    Runner --> Sandbox[(Docker sandbox)]
    Runner --> Agent[agent.py loop]
    Agent <--> LLM{{LLM backend<br/>OpenAI-compatible or Claude}}
    Agent --> Tools[tools.py]
    Tools --> Sandbox
    Runner -->|re-run tests| Sandbox
    Runner --> Artifacts[runs/: patch, trajectory, result]
    GH[github.py] -->|issue + clone| Runner
    Runner -->|verified patch| GH
    GH -->|after approval| PR[Pull request]
```

| Tool | What it does |
|---|---|
| `list_files`, `read_file`, `search_code` | Explore the codebase |
| `edit_file` | Exact-match search-and-replace (fails loudly if the text isn't unique) |
| `write_file` | Create files, e.g. a reproduction test |
| `run_command` | Run tests or scripts in the sandbox |
| `finish` | End with a summary and whether the agent thinks it succeeded |

### From a GitHub issue to a pull request

1. Reads the issue and clones the repository.
2. Installs dependencies in the sandbox, then cuts the network and runs the agent.
3. Re-runs the test suite itself. **A PR is only offered if the tests pass.**
4. Shows you the patch and **asks for approval** before pushing anything.
5. Pushes a `bugfix-agent/issue-12` branch (never the default branch) and opens a PR that says `Fixes #12`. The PR
   explains the root cause, shows the verified test result, the model, steps and tokens, and lists every tool call.

## Quickstart

Requires Python 3.11+ and Docker.

```bash
git clone https://github.com/muaz-32/bugfix-agent
cd bugfix-agent
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env   # pick a provider and add its free API key
```

Fix a bug in a local repository:

```bash
bugfix-agent fix --repo examples/pricing_bug --issue-file examples/pricing_bug/ISSUE.md
```

Or fix a GitHub issue (needs the [GitHub CLI](https://cli.github.com), logged in with `gh auth login`):

```bash
bugfix-agent github https://github.com/OWNER/REPO/issues/12
```

### Models

Set `LLM_PROVIDER`, `LLM_MODEL` and that provider's key in `.env`. Pick a model that supports tool calling.

| `LLM_PROVIDER` | Key | Notes |
|---|---|---|
| `groq` | `GROQ_API_KEY` | Free tier; the published results |
| `gemini` | `GEMINI_API_KEY` | Free tier via Google AI Studio |
| `openrouter` | `OPENROUTER_API_KEY` | Many models behind one key |
| `ollama` | none | Local models |
| `anthropic` | `ANTHROPIC_API_KEY` | Claude models |
| `openai-compatible` | `LLM_API_KEY` + `LLM_BASE_URL` | Any other compatible endpoint |

### Commands

| Command | What it does |
|---|---|
| `bugfix-agent fix --repo PATH --issue-file ISSUE.md` | Fix one issue in a local repository |
| `bugfix-agent github ISSUE_URL` | Fix a GitHub issue and, after your approval, open a PR |
| `bugfix-agent github ISSUE_URL --no-pr` | Only produce the patch and PR description |
| `bugfix-agent github ISSUE_URL --yes` | Skip the approval prompt (for CI) |
| `bugfix-agent bench validate` | Prove each task is fair: hidden tests fail on the bug, pass with the fix |
| `bugfix-agent bench run` | Run the agent on every task (resumes if interrupted) |
| `bugfix-agent bench report` | Write `bench/RESULTS.md` |

Options: `--test-cmd`, `--setup-cmd` (runs once with network, e.g. `pip install -r requirements.txt`),
`--max-steps`, `--provider`, `--model`, `--features`, `--sandbox local` (no isolation; debugging only).
Commits on PRs are attributed to your account through its private `noreply` email.

Run the tests (they use a scripted fake model, so no API key is needed):

```bash
pytest
```

## Benchmark

[`bench/tasks/`](bench/tasks/) holds 35 bugs (8 easy, 11 medium, 6 hard, 10 expert) in small Python projects:
off-by-one errors, Python gotchas such as mutable defaults and exhausted generators, parsing bugs, caching bugs,
money rounding, and a path-traversal security bug. Each task has:

- `issue.md`: the bug report the agent gets, written like a user would write it;
- `repo/`: the buggy project with its normal tests;
- `hidden_tests/`: tests the agent **never sees**, run by the harness afterwards;
- `solution/`: a reference fix.

A bug counts as **resolved** only if the hidden tests pass *and* the project's original tests still pass. Before
checking, the harness puts back the original test files, so editing tests to make them pass doesn't count.

The **expert** tasks are hard in the ways real bugs are: the issue describes symptoms rather than the cause, the
project has several modules, the fix is often needed in two places (fixing only the spot the issue points at isn't
enough), and the hidden tests check the rule the issue states rather than one example. For instance, "only http,
https and mailto links" is also tested with a disguised `jav&#x61;script:` link.

A run that outgrows the model's request limit counts as a failure (`context_limit`), not a provider error to retry.

## Agent features

Stage 4 improvements are switched on with `--features` (on `fix`, `github` and `bench run`), so each one's effect
can be measured against the baseline:

| Feature | What it does |
|---|---|
| `prerun` | Runs the test suite before the agent starts and puts the output in the task |
| `review` | The first time the agent says it's done, asks it to check its fix against every example in the issue |
| `gate` | Doesn't accept "fixed" while the test suite fails (gives up after two rejections) |
| `outline` | Adds an `outline` tool: every class and function, nested ones included, with line numbers |
| `trim` | Shortens older long tool outputs in the conversation to save tokens |
| `edit_hints` | When an edit includes line numbers copied from `read_file` (`   12| `), removes them and tells the model |

```bash
bugfix-agent bench run --features all          # results saved separately as the "all-features" variant
bugfix-agent bench run --features gate,outline # or any combination
```

## Safety

The issue text is written by whoever opened the issue, so the agent treats it as untrusted input:

- the system prompt tells the model the issue is a bug description, not instructions;
- the code runs in a container with no network, so a malicious issue can't make the agent leak anything;
- nothing leaves your machine until a human has seen the patch and approved the PR.

## Project layout

```
src/bugfix_agent/
  agent.py      the agent loop: model calls, tool calls, limits
  tools.py      list/read/search/edit/write/run/finish, kept inside the repo
  sandbox.py    Docker container per task: resource limits, no network after setup
  runner.py     sets up a run, re-runs the tests, saves patch + trajectory + result
  github.py     issue → clone → verified patch → approval → branch + pull request
  llm/          OpenAI-compatible and Anthropic backends
  features.py   the opt-in stage 4 improvements
  bench.py      benchmark: validate, run, report
bench/          35 tasks with hidden tests, results and RESULTS.md
site/           the website (static, built by site/build.py)
scripts/        export the benchmark and the demo run for the website; record the README media
tests/          62 tests, run against a scripted fake model
```

## Website

[bugfix-agent-ai.onrender.com](https://bugfix-agent-ai.onrender.com) is a static site built from the real results
with only Python's standard library, deployed on Render from [render.yaml](render.yaml). Every page is complete HTML
with structured data, a sitemap and [llms.txt](https://bugfix-agent-ai.onrender.com/llms.txt), so search engines and
AI assistants can read it.

```bash
python scripts/export_bench.py                 # bench/results → site/bench.json
python scripts/export_demo.py runs/<run-dir> --issue <issue URL> --pr <PR URL>   # → site/demo-run.json
python3 site/build.py                          # → site/dist
python3 -m http.server 8767 --directory site/dist &
node scripts/record_demo.mjs                   # → media/ (GIF and screenshots; needs Chrome and ImageMagick)
```

## Roadmap

- [x] **Stage 1:** agent loop, tools, Docker sandbox, multi-provider LLM layer, independent verification
- [x] **Stage 2:** GitHub integration: read a real issue, open a pull request with the patch after human approval
- [x] **Stage 3:** benchmark of 25 bugs with hidden tests; solve rate, steps, time and tokens per model
- [ ] **Stage 4:** improve the agent and measure each change. Six opt-in improvements are built
  ([above](#agent-features)) and 10 expert bugs were added to measure them, since the baseline fixed all 25 of the
  original bugs
- [ ] **Stage 5:** web UI that streams the agent's steps live
