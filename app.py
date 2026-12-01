import streamlit as st

st.set_page_config(page_title="Picture This", layout="centered")

from picture import core

ss = st.session_state
ss.setdefault("example_idx", None)
ss.setdefault("live_text", "")
ss.setdefault("live_error", "")


def get_secret(name):
    try:
        return st.secrets.get(name, "")
    except Exception:
        return ""


def render_assessment(text):
    sections, complete = core.parse_assessment(text)
    for heading, body in sections:
        with st.container(border=True):
            st.write(f"**{heading}**")
            st.write(body)
    if not complete:
        st.caption(
            "This response did not follow the assessment's section "
            "contract in full. It is shown as returned — not repaired "
            "silently."
        )


st.title("Picture This")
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

st.divider()
st.subheader("Three worked examples")
st.write(
    "Fixed exhibits — one for each verdict the assessment can "
    "return. Read one the way a visitor's answer would read."
)
cols = st.columns(len(core.EXAMPLES))
for i, example in enumerate(core.EXAMPLES):
    if cols[i].button(example["title"], key=f"ex_{i}"):
        ss["example_idx"] = i

if ss["example_idx"] is not None:
    example = core.EXAMPLES[ss["example_idx"]]
    with st.container(border=True):
        st.write("**The pain point, as described:**")
        st.write(f"*{example['pain']}*")
    render_assessment(example["assessment"])

st.divider()
st.subheader("Your pain point")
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
    else:
        api_key = get_secret("OPENROUTER_API_KEY")
        system_prompt = get_secret("ASSESSMENT_SYSTEM_PROMPT")
        if not api_key or not system_prompt:
            ss["live_error"] = (
                "Live assessment isn't switched on in this "
                "deployment yet — the worked examples above show "
                "the shape of what it returns."
            )
        else:
            model = get_secret("MODEL") or core.DEFAULT_MODEL
            try:
                with st.spinner("Assessing…"):
                    ss["live_text"] = core.assess(
                        text_in, api_key, system_prompt, model
                    )
            except Exception:
                ss["live_error"] = (
                    "The assessment call failed. Nothing was "
                    "recorded or sent anywhere else; try again in "
                    "a moment."
                )

if ss["live_error"]:
    st.info(ss["live_error"])
if ss["live_text"]:
    render_assessment(ss["live_text"])

st.divider()
st.caption(
    "Picture This — an assessment demo by Manuel Chavez, AI "
    "governance & GxP quality systems. The examples are fixed text. "
    "A live assessment is one model call under a governed "
    "instruction set; the instruction set itself is not public, "
    "for the same reason the design is the job."
)
