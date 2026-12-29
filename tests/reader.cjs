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
    const paired=manifest.entries.filter(e=>e.pair);
    const report=JSON.parse(fs.readFileSync(join(home,"evidence/profiles.json"))).profiles;
    assert.equal(paired.length,report.filter(r=>r.pair).length);
    assert.equal(paired.length,24);
    assert.equal(manifest.entries.length,40+paired.length);
    assert.equal(Object.keys(manifest.files).length,241+16*paired.length);
    assert.equal(await page.locator("#list button").count(),manifest.entries.length);
    for(const e of paired){
      const r=report.find(row=>row.label===e.label),p=r.pair;
      assert.deepEqual(e.pair.observations,[r.observation,p.observation,p.fault.observation]);
      assert.equal(e.modules.length,11);
      assert.equal(e.inputs.length,3);
      assert.equal(manifest.files[e.modules[7]].sha,p.contrast.sha256);
      assert.deepEqual(e.replays,p.replays);
      assert.deepEqual(e.replays.map(x=>x.exit),[0,2,2,2,0,2,2,2,1]);
      assert.deepEqual(e.forms.replays,p.encodings.replays);
      assert.deepEqual(e.forms.replays.map(x=>x.exit),[0,2,2,2,0,2,2,2,0]);
      assert.equal(Object.keys(e.forms.malformed).length,10);
      const raw=e.forms.inputs.map(k=>Buffer.from(manifest.files[k].data,"base64").toString());
      assert.equal(new Set(raw).size,3);
      const original=JSON.parse(raw[0]);
      assert.deepEqual(JSON.parse(raw[1]),original);
      assert.deepEqual(JSON.parse(raw[2]),original);
      assert.deepEqual(Object.keys(JSON.parse(raw[2])),Object.keys(original).reverse());
    }
    const scans=manifest.entries.filter(r=>r.scan);
    assert.deepEqual(scans.map(r=>r.key).sort(),["groups","nested"]);
    assert.deepEqual(scans[0].scan,scans[1].scan);
    const scanReport=JSON.parse(fs.readFileSync(join(home,"evidence/scan.json")));
    for(const [k,h] of [["file","parquetSHA256"],["proof","proofSourceSHA256"],["cases","moduleSHA256"]]){
      assert.equal(manifest.files[scans[0].scan[k]].sha,scanReport[h]);
    }
    const forks=manifest.entries.filter(r=>r.branch);
    assert.deepEqual(forks.map(r=>r.key).sort(),["receipt-window","wallet-delivery"]);
    const branch=forks[0].branch;
    assert.deepEqual(branch,forks[1].branch);
    const branchReport=JSON.parse(fs.readFileSync(join(home,"evidence/branch.json")));
    assert.equal(manifest.files[branch.cases].sha,branchReport.moduleSHA256);
    assert.equal(manifest.files[branch.proof].sha,branchReport.proofSourceSHA256);
    assert.equal(Object.keys(branch.files).length,8);
    for(const [tag,path] of Object.entries(branch.files)){
      assert.equal(manifest.files[path].sha,branchReport.inputs[tag].inputSHA256);
    }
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
            const scope=document.getElementById("scope");
            if(scope.hidden===!!active.pair)throw new Error("incorrect scope visibility "+active.key);
            if(active.pair){
              if(scope.textContent!==active.pair.limits[en?"en":"zh"])throw new Error(active.key);
              const observed=document.getElementById("observed");
              if(observed.hidden)throw new Error(active.key);
              observed.open=true;
              document.getElementById("all").click();
              if(!document.querySelector("#measurements .different"))throw new Error(active.key);
              for(const forms of [false,true]){
                const mode=document.getElementById(forms?"by-json":"by-case");
                mode.click();
                if(mode.getAttribute("aria-pressed")!=="true")throw new Error("missing mode");
                const grid=[...document.querySelectorAll("#matrix button")];
                if(grid.length!==9)throw new Error("missing verifier checks");
                grid.forEach((b,k)=>{
                  b.click();
                  const test=(forms?active.forms:active).replays[k];
                  if(+b.dataset.status!==test.exit||b.getAttribute("aria-pressed")!=="true")throw new Error(active.key);
                  const buttons=[...document.querySelectorAll("#selected-check button")];
                  if(buttons.length!==2)throw new Error("missing checked files");
                  for(const [i,digest] of [test.inputSHA256,test.proofSHA256].entries()){
                    const path=buttons[i].dataset.file;
                    if(data.files[path].sha!==digest)throw new Error(path);
                    if(!document.getElementById("selected-check").textContent.includes(digest))throw new Error(digest);
                  }
                });
              }
              const labels=[...document.querySelectorAll("#tabs button")].map(b=>b.textContent);
              if(labels.length!==(active.scan||active.branch?13:11)||new Set(labels).size!==labels.length)throw new Error(active.key);
              document.getElementById("all").click();
            }
            for(const b of document.querySelectorAll(".bar button")){
              if(![320,1440].includes(innerWidth)&&!b.getAttribute("data-file").includes("FactoryControl"))continue;
              b.click();
              const selected=b.dataset.file;
              if(selected.endsWith(".parquet")&&!document.getElementById("source").textContent.includes("PAR1"))throw new Error("bad Parquet preview");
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
    await page.fill("#q","reincluded-adopted.json");
    assert.equal(await page.locator("#list button").count(),2);
    await page.click("#inputs [data-file='inputs/derived/stale.json']");
    assert.equal(await page.locator("#file").textContent(),"stale.json");
    await page.click("#inputs [data-file='inputs/derived/short.json']");
    assert.equal(await page.locator("#file").textContent(),"short.json");
    assert.ok((await page.locator("#source").textContent()).includes('"0x04"'));
    assert.ok((await page.locator("#cli").textContent()).includes("factory.branch"));
    await page.fill("#q","duplicate_charge");
    assert.equal(await page.locator("#list button").count(),1);
    assert.ok((await page.locator("#measurements").textContent()).includes("103"));
    assert.ok((await page.locator("#child").textContent()).includes("settlement-duplicate.json"));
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
    console.log(manifest.entries.length,"records,",Object.keys(manifest.files).length,
                "embedded files, 6 viewports, 2 languages and 2 byte-exact local downloads passed offline.");
  }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
