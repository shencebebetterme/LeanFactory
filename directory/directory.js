"use strict";
// All displayed observations come from the pinned proof and implementation replays.
const $ = id => document.getElementById(id);
const data = JSON.parse($("data").textContent);
const projects = data.projects;
const project = name => projects.find(p => p.name === name);
const params = new URLSearchParams(location.search);
const ui = {
  en: params.get("lang") === "en",
  topic: "all", route: "", text: "",
  active: new Map([["anvil",6],["scan",7],["branch",8],["sync",9],["iceberg",10],["credit",11]]).get(params.get("case")) ?? 5,
  selected: new Set()
};
const t = (en, zh) => ui.en ? en : zh;
const lang = () => ui.en ? "en" : "zh";
const pick = pair => pair[ui.en ? 0 : 1];
const all = query => Array.from(document.querySelectorAll(query));
const node = (tag, cls, text) => {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  if (text != null) n.textContent = text;
  return n;
};
const link = (text, href, cls) => {
  const n = node("a", cls, text);
  n.href = href;
  return n;
};
const button = (text, cls, handler) => {
  const b = node("button", cls, text);
  b.type = "button";
  b.addEventListener("click", handler);
  return b;
};

const tables = data.tables;
const orderLabels = {
  delivery:["Delivery","正常交付"], "implicit-zero":["Omitted value","省略原生币金额"],
  uppercase:["Uppercase bytes","大写十六进制"], "different-receipt":["Call moved","移到另一笔交易"],
  "same-receipt-twice":["Twice in one receipt","同笔交易重复调用"],
  "different-receipts-twice":["Twice across receipts","两笔交易重复调用"],
  sender:["Other sender","发送者不同"], chain:["Other chain","链不同"], target:["Other target","合约地址不同"],
  "native-value":["Nonzero value","附带原生币"], "missing-data":["No calldata","缺少调用数据"],
  pending:["Pending","等待确认"], "reversed-receipts":["Receipts reversed","回执反序"],
  "wrong-recipient":["Wrong payee","付给错误地址"], "double-refund":["Refund twice","重复退款"],
  expired:["Expired","过期退款"], aborted:["Aborted","中止退款"]
};
const {tokens, losses, worlds, units} = data.recordings;
const scale = Math.max(...tokens.flatMap(point => [point.expected,point.other]));
const forkLabels = {
  reincluded:["Re-included", "重新入块"], repriced:["Higher gas limit", "提高 gas 上限"],
  redirected:["Redirected", "改写请求"], stale:["Stale response", "合成旧响应"],
  short:["Short payload", "合成短载荷"]
};
const verdict = pass => pass ? "✓" : "×";
const joined = d => d.logs.valid && d.wallet.valid && d.widths.every(n => n === 32);
const cases = [
  {
    name: ["Copy", "复制"], title: ["A copied column passes the first test", "复制错了一列，首个输入却通过了测试"],
    min: 0, initial: 1, label: ["Token index", "词元序号"], domain: tables.training,
    key: row => row.good !== row.shifted ? "diff" : "",
    format: d => t("Position " + d.position + "  ·  Correct " + d.good + "  /  Shifted " + d.shifted,
                         "位置 " + d.position + "  ·  正确 " + d.good + "  /  错列 " + d.shifted),
    mark: d => d.prefix.at(-1), description: d => d.target === -100 ?
      t("Loss masked at the sample boundary", "样本末尾，损失已屏蔽") :
      t("Next token " + d.target + " · First projection output", "目标 " + d.target + " · 投影的第一个输出"),
    proof: data.base + "/blob/main/examples/TrainingCase.lean"
  },
  {
    name: ["INT8", "INT8"], title: ["Which bytes round differently at ½?", "乘以 ½ 后，哪些字节的舍入结果不同？"],
    min: -128, initial: 1, label: ["Byte", "字节"], domain: tables.quantized,
    key: ([a,b]) => a !== b ? "diff" : "",
    format: ([a,b]) => t("ONNX ties to even " + a + "  /  TOSA ties up " + b,
                         "ONNX 半值取偶 " + a + "  /  TOSA 半值向上 " + b),
    description: () => t("64 differences · Zero points both 0", "64 处分歧 · 两个零点均为 0"),
    proof: tables.roundingUrl
  },
  {
    name: ["GQA", "GQA"], title: ["Same shape, different attention heads", "形状相同，注意力读到的头却不同"],
    min: 0, initial: 1, label: ["Query", "查询头"], domain: tables.attention,
    key: ([a,b]) => a !== b ? "diff" : "",
    format: ([a,b]) => t("Grouped → KV " + a + "  /  Tiled → KV " + b, "分组 → KV " + a + "  /  平铺 → KV " + b),
    mark: (d, i) => i, description: () => t("6 of 14 queries read another KV head", "14 个查询头中有 6 个取错 KV 头"),
    proof: tables.attentionUrl
  },
  {
    name: ["Wallet", "钱包"], title: ["Three calls, only two receipts", "三次调用，为什么只有两份回执？"],
    min: 0, initial: 1, label: ["Call", "调用"], domain: tables.calls,
    key: row => row === tables.calls[0] ? "group" : "",
    format: (d,i) => t("Call " + i + " → transaction index " + d, "调用 " + i + " → 区块内交易序号 " + d),
    mark: (d,i) => t("Call ", "调用 ") + i, description: () => t("Calls 0 and 1 share a journal entry", "外部日志将调用 0 和 1 归入同一交易"),
    legend: ["Teal · Same transaction", "青色 · 同一交易"],
    proof: project("lean-wallet-calls").proofUrl
  },
  {
    name: ["Orders", "订单"], title: ["Which wallet call delivered the order?", "钱包里的哪次调用对应这份订单？"],
    min: 0, initial: 4, label: ["Case", "样例"], domain: Object.entries(data.settlement),
    key: ([,d]) => d.match ? "group" : d.accepted && d.confirmed ? "diff" : "",
    mark: ([,d]) => d.match ? "✓" : "·",
    legend: ["Teal · Linked    /    Yellow · Both pass separately, no link", "青色 · 已匹配　/　黄色 · 两边各自通过，无法关联"],
    format: ([name,d]) => pick(orderLabels[name]) + (d.match ?
      t(" · Call ", " · 调用 ") + d.match.call : t(" · No link"," · 无法关联")),
    description: ([,d]) => t("Wallet " + (d.confirmed ? "✓" : "×") + "  Order " + (d.accepted ? "✓" : "×") +
      "  Candidates " + d.candidates.length, "钱包确认 " + (d.confirmed ? "✓" : "×") +
      "　订单通过 " + (d.accepted ? "✓" : "×") + "　候选 " + d.candidates.length),
    proof: data.base + "/blob/main/examples/SettlementLink.lean"
  },
  {
    name: ["Llama", "Llama"],
    title: ["Two LoRA heads pass the same probe", "同一探针都通过，换个 LoRA 权重会怎样？"],
    min: 1, initial: 7, label: ["Target", "监督项"], domain: tokens, chart: "pairs",
    key: () => "pair",
    legend: ["Token loss   ·   Teal A, yellow B   ·   Packed Llama on CPU",
             "单项损失　·　青色 A，黄色 B　·　CPU 实测"],
    format: d => t("Token " + d.index + " → " + d.target, "位置 " + d.index + " → " + d.target) +
      "   ·   A " + d.expected.toFixed(3) + "   /   B " + d.other.toFixed(3),
    description: () => t("Mean over 7 targets", "7 个监督项的平均损失") +
      "   ·   A " + losses.expected.toFixed(3) + "   /   B " + losses.other.toFixed(3),
    proof: data.base + "/blob/main/examples/ResumeSFT.lean"
  },
  {
    name: ["Anvil", "Anvil"],
    title: ["Both transactions succeeded. Which paid less?", "两次都成功，哪次没有足额到账？"],
    min: 1, initial: 2, label: ["Run", "执行"], domain: worlds,
    legend: ["Two local chains · Same transaction hash, different gateway code",
             "两条本地链　·　交易哈希相同，网关代码不同"],
    key: d => d.accepted ? "group" : "diff",
    mark: d => d.received + (d.accepted ? "  ✓" : "  ×"),
    format: d => t("Received ", "到账 ") + d.received + " / " + units +
      (d.accepted ? t("  ·  Matched", "  ·  匹配") : t("  ·  Rejected", "  ·  拒绝")),
    description: d => t("Block ", "区块 ") + d.block.slice(0,10) + "…  ·  " +
      t("Allowance left ", "剩余额度 ") + d.remaining,
    proof: data.base + "/blob/main/examples/EvmLink.lean"
  },
  {
    name: ["Arrow", "Arrow"],
    title: ["Which children went to the wrong row?", "哪些子项写到了错误的行？"],
    min: 0, initial: 4, label: ["Child", "子项"], domain: data.joins.children,
    legend: ["Parquet source rows · Yellow marks a changed parent after IPC",
             "数字为 Parquet 源行号　·　黄色表示 IPC 写回时父行改变"],
    key: d => d.parent === d.written ? "group" : "diff",
    mark: d => d.parent,
    format: (d,i) => t("Child " + i + " · Row " + d.parent + " → " + d.written,
                      "子项 " + i + " · 源行 " + d.parent + " → 写入行 " + d.written),
    description: d => d.parent === d.written ?
      t("Parent and payload both agree", "父行和载荷都正确") :
      t("Same payload, wrong parent", "载荷相同，父行错误"),
    proof: data.base + "/blob/main/examples/Scan.lean"
  },
  {
    name: ["Fork", "分叉"], chart: "fork",
    title: ["Did a successful transaction fulfill the request?", "交易成功后，钱包请求兑现了吗？"],
    min: 1, initial: 3, label: ["Run", "记录"], domain: data.joins.runs,
    legend: ["Logs / Wallet / Joint proof · Last two cases are derived",
             "日志 / 钱包 / 联合证明 · 末两项为合成反例"],
    key: d => joined(d) ? "group" : "diff",
    mark: d => [d.logs.valid, d.wallet.valid, joined(d)].map(verdict).join(""),
    format: d => pick(forkLabels[d.name]) + t(" · Total ", " · 总数 ") +
      d.wallet.before + " → " + d.wallet.rollback + " → " + d.wallet.after,
    description: ({wallet:w, logs:l, widths}) => widths.some(n => n !== 32) ?
      t("Same integer, different ABI width ", "数值相同，宽度不同 ") + widths.find(n => n !== 32) + " B ≠ 32 B" :
      !l.valid ?
      t("Old block hash at log ", "旧区块哈希出现在日志 ") + l.firstDifference :
      (!w.valid ? t("Item ", "条目 ") + w.expected.item + " → " + w.actual.item +
        t(" · Units ", " · 数量 ") + w.actual.units :
        t("Original transactions found ", "找回原交易 ") + w.originalsFound + " / " + w.slots),
    proof: data.base + "/blob/main/examples/Branch.lean"
  },
  {
    name: ["Sync", "权重"],
    title: ["Was the new release fully installed?", "版本号更新了，权重全部就位了吗？"],
    min: 0, initial: 4, label: ["Token", "词元"], domain: data.industrial.sync,
    legend: ["Version by token · In yellow, expected → loaded BF16 bits",
             "按采样位置查看版本 · 黄色标出差异，发布值 → 实际加载值"],
    key: d => d.word ? "diff" : "group",
    mark: d => "v"+d.version,
    format: d => d.word ?
      "v"+d.version+" · rank "+d.word.rank+" · "+d.word.part+"["+d.word.row+","+d.word.col+"]  "+
        d.word.expected+" → "+d.word.received :
      "v"+d.version+t(" · Both projections match", " · 两个投影均一致"),
    description: d => t("All "+d.outputs+" test outputs still match", "全部 "+d.outputs+" 项测试输出仍相同"),
    proof: data.base+"/blob/main/examples/Rollout.lean"
  },
  {
    name: ["Iceberg", "湖仓"],
    title: ["Did a deleted row return?", "金额一样，被删的行又回来了吗？"],
    min: 1, initial: 3, label: ["Read", "读取"], domain: data.industrial.lake,
    legend: ["PyIceberg · Filter after scan / push down / push down",
             "PyIceberg · 扫描后过滤 / 下推 / 下推"],
    key: d => d.returned.length ? "diff" : "group",
    mark: (_,i) => ["0.10.0","0.12.0","0.10.0"][i],
    format: d => t("Positions ", "物理位置 ")+d.positions.join(", ")+t("  ·  Amounts ", "  ·  金额 ")+d.amounts.join(", "),
    description: d => d.returned.length ?
      t("Deleted position "+d.returned.join(", ")+" returned", "已删除的位置 "+d.returned.join("、")+" 再次出现") :
      t("Opened "+d.masks+" delete file", "实际打开 "+d.masks+" 个删除文件"),
    proof: project("lean-iceberg").certificate.profiles.find(r=>r.label==="iceberg").proofUrl
  },
  {
    name: ["Credit", "入账"],
    title: ["Both ledgers pass. Who paid each order?", "两套账都通过了，付款人对得上吗？"],
    min: 1, initial: 3, label: ["Entry", "分录"], domain: data.industrial.payments,
    legend: ["Same token · Original registry / swapped IDs", "同一代币 · 前两笔为原登记，后两笔互换订单编号"],
    key: d => d.paidBy===d.expected ? "group" : "diff",
    mark: d => d.order+" "+verdict(d.paidBy===d.expected),
    format: d => t("Order ", "订单 ")+d.order+t("  ·  Credited ", "  ·  入账 ")+d.amount.toLocaleString("en-US"),
    description: d => t("Expected ", "应付方 ")+d.expected.slice(0,6)+"…"+t("  ·  Paid by ", "  ·  实付方 ")+d.paidBy.slice(0,6)+"…",
    proof: data.base+"/blob/main/examples/Credit.lean"
  }
];
const inputs = cases.map(c => c.initial);

function inspect() {
  const c = cases[ui.active];
  const value = inputs[ui.active];
  const index = value - c.min;
  const d = c.domain[index];
  $("out").value = value;
  $("result").textContent = c.format(d, index);
  $("value").setAttribute("aria-valuetext", value + " · " + c.format(d,index) + " · " + c.description(d));
  $("explain").textContent = c.description(d);
  Array.from($("plot").children).forEach((item, i) => item.classList.toggle("cursor", index === i));
}

function renderExperiment() {
  const c = cases[ui.active];
  $("explore-title").textContent = pick(c.title);
  const section = ui.active >= 9 ? "examples/industrial" : "integrations/README";
  $("joint").href = data.base + "/blob/main/" + section + t(".md", ".zh-CN.md");
  $("case-link").textContent = t("Proof ↗", "证明 ↗");
  $("case-link").href = c.proof;
  Array.from($("steps").children).forEach((el,i) => {
    el.textContent = pick(cases[i].name);
    el.setAttribute("aria-pressed", String(i === ui.active));
  });
  $("plot").className = c.domain.length > 32 ? "matrix" : (c.chart || "");
  $("plot").replaceChildren(...c.domain.map((row, i) => {
    const cell = node("span", c.key(row), c.mark?.(row,i));
    if (c.chart === "pairs") {
      for (const key of ["expected","other"]) {
        const bar = node("i", key);
        bar.style.height = (100 * row[key] / scale) + "%";
        cell.append(bar);
      }
    }
    cell.title = pick(c.label) + " " + (i + c.min) + " · " + c.format(row,i);
    cell.onclick = () => {
      inputs[ui.active] = i + c.min;
      $("value").value = i + c.min;
      inspect();
    };
    return cell;
  }));
  $("legend").textContent = c.legend ? pick(c.legend) :
    t("Yellow · Different results", "黄色 · 结果不同");
  $("value").min = c.min;
  $("value").max = c.min + c.domain.length - 1;
  $("value").value = inputs[ui.active];
  $("in-label").textContent = pick(c.label);
  inspect();
}

function commandLine(cmd, status, signal) {
  const pane = node("div", "command");
  const code = node("code", "", cmd);
  const copy = button(t("Copy", "复制"), "copy", async () => {
    try {
      await navigator.clipboard.writeText(cmd);
      copy.textContent = t("Copied", "已复制");
    } catch {
      const range = document.createRange();
      range.selectNodeContents(code);
      const selection = getSelection();
      selection.removeAllRanges();
      selection.addRange(range);
      copy.textContent = t("Selected", "已选中");
    }
    setTimeout(() => { copy.textContent = t("Copy", "复制"); }, 1800);
  });
  const row = node("div", "snippet");
  row.append(code, copy);
  const note = node("p", status ? "denied" : "");
  note.textContent = (status ? t("Expected rejection", "预期拒绝") + " · " : "") +
    t("Exit ", "退出码 ") + status + (signal ? "  ·  " + signal : "");
  pane.append(row, note);
  return pane;
}

function statementsFor(c) {
  return [c.rule + " : " + c.ruleType, c.witness + " : " + c.witnessType,
    c.result + " : " + c.resultType].join("\n\n");
}

function refutationHint(c) {
  return node("p", "hint refutation", t("Refutes both the check and the result · ", "同时推翻验收条件和结论 · ") + c.fault[lang()]);
}

function additionalProfile(entry) {
  const block = node("div", "profile");
  block.dataset.profile = entry.label;
  const info = node("section", "profile-info");
  info.hidden = true;
  info.id = "profile-" + entry.label;
  const toggle = button(entry.label, "claim-toggle", () => {
    info.hidden = !info.hidden;
    toggle.setAttribute("aria-expanded", String(!info.hidden));
  });
  toggle.setAttribute("aria-expanded", "false");
  toggle.setAttribute("aria-controls", info.id);
  const nav = node("div", "inputs");
  nav.append(link(entry.rule + " ↗", entry.proofUrl, "profile-rule"));
  entry.inputs.forEach(i => nav.append(link(i.path + " ↗", i.url, "profile-input")));
  const explanation = node("p", "hint", entry[lang()]);
  const types = node("pre", "types", statementsFor(entry));
  const codes = t("Issue ", "发证 ") + entry.issued + t(" · Verify ", " · 核验 ") + entry.verified;
  info.append(explanation);
  if (entry.pair) info.append(node("p", "hint limits", entry.pair.limits[lang()]));
  info.append(nav, commandLine(entry.commands, 0, codes));
  if (entry.pair) {
    info.append(node("p", "hint", t(
      "The recorded fault refutes both acceptance and the original result. All six swapped proofs exit 2.",
      "实测反例同时推翻验收条件和原结论。六种证书错配都返回 2。")),
      commandLine(entry.pair.peer, 0, t("Independent observation", "另一份实测记录")),
      commandLine(entry.pair.fault, 1, entry.pair.diagnostic));
  }
  info.append(refutationHint(entry), types);
  block.append(toggle, info);
  return block;
}

function details(p) {
  const d = node("details", "project");
  d.dataset.name = p.name;
  const summary = node("summary");
  const title = node("div", "title");
  title.append(node("strong", "", p.name), node("small", "", pick(data.topics[p.topic])));
  if (p.group !== "existing") title.append(node("span", "badge " + p.group, pick(data.groups[p.group])));
  const caption = node("p", "purpose", p[lang()]);
  const more = node("span", "more", t("Open", "展开"));
  const update = () => {
    more.textContent = d.open ? t("Close", "收起") : t("Open", "展开");
    if (d.open) ui.selected.add(p.name);
    else ui.selected.delete(p.name);
  };
  d.open = ui.selected.has(p.name);
  d.ontoggle = () => { if (d.isConnected) update(); };
  update();
  summary.append(title, caption, more);
  const body = node("div", "body");
  const meta = node("div", "meta");
  meta.append(link(t("Project ↗", "中文说明 ↗"), ui.en ? p.url : p.zhUrl),
    link(p.revision.slice(0,9), p.url, "mono"),
    node("span", "", p.modules + t(" modules", " 个模块") + " · " +
    p.theorems.toLocaleString("en-US") + t(" declarations", " 条定理声明")));
  const run = node("div", "run");
  function addExample(item) {
    const nav = node("div", "files");
    nav.append(link(item.theorem + " ↗", item.proofUrl, "proof"),
      link(t("Example ↗", "样例 ↗"), item.exampleUrl));
    run.append(nav, node("p", "hint", t("After lake build at the checked commit",
      "在锁定版本的仓库根目录执行 lake build 后运行")), commandLine(item.command, item.status, item.signal));
    if (item.counter) {
      const c = item.counter;
      run.append(link(t("Counterexample ↗", "反例 ↗"), c.url, "badlink"),
        node("p", "hint", c[lang()]), commandLine(c.command, c.status, c.signal));
    }
  }
  if (p.integration) {
    run.append(node("p", "intro-run", p.integration[lang()]));
    addExample(p.integration);
    run.append(node("p", "also", t("Related proof", "相关证明")));
  }
  addExample(p);
  const c = p.certificate;
  const cert = node("section", "cert");
  const heading = node("p", "also", t("L5 · Verified scope", "L5 · 已验证范围"));
  const paths = node("div", "inputs");
  paths.append(link(c.rule + " ↗", c.proofUrl, "rule"));
  c.inputs.forEach(i => paths.append(link(i.path + " ↗", i.url, "input")));
  paths.append(link(t("Source check ↗", "来源核对 ↗"),
    data.base + "/blob/main/evidence/SOURCES.md", "recapture"));
  const statements = node("pre", "types", statementsFor(c) + "\n\ndef changed := " + c.fault.edit);
  statements.hidden = true;
  statements.id = "claims-" + p.name;
  const toggle = button(t("Compiled statements", "编译后的命题"), "claim-toggle", () => {
    statements.hidden = !statements.hidden;
    toggle.setAttribute("aria-expanded", String(!statements.hidden));
  });
  toggle.setAttribute("aria-expanded", "false");
  toggle.setAttribute("aria-controls", statements.id);
  cert.append(heading, node("p", "hint", c[lang()]), paths, commandLine(c.commands, 0),
    refutationHint(c), toggle, statements);
  if (c.profiles.length) {
    cert.append(node("p", "also", t("Additional replays", "补充复验")));
    c.profiles.forEach(entry => cert.append(additionalProfile(entry)));
  }
  run.append(cert);
  body.append(meta,run);
  d.append(summary,body);
  return d;
}

const normalize = s => s.toLowerCase().normalize("NFKC").replace(/[\s._-]+/gu, "");
function matches(p) {
  const c = p.certificate;
  const extra = c.profiles.flatMap(row => [row.label, row.en, row.zh, row.rule, row.result, row.fault.en, row.fault.zh, row.pair?.diagnostic || "",
    row.pair?.limits.en, row.pair?.limits.zh, ...row.inputs.map(i => i.path)]);
  const text = normalize([...extra,c.rule,c.en,c.zh,c.fault.en,c.fault.zh,c.result,c.record,c.witness,...c.inputs.map(i=>i.path),p.name,p.en,p.zh,p.theorem,p.revision,p.proof,p.example,p.command,
    p.counter?.en,p.counter?.zh,p.counter?.example,p.integration?.theorem,p.integration?.proof,
    p.integration?.en,p.integration?.zh,p.integration?.command,p.integration?.counter?.example,p.topic,...data.topics[p.topic]].join("|"));
  return ui.text.trim().split(/\s+/u).every(word => text.includes(normalize(word)));
}

function renderList() {
  const route = data.routes[ui.route];
  const pool = route ? route.projects.map(project) : projects;
  const visible = pool.filter(p => (ui.topic === "all" || p.topic === ui.topic ||
    (ui.topic === "recent" && p.group !== "existing")) && matches(p));
  const note = $("note");
  note.hidden = !route;
  if (route) note.textContent = route[lang()] + "  ·  " +
    route.projects.map(n => n.replace(/^lean-/, "")).join(" → ");
  $("count").textContent = visible.length + " / " + projects.length;
  $("list").replaceChildren(...visible.map(details));
  $("empty").hidden = visible.length !== 0;
  for (const tab of $("topics").children) tab.setAttribute("aria-pressed", String(tab.dataset.key === ui.topic));
}

function filters() {
  const labels = {all: ["All", "全部"], recent: ["New & extended", "新建和扩展"], ...data.topics};
  labels.implementation = ["Implementation","实现正确性"];
  $("topics").replaceChildren(...Object.entries(labels).map(([k,names]) => {
    const b = button(pick(names), "", () => {
      ui.topic = k;
      ui.route = "";
      $("route").value = "";
      renderList();
    });
    b.dataset.key = k;
    return b;
  }));
  const menu = $("route");
  menu.setAttribute("aria-label", t("Reading route", "阅读路线"));
  menu.replaceChildren(new Option(t("Reading routes", "推荐阅读路线"), ""));
  Object.entries(data.routes).forEach(([key,route]) => menu.add(new Option(route[lang()],key)));
  menu.value = ui.route;
  $("search").placeholder = t("Search a project, standard or theorem", "搜索项目、标准或定理");
  $("search").setAttribute("aria-label",$("search").placeholder);
  renderList();
}

function translate() {
  document.documentElement.lang = ui.en ? "en" : "zh-Hans";
  document.title = t("Project directory", "项目黄页") + " · LeanFactory";
  all("[data-en]").forEach(n => {
    if (!n.dataset.zh) n.dataset.zh = n.textContent;
    n.textContent = n.dataset[lang()];
  });
  $("language").textContent = t("中文", "English");
  $("language").lang = t("zh-Hans","en");
  $("home").href = data.base;
  $("lab").href = t("index.html?lang=en","index.html");
  $("audit").href = data.base + "/tree/main/evidence";
  $("stats").textContent = projects.length + t(" PROJECTS", " 个项目") + "   /   " +
    Object.keys(data.topics).length + t(" TOPICS", " 个主题") + "   /   LEAN " + data.version;
  renderExperiment();
  filters();
}

cases.forEach((c,i) => $("steps").append(button(pick(c.name), "", () => {
  ui.active = i;
  renderExperiment();
})));
$("value").oninput = e => {
  inputs[ui.active] = e.target.valueAsNumber;
  inspect();
};
$("search").oninput = e => {
  ui.text = e.target.value;
  renderList();
};
$("route").onchange = e => {
  ui.route = e.target.value;
  ui.topic = "all";
  ui.text = $("search").value = "";
  renderList();
};
$("language").onclick = () => {
  ui.en = !ui.en;
  translate();
};
$("clear").onclick = () => {
  ui.text = $("search").value = ui.route = $("route").value = "";
  ui.topic = "all";
  renderList();
  $("search").focus();
};
translate();
