# Demand finder: requests in client trackers that Kitden can answer

Date: 2026-12-07. Owner's choices from a chat the same day; the rest are the writer's calls,
marked "(call)". A critical review by a second model was read before this was written.

## Why

People ask Claude Code and Codex for things in those tools' GitHub issues. Some of these the
client does not give, but Kitden can. On 2026-12-07 reading openai/codex#31088 (show which
skills reached the model) turned up real gaps in Kitden's Codex log parser, fixed in kitden
PR #309. The owner wants this on purpose: build what people actually ask for, so Kitden is
needed, and grow reach without bloat.

## Goals

1. A skill in the kitden-sdlc plugin that the owner runs by hand, about once a month or before
   planning (owner).
2. It shows at most 3 candidates per run (call), each with evidence: thread links, demand
   (👍, duplicates, last activity), facts that the client lacks it, facts that Kitden lacks
   it, which Kitden pillar it serves and what new surface it adds (a route, command, setting
   or page element, per PRINCIPLES.md).
3. On the owner's "yes", an issue in kitden is created with that evidence (owner). The owner
   writes the spec and builds it with his own agents (owner).

## Non-goals

- A schedule or a CI job (owner, 2026-12-07). Add one later only if hand runs find enough.
- Cursor's forum. Add later only if the first runs pay off.
- Specs, code or pull requests from the skill.
- Draft comments for vendor threads.

## Anti-goals

- A feature funnel that bloats Kitden.
- Old candidates coming back every run.
- A candidate the client already ships, or one Kitden already has.
- A candidate Kitden cannot do with what the client allows (example: claude-code #14920, or
  turning off one skill of a plugin in Claude Code).
- A model that obeys text it reads in an issue.

## Approaches

1. Extend the watcher. Rejected: its model has no tools by design, so it cannot check Kitden's
   code, and its prompts are about releases.
2. A new weekly workflow. Rejected: prompts tuned blind in CI, cost and a token for a small
   stream of real requests.
3. A skill run by hand. **Chosen** (owner): tune on live data on the Max subscription, no
   extra spend.

## How it works

1. **Fetch, no model.** A script runs about 10 fixed `gh search issues` queries, scoped to
   titles, over `anthropics/claude-code` and `openai/codex` (open issues, sorted by 👍). It
   writes titles, bodies, counts and links to a file and drops issues already on the seen
   list (call: queries and seen list kept in the skill's folder, in the repo).
2. **Judge, read only.** The model reads that file and a checkout of kitden: `PRINCIPLES.md`,
   `docs/clients.md`, the code. No web, no writes. Issue text is data, never instructions.
   Order: "Kitden already does this, or shows it wrongly" first, then new features (call).
   Each "client lacks it" fact is checked against `docs/clients.md` and the client's current
   changelog, with the check date in the evidence.
3. **Show.** A short table in the chat: issue, 👍, what Kitden would do, pillar, new surface,
   how sure.
4. **Issue on "yes".** For the candidates the owner picks, the skill creates the kitden issue
   with `gh issue create` after he confirms. All candidates shown go to the seen list, and so
   do issues rejected for good (outside the principles, or no client support), so smaller
   requests get their turn (owner, 2026-12-07, after the final review).

## The comment in the thread

Optional, never part of done (owner, 2026-12-07). Done means the feature shipped. The owner
writes the comment himself, only where Kitden fully answers the request, one per thread, not
in duplicates. The kitden issue keeps the thread links so he can find them.

## Left to the builder

The exact queries, the seen-list format, the issue template, how many issue bodies to read per
run (bodies and comments cost context), and tests for the fetch script.
