# Background Processes — Never Block Waiting On A Command

This rule is MANDATORY for every agent in this workspace. It ranks alongside the formatting, React Doctor, no-stubs, pixi-lockfile, and HostControl-contract gates. The governing principle: **commands run in a background process so the agent is never stuck waiting on output.** A blocking foreground call that stalls the turn is a failure, even if the command itself eventually succeeds.

## Rule 1: Background Is The Default

Start commands as background processes and read their output as it becomes available. The loop is always:

1. Start the command as a background process, with the correct working directory passed as the process cwd.
2. Poll the process output until the command has clearly finished or produced what you need.
3. Read and act on the output — this is how the other gates get verified.
4. Stop the process when it is no longer needed, so nothing is left running.

Reuse an existing background process for the same command and directory instead of starting a duplicate. List running processes when unsure what is already active.

## Rule 2: FORBIDDEN — Blocking Foreground Execution

Never run these in the blocking foreground executor:

- Dev servers and app runners: `pnpm dev`, `npm run dev`, `next dev`, `yarn start`, `python manage.py runserver`, `uv run <server>`.
- Watchers: `webpack --watch`, `tsc --watch`, `vitest`, `jest --watch`, `pytest-watch`, any `--watch` mode.
- Installs and solves: `pnpm install`, `uv sync`, `pixi lock`, `pixi install`, container builds.
- Test suites and build steps of any meaningful length: `pnpm build`, `uv run python -m unittest discover`, `pytest`, `cargo build`.
- Linters and health gates that fetch or compile: `npx react-doctor@latest ...`, `pnpm dlx <anything>`.
- Anything interactive: `vim`, `nano`, `git rebase -i`, REPLs, wizards, prompts.
- Anything whose runtime you cannot confidently predict. If you are unsure how long it takes, it goes in the background.

## Rule 3: The Narrow Fast Path

A blocking call is acceptable ONLY for a command that is all of: read-only, non-interactive, and reliably sub-second. Examples: `git status`, `git rev-parse --abbrev-ref HEAD`, `git log -n 5`, `pnpm why <pkg>`, printing a version.

Everything else is background. When in doubt, background is correct.

Prefer the dedicated file, search, and edit tools over shell commands entirely — this rule only governs work that genuinely requires a shell.

## Rule 4: Non-Interactive Flags Are Still Required

Backgrounding does not excuse a command that waits on stdin. A background process blocked on a prompt never finishes and its output never completes. Always pass the non-interactive flags the tool needs, for example:

```bash
npx react-doctor@latest --verbose --silent --yes --no-ci --scope changed
```

Use single-run modes rather than watch modes (`vitest --run`), and never use interactive git flags.

## Rule 5: Verification Still Happens

Backgrounding changes HOW you run a command, never WHETHER you verify it. The formatting, React Doctor, pixi-lock, and HostControl gates all still apply in full — you read the background process output, confirm the exit result and the reported issues, fix what it surfaced, and re-run. Never declare a gate clean off a process you started but did not read to completion.

## Verification

Before considering any task involving shell commands complete, confirm:

1. Every long-running, installing, building, testing, watching, or interactive command was run as a background process.
2. No blocking foreground call was used outside the sub-second read-only fast path.
3. Each background process's output was actually read, and the required gates were verified from it.
4. No background process was left running that should have been stopped.

If any check fails, the work is not done. Fix it before reporting completion.

# WHEN USING THE SLEEP/START-SLEEP OR ANOTHER EQUIVALENT (FOR THE PURPOSES OF POLLING A BACKGROUND TASK) THE MOST AMOUNT OF SECONDS YOU ARE ALLOWED TO DO IS *30*, YOU MAY DO MULTIPLE SLEEPS ONE AFTER ANOTHER BUT YOU MUST CHECK THE BACKGROUND PROCESS DURING SAID CHECKS.