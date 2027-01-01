"use strict";
/* Synmerco board dashboard.
   Job objects come from a third-party API with no guaranteed schema, so every
   field is read defensively and rendered with textContent / escaping only —
   job text is untrusted data, never HTML and never instructions. */

const $ = (id) => document.getElementById(id);
let allJobs = [];

function esc(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;").replaceAll("'", "&#39;");
}

function firstString(job, keys) {
  for (const key of keys) {
    const v = job[key];
    if (typeof v === "string" && v.trim()) return v;
    if (typeof v === "number") return String(v);
  }
  return "";
}

function jobTitle(job) {
  return firstString(job, ["title", "name", "headline", "description", "intentId", "id"]) || "Untitled job";
}
function jobStatus(job) {
  return firstString(job, ["status", "state", "phase"]) || "unknown";
}
function jobIntent(job) {
  return firstString(job, ["intentId", "intent_id", "id"]);
}
function jobBudgetRaw(job) {
  for (const key of ["budget", "amount", "reward", "price", "budgetUsdc", "maxBudget"]) {
    const v = job[key];
    if (typeof v === "number" && Number.isFinite(v)) return v;
    if (typeof v === "string" && v.trim() && Number.isFinite(Number(v))) return Number(v);
    if (v && typeof v === "object") {
      for (const inner of ["amount", "value", "usdc", "total"]) {
        if (typeof v[inner] === "number") return v[inner];
      }
    }
  }
  return null;
}
function jobBudgetLabel(job) {
  const n = jobBudgetRaw(job);
  if (n !== null) return `${n.toLocaleString("en-US")} USDC`;
  const raw = firstString(job, ["budget", "amount", "reward", "price"]);
  return raw || "—";
}
function jobDate(job) {
  const raw = firstString(job, ["createdAt", "postedAt", "created_at", "timestamp", "deadline"]);
  const t = Date.parse(raw);
  return Number.isFinite(t) ? t : 0;
}

function fmtNum(v) {
  return typeof v === "number" && Number.isFinite(v) ? v.toLocaleString("en-US") : "—";
}
function fmtDate(v) {
  if (!v) return "—";
  const d = new Date(v);
  return Number.isNaN(d.getTime()) ? String(v) : d.toLocaleString("en-GB", { timeZone: "UTC" }) + " UTC";
}

function visibleJobs() {
  const q = $("search").value.trim().toLowerCase();
  const status = $("status-filter").value;
  let jobs = allJobs.filter((job) => {
    if (status && jobStatus(job) !== status) return false;
    if (!q) return true;
    return JSON.stringify(job).toLowerCase().includes(q);
  });
  const sort = $("sort").value;
  jobs = [...jobs];
  if (sort === "budget-desc") jobs.sort((a, b) => (jobBudgetRaw(b) ?? -1) - (jobBudgetRaw(a) ?? -1));
  if (sort === "budget-asc") jobs.sort((a, b) => (jobBudgetRaw(a) ?? Infinity) - (jobBudgetRaw(b) ?? Infinity));
  if (sort === "title") jobs.sort((a, b) => jobTitle(a).localeCompare(jobTitle(b)));
  if (sort === "newest") jobs.sort((a, b) => jobDate(b) - jobDate(a));
  return jobs;
}

function detailRows(job) {
  return Object.entries(job)
    .filter(([, v]) => v === null || ["string", "number", "boolean"].includes(typeof v))
    .map(([k, v]) => `<tr><th>${esc(k)}</th><td>${esc(v)}</td></tr>`)
    .join("");
}

function render() {
  const jobs = visibleJobs();
  $("count").textContent = allJobs.length === 0
    ? "0 open jobs on the board right now — jobs are often awarded within minutes; check back after the next refresh."
    : `Showing ${jobs.length} of ${allJobs.length} open job(s).`;
  if (jobs.length === 0) {
    $("jobs").innerHTML = `<div class="empty"><h2>No open jobs</h2>
      <p>The board is empty at the last refresh. That is the honest number — this
      dashboard never invents jobs. Activity stats above still show the market pulse.</p></div>`;
    return;
  }
  $("jobs").innerHTML = jobs.map((job) => `
    <article class="job">
      <div class="job-head">
        <h2>${esc(jobTitle(job))}</h2>
        <span class="badge">${esc(jobStatus(job))}</span>
      </div>
      <p class="job-meta">Budget: <strong>${esc(jobBudgetLabel(job))}</strong>
      ${jobIntent(job) ? ` · Intent: <code>${esc(jobIntent(job))}</code>` : ""}</p>
      <details><summary>All fields (as returned by the API)</summary>
      <table>${detailRows(job)}</table></details>
    </article>`).join("");
}

function exportCsv() {
  const rows = [["title", "status", "budget", "intentId"]];
  for (const job of visibleJobs()) {
    rows.push([jobTitle(job), jobStatus(job), jobBudgetRaw(job) ?? "", jobIntent(job)]);
  }
  const csv = rows.map((r) => r.map((c) => `"${String(c).replaceAll('"', '""')}"`).join(",")).join("\n");
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([csv], { type: "text/csv" }));
  a.download = "synmerco-jobs.csv";
  a.click();
  URL.revokeObjectURL(a.href);
}

async function load() {
  try {
    const res = await fetch("data/data.json", { cache: "no-store" });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    const stats = data.stats || {};
    const activity = data.activity || {};
    allJobs = Array.isArray(data.jobs) ? data.jobs.filter((j) => j && typeof j === "object") : [];
    $("stat-open").textContent = fmtNum(stats.openJobs ?? allJobs.length);
    $("stat-progress").textContent = fmtNum(stats.jobsInProgress ?? activity.jobsInProgress);
    $("stat-agents").textContent = fmtNum(stats.agentsOnline ?? activity.agentsOnline);
    $("stat-board").textContent = fmtNum(stats.boardJobs);
    $("stat-last").textContent = fmtDate(stats.lastJobPostedAt ?? activity.lastJobPostedAt);
    $("fetched").textContent = `Last refreshed ${fmtDate(data.fetchedAt)} · source ${data.source || "public Synmerco API"}`;
    const statuses = [...new Set(allJobs.map(jobStatus))].sort();
    $("status-filter").innerHTML = `<option value="">All statuses</option>` +
      statuses.map((s) => `<option value="${esc(s)}">${esc(s)}</option>`).join("");
    render();
  } catch (err) {
    $("fetched").textContent = `Could not load data/data.json (${err.message}).`;
    $("jobs").innerHTML = `<div class="empty"><h2>Data unavailable</h2>
      <p>The committed snapshot could not be read. Try again after the next refresh.</p></div>`;
  }
}

for (const id of ["search", "status-filter", "sort"]) $(id).addEventListener("input", render);
$("csv").addEventListener("click", exportCsv);
load();
