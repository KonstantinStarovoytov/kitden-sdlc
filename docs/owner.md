# What you do

Everything the agents leave to you, one row each. Each is a click on GitHub or a label. The
daily page is [the desk page](https://konstantinstarovoytov.github.io/kitden-sdlc/desk/): which
tests failed last night, what waits for you, where each release is published, main's checks, the
nightly tests by system, the test cases by tab, the start-up time by release, bugs, upstream
changes and the agents. It reads `desk.json` each time it opens, and keeps updating when
`AGENTS_ENABLED` is off. From a Kitden release's pull request until the release is out, or when
the last one failed, a strip at the top shows its steps, read from GitHub every minute while a
step runs, else every five minutes. A red nightly test part also opens a `ci-failure` issue in
Kitden, which notifies you.

In the test cases by tab, a dot opens its case under the tab's row: the title, why, and the
steps with what each should show. A hollow dot (no test yet) shows the document's one line for
it. Kitden's pull requests are checked so the desk can keep reading the cases: see
[below](#what-the-desk-reads-in-kitden).

| You want to | You do |
|---|---|
| See the desk now | in kitden-sdlc: Actions → desk → Run workflow, on `main` |
| The desk's date is old | the desk's job failed: look at the desk's runs in kitden-sdlc's Actions |
| Release | in Kitden: Actions → Release prep → Run workflow; then accept "Kitden X.Y.Z" (next row) |
| The desk's release strip shows ✕, or a step waits long for a machine | open the run from the strip; press Re-run failed jobs, or cancel and re-run when GitHub has no machine for it |
| Accept an agent's pull request | review it; if it is a draft, fix what "Fix before merge" names in its body and press Ready for review; merge it with a merge commit |
| Turn one down | close it |
| Say a bot issue is real | put `confirmed` on it; it stays open until fixed |
| Say a bot issue is wrong | close it with `false-alarm` |
| A nightly test job is red | look at What failed on the desk first: it names each failed test and where it failed. "A bug in the page" needs a fix. "Comes and goes" is a test to steady or set aside. "Step failed" with "The tests did not run there." is a job to run again. Then open its `ci-failure` issue; re-run the job if it failed by chance, or fix it; the issue closes itself. Do not close it by hand: while the part is red, the next day opens a new one |
| The desk says the workflow map is out of date | in kitden-sdlc: run `uv run python scripts/map_text.py --write`; what `uv run python scripts/map_text.py --check` still prints after that is a workflow file the map lacks or one it has that is gone: add it to `WF` in `docs/map/index.html`, or take it off, by hand; then open a pull request with the change |
| Say a review was useful or wrong | 👍 or 👎 on the "Agent review" comment |
| A reviewer gave no answer (the review comment says so) | push again, or re-run the "Agent review" run |
| Record a miss | in the bug form, write `#N` of the pull request that caused the bug under "Caused by" |
| Ask for a test (not live yet) | put `agent-test` on the issue |
| Ask for a fix (not live yet) | put `agent-fix` on a `bug` issue |
| Skip review on one pull request | put `no-agent-review` on it |
| Start an agent again after a pause | close its "… is paused" issue |
| Stop one agent | set its switch variable to `false` |
| Stop everything | set `AGENTS_ENABLED` to `false` in both repositories: every agent stops; the desk's count still runs |
| Answer a person | write yourself; no bot answers people |
| Act on "… changed after its facts were checked" in the summary | read the page; find the facts that name its address and change each one that no longer holds, and its date in either case: a row of `docs/clients.md` in Kitden, or a rule of `docs/platform-rules.md` here. The item comes each week until the dates are later than the change |
| Find a page that looks changed every week | two weeks after the stale facts start, read `fact_pages` in `state.json` on the `watch` branch: a page whose `changed` moves each week while its text did not really change (a date or a counter on it) gives a stale item each week. Point the fact at a steadier page, such as the raw file or a page without the moving part |
| Act on "… cannot be watched" in the summary | the page reads differently each time, so the watcher stopped reading it: check its facts by hand, or point them at a page that reads the same each time |
| Find doc pages for the list | in kitden-sdlc, with `COHERE_API_KEY` set: `uv run --only-group watch-io python scripts/watch_sources.py --kitden <Kitden checkout> > table.md`; see [below](#find-doc-pages-for-the-list) |

## The five lights

The desk shows Works, Clients, Bugs, Agents and Queue. Green is fine, amber is worth a look
this week, red is worth a look today, and grey means the desk could not read something and
found nothing bad. The rules for each are in [agents.md](agents.md#the-desk).

The page shows no table of lights. They set its headline (a red Works light reads "A check on
main failed."; an amber or red one of the others, "Something needs a look."), and the Bugs,
Upstream changes and AI agents cards show their light's state and, when it is not green, its
reason.

- **Works:** on `main`'s newest commit, the checks its push started passed, and so did every
  check `main` requires; last night's tests other than the client tests passed.
- **Clients:** no major client change you confirmed has been open long, and last night's client
  tests passed. "Last night" is the newest nightly run: GitHub starts scheduled runs hours
  late, so the desk may show the night before; each reason gives the run's date.
- **Bugs:** open bugs did not grow three Mondays in a row, and no confirmed major bot issue is
  over 14 days old.
- **Agents:** none is paused, the watcher is within its two urgent issues a week, no agent job
  is a required check, none fails most of its runs.
- **Queue:** nothing has waited for you for long.

## What the desk reads in Kitden

"Desk can read" runs on every Kitden pull request. When the pull request changes
`docs/test-cases.md` or `.github/workflows/nightly.yml`, it reads the file as the desk does;
when it changes neither, it is green in seconds. Kitden's main requires it once you add it to
main's ruleset, under the name `desk-check / test-cases.md and nightly.yml`: then a red one
stops the merge.

A red one means the desk could not read the file. Each line names the file, and for the cases
the line in it:

- `docs/test-cases.md`: fix the document in the pull request, for example a tab's numbers line
  or a case's missing part.
- `nightly.yml`, a name the desk does not know, or one it expects and the workflow lacks: the
  line names the list in kitden-sdlc's `scripts/` that holds it. Change that list in
  kitden-sdlc first. Once that is merged, push to Kitden's pull request again, or close and
  reopen it, and the check passes.
- `nightly.yml`, anything else (a job with a `name:`, a matrix the desk cannot read, a matrix
  whose keys changed order or got an `include` or `exclude`, no jobs, not YAML): fix the
  workflow in the pull request.

A red check with no line about the files is not about them: when one of the two files
changed, the job also fetches uv and pyyaml, and that can fail; run it again. The check runs
kitden-sdlc's script at its `main`: a broken script there stops every Kitden pull request until
it is fixed.

After the change that added the check is merged in kitden-sdlc, run the desk once by hand
(Actions → desk → Run workflow, on `main`), so `cases.json` exists. Until then the dots do not
open.

## The switches

A switch is a repository variable, set to `true` or `false` on the repository's Variables page.
`WATCH_FEED` is the one switch with three values.

| Variable | Where | Stops |
|---|---|---|
| `AGENTS_ENABLED` | both repositories | every agent of that repository; in kitden-sdlc also the desk's `ci-failure` issues in Kitden |
| `REVIEW_LIVE` | Kitden | the two reviewers |
| `WATCH_LIVE` | kitden-sdlc | the client watcher's daily run |
| `WATCH_FEED` | kitden-sdlc | the watcher's reading of Agent Docs' feed of new doc pages. `off` (or unset, or any other value): the feed is not read at all. `shadow`: the watcher reads the new pages and makes their pieces, but gives none to the model; it only counts them. `live`: the model judges them like any other piece. Set `shadow` only once `reports/docs-changes/feed.json` exists in agent-docs: before that the feed is a failed read each run, and on the third day the summary gets "Cannot read agent-docs-feed for 3 days" |

After a shadow week (seven daily runs), look at what live would have sent:

- Each run's `watch-input` artifact (kept seven days, on the run's page in Actions) holds
  `feed-shadow.json`: one row a piece, with the page, its day in the feed, the words that kept
  its sections (each once) and its length in characters. No page text is in it: open the page to read it.
- Each run's line in `log.jsonl` on the `watch` branch has `feed`: `pieces`, `waiting` and
  `failed` (feed pages whose read failed) are that run's, `dropped`, `held` and `gone` are
  totals since the feed was first read. A `failed` that stays high run after run means feed
  pages the watcher cannot read: they go to the back of the queue, so the others still get
  read, and each leaves after 14 days.
- If the pieces look about what Kitden shows, set `WATCH_FEED` to `live`. The pieces of the
  shadow week are not sent again.

The Variables pages:

- Kitden: <https://github.com/KonstantinStarovoytov/kitden/settings/variables/actions>
- kitden-sdlc: <https://github.com/KonstantinStarovoytov/kitden-sdlc/settings/variables/actions>

## Find doc pages for the list

For each row of Kitden's `docs/clients.md` whose `Source` is `help`, `install` or `guess`, the
script asks Agent Docs for a page that states it, and writes a table. Agent Docs' `/search`
must take `product` first. A trial key works, slowly: 62 rows take 8 to 10 minutes with the
default pause of 7 seconds (`--pause 2` with a paid key). `--client codex`, `--all` or
`--rows CC-04,CX-12` change which rows. Change `Source` in `docs/clients.md` in a Kitden pull
request.

```sh
uv run --only-group watch-io python scripts/watch_sources.py --kitden <Kitden checkout> > table.md
```

- Exit 2: `COHERE_API_KEY` is not set or cannot be used, the list cannot be read, or an option is wrong.
- Exit 3: Agent Docs' `/search` does not take `product`, or its API description could not be read.
- Exit 4: Agent Docs did not wake up; try again later.
- Exit 5: the first 3 searches failed: check the key, the per-minute limit or the server; the table so far is written.

## Agent Docs in a session

Agent Docs, your own index of the clients' docs, reaches your sessions through Kitden. To set
it up again:

- Run `kitden open` and add Agent Docs as a server on Kitden's local page.
- Its key or token stays in the local settings on your machine.
- Nothing about it is committed to any repository.
