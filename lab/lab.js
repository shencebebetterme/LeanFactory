"use strict";
const el = id => document.getElementById(id);
const data = JSON.parse(el("data").textContent);
const names = ["a", "b", "c", "d"];
const labels = [
  ["同分 · 127", "Tie · 127"], ["反超 · 128", "Flip · 128"],
  ["和为 509", "Sum 509"], ["专家 2", "Expert 2"], ["低分平局", "Low tie"]
];
const paths = [["宽位参考","Wide"], ["16 位配对","Paired i16"], ["拆分修复","Repaired"]];
const englishFirst = new URLSearchParams(location.search).get("lang") === "en";
let en = englishFirst;
let bytes = data.rows[1].input.slice();
const t = (zh, english) => en ? english : zh;
const fmt = n => n.toLocaleString("en-US");
const pad = n => Math.min(255, Math.max(0, Math.round(n)));

function compute([a,b,c,d]) {
  const s = a+b;
  const base = 127*s;
  const pair = Math.min(32767, base);
  const high = Math.min(32767, 64*s);
  const low = Math.min(32767, 63*s);
  const scores = [base, pair, high+low].map(x => [x, 64*s+c, d]);
  const chosen = scores.map(row => row.indexOf(Math.max(...row)));
  const values = chosen.map(i => data.responses[i]/32);
  return {s, base, pair, high, low, scores, chosen, values};
}

function proofText(row) {
  const v = compute(row);
  const name = "⟨" + row.join(", ") + "⟩";
  return el("proof").textContent.trimEnd() + "\n\n" + [
    "-- Concrete case selected in the offline Lean Portfolio page.",
    "namespace RouterCase",
    "open Handoff",
    "def input : Row := " + name,
    "theorem scores : wide input = " + v.base + " ∧ clipped input = " + v.pair + " ∧",
    "    second input = " + v.scores[0][1] + " ∧ splitScore input = " + v.base + " := by decide",
    "theorem selected : reference input = " + v.chosen[0] + " ∧ paired input = " + v.chosen[1] + " ∧",
    "    pick (splitScore input) (second input) input.d.val = " + v.chosen[2] + " := by decide",
    "theorem verdict : paired input " + (v.chosen[0] === v.chosen[1] ? "=" : "≠") +
      " reference input := by decide",
    "#print axioms scores",
    "#print axioms selected",
    "#print axioms verdict",
    "end RouterCase", ""
  ].join("\n");
}

function download() {
  const file = new Blob([proofText(bytes)], {type: "text/plain;charset=utf-8"});
  const url = URL.createObjectURL(file);
  const a = document.createElement("a");
  a.href = url;
  a.download = "RouterCase.lean";
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function message(v) {
  const diff = v.scores[1][1] - v.pair;
  if (v.chosen[0] !== v.chosen[1]) {
    return t("E0 被截到 32,767，E1 高出 " + diff + " 分。修复后重新选中 E0。",
             "E0 clips to 32,767. E1 leads by " + diff + ". The repair restores E0.");
  }
  if (v.pair < v.base && diff === 0) {
    return t("配对后 E0 与 E1 同分，E0 的编号更小。把 c 加 1 再看。",
             "The clipped E0 ties E1 and wins by ID. Now increase c by one.");
  }
  if (v.pair < v.base) {
    return t("E0 的分数少了 " + fmt(v.base-v.pair) + "，但仍然最高。修复还原了完整分数。",
             "E0 loses " + fmt(v.base-v.pair) + " points but still wins. The repair recovers the full score.");
  }
  const e = "E" + v.chosen[0];
  return t("没有乘积对发生饱和，三条路径都选中 " + e + "。",
           "No pair saturates. All three paths select " + e + ".");
}

function panel(v, i, max) {
  const chosen = v.chosen[i];
  const bars = v.scores[i].map((score, e) => {
    const active = e === chosen ? " active" : "";
    const size = 100 * score / max;
    return '<div class="bar' + active + '"><div><span>E' + e + '</span><b>' +
      fmt(score) + '</b></div><div class="track"><i style="width:' + size + '%"></i></div></div>';
  }).join("");
  const out = String(v.values[i]).replace("-", "−");
  return '<section class="path p' + i + '"><div class="head"><h3>' + t(...paths[i]) +
    '</h3><b>E' + chosen + '</b></div>' + bars + '<div class="value"><span>' + t("输出","Output") +
    '</span><strong>' + out + '</strong></div></section>';
}

function render() {
  const v = compute(bytes);
  const flip = v.chosen[0] !== v.chosen[1];
  names.forEach((id, i) => {
    const slider = el("r-" + id);
    slider.value = String(bytes[i]);
    slider.style.setProperty("--fill", (bytes[i]/255*100) + "%");
    if (document.activeElement !== el("n-" + id)) el("n-" + id).value = String(bytes[i]);
  });
  data.rows.forEach(({input}, i) => {
    el("btn-" + i).setAttribute("aria-pressed", input.every((x, j) => x === bytes[j]));
  });
  el("total").innerText = v.s;
  el("panels").innerHTML = paths.map((_, i) => panel(v, i, Math.max(1, ...v.scores[0]))).join("");
  el("status").className = flip ? "changed" : "same";
  el("status").textContent = message(v);
  el("high").textContent = fmt(v.high);
  el("low").textContent = fmt(v.low);
  el("full").textContent = fmt(v.high + v.low);
  el("map").style.setProperty("--at", (bytes[2] + 0.5) / 256 * 100 + "%");
  document.querySelectorAll(".band").forEach((x,i) => {
    x.classList.toggle("current", i === Math.max(0, v.s-508));
  });
  el("casecode").textContent = "⟨" + bytes.join(", ") + "⟩  →  " + v.chosen.map(i => "E"+i).join(" · ");
}

function language() {
  el("directory").href = en ? "directory.html?lang=en" : "directory.html";
  document.documentElement.lang = en ? "en" : "zh-Hans";
  for (const item of document.querySelectorAll("[data-en]")) {
    if (!item.dataset.zh) item.dataset.zh = item.textContent;
    item.textContent = en ? item.dataset.en : item.dataset.zh;
  }
  el("language").textContent = en ? "中文" : "English";
  el("language").lang = en ? "zh-Hans" : "en";
  document.title = document.querySelector("h1").textContent + " · Lean Portfolio";
  labels.forEach((names, i) => el("btn-" + i).textContent = t(...names));
  for (const id of names) {
    el("n-" + id).setAttribute("aria-label", t("字节 ", "Byte ") + id);
  }
  render();
}

for (const [i,row] of data.rows.entries()) {
  const btn = document.createElement("button");
  btn.type = "button";
  btn.id = "btn-" + i;
  btn.title = row.input.join(", ");
  btn.addEventListener("click", () => { bytes = row.input.slice(); render(); });
  el("presets").appendChild(btn);
}

for (const [i,id] of names.entries()) {
  const line = document.createElement("div");
  line.className = "control";
  line.innerHTML = '<label for="r-' + id + '">' + id + '</label>' +
    '<input type="range" id="r-' + id + '" min="0" max="255" step="1">' +
    '<input type="number" inputmode="numeric" id="n-' + id + '" min="0" max="255" step="1">';
  el("sliders").appendChild(line);
  for (const input of line.querySelectorAll("input")) {
    input.addEventListener("input", () => {
      if (Number.isFinite(input.valueAsNumber)) { bytes[i] = pad(input.valueAsNumber); render(); }
    });
    input.addEventListener("change", () => { input.value = String(bytes[i]); });
    input.addEventListener("blur", () => { input.value = String(bytes[i]); });
    input.addEventListener("keydown", e => { if (e.key === "Enter") input.blur(); });
  }
}
el("save").addEventListener("click", download);
el("language").addEventListener("click", () => { en = !en; language(); });
language();
