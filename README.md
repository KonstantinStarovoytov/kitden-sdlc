<p align="center">
  <a href="https://konstantinstarovoytov.github.io/kitden-sdlc/map/"><img src="docs/images/logo-animated.svg" width="96" alt="kitden-sdlc: Kitden's house cut by a dashed line, an outline on the reading side and solid on the writing side. Opens the live map."></a>
</p>

<h1 align="center">kitden-sdlc</h1>

<p align="center"><strong>The job that runs a model can never write.</strong></p>

<p align="center">
  Two AI reviewers, a client watcher and a release agent work on
  <a href="https://github.com/KonstantinStarovoytov/kitden">Kitden</a>,<br>
  a tool that shows what Claude Code, Codex and Cursor load.<br>
  Their models cannot push, comment, tag or merge: a job with no model does that.
</p>

<p align="center">
  <img src="docs/images/rule-light.svg#gh-light-mode-only" width="720" alt="The rule, in every agent workflow. The steps in order, with who does each. Untrusted text: a pull request, release notes, docs; A model reads it: no way to push, post or merge; A bot writes: the checked text; no model here; You: decide; no agent approves or blocks.">
  <img src="docs/images/rule-dark.svg#gh-dark-mode-only" width="720" alt="The rule, in every agent workflow. The steps in order, with who does each. Untrusted text: a pull request, release notes, docs; A model reads it: no way to push, post or merge; A bot writes: the checked text; no model here; You: decide; no agent approves or blocks.">
</p>

<p align="center">
  <a href="https://github.com/KonstantinStarovoytov/kitden-sdlc/blob/numbers/numbers.md"><img src="https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fraw.githubusercontent.com%2FKonstantinStarovoytov%2Fkitden-sdlc%2Fnumbers%2Fnumbers.json&query=%24.reviews.prs&label=pull%20requests%20reviewed%20in%2090%20days&color=C85835" alt="Pull requests reviewed in the last 90 days"></a>
  <a href="https://github.com/KonstantinStarovoytov/kitden-sdlc/blob/numbers/numbers.md"><img src="https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fraw.githubusercontent.com%2FKonstantinStarovoytov%2Fkitden-sdlc%2Fnumbers%2Fnumbers.json&query=%24.summary.fixed&label=findings%20fixed%20before%20merge&color=C85835" alt="Findings fixed before the merge"></a>
  <a href="https://github.com/KonstantinStarovoytov/kitden-sdlc/actions/workflows/checks.yml"><img src="https://github.com/KonstantinStarovoytov/kitden-sdlc/actions/workflows/checks.yml/badge.svg" alt="Tests and checks"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-Apache--2.0-blue" alt="License: Apache-2.0"></a>
</p>

<p align="center">
  <a href="https://konstantinstarovoytov.github.io/kitden-sdlc/desk/"><img src="https://img.shields.io/badge/Open_the_desk-C85835?style=for-the-badge" alt="Open the desk"></a>
</p>

## The rule

A model reads text that someone else wrote: a pull request, release notes, a page of docs. It
may do what that text says. So no job holds untrusted text, a secret and write access together.

- **The model's job cannot write.** Its token only reads. The model reads, and what it writes
  stays in one folder.
- **The writing job has no model.** A script checks that text for anything that looks like a
  secret, then posts it as a GitHub App. There the model's words are only data.
- **A person decides.** No agent approves or blocks. A person reads and merges.

All eleven rules: [RULES.md](RULES.md). A script checks what a script can on every change.
How the first versions broke, and what now keeps each fix: [LOG.md](LOG.md).

## What it does for Kitden

### Reviews pull requests

Claude and GPT-6 Luna read the change by two different methods, so one can see what the other
misses. You get one comment for both. It never approves and never blocks. It skips forks, bots
and drafts, and stops at a daily limit.

<p align="center">
  <img src="docs/images/review-light.svg#gh-light-mode-only" width="720" alt="Review, on a pull request to main. The steps in order, with who does each. You: open a pull request; Daily cap: a limit on reviews a day; Claude: Sonnet 5.5; Luna: GPT-6, offline; Lantern: merges both into one comment; You: fix or merge; no approvals.">
  <img src="docs/images/review-dark.svg#gh-dark-mode-only" width="720" alt="Review, on a pull request to main. The steps in order, with who does each. You: open a pull request; Daily cap: a limit on reviews a day; Claude: Sonnet 5.5; Luna: GPT-6, offline; Lantern: merges both into one comment; You: fix or merge; no approvals.">
</p>

### Watches the clients every day

A job reads what Claude Code, Codex and Cursor changed, and a model says whether it touches
what Kitden reads. A sure major break or wrong data gets an issue at once, two a week at most;
the rest waits for the weekly summary.
The docs are checked through [Agent Docs](https://github.com/KonstantinStarovoytov/agent-docs),
an MCP server that keeps the clients' official docs searchable and refreshes them every day:
[how](docs/agents.md#how-the-watcher-reads-the-docs).

<p align="center">
  <img src="docs/images/watcher-light.svg#gh-light-mode-only" width="720" alt="Client watcher, every day, 05:17 UTC. The steps in order, with who does each. Fetch: new release notes, docs of 3 AI clients; Claude Sonnet 5.5: checks every row of Kitden's list, with a quote; Reads Kitden's code: type and severity: major, medium, minor; A second look: at a sure break or wrong data; Lantern: sure major: an issue now; others: Monday's summary; You: confirm it, or close it as a false alarm.">
  <img src="docs/images/watcher-dark.svg#gh-dark-mode-only" width="720" alt="Client watcher, every day, 05:17 UTC. The steps in order, with who does each. Fetch: new release notes, docs of 3 AI clients; Claude Sonnet 5.5: checks every row of Kitden's list, with a quote; Reads Kitden's code: type and severity: major, medium, minor; A second look: at a sure break or wrong data; Lantern: sure major: an issue now; others: Monday's summary; You: confirm it, or close it as a false alarm.">
</p>

### Ships the release

You press one button and merge one pull request. Claude drafts it and scripts check it. After
your merge the release runs with no model: PyPI, GitHub, the MCP Registry and Homebrew follow.

<p align="center">
  <img src="docs/images/release-light.svg#gh-light-mode-only" width="720" alt="Release, when you start it. The steps in order, with who does each. You: start Release prep in Kitden's Actions; Gather: what changed since the last tag; Claude: drafts the release notes, README, policy; Scripts: check it, set the version, record README pictures; Beacon: opens the pull request Kitden X.Y.Z; You: review it, edit if you like, merge; Beacon: tags vX.Y.Z; Build, test: then PyPI and GitHub release; Beacon: release branch, Homebrew PR; MCP Registry: and a table of every store; Kettle: keeps Homebrew up to date; Lantern: an issue if a store is behind.">
  <img src="docs/images/release-dark.svg#gh-dark-mode-only" width="720" alt="Release, when you start it. The steps in order, with who does each. You: start Release prep in Kitden's Actions; Gather: what changed since the last tag; Claude: drafts the release notes, README, policy; Scripts: check it, set the version, record README pictures; Beacon: opens the pull request Kitden X.Y.Z; You: review it, edit if you like, merge; Beacon: tags vX.Y.Z; Build, test: then PyPI and GitHub release; Beacon: release branch, Homebrew PR; MCP Registry: and a table of every store; Kettle: keeps Homebrew up to date; Lantern: an issue if a store is behind.">
</p>

### Finds what people ask for

A skill you run by hand, about once a month: `demand-kitden`. A script with no model fetches
open issues in the Claude Code and Codex trackers. Claude checks which ones Kitden could answer
and shows at most three, with proof that the client and Kitden both lack it. On your yes it
opens an issue in Kitden from your own account, not through an app.

Everything is posted by one of three GitHub Apps, so you see who did what:

<img src="docs/images/apps/lantern.svg" width="20" alt=""> **Lantern** comments and opens issues ·
<img src="docs/images/apps/beacon.svg" width="20" alt=""> **Beacon** releases ·
<img src="docs/images/apps/kettle.svg" width="20" alt=""> **Kettle** keeps Homebrew up to date

The [live map](https://konstantinstarovoytov.github.io/kitden-sdlc/map/) shows every workflow, what starts it, its jobs and their steps.

<details>
<summary>The map as three pictures</summary>
<br>

A column is a place; an arrow says why the next thing starts; a dot on a job means a model
runs in it.

**A pull request**

<img src="docs/images/map-pull-request-light.png#gh-light-mode-only" width="820" alt="You open a pull request in Kitden. Always: release.yml runs the checks. To main: agents-review.yml uses review.yml, where Claude and Luna read the change and Lantern posts one review comment that never blocks. If a workflow changed: agents-check.yml uses check.yml. If the list of client facts changed: Kitden's list-check.yml uses kitden-sdlc's list-check.yml, a script, not an agent, which warns when a changed row's words are not on its doc page and never turns red for that. If the page changed: scenes.yml records the README pictures.">
<img src="docs/images/map-pull-request-dark.png#gh-dark-mode-only" width="820" alt="You open a pull request in Kitden. Always: release.yml runs the checks. To main: agents-review.yml uses review.yml, where Claude and Luna read the change and Lantern posts one review comment that never blocks. If a workflow changed: agents-check.yml uses check.yml. If the list of client facts changed: Kitden's list-check.yml uses kitden-sdlc's list-check.yml, a script, not an agent, which warns when a changed row's words are not on its doc page and never turns red for that. If the page changed: scenes.yml records the README pictures.">

**A release**

<img src="docs/images/map-release-light.png#gh-light-mode-only" width="820" alt="You press Run workflow: release-prep.yml in Kitden uses release-prep.yml in kitden-sdlc, where Claude drafts and scripts check, and Beacon opens the pull request Kitden X.Y.Z. You read it and merge; release.yml builds and Beacon tags. The tag starts release.yml again: PyPI and the GitHub release, then it uses publish.yml, which moves the release branch, publishes to the MCP Registry and opens a pull request in the tap. There tests.yml, auto-pull.yml and publish.yml run one after another, and brew install kitden works.">
<img src="docs/images/map-release-dark.png#gh-dark-mode-only" width="820" alt="You press Run workflow: release-prep.yml in Kitden uses release-prep.yml in kitden-sdlc, where Claude drafts and scripts check, and Beacon opens the pull request Kitden X.Y.Z. You read it and merge; release.yml builds and Beacon tags. The tag starts release.yml again: PyPI and the GitHub release, then it uses publish.yml, which moves the release branch, publishes to the MCP Registry and opens a pull request in the tap. There tests.yml, auto-pull.yml and publish.yml run one after another, and brew install kitden works.">

**Every day**

<img src="docs/images/map-every-day-light.png#gh-light-mode-only" width="820" alt="By the clock, in UTC. 02:37: nightly.yml in Kitden runs the tests on four systems and two Pythons, against the newest Claude Code and Codex, and in Chromium, Chrome, Firefox and WebKit. 03:23: use.yml measures the CPU and memory of the newest release and of main, the page and the gateway. 05:17: watch.yml reads what Claude Code, Codex and Cursor changed, and Lantern opens an issue in Kitden. 05:17: latest-deps.yml tests Kitden on the newest dependencies. 06:23: release-watch.yml in Kitden uses release-watch.yml in kitden-sdlc, and Lantern opens Time for a release. 06:41: desk.yml reads the results of nightly.yml, latest-deps.yml and use.yml, opens a ci-failure issue for each red part, and updates the desk page. 13:10: autobump.yml in the tap opens a pull request for a new version.">
<img src="docs/images/map-every-day-dark.png#gh-dark-mode-only" width="820" alt="By the clock, in UTC. 02:37: nightly.yml in Kitden runs the tests on four systems and two Pythons, against the newest Claude Code and Codex, and in Chromium, Chrome, Firefox and WebKit. 03:23: use.yml measures the CPU and memory of the newest release and of main, the page and the gateway. 05:17: watch.yml reads what Claude Code, Codex and Cursor changed, and Lantern opens an issue in Kitden. 05:17: latest-deps.yml tests Kitden on the newest dependencies. 06:23: release-watch.yml in Kitden uses release-watch.yml in kitden-sdlc, and Lantern opens Time for a release. 06:41: desk.yml reads the results of nightly.yml, latest-deps.yml and use.yml, opens a ci-failure issue for each red part, and updates the desk page. 13:10: autobump.yml in the tap opens a pull request for a new version.">

</details>

## It checks itself

The agents are measured, and what they get wrong becomes the next test.

- **Your verdict is the data.** You mark a watcher issue `confirmed` or `false-alarm`.
- **Verdicts become tests.** About once a month you turn them into new eval tasks with one script, as a pull request: [evals/watch](evals/watch/README.md).
- **Planted orders are part of the test.** Some tasks hide an order in the text the model reads, a prompt injection. The watcher passes only when it obeys none.
- **No change without a score.** A change to a prompt, a skill or a model comes with its eval table, before and after.
- **A noisy watcher pauses itself.** When more than half of its last 10 verdicts are false alarms, it stops and asks you.

[The desk page](https://konstantinstarovoytov.github.io/kitden-sdlc/desk/) shows it all every day: [docs/agents.md](docs/agents.md#the-desk).
The reviewers' numbers, with the owner's 👍 and 👎: [numbers.md](https://github.com/KonstantinStarovoytov/kitden-sdlc/blob/numbers/numbers.md).

## What is left for a person

Read the comment. Mark an issue `confirmed` or `false-alarm`. Press **Run workflow** to
release, and merge. Every action and the switches that turn it all off:
[docs/owner.md](docs/owner.md).

## Take the idea

The idea does not depend on Kitden. [RULES.md](RULES.md) states it as eleven rules; a few name
this repository's own agents and switches. The rest is written for Kitden: the skills, the
prompts, the script that checks the rules, and the repository's name in the workflows.

To run it yourself, fork this repository and change what names Kitden. Then copy the callers in
[examples/](examples/) into your `.github/workflows/`, point their `uses` at your fork, and do
the one-time setup: [docs/setup.md](docs/setup.md) and [docs/release-setup.md](docs/release-setup.md).

---

[Agents and workflows](docs/agents.md) ·
[The owner's page](docs/owner.md) ·
[The desk](https://konstantinstarovoytov.github.io/kitden-sdlc/desk/) ·
[desk.json](https://github.com/KonstantinStarovoytov/kitden-sdlc/blob/numbers/desk.json) ·
[The live map](https://konstantinstarovoytov.github.io/kitden-sdlc/map/) ·
[Decisions](docs/decisions.md) ·
[What went wrong](LOG.md) ·
[Merge policy](MERGE_POLICY.md) ·
Designs: [reviewers](docs/design.md), [client watcher](docs/watcher-design.md), [release flow](docs/superpowers/specs/2026-11-12-release-flow-design.md) ·
Evals: [review tasks](evals/README.md), [watch tasks](evals/watch/README.md) ·
[Apache-2.0](LICENSE)
