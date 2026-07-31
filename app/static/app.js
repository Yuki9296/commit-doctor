"use strict";

const $ = (id) => document.getElementById(id);

const colorFor = (score) =>
  score >= 80 ? "var(--good)" : score >= 60 ? "var(--accent)"
  : score >= 40 ? "var(--warn)" : "var(--bad)";

/** サンプルボタンを組み立てる。?sample=<id>&auto=1 で自動実行にも対応する */
async function loadSamples() {
  const res = await fetch("/api/samples");
  const { samples } = await res.json();
  const box = $("sample-buttons");
  for (const s of samples) {
    const btn = document.createElement("button");
    btn.textContent = s.label;
    btn.title = s.description;
    btn.addEventListener("click", () => {
      $("log-input").value = s.log;
      setStatus(`サンプル「${s.label}」を読み込みました`);
    });
    box.appendChild(btn);
  }

  const params = new URLSearchParams(location.search);
  const wanted = samples.find((s) => s.id === params.get("sample"));
  if (wanted) {
    $("log-input").value = wanted.log;
    setStatus(`サンプル「${wanted.label}」を読み込みました`);
    if (params.get("auto") === "1") await analyze({ scroll: false });
  }
}

function setStatus(text, isError = false) {
  const el = $("status");
  el.textContent = text;
  el.className = isError ? "status error" : "status";
}

async function analyze(opts = {}) {
  const log = $("log-input").value;
  if (!log.trim()) { setStatus("入力が空です", true); return; }
  setStatus("診断中…");
  let data;
  try {
    const res = await fetch("/api/analyze", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ log }),
    });
    data = await res.json();
  } catch (e) {
    setStatus("通信に失敗しました: " + e.message, true);
    return;
  }
  if (!data.ok) { setStatus(data.error || "診断に失敗しました", true); return; }
  render(data, opts.scroll !== false);
  setStatus(`${data.summary.count} 件を診断しました`);
}

function render(data, scroll = true) {
  const { summary, rule_scores, commits, prescription, weak_points } = data;

  $("grade").textContent = summary.grade;
  $("grade").style.color = colorFor(summary.score);
  $("score").textContent = summary.score;
  $("stat-count").textContent = summary.count;
  $("stat-conv").textContent = summary.conventional_rate + "%";
  $("stat-body").textContent = summary.body_rate + "%";
  const weak = $("stat-weak");
  weak.textContent = weak_points.length ? weak_points.join(" / ") : "目立った弱点なし";
  weak.className = "small";

  const bars = $("rulebars");
  bars.innerHTML = "";
  for (const r of rule_scores) {
    const li = document.createElement("li");
    li.innerHTML =
      `<span>${r.name}<small style="color:var(--muted)"> (重み${r.weight})</small></span>` +
      `<span class="track"><span class="fill"></span></span>` +
      `<span class="val">${r.score}</span>`;
    const fill = li.querySelector(".fill");
    fill.style.width = r.score + "%";
    fill.style.background = colorFor(r.score);
    bars.appendChild(li);
  }

  const tbody = document.querySelector("#commit-table tbody");
  tbody.innerHTML = "";
  commits.forEach((c, i) => {
    const issues = c.rules
      .filter((r) => r.score < 70)
      .map((r) => r.comment)
      .join(" / ") || "指摘なし";
    const tr = document.createElement("tr");
    tr.innerHTML =
      `<td>${i + 1}</td>` +
      `<td><span class="badge ${c.grade}">${c.grade}</span></td>` +
      `<td>${c.score}</td>` +
      `<td class="subject">${escapeHtml(c.subject)}</td>` +
      `<td class="issues">${escapeHtml(issues)}</td>`;
    tbody.appendChild(tr);
  });

  $("worst-subject").textContent = prescription.worst_subject;
  $("worst-score").textContent = prescription.worst_score;
  $("rewrite").textContent = prescription.rewrite;

  $("result-panel").classList.remove("hidden");
  if (scroll) $("result-panel").scrollIntoView({ behavior: "smooth", block: "start" });
}

function escapeHtml(s) {
  return String(s).replace(/[&<>"']/g, (ch) => (
    { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch]
  ));
}

$("analyze-btn").addEventListener("click", analyze);
$("clear-btn").addEventListener("click", () => {
  $("log-input").value = "";
  $("result-panel").classList.add("hidden");
  setStatus("");
});
loadSamples();
