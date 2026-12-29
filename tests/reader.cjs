const {chromium}=require("playwright-core");
const {join,resolve}=require("node:path");
const {pathToFileURL}=require("node:url");
const assert=require("node:assert/strict");
const fs=require("node:fs");
const crypto=require("node:crypto");
const home=resolve(process.argv[2],"lean-proofs");
const url=pathToFileURL(join(home,"index.html")).href;
const sha=b=>crypto.createHash("sha256").update(b).digest("hex");
(async()=>{
  const browser=await chromium.launch({executablePath:process.env.CHROMIUM,args:["--no-sandbox"]});
  try{
    const context=await browser.newContext({acceptDownloads:true,offline:true});
    const page=await context.newPage();
    const errs=[];
    page.on("pageerror",e=>errs.push(e.message));
    page.on("console",m=>{if(m.type()==="error")errs.push(m.text())});
    page.on("request",r=>{if(!r.url().startsWith("file:")&&!r.url().startsWith("data:"))errs.push(r.url())});
    await page.goto(url);
    assert.deepEqual(errs,[]);
    const manifest=JSON.parse(await page.locator("#data").textContent());
    assert.equal(manifest.entries.length,40);
    assert.equal(Object.keys(manifest.files).length,228);
    assert.equal(await page.locator("#list button").count(),40);
    assert.ok((await page.locator("#title").textContent()).includes("MiniCollectives"));
    for(const [path,file] of Object.entries(manifest.files)){
      assert.equal(sha(Buffer.from(file.data,"base64")),file.sha);
      assert.equal(sha(fs.readFileSync(join(home,path))),file.sha);
    }
    for(const width of [320,375,720,850,1100,1440]){
      await page.setViewportSize({width,height:950});
      for(const lang of ["zh-CN","en"]){
        assert.equal(await page.getAttribute("html","lang"),lang);
        const bad=await page.evaluate(()=>{
          const check=[];
          for(const item of document.querySelectorAll("#list button")){
            item.click();
            for(const b of document.querySelectorAll(".bar button")){
              if(![320,1440].includes(innerWidth)&&!b.getAttribute("data-file").includes("FactoryControl"))continue;
              b.click();
              const selected=b.dataset.file;
              if(!document.getElementById("get").href.endsWith(data.files[selected].data))throw new Error(selected);
              if(document.body.scrollWidth>innerWidth+1)check.push([active.key,b.textContent,document.body.scrollWidth]);
            }
          }
          return check;
        });
        assert.deepEqual(bad,[],JSON.stringify([width,lang,bad.slice(0,4)]));
        await page.evaluate(()=>document.querySelector("#list [data-key=MiniCollectives]").click());
        await page.click("#toggle");
      }
    }
    await page.fill("#q","stride two");
    assert.equal(await page.locator("#list button").count(),2);
    for(const term of ["保持最终和","MiniCollectives","same final sums"]){
      await page.fill("#q",term);assert.equal(await page.locator("#list button").count(),1);
    }
    await page.fill("#q","<bad>");
    assert.equal(await page.locator("main").isVisible(),false);
    await page.fill("#q","");
    await page.click('[data-key="lean-safetensors"]');
    await page.click('[data-key="MiniCollectives"]');
    await page.click('#tabs button:nth-child(2)');
    let [d]=await Promise.all([page.waitForEvent("download"),page.click("#get")]);
    assert.equal(d.suggestedFilename(),"FactoryControl.lean");
    assert.equal(sha(fs.readFileSync(await d.path())),manifest.files["proofs/MiniCollectives/FactoryControl.lean"].sha);
    await page.goto(url+"?lang=en#lean-lora");
    assert.equal(await page.getAttribute("html","lang"),"en");
    await page.locator("#inputs button[data-file$='.safetensors']").first().click();
    assert.ok((await page.locator("#source").textContent()).includes("Payload"));
    [d]=await Promise.all([page.waitForEvent("download"),page.click("#get")]);
    const picked=await page.locator("#inputs button[aria-pressed=true]").getAttribute("data-file");
    assert.equal(sha(fs.readFileSync(await d.path())),manifest.files[picked].sha);
    assert.deepEqual(errs,[]);
    console.log("40 records, 228 embedded files, 6 viewports, 2 languages and 2 byte-exact local downloads passed offline.");
  }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
