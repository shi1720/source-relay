"""Render a standalone, printable view of a verified Meko audit."""

from html import escape


ACTION_LABELS = {
    "extend_hold": "Extend hold",
    "pickup_information": "Provide pickup information",
    "renew_loan": "Renew loan",
    "refer_staff": "Refer to library staff",
}


def source_panel(report):
    source = report["source"]
    if source is None:
        return "<h3>Cited policy</h3><p>No matching branch policy was found.</p>"
    passage = "\n".join(
        line for line in source["quote"].splitlines() if not line.startswith("RELAY_POLICY ")
    ).strip()
    return f"""<h3>Cited policy</h3>
<blockquote>{escape(passage)}</blockquote>
<p class="ids">Document {escape(source['document_id'])} · Chunk {escape(source['chunk_id'])}</p>"""


def turn_panel(step, turn):
    explanation = step["output"]
    if step["agent"] == "Intake":
        explanation = "Classified the request as " + explanation.replace("_", " ") + "."
    candidates = "".join(
        f"<li>Revision {candidate['revision']} · Document {escape(candidate['document_id'])} · "
        f"Chunk {escape(candidate['chunk_id'])}</li>"
        for candidate in step.get("candidates", [])
    )
    retrievals = ""
    if "candidates" in step:
        retrievals = (
            f"<p>Retrieved policy passages</p><ul>{candidates}</ul>" if candidates
            else "<p>No matching policy passages were retrieved.</p>"
        )
    tokens = f" · {step['tokens']} prompt tokens" if "tokens" in step else ""
    return f"""<li><strong>{escape(step['agent'])}</strong><p>{escape(explanation)}</p>
<details><summary>Recorded {escape(step['agent'].lower())} turn</summary>
<p>{escape(step['tool'])} · {step['ms']} ms{tokens}</p>
<p class="ids">Meko conversation {escape(turn['conversation_id'])}<br>
Message {escape(turn['message_id'])} · {escape(turn['recorded_at'])}</p>
<dl><dt>Input</dt><dd><pre>{escape(turn['input'])}</pre></dd>
<dt>Output</dt><dd><pre>{escape(turn['output'])}</pre></dd></dl>
{retrievals}</details></li>"""


def decision_panel(label, report):
    decision = report["decision"]
    revision = decision["revision"]
    revision_text = f"Policy revision {revision}" if revision is not None else "No policy revision applied"
    turns = "".join(turn_panel(step, turn) for step, turn in zip(report["steps"], report["recorded_turns"]))
    return f"""<section class="decision">
<h2>{label}</h2>
<p class="action">{ACTION_LABELS[decision['action']]}</p>
<p>{escape(decision['reason'])}</p>
<p class="ids">{revision_text} · Run {escape(report['id'])}</p>
{source_panel(report)}
<h3>Agent handoffs</h3><ol>{turns}</ol>
</section>"""


def render_audit_page(report, original=None):
    case = report["case"]
    waiting = "Yes" if case["waiting"] else "No"
    title = f"Decision audit · {escape(case['id'])}"
    if original is None:
        decisions = decision_panel("Recorded decision", report)
    else:
        decisions = decision_panel("Original decision", original) + decision_panel("Replay", report)
    return f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Source Relay · {title}</title>
<style>
:root {{ color: #27241f; background: #f8f4ed; font: 16px/1.55 system-ui, sans-serif; }}
* {{ box-sizing: border-box; }}
body {{ margin: 0; }}
main {{ width: min(calc(100% - 2rem), 70rem); margin: 2.5rem auto; }}
h1, h2 {{ font-family: Georgia, serif; line-height: 1.15; }}
h1 {{ margin: .25rem 0 1rem; font-size: clamp(2rem, 5vw, 3.2rem); }}
h2 {{ margin: 0 0 .6rem; }}
h3 {{ margin: 1rem 0 .35rem; font-size: 1rem; }}
p {{ margin: .3rem 0; }}
blockquote, pre, .ids, dd, li {{ overflow-wrap: anywhere; }}
blockquote {{ white-space: pre-wrap; margin: .5rem 0; border-inline-start: .25rem solid #769077; padding-inline-start: .8rem; }}
pre {{ font: inherit; white-space: pre-wrap; margin: 0; }}
.brand {{ color: #375242; font-weight: 700; }}
.request, .decision {{ padding: clamp(1rem, 3vw, 1.5rem); border: 1px solid #dfd7ca; border-radius: .75rem; background: #fffdf8; }}
.decisions {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 27rem), 1fr)); gap: 1rem; margin-block: 1rem; align-items: start; }}
.action {{ color: #263c2d; font-size: 1.23rem; font-weight: 750; }}
.ids {{ font-size: .81rem; color: #5f5a4f; }}
ol, ul {{ padding-inline-start: 1.3rem; }}
ol > li {{ margin-block: .65rem; }}
dl {{ margin: .5rem 0; }}
dt {{ font-weight: 700; }}
dd {{ margin: 0 0 .4rem; }}
summary {{ cursor: pointer; color: #375242; }}
summary:focus-visible {{ outline: 3px solid #925033; outline-offset: 3px; }}
@media print {{
  :root {{ background: white; }}
  main {{ margin: 0; width: 100%; }}
  .decisions {{ display: block; }}
  .decision {{ margin-block: 1rem; }}
  h2, h3 {{ break-after: avoid; }}
}}
</style></head>
<body><main>
<p class="brand">Source Relay</p>
<h1>{title}</h1>
<section class="request"><h2>Patron request</h2>
<blockquote>{escape(case['message'])}</blockquote>
<p>{escape(case['branch'])} branch · Days left {case['days_remaining']} · Extensions used {case['extensions']}
· Renewals used {case['renewals']} · Another patron waiting {waiting}</p></section>
<div class="decisions">{decisions}</div>
<p class="ids">Source Relay verified these handoffs against the original Meko conversations at export.</p>
</main></body></html>""".encode()
