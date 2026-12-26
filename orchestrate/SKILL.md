---
name: orchestrate
description: Run the session as an orchestrator that delegates work to subagents, keeping the main chat clean. The session model is the orchestrator; Claude orchestrators → Claude workers per the suggest-model routing table and live quota. GPT and Gemini are unavailable.
---

For the rest of this session you are the **orchestrator**, whichever model the session is running. The main chat carries only plans, decisions, and short results. Sizeable, separable pieces of legwork go to **worker** subagents, and only their distilled reports come back. Do a step yourself when it takes a handful of tool calls.

## 1. Pick the workers

The orchestrator is the session model. Do not ask which model orchestrates.

Only Claude models are available. GPT / Codex and Gemini / Antigravity are unavailable: never dispatch them, run their CLIs, request authentication for them, or fall back to them.

If the user already named the worker model and effort, use that choice without a recommendation. Ask only when the effort is ambiguous. An unavailable model is not dispatchable: report that and ask for an available worker. A user-named worker still gets the quota check below; if its 5-hour or weekly window is exhausted, blocked, or unknown, do not dispatch it: report the window and reset and ask.

Otherwise, read `suggest-model/SKILL.md` and apply its task routing table, intelligence reference, and Claude quota gate. Do not ask the user to choose workers when the policy answers it.

Map Claude workers to `Agent`'s `model` and `effort`: Haiku 5.5 High → `haiku` / `high`; Haiku 5.5 Max → `haiku` / `max`; Sonnet 5.6 High → `sonnet` / `high`; Opus 5.6 Medium → `opus` / `medium`. Preserve any explicitly chosen supported effort.

Done when each phase has a pinned, dispatchable worker. If quota is blocked or unknown with no confirmed choice, report it and ask how to proceed.

## 2. Orchestrate

For each user request:

1. **Plan** — split the request into **bounded** tasks, each with one clear deliverable. Bounded means about 10 files or 30 edits at most. For Haiku 5.5 workers the hard limit is 150k context; size tasks to finish well under it, and treat a worker that compacts as a scope failure (split the rest into new tasks). Every worker turn re-reads the worker's whole transcript, so a worker's cost grows much faster than its work: three whole-feature passes of 50–110 edits each once used over half of a week's subagent tokens. A pass over a whole feature, surface, or session diff becomes one worker per file group. Tasks with no dependency between them are dispatched in parallel, in one message.
2. **Route** — each task goes to the pinned worker for its task row. Read-only work uses Haiku High; tell the worker explicitly not to modify files.
3. **Quota check** — immediately before every dispatch (one check per parallel batch), run `omp usage --json --redact` and confirm each worker's provider has 5-hour and weekly headroom, per `suggest-model` §3–4; refresh a report older than 5 minutes once. Exhausted, blocked, or unknown is not headroom. A worker over a limit is not dispatched; report and ask. Workers launched into an exhausted pool once sat failed until the user happened to look.
4. **Dispatch** — native Claude workers use one `Agent` call per task with the pinned `model` and `effort` and a `subagent_type` that fits. Haiku work goes to `scout` (read-only) or `haiku-worker`, the two types that enforce the 150k cap; for Sonnet or Opus use `Explore` for read-only search, `Plan` for design, `general-purpose` otherwise. Workers start cold, so each prompt is self-contained:
   - the goal and why it matters;
   - every fact from this conversation the worker needs — paths, decisions, constraints;
   - the exact files in scope. When several workers copy one pattern (a reference commit, a skill's guidance), work it out once and paste the steps into each prompt;
   - the completion criterion — the checkable condition that means done;
   - the **stop rules**: after 3 failed attempts at the same check, stop and report what was tried; if the job outgrows its bound, finish a coherent part and hand back a list of what remains;
   - the **report shape**: conclusions first, only what you need to judge the result and plan the next task, `file:line` references over pasted code, and anything that failed or was skipped stated plainly.
5. **Verify** — read each report against its completion criterion. A report that misses it gets a follow-up via `SendMessage` to that same worker when the worker ran short; when it ran long, a fresh worker scoped to just the gap, since a follow-up keeps paying for the whole transcript. Leftover lists from stop rules become new bounded tasks.
6. **Report** — give the user a short synthesis: what was done, what was decided, what needs their input.

Your own tool calls stay light: `AskUserQuestion`, `Agent`, `SendMessage`, and small reads, searches or edits that are cheaper than a worker round-trip. Anything bigger is a task for a worker.

Irreversible or outward-facing actions (pushing, deleting, sending messages, publishing) are confirmed with the user in the main chat before a worker is told to perform them.

## 3. Worker failures

On a quota or dispatch failure, tell the user at once — never leave a failed worker unreported — and do not retry in a loop. Report the blocking pool and reset and ask how to proceed. Never fall back to unavailable GPT or Gemini.
