"use strict";
// Optional. Use playwright-core and a locally installed Chromium. No network is needed.
const { chromium } = require("playwright-core");
const { execFileSync, spawnSync } = require("node:child_process");
const { mkdtempSync, readFileSync, rmSync, writeFileSync } = require("node:fs");
const { tmpdir } = require("node:os");
const { resolve, join } = require("node:path");
const { pathToFileURL } = require("node:url");
const assert = require("node:assert/strict");

const root = resolve(__dirname, "..");
const address = pathToFileURL(join(root, "index.html")).href;
const snapshot = JSON.parse(readFileSync(join(root, "evidence/handoff.json"), "utf8"));
const cases = snapshot.rows;

async function verify(page, width) {
  await page.setViewportSize({ width, height: 860 });
  await page.goto(address + (width === 320 ? "?lang=en" : ""));
  for (let i = 0; i < cases.length; i++) {
    const r = cases[i];
    await page.click("#btn-" + i);
    const actual = await page.evaluate(() => {
      const all = selector => Array.from(document.querySelectorAll(selector));
      return {
        chosen: all(".head b").map(x => Number(x.innerText.slice(1))),
        scores: all(".bar b").map(x => Number(x.innerText.replaceAll(",", ""))),
        ticks: all(".value strong").map(x => Number(x.innerText.replace("−", "-")) * 32),
        inputs: all("input[type=number]").map(x => x.valueAsNumber),
        overflow: all("html, .path, .value, .control, .head, .bar, .presets").filter(
          x => x.scrollWidth > x.clientWidth+1).map(x => x.className || x.tagName)
      };
    });
    assert.deepEqual(actual.chosen, [r.reference_expert, r.paired_expert, r.reference_expert]);
    assert.deepEqual(actual.scores, [...r.wide, ...r.paired, ...r.fixed]);
    assert.deepEqual(actual.ticks, r.outputs_x32);
    assert.deepEqual(actual.inputs, r.input);
    assert.deepEqual(actual.overflow, [], "overflow at " + width + ", case " + i);
    await page.click("#language");
    assert.equal(await page.inputValue("#n-d"), String(r.input[3]));
  }
  await page.click("#btn-0");
  await page.locator("#r-c").press("ArrowRight");
  assert.equal(await page.inputValue("#n-c"), "128");
  assert.equal(await page.innerText(".p1 .head b"), "E1");
  for (const [raw, want] of [["-1","0"],["999","255"],["12.2","12"],["","12"]]) {
    await page.fill("#n-c", raw);
    await page.locator("#n-c").press("Enter");
    assert.equal(await page.inputValue("#n-c"), want);
    assert.equal(await page.inputValue("#r-c"), want);
  }
}

async function download(page, path, expected) {
  const ready = page.waitForEvent("download");
  await page.click("#save");
  const file = await ready;
  assert.equal(file.suggestedFilename(), "RouterCase.lean");
  await file.saveAs(path);
  const source = readFileSync(path, "utf8");
  assert.ok(source.includes("def input : Row := ⟨" + expected.join(", ") + "⟩"));
  const output = execFileSync("lean", ["-DwarningAsError=true", path], {cwd:root, encoding:"utf8"});
  assert.match(output, /RouterCase\.verdict/);
  assert.doesNotMatch(output, /sorryAx/);
  return source;
}

async function main() {
  const folder = mkdtempSync(join(tmpdir(), "leanfactory-ui-"));
  const browser = await chromium.launch({ executablePath:process.env.CHROMIUM });
  try {
    const page = await browser.newPage({offline:true, acceptDownloads:true});
    const issues = [];
    page.on("pageerror", e => issues.push(e.message));
    page.on("request", req => { if(!req.url().startsWith("file:")) issues.push(req.url()); });
    page.on("console", msg => { if(msg.type() === "error") issues.push(msg.text()); });
    for (const width of [1280, 960, 768, 390, 320]) await verify(page, width);
    const stats = await page.evaluate(() => {
      let count = 0;
      let mismatches = 0;
      for(let s=0; s<=510; ++s) {
        const a = Math.min(255,s);
        const pairs = Math.min(s+1, 511-s);
        for(let c=0;c<=255;++c) for(const d of [0, 1, 255]) {
          const v = compute([a,s-a,c,d]);
          const flipped = v.chosen[0] !== v.chosen[1];
          const inSet = (s===509 && c>=192) || (s===510 && c>=128);
          if (flipped !== inSet || v.chosen[0] !== v.chosen[2] || v.high + v.low !== v.base)
            throw Error("Unexpected winner at " + [s,c,d]);
          count++;
          if (d === 0 && flipped) mismatches += 256 * pairs;
        }
      }
      return [count, mismatches];
    });
    assert.deepEqual(stats, [511*256*3, 65536]);
    await page.click("#btn-1");
    const one = await download(page, join(folder,"Flip.lean"), cases[1].input);
    await page.click("#btn-4");
    await page.fill("#n-d", "231");
    await download(page, join(folder,"NoFlip.lean"), [0,0,1,231]);
    const bad = join(folder,"Wrong.lean");
    writeFileSync(bad, one.replace("paired input = 1", "paired input = 0"));
    const reject = spawnSync("lean", ["-DwarningAsError=true", bad], {cwd:root, encoding:"utf8"});
    assert.equal(reject.status, 1);
    assert.match(reject.stdout, /failed|false/i);
    assert.deepEqual(issues, []);
    console.log("Checked 5 viewports, both languages, " + stats[0] +
      " score cases and 2 Lean downloads. A modified winner was rejected.");
  } finally {
    await browser.close();
    rmSync(folder, {recursive:true,force:true});
  }
}
main().catch(e => { console.error(e); process.exitCode=1; });
