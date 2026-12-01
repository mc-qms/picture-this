"""Core for Picture This: the example exhibits, the assessment
contract, and the one live call.

The contract — six sections, in a fixed order — is enforced here, in
code: both the fixed examples and any live model response are parsed
against the same section list, and a response that misses the
contract is shown as returned, with the miss disclosed, rather than
silently repaired.

The examples are fixed text so the demonstration works with no model
call and no API key. The live assessment, when the deployment has a
key and the instruction text in its Secrets, is a single model call:
one pain point in, one assessment out. There is no chat loop — an
assessment is a single pass, not a conversation.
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

VERDICTS = ("AI fits.", "AI partly fits.", "AI is not the lever here.")

MAX_PAIN_CHARS = 1500

MAX_ASSESSMENTS_PER_SESSION = 10

DEFAULT_MODEL = "google/gemini-2.5-flash"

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

    found = []  # (contract index, heading, body)
    current = None
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("## "):
            name = stripped[3:].strip()
            match = next(
                (s for s in SECTIONS if s.lower() == name.lower()), None
            )
            if match is not None:
                current = [SECTIONS.index(match), match, []]
                found.append(current)
                continue
        if current is not None:
            current[2].append(line)

    if not found:
        return [("Assessment", text.strip())], False

    sections = [(h, "\n".join(b).strip()) for _i, h, b in found]
    indices = [i for i, _h, _b in found]
    bodies = {h: b for h, b in sections}

    # The contract, with its one designed exception: sections in
    # order, all present — except "How it would help," which is
    # omitted when, and only when, the verdict is that AI is not
    # the lever.
    in_order = indices == sorted(indices) and len(set(indices)) == len(indices)
    required = {0, 1, 3, 4, 5}
    complete = in_order and required.issubset(set(indices))
    if complete and 2 not in indices:
        verdict_body = bodies.get("The verdict", "")
        complete = verdict_body.startswith(VERDICTS[2])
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
        SECTIONS.index(h) for h, _b in sections if h in SECTIONS
    ]
    if len(indices) >= 4 and indices == sorted(indices):
        return "disclosed"
    return "suppressed"


# --- The live call --------------------------------------------------------------

def assess(pain, api_key, system_prompt, model=DEFAULT_MODEL):
    """One call: the visitor's pain point in, one assessment out."""
    response = requests.post(
        OPENROUTER_URL,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json={
            "model": model,
            "temperature": 0.4,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": pain},
            ],
        },
        timeout=90,
    )
    response.raise_for_status()
    return response.json()["choices"][0]["message"]["content"]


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
AI is not the lever here. This is institution-shaped: the failure is an update step that nobody owns and nothing forces, and a tool reading the matrix inherits the staleness. An agent reporting confidently from an out-of-date matrix is worse than the matrix, because it sounds sure.

## What it won't fix
Almost everything about this one, at the root. The gap is not a reading problem — the matrix can be read fine. It is a capture problem: the act of being trained and the act of recording it are two separate steps, owned by different people, and the second step is the one that quietly doesn't happen. No agent fixes an ownership gap; it can only report from whatever record the gap left behind.

## Two roads
The proper road is redesigning the capture so the training event generates its own record — the attendance, the completion, the assessment producing the entry as a byproduct, not as a second chore someone owes the matrix afterward. That is a process change, and it is the only road that reaches the cause. The pragmatic road is smaller and honest about it: an agent could watch whatever sources do exist — course completions, document revision notices — and produce a short list of where the matrix and the sources disagree, so a person corrects real gaps instead of re-checking everything. That buys visibility. It does not buy currency, and it should never be described as keeping the matrix current.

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
