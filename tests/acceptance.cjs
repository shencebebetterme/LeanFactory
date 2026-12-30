// Run against one or more complete report directories. No HTTP server or external resources.
const { chromium } = require("playwright-core")
const assert = require("node:assert/strict")
const { pathToFileURL } = require("node:url")
const path = require("node:path")
const fs = require("node:fs")

const read = (...parts) => JSON.parse(fs.readFileSync(path.resolve(...parts), "utf8"))

async function check(browser, input, width) {
  const url = pathToFileURL(path.resolve(input, "report.html")).href
  const report = read(input, "report.json")
  const page = await browser.newPage({ viewport: { width, height: 840 }, offline: true })
  const errors = []
  page.on("pageerror", error => errors.push(error.message))
  page.on("request", req => { if (req.url() !== url) errors.push(req.url()) })
  await page.goto(url)
  assert.equal(await page.locator("article").count(), report.cases.length)
  assert.equal(await page.locator("li").count(), report.conflicts.length)
  assert.equal(await page.locator("h1").getAttribute("class"), report.status)
  assert.equal(await page.locator("script, iframe, form, img, object").count(), 0)
  for (const link of await page.locator("a").evaluateAll(xs => xs.map(a => a.getAttribute("href")))) {
    if (link.startsWith("#")) {
      assert.equal(await page.locator('[id="' + link.slice(1) + '"]').count(), 1)
    } else {
      const file = path.resolve(input, link)
      assert.ok(file.startsWith(path.resolve(input) + path.sep) && fs.statSync(file).isFile(), link)
    }
  }
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), width)
  for (const row of report.cases) {
    const card = page.locator("#case-" + row.id)
    const details = read(input, "cases", row.id, "result.json").details
    const visible = await card.innerText()
    if (details.scheduler) {
      assert.match(visible, /vLLM V1/)
      if (details.matchedHits.length) assert.match(visible, /Generation/)
    }
    if (details.first && details.first.kind) assert.ok(visible.includes(details.first.kind))
    if (details.comparisons) {
      assert.match(visible, /Logit Δ/)
      for (const comparison of details.comparisons) {
        for (const k of ["output", "reference", "changedLogits"]) {
          assert.ok(visible.includes("[" + comparison[k].join(", ") + "]"))
        }
      }
    }
    if (details.first?.header && details.observers) {
      for (const k of ["primary", "peer"]) {
        const hash = details.first.header[k]?.hash
        if (hash) assert.ok(visible.includes(hash))
      }
    }
    if (details.replicas) {
      assert.match(visible, /Backend reviews/)
      for (const hit of details.conflicts) {
        assert.ok(visible.includes(hit.first.value.slice(0, 16)))
        assert.ok(visible.includes(hit.again.value.slice(0, 16)))
      }
    }
    if (details.local?.merchant?.journal) {
      const diff = details.local.merchant.journal
      for (const item of [diff.extra, diff.missing].filter(Boolean)) {
        for (const k of ["orderId", "blockHash", "txHash", "delta"]) assert.ok(visible.includes(String(item[k])))
      }
    }
    if (row.direction === "iceberg") {
      if (details.batchAudit) {
        assert.equal(details.batchAudit.leanchecker, true)
        assert.match(visible, /Reader coverage/)
        assert.ok(visible.includes(String(details.batchAudit.theorems)))
        const proof = fs.readFileSync(path.join(input, "cases", row.id, details.batchProof), "utf8")
        const statement = { accepted: "everyReader", pending: "missingReader", refuted: "mismatch" }
        assert.ok(proof.includes("theorem " + statement[details.readerStatus] + " "))
        assert.ok(proof.includes("-- batch-sha256 " + details.manifestSHA256))
      }
      if (details.evolution?.nameReuse) {
        assert.ok(visible.includes(details.evolution.nameReuse.path))
        assert.ok(visible.includes(details.evolution.nameReuse.keptName))
      }
      for (const check of details.checks) {
        for (const engine of [check.baseline, check.candidate].filter(Boolean)) {
          if (engine.version) assert.ok(visible.includes(engine.version))
          if (engine.witness) {
            for (const group of ["survivingLocations", "maskedLocations"]) {
              for (const loc of engine.witness[group] || []) assert.ok(visible.includes(loc.path))
            }
          }
        }
      }
    }
    if (row.direction === "credit" && details.entries?.length) assert.match(visible, /Posted/)
    await card.locator("summary").click()
    assert.equal(await card.locator("pre").isVisible(), true)
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), width)
  }
  assert.deepEqual(errors, [])
  await page.close()
}

async function main() {
  const dirs = process.argv.slice(2)
  assert.ok(dirs.length, "pass at least one report directory")
  const browser = await chromium.launch({ executablePath: process.env.CHROMIUM })
  try {
    for (const dir of dirs) {
      for (const width of [360, 1160]) await check(browser, dir, width)
      console.log(dir, "checked at 360px and 1160px")
    }
  } finally {
    await browser.close()
  }
}

main().catch(e => {
  console.error(e)
  process.exitCode = 1
})
