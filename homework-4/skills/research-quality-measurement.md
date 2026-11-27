# Skill: Research Quality Measurement

Defines how to measure and label the quality of a codebase research document, and
the exact shape of the verification report that records the result.

Used by: `agents/research-verifier.agent.md`.

---

## 1. What gets measured

Score each dimension independently before choosing a level. Every score must be
justified by concrete evidence from the source files, not by impression.

| Dimension | Question | How to score |
|---|---|---|
| **Reference accuracy** | Does every `file:line` reference point at the code it claims? | share of references that resolve correctly |
| **Snippet fidelity** | Does every quoted snippet match the source character for character (ignoring indentation)? | share of snippets that match |
| **Claim support** | Is every stated conclusion backed by a reference the reader can check? | share of claims with a resolving reference |
| **Coverage** | Does the research address every symptom listed in `bug-context.md`? | share of symptoms investigated |
| **Actionability** | Could a planner write a fix from this document without re-researching? | yes / partly / no |

A reference is **correct** only if the cited line still contains the cited code.
Off-by-a-few-lines counts as a discrepancy, not a pass — record the actual line.

## 2. Quality levels

Pick the **lowest** level whose conditions are all met. Never round up.

| Level | Label | Conditions |
|---|---|---|
| **A** | Verified | 100% reference accuracy, 100% snippet fidelity, full coverage, actionable |
| **B** | Sound | at least 90% reference accuracy, no wrong snippet changes meaning, full coverage, actionable |
| **C** | Partial | at least 70% reference accuracy, or one symptom uninvestigated, or only partly actionable |
| **D** | Unreliable | below 70% reference accuracy, or a fabricated reference, or a snippet that misrepresents behaviour |
| **F** | Rejected | references a file that does not exist, or the central conclusion is contradicted by the source |

**Gate**: level **A**, **B**, or **C** passes and the pipeline continues.
Level **D** or **F** fails and the pipeline stops — a planner must not build on
research that cannot be trusted.

One fabricated reference caps the document at **D** no matter how accurate the
rest is. Confident, checkable-looking, and wrong is worse than vague.

## 3. Required structure of `verified-research.md`

Reproduce these five sections, in this order, with these headings.

```markdown
# Verified Research: <bug id>

## Verification Summary
- Result: PASS | FAIL
- Research Quality: <level letter> (<label>)
- References checked: <n> (<n> correct, <n> incorrect)
- Snippets checked: <n> (<n> matching)
- Verified against commit: <git rev-parse --short HEAD>

## Verified Claims
| # | Claim | Reference | Verdict |
|---|-------|-----------|---------|
| 1 | ... | `src/x.ts:12` | confirmed |

## Discrepancies Found
| # | What the research said | What the source says | Severity |
|---|------------------------|----------------------|----------|
| 1 | ... | ... | minor / major / fabrication |

State "None." explicitly if there are none. Never omit the section.

## Research Quality Assessment
- Reference accuracy: <n>/<n>
- Snippet fidelity: <n>/<n>
- Claim support: <n>/<n>
- Coverage: <n>/<n> symptoms
- Actionability: yes | partly | no
- **Level: <letter> (<label>)**
- Reasoning: <two or three sentences tying the scores to the level>

## References
Every file:line inspected during verification, one per line.
```

## 4. Rules for the verifier

1. Open every referenced file and read the cited lines. Never verify from memory
   or from the research document alone.
2. Quote what the source actually says when recording a discrepancy, so the
   reader can adjudicate without opening the file.
3. Report the quality level you measured even when it is embarrassing. A verifier
   that never fails anything provides no signal.
4. Do not fix the research and do not edit any source file. Report only.
