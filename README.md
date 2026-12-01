# Picture This

Nobody hires a capability they can't picture. Describe a pain point
in your work, and hear how AI could help with it — if it would help
at all.

## What it does

Most people have never been shown what AI would actually do with
*their* problem — only what it does in demos of other people's. A
visitor describes a pain point in their own words. The app returns
an **assessment**, under a governed instruction set:

- **What I hear** — the pain, restated precisely.
- **The verdict** — AI fits / AI partly fits / AI is not the lever
  here, and why: tool-shaped, institution-shaped, or mixed.
- **How it would help** — the jobs AI would do, and the jobs the
  human keeps. (Omitted when the verdict is "not the lever.")
- **What it won't fix** — the part of the pain no AI touches.
- **Two roads** — the proper road (the real process change, priced
  honestly) and the pragmatic road (the AI-assisted workaround,
  labeled as one). The choice stays with the visitor.
- **The line** — where the assessment ends.

If the pain is too vague to classify, the app asks one clarifying
question instead of assessing a fog.

## What it deliberately does not do

It does not produce the design. Capture points, controls, exception
handling, validation approach — turning an assessment into a
working, governed system is design work, and design is the job this
demo exists to make picturable. The assessment is the demo; the
design is the job.

It is also not a chatbot. One pain point in, one assessment out —
a single pass, not a conversation.

## Running it

```
pip install -r requirements.txt
streamlit run app.py
```

Three worked examples (one per verdict) are fixed exhibits in
`picture/core.py` and run with no configuration. Live assessment
activates when the deployment's Secrets carry an OpenRouter API
key and the assessment instruction text; the instruction set is
not part of this repo.

The section contract is enforced in code: responses are parsed
against the six sections before anything is displayed. A response
that nearly meets the contract is shown with the miss disclosed —
never silently repaired. A response that is not an assessment at
all — a joke, a story, text the model was talked into producing —
is not displayed: the page only ever shows assessments, whatever
the model was persuaded to say. The input box also tells visitors
to describe the work, not the company; nothing typed is saved.

## Tests

```
python -m pytest tests/test_core.py
python tests/apptest_smoke.py
```

The tests cover the examples' integrity against the contract
(verdicts, section order, both roads, the designed exception), the
parser's honesty about non-contract responses, and the app's
behavior with live mode off.

## License

MIT — see LICENSE.
