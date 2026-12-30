"use strict";
// Optional UI check. Run with playwright-core and CHROMIUM pointing to a local browser.
const {chromium} = require("playwright-core");
const assert = require("node:assert/strict");
const {readFileSync} = require("node:fs");
const {join,resolve} = require("node:path");
const {pathToFileURL} = require("node:url");

const root = resolve(__dirname, "..");
const url = pathToFileURL(join(root,"directory.html")).href;
const examples = JSON.parse(readFileSync(join(root,"evidence/examples.json"))).projects;
const {tables,rounding,attention} = JSON.parse(readFileSync(join(root,"evidence/gallery.json")));
const certificates = JSON.parse(readFileSync(join(root,"evidence/certificates.json"))).projects;
const profiles = JSON.parse(readFileSync(join(root,"evidence/profiles.json"))).profiles;
const names = examples.map(e => e.name);
const visible = page => page.locator(".project").evaluateAll(rows => rows.map(el => el.dataset.name));

async function layouts(page) {
  for (const width of [1400,1280,960,768,430,390,320]) {
    await page.setViewportSize({width,height:950});
    await page.goto(url);
    await page.locator(".project[data-name=lean-seq-packing] summary").press("Enter");
    for (const lang of ["zh-Hans", "en"]) {
      assert.equal(await page.locator("html").getAttribute("lang"),lang);
      assert.equal(await page.locator(".project[open]").count(),1);
      assert.equal(await page.locator("#steps button").count(),12);
      const lines=await page.locator("#steps button").evaluateAll(buttons=>{
        const rows=new Map();
        for (const b of buttons) {
          if (b.scrollWidth>b.clientWidth+1)throw new Error("overflow "+b.textContent);
          rows.set(b.offsetTop,(rows.get(b.offsetTop)||0)+1);
        }
        return Array.from(rows.values()).join("+");
      });
      assert.ok(["6+6","4+4+4"].includes(lines),[width,lang,lines].join(", "));
      for (let tab=0;tab<12;tab++) {
        await page.locator("#steps button").nth(tab).click();
        const overflow = await page.evaluate(() =>
          [...document.querySelectorAll("html, .top, .hero, .bar, .search, .topics, .project, summary, .body, .snippet, .explore, #plot, .panelbottom")]
            .filter(el => el.scrollWidth > el.clientWidth+1).map(el => el.id || el.className || el.tagName));
        assert.deepEqual(overflow,[],[width,lang,tab].join(", "));
      }
      await page.click("#language");
    }
  }
}

async function links(page) {
  await page.goto(url+"?lang=en");
  assert.deepEqual((await visible(page)).sort(),names.slice().sort());
  const rows = await page.evaluate(() => [...document.querySelectorAll(".project")].map(d => ({
    name:d.dataset.name, proofs:[...d.querySelectorAll("a.proof")].map(el=>el.href),
    examples:[...d.querySelectorAll(".files a:last-child")].map(el=>el.href), repo:d.querySelector(".meta a").href,
    codes:[...d.querySelectorAll("code")].map(el=>el.textContent),
    extra:[...d.querySelectorAll(".profile")].map(block => ({
      label:block.dataset.profile, rule:block.querySelector(".profile-rule").href,
      inputs:[...block.querySelectorAll(".profile-input")].map(i => i.href),
      control:block.querySelector(".refutation").textContent,
      types:block.querySelector(".types").textContent
    })),
    rule:d.querySelector(".rule").href, claims:d.querySelector(".types").textContent,
    inputs:[...d.querySelectorAll(".input")].map(el=>el.href),
    bad:[...d.querySelectorAll(".badlink")].map(el=>el.href)
  })));
  for (const row of rows) {
    const entry = examples.find(e => e.name === row.name);
    const origin = "https://github.com/shencebebetterme/" + row.name;
    const blob = origin + "/blob/" + entry.revision + "/";
    assert.equal(row.repo,origin + "/tree/" + entry.revision);
    const runs = entry.integration ? [entry.integration,entry] : [entry];
    assert.deepEqual(row.proofs,runs.map(e=>blob + e.proof + "#L" + e.line));
    assert.deepEqual(row.examples,runs.map(e=>blob + e.example));
    const cert = certificates.find(e=>e.name===row.name);
    const dep = cert.dependency;
    assert.equal(row.rule,blob + dep.file + "#L" + dep.line);
    assert.deepEqual(row.inputs, cert.inputs.map(i=>blob+i.path));
    assert.ok(row.claims.includes(dep.ruleType) && row.claims.includes(dep.witnessType) && row.claims.includes(dep.resultType));
    const extras = profiles.filter(entry=>entry.project===row.name);
    assert.deepEqual(row.extra.map(e=>e.label), extras.map(e=>e.label));
    row.extra.forEach((entry,i) => {
      const r = extras[i];
      assert.match(entry.control, /^Refutes both the check and the result · .+\.$/u);
      const dep = r.dependency;
      assert.equal(entry.rule,blob+dep.file+"#L"+dep.line);
      assert.ok(entry.types.includes(dep.ruleType) && entry.types.includes(dep.resultType) && entry.types.includes(dep.witnessType));
      const inputs = r.inputs.map(i=>i.path).concat(r.rejection?[r.rejection.path]:[]);
      if (r.pair) inputs.push(r.pair.inputs[0].path, r.pair.fault.path);
      assert.deepEqual(entry.inputs.sort(), inputs.map(path=>blob+path).sort());
    });
    assert.deepEqual(row.codes,runs.flatMap(e=>e.counterexample ?
      [e.command, e.counterexample.command] : [e.command]).concat(cert.commands,
        extras.flatMap(e=>e.pair ? [e.commands,e.pair.commands,e.pair.fault.commands] : [e.commands])));
    assert.deepEqual(row.bad,runs.flatMap(e=>e.counterexample ? [blob + e.counterexample.example] : []));
  }
  await page.click("#lab");
  assert.equal(await page.locator("html").getAttribute("lang"),"en");
  await page.click("#directory");
  assert.equal(page.url(),url+"?lang=en");
}

async function browse(page) {
  await page.fill("#search","ERC7683");
  assert.deepEqual(await visible(page),["lean-erc7683"]);
  await page.click("summary");
  await page.click("#language");
  assert.equal(await page.locator(".project[open]").count(),1);
  await page.evaluate(() => Object.defineProperty(navigator, "clipboard", {
    configurable:true, value:{writeText: async s => {window.lastCommand=s;}}
  }));
  await page.locator(".cert > :not(.profile) .copy").click();
  assert.equal(await page.evaluate(() => window.lastCommand),
    certificates.find(e=>e.name==="lean-erc7683").commands);
  await page.locator(".cert > .claim-toggle").press("Enter");
  assert.equal(await page.locator(".cert > .types").isVisible(), true);
  assert.equal(await page.locator(".cert > .claim-toggle").getAttribute("aria-expanded"), "true");
  await page.locator(".copy").nth(1).click();
  assert.equal(await page.evaluate(() => window.lastCommand), "lake exe intents examples/wrong-recipient.json");
  for (const word of ["Trace.restored_exact","采集和策略选择","adapter_config.json"]) {
    await page.fill("#search",word);
    assert.deepEqual(await visible(page),[{"Trace.restored_exact":"lean-moe-routing",
      "采集和策略选择":"lean-microscaling","adapter_config.json":"lean-lora"}[word]]);
  }
  for (const entry of profiles) {
    await page.fill("#search",entry.dependency.rule);
    const detail = page.locator(".project[data-name=" + entry.project + "]");
    if (!await detail.evaluate(d=>d.open)) await detail.locator("summary").click();
    const section = detail.locator("[data-profile=" + entry.label + "]");
    await section.locator("button.claim-toggle").click();
    assert.equal(await section.locator(".profile-info").isVisible(),true);
    assert.equal(await section.locator(".limits").count(),entry.pair?1:0);
    if(entry.pair)assert.match(await section.locator(".limits").textContent(),/。$/u);
    const reason = await section.locator(".refutation").textContent();
    assert.match(reason, /^同时推翻验收条件和结论 · .+。$/u);
    if (entry.label==="MiniCollectives") assert.ok(reason.includes("保持最终和不变"));
    const commands = entry.pair ? [entry.commands,entry.pair.commands,entry.pair.fault.commands] : [entry.commands];
    assert.equal(await section.locator(".copy").count(),commands.length);
    for (const [n,cmd] of commands.entries()) {
      await section.locator(".copy").nth(n).click();
      assert.equal(await page.evaluate(() => window.lastCommand),cmd);
    }
  }
  for (const text of ["same final sums", "保持最终和不变"]) {
    await page.fill("#search", text);
    assert.deepEqual(await visible(page), ["lean-ai-labs"]);
  }
  await page.fill("#search","PACKING normalized");
  assert.deepEqual(await visible(page),["lean-seq-packing"]);
  await page.fill("#search","移位");
  assert.ok((await visible(page)).includes("lean-seq-packing"));
  await page.fill("#search","<img onerror=bad>");
  assert.equal(await page.locator("img").count(),0);
  await page.click("#clear");
  await page.locator("[data-key=recent]").click();
  const pins = JSON.parse(readFileSync(join(root,"projects.json"))).projects;
  assert.deepEqual((await visible(page)).sort(),pins.filter(p=>p.group!=="existing").map(p=>p.name).sort());
  await page.selectOption("#route","finetune");
  assert.deepEqual(await visible(page),["lean-seq-packing","lean-lora","lean-resharding"]);
  await page.locator("[data-key=web3]").click();
  assert.equal(await page.inputValue("#route"),"");
  assert.ok((await visible(page)).includes("lean-erc-vaults"));
  const data = await page.evaluate(() => JSON.parse(document.querySelector("#data").textContent));
  for (const [key,route] of Object.entries(data.routes)) {
    await page.selectOption("#route",key);
    assert.deepEqual(await visible(page),route.projects);
  }
}

async function experiments(page) {
  await page.goto(url+"?lang=en");
  const settlement = JSON.parse(readFileSync(join(root,"evidence/settlement.json"))).cases;
  const orders = await page.evaluate(() => Object.entries(JSON.parse(document.querySelector("#data").textContent).settlement));
  assert.deepEqual(Object.fromEntries(orders),settlement);
  assert.equal(orders.length,17);
  const tablesToInspect=[tables.training,tables.quantized,tables.attention,tables.calls,orders];
  const proof = name => {
    const item=examples.find(entry => entry.name===name);
    const base="https://github.com/shencebebetterme/" + name + "/blob/" + item.revision + "/";
    return name==="lean-quantization" ? base + rounding.path + "#L" + rounding.line :
      name==="lean-stablehlo" ? base + attention.path + "#L" + attention.line :
      base + item.proof + "#L" + item.line;
  };
  const targets=[
    "https://github.com/shencebebetterme/LeanFactory/blob/main/examples/TrainingCase.lean",
    proof("lean-quantization"),proof("lean-stablehlo"),proof("lean-wallet-calls"),
    "https://github.com/shencebebetterme/LeanFactory/blob/main/examples/SettlementLink.lean"
  ];
  for (let i=0;i<tablesToInspect.length;i++) {
    await page.locator("#steps button").nth(i).click();
    assert.equal(await page.locator("#case-link").getAttribute("href"),targets[i]);
    const rows = await page.evaluate(() => {
      const slider = document.querySelector("#value");
      const rows=[];
      for (let n=Number(slider.min); n<=Number(slider.max); n++) {
        slider.value = n;
        slider.dispatchEvent(new Event("input"));
        const selected=document.querySelector(".cursor");
        rows.push([Number(document.querySelector("#out").value),document.querySelector("#result").innerText,
          [...selected.parentElement.children].indexOf(selected),selected.classList.contains("diff")]);
      }
      return rows;
    });
    assert.equal(rows.length,tablesToInspect[i].length);
    for (const [j,[x,text,current,diff]] of rows.entries()) {
      const d=tablesToInspect[i][j];
      assert.equal(x,j+(i===1?-128:0));
      assert.equal(current,j);
      if (i===4) {
        const [name,obs]=d;
        assert.ok(text.endsWith(obs.match ? " · Call " + obs.match.call : " · No link"),name);
        assert.equal(diff,!obs.match && obs.accepted && obs.confirmed,name);
        assert.ok(!text.includes("undefined"));
        continue;
      }
      const expected = [
        () => "Position " + d.position + "  ·  Correct " + d.good + "  /  Shifted " + d.shifted,
        () => "ONNX ties to even " + d[0] + "  /  TOSA ties up " + d[1],
        () => "Grouped → KV " + d[0] + "  /  Tiled → KV " + d[1],
        () => "Call " + j + " → transaction index " + d
      ];
      assert.equal(text, expected[i]());
      assert.equal(diff, i===0 ? d.good!==d.shifted : i===3 ? false : d[0]!==d[1]);
    }
    await page.locator("#plot span").first().click();
    await page.locator("#value").press("ArrowRight");
    assert.equal(await page.inputValue("#value"),i===1?"-127":"1");
  }
}

async function implementations(page) {
  const {training, wallet} = JSON.parse(readFileSync(join(root, "evidence/implementation.json")));
  const points = training.supervised;
  const scale = Math.max(...points.flatMap(p => [p.expected, p.other]));
  for (const lang of ["zh", "en"]) {
    await page.goto(url+"?lang="+lang);
    assert.equal(await page.locator("#steps button[aria-pressed=true]").textContent(),"Llama");
    assert.equal(await page.locator("#plot span").count(),points.length);
    assert.ok((await page.getAttribute("#case-link","href")).endsWith("examples/ResumeSFT.lean"));
    for (const [i,p] of points.entries()) {
      const cell=page.locator("#plot span").nth(i);
      await cell.click();
      assert.equal(await page.inputValue("#value"),String(i+1));
      const text=await page.innerText("#result");
      assert.ok(text.includes(p.index + " → " + p.target));
      for (const [key,name] of [["expected","A"],["other","B"]]) {
        const height=await cell.locator("."+key).evaluate(el=>parseFloat(el.style.height));
        assert.ok(Math.abs(height-100*p[key]/scale)<0.001);
        assert.ok(text.includes(name+" "+p[key].toFixed(3)));
        assert.ok((await page.innerText("#explain")).includes(training.checkpoints[key].loss.toFixed(3)));
      }
    }
    await page.locator("#steps button").nth(6).click();
    assert.ok((await page.getAttribute("#case-link","href")).endsWith("examples/EvmLink.lean"));
    await page.locator("#value").press("Home");
    for (const key of ["full","short"]) {
      if (key==="short") await page.locator("#value").press("ArrowRight");
      const world=wallet.worlds[key];
      assert.ok((await page.innerText("#result")).includes(world.received+" / "+wallet.units));
      assert.ok((await page.innerText("#explain")).includes(world.block.slice(0,10)));
      assert.equal(await page.locator("#plot .cursor").evaluate(el=>el.classList.contains("group")),
        wallet.cases[key].accepted);
    }
    await page.goto(url+"?lang="+lang+"&case=anvil");
    assert.equal(await page.locator("#steps button[aria-pressed=true]").textContent(),"Anvil");
  }
}

async function handoffs(page) {
  const load = name => JSON.parse(readFileSync(join(root,"evidence",name+".json"))).inputs;
  const scans=load("scan"), forks=load("branch");
  const source=scans.ArrowGood.observation.parents, written=scans.ArrowFault.observation.parents;
  for (const lang of ["zh","en"]) {
    await page.goto(url+"?lang="+lang+"&case=scan");
    assert.ok((await page.getAttribute("#case-link","href")).endsWith("examples/Scan.lean"));
    assert.equal(await page.inputValue("#value"),"4");
    const cells=page.locator("#plot span");
    assert.equal(await cells.count(),source.length);
    for (let index=0;index<source.length;index++) {
      const cell=cells.nth(index);
      await cell.click();
      assert.equal(await page.inputValue("#value"),String(index));
      assert.equal(await cell.innerText(),String(source[index]));
      assert.equal(await cell.evaluate(n=>n.classList.contains("diff")),source[index]!==written[index]);
      const text=await page.innerText("#result");
      assert.ok(text.includes(" "+source[index]+" →")&&text.endsWith(" "+written[index]));
    }
    await page.goto(url+"?lang="+lang+"&case=branch");
    assert.ok((await page.getAttribute("#case-link","href")).endsWith("examples/Branch.lean"));
    assert.equal(await page.inputValue("#value"),"3");
    assert.equal(await cells.count(),5);
    await page.locator("#value").press("Home");
    const rows=[["Same","SameAfter"],["Price","PriceAfter"],["Wrong","WrongAfter"],["Same","Stale"],["Same","Short"]];
    for (const [i,[head,range]] of rows.entries()) {
      const w=forks[head+"Wallet"].observation,r=forks[range].observation;
      if(i) await page.locator("#value").press("ArrowRight");
      assert.equal(await page.inputValue("#value"),String(i+1));
      const joined=["SameAfter","PriceAfter"].includes(range);
      assert.equal(await page.locator("#plot .cursor").innerText(),[r.valid,w.valid,joined].map(x=>x?"✓":"×").join(""));
      assert.equal(await page.locator("#plot .cursor.group").count(),Number(joined));
      assert.ok((await page.innerText("#result")).endsWith([w.before,w.rollback,w.after].join(" → ")));
      const msg=await page.innerText("#explain");
      if(range==="Short")assert.ok(msg.endsWith(forks.Short.dataBytes[0]+" B ≠ 32 B"));
      else if (!r.valid)assert.ok(msg.endsWith(" "+r.firstDifference));
      else if (!w.valid)assert.ok(msg.includes(w.expected.item+" → "+w.actual.item)&&msg.endsWith(" "+w.actual.units));
      else assert.ok(msg.endsWith(w.originalsFound+" / "+w.slots));
    }
  }
}

async function industrialCases(page) {
  const facts=JSON.parse(readFileSync(join(root,"evidence/recompute.json")));
  const credit=JSON.parse(readFileSync(join(root,"examples/forwarding/records/comparison.json")));
  const cases=[
    ["sync","Sync",5,0,"Rollout.lean"],
    ["iceberg","Iceberg",3,1,"Iceberg.lean"],
    ["credit","Credit",4,1,"Credit.lean"]
  ];
  for(const [slug,label,n,min,proof] of cases) {
    await page.goto(url+"?lang=en&case="+slug);
    assert.equal(await page.locator("#steps [aria-pressed=true]").textContent(),label);
    assert.ok((await page.locator("#case-link").getAttribute("href")).includes(proof));
    assert.ok((await page.locator("#joint").getAttribute("href")).endsWith("/examples/industrial.md"));
    const cells=page.locator("#plot span");
    assert.equal(await cells.count(),n);
    for (let i=0;i<n;i++) {
      await cells.nth(i).click();
      const summary=await page.locator("#value").getAttribute("aria-valuetext");
      assert.equal(await page.inputValue("#value"),String(i+min));
      assert.equal(await page.locator("#plot span.cursor").count(),1);
      assert.ok((await cells.nth(i).getAttribute("class")).includes("cursor"));
      const changed=(await cells.nth(i).getAttribute("class")).includes("diff");
      if (slug==="sync"){
        const row=facts["weight-sync"].facts.runs[2];
        const error=row.differences.find(r=>r.version===row.tokens[i]);
        assert.equal(changed,!!error);
        assert.ok(summary.includes("v"+row.tokens[i]));
        if(error)assert.ok(summary.includes(error.expected+" → "+error.received));
      }else if(slug==="iceberg"){
        const run=facts.iceberg.facts.runs[i];
        assert.ok(summary.includes("Positions "+run.page.map(x=>x[1]).join(", ")));
        assert.ok(summary.includes("Amounts "+run.amounts.join(", ")));
        assert.equal(changed,run.resurrected.length>0);
      }else{
        const row=credit.bad.mismatches[i%2];
        assert.equal(changed,i>=2);
        assert.ok(summary.includes("Order "+row.order));
        assert.ok(summary.includes("Expected "+row.expectedPayer.slice(0,6)));
        assert.ok(summary.includes("Paid by "+(changed?row.actualPayer:row.expectedPayer).slice(0,6)));
      }
    }
    await page.click("#language");
    assert.ok((await page.locator("#joint").getAttribute("href")).endsWith("/examples/industrial.zh-CN.md"));
    assert.equal(await page.inputValue("#value"),String(n+min-1));
  }
}

async function main() {
  const b=await chromium.launch({executablePath:process.env.CHROMIUM});
  try {
    const page=await b.newPage({offline:true});
    const issues=[];
    page.on("pageerror", e=>issues.push(e.message));
    page.on("request", req=>{if(!req.url().startsWith("file:")) issues.push(req.url());});
    page.on("console", msg=>{if(msg.type()==="error") issues.push(msg.text());});
    await layouts(page);
    await page.setViewportSize({width:1280,height:925});
    await links(page);
    await browse(page);
    await experiments(page);
    await implementations(page);
    await handoffs(page);
    await industrialCases(page);
    if (process.argv.includes("--previews")) {
      await page.setViewportSize({width:1180,height:900});
      for (const lang of ["zh","en"]) {
        await page.goto(url+"?lang="+lang);
        const {y,height}=await page.locator(".hero").boundingBox();
        await page.screenshot({clip:{x:0,y,width:1180,height},path:join(root,"directory/preview-"+lang+".png")});
      }
    }
    assert.deepEqual(issues,[]);
    console.log("Verified 7 viewport widths, both languages, all project links, filters, copy, keyboard and 330 observations offline.");
  } finally {await b.close();}
}
main().catch(error=>{console.error(error); process.exitCode=1;});
