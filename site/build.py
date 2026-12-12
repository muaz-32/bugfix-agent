"""Build the bugfix-agent website: static HTML pages from site/bench.json and site/demo-run.json.

    python3 site/build.py                 # writes site/dist/
    SITE_URL=https://example.com python3 site/build.py

Render runs this on every deploy (see render.yaml); it needs only Python's standard library. The data files come
from the real runs: scripts/export_bench.py (benchmark) and scripts/export_demo.py (the replayed run). Every page is
complete HTML, so search engines and AI crawlers read it without running JavaScript.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import html
import json
import os
import re
import shutil
import statistics
from pathlib import Path

HERE = Path(__file__).resolve().parent
DIST = HERE / "dist"
BENCH = json.loads((HERE / "bench.json").read_text())
RUN = json.loads((HERE / "demo-run.json").read_text())
SITE = (os.getenv("SITE_URL") or os.getenv("RENDER_EXTERNAL_URL") or "https://bugfix-agent-ai.onrender.com").rstrip("/")
REPO = "https://github.com/muaz-32/bugfix-agent"
AUTHOR = {"@type": "Person", "name": "Muazul Islam", "url": "https://github.com/muaz-32"}
PUBLISHED = "2026-12-12"
TODAY = dt.date.today().isoformat()
NAME = "bugfix-agent"
TAGLINE = "An AI agent that turns GitHub issues into tested pull requests"


def esc(s) -> str:
    """Escape for text and double-quoted attributes (apostrophes stay readable)."""
    return html.escape(str(s), quote=False).replace('"', "&quot;")


def plain(s: str) -> str:
    return re.sub(r"<[^>]+>", "", html.unescape(s))


# ---------------------------------------------------------------- benchmark numbers

MODEL_RUN = BENCH["models"][0]
MODEL = MODEL_RUN["model"].replace("groq/", "")
RESULTS = MODEL_RUN["results"]
TASKS = BENCH["tasks"]
CORE = [t for t in TASKS if t["difficulty"] != "expert"]
EXPERT = [t for t in TASKS if t["difficulty"] == "expert"]
DIFFS = ["easy", "medium", "hard", "expert"]


def stats_for(tasks: list[dict]) -> dict:
    done = [RESULTS[t["id"]] for t in tasks if t["id"] in RESULTS]
    return {
        "total": len(tasks), "run": len(done), "fixed": sum(r["resolved"] for r in done),
        "false_claims": sum(1 for r in done if r["claimed"] and not r["resolved"]),
        "steps": statistics.median([r["steps"] for r in done]) if done else 0,
        "seconds": statistics.median([r["seconds"] for r in done]) if done else 0,
        "tokens": statistics.median([r["tokens"] for r in done]) if done else 0,
    }


CORE_S, EXPERT_S = stats_for(CORE), stats_for(EXPERT)
BY_DIFF = {d: stats_for([t for t in TASKS if t["difficulty"] == d]) for d in DIFFS}
RS = RUN["stats"]


def expert_sentence() -> str:
    if EXPERT_S["run"] == EXPERT_S["total"]:
        return f"On the {EXPERT_S['total']} expert bugs it fixed {EXPERT_S['fixed']}."
    if EXPERT_S["run"]:
        return (f"{EXPERT_S['total']} harder expert bugs were added after that; {EXPERT_S['run']} "
                f"{'has' if EXPERT_S['run'] == 1 else 'have'} been run so far ({EXPERT_S['fixed']} fixed), and the rest are in progress.")
    return f"{EXPERT_S['total']} harder expert bugs were added after that and are being run now."


def headline() -> str:
    return (f"Using {MODEL} on Groq's free tier, bugfix-agent fixed {CORE_S['fixed']} of {CORE_S['total']} benchmark bugs, "
            f"each checked by hidden tests it never saw, with {CORE_S['false_claims']} false claims of success. "
            f"Median: {CORE_S['steps']:.0f} steps and {CORE_S['seconds']:.0f} seconds per bug.")


# ---------------------------------------------------------------- icons

ICON = {
    "check": "M5 12.5l4.5 4.5L19 7.5", "bad": "M7 7l10 10M17 7L7 17", "none": "M6 12h12",
    "arrow": "M5 12h14M13 6l6 6-6 6",
    "box": "M12 3l8 4.5v9L12 21l-8-4.5v-9zM4 7.5l8 4.5 8-4.5M12 12v9",
    "shield": "M12 3l8 3v6c0 4.5-3.4 8.3-8 9-4.6-.7-8-4.5-8-9V6z M8.5 12l2.5 2.5 4.5-5",
    "chip": "M8 8h8v8H8zM12 3v3M12 18v3M3 12h3M18 12h3M5 5l2 2M17 17l2 2M5 19l2-2M17 7l2-2",
    "gauge": "M4 15a8 8 0 1 1 16 0M12 15l4-5",
    "file": "M6 3h8l4 4v14H6zM14 3v4h4M9 13h6M9 17h6",
    "code": "M9 8l-4 4 4 4M15 8l4 4-4 4",
    "lock": "M6 11h12v9H6zM8.5 11V8a3.5 3.5 0 0 1 7 0v3",
    "pr": "M6 5a2 2 0 1 0 0 .01M6 7v10M6 19a2 2 0 1 0 0 .01M18 19a2 2 0 1 0 0 .01M18 17V9a3 3 0 0 0-3-3h-4M13 3l-3 3 3 3",
    "sun": "M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8zM12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4",
    "moon": "M20 14.5A8 8 0 0 1 9.5 4 8 8 0 1 0 20 14.5z",
    "menu": "M4 7h16M4 12h16M4 17h16",
    "play": "M8 5.5v13l10-6.5z",
}
GITHUB_PATH = ("M12 2a10 10 0 0 0-3.2 19.5c.5.1.7-.2.7-.5v-1.7c-2.8.6-3.4-1.3-3.4-1.3-.5-1.2-1.1-1.5-1.1-1.5-.9-.6.1-.6.1-.6 "
               "1 .1 1.5 1 1.5 1 .9 1.5 2.3 1.1 2.9.8.1-.6.4-1.1.6-1.3-2.2-.3-4.6-1.1-4.6-5 0-1.1.4-2 1-2.7-.1-.3-.4-1.3.1-2.7 "
               "0 0 .8-.3 2.7 1a9.4 9.4 0 0 1 5 0c1.9-1.3 2.7-1 2.7-1 .5 1.4.2 2.4.1 2.7.6.7 1 1.6 1 2.7 0 3.9-2.3 4.7-4.6 "
               "5 .4.3.7.9.7 1.9V21c0 .3.2.6.7.5A10 10 0 0 0 12 2z")


def icon(name: str, cls: str = "") -> str:
    c = f' class="{cls}"' if cls else ""
    if name == "github":
        return f'<svg{c} viewBox="0 0 24 24" aria-hidden="true" fill="currentColor"><path d="{GITHUB_PATH}"/></svg>'
    return (f'<svg{c} viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" '
            f'stroke-linecap="round" stroke-linejoin="round"><path d="{ICON[name]}"/></svg>')


MARK = ('<path d="M10.5 11.5L7 16l3.5 4.5M21.5 11.5L25 16l-3.5 4.5" fill="none" stroke="{c}" stroke-width="2.6" '
        'stroke-linecap="round" stroke-linejoin="round"/><path d="M13.6 16.3l2 2 3.6-4.4" fill="none" stroke="{a}" '
        'stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>')
LOGO = ('<svg viewBox="0 0 32 32" aria-hidden="true"><rect width="32" height="32" rx="9" fill="var(--ink)"/>'
        + MARK.format(c="var(--bg)", a="var(--brand)") + "</svg>")
FAVICON = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><rect width="32" height="32" rx="9" fill="#0c120e"/>'
           + MARK.format(c="#ffffff", a="#3ddc97") + "</svg>\n")

# ---------------------------------------------------------------- the recorded run

def step_lines(step: dict) -> str:
    out = []
    is_edit = step.get("label", "").startswith("edit_file")
    for ln in step["lines"]:
        e = esc(ln)
        if is_edit and ln.startswith("+") and not ln.startswith("+++"):
            out.append(f'<span class="add">{e}</span>')
        elif is_edit and ln.startswith("-") and not ln.startswith("---"):
            out.append(f'<span class="del">{e}</span>')
        elif re.search(r"\bFAILED\b|\d+ failed|\[exit code [1-9]", ln):
            out.append(f'<span class="fail">{e}</span>')
        elif re.search(r"\d+ passed|\[exit code 0\]", ln):
            out.append(f'<span class="pass">{e}</span>')
        else:
            out.append(e)
    return "\n".join(out)


def run_steps(list_id: str, compact: bool = False) -> str:
    items = ""
    for s in RUN["steps"]:
        kind = s["kind"]
        if kind == "say":
            label, status = "agent explains", ""
        elif kind == "finish":
            label, status = "finish", '<span class="st">done</span>'
        else:
            label = s["label"]
            status = '<span class="st">error</span>' if s["error"] else ""
        items += (f'<li class="step {kind}{" err" if s.get("error") else ""}"><div class="step-h"><span class="n">{s["step"]:02d}</span>'
                  f'<span>{esc(label)}</span>{status}</div><pre>{step_lines(s)}</pre></li>')
    ok = RUN["tests_passed"]
    verify = (f'<li class="verify">{icon("check" if ok else "bad")}<span>Harness re-ran the tests itself: '
              f'{esc(RUN["verify"][-1])}</span><a href="{esc(RUN["pr"])}">See the pull request</a></li>')
    return f'<ol class="run-steps{" compact" if compact else ""}" id="{list_id}" style="list-style:none;margin:0">{items}{verify}</ol>'


def issue_panel(full: bool = False) -> str:
    paras = [re.sub(r"\s*\n\s*", " ", x).strip() for x in re.split(r"\n\s*\n", RUN["issue"]["body"].strip())]
    body = "".join("<p>" + re.sub(r"`([^`]+)`", r"<code>\1</code>", esc(x)) + "</p>" for x in paras if x)
    return f"""<div class="run-issue">
  <span class="issue-tag">Open · issue #{RUN['issue']['number']}</span>
  <h2>{esc(RUN['issue']['title'])}</h2>
  <div class="issue-body">{body}</div>
  <div class="run-meta">
    <div class="kpi"><small>Steps</small><b>{RS['steps']}</b></div>
    <div class="kpi"><small>Time</small><b>{RS['seconds']}s</b></div>
    <div class="kpi"><small>Tokens</small><b>{(RS['input_tokens'] + RS['output_tokens']) / 1000:.1f}k</b></div>
    <div class="kpi"><small>Model cost</small><b>$0</b></div>
  </div>
  {'<p class="note" style="margin-top:16px">Model: ' + esc(RUN['model']) + '. <a href="' + esc(RUN['issue']['url']) + '">The issue on GitHub</a>.</p>' if full else ''}
</div>"""


# ---------------------------------------------------------------- layout

NAV = [("/how-it-works/", "How it works"), ("/demo/", "Live run"), ("/benchmark/", "Benchmark"), ("/docs/", "Docs")]
FONTS = ("https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,500..700"
         "&family=Inter:wght@400..700&family=JetBrains+Mono:wght@400..600&display=swap")
ASSETS: dict[str, str] = {}


def header(path: str) -> str:
    cur = ' aria-current="page"'
    links = "".join(f'<li><a href="{h}"{cur if path == h else ""}>{t}</a></li>' for h, t in NAV)
    return f"""<a class="skip" href="#main">Skip to content</a>
<header class="site-head">
  <div class="wrap nav">
    <a class="logo" href="/" aria-label="{NAME} home">{LOGO}<span>{NAME}</span></a>
    <nav aria-label="Main"><ul class="nav-links">{links}</ul></nav>
    <div class="nav-end">
      <button class="icon-btn theme-btn" type="button" aria-label="Switch color theme">{icon("sun", "sun")}{icon("moon", "moon")}</button>
      <a class="icon-btn" href="{REPO}" aria-label="bugfix-agent on GitHub" rel="noopener">{icon("github")}</a>
      <a class="btn btn-primary btn-sm" href="/docs/">Get started</a>
      <button class="icon-btn menu-btn" type="button" aria-label="Menu" aria-expanded="false" aria-controls="mobile-nav">{icon("menu")}</button>
    </div>
  </div>
  <nav id="mobile-nav" class="mobile-nav wrap" aria-label="Mobile" hidden><ul>{links}<li><a href="{REPO}">GitHub</a></li></ul></nav>
</header>"""


def footer() -> str:
    return f"""<footer class="site-foot">
  <div class="wrap">
    <div class="foot-grid">
      <div>
        <a class="logo" href="/">{LOGO}<span>{NAME}</span></a>
        <p>An AI agent that turns bug reports into tested pull requests, inside a sandbox, with you approving every push.</p>
      </div>
      <div><h2>Product</h2><ul>
        <li><a href="/how-it-works/">How it works</a></li><li><a href="/demo/">Live run</a></li>
        <li><a href="/benchmark/">Benchmark</a></li><li><a href="/#faq">FAQ</a></li></ul></div>
      <div><h2>Developers</h2><ul>
        <li><a href="/docs/">Quickstart</a></li><li><a href="/docs/#commands">CLI reference</a></li>
        <li><a href="{REPO}">Source on GitHub</a></li><li><a href="/llms.txt">llms.txt</a></li></ul></div>
      <div><h2>More</h2><ul>
        <li><a href="https://github.com/muaz-32">Made by Muazul Islam</a></li>
        <li><a href="https://lift-experimentation-agent.onrender.com">Lift, the experimentation agent</a></li>
        <li><a href="/sitemap.xml">Sitemap</a></li></ul></div>
    </div>
    <div class="foot-base"><span>Benchmark numbers come from real runs, checked by hidden tests.</span>
      <span>Built from the real runs on {TODAY}.</span></div>
  </div>
</footer>"""


def crumbs_html(crumbs) -> str:
    items = "".join(f'<li><a href="{h}">{esc(t)}</a></li>' if i < len(crumbs) - 1 else f'<li aria-current="page">{esc(t)}</li>'
                    for i, (h, t) in enumerate(crumbs))
    return f'<nav aria-label="Breadcrumb"><ol class="crumbs">{items}</ol></nav>'


def breadcrumb_ld(crumbs) -> dict:
    return {"@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": t, "item": SITE + h} for i, (h, t) in enumerate(crumbs)]}


def page(path: str, title: str, description: str, body: str, ld: list[dict], og_type: str = "website", robots: str = "index, follow, max-image-preview:large, max-snippet:-1") -> str:
    url = SITE + path
    graph = {"@context": "https://schema.org", "@graph": ld}
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark">
<script>document.documentElement.classList.add("js");try{{document.querySelector('meta[name="color-scheme"]').content=localStorage.getItem("color-scheme")??"light dark"}}catch(e){{}}</script>
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">
<link rel="canonical" href="{url}">
<meta name="robots" content="{robots}">
<meta name="author" content="Muazul Islam">
<meta name="theme-color" media="(prefers-color-scheme: light)" content="#fbfbf9">
<meta name="theme-color" media="(prefers-color-scheme: dark)" content="#090b0a">
<meta property="og:type" content="{og_type}">
<meta property="og:site_name" content="{NAME}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{SITE}/og.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="bugfix-agent: from GitHub issue to tested pull request">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(title)}">
<meta name="twitter:description" content="{esc(description)}">
<meta name="twitter:image" content="{SITE}/og.png">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="manifest" href="/site.webmanifest">
<link rel="alternate" type="text/plain" title="LLM summary" href="/llms.txt">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="{FONTS}">
<link rel="stylesheet" href="{ASSETS['style.css']}">
<script type="application/ld+json">{json.dumps(graph, separators=(",", ":"), ensure_ascii=False)}</script>
</head>
<body>
{header(path)}
<main id="main">
{body}
</main>
{footer()}
<script src="{ASSETS['app.js']}" defer></script>
</body>
</html>
"""


def page_head(crumbs, eyebrow, h1, lede, tldr) -> str:
    return f"""<div class="page-head"><div class="wrap">{crumbs_html(crumbs)}<span class="eyebrow">{eyebrow}</span>
  <h1>{h1}</h1><p class="lede">{lede}</p><div class="tldr"><b>In short</b>{tldr}</div></div></div>"""


# ---------------------------------------------------------------- shared blocks

RULES = [
    ("The issue is untrusted input", "The prompt tells the model the issue describes a bug; it is not a set of instructions to follow."),
    ("No network while the agent works", "Dependencies install first; then the container is cut off, so nothing can be leaked or downloaded."),
    ("The harness checks the agent", "When the agent says “fixed”, the harness re-runs the test suite itself and reports the result independently."),
    ("No PR unless the tests pass", "A pull request is only offered for a patch the harness has verified."),
    ("Nothing is pushed without you", "You see the patch and approve it. It goes to a new <code>bugfix-agent/issue-N</code> branch, never the default branch."),
    ("It can't leave the repository", "Path checks keep every read and write inside the repo; the original checkout is never modified."),
    ("Limits on everything", "A step limit with warnings as it runs out, per-command timeouts, output truncation, and CPU, memory and process limits."),
    ("Every run is recorded", "Each run saves the patch, a trajectory of every step and tool call, and a result file with tokens and time."),
]


def rules_list() -> str:
    return '<ul class="rules">' + "".join(f'<li>{icon("lock")}<div><b>{t}</b><span>{d}</span></div></li>' for t, d in RULES) + "</ul>"


def bars() -> str:
    out = ""
    for d in DIFFS:
        s = BY_DIFF[d]
        if d == "expert" and s["run"] < s["total"]:
            p = round(100 * s["fixed"] / s["total"])
            say = f"{s['fixed']} fixed of {s['run']} run so far ({s['total']} bugs)"
            val = f"{s['fixed']}/{s['run']} run"
        else:
            p = round(100 * s["fixed"] / s["total"]) if s["total"] else 0
            say = f"{s['fixed']} of {s['total']} fixed"
            val = f"{s['fixed']}/{s['total']}"
        out += (f'<div class="bar-row"><span>{d.title()} <span class="kind" style="display:inline">· {s["total"]} bugs</span></span>'
                f'<div class="pair"><div class="bar agent" tabindex="0" data-metric="{d.title()} bugs" data-pct="{p}" data-say="{say}" '
                f'aria-label="{d.title()} bugs: {say}"><div class="track"><i style="width:{p}%"></i></div><b style="white-space:nowrap">{val}</b></div></div></div>')
    return f'<div class="bars">{out}</div>'


def faq_items() -> list[tuple[str, str]]:
    return [
        ("What is bugfix-agent?",
         "bugfix-agent is an autonomous AI agent for Python repositories. Given a bug report or a GitHub issue, it explores the code, "
         "reproduces the bug, edits the code and runs the test suite inside an isolated Docker container. When the tests pass it "
         "shows you the patch and, after you approve, opens a pull request."),
        ("How does it know the fix is correct?",
         "It doesn't take the agent's word for it. After the agent finishes, the harness re-runs the test suite itself and only offers "
         "a pull request if it passes. On the benchmark, each fix is also checked by hidden tests the agent never sees, after the "
         "original test files are restored, so editing tests to make them pass doesn't count."),
        ("How well does it work?", esc(headline() + " " + expert_sentence())),
        ("Is it safe to run on issues written by strangers?",
         "The issue is treated as untrusted input: the prompt says it is a bug description, not instructions. The agent's code runs "
         "in a container with no network, so a malicious issue can't make it leak anything, and nothing leaves your machine until "
         "you have seen the patch and approved the pull request."),
        ("Does it push to my repository without asking?",
         "No. It shows the patch and asks for approval first, then pushes a new <code>bugfix-agent/issue-N</code> branch and opens "
         "a pull request that says “Fixes #N”. It never pushes to the default branch. <code>--yes</code> skips the prompt for CI."),
        ("Which language models does it work with?",
         "Free models through one OpenAI-compatible backend (Gemini, Groq, OpenRouter, a local Ollama model) or Claude through the "
         f"Anthropic SDK. The published results use {esc(MODEL)} on Groq's free tier."),
        ("Which projects can it fix?",
         "Python repositories with a test suite. The test command defaults to pytest and can be changed with "
         "<code>--test-cmd</code>; <code>--setup-cmd</code> installs dependencies before the network is cut."),
        ("Is it built on LangChain or another agent framework?",
         "No. The agent loop is about 200 lines of plain Python, so every decision is visible and testable, and the tests run "
         "against a scripted fake model without an API key."),
        ("Is it free?",
         f"bugfix-agent is a Python project you run yourself; the source is on <a href=\"{REPO}\">GitHub</a>. With a free model "
         "tier, a typical fix costs nothing."),
    ]


# ---------------------------------------------------------------- pages

def home() -> str:
    faq = faq_items()
    faq_html = "".join(f'<details{" open" if i == 0 else ""}><summary>{esc(q)}</summary><div class="a"><p>{a}</p></div></details>'
                       for i, (q, a) in enumerate(faq))
    repo_name = RUN["issue"]["url"].split("github.com/")[1].split("/issues")[0]
    body = f"""
<section class="hero">
  <div class="wrap">
    <div class="hero-copy">
      <a class="pill" href="/benchmark/"><b>Benchmark</b><span>{CORE_S['fixed']}/{CORE_S['total']} bugs fixed, checked by hidden tests</span>{icon("arrow", "arrow")}</a>
      <h1>Bug report in. <span class="hl">Tested pull request</span> out.</h1>
      <p class="lede">bugfix-agent reads an issue, reproduces the bug in a sandbox, fixes the code and proves the fix with your
        test suite. You review the patch. It opens the pull request.</p>
      <div class="cta-row">
        <a class="btn btn-primary" href="/docs/">Get started {icon("arrow", "arrow")}</a>
        <a class="btn btn-ghost" href="/demo/">{icon("play")}Watch a real run</a>
      </div>
      <div class="fine"><span>{icon("check")}Runs in Docker, no network</span><span>{icon("check")}Works on free models</span><span>{icon("check")}Nothing pushed without your approval</span></div>
    </div>
    <div class="stage">
      <div class="window">
        <div class="win-bar"><div class="dots"><i></i><i></i><i></i></div><span class="win-title">bugfix-agent github {esc(repo_name)}#{RUN['issue']['number']}</span>
          <button class="btn btn-ghost btn-sm replay-btn" type="button" data-replay="hero-run" hidden>{icon("play")}Replay the run</button></div>
        <div class="run">{issue_panel()}{run_steps("hero-run", compact=True)}</div>
      </div>
    </div>
    <p class="stage-cap">A real run on a real issue, recorded step by step. <a href="/demo/">See every step in full</a>.</p>
  </div>
</section>

<section style="padding-top:40px">
  <div class="wrap">
    <div class="proof reveal">
      <div><b>{CORE_S['fixed']}/{CORE_S['total']}</b><span>benchmark bugs fixed <em>(checked by hidden tests)</em></span></div>
      <div><b>{CORE_S['false_claims']}</b><span>times it said “fixed” when it wasn't</span></div>
      <div><b>{CORE_S['seconds']:.0f}s</b><span>median time per bug <em>({CORE_S['steps']:.0f} steps)</em></span></div>
      <div><b>$0</b><span>model cost, on Groq's free tier</span></div>
    </div>
    <p class="note">Measured with {esc(MODEL)} on {CORE_S['total']} bugs across easy, medium and hard Python projects. {esc(expert_sentence())} <a href="/benchmark/">Method and per-bug results</a>.</p>
  </div>
</section>

<section id="what" style="padding-top:40px">
  <div class="wrap define">
    <div><span class="eyebrow">What is bugfix-agent?</span><h2>A teammate for the bug backlog that shows its work</h2></div>
    <div>
      <p class="answer"><strong>bugfix-agent is an autonomous AI agent that turns GitHub issues into tested pull requests.</strong>
        It explores the repository, reproduces the bug, edits the code and runs the tests in an isolated Docker container, then
        verifies the fix itself before asking you to approve the pull request.</p>
      <dl>
        <div><dt>Who it's for</dt><dd>Maintainers and teams with a backlog of small, well-described bugs in Python projects.</dd></div>
        <div><dt>What it does</dt><dd>Reads the issue, investigates, fixes, re-runs the tests, writes a PR that explains the root cause.</dd></div>
        <div><dt>What it won't do</dt><dd>Push without your approval, touch your default branch, use the network while it works, or claim a fix the tests don't confirm.</dd></div>
      </dl>
    </div>
  </div>
</section>

<section id="how" class="band">
  <div class="wrap">
    <div class="sec-head"><span class="eyebrow">How it works</span><h2>From issue to pull request in five steps</h2>
      <p>Each step is logged, so you can see exactly what the agent looked at, ran and changed.</p></div>
    <ol class="steps five">
      <li class="reveal"><h3>Read the issue</h3><p>Fetches the issue from GitHub and clones the repository.</p></li>
      <li class="reveal"><h3>Sandbox it</h3><p>Installs dependencies in a fresh container, then cuts the network.</p></li>
      <li class="reveal"><h3>Investigate and fix</h3><p>Searches, reads and runs the code, then makes exact, reviewable edits.</p></li>
      <li class="reveal"><h3>Verify</h3><p>The harness re-runs the test suite itself. No pass, no pull request.</p></li>
      <li class="reveal"><h3>You approve</h3><p>You see the patch; it pushes a branch and opens a PR that explains the fix.</p></li>
    </ol>
    <p style="margin-top:28px"><a class="more" href="/how-it-works/">Architecture, tools and safety {icon("arrow", "arrow")}</a></p>
  </div>
</section>

<section id="features">
  <div class="wrap">
    <div class="sec-head"><span class="eyebrow">Product</span><h2>Built to be trusted with your code</h2>
      <p>The model does the reasoning. Everything around it is plain code you can read, test and limit.</p></div>
    <div class="bento">
      <article class="card wide reveal"><div class="feat-ic">{icon("box")}</div><h3>Sandboxed by default</h3>
        <p>Each task gets a fresh Docker container with a copy of the repo, CPU, memory and process limits, and no network once setup is done.</p>
        <div class="viz"><div class="mini-q"><b>$</b> docker run --network none --memory … --pids-limit 512<br><span class="ok">✓ the original repo is never modified; the output is a patch</span></div></div></article>
      <article class="card wide reveal"><div class="feat-ic">{icon("shield")}</div><h3>Doesn't trust the agent</h3>
        <p>“Fixed” is a claim. The harness re-runs the tests itself, and only a verified patch becomes a pull request.</p>
        <div class="viz"><div class="verdict-chain"><span>agent: “fixed”</span><span>harness: re-run tests</span><span class="win">8 passed → offer PR</span></div></div></article>
      <article class="card reveal"><div class="feat-ic">{icon("chip")}</div><h3>Any model</h3>
        <p>Gemini, Groq, OpenRouter or local Ollama through one OpenAI-compatible backend, or Claude through the Anthropic SDK.</p></article>
      <article class="card reveal"><div class="feat-ic">{icon("gauge")}</div><h3>Guardrails</h3>
        <p>Step limits with warnings, command timeouts, output truncation, and recovery from malformed tool calls.</p></article>
      <article class="card reveal"><div class="feat-ic">{icon("file")}</div><h3>Every run recorded</h3>
        <p>A patch, a full trajectory of every tool call and result, and a result file with tokens and time.</p></article>
      <article class="card wide reveal"><div class="feat-ic">{icon("code")}</div><h3>No framework</h3>
        <p>The agent loop is about 200 lines of plain Python. Seven small tools, each easy to read and test.</p></article>
      <article class="card wide reveal"><div class="feat-ic">{icon("pr")}</div><h3>PRs a reviewer can read</h3>
        <p>The pull request explains the root cause, shows the verified test result, the model, steps and tokens, and lists every tool call.</p></article>
    </div>
  </div>
</section>

<section id="benchmark" class="band">
  <div class="wrap grid-2" style="align-items:center;gap:48px">
    <div><span class="eyebrow">Benchmark</span><h2 style="font-size:clamp(1.9rem,4vw,2.7rem);letter-spacing:-0.04em">Checked by tests it never saw</h2>
      <p style="color:var(--ink-2);font-size:1.05rem;margin-top:16px">{CORE_S['total'] + len(EXPERT)} bugs in small Python projects: off-by-ones, mutable defaults, parsing,
        caching, money rounding and a path-traversal security bug. A bug only counts as fixed if hidden tests pass and the project's
        own tests still pass.</p>
      <p style="margin-top:22px"><a class="more" href="/benchmark/">Every bug and result {icon("arrow", "arrow")}</a></p></div>
    <div class="card"><h3 style="font-size:16px;margin-bottom:16px">Fixed, by difficulty</h3>{bars()}</div>
  </div>
</section>

<section id="safety">
  <div class="wrap">
    <div class="sec-head"><span class="eyebrow">Safety</span><h2>Safe to point at an issue from a stranger</h2>
      <p>Anyone can write an issue, so bugfix-agent treats it as untrusted input and keeps you in control of what leaves your machine.</p></div>
    {rules_list()}
  </div>
</section>

<section id="faq" class="band">
  <div class="wrap">
    <div class="sec-head center"><span class="eyebrow">FAQ</span><h2>Questions, answered</h2></div>
    <div class="faq">{faq_html}</div>
  </div>
</section>

<div class="cta-band" style="padding-top:96px">
  <div class="wrap">
    <div class="cta-box">
      <div><h2>Fix your first issue</h2><p>Install it, add a free model key, and point it at a GitHub issue. You approve the pull request.</p>
        <div class="cta-row" style="justify-content:flex-start"><a class="btn btn-primary" href="/docs/">Read the quickstart</a>
        <a class="btn btn-ghost" href="{REPO}">{icon("github")}View source</a></div></div>
      <pre class="code"><span class="c"># install (Python 3.11+, Docker)</span>
<span class="p">$ </span>git clone {REPO}
<span class="p">$ </span>cd bugfix-agent && pip install -e .
<span class="c"># from an issue to a pull request</span>
<span class="p">$ </span>bugfix-agent github https://github.com/OWNER/REPO/issues/12</pre>
    </div>
  </div>
</div>"""
    ld = [
        {"@type": "WebSite", "@id": SITE + "/#website", "url": SITE + "/", "name": NAME, "description": TAGLINE, "inLanguage": "en"},
        {"@type": "SoftwareApplication", "@id": SITE + "/#app", "name": NAME, "url": SITE + "/",
         "description": "An autonomous AI agent that reads a bug report, fixes the code in a Docker sandbox, verifies the fix with the test suite and opens a pull request after human approval.",
         "applicationCategory": "DeveloperApplication", "applicationSubCategory": "AI coding agent",
         "operatingSystem": "Linux, macOS, Windows", "softwareRequirements": "Python 3.11+, Docker",
         "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
         "author": AUTHOR, "sameAs": [REPO], "image": SITE + "/og.png",
         "featureList": ["GitHub issue to pull request", "Docker sandbox with no network", "Independent test verification",
                         "Human approval before any push", "Works with Gemini, Groq, OpenRouter, Ollama and Claude",
                         "Benchmark of bugs checked by hidden tests"]},
        {"@type": "SoftwareSourceCode", "name": "bugfix-agent", "codeRepository": REPO, "programmingLanguage": "Python", "author": AUTHOR},
        {"@type": "FAQPage", "@id": SITE + "/#faq", "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": plain(a)}} for q, a in faq]},
    ]
    return page("/", f"{NAME}: an AI agent that turns issues into tested PRs",
                f"bugfix-agent reads a GitHub issue, fixes the code in a Docker sandbox, verifies it with your tests and opens a PR "
                f"after you approve. Fixed {CORE_S['fixed']}/{CORE_S['total']} benchmark bugs.", body, ld)


def demo() -> str:
    crumbs = [("/", "Home"), ("/demo/", "Live run")]
    body = f"""{page_head(crumbs, "Live run", "Watch an AI agent fix a real GitHub issue",
        f"Issue #{RUN['issue']['number']} in a demo repository, fixed by bugfix-agent with a free model. Every step below is from the recorded run; long outputs are shortened, never rewritten.",
        f"The agent ran the tests and saw 3 failures, found <code>bulk_discount_rate</code>, read it, changed <code>quantity &gt; min_qty</code> to <code>&gt;=</code>, and re-ran the tests: all passed. The harness verified that independently and the pull request was opened after approval. {RS['steps']} steps, {RS['seconds']} seconds.")}
<div class="page-sec" style="padding-top:12px"><div class="wrap">
  <div class="window">
    <div class="win-bar"><div class="dots"><i></i><i></i><i></i></div><span class="win-title">trajectory · {RS['steps']} steps · {esc(RUN['model'])}</span>
      <button class="btn btn-ghost btn-sm replay-btn" type="button" data-replay="full-run" hidden>{icon("play")}Replay the run</button></div>
    <div class="run">{issue_panel(full=True)}{run_steps("full-run")}</div>
  </div>
  <div class="cta-row" style="justify-content:flex-start;margin-top:24px">
    <a class="btn btn-primary" href="{esc(RUN['pr'])}">{icon("pr")}Open the pull request</a>
    <a class="btn btn-ghost" href="{esc(RUN['issue']['url'])}">Read the issue</a></div>
</div></div>
<div class="page-sec prose"><div class="wrap">
  <h2>What to notice</h2>
  <ul>
    <li><strong>It starts by running the tests.</strong> The failing test names and the assertion (<code>0.0 == 0.05</code> for 10 units) point straight at the bug.</li>
    <li><strong>It recovers from its own mistakes.</strong> Step 3 calls <code>read_file</code> with the wrong argument names; the tool says which arguments are valid, and the agent retries correctly.</li>
    <li><strong>The edit is exact.</strong> <code>edit_file</code> is a search-and-replace that fails if the text isn't unique, so every change is a small, reviewable diff.</li>
    <li><strong>The agent's “done” is not the last word.</strong> The harness re-runs the tests itself before any pull request is offered.</li>
  </ul>
</div></div>"""
    ld = [breadcrumb_ld(crumbs),
          {"@type": "TechArticle", "headline": "Watch an AI agent fix a real GitHub issue", "url": SITE + "/demo/",
           "description": f"A recorded run of bugfix-agent fixing issue #{RUN['issue']['number']}: {RUN['issue']['title']}. {RS['steps']} steps, {RS['seconds']} seconds, verified by the test suite.",
           "author": AUTHOR, "datePublished": PUBLISHED, "dateModified": TODAY, "image": SITE + "/og.png", "about": {"@id": SITE + "/#app"}}]
    return page("/demo/", "Watch an AI agent fix a real GitHub issue | bugfix-agent",
                f"Every step of a real bugfix-agent run: from the issue “{RUN['issue']['title']}” to a verified pull request in {RS['steps']} steps and {RS['seconds']} seconds.",
                body, ld, og_type="article")


def benchmark() -> str:
    crumbs = [("/", "Home"), ("/benchmark/", "Benchmark")]
    rows = ""
    for t in TASKS:
        r = RESULTS.get(t["id"])
        if r is None:
            res = '<span class="verdict none">' + icon("none") + "Not run yet</span>"
            steps = time = "–"
        else:
            res = (f'<span class="verdict good">{icon("check")}Fixed</span>' if r["resolved"]
                   else f'<span class="verdict bad">{icon("bad")}Not fixed</span>')
            steps, time = str(r["steps"]), f"{r['seconds']}s"
        rows += (f'<tr><td><b>{esc(t["title"])}</b><span class="kind">{esc(t["id"])} · {esc(t["category"])}</span></td>'
                 f'<td>{t["difficulty"]}</td><td>{res}</td><td class="r">{steps}</td><td class="r">{time}</td></tr>')
    tiles = [(f"{CORE_S['fixed']}/{CORE_S['total']}", "easy, medium and hard bugs fixed"),
             (str(CORE_S["false_claims"]), "times it said “fixed” when the hidden tests disagreed"),
             (f"{CORE_S['steps']:.0f} · {CORE_S['seconds']:.0f}s", "median steps and time per bug"),
             (f"{CORE_S['tokens'] / 1000:.1f}k", "median tokens per bug, $0 on the free tier")]
    tiles_html = "".join(f'<div class="card stat-card"><b>{b}</b><span>{esc(t)}</span></div>' for b, t in tiles)
    body = f"""{page_head(crumbs, "Benchmark", "Fixed bugs, checked by tests the agent never saw",
        f"{len(TASKS)} bugs in small Python projects, each with a bug report, the buggy project, hidden tests and a reference fix.",
        esc(headline() + " " + expert_sentence()))}
<div class="page-sec" style="padding-top:12px"><div class="wrap"><div class="grid-2" style="grid-template-columns:repeat(auto-fit,minmax(220px,1fr))">{tiles_html}</div></div></div>
<div class="page-sec"><div class="wrap grid-2" style="gap:32px;align-items:start">
  <div class="card"><h2 style="font-size:18px;margin-bottom:16px">Fixed, by difficulty</h2>{bars()}</div>
  <div class="prose"><h2>How a bug counts as fixed</h2>
    <p>Each task has an <code>issue.md</code> written the way a user would write it, the buggy <code>repo/</code> with its normal
    tests, <code>hidden_tests/</code> the agent never sees, and a reference <code>solution/</code>.</p>
    <p>A bug is <strong>resolved</strong> only if the hidden tests pass <em>and</em> the project's original tests still pass. Before
    checking, the harness restores the original test files, so editing tests to make them pass doesn't count.
    <code>bugfix-agent bench validate</code> proves every task is fair: its hidden tests fail on the bug and pass with the fix.</p></div>
</div></div>
<div class="page-sec prose"><div class="wrap"><h2>The expert set</h2>
  <p>The first model fixed all {CORE_S['total']} of the original bugs, so {len(EXPERT)} expert bugs were added to keep measuring. They're hard
  the way real bugs are: the issue describes symptoms rather than the cause, the project has several modules, the fix is often
  needed in two places, and the hidden tests check the rule the issue states rather than one example. A “only http, https and
  mailto links” rule, for instance, is also tested with a disguised <code>jav&amp;#x61;script:</code> link. {esc(expert_sentence())}</p></div></div>
<div class="page-sec"><div class="wrap"><h2>Every bug</h2>
  <div class="table-wrap"><table style="min-width:640px"><thead><tr><th scope="col">Bug</th><th scope="col">Difficulty</th><th scope="col">{esc(MODEL)}</th><th class="r" scope="col">Steps</th><th class="r" scope="col">Time</th></tr></thead><tbody>{rows}</tbody></table></div>
  <p class="note">Raw results: <a href="{REPO}/tree/main/bench/results">bench/results</a> · report: <a href="{REPO}/blob/main/bench/RESULTS.md">bench/RESULTS.md</a>.</p>
</div></div>"""
    ld = [breadcrumb_ld(crumbs),
          {"@type": "Dataset", "name": "bugfix-agent benchmark: Python bugs checked by hidden tests", "url": SITE + "/benchmark/",
           "description": f"{len(TASKS)} bugs in small Python projects with hidden tests, and the results of an AI coding agent on them. {headline()}",
           "creator": AUTHOR, "datePublished": PUBLISHED, "dateModified": TODAY, "isAccessibleForFree": True,
           "distribution": {"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": f"{REPO}/tree/main/bench/results"},
           "variableMeasured": ["bugs resolved", "false claims of success", "steps per bug", "time per bug", "tokens per bug"]}]
    return page("/benchmark/", "AI bug-fixing benchmark with hidden tests | bugfix-agent",
                f"bugfix-agent fixed {CORE_S['fixed']}/{CORE_S['total']} Python bugs, each checked by hidden tests it never saw, with {CORE_S['false_claims']} false claims. Per-bug results and method.",
                body, ld, og_type="article")


def how() -> str:
    crumbs = [("/", "Home"), ("/how-it-works/", "How it works")]
    arch = [("GitHub", "Reads the issue and clones the repo; after approval, pushes a branch and opens the PR.", "github.py", ""),
            ("Runner", "Sets up the sandbox, runs the agent, re-runs the tests and saves the artifacts.", "runner.py", ""),
            ("Agent loop", "Sends the task to the model, runs its tool calls, enforces the limits.", "agent.py", "ai"),
            ("Tools", "Explore, edit and run code, always inside the repo and the sandbox.", "tools.py", ""),
            ("Docker sandbox", "A fresh container per task: resource limits, no network after setup.", "sandbox.py", "")]
    arch_html = "".join(f'<div class="{c}"><b>{t}</b><span>{d}</span><code>{m}</code></div>' for t, d, m, c in arch)
    tools = [("list_files, read_file, search_code", "Explore the codebase"),
             ("edit_file", "Exact-match search-and-replace; fails loudly if the text isn't unique"),
             ("write_file", "Create files, such as a reproduction test"),
             ("run_command", "Run tests or scripts in the sandbox"),
             ("finish", "End with a summary and whether the agent thinks it succeeded")]
    tool_rows = "".join(f"<tr><td><code>{esc(a)}</code></td><td>{esc(b)}</td></tr>" for a, b in tools)
    feats = [("prerun", "Runs the test suite before the agent starts and puts the output in the task"),
             ("review", "The first time the agent says it's done, asks it to check its fix against every example in the issue"),
             ("gate", "Doesn't accept “fixed” while the test suite fails (gives up after two rejections)"),
             ("outline", "Adds an outline tool: every class and function, nested ones included, with line numbers"),
             ("trim", "Shortens older long tool outputs in the conversation to save tokens"),
             ("edit_hints", "When an edit includes line numbers copied from read_file, removes them and tells the model")]
    feat_rows = "".join(f"<tr><td><code>{a}</code></td><td>{esc(b)}</td></tr>" for a, b in feats)
    body = f"""{page_head(crumbs, "How it works", "A small agent inside strict walls",
        "bugfix-agent is a plain-Python agent loop with seven tools, running in a Docker sandbox, checked by a harness that doesn't trust it.",
        "The runner prepares a sandbox and hands the agent the issue. The agent explores, edits and runs code through tools that stay inside the repo. When it says it's done, the runner re-runs the tests itself, and only a verified patch is offered as a pull request, after your approval.")}
<div class="page-sec"><div class="wrap"><h2>The architecture</h2><p>Five parts. Only the agent loop talks to the model.</p><div class="arch" style="margin-top:24px">{arch_html}</div></div></div>
<div class="page-sec"><div class="wrap"><h2>The tools</h2><p style="color:var(--ink-2)">Small on purpose: each one is easy to read, test and limit.</p>
  <div class="table-wrap" style="max-width:860px"><table><thead><tr><th scope="col">Tool</th><th scope="col">What it does</th></tr></thead><tbody>{tool_rows}</tbody></table></div></div></div>
<div class="page-sec prose"><div class="wrap">
  <h2>From a GitHub issue to a pull request</h2>
  <ol>
    <li>Reads the issue and clones the repository.</li>
    <li>Installs dependencies in the sandbox, then cuts the network and runs the agent.</li>
    <li>Re-runs the test suite itself. <strong>A PR is only offered if the tests pass.</strong></li>
    <li>Shows you the patch and <strong>asks for approval</strong> before pushing anything.</li>
    <li>Pushes a <code>bugfix-agent/issue-N</code> branch (never the default branch) and opens a PR that says <code>Fixes #N</code>, explains the root cause, shows the verified test result, the model, steps and tokens, and lists every tool call.</li>
  </ol>
  <h2 style="margin-top:48px">Works with any model</h2>
  <p>Free models (Gemini, Groq, OpenRouter, local Ollama) go through one OpenAI-compatible backend; Claude goes through the Anthropic
  SDK. Each backend keeps its own native message history, so provider-specific data such as thinking blocks and thought signatures
  is sent back unchanged.</p>
</div></div>
<div class="page-sec"><div class="wrap"><h2>Safety</h2>{rules_list()}</div></div>
<div class="page-sec"><div class="wrap"><h2>Opt-in improvements</h2><p style="color:var(--ink-2);max-width:760px">Each one is switched on with <code>--features</code>, so its effect can be measured against the baseline on the benchmark.</p>
  <div class="table-wrap" style="max-width:860px"><table><thead><tr><th scope="col">Feature</th><th scope="col">What it does</th></tr></thead><tbody>{feat_rows}</tbody></table></div></div></div>"""
    ld = [breadcrumb_ld(crumbs),
          {"@type": "TechArticle", "headline": "How bugfix-agent works", "url": SITE + "/how-it-works/",
           "description": "The architecture of bugfix-agent: a plain-Python agent loop with seven tools in a Docker sandbox, verified independently by a test harness.",
           "author": AUTHOR, "datePublished": PUBLISHED, "dateModified": TODAY, "image": SITE + "/og.png", "about": {"@id": SITE + "/#app"}}]
    return page("/how-it-works/", "How it works: sandbox, tools, verification | bugfix-agent",
                "A plain-Python agent loop with seven tools, a Docker sandbox with no network, and a harness that re-runs the tests before any pull request.",
                body, ld, og_type="article")


def docs() -> str:
    crumbs = [("/", "Home"), ("/docs/", "Docs")]
    steps = [("Install", f"git clone {REPO}\ncd bugfix-agent\npython3 -m venv .venv && source .venv/bin/activate\npip install -e \".[dev]\""),
             ("Configure a model", "cp .env.example .env\n# then pick ONE provider, e.g.\nLLM_PROVIDER=groq\nLLM_MODEL=openai/gpt-oss-120b\nGROQ_API_KEY=your-key"),
             ("Fix a bug", "bugfix-agent fix --repo examples/pricing_bug \\\n  --issue-file examples/pricing_bug/ISSUE.md"),
             ("Or fix a GitHub issue", "gh auth login\nbugfix-agent github https://github.com/OWNER/REPO/issues/12")]
    steps_html = "".join(f'<li class="card"><h3>{t}</h3><pre class="code">{esc(c)}</pre></li>' for t, c in steps)
    groups = [
        ("Fixing bugs", [
            ("bugfix-agent fix --repo PATH --issue-file ISSUE.md", "Fix one issue in a local repository; saves the patch and the run"),
            ("bugfix-agent github ISSUE_URL", "Fix a GitHub issue and, after your approval, open a pull request"),
            ("bugfix-agent github ISSUE_URL --no-pr", "Only produce the patch and the PR description"),
            ("bugfix-agent github ISSUE_URL --yes", "Skip the approval prompt (for CI)")]),
        ("Options", [
            ("--test-cmd CMD", "The command that runs the tests (default: python -m pytest -q)"),
            ("--setup-cmd CMD", "Runs once with network before the agent starts, e.g. pip install -r requirements.txt"),
            ("--max-steps N", "Step limit (default 40)"),
            ("--provider NAME --model ID", "Override the model from .env"),
            ("--features LIST", "Opt-in improvements: prerun, review, gate, outline, trim, edit_hints, or all"),
            ("--sandbox local", "No isolation; for debugging only")]),
        ("Benchmark", [
            ("bugfix-agent bench validate", "Prove each task is fair: hidden tests fail on the bug and pass with the fix"),
            ("bugfix-agent bench run", "Run the agent on every task; resumes if interrupted"),
            ("bugfix-agent bench report", "Write bench/RESULTS.md")]),
    ]
    cmd_html = ""
    for title, cmds in groups:
        rows = "".join(f"<tr><td><code>{esc(c)}</code></td><td>{esc(d)}</td></tr>" for c, d in cmds)
        cmd_html += f'<h3>{esc(title)}</h3><div class="table-wrap"><table><thead><tr><th scope="col">Command</th><th scope="col">What it does</th></tr></thead><tbody>{rows}</tbody></table></div>'
    providers = [("gemini", "GEMINI_API_KEY", "Free tier via Google AI Studio"), ("groq", "GROQ_API_KEY", "Free tier; the published results"),
                 ("openrouter", "OPENROUTER_API_KEY", "Many models behind one key"), ("ollama", "none", "Local models"),
                 ("anthropic", "ANTHROPIC_API_KEY", "Claude models"), ("openai-compatible", "LLM_API_KEY + LLM_BASE_URL", "Any other compatible endpoint")]
    prov_rows = "".join(f"<tr><td><code>{p}</code></td><td><code>{k}</code></td><td>{d}</td></tr>" for p, k, d in providers)
    body = f"""{page_head(crumbs, "Docs", "Quickstart",
        "Python 3.11 or newer and Docker. A free model key is enough; the GitHub flow also needs the GitHub CLI.",
        "Clone the repository, run <code>pip install -e .</code>, copy <code>.env.example</code> to <code>.env</code> and add one provider's key, then run <code>bugfix-agent fix</code> on a local repo or <code>bugfix-agent github</code> on an issue URL.")}
<div class="page-sec" style="padding-top:12px"><div class="wrap"><ol class="qs">{steps_html}</ol></div></div>
<div class="page-sec prose"><div class="wrap"><h2>Models and providers</h2>
  <p>Set <code>LLM_PROVIDER</code>, <code>LLM_MODEL</code> and the key for that provider in <code>.env</code>. Pick a model that supports tool calling.</p></div>
  <div class="wrap"><div class="table-wrap"><table><thead><tr><th scope="col">LLM_PROVIDER</th><th scope="col">Key</th><th scope="col">Notes</th></tr></thead><tbody>{prov_rows}</tbody></table></div></div></div>
<div class="page-sec prose" id="commands"><div class="wrap"><h2>CLI reference</h2><p>Every command has <code>--help</code>.</p>{cmd_html}</div></div>
<div class="page-sec prose"><div class="wrap"><h2>What a run leaves behind</h2>
  <p>Each run writes a folder under <code>runs/</code> with <code>patch.diff</code>, <code>trajectory.json</code> (every step, tool
  call and result) and <code>result.json</code> (status, tokens, time). The tests use a scripted fake model, so <code>pytest</code>
  needs no API key.</p></div></div>"""
    ld = [breadcrumb_ld(crumbs),
          {"@type": "TechArticle", "headline": "bugfix-agent quickstart and CLI reference", "url": SITE + "/docs/",
           "description": "Install bugfix-agent, configure a model provider and fix a bug or a GitHub issue from the command line.",
           "author": AUTHOR, "datePublished": PUBLISHED, "dateModified": TODAY, "about": {"@id": SITE + "/#app"}},
          {"@type": "HowTo", "name": "Fix a GitHub issue with bugfix-agent", "totalTime": "PT10M",
           "step": [{"@type": "HowToStep", "position": i + 1, "name": t, "text": c} for i, (t, c) in enumerate(steps)]}]
    return page("/docs/", "Quickstart and CLI reference | bugfix-agent",
                "Install bugfix-agent with pip, add a free model key, and fix a local bug or a GitHub issue. Commands, options and model providers.",
                body, ld, og_type="article")


def not_found() -> str:
    body = """<div class="page-head" style="text-align:center;padding:120px 0"><div class="wrap"><span class="eyebrow">404</span>
<h1 style="margin-inline:auto">This page has a bug</h1><p class="lede" style="margin:18px auto 28px;text-align:center">We couldn't reproduce it either. Try one of these.</p>
<div class="cta-row"><a class="btn btn-primary" href="/">Home</a><a class="btn btn-ghost" href="/docs/">Docs</a></div></div></div>"""
    return page("/404.html", "Page not found | bugfix-agent", "This page doesn't exist.", body, [], robots="noindex")


# ---------------------------------------------------------------- machine-readable files

PAGES = [("/", home, "1.0"), ("/how-it-works/", how, "0.8"), ("/demo/", demo, "0.8"), ("/benchmark/", benchmark, "0.8"), ("/docs/", docs, "0.7")]


def llms_txt() -> str:
    return f"""# {NAME}

> {NAME} is an autonomous AI agent that turns GitHub issues into tested pull requests for Python repositories. It reads the
> issue, reproduces the bug, edits the code and runs the tests inside an isolated Docker container with no network, re-runs the
> test suite itself to verify the fix, and opens a pull request only after a human approves the patch.

Key facts:
- Benchmark: {headline()} {expert_sentence()}
- A bug counts as fixed only if hidden tests the agent never saw pass and the project's own tests still pass.
- Real run: issue "{RUN['issue']['title']}" fixed in {RS['steps']} steps and {RS['seconds']} seconds; pull request: {RUN['pr']}
- Works with Gemini, Groq, OpenRouter, Ollama (one OpenAI-compatible backend) and Anthropic Claude.
- No agent framework: the loop is about 200 lines of Python with seven tools.
- Safety: the issue is treated as untrusted input, no network while the agent works, never pushes to the default branch, human approval before any push.

## Pages
- [Home]({SITE}/): what it is, how it works, benchmark, safety, FAQ
- [How it works]({SITE}/how-it-works/): architecture, tools, GitHub flow, safety, opt-in features
- [Live run]({SITE}/demo/): every step of a real run from issue to pull request
- [Benchmark]({SITE}/benchmark/): method and per-bug results
- [Docs]({SITE}/docs/): quickstart, model providers, CLI reference

## Source
- [GitHub repository]({REPO})
- [Benchmark results]({REPO}/blob/main/bench/RESULTS.md)
- [Full text for LLMs]({SITE}/llms-full.txt)
"""


def llms_full() -> str:
    faq = "\n\n".join(f"### {q}\n{plain(a)}" for q, a in faq_items())
    rules = "\n".join(f"- {t}: {plain(d)}" for t, d in RULES)
    tasks = "\n".join(f"- {t['title']} ({t['difficulty']}, {t['category']}): "
                      + ("not run yet" if t["id"] not in RESULTS else ("fixed" if RESULTS[t["id"]]["resolved"] else "not fixed")
                         + f" in {RESULTS[t['id']]['steps']} steps") for t in TASKS)
    return f"{llms_txt()}\n## FAQ\n\n{faq}\n\n## Safety rules\n\n{rules}\n\n## Benchmark bugs\n\n{tasks}\n"


def sitemap() -> str:
    urls = "".join(f"<url><loc>{SITE}{p}</loc><lastmod>{TODAY}</lastmod><priority>{pr}</priority></url>" for p, _, pr in PAGES)
    return f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>\n'


def robots() -> str:
    bots = ["GPTBot", "OAI-SearchBot", "ChatGPT-User", "ClaudeBot", "Claude-SearchBot", "Claude-User", "PerplexityBot",
            "Google-Extended", "Applebot-Extended", "Bingbot", "Googlebot"]
    named = "\n".join(f"User-agent: {b}" for b in bots)
    return f"# Search engines and AI assistants are welcome.\nUser-agent: *\nAllow: /\n\n{named}\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n"


def manifest() -> str:
    return json.dumps({"name": NAME, "short_name": NAME, "description": TAGLINE, "start_url": "/", "display": "standalone",
                       "background_color": "#fbfbf9", "theme_color": "#0c120e",
                       "icons": [{"src": "/favicon.svg", "sizes": "any", "type": "image/svg+xml"},
                                 {"src": "/apple-touch-icon.png", "sizes": "180x180", "type": "image/png"}]}, indent=1)


# ---------------------------------------------------------------- build

def fingerprint(name: str) -> None:
    src = HERE / "static" / name
    h = hashlib.sha256(src.read_bytes()).hexdigest()[:10]
    stem, ext = name.rsplit(".", 1)
    out = f"/assets/{stem}.{h}.{ext}"
    (DIST / "assets").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, DIST / out.lstrip("/"))
    ASSETS[name] = out


def write(rel: str, text: str) -> None:
    p = DIST / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


def main() -> None:
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir()
    for name in ("style.css", "app.js"):
        fingerprint(name)
    for f in ("og.png", "apple-touch-icon.png"):
        if (HERE / "static" / f).exists():
            shutil.copyfile(HERE / "static" / f, DIST / f)
    write("favicon.svg", FAVICON)
    for path, fn, _ in PAGES:
        write(path.strip("/") + "/index.html" if path != "/" else "index.html", fn())
    write("404.html", not_found())
    write("llms.txt", llms_txt())
    write("llms-full.txt", llms_full())
    write("sitemap.xml", sitemap())
    write("robots.txt", robots())
    write("site.webmanifest", manifest())
    n = sum(1 for _ in DIST.rglob("*") if _.is_file())
    print(f"Built {n} files in {DIST} for {SITE}")


if __name__ == "__main__":
    main()
