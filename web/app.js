const $ = (id) => document.getElementById(id);
const actions = { extend_hold: "Extend hold", pickup_information: "Provide pickup information",
  renew_loan: "Renew loan", refer_staff: "Refer to library staff" };
let fixtures;
let current = null;

async function request(path, body) {
  const response = await fetch(path, body === undefined ? {} : {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "The server could not finish the request.");
  return data;
}

function status(message, error = false) {
  $("status").textContent = message;
  $("status").classList.toggle("error", error);
}

function loadCase(example) {
  $("branch").value = example.branch;
  $("message").value = example.message;
  $("remaining").value = example.days_remaining;
  $("extensions").value = example.extensions;
  $("renewals").value = example.renewals;
  $("waiting").checked = example.waiting;
}

function render(report, prior = null) {
  current = report;
  $("action").textContent = actions[report.decision.action];
  $("reason").textContent = report.decision.reason;
  $("revision").textContent = report.decision.revision === null ? "Manual review required" :
    `${report.case.branch} policy · revision ${report.decision.revision}`;
  $("quote").textContent = report.source?.quote || "";
  $("source").hidden = !report.source;
  $("source").open = false;
  $("steps").replaceChildren(...report.steps.map(step => {
    const line = document.createElement("li");
    const title = document.createElement("strong");
    const trace = document.createElement("small");
    title.textContent = `${step.agent} · ${step.tool}`;
    trace.textContent = `Meko conversation ${step.conversation_id} · ${step.ms} ms`;
    line.append(title, document.createElement("br"), document.createTextNode(step.output.replaceAll("_", " ")), trace);
    return line;
  }));
  $("comparison").hidden = !prior;
  if (prior) {
    const before = prior.decision;
    const after = report.decision;
    const windowText = (decision) => decision.days === null ? "" : ` (${decision.days} days)`;
    $("comparison").textContent = `Prior run ${prior.id}, revision ${before.revision}: ${actions[before.action]}${windowText(before)}. `
      + `Replay, revision ${after.revision}: ${actions[after.action]}${windowText(after)}.`;
  }
  $("record").textContent = `Audit report saved to Meko · run ${report.id}`;
  $("result").hidden = false;
  $("replay").hidden = false;
}

async function refresh() {
  const state = await request("/api/state");
  $("history").replaceChildren(new Option("Choose a decision", ""), ...state.runs.reverse().map(run =>
    new Option(`${run.case_id} · ${run.id}`, run.id)));
  $("history").value = current?.id || "";
  $("correct").hidden = state.corrected;
  $("correction-state").hidden = !state.corrected;
}

async function action(task, pending) {
  const controls = [...document.querySelectorAll("button, select")].filter(el => !el.disabled);
  for (const control of controls) control.disabled = true;
  status(pending);
  try {
    await task();
    status("");
  } catch (error) {
    status(error.message, true);
  } finally {
    for (const control of controls) control.disabled = false;
  }
}

$("case-form").addEventListener("submit", event => {
  event.preventDefault();
  action(async () => {
    const report = await request("/api/run", {
      id: `case-${Date.now()}`, branch: $("branch").value, message: $("message").value,
      days_remaining: Number($("remaining").value), extensions: Number($("extensions").value),
      renewals: Number($("renewals").value), waiting: $("waiting").checked,
    });
    render(report);
    await refresh();
  }, "Running intake, policy lookup and review…");
});
$("history").addEventListener("change", () => {
  const id = $("history").value;
  if (!id) return;
  action(async () => {
    const report = await request(`/api/run/${id}`);
    const prior = report.prior_run ? await request(`/api/run/${report.prior_run}`) : null;
    render(report, prior);
  }, "Loading the saved Meko report…");
});
$("correct").addEventListener("click", () => action(async () => {
  await request("/api/correct", {});
  await refresh();
}, "Indexing the revised Birch policy…"));
$("replay").addEventListener("click", () => action(async () => {
  const prior = current;
  const report = await request("/api/replay", { id: prior.id });
  render(report, prior);
  await refresh();
}, "Replaying the saved request against the current policy…"));
$("example").addEventListener("change", () => loadCase(fixtures[$("example").selectedIndex]));

action(async () => {
  fixtures = await request("/api/examples");
  $("example").replaceChildren(...fixtures.map(example => new Option(`${example.id} · ${example.branch} — ${example.message}`, example.id)));
  loadCase(fixtures[0]);
  await refresh();
}, "Loading the library sandbox…");
