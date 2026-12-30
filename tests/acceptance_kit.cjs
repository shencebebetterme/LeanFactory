// Inspect a restored acceptance kit with a local, offline Chromium.
const { chromium } = require("playwright-core")
const assert = require("node:assert/strict")
const fs = require("node:fs")
const path = require("node:path")
const { pathToFileURL } = require("node:url")

async function check(browser, directory, width, snapshots) {
  const summary = JSON.parse(fs.readFileSync(path.join(directory, "examples/summary.json"), "utf8"))
  const page = await browser.newPage({ offline: true, viewport: { width, height: 920 } })
  const errors = []
  const index = pathToFileURL(path.join(directory, "index.html")).href
  page.on("request", request => { if (request.url() !== index) errors.push(request.url()) })
  page.on("pageerror", error => errors.push(error.message))
  await page.goto(index)
  assert.equal(await page.locator("article").count(), 3)
  assert.equal(await page.locator("script, iframe, object, form").count(), 0)
  assert.equal(await page.locator("section").count(), Object.keys(summary.scenarios).length)
  for (const [key, result] of Object.entries(summary.scenarios)) {
    const section = page.locator("section").filter({ has: page.locator('a[href="examples/' + key + '/review/report.html"]') })
    assert.equal(await section.count(), 1)
    assert.equal(await section.locator("b").getAttribute("class"), result.status)
    assert.equal(await section.locator("nav a").count(), 3)
  }
  for (const href of await page.locator("a").evaluateAll(links => links.map(a => a.getAttribute("href")))) {
    const [rel, anchor] = href.split("#")
    const file = path.resolve(directory, rel)
    assert.ok(file.startsWith(directory + path.sep))
    assert.ok(fs.statSync(file).isFile(), href)
    if (anchor) assert.ok(fs.readFileSync(file, "utf8").includes('id="' + anchor + '"'), href)
  }
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), width)
  assert.deepEqual(errors, [])
  if (snapshots) await page.screenshot({ path: path.join(snapshots, "kit-" + width + ".png"), fullPage: true })
  console.log(Object.keys(summary.scenarios).length, "examples and links checked at", width + "px")
  await page.close()
}

async function main() {
  assert.ok(process.argv[2], "pass an extracted kit directory")
  const browser = await chromium.launch({ executablePath: process.env.CHROMIUM })
  try {
    for (const w of [360, 1160]) await check(browser, path.resolve(process.argv[2]), w, process.argv[3])
  } finally {
    await browser.close()
  }
}

main().catch(error => {
  console.error(error)
  process.exitCode = 1
})
