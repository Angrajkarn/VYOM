const $ = (id) => document.getElementById(id);
let state = { tasks: [], tools: {} },
  current = null,
  steps = [],
  last = "",
  view = "editor";
function el(tag, text, cls) {
  const n = document.createElement(tag);
  n.textContent = text;
  if (cls) n.className = cls;
  return n;
}
function btn(title, fn, cls) {
  const b = el("button", title, cls);
  b.onclick = fn;
  return b;
}
function error(e) {
  $("notice").textContent = e.message;
}
window.onunhandledrejection = (e) => error(e.reason);
async function api(path, data) {
  const res = await fetch(
    "/api/" + path,
    data === undefined
      ? {}
      : {
          method: "POST",
          headers: { "Content-Type": "application/json", "X-VYOM": "1" },
          body: JSON.stringify(data),
        },
  );
  const body = await res.json();
  if (!res.ok) throw Error(body.detail);
  return body;
}
function download(data, name) {
  const a = el("a", "");
  a.download = name;
  a.href = URL.createObjectURL(new Blob([data], { type: "text/plain" }));
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 500);
}
function show(id, title) {
  current = null;
  last = "";
  view = id;
  for (const v of ["editor", "detail", "library"]) $(v).hidden = v !== id;
  $("notice").textContent = "";
  $("title").textContent = title;
  $("events").textContent = "";
  $("evidence").replaceChildren(
    el("h2", "Execution timeline"),
    el(
      "p",
      "Verified results, retries and approval requests will appear here.",
    ),
    el("h3", "Execution policy"),
    el(
      "p",
      "Local operations run automatically. Browser access and model requests require approval. Keep credentials out of task inputs.",
    ),
  );
}
function edit(graph = { steps: [] }, task = {}) {
  show("editor", "New task");
  steps = structuredClone(graph?.steps || []);
  $("source").value = task.source || "";
  $("goal").value = task.goal || "";
  $("due").value = "";
  $("runs").value = 1;
  $("mode").value = task.mode || "balanced";
  $("retention").value = task.retention || 0;
  $("priority").value = task.priority || 0;
  $("interval").value = 60;
  draw();
  $("goal").focus();
}
$("new").onclick = () => edit();
document.onkeydown = (e) => {
  if (e.altKey && e.key === "n") edit();
};
$("theme").onclick = () =>
  (localStorage.theme = document.documentElement.classList.toggle("dark")
    ? "dark"
    : "light");
document.documentElement.classList.toggle(
  "dark",
  localStorage.theme === "dark",
);
function draw() {
  const g = $("graph");
  g.replaceChildren();
  steps.forEach((s, i) => {
    const row = el("div", "", "row step");
    row.append(
      el("strong", i + 1 + " · " + s.tool),
      el("small", s.needs.length ? "From" : "Source"),
    );
    if (
      ["browser", "compute", "desktop"].includes(
        state.tools[s.tool]?.permission,
      )
    )
      for (let j = 0; j < i; j++) {
        const label = el("label", " " + (j + 1)),
          check = el("input", "");
        check.type = "checkbox";
        check.checked = s.needs.includes(j);
        check.onchange = () => {
          s.needs = check.checked
            ? [...s.needs, j]
            : s.needs.filter((x) => x !== j);
          draw();
        };
        label.prepend(check);
        row.append(label);
      }
    row.append(
      btn("Remove", () => {
        steps.splice(i, 1);
        for (const step of steps)
          step.needs = step.needs
            .filter((x) => x !== i)
            .map((x) => (x > i ? x - 1 : x));
        draw();
      }),
    );
    const opts = el("details", "", "step-options");
    opts.append(el("summary", "Conditions and iteration"));
    const condition = el("input", "");
    condition.value = s.require_text || "";
    condition.maxLength = 200;
    condition.placeholder = "Require input to contain…";
    condition.setAttribute("aria-label", "Required text for step " + (i + 1));
    condition.oninput = () => {
      s.require_text = condition.value || null;
    };
    opts.append(condition);
    if (state.tools[s.tool]?.permission === "compute" && s.tool !== "review") {
      const label = el("label", " Run once per line (up to 500)"),
        box = el("input", "");
      box.type = "checkbox";
      box.checked = !!s.each_line;
      box.onchange = () => (s.each_line = box.checked);
      label.prepend(box);
      opts.append(label);
    }
    g.append(row, opts);
  });
  if (!steps.length)
    g.append(el("p", "Add a step by clicking or dragging a tool here."));
}
function add(tool) {
  if (steps.length >= 12) throw Error("Maximum 12 steps");
  steps.push({
    tool,
    needs:
      steps.length &&
      ["browser", "compute", "desktop"].includes(state.tools[tool].permission)
        ? [steps.length - 1]
        : [],
  });
  draw();
}
$("graph").ondragover = (e) => e.preventDefault();
$("graph").ondrop = (e) => {
  e.preventDefault();
  const k = e.dataTransfer.getData("tool");
  if (Object.hasOwn(state.tools, k)) add(k);
};
$("reset").onclick = () => {
  steps = [];
  draw();
};
$("goal").oninput = () => {
  if (!steps.length) return;
  $("notice").textContent =
    "The explicit workflow takes priority. Clear it to replan from the objective.";
};
const payload = () => ({
  goal: $("goal").value,
  runs: Number($("runs").value),
  interval_s:
    Number($("runs").value) > 1 ? Number($("interval").value) * 60 : 0,
  priority: Number($("priority").value),
  retention: Number($("retention").value),
  mode: $("mode").value,
  source: $("source").value,
  due: $("due").value ? Date.parse($("due").value) / 1000 : 0,
  graph: steps.length ? { steps } : null,
});
$("preview").onclick = async () => {
  const graph = await api("plan", { ...payload(), graph: null });
  if (graph) {
    steps = graph.steps;
    draw();
    $("notice").textContent = "";
  } else
    $("notice").textContent = "Run to request approval for model planning.";
};
$("composer").onsubmit = async (e) => {
  e.preventDefault();
  $("run").disabled = true;
  try {
    const { id } = await api("tasks", payload());
    await openTask(id);
  } finally {
    $("run").disabled = false;
  }
};
$("save").onclick = async () => {
  const name = prompt("Workflow name");
  if (name) {
    await api("flows?name=" + encodeURIComponent(name), { steps });
    await library();
  }
};
$("export").onclick = () =>
  download(JSON.stringify({ steps }, null, 2), "workflow.json");
$("import").onclick = () => $("file").click();
$("file").onchange = async (e) => {
  const file = e.target.files[0];
  if (!file) return;
  if (file.size > 10000) throw Error("Workflow too large");
  const g = await api("plan", {
    goal: "Import",
    source: "",
    graph: JSON.parse(await file.text()),
  });
  steps = g.steps;
  draw();
};
async function library() {
  show("library", "Workflows");
  const l = $("library");
  l.replaceChildren(el("h1", "Workflows"));
  const flows = await api("flows");
  if (!Object.keys(flows).length)
    l.append(
      el(
        "p",
        "Save a plan in New task to reuse its steps with a different source.",
      ),
    );
  for (const [name, g] of Object.entries(flows)) {
    const r = el("div", "", "row card");
    r.append(
      el("strong", name),
      btn("Use", () => edit(g, { goal: name })),
      btn("Delete", async () => {
        if (confirm("Delete workflow?")) {
          await api("remove-flow?name=" + encodeURIComponent(name), {});
          library();
        }
      }),
    );
    l.append(r);
  }
}
$("flows").onclick = library;
$("schedule").onclick = () => {
  show("library", "Scheduled");
  const l = $("library");
  l.replaceChildren(el("h1", "Scheduled"));
  const future = state.tasks.filter(
    (t) =>
      t.due * 1000 > Date.now() &&
      ["approval", "queued", "paused"].includes(t.state),
  );
  for (const t of future)
    l.append(
      btn(new Date(t.due * 1000).toLocaleString() + " · " + t.goal, () =>
        openTask(t.id),
      ),
    );
  if (!future.length)
    l.append(el("p", "Set a future start time in New task to queue a run."));
};
function historyList() {
  const history = $("history");
  history.replaceChildren();
  for (const t of state.tasks.filter((t) =>
    t.goal.toLowerCase().includes($("search").value.toLowerCase()),
  )) {
    const b = btn(
      ({
        completed: "✓",
        failed: "!",
        approval: "?",
        review: "?",
        running: "▶",
      }[t.state] || "○") +
        "　" +
        t.goal,
      () => openTask(t.id),
      t.id === current ? "selected" : "",
    );
    b.title = t.state + " · " + t.goal;
    history.append(b);
  }
}
$("search").oninput = historyList;
$("stop").onclick = async () => {
  await api("system/" + (state.stopped ? "start" : "stop"), {});
  await refresh();
};
async function openTask(id) {
  show("detail", "Task");
  current = id;
  $("detail").replaceChildren();
  await refresh();
}
async function refresh() {
  const next = await api("tasks");
  if (!Object.keys(state.tools).length) {
    for (const k of Object.keys(next.tools)) {
      const b = btn("+ " + k, () => add(k));
      b.draggable = true;
      b.ondragstart = (e) => e.dataTransfer.setData("tool", k);
      $("palette").append(b);
    }
  }
  const changed = JSON.stringify(next) !== JSON.stringify(state);
  state = next;
  const readOnly = state.role === "viewer";
  for (const id of ["stop", "run", "save", "preview"])
    $(id).disabled = readOnly;
  if (readOnly)
    $("notice").textContent =
      "Read-only viewer · contact the operator to run or change tasks.";
  $("stop").textContent = state.stopped
    ? "▷　Enable workers"
    : "■　Emergency stop";
  $("status").textContent = state.stopped
    ? "■ Workers stopped"
    : "● Local workspace";
  if (changed || (current || "") !== last.split("/")[0]) historyList();
  const id = current;
  if (!id) return;
  const t = await api("tasks/" + id).catch((e) => {
    if (e.message !== "Unknown task") throw e;
    if (current === id) {
      edit();
      $("notice").textContent = "This task expired or was removed.";
    }
    return null;
  });
  if (!t || current !== id) return;
  const key = id + "/" + t.epoch + "/" + t.events.length;
  if (last === key) return;
  last = key;
  const d = $("detail"),
    actions = el("div", "", "row");
  d.replaceChildren(
    el("div", t.state.toUpperCase(), "eyebrow " + t.state),
    el("h1", t.goal),
    actions,
  );
  if (t.due > Date.now() / 1000)
    d.append(
      el("p", "Scheduled for " + new Date(t.due * 1000).toLocaleString()),
    );
  d.append(
    el(
      "p",
      t.mode +
        " · priority " +
        t.priority +
        " · " +
        t.remaining +
        " run(s) including this one",
    ),
  );
  if (t.next_id) d.append(btn("Open next run", () => openTask(t.next_id)));
  if (t.state === "review")
    d.append(
      el("h2", "Review step " + (t.gate + 1)),
      el("p", "Approve to pass this exact input to the next step."),
      el("pre", t.review_input),
    );
  if (t.state === "approval")
    d.append(
      el(
        "p",
        !t.graph
          ? "Send only this objective to " + state.model + " for planning?"
          : "Review all steps below. Approval authorizes this run, including any listed browser, isolated desktop, file or network actions.",
      ),
    );
  const inputs = el("details", "");
  inputs.append(el("summary", "Source text"), el("pre", t.source));
  d.append(inputs);
  const options = {
    approval: ["approve", "cancel"],
    review: ["approve", "cancel"],
    running: ["pause", "cancel"],
    queued: ["pause", "cancel"],
    paused: ["resume", "cancel"],
    failed: ["retry", "delete"],
    cancelled: ["delete"],
    completed: ["delete"],
  };
  for (const a of state.role === "viewer" ? [] : options[t.state])
    actions.append(
      btn(
        a[0].toUpperCase() + a.slice(1),
        async () => {
          if (a === "delete" && !confirm("Delete this task and its results?"))
            return;
          await api("tasks/" + id + "/" + a, {});
          if (a === "delete") edit();
          await refresh();
        },
        a === "approve" ? "primary" : "",
      ),
    );
  actions.append(btn("Edit as new", () => edit(t.graph, t)));
  d.append(el("h2", "Execution plan"));
  t.graph?.steps.forEach((s, i) => {
    const card = el("div", "", "card"),
      row = el("div", "", "row");
    row.append(
      el("strong", i + 1 + " · " + s.tool),
      el(
        "small",
        s.needs.length
          ? "From " + s.needs.map((n) => n + 1).join(", ")
          : "Source",
      ),
      el("small", state.tools[s.tool]?.permission || "unavailable"),
    );
    card.append(row);
    if (s.require_text)
      card.append(
        el("p", "Requires input containing “" + s.require_text + "”"),
      );
    if (s.each_line) card.append(el("p", "One operation per input line"));
    if (
      Object.hasOwn(t.outputs, i) &&
      ["desktop", "snapshot"].includes(s.tool)
    ) {
      const result = JSON.parse(t.outputs[i]),
        img = el("img", "");
      img.alt =
        s.tool === "desktop"
          ? "Verified virtual desktop"
          : "Offline browser capture";
      img.src = "data:image/png;base64," + result.png;
      const link = el("a", "Download PNG");
      link.download = s.tool + ".png";
      link.href = img.src;
      card.append(img, link);
      if (result.accessibility)
        card.append(
          el("h3", "Accessibility tree"),
          el(
            "pre",
            result.accessibility.map((n) => n.role + " · " + n.name).join("\n"),
          ),
        );
    } else if (Object.hasOwn(t.outputs, i))
      card.append(
        el("pre", t.outputs[i] || "(empty result)"),
        btn("Download", () =>
          download(
            t.outputs[i],
            s.tool + (s.tool === "research" ? ".csv" : ".txt"),
          ),
        ),
      );
    d.append(card);
  });
  $("events").textContent = t.events.length + " events";
  $("evidence").replaceChildren(
    ...t.events.map((e) => {
      const a = el("article", e.message);
      a.prepend(el("small", new Date(e.at * 1000).toLocaleTimeString()));
      return a;
    }),
  );
}
edit();
async function poll() {
  try {
    await refresh();
  } catch (e) {
    error(e);
    $("status").textContent = "Disconnected";
  } finally {
    setTimeout(poll, 1200);
  }
}
poll();
$("memory").onclick = () => {
  show("library", "Memory");
  const l = $("library"),
    form = el("form", "", "row"),
    input = el("input", ""),
    results = el("div", "");
  input.required = true;
  input.placeholder = "Find verified tasks";
  input.setAttribute("aria-label", input.placeholder);
  form.append(input, el("button", "Search", "primary"));
  const semantic = el("input", "");
  semantic.type = "checkbox";
  if (state.embedding && state.role === "operator") {
    const label = el(
      "label",
      " Include local semantic matches · " + state.embedding,
    );
    label.prepend(semantic);
    form.append(label);
  }
  form.onsubmit = async (e) => {
    e.preventDefault();
    if (
      semantic.checked &&
      !confirm(
        "Send the query and up to 100 completed objectives and tool names to Ollama on this machine?",
      )
    )
      return;
    const data = semantic.checked
      ? await api("memory/semantic", { query: input.value })
      : await api("memory?q=" + encodeURIComponent(input.value));
    results.replaceChildren();
    for (const r of data) {
      const row = el("div", "", "row card");
      row.append(
        el("strong", r.goal),
        el("small", r.tools.join(" → ")),
        btn("Inspect", () => openTask(r.id)),
      );
      results.append(row);
    }
    if (!data.length) results.append(el("p", "No matching tasks."));
  };
  l.replaceChildren(
    el("h1", "Memory"),
    el(
      "p",
      "Search recent verified objectives and operations. Delete a task to remove it from memory.",
    ),
    form,
    results,
  );
  input.focus();
};

function queue(title, states) {
  show("library", title);
  const l = $("library");
  l.replaceChildren(el("h1", title));
  const rows = state.tasks.filter((t) => states.includes(t.state));
  if (!rows.length) l.append(el("p", "No matching tasks in recent history."));
  for (const task of rows) {
    const card = el("div", "", "row card");
    card.append(
      el("strong", task.goal),
      el("small", task.state),
      btn("Inspect", () => openTask(task.id)),
    );
    l.append(card);
  }
}
$("active").onclick = () =>
  queue("Active tasks", ["queued", "running", "review", "approval", "paused"]);
$("failed").onclick = () => queue("Failed tasks", ["failed"]);
$("performance").onclick = async () => {
  show("library", "Performance");
  const l = $("library");
  l.replaceChildren(
    el("h1", "Performance"),
    el(
      "p",
      "Cumulative execution counters and current queue sizes. Token totals include only provider-reported usage.",
    ),
  );
  const response = await fetch("/metrics");
  if (!response.ok) throw Error("Metrics unavailable");
  for (const row of (await response.text()).trim().split("\n")) {
    const [key, value] = row.split(" "),
      card = el("div", "", "row step");
    card.append(
      el("span", key.replace("vyom_", "").replaceAll("_", " ")),
      el("strong", String(+Number(value).toFixed(4))),
    );
    l.append(card);
  }
};
$("integrations").onclick = () => {
  show("library", "Integrations");
  const l = $("library");
  l.replaceChildren(
    el("h1", "Integrations"),
    el(
      "p",
      state.model
        ? "Planner host · " + state.model
        : "Deterministic planning · no model configured",
    ),
  );
  const notes = {
    gmail: "Allowlisted Gmail message ID → metadata",
    drive: "Allowlisted Drive file ID → metadata",
    calendar: "Allowlisted primary calendar event ID → metadata",
    database: "Configured SQLite alias → table and view names",
    research: "One approved URL per line → CSV",
    page: "Approved HTTPS URL → HTML",
    checkrun: "Approved owner/repository, run ID and commit SHA → successful GitHub run",
    checkrecord: "Service, ID and expected metadata as JSON → confirmed record",
    github: "Approved owner/repository → metadata",
    desktop: "Text → isolated Mousepad preview",
    snapshot: "HTML → PNG and accessibility tree",
    html: "HTML → verified headings",
    file: "Inbox filename → text",
    ocr: "Inbox PNG → extracted text",
    review: "Wait for approval of the current input",
  };
  for (const [name, tool] of Object.entries(state.tools)) {
    const card = el("div", "", "card"),
      r = el("div", "", "row");
    r.append(
      el("strong", name),
      el("small", tool.permission + " · v" + tool.version),
      btn("Use", () =>
        edit({ steps: [{ tool: name, needs: [] }] }, { goal: name }),
      ),
    );
    card.append(r);
    if (notes[name]) card.append(el("p", notes[name]));
    l.append(card);
  }
};
