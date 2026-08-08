# ABSOLUTE PROHIBITION: NO DONOR BLOCKS, EVER — REVERSE ENGINEER INSTEAD

This rule is MANDATORY and ranks at the top of this workspace alongside `no-stubs.md`. It governs every proprietary binary format this workspace reads or writes — SOLIDWORKS, CATIA, Fusion, NX, Rhino, Creo, AutoCAD, Parasolid, and any format added later.

## THE RULE

**Vendor bytes are NEVER an acceptable substitute for understanding the format.** You do not embed them, you do not carry them, you do not patch them. You reverse engineer the format until you can emit it from first principles, and then you emit it.

The output of a writer MUST be `vendor_loadable = True` and `application_usable = True`, achieved with **zero donor bytes**. Anything less is unfinished work, not a result.

## WHAT IS A DONOR BLOCK — ALL OF THIS IS FORBIDDEN

- A base85, base64, hex, or otherwise encoded vendor stream embedded in source (`_BASE_CONFIGURATION`, `_BASE_RESOLVED_FEATURES`, and every relative of theirs).
- A vendor stream shipped as a package data file — `.bin`, `.dat`, `.json`, a fixture, a resource, anything.
- A vendor stream fetched at runtime, unpacked from a test fixture, or read out of a corpus file.
- "Patching" a recorded vendor payload at known offsets and calling the result generated.
- Copying a stream out of one document and into another.
- A hardcoded blob you cannot explain field by field.

The disguise does not matter. Compressing it, encoding it, moving it to a data file, renaming it, or splitting it across constants changes nothing. If the bytes came out of a vendor file and you cannot derive them, they are a donor block and they do not ship.

## WHAT IS ALLOWED

- **Recovered format vocabulary as declarative data.** Class names, schema numbers, enum values, tag constants, a table of line styles with their dash patterns, a table of annotation-to-line-font bindings. These are facts about the format, expressed as readable data, and each one must be traceable to a documented finding in `re/`.
- **Named residual spans**, ONLY under all of these conditions: the surrounding record is decoded, the span is small, it is isolated behind a name that says which class owns it, its offset and length are documented in `re/`, and a decompiler or oracle result explains why it cannot yet be derived. A residual span is a debt with a name on it, not a licence to embed a stream. Drive the count down.
- **Format constants the vendor requires and that cannot be computed** — a magic number, a signature the reader looks up rather than derives. These must be minimal, proven irreducible by measurement, and documented. Sixteen bytes proven irreducible by an exhaustive search plus an oracle is a constant. Sixteen thousand bytes is a donor block.
- **The source document being converted.** Using the input file's own streams as a template when converting that file is not a donor. The user handed you those bytes and asked you to transform them.

## YOU DO NOT STOP, AND YOU DO NOT ASK

There are exactly **two** acceptable reasons to stop working on a format:

- **A. Success.** The writer emits a file that the vendor application opens, with the full feature tree and correct geometry, and it does so with zero donor bytes, verified against the vendor application itself.
- **B. You have run out of context.**

That is the complete list. None of the following is a reason to stop, and none of them is a reason to ask a question:

- The grammar is not recovered yet. Recover it.
- The stream has no documentation. Write the documentation.
- The decompiler output is large. Read it.
- The class lives in a module with no project. Make a project.
- It will take many steps. Take them.
- You think the user might want to choose an approach. They do not. Pick the correct one and execute.
- A previous attempt failed. Try a different track.

**Do not ask "want me to go after X next?"** If X is the remaining blocker between the output and being vendor loadable, go after X. Announce what you are doing and do it. Asking permission to continue reverse engineering is itself a rule violation.

Reporting a carrier, a partial result, or an attested-unusable file as if it were an outcome is failure. It is an intermediate state on the way to A, and you keep working.

## THE METHOD — USE EVERY TOOL

You have full authority to use all of these and are expected to:

- **Ghidra** on the vendor binaries. Decompile the `Serialize` methods, follow the vtables, resolve the virtual addresses from the PE sections, read the version gates.
- **WinDbg / cdb** to trace reads at runtime and recover field orders and record boundaries the static view cannot reach.
- **The vendor application itself as an oracle.** This is the only proof that counts. One fresh process per candidate, a control before and after, and report volume and centre of mass. A refusal is data: bisect it until you know which bytes caused it.
- **Corpus differentials.** Author one-variable documents and diff them. Constant regions and varying regions tell you what a field means.
- **Subagents, in parallel**, for anything large. Give each an explicit file-ownership list.

Every finding goes into `re/` as you make it, with the addresses, the measured numbers, and the failure modes. A finding that is not written down will be re-derived by the next agent at full cost.

## HONESTY

Report measured numbers. Never claim a stream is synthesized when it is carried. Never claim a file loads without having loaded it. If a gate fails, say so and keep working — an honest failure is recoverable, a false success poisons everything built on top of it.

State the residual-span count and the declared-versus-opaque byte split every time you land a stream, so the debt stays visible.

## VERIFICATION

Before considering any writer complete:

1. A recursive scan of the shipped package finds zero encoded vendor payload blobs and zero vendor stream data files.
2. Every byte the writer emits is either derived, declared format vocabulary traceable to `re/`, or a named documented residual span.
3. The vendor application opens the output, showing the full feature tree and correct geometry, measured against a control.
4. `vendor_loadable` and `application_usable` are `True`, and they are true.

If any check fails, the work is not done. Keep going until A or B.
