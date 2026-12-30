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
    assert.equal(paired.length,37);
    assert.equal(manifest.entries.length,53+paired.length);
    const extended=paired.filter(e=>e.related);
    const companions=extended.flatMap(e=>e.related.items);
    assert.equal(extended.length,13);
    assert.equal(companions.length,31);
    assert.equal(companions.filter(x=>!x.resultHolds).length,25);
    assert.equal(companions.filter(x=>x.exit&&x.resultHolds&&x.routingRefuted).length,2);
    assert.equal(companions.filter(x=>!x.exit).length,4);
    assert.equal(extended.flatMap(e=>e.related.replays).length,186);
    const embedded=Object.keys(manifest.files);
    assert.equal(embedded.filter(path=>path.startsWith("proofs/")).length,693);
    assert.equal(embedded.filter(path=>path.startsWith("inputs/")).length,303);
    assert.equal(embedded.length,996);
    assert.equal(await page.locator("#list button").count(),manifest.entries.length);
    const joint=paired.filter(e=>e.joint);
    assert.deepEqual(joint.map(e=>e.key).sort(),["cctp","kv-cache","stablecoin-ledger","weight-sync"]);
    for(const e of joint){
      const item=e.joint;
      assert.equal(item.count,item.name==="Rollout"?5:6);
      const peer=joint.find(other=>other.name===item.other);
      assert.equal(peer.joint.other,e.name);
      assert.equal(peer.joint.cases,item.cases);
      assert.equal(peer.joint.proof,item.proof);
      assert.ok(manifest.files[item.cases]&&manifest.files[item.proof]);
      if(item.name==="Credit"){
        const report=JSON.parse(fs.readFileSync(join(home,"evidence/credit.json")));
        assert.equal(Object.keys(item.forwarding.proofs).length,2);
        assert.equal(Object.keys(item.forwarding.files).length,4);
        for(const [alias,path] of Object.entries(item.forwarding.proofs)){
          assert.equal(manifest.files[path].sha,report.inputs[alias].proofSHA256);
        }
        for(const [file,path] of Object.entries(item.forwarding.files)){
          assert.equal(manifest.files[path].sha,report.forwarding.files[file]);
        }
      }
    }
    for(const e of paired){
      const r=report.find(row=>row.label===e.label),p=r.pair;
      assert.deepEqual(e.pair.observations,[r.observation,p.observation,p.fault.observation]);
      const n=p.related?.items.length||0;
      assert.equal(e.modules.length,11+(n?2+n:0));
      assert.equal(e.inputs.length,3+n);
      assert.equal(!!e.related,!!p.related);
      if(n){
        assert.deepEqual(e.related.replays,p.related.replays);
        assert.equal(manifest.files[e.related.source].sha,p.related.audit.sha256);
        assert.ok(manifest.files[e.related.audit]);
        p.related.items.forEach((x,i)=>{
          const item=e.related.items[i];
          assert.equal(manifest.files[item.proof].sha,x.proofSHA256);
          assert.equal(manifest.files[item.input].sha,x.sha256);
          assert.equal(item.exit,x.verified);
          assert.equal(item.resultHolds,x.resultHolds);
          assert.equal(item.routingRefuted,x.routingRefuted);
          assert.deepEqual(item.observation,x.observation);
        });
      }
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
              if(document.getElementById("by-related").hidden===!!active.related)throw new Error("companion switch");
              if(!document.getElementById("codes").textContent.includes(en?"Baseline A":"正例 A"))throw new Error("unlabeled status");
              for(const view of (active.related?["case","json","related"]:["case","json"])){
                const mode=document.getElementById("by-"+view);
                const series=view==="json"?active.forms:view==="related"?active.related:active;
                mode.click();
                if(mode.getAttribute("aria-pressed")!=="true")throw new Error("missing mode");
                const grid=[...document.querySelectorAll("#matrix button")];
                if(grid.length!==series.replays.length)throw new Error("missing verifier checks");
                grid.forEach((b,k)=>{
                  b.click();
                  const test=series.replays[k];
                  if(view==="related"){
                    const idx=Math.floor(k/(active.related.items.length+1))-1;
                    const row=active.related.items[idx];
                    const note=document.getElementById("input-verdict").textContent;
                    if(row&&(!note.includes(row[en?"en":"zh"])||!note.includes(JSON.stringify(row.observation,null,2))))throw new Error("wrong companion");
                    if(idx===-1){
                      const expected=(en?"Baseline A · ":"正例 A · ")+test.input;
                      const raw=JSON.stringify(active.pair.observations[0],null,2);
                      if(!note.includes(expected)||!note.includes(raw)||note.includes(active[en?"en":"zh"]))throw new Error("wrong A description");
                    }
                    if(row?.routingRefuted&&!note.includes(en?"routing fails":"路由条件不成立"))throw new Error("lost result");
                    if(row&&!row.resultHolds&&!note.includes(en?"Result refuted":"原结论不成立"))throw new Error("lost refusal");
                  }
                  if(+b.dataset.status!==test.exit||b.getAttribute("aria-pressed")!=="true")throw new Error(active.key);
                  const buttons=[...document.querySelectorAll("#selected-check button")];
                  if(buttons.length!==2)throw new Error("missing checked files");
                  for(const [i,digest] of [test.inputSHA256,test.proofSHA256].entries()){
                    const path=buttons[i].dataset.file;
                    if(data.files[path].sha!==digest)throw new Error(path);
                    if(!document.getElementById("selected-check").textContent.includes(digest))throw new Error(digest);
                    if(innerWidth===1440){
                      buttons[i].click();
                      const encoded=data.files[path].data;
                      const bytes=Uint8Array.from(atob(encoded),c=>c.charCodeAt(0));
                      if(document.getElementById("source").textContent!==new TextDecoder().decode(bytes))throw new Error("wrong preview "+path);
                      const link=document.getElementById("get");
                      if(!link.href.endsWith(encoded)||link.download!==path.split("/").at(-1))throw new Error("wrong download "+path);
                      if(!document.getElementById("sha").textContent.includes(digest))throw new Error("wrong digest "+path);
                    }
                  }
                });
              }
              const labels=[...document.querySelectorAll("#tabs button")].map(b=>b.textContent);
              const extra=active.joint?.forwarding?4:(active.scan||active.branch||active.joint?2:0);
              if(labels.length!==active.modules.length+extra||new Set(labels).size!==labels.length)throw new Error(active.key);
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
    for (const [name,keys,theorem] of [
      ["Rollout",["kv-cache","weight-sync"],"theorem reuse "],
      ["Credit",["cctp","stablecoin-ledger"],"theorem neitherPaid "]
    ]) {
      await page.fill("#q",name+".lean");
      const rows=page.locator("#list button");
      assert.deepEqual((await rows.evaluateAll(items=>items.map(item=>item.dataset.key))).sort(),keys);
      for(const button of await rows.all()){
        await button.click();
        assert.ok((await page.textContent("#cli")).includes("factory.joins "+name));
        await page.locator('#tabs button[data-file$="/'+name+'.lean"]').click();
        assert.ok((await page.textContent("#source")).includes(theorem));
      }
    }
    await page.fill("#q","MerchantReassigned.lean comparison.json");
    assert.equal(await page.locator("#list button").count(),2);
    await page.click("#inputs button[data-file='inputs/forwarding/comparison.json']");
    assert.equal(JSON.parse(await page.textContent("#source")).bad.mismatches.length,2);
    await page.click("#tabs button[data-file='proofs/credit/MerchantReassigned.lean']");
    assert.ok((await page.textContent("#source")).startsWith("-- input-sha256 "));
    await page.fill("#q","layer_gather skipped.json");
    assert.equal(await page.locator("#list button").count(),1);
    await page.evaluate(()=>document.getElementById("observed").open=true);
    await page.click("#by-related");
    assert.match(await page.locator("#input-verdict").textContent(),/routing fails|路由条件不成立/);
    await page.click("#selected-check button[data-file$='skipped.json']");
    assert.equal(await page.locator("#file").textContent(),"skipped.json");
    await page.click("#tabs button[data-file$='FactoryRelated.lean']");
    assert.ok((await page.locator("#source").textContent()).includes("stream_of_all"));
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
    await page.goto(url+"?lang=en#kv-decode/related/4/3");
    assert.ok(await page.locator("#observed").evaluate(el=>el.open));
    assert.match(await page.locator("#input-verdict").textContent(),/routing fails/);
    assert.match(await page.locator("#selected-check>strong").textContent(),/Exit 2/);
    assert.equal(await page.getAttribute("#cell-link","href"),"#kv-decode/related/4/3");
    await page.click("#toggle");
    assert.match(await page.locator("#input-verdict").textContent(),/路由条件不成立/);
    assert.equal(await page.getAttribute("#cell-link","href"),"#kv-decode/related/4/3");
    await page.goto(url+"?lang=zh#kv-decode/related/999/-1");
    assert.equal(await page.getAttribute("#cell-link","href"),"#kv-decode/related/4/4");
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
