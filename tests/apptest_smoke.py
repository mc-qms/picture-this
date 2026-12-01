"""AppTest smoke: boot the app, open each worked example, and try a
live assessment with no Secrets configured — the app must answer
honestly that live mode is off, and never raise."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parents[1] / "app.py")


def fresh():
    at = AppTest.from_file(APP, default_timeout=60)
    at.run()
    assert not at.exception, at.exception
    return at


def all_text(at):
    parts = []
    for attr in ("markdown", "caption", "title", "header", "subheader", "info"):
        for el in getattr(at, attr, []):
            parts.append(el.value)
    return "\n".join(parts)


def main():
    at = fresh()
    text = all_text(at)
    assert "Picture This" in text
    assert "can't picture" in text
    assert "proprietary" in text, "the visitor-confidentiality line is missing"

    # Each example opens and renders its full contract
    for i in range(3):
        at = fresh()
        at.button(key=f"ex_{i}").click().run()
        assert not at.exception, at.exception
        text = all_text(at)
        assert "What I hear" in text, f"example {i} missing its opening section"
        assert "Two roads" in text, f"example {i} missing its roads"
        assert "The line" in text, f"example {i} missing its closing section"

    # The three verdicts all appear across the examples
    seen = []
    for i in range(3):
        at = fresh()
        at.button(key=f"ex_{i}").click().run()
        seen.append(all_text(at))
    joined = "\n".join(seen)
    assert "AI fits." in joined
    assert "AI partly fits." in joined
    assert "AI is not the best application here." in joined

    # Example buttons toggle: open, then close with a second click
    at = fresh()
    at.button(key="ex_1").click().run()
    assert "training matrix is always out of date" in all_text(at)
    at.button(key="ex_1").click().run()
    assert "training matrix is always out of date" not in all_text(at)

    # Live attempt with no Secrets: honest notice, no exception
    at = fresh()
    at.text_area(key="pain_input").set_value(
        "I retype the same results into three different trackers."
    )
    at.button(key="assess").click().run()
    assert not at.exception, at.exception
    text = all_text(at)
    assert "isn't switched on" in text, "the live-off notice did not show"

    # Empty submission is answered plainly, not with a crash
    at = fresh()
    at.button(key="assess").click().run()
    assert not at.exception, at.exception
    text = all_text(at)
    assert "Describe the pain point first" in text

    print("SMOKE TEST PASSED")


if __name__ == "__main__":
    main()
