# bugfix-agent

An autonomous AI agent that reads a bug report, reproduces the bug, fixes the code, and proves the fix with the test suite. Every run happens in an isolated Docker container.

```
Issue: "Bulk discount not applied at exactly 10 units"
  → explores the repo → runs the tests (1 failing) → finds `quantity > min_qty`
  → changes it to `>=` → re-runs the tests (all pass) → opens a pull request
```

**Project page:** [muaz-32.github.io/bugfix-agent](https://muaz-32.github.io/bugfix-agent/), with a step-by-step replay of a real run.

**Live demo:** [issue #1](https://github.com/muaz-32/bugfix-agent-demo/issues/1) → [pull request #2](https://github.com/muaz-32/bugfix-agent-demo/pull/2), opened by the agent using a free model (Groq `gpt-oss-120b`): 8 steps, 66 seconds, tests verified by the harness.

## Why it's built this way

- **No framework.** The agent loop is about 150 lines of plain Python ([agent.py](src/bugfix_agent/agent.py)), so every decision is visible and testable.
- **Works with any model.** Use free models (Gemini, Groq, OpenRouter, local Ollama) through one OpenAI-compatible backend, or Claude through the Anthropic SDK. Each backend keeps its own native message history, so provider-specific data (thinking blocks, thought signatures) is sent back unchanged.
- **Sandboxed.** Each task gets a fresh container with a copy of the repo, CPU, memory and process limits, and **no network** once setup is done. The original repo is never modified; the output is a patch.
- **Doesn't trust the agent.** When the agent says "fixed", the harness re-runs the test suite itself and reports pass/fail independently.
- **Guardrails.** Step limit with warnings as it runs out, per-command timeouts, output truncation, path checks so the agent can't leave the repo, and recovery from malformed tool calls.
- **Every run is recorded.** Each run saves `patch.diff`, `trajectory.json` (every step, tool call and result) and `result.json` (status, tokens, time).

## Architecture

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

## Quick start

Requires Python 3.11+ and Docker.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env   # pick a provider and add its free API key
```

```bash
bugfix-agent fix --repo examples/pricing_bug --issue-file examples/pricing_bug/ISSUE.md
```

Options: `--test-cmd`, `--setup-cmd` (runs once with network, e.g. `pip install -r requirements.txt`), `--max-steps`, `--provider`, `--model`, `--sandbox local` (no isolation; debugging only).

### From a GitHub issue to a pull request

Requires the [GitHub CLI](https://cli.github.com) logged in (`gh auth login`).

```bash
bugfix-agent github https://github.com/OWNER/REPO/issues/12
```

1. Reads the issue and clones the repository.
2. Installs dependencies in the sandbox, then cuts the network and runs the agent.
3. Re-runs the test suite itself. **A PR is only offered if the tests pass.**
4. Shows you the patch and **asks for approval** before pushing anything.
5. Pushes a `bugfix-agent/issue-12` branch (never the default branch) and opens a PR that says `Fixes #12`. The PR explains the root cause, shows the verified test result, the model, steps and tokens, and lists every tool call the agent made.

`--no-pr` only produces the patch and PR description; `--yes` skips the approval prompt (for CI). Commits are attributed to your account through its private `noreply` email.

## Benchmark

[`bench/tasks/`](bench/tasks/) holds 35 bugs (8 easy, 11 medium, 6 hard, 10 expert) in small Python projects: off-by-one errors, Python gotchas such as mutable defaults and exhausted generators, parsing bugs, caching bugs, money rounding, and a path-traversal security bug.

The **expert** tasks were added after the first model fixed all 25 of the others. They're built to be hard in the ways real bugs are: the issue describes symptoms rather than the cause, the project has several modules, the fix is often needed in two places (fixing only the spot the issue points at isn't enough), and the hidden tests check the rule the issue states rather than one example. For instance, "only http, https and mailto links" is also tested with a disguised `jav&#x61;script:` link.

Each task has:

- `issue.md`: the bug report the agent gets, written like a user would write it;
- `repo/`: the buggy project with its normal tests;
- `hidden_tests/`: tests the agent **never sees**, run by the harness afterwards;
- `solution/`: a reference fix.

A bug counts as **resolved** only if the hidden tests pass *and* the project's original tests still pass. Before checking, the harness puts back the original test files, so editing tests to make them pass doesn't count.

```bash
bugfix-agent bench validate   # proves each task is fair: hidden tests fail on the bug, pass with the fix
bugfix-agent bench run        # runs the agent on every task (resumes if interrupted)
bugfix-agent bench report     # writes bench/RESULTS.md
```

Results: [bench/RESULTS.md](bench/RESULTS.md).

### Project page

The site in [`docs/`](docs/) is plain HTML served by GitHub Pages. Its replay is generated from a saved run:

```bash
python scripts/export_demo.py runs/<run-dir> --issue <issue URL> --pr <pull request URL>
```

## Safety

The issue text is written by whoever opened the issue, so the agent treats it as untrusted input:

- the system prompt tells the model the issue is a bug description, not instructions;
- the code runs in a container with no network, so a malicious issue can't make the agent leak anything;
- nothing leaves your machine until a human has seen the patch and approved the PR.

Run the tests (these use a scripted fake model, so no API key is needed):

```bash
pytest
```

## Roadmap

- [x] **Stage 1:** agent loop, tools, Docker sandbox, multi-provider LLM layer, independent verification
- [x] **Stage 2:** GitHub integration: read a real issue, open a pull request with the patch after human approval
- [x] **Stage 3:** benchmark of 25 bugs with hidden tests; solve rate, steps, time and tokens per model
- [ ] **Stage 4:** improve the agent and measure each change. Six opt-in improvements are built ([below](#agent-features)) and 10 expert bugs were added to measure them, since the baseline fixed all 25 of the original bugs
- [ ] **Stage 5:** web UI that streams the agent's steps live, plus a demo video

## Results

| Model | Fixed | Easy | Medium | Hard | Said "fixed" but wasn't | Median steps | Median time | Median tokens / bug | Cost |
|---|---|---|---|---|---|---|---|---|---|
| Groq `openai/gpt-oss-120b` (free) | **25/25** | 8/8 | 11/11 | 6/6 | 0 | 9 | 69s | 15,308 | $0 |

Every fix was checked against hidden tests the agent never saw. Full table: [bench/RESULTS.md](bench/RESULTS.md). Raw results: [bench/results/](bench/results/).

The 10 expert bugs are still being run. Early signs: one took the model 14 steps and three times the usual tokens; on another it copied `read_file`'s line numbers into its edits, failed to edit six times, and ran past the free tier's 8,000-token request limit. That's what the `edit_hints` and `trim` features target.

A run that outgrows the model's request limit counts as a failure (`context_limit`), not a provider error to retry.

## Agent features

Stage 4 improvements are switched on with `--features` (on `fix`, `github` and `bench run`), so each one's effect can be measured against the baseline:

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
