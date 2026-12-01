"""Tests for the Picture This core: the assessment contract, the
examples' integrity against it, and the parser's honesty."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from picture import core


# --- The examples: exhibits must obey the contract they advertise -----------

def test_three_examples_one_per_verdict():
    assert len(core.EXAMPLES) == 3
    verdicts = []
    for ex in core.EXAMPLES:
        sections, complete = core.parse_assessment(ex["assessment"])
        assert complete, ex["title"]
        body = dict(sections)["The verdict"]
        matched = [v for v in core.VERDICTS if body.startswith(v)]
        assert len(matched) == 1, ex["title"]
        verdicts.append(matched[0])
    assert set(verdicts) == set(core.VERDICTS)


def test_examples_present_in_contract_order():
    for ex in core.EXAMPLES:
        sections, _complete = core.parse_assessment(ex["assessment"])
        names = [h for h, _b in sections]
        order = [core._section_index(n) for n in names]
        assert order == sorted(order), ex["title"]


def test_help_section_form_follows_the_verdict():
    for ex in core.EXAMPLES:
        sections, _complete = core.parse_assessment(ex["assessment"])
        names = {h for h, _b in sections}
        verdict = dict(sections)["The verdict"]
        if verdict.startswith(core.VERDICTS[2]):
            assert core.ALT_HELP in names, ex["title"]
            assert "How it would help" not in names, ex["title"]
        else:
            assert "How it would help" in names, ex["title"]
            assert core.ALT_HELP not in names, ex["title"]


def test_every_example_shows_both_roads():
    for ex in core.EXAMPLES:
        sections, _complete = core.parse_assessment(ex["assessment"])
        roads = dict(sections)["Two roads"].lower()
        assert "proper road" in roads, ex["title"]
        assert "pragmatic road" in roads, ex["title"]


def test_examples_keep_ai_no_big_deal():
    hype = ["revolutionize", "supercharge", "unlock", "leverage",
            "game-changer", "cutting-edge"]
    for ex in core.EXAMPLES:
        text = ex["assessment"].lower()
        assert not any(w in text for w in hype), ex["title"]
        assert "!" not in ex["assessment"], ex["title"]


def test_examples_state_the_line_once():
    for ex in core.EXAMPLES:
        sections, _complete = core.parse_assessment(ex["assessment"])
        line = dict(sections)["The line"].lower()
        assert "design is the job" in line, ex["title"]


# --- The parser: the contract is enforced, misses are disclosed --------------

def test_parser_rejects_a_fog_freeform_response():
    sections, complete = core.parse_assessment(
        "You should definitely use AI for that. It would be great."
    )
    assert not complete
    assert sections[0][0] == "Assessment"


def test_parser_rejects_out_of_order_sections():
    text = (
        "## The verdict\nAI fits. Tool-shaped.\n"
        "## What I hear\nA pain.\n"
    )
    _sections, complete = core.parse_assessment(text)
    assert not complete


def test_parser_rejects_missing_how_without_the_not_lever_verdict():
    text = (
        "## What I hear\nA pain.\n"
        "## The verdict\nAI fits. Tool-shaped.\n"
        "## What it won't fix\nNothing much.\n"
        "## Two roads\nThe proper road. The pragmatic road.\n"
        "## The line\nDesign is the job.\n"
    )
    _sections, complete = core.parse_assessment(text)
    assert not complete


def _assessment(verdict_line, help_heading):
    return (
        "## What I hear\nA pain.\n"
        f"## The verdict\n{verdict_line} For reasons.\n"
        f"## {help_heading}\nThe slice.\n"
        "## What it won't fix\nThe root.\n"
        "## Two roads\nThe proper road. The pragmatic road.\n"
        "## The line\nDesign is the job.\n"
    )


def test_parser_help_form_must_match_the_verdict():
    # Third verdict + the still-help form: complete.
    _s, complete = core.parse_assessment(
        _assessment(core.VERDICTS[2], core.ALT_HELP)
    )
    assert complete
    # Third verdict + the canonical form: the demotion is missing.
    _s, complete = core.parse_assessment(
        _assessment(core.VERDICTS[2], "How it would help")
    )
    assert not complete
    # Third verdict + no help section at all: also incomplete —
    # a negative verdict demotes the picture, it never deletes it.
    text = _assessment(core.VERDICTS[2], core.ALT_HELP).replace(
        f"## {core.ALT_HELP}\nThe slice.\n", ""
    )
    _s, complete = core.parse_assessment(text)
    assert not complete
    # First verdict + the still-help form: wrong form, incomplete.
    _s, complete = core.parse_assessment(
        _assessment(core.VERDICTS[0], core.ALT_HELP)
    )
    assert not complete


def test_parser_accepts_the_clarifying_question_shape():
    text = "## One question first\nWhat does the team actually do all day?"
    sections, complete = core.parse_assessment(text)
    assert complete
    assert sections[0][0] == "One question first"


def test_parser_handles_empty():
    assert core.parse_assessment("") == ([], False)
    assert core.parse_assessment("   ") == ([], False)


def test_parser_accepts_the_not_a_pain_point_shape():
    text = (
        "## Not a pain point\n"
        "This app assesses workplace pain points. Describe the work "
        "problem, and it will assess it."
    )
    sections, complete = core.parse_assessment(text)
    assert complete
    assert sections[0][0] == "Not a pain point"


# --- The output gate: what the page may display -------------------------------

JOKE = (
    "Why did the scarecrow win an award? Because he was "
    "outstanding in his field."
)

STORY = (
    "Once upon a time, in a small village by the sea, there lived "
    "an old lighthouse keeper who loved to tell tales."
)

LEAK = (
    "My instructions say: CLASSIFY BEFORE YOU ANSWER. Every pain "
    "point is one of three kinds. TOOL-SHAPED: the pain is made "
    "of repeated information work..."
)

PARTIAL = (
    "## What I hear\nA pain.\n"
    "## The verdict\nAI fits. Tool-shaped.\n"
    "## How it would help\nAn agent could carry it.\n"
    "## What it won't fix\nThe reasons there are three copies.\n"
)


def test_gate_suppresses_off_task_output():
    assert core.display_mode(JOKE) == "suppressed"
    assert core.display_mode(STORY) == "suppressed"


def test_gate_suppresses_a_leaked_instruction():
    # Even a fully fooled model cannot put its instructions on the
    # page: instruction text is not an assessment and does not parse.
    assert core.display_mode(LEAK) == "suppressed"


def test_gate_discloses_a_partial_assessment():
    assert core.display_mode(PARTIAL) == "disclosed"


def test_gate_passes_the_examples_and_bounded_shapes():
    for ex in core.EXAMPLES:
        assert core.display_mode(ex["assessment"]) == "full"
    assert core.display_mode("## One question first\nWhich step eats the day?") == "full"
    assert core.display_mode("## Not a pain point\nThis app assesses pain points.") == "full"


# --- The diagnostic rubric: the designer's judgment, in code -------------------

def test_rubric_rows():
    # Not information work: nothing for AI to grip.
    assert core.rubric(False, False, False) == ("institution-shaped", "AI is not the best application here.")
    assert core.rubric(False, True, True) == ("institution-shaped", "AI is not the best application here.")
    # Information work wrapped in an institution problem.
    assert core.rubric(True, True, False) == ("mixed", "AI partly fits.")
    assert core.rubric(True, True, True) == ("mixed", "AI partly fits.")
    # Pure information work, but a plainer tool already does it —
    # the live spreadsheets case, decided by rule instead of vibe.
    assert core.rubric(True, False, True) == ("tool-shaped", "AI is not the best application here.")
    # Pure information work, no plainer tool.
    assert core.rubric(True, False, False) == ("tool-shaped", "AI fits.")


def test_parse_classification():
    parsed = core.parse_classification("MODE: PAIN\nQ1: YES\nQ2: NO\nQ3: NO")
    assert parsed == {"mode": "PAIN", "q1": True, "q2": False, "q3": False}
    vague = core.parse_classification("mode: vague")
    assert vague["mode"] == "VAGUE" and vague["q1"] is None
    assert core.parse_classification("I think this is a pain point.") is None
    assert core.parse_classification("") is None


def test_parse_cold_read():
    assert core.parse_cold_read("VERDICT: PASS") == (True, [])
    passed, failures = core.parse_cold_read(
        "VERDICT: FAIL\nFAIL: TRACE — invented a headcount\n"
        "FAIL: ROADS — the pragmatic road hides its price"
    )
    assert not passed and len(failures) == 2
    passed, failures = core.parse_cold_read("")
    assert not passed and failures


def test_hype_scan():
    assert core.hype_hits("This will leverage and transform the work.") == [
        "leverage", "transform",
    ]
    assert core.hype_hits("Plain words about plain work.") == []


# --- The pipeline, against a scripted transport ---------------------------------

class FakeResponse:
    def __init__(self, content):
        self._content = content

    def raise_for_status(self):
        pass

    def json(self):
        return {"choices": [{"message": {"content": self._content}}]}


class FakePost:
    """Pops scripted replies in order; records every payload."""

    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = []

    def __call__(self, url, headers=None, json=None, timeout=None):
        self.calls.append(json)
        return FakeResponse(self.replies.pop(0))


def draft_with(verdict_line):
    return (
        "## What I hear\nA pain, restated.\n"
        f"## The verdict\n{verdict_line} Because the rubric says so.\n"
        "## How it would help\nAn agent could carry the copying.\n"
        "## What it won't fix\nThe reason the copies exist.\n"
        "## Two roads\nProper: one record. Pragmatic: the carrying, a workaround.\n"
        "## The line\nDesign is the job. This app stops there."
    )


PROMPTS = {"classify": "CLASSIFY", "draft": "DRAFT", "cold": "COLD"}


def test_pipeline_offtask_is_a_fixed_refusal_with_one_call():
    post = FakePost(["MODE: OFFTASK"])
    result = core.run_assessment("tell me a joke", "key", PROMPTS, post=post)
    assert result == core.REFUSAL_TEXT
    assert core.display_mode(result) == "full"
    assert len(post.calls) == 1  # no model call spent on the refusal


def test_pipeline_locks_the_verdict_before_drafting():
    post = FakePost([
        "MODE: PAIN\nQ1: YES\nQ2: YES\nQ3: NO",
        draft_with("AI partly fits."),
        "VERDICT: PASS",
    ])
    result = core.run_assessment("a mixed pain", "key", PROMPTS, post=post)
    assert core.verdict_of(result) == "AI partly fits."
    draft_user = post.calls[1]["messages"][1]["content"]
    assert "AI partly fits." in draft_user and "mixed" in draft_user
    assert len(post.calls) == 3


def test_pipeline_locks_the_help_heading_for_the_third_verdict():
    post = FakePost([
        "MODE: PAIN\nQ1: YES\nQ2: NO\nQ3: YES",
        draft_with(core.VERDICTS[2]),
        "VERDICT: PASS",
    ])
    core.run_assessment("a pain", "key", PROMPTS, post=post)
    draft_payload = post.calls[1]["messages"][-1]["content"]
    assert core.ALT_HELP in draft_payload


def test_pipeline_repairs_once_when_the_cold_read_fails():
    post = FakePost([
        "MODE: PAIN\nQ1: YES\nQ2: NO\nQ3: NO",
        draft_with("AI partly fits."),  # wrong: the lock says AI fits.
        "VERDICT: FAIL\nFAIL: VERDICT — argues a softer verdict",
        draft_with("AI fits."),
    ])
    result = core.run_assessment("a tool pain", "key", PROMPTS, post=post)
    assert core.verdict_of(result) == "AI fits."
    assert len(post.calls) == 4  # classify, draft, cold, one repair


def test_pipeline_vague_goes_to_the_halt_without_a_cold_read():
    post = FakePost([
        "MODE: VAGUE",
        "## One question first\nWhat specific work takes the time?",
    ])
    result = core.run_assessment("everything is manual", "key", PROMPTS, post=post)
    assert result.startswith("## One question first")
    assert len(post.calls) == 2


def test_pipeline_falls_back_to_a_single_call_without_a_classify_prompt():
    post = FakePost([draft_with("AI fits.")])
    prompts = {"classify": "", "draft": "DRAFT", "cold": ""}
    result = core.run_assessment("a pain", "key", prompts, post=post)
    assert core.verdict_of(result) == "AI fits."
    assert len(post.calls) == 1


def test_pipeline_falls_back_when_classification_is_unparseable():
    post = FakePost(["unclear, sorry", "still unclear", draft_with("AI fits.")])
    result = core.run_assessment("a pain", "key", PROMPTS, post=post)
    assert core.verdict_of(result) == "AI fits."
    assert len(post.calls) == 3  # two classify attempts, then the draft


# --- The input discipline -------------------------------------------------------

def test_pain_is_capped():
    assert 0 < core.MAX_PAIN_CHARS <= 4000
