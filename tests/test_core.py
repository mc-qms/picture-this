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
        order = [core.SECTIONS.index(n) for n in names]
        assert order == sorted(order), ex["title"]


def test_how_it_would_help_omitted_only_for_the_not_lever_verdict():
    for ex in core.EXAMPLES:
        sections, _complete = core.parse_assessment(ex["assessment"])
        names = {h for h, _b in sections}
        verdict = dict(sections)["The verdict"]
        if verdict.startswith(core.VERDICTS[2]):
            assert "How it would help" not in names, ex["title"]
        else:
            assert "How it would help" in names, ex["title"]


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


# --- The input discipline -------------------------------------------------------

def test_pain_is_capped():
    assert 0 < core.MAX_PAIN_CHARS <= 4000
