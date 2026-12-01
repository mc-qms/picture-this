import streamlit as st

st.set_page_config(
    page_title="Picture This - How Governed AI Can Actually Help",
    page_icon="🖼️",
    layout="centered",
)

from picture import core

ss = st.session_state
ss.setdefault("example_idx", None)
ss.setdefault("live_text", "")
ss.setdefault("live_error", "")
ss.setdefault("assess_count", 0)


def get_secret(name):
    try:
        return st.secrets.get(name, "")
    except Exception:
        return ""


def render_assessment(text):
    """Render a response through the output gate. Returns the mode:
    a response that is not an assessment at all is not displayed —
    the gate is what keeps a fooled model from putting a joke, a
    story, or its own instructions on this page."""
    mode = core.display_mode(text)
    if mode == "suppressed":
        return mode
    sections, _complete = core.parse_assessment(text)
    for heading, body in sections:
        if heading == core.ALT_HELP:
            # The minor slice under a negative verdict is the
            # visitor's option to open, not part of the headline
            # answer.
            with st.expander("Optional: how AI could still help"):
                st.write(body)
            continue
        with st.container(border=True):
            st.write(f"**{heading}**")
            st.write(body)
    if mode == "disclosed":
        st.caption(
            "This response did not follow the assessment's section "
            "contract in full. It is shown as returned — not repaired "
            "silently."
        )
    return mode


st.title("Picture This - How Governed AI Can Actually Help")
st.caption(
    "Nobody hires a capability they can't picture. Describe a pain "
    "point in your work, and hear how AI could help with it — if it "
    "would help at all."
)

st.write(
    "Most people have never been shown what AI would actually do "
    "with *their* problem — only what it does in demos of other "
    "people's. So: describe yours. What you get back is an "
    "**assessment**: whether AI fits, where it fits, what it won't "
    "fix, and what your roads forward are — including when the "
    "honest road is a process change and the AI route is the "
    "pragmatic workaround."
)
st.write(
    "What you do not get is the design. Turning an assessment into "
    "a working, governed system is a job — this app's builder's job, "
    "in fact. The assessment is the demo; the design is the job."
)
st.write(
    "One lane, stated plainly: everything here is about "
    "operational efficiencies — internal workflows, drafting, "
    "resource allocation. The FDA's draft guidance, "
    "*Considerations for the Use of Artificial Intelligence to "
    "Support Regulatory Decision-Making for Drug and Biological "
    "Products*, scopes itself to AI that feeds regulatory "
    "decisions, and says it does not address operational-efficiency "
    "use that does not impact patient safety, drug quality, or the "
    "reliability of results. That is the lane this builder's work "
    "has always stayed in — workflow assistance, short of the line "
    "where validation and electronic-records rules take over."
)

st.divider()
st.subheader("Three worked examples")
st.write(
    "Fixed exhibits — one for each verdict the assessment can "
    "return. Read one the way a visitor's answer would read."
)
cols = st.columns(len(core.EXAMPLES))
for i, example in enumerate(core.EXAMPLES):
    selected = ss["example_idx"] == i
    if cols[i].button(
        example["title"],
        key=f"ex_{i}",
        type="primary" if selected else "secondary",
    ):
        # Toggle: clicking the open example closes it; clicking
        # another one switches to it. Rerun so the buttons
        # immediately show which one is open.
        ss["example_idx"] = None if selected else i
        st.rerun()

if ss["example_idx"] is not None:
    example = core.EXAMPLES[ss["example_idx"]]
    with st.container(border=True):
        st.write("**The pain point, as described:**")
        st.write(f"*{example['pain']}*")
    render_assessment(example["assessment"])

st.divider()
st.subheader("Your pain point")
st.write(
    "Describe the work, not the company: no names of people, no "
    "proprietary specifics — the assessment doesn't need them. "
    "Nothing you type here is saved; a live assessment sends your "
    "text to the model a few times — classify, draft, cold read — "
    "and keeps no copy."
)
pain = st.text_area(
    "Describe the pain point",
    placeholder=(
        "The work, the way it is done now, and what it costs you — "
        "in your own words…"
    ),
    label_visibility="collapsed",
    max_chars=core.MAX_PAIN_CHARS,
    key="pain_input",
)

if st.button("Assess it", key="assess", type="primary"):
    ss["live_text"] = ""
    ss["live_error"] = ""
    text_in = (pain or "").strip()
    if not text_in:
        ss["live_error"] = "Describe the pain point first — a few sentences is plenty."
    elif ss["assess_count"] >= core.MAX_ASSESSMENTS_PER_SESSION:
        ss["live_error"] = (
            "That's the session's worth of live assessments. The "
            "worked examples above are still there to read — and "
            "if your problem is still on your mind after ten "
            "assessments, it may be design-shaped after all."
        )
    else:
        api_key = get_secret("OPENROUTER_API_KEY")
        prompts = {
            "classify": get_secret("CLASSIFY_SYSTEM_PROMPT"),
            "draft": get_secret("ASSESSMENT_SYSTEM_PROMPT"),
            "cold": get_secret("COLD_READ_SYSTEM_PROMPT"),
        }
        if not api_key or not prompts["draft"]:
            ss["live_error"] = (
                "Live assessment isn't switched on in this "
                "deployment yet — the worked examples above show "
                "the shape of what it returns."
            )
        else:
            model = get_secret("MODEL") or core.DEFAULT_MODEL
            try:
                with st.spinner("Assessing…"):
                    ss["live_text"] = core.run_assessment(
                        text_in, api_key, prompts, model
                    )
                ss["assess_count"] += 1
            except Exception:
                ss["live_error"] = (
                    "The assessment call failed. Nothing was "
                    "recorded or sent anywhere else; try again in "
                    "a moment."
                )

if ss["live_error"]:
    st.info(ss["live_error"])
if ss["live_text"]:
    if render_assessment(ss["live_text"]) == "suppressed":
        st.info(
            "That didn't come back as an assessment, so it isn't "
            "shown. This app only ever displays assessments — try "
            "describing the work problem itself."
        )

st.divider()
st.caption(
    "Picture This — an assessment demo by Manuel Chavez, AI "
    "governance & GxP quality systems. The examples are fixed text. "
    "A live assessment is a small governed pipeline — classify, "
    "draft, cold read — under an instruction set that is not "
    "public, for the same reason the design is the job."
)
