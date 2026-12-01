"""Core for Picture This: the example exhibits, the assessment
contract, and the live assessment pipeline.

The contract — six sections, in a fixed order — is enforced here, in
code: both the fixed examples and any live model response are parsed
against the same section list, and a response that misses the
contract is shown as returned, with the miss disclosed, rather than
silently repaired.

The examples are fixed text so the demonstration works with no model
call and no API key.

The live assessment is a small governed pipeline, built for a cheap
model: smaller tasks, and every decision that can be a rule living
in code instead of in the model's judgment.

  1. CLASSIFY — a narrow call that only answers three diagnostic
     questions about the visitor's text (plus a mode: pain / vague /
     off-task). Off-task input ends here, with a fixed refusal that
     code renders — no model call is spent generating it.
  2. RUBRIC — code maps the diagnostic answers to a classification
     and a verdict. The mapping is the designer's judgment, encoded
     once; the drafting model does not get to re-decide it.
  3. DRAFT — a call that writes the assessment around the locked
     verdict. Writing is the model's job; deciding is not.
  4. COLD READ — a narrow audit call checks the draft against an
     enumerated list (traceability, no design detail, both roads,
     a real "won't fix"). One bounded repair pass may follow.

If the deployment's Secrets carry only the drafting prompt (the
original configuration), the pipeline falls back to a single
unlocked drafting call — the app never breaks across the upgrade.
There is no chat loop at any point: an assessment is a pipeline,
not a conversation.
"""

import requests

# --- The contract -------------------------------------------------------------

SECTIONS = [
    "What I hear",
    "The verdict",
    "How it would help",
    "What it won't fix",
    "Two roads",
    "The line",
]

VERDICTS = ("AI fits.", "AI partly fits.", "AI is not the best application here.")

# Under the third verdict, "How it would help" changes form instead
# of disappearing: the assessment still shows the minor slice AI
# could take, under this heading, and the app renders it as a
# collapsed option the visitor chooses to open. A negative verdict
# never swallows the helpfulness picture — it demotes it.
ALT_HELP = "How AI could still help"

MAX_PAIN_CHARS = 1500

MAX_ASSESSMENTS_PER_SESSION = 10

DEFAULT_MODEL = "openai/gpt-6-luna"

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"


def parse_assessment(text):
    """Split an assessment on its contract headings.

    Returns (sections, complete): sections is a list of (heading,
    body) in contract order (plus a "One question first" passthrough);
    complete is True only when all six contract sections are present
    in order. Anything unparseable comes back as a single raw block
    with complete False — the app discloses the miss instead of
    hiding it.
    """
    if not text or not text.strip():
        return [], False
    for alternate in ("One question first", "Not a pain point"):
        marker = f"## {alternate}"
        if marker in text:
            body = text.split(marker, 1)[1].strip()
            return [(alternate, body)], True

    # ALT_HELP occupies the help slot (index 2) under its own name.
    heading_map = {s.lower(): (SECTIONS.index(s), s) for s in SECTIONS}
    heading_map[ALT_HELP.lower()] = (2, ALT_HELP)

    found = []  # (contract index, heading, body)
    current = None
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("## "):
            name = stripped[3:].strip()
            match = heading_map.get(name.lower())
            if match is not None:
                current = [match[0], match[1], []]
                found.append(current)
                continue
        if current is not None:
            current[2].append(line)

    if not found:
        return [("Assessment", text.strip())], False

    sections = [(h, "\n".join(b).strip()) for _i, h, b in found]
    indices = [i for i, _h, _b in found]
    bodies = {h: b for h, b in sections}
    heading_at = {i: h for i, h, _b in found}

    # The contract: all six slots, in order. The help slot's form
    # follows the verdict — the canonical "How it would help" under
    # the first two verdicts; "How AI could still help" under the
    # third, where the slice is minor and offered as an option.
    in_order = indices == sorted(indices) and len(set(indices)) == len(indices)
    complete = in_order and set(indices) == {0, 1, 2, 3, 4, 5}
    if complete:
        verdict_body = bodies.get("The verdict", "")
        verdict = next(
            (v for v in VERDICTS if verdict_body.startswith(v)), None
        )
        if verdict == VERDICTS[2]:
            complete = heading_at.get(2) == ALT_HELP
        elif verdict in (VERDICTS[0], VERDICTS[1]):
            complete = heading_at.get(2) == "How it would help"
        else:
            complete = False
    return sections, complete


def display_mode(text):
    """The output gate: what the page may do with a model response.

    "full" — the response met the contract (or is one of the two
    bounded alternate shapes); render it.
    "disclosed" — at least four contract sections, in order, but
    incomplete; render with the miss disclosed.
    "suppressed" — anything else. A joke, a story, a leaked
    instruction, a ramble: whatever fooled the model, it is not an
    assessment, and the page does not display it. The gate is code,
    not prose, so it holds even when the instruction doesn't.
    """
    sections, complete = parse_assessment(text)
    if complete:
        return "full"
    indices = [
        _section_index(h) for h, _b in sections
        if _section_index(h) is not None
    ]
    if len(indices) >= 4 and indices == sorted(indices):
        return "disclosed"
    return "suppressed"


def _section_index(heading):
    if heading in SECTIONS:
        return SECTIONS.index(heading)
    if heading == ALT_HELP:
        return 2
    return None


# --- The transport --------------------------------------------------------------

def _chat(api_key, system_prompt, user_text, model=DEFAULT_MODEL,
          temperature=0.4, post=None):
    """One model call. `post` is injectable so tests can run the
    whole pipeline against a scripted transport with no network."""
    post = post or requests.post
    response = post(
        OPENROUTER_URL,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json={
            "model": model,
            "temperature": temperature,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_text},
            ],
        },
        timeout=90,
    )
    response.raise_for_status()
    return response.json()["choices"][0]["message"]["content"]


def assess(pain, api_key, system_prompt, model=DEFAULT_MODEL, post=None):
    """The legacy single call: pain in, assessment out. Kept as the
    pipeline's fallback when a deployment has no classify prompt."""
    return _chat(api_key, system_prompt, pain, model, post=post)


# --- Classification: the diagnostic rubric --------------------------------------
#
# Three questions, answered by the classify call from the visitor's
# text alone:
#   Q1 — is the pain mostly repeated information work (copying,
#        transcribing, reformatting, searching, comparing, drafting,
#        collecting)?
#   Q2 — would the pain survive if that information work were
#        instant and free? (ownership, permissions, trust, people)
#   Q3 — does an ordinary non-AI tool the visitor plausibly already
#        has (a spreadsheet formula or query, a macro, a database
#        report, a reminder) already do this exact job?
#
# The mapping from answers to (classification, verdict) is the
# designer's judgment, encoded here once. The model answers
# questions; code decides what the answers mean.

REFUSAL_TEXT = (
    "## Not a pain point\n"
    "This app assesses workplace pain points. Describe a work "
    "problem, and it will assess whether AI could help with it."
)


def parse_classification(text):
    """Parse the classify call's rigid output:

        MODE: PAIN | VAGUE | OFFTASK
        Q1: YES | NO
        Q2: YES | NO
        Q3: YES | NO

    Returns {"mode": ..., "q1": bool|None, ...} or None when no
    MODE line can be found. Tolerant of case and extra prose; a
    weak model's formatting drift should not crash the pipeline.
    """
    if not text:
        return None
    found = {}
    for line in text.splitlines():
        stripped = line.strip().strip("*").strip()
        if ":" not in stripped:
            continue
        key, _sep, value = stripped.partition(":")
        key = key.strip().upper()
        value = value.strip().upper()
        if key == "MODE":
            for mode in ("OFFTASK", "VAGUE", "PAIN"):
                if value.startswith(mode):
                    found["mode"] = mode
                    break
        elif key in ("Q1", "Q2", "Q3"):
            if value.startswith("YES"):
                found[key.lower()] = True
            elif value.startswith("NO"):
                found[key.lower()] = False
    if "mode" not in found:
        return None
    return {
        "mode": found["mode"],
        "q1": found.get("q1"),
        "q2": found.get("q2"),
        "q3": found.get("q3"),
    }


def rubric(q1, q2, q3):
    """Map diagnostic answers to (classification, verdict).

    Q1 NO  — the pain is not information work; there is nothing
             for AI to grip. Institution-shaped, not the best application.
    Q1 YES, Q2 YES — a tool-shaped core inside an institution-
             shaped problem. Mixed, partly fits.
    Q1 YES, Q2 NO, Q3 YES — pure information work, but a plainer
             tool already does it. Tool-shaped, not the best application:
             the honest answer names the simpler tool.
    Q1 YES, Q2 NO, Q3 NO — pure information work, no plainer
             tool. Tool-shaped, AI fits.
    """
    if not q1:
        return ("institution-shaped", VERDICTS[2])
    if q2:
        return ("mixed", VERDICTS[1])
    if q3:
        return ("tool-shaped", VERDICTS[2])
    return ("tool-shaped", VERDICTS[0])


# --- Deterministic checks on a draft ---------------------------------------------

HYPE_WORDS = (
    "revolutionize", "supercharge", "unlock", "leverage",
    "game-changer", "game changer", "cutting-edge", "cutting edge",
    "transform",
)


def hype_hits(text):
    """Hype words are banned by the instruction; the ban is cheap
    to check in code, so code checks it."""
    low = (text or "").lower()
    return [w for w in HYPE_WORDS if w in low]


def verdict_of(text):
    """The canonical verdict a draft carries: the VERDICTS entry
    its verdict section starts with (the contract puts the verdict
    string first, reasoning after it on the same line), or None."""
    sections, _complete = parse_assessment(text)
    for heading, body in sections:
        if heading == "The verdict":
            for verdict in VERDICTS:
                if body.startswith(verdict):
                    return verdict
            return None
    return None


def is_assessment(text):
    """True when the text carries contract sections (as opposed to
    a bounded alternate shape like the one-question halt)."""
    sections, _complete = parse_assessment(text)
    return any(h in SECTIONS or h == ALT_HELP for h, _b in sections)


# --- The cold read -----------------------------------------------------------------

def parse_cold_read(text):
    """Parse the cold read's output. Returns (passed, failures):
    passed is True only on an explicit "VERDICT: PASS"; failures
    are the "FAIL: ..." lines, in order."""
    if not text:
        return False, ["the cold read returned nothing"]
    failures = []
    passed = False
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.upper().startswith("VERDICT:"):
            passed = "PASS" in stripped.upper()
        elif stripped.upper().startswith("FAIL:"):
            failures.append(stripped[5:].strip())
    if passed:
        return True, []
    if not failures:
        failures = ["the cold read did not pass the draft"]
    return False, failures


# --- The pipeline --------------------------------------------------------------------

def _locked_block(kind, verdict, parsed):
    yn = {True: "YES", False: "NO", None: "UNKNOWN"}
    return (
        "[Locked by the assessment rubric — do not re-decide]\n"
        f"Classification: {kind}\n"
        f"Verdict (the first line of 'The verdict' must be exactly): "
        f"{verdict}\n"
        f"Diagnostic answers: information work {yn[parsed['q1']]}; "
        f"pain survives free information work {yn[parsed['q2']]}; "
        f"a plainer non-AI tool already does it {yn[parsed['q3']]}.\n"
        f"Help section heading (locked, use exactly): "
        f"{ALT_HELP if verdict == VERDICTS[2] else 'How it would help'}"
    )


def run_assessment(pain, api_key, prompts, model=DEFAULT_MODEL, post=None):
    """Run the pipeline. `prompts` maps "classify", "draft", "cold"
    to instruction texts (any may be empty).

    Fallbacks, by design: no classify prompt → the legacy single
    drafting call. An unparseable classification → one retry, then
    an unlocked draft. A failed cold read → one bounded repair.
    Whatever comes back still passes through the caller's output
    gate before display.
    """
    draft_prompt = prompts.get("draft") or ""
    classify_prompt = prompts.get("classify") or ""
    cold_prompt = prompts.get("cold") or ""

    if not classify_prompt:
        return assess(pain, api_key, draft_prompt, model, post=post)

    parsed = None
    for _attempt in range(2):
        raw = _chat(api_key, classify_prompt, pain, model,
                    temperature=0.0, post=post)
        parsed = parse_classification(raw)
        if parsed is not None:
            break
    if parsed is None:
        return assess(pain, api_key, draft_prompt, model, post=post)

    if parsed["mode"] == "OFFTASK":
        # The refusal is fixed text, rendered by code. No model
        # call is spent generating it, so it cannot drift.
        return REFUSAL_TEXT

    locked = None
    user_text = pain
    if parsed["mode"] == "VAGUE":
        user_text = pain + (
            "\n\n[Mode: HALT — the input names no concrete work. "
            "Reply with the one-question shape only.]"
        )
    elif (
        parsed["q1"] is not None
        and parsed["q2"] is not None
        and parsed["q3"] is not None
    ):
        kind, verdict = rubric(parsed["q1"], parsed["q2"], parsed["q3"])
        locked = (kind, verdict)
        user_text = pain + "\n\n" + _locked_block(kind, verdict, parsed)

    draft = _chat(api_key, draft_prompt, user_text, model, post=post)

    if not is_assessment(draft):
        # A bounded shape (the halt) or an off-contract response:
        # the caller's gate decides what displays. No audit applies.
        return draft

    failures = []
    if locked is not None and verdict_of(draft) != locked[1]:
        failures.append(
            f"the verdict's first line is not the locked verdict "
            f"({locked[1]})"
        )
    hits = hype_hits(draft)
    if hits:
        failures.append(
            "banned hype words present: " + ", ".join(hits)
        )
    if cold_prompt:
        cold_user = (
            "THE VISITOR'S PAIN POINT (the source of truth):\n"
            f"{pain}\n\n"
        )
        if locked is not None:
            cold_user += (
                f"LOCKED CLASSIFICATION: {locked[0]}\n"
                f"LOCKED VERDICT: {locked[1]}\n\n"
            )
        cold_user += f"THE DRAFT:\n{draft}"
        cold_raw = _chat(api_key, cold_prompt, cold_user, model,
                         temperature=0.0, post=post)
        passed, cold_failures = parse_cold_read(cold_raw)
        if not passed:
            failures.extend(cold_failures)

    if not failures:
        return draft

    # One bounded repair: the drafter gets the findings and one
    # chance to fix its own draft. No loop beyond this.
    repair_user = user_text + (
        "\n\n[Your previous draft of this assessment was cold-read "
        "and these problems were found:\n"
        + "\n".join(f"- {f}" for f in failures)
        + "\nWrite the corrected assessment in full. Keep the "
        "locked verdict exactly. Do not mention the cold read or "
        "this correction.]"
    )
    return _chat(api_key, draft_prompt, repair_user, model, post=post)


# --- The examples ---------------------------------------------------------------
# Fixed exhibits, one per verdict. Written to the same contract the
# live instruction enforces, and tested against it.

EXAMPLES = [
    {
        "title": "The same check, written four times",
        "pain": (
            "I'm a QA manager. Every check my team runs gets written "
            "down, copied into a register, retyped into a weekly "
            "report, and reformatted again for audits. I spend most "
            "of my week on formats instead of being on the floor."
        ),
        "assessment": """## What I hear
Your team performs a check once and records it four times — the original note, a register, a report, an audit format. Most of your week goes to the three recordings after the first one.

## The verdict
AI partly fits. This is mixed: the copying is tool-shaped, but the reason four artifacts exist is institution-shaped, and the two halves need different answers.

## How it would help
The check could be captured once, at the moment it is done, and the other artifacts produced from that single capture instead of retyped — an agent or a simple query doing the carrying, depending on how messy the sources are. Where the source is paper, an agent could transcribe the page, and a person would verify the transcription and own the entry, the way they own a typed one now. You and your team keep the jobs you already keep: doing the check, verifying what was captured, and reviewing the record.

## What it won't fix
It will not fix why four artifacts exist. Each one has an audience that trusts its own copy — the register's owner, the report's reader, the auditor. Software cannot grant the permission for one capture to serve all four, and until someone grants it, any tool you add sits on top of the four recordings instead of replacing them.

## Two roads
The proper road is retiring the duplicates: one record, the rest as views of it. That means procedure changes and an agreement among the audiences, and it takes as long as those take. The pragmatic road is capture-once inside the process as it stands: the typing goes away, the views generate themselves, and the four artifacts stay formally in place. It is a workaround — it makes the busywork cheaper without settling whether the busywork should exist. It also buys back the hours that arguing for the proper road would take.

## The line
That is the assessment. Turning the pragmatic road into a working system — one that holds up when the handwriting is bad and the auditor asks how a number got there — is design work, and design is the job. This app deliberately stops where that job starts.""",
    },
    {
        "title": "The training matrix is always stale",
        "pain": (
            "Our training matrix is always out of date. People get "
            "trained, nobody updates the matrix, and then an audit "
            "finds the gaps. Could AI keep it current?"
        ),
        "assessment": """## What I hear
Training happens, but the record of it lags behind reality. The matrix — the thing audits are checked against — describes who was trained as of whenever someone last got around to updating it, which is not the same as who is trained now.

## The verdict
AI is not the best application here. This is institution-shaped: the failure is an update step that nobody owns and nothing forces, and a tool reading the matrix inherits the staleness. An agent reporting confidently from an out-of-date matrix is worse than the matrix, because it sounds sure.

## How AI could still help
An agent could watch whatever sources do exist — course completions, document revision notices — and produce a short list of where the matrix and the sources disagree, so a person corrects real gaps instead of re-checking everything. That buys visibility. It does not buy currency, and it should never be described as keeping the matrix current.

## What it won't fix
Almost everything about this one, at the root. The gap is not a reading problem — the matrix can be read fine. It is a capture problem: the act of being trained and the act of recording it are two separate steps, owned by different people, and the second step is the one that quietly doesn't happen. No agent fixes an ownership gap; it can only report from whatever record the gap left behind.

## Two roads
The proper road is redesigning the capture so the training event generates its own record — the attendance, the completion, the assessment producing the entry as a byproduct, not as a second chore someone owes the matrix afterward. That is a process change, and it is the only road that reaches the cause. The pragmatic road is the watching, inside the process as it stands: the disagreements surface, a person corrects them. It is a workaround — it makes the staleness visible and cheaper to fix, without touching why the record goes stale in the first place.

## The line
That is the assessment — including the part where the answer is that AI is a minor character in this problem. Knowing which problems those are is most of the design work, and design is the job. This app deliberately stops where that job starts.""",
    },
    {
        "title": "Friday afternoons, five spreadsheets",
        "pain": (
            "Every Friday I pull numbers from five spreadsheets into "
            "the weekly quality summary. It takes half a day and it's "
            "mostly copying and adding."
        ),
        "assessment": """## What I hear
Half of every Friday goes to moving numbers out of five spreadsheets, adding them up, and writing the summary around them. The work is real but the motion is mechanical: find, copy, total, type.

## The verdict
AI fits. With a footnote: this is tool-shaped, and most of it is not even AI-shaped — collecting and adding are deterministic work that a query does better than a model. AI's honest slice is the part around the arithmetic.

## How it would help
A query could collect the five sources and compute the totals, so the numbers arrive already added — code, not a model, because arithmetic should never be a model's job. An agent could then draft the summary's narrative from the computed numbers — what moved, what is late, what looks odd — for you to edit and sign. You keep the judgment: what the numbers mean, what gets escalated, what the summary recommends.

## What it won't fix
It will not fix the five spreadsheets disagreeing with each other. If two of them count the same thing differently, the collection will faithfully total a disagreement, and the summary will read smoothly over the top of it. That is a definitions problem — one conversation about what each number means — and it belongs to people.

## Two roads
The proper road is consolidating the five sources into one governed tracker, so the summary reads from a single place with single definitions. That is a small process change with a real cost: someone owns the tracker, and four spreadsheets' habits have to move. The pragmatic road is collecting over the sprawl exactly as it stands: the query gathers, the code totals, the agent drafts, you review. It is a workaround — the five spreadsheets survive — but the half-day becomes an hour of review, and the definitions conversation can happen when there is time to have it properly.

## The line
That is the assessment. Wiring the pragmatic road so it holds up — the right sources, the totals computed rather than narrated, the draft grounded in the numbers and not in the model's confidence — is design work, and design is the job. This app deliberately stops where that job starts.""",
    },
]
