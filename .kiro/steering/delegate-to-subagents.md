# Delegate To Subagents — Protect The Base Context

This rule is MANDATORY for every agent in this workspace. It ranks alongside the formatting, React Doctor, no-stubs, Linear-tracking, and background-process gates. The governing principle: **the base agent's context is a scarce resource, so anything large, exploratory, or long-running is delegated to a subagent.** Burning the main context on file dumps, search sweeps, and command output causes context rot — the early instructions and details degrade, and the quality of the actual implementation drops. If sizeable work was done inline that should have been delegated, the work was done wrong.

## Rule 1: Delegate When The Work Crosses The Threshold

Delegate to a subagent when ANY of these is true:

- The change spans more than a couple of files, or you cannot yet name every file it touches.
- The area is unfamiliar and needs exploration before you can act.
- The task fans out across many similar items (many files to read, many tests to check, many call sites to update, many candidates to verify).
- The task is long-running or open-ended: repo-wide audits, cleanup passes, migrations, dependency sweeps, multi-step investigations.
- Completing it inline would mean reading large files or long command output that you do not need to retain afterward.

Pick the most specific subagent: `context-gatherer` for understanding a codebase area, `general-task-execution` for executing a well-defined change, `custom-agent-creator` for defining a new agent, `requirement-detailer` for refining a single requirement.

## Rule 2: Explore Through `context-gatherer`, Once, Up Front

Before touching an unfamiliar area, send `context-gatherer` to identify the relevant files and sections. Use it ONCE at the start of a task, then work from what it returns. Do not re-read the files it already analyzed, and do not fire it repeatedly for the same task.

Skip it only when you already know exactly which files need to change and why. For a single known file or symbol, use the search and read tools directly — that is not exploration.

## Rule 3: The Small-Work Fast Path

Do NOT delegate work that is smaller than the delegation overhead. Handle inline: single-file edits, renames you can already locate, one-line fixes, reading a specific file the user named, answering a question, and any change whose full scope you can state before starting.

Delegating a trivial change is its own failure — it is slower and it strips you of the understanding you need to verify the result.

## Rule 4: Write A Self-Contained Brief

A subagent does not share your conversation history. An underspecified prompt produces confidently wrong work at full cost. Every delegation MUST include:

- The goal, stated concretely, and what "done" looks like.
- The scope: which files, directories, or components are in play, and which are off limits.
- The constraints and gates that apply — no stubs, no comments, formatter, React Doctor, protected `components/ui/*` boundaries, background processes for long commands.
- The acceptance criteria the subagent must satisfy before reporting back.
- The return shape you expect: a file list, a summary of findings, a diff, or a verification result.

Pass the relevant file references directly rather than making the subagent re-discover them.

## Rule 5: Parallelize Independent Fan-Out

When a task splits into independent units, delegate them in parallel rather than grinding through them serially in your own context. Serially self-iterating over many similar items is exactly the pattern this rule exists to eliminate.

Sequence delegations only when one genuinely depends on another's result.

## Rule 6: You Still Own The Result

Delegation moves the work, never the accountability. The base agent keeps:

- **Verification.** Run the formatter, the build, the tests, and React Doctor yourself, per those gates. A subagent's claim that something passes is not evidence — the gate is met when you have seen the clean output.
- **The Linear issue.** Creating it, driving its states, commenting, and closing it stay with you, per `linear-issue-tracking.md`. Never mark an issue `Done` off an unverified subagent report.
- **The final report.** You summarize the outcome to the user. Do not relay a subagent's narration.

Trust a subagent's findings enough not to redundantly re-read what it analyzed, but never enough to skip a gate.

## Rule 7: When Subagents Are Unavailable

Subagents run in Autopilot mode only. In Supervised mode, or if delegation fails, do not respond by pulling the entire task into one context anyway. Break it into narrow passes, finish and verify each pass before starting the next, and read only what the current pass needs. If the task is genuinely too large to do well that way, say so and let the user switch modes.

## Verification

Before considering any sizeable task complete, confirm:

1. Exploration of unfamiliar areas went through `context-gatherer`, not inline sweeps.
2. Multi-file, fan-out, and long-running work was delegated, and independent units ran in parallel.
3. Trivial work was NOT delegated.
4. Every delegation brief was self-contained, with scope, gates, and acceptance criteria.
5. You personally verified the gates and own the Linear issue and the final report.

If any check fails, the work is not done. Fix it before reporting completion.
