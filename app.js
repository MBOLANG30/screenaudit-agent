"use strict";
/* ScreenAudit Agent web UI.
   Sample mode is fully offline and labelled. Live mode calls Nebius Token
   Factory directly from this browser tab with the key the user typed; the
   key is never stored and never sent anywhere else. */
const MODEL = "nvidia/Nemotron-3.5-Super-VL";
const ENDPOINT = "https://api.tokenfactory.nebius.com/v1/chat/completions";
const MAX_BYTES = 10 * 1024 * 1024;
const SEVERITIES = ["critical", "high", "medium", "low"];

const PROMPT = `You are ScreenAudit, a meticulous visual UI auditor for developers and QA.
Inspect the attached interface screenshot. Report only defects you can actually
see in the image; do not invent elements.
Check specifically for: layout breaks and misalignment; low text contrast
(WCAG 2.2 AA 4.5:1 normal text, 3:1 large text/UI); overlapping elements;
clipped/truncated text; unclear visual hierarchy; touch/click targets smaller
than 44x44 px; typography problems.
Return ONLY valid JSON, no markdown fences, in exactly this shape:
{"summary": str, "issues": [{"severity": "critical|high|medium|low",
"category": "layout|contrast|overlap|clipping|hierarchy|touch-target|typography|other",
"location": str, "problem": str, "fix": str}]}
Order issues by severity, most severe first. "fix" must be concrete, with
numbers where relevant. If the UI looks clean, return an empty issues list.`;

/* Hand-written example for examples/broken-ui.png — NOT a model result. */
const SAMPLE_REPORT = {
  sample: true,
  model: MODEL,
  summary: "SAMPLE REPORT — hand-written example, not a live model result. " +
    "The example screen has one critical overlap hiding the primary action, " +
    "low-contrast body text, a clipped heading, and touch targets below 44px.",
  issues: [
    { severity: "critical", category: "overlap", location: "bottom-right, over the checkout button",
      problem: "A promotional badge overlaps the primary 'Checkout' button and hides part of its label.",
      fix: "Move the badge above the button or add 16px clearance; keep the primary action fully visible and clickable." },
    { severity: "high", category: "contrast", location: "product description paragraph",
      problem: "Light grey text (#b5b5b5) on white is about 2.0:1 contrast, below WCAG AA 4.5:1.",
      fix: "Darken body text to at least #595959 on white (7.0:1) or #767676 minimum (4.54:1)." },
    { severity: "medium", category: "clipping", location: "page heading, top-left",
      problem: "The heading is truncated mid-word by its fixed-width container.",
      fix: "Let the heading wrap (remove fixed width / white-space: nowrap) or reduce font size on narrow screens." },
    { severity: "medium", category: "touch-target", location: "quantity +/- controls",
      problem: "The +/- buttons render at roughly 24x24px, below the 44x44px recommended target.",
      fix: "Increase hit area to at least 44x44px with padding, keeping the visual glyph centered." },
    { severity: "low", category: "layout", location: "price cards row",
      problem: "Cards have uneven heights and misaligned baselines, making prices hard to compare.",
      fix: "Use a grid with equal row heights and align price baselines; keep 16px gutters consistent." },
  ],
};

let currentImage = null; // {dataUrl, mime, name}
const $ = (id) => document.getElementById(id);

function showError(message) {
  const el = $("error");
  el.textContent = message;
  el.hidden = !message;
}

function setImage(dataUrl, mime, name) {
  currentImage = { dataUrl, mime, name };
  const img = $("preview");
  img.src = dataUrl;
  img.hidden = false;
  showError("");
}

function readFile(file) {
  if (!file || !file.type.startsWith("image/")) {
    showError("Please choose an image file (PNG, JPG, or WebP).");
    return;
  }
  if (file.size > MAX_BYTES) {
    showError("Image is larger than 10 MB — please use a smaller screenshot.");
    return;
  }
  const reader = new FileReader();
  reader.onload = () => setImage(reader.result, file.type, file.name);
  reader.readAsDataURL(file);
}

function parseReport(text) {
  let cleaned = String(text).trim();
  if (cleaned.startsWith("```")) {
    cleaned = cleaned.replace(/^```(?:json)?/i, "").replace(/```$/, "").trim();
  }
  const data = JSON.parse(cleaned);
  if (!data || typeof data.summary !== "string" || !Array.isArray(data.issues)) {
    throw new Error("Model output did not match the report schema.");
  }
  for (const issue of data.issues) {
    issue.severity = String(issue.severity || "").toLowerCase();
    if (!SEVERITIES.includes(issue.severity)) issue.severity = "low";
    issue.category = issue.category || "other";
  }
  data.issues.sort((a, b) => SEVERITIES.indexOf(a.severity) - SEVERITIES.indexOf(b.severity));
  return data;
}

function renderReport(report) {
  $("reportPanel").hidden = false;
  $("sampleBanner").hidden = !report.sample;
  $("summary").textContent = report.summary;
  const counts = Object.fromEntries(SEVERITIES.map((s) => [s, 0]));
  for (const issue of report.issues) counts[issue.severity] += 1;
  $("counts").textContent = "Issues: " +
    SEVERITIES.map((s) => `${counts[s]} ${s}`).join(", ");
  const tbody = $("issues");
  tbody.replaceChildren();
  if (!report.issues.length) {
    const tr = document.createElement("tr");
    const td = document.createElement("td");
    td.colSpan = 5;
    td.textContent = "No issues found.";
    tr.append(td);
    tbody.append(tr);
  }
  for (const issue of report.issues) {
    const tr = document.createElement("tr");
    const cells = [issue.severity, issue.category, issue.location, issue.problem, issue.fix];
    cells.forEach((value, idx) => {
      const td = document.createElement("td");
      td.textContent = value || "";
      if (idx === 0) td.className = `sev sev-${issue.severity}`;
      tr.append(td);
    });
    tbody.append(tr);
  }
  const usage = report.usage
    ? ` · tokens in/out: ${report.usage.prompt_tokens ?? "?"}/${report.usage.completion_tokens ?? "?"}`
    : "";
  $("meta").textContent =
    `Model: ${report.model || MODEL} via Nebius Token Factory (direct call)${usage}`;
  $("reportPanel").scrollIntoView({ behavior: "smooth", block: "start" });
}

async function runLive() {
  showError("");
  if (!currentImage) {
    showError("Add a screenshot first (drop, click, or load the example).");
    return;
  }
  const key = $("apiKey").value.trim();
  if (!key) {
    showError("Live audit needs your Nebius Token Factory API key. " +
      "Without a key nothing is sent and $0 is spent — try the sample audit.");
    return;
  }
  const context = $("context").value.trim();
  const prompt = context ? `${PROMPT}\n\nContext from the developer: ${context}` : PROMPT;
  const btn = $("liveBtn");
  btn.disabled = true;
  btn.textContent = "Auditing…";
  try {
    const resp = await fetch(ENDPOINT, {
      method: "POST",
      headers: { "Authorization": `Bearer ${key}`, "Content-Type": "application/json" },
      body: JSON.stringify({
        model: MODEL,
        temperature: 0.2,
        messages: [{ role: "user", content: [
          { type: "text", text: prompt },
          { type: "image_url", image_url: { url: currentImage.dataUrl } },
        ] }],
      }),
    });
    if (!resp.ok) {
      const detail = await resp.text().catch(() => "");
      throw new Error(`Token Factory answered HTTP ${resp.status}. ${detail.slice(0, 300)}`);
    }
    const data = await resp.json();
    const report = parseReport(data.choices[0].message.content);
    report.sample = false;
    report.model = data.model || MODEL;
    report.usage = data.usage;
    renderReport(report);
  } catch (err) {
    showError(`Live audit failed: ${err.message} ` +
      "If this is a CORS/network block, use the local server instead: " +
      "NEBIUS_API_KEY=… python3 server.py (key stays on your machine).");
  } finally {
    btn.disabled = false;
    btn.textContent = "Run live audit";
  }
}

const drop = $("drop");
drop.addEventListener("click", () => $("file").click());
drop.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") $("file").click(); });
$("file").addEventListener("change", (e) => readFile(e.target.files[0]));
for (const event of ["dragover", "dragenter"]) {
  drop.addEventListener(event, (e) => { e.preventDefault(); drop.classList.add("over"); });
}
for (const event of ["dragleave", "drop"]) {
  drop.addEventListener(event, (e) => { e.preventDefault(); drop.classList.remove("over"); });
}
drop.addEventListener("drop", (e) => readFile(e.dataTransfer.files[0]));
document.addEventListener("paste", (e) => {
  const file = [...(e.clipboardData?.files || [])][0];
  if (file) readFile(file);
});

$("sampleBtn").addEventListener("click", () => { showError(""); renderReport(SAMPLE_REPORT); });
$("exampleBtn").addEventListener("click", async () => {
  try {
    const resp = await fetch("examples/broken-ui.png");
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    const blob = await resp.blob();
    readFile(new File([blob], "broken-ui.png", { type: blob.type || "image/png" }));
  } catch (err) {
    showError(`Could not load the example screenshot: ${err.message}`);
  }
});
$("liveBtn").addEventListener("click", runLive);
