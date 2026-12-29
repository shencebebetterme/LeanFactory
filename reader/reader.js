"use strict";
const $=id=>document.getElementById(id);
const data=JSON.parse($("data").textContent);
const url=new URL(location.href);
let en=url.searchParams.get("lang")==="en";
let active=data.entries.find(r=>r.key===location.hash.slice(1))||data.entries.find(r=>r.key==="MiniCollectives");
let focused=active.modules[0],shown=[];
const total=data.entries.length;
const countFiles=dir=>Object.keys(data.files).filter(path=>path.startsWith(dir+"/")).length;
const tr=(zh,eng)=>en?eng:zh;
const label=r=>r.label==="primary"?tr("主路径","Primary"):r.label;
const link=(id,text,href)=>{const a=$(id);a.textContent=text;a.href=href};
const element=(tag,value)=>{const el=document.createElement(tag);el.textContent=value;return el};
function setAddress(){
 const next=new URL(location.href);
 next.hash=active.key;
 next.searchParams.set("lang",en?"en":"zh");
 try{history.replaceState(null,"",next.href)}catch(_){}
}
function directory(scroll){
 const words=$("q").value.toLowerCase().split(/\s+/).filter(Boolean);
 shown=data.entries.filter(e=>{
   const text=[e.name,e.label,e.zh,e.en,e.dep.rule,e.dep.result,e.dep.witness,e.change.zh,e.change.en,e.pair?.diagnostic,e.pair?.limits.en,e.pair?.limits.zh,...e.inputs,...Object.values(e.branch?.files||{}),e.scan?.file].join(" ").toLowerCase();
   return words.every(w=>text.includes(w));
 });
 $("count").textContent=tr("显示 "+shown.length+" / "+total+" 条路径","Showing "+shown.length+" of "+total+" paths");
 $("list").replaceChildren();
 if(!shown.length){$("count").textContent=tr("无匹配项，清空搜索可返回全部","No matches. Clear the search to reset.");$("main").hidden=true;return}
 $("main").hidden=false;
 if(!shown.includes(active)){active=shown[0];focused=active.modules[0];setAddress();show()}
 for(const e of shown){
   const b=element("button",e.name);
   b.append(element("span",label(e)));b.dataset.key=e.key;
   b.setAttribute("aria-current",String(e===active));
   b.onclick=()=>{active=e;focused=e.modules[0];setAddress();show();for(const row of $("list").children)row.setAttribute("aria-current",String(row===b))};
   $("list").append(b);
 }
 if(scroll){
   const row=$("list").querySelector("[aria-current=true]");
   $("list").scrollTop+=row.getBoundingClientRect().top-$("list").getBoundingClientRect().top-6;
 }
}
function showAsset(target){
 focused=target;
 const file=data.files[target],filename=target.split("/").at(-1);
 for(const el of document.querySelectorAll(".bar button"))el.setAttribute("aria-pressed",String(el.dataset.file===target));
 const buf=Uint8Array.from(atob(file.data),ch=>ch.charCodeAt(0));
 $("file").textContent=filename;
 $("bytes").textContent=file.size.toLocaleString("en-US")+" B";
 $("sha").textContent="SHA-256  "+file.sha;
 const binary=filename.endsWith(".safetensors");
 if(filename.endsWith(".parquet")){
   const hex=(b)=>b.toString(16).padStart(2,"0");
   const lines=[];
   for(let i=0;i<buf.length;i+=16){
     const row=buf.slice(i,i+16);
     lines.push(i.toString(16).padStart(8,"0")+"  "+Array.from(row,hex).join(" ").padEnd(47)+"  "+
       Array.from(row,b=>b>=32&&b<127?String.fromCharCode(b):".").join(""));
   }
   $("source").textContent=lines.join("\n");
 }else if(binary){
   const width=Number(new DataView(buf.buffer).getBigUint64(0,true));
   const fields=JSON.parse(new TextDecoder().decode(buf.slice(8,width+8)));
   const hex=Array.from(buf.slice(8+width),b=>b.toString(16).padStart(2,"0")).join(" ");
   $("source").textContent=tr("头部","Header")+" ("+width+" B)\n"+JSON.stringify(fields,null,2)+"\n\n"+tr("数据","Payload")+" · hex\n"+hex;
 }else{
   $("source").textContent=new TextDecoder().decode(buf);
 }
 $("source").scrollTop=0;
 link("get",tr("下载原文件 ↓","Save original ↓"),"data:application/octet-stream;base64,"+file.data);
 $("get").download=filename;
}
function showChecks(){
 const e=active;
 $("matrix-title").textContent=tr("同一文件名下的九次复验","Nine replays with fixed filenames");
 $("obs-title").textContent=tr("实测字段 · 横线表示未列出","Observed fields · a dash marks a missing field");
 const table=$("matrix");
 table.replaceChildren();
 const head=table.createTHead().insertRow(),body=table.createTBody();
 const tags=["A","B",tr("反例","Fault")],codes=[tr("通过","Pass"),tr("拒绝","Refusal"),tr("错配","Mismatch")];
 const input=tr("输入","Input"),proof=tr("证书","Proof");
 for(const name of [input,...tags.map(n=>proof+" "+n)]){
   const th=element("th",name);th.scope="col";head.append(th);
 }
 const detail=$("selected-check");
 const choose=(x,btn,i,j)=>{
   table.querySelectorAll("button").forEach(b=>b.setAttribute("aria-pressed",String(b===btn)));
   const status=element("strong",input+" "+tags[i]+" · "+proof+" "+tags[j]+" · "+tr("退出码 ","Exit ")+x.exit);
   detail.replaceChildren(status);
   for(const [title,file,hash] of [[input,e.inputs[i],x.inputSHA256],[proof,e.modules[[0,4,6][j]],x.proofSHA256]]){
     const b=element("button",title+" · "+file.split("/").at(-1));
     b.dataset.file=file;
     b.onclick=()=>{showAsset(file);$("file").scrollIntoView({block:"center"})};
     detail.append(b,element("code","SHA-256  "+hash));
   }
 };
 tags.forEach((name,i)=>{
   const row=body.insertRow(),th=element("th",name);
   th.scope="row";row.append(th);
   tags.forEach((label,j)=>{
     const x=e.replays[i*3+j],text=x.exit+" · "+codes[x.exit];
     const b=element("button",text);
     b.setAttribute("aria-label",input+" "+name+", "+proof+" "+label+", "+text);
     b.dataset.status=x.exit;
     b.onclick=()=>choose(x,b,i,j);
     row.insertCell().append(b);
   });
 });
 table.querySelector("button[data-status='1']").click();
}

function comparison(){
 const pair=active.pair;
 $("observed").hidden=!pair;
 if(!pair)return;
 $("compare").textContent=tr("对照两份正例与实测反例","Compare two successes and a recorded fault");
 $("check").textContent=tr("内核证明 A 和 B 对应不同记录，末尾换行不改变 A 的值。将实测反例代入后，验收条件和原结论均不成立。选择下表中的退出码，可查看这次复验用的原文件。",
   "Lean proves A and B differ and a trailing newline preserves A. The recorded fault refutes both acceptance and the original result. Select an exit code to inspect the exact input and proof.");
 const table=$("measurements");
 table.replaceChildren();
 const head=table.createTHead().insertRow(),body=table.createTBody();
 for(const name of [tr("字段","Field"),tr("正例 A","Pass A"),tr("正例 B","Pass B"),tr("反例","Fail")]){
   const th=element("th",name);th.scope="col";head.append(th);
 }
 const rows=pair.observations;
 const keys=new Set(rows.flatMap(Object.keys));
 for(const key of keys){
   const values=rows.map(row=>Object.hasOwn(row,key)?JSON.stringify(row[key]):"—");
   const same=new Set(values).size===1;
   if(same&&!$("all").checked)continue;
   const row=body.insertRow();
   const th=element("th",key);th.scope="row";row.append(th);
   values.forEach((v,i)=>{
     const cell=row.insertCell();cell.textContent=v;
     if(i>0&&v!==values[0])cell.className=i===1?"other":"different";
   });
 }
 $("all-text").textContent=tr("也显示三份记录相同的字段","Include fields equal in all three observations");
}
$("all").onchange=comparison;
function show(){
 const r=active,d=r.dep;
 $("title").textContent=r.name+"  /  "+label(r);
 link("repo",r.revision.slice(0,10)+" ↗","https://github.com/shencebebetterme/"+r.name+"/tree/"+r.revision);
 link("lib",tr("库定理","Library theorem")+" ↗",r.url);
 $("codes").textContent=tr("发证 ","Issue ")+r.issue+tr("  ·  核验 ","  ·  Verify ")+r.verify;
 $("lead").textContent=r[en?"en":"zh"];
 $("scope").hidden=!r.pair;
 $("scope").textContent=r.pair?r.pair.limits[en?"en":"zh"]:"";
 $("fault").textContent=r.change[en?"en":"zh"]+tr("这一改动使已验事实和结论同时失效。"," This edit refutes both the witness and the result.");
 $("statements").replaceChildren();
 for(const [name,key] of [[tr("库定理及前提","Library rule and hypotheses"),"rule"],[tr("已验事实","Checked witness"),"witness"],[tr("具体结论","Concrete result"),"result"]]){
   const el=element("div","");el.className="type";
   el.append(element("b",name),element("pre",d[key]+" : "+d[key+"Type"]));$("statements").append(el);
 }
 const names=[tr("证书","Proof"),tr("反证","Control"),tr("依赖审计","Dependencies"),tr("反证审计","Control audit")];
 if(r.pair){
   names.push(tr("另一正例","Second proof"),tr("换行变体","Reformatted"),tr("拒绝证书","Refusal"),
     tr("联合证明","Comparison"),tr("联合审计","Comparison audit"));
 }else names.push(tr("故障证书","Fault proof"));
 comparison();
 if(r.pair)showChecks();
 const add=(parent,file,name,bad=false)=>{
   const b=element("button",name);b.dataset.file=file;
   if(bad)b.className="bad";
   b.onclick=()=>showAsset(file);$(parent).append(b);
 };
 $("tabs").replaceChildren();$("inputs").replaceChildren();
 r.modules.forEach((file,i)=>add("tabs",file,names[i]));
 const tags=[tr("正例 A","Pass A"),tr("正例 B","Pass B"),tr("反例","Fail")];
 r.inputs.forEach((file,i)=>add("inputs",file,(r.pair?tags[i]+" · ":"")+file.split("/").slice(2).join("/"),
   r.pair?i===2:file.endsWith("-bad.json")));
 $("cli").textContent="python3 factory.py --root ../work clone "+r.name+" --https\npython3 factory.py --root ../work certify "+r.name+" --profile "+r.label+" --artifacts ../proofs-"+r.key+" --report ../"+r.key+".json";
 if(r.scan){
   add("tabs",r.scan.proof,tr("跨仓定理","Scan to writeback"));
   add("tabs",r.scan.cases,tr("六份记录","Six recordings"));
   add("inputs",r.scan.file,tr("原始文件","Source file")+" · groups.parquet");
   const other=r.key==="groups"?"lean-apache-arrow":"lean-parquet";
   $("cli").textContent+="\n\n# "+tr("两仓联合复验","Replay both projects")+"\npython3 factory.py --root ../work clone "+other+" --https\npython3 -m factory.scan --root ../work --out ../scan.json";
 }
 if(r.branch){
   add("tabs",r.branch.proof,tr("Anvil 分支定理","Anvil branch proof"));
   add("tabs",r.branch.cases,tr("十一份证书","Eleven certificates"));
   for(const [label,path] of Object.entries(r.branch.files)){
     const kind=label==="Short"?tr("合成短载荷","Derived short data"):
       label==="Stale"?tr("合成旧响应","Derived stale response"):tr("Anvil 区间","Anvil range");
     add("inputs",path,kind+" · "+path.split("/").at(-1),path.startsWith("inputs/derived/"));
   }
   const other=r.key==="wallet-delivery"?"lean-reorg":"lean-wallet-calls";
   $("cli").textContent+="\n\n# "+tr("两仓联合复验","Replay both projects")+"\npython3 factory.py --root ../work clone "+other+" --https\npython3 -m factory.branch --root ../work --out ../branch.json";
 }
 $("child").textContent="lake build\n"+r.commands+(r.pair?"\n\n# "+tags[1]+"\n"+r.pair.peer+"\n\n# "+tags[2]+" · exit 1\n"+r.pair.fault:"");
 $("shell").textContent=r.pair?tr("在锁定版本的子仓库中复验 A、B 和反例。反例最后一条命令返回 1。",
   "Replay A, B and the fault at the pinned child revision. The final check exits 1 for the fault."):
   tr("也可在锁定版本的子仓库中签发和验证原证书。","To issue and verify just the original proof, run in the pinned project.");
 showAsset(focused);
}
function draw(){
 document.documentElement.lang=en?"en":"zh-CN";
 document.title="LeanFactory · "+tr("证书与反证","Proofs and controls");
 $("toggle").textContent=tr("English","中文");
 link("hub","LeanFactory  "+data.rev.slice(0,9)+" ↗","https://github.com/shencebebetterme/LeanFactory/tree/"+data.rev);
 $("headline").textContent=total+tr(" 组 Lean 证书与反证"," Lean proofs and counterexamples");
 $("subtitle").textContent=tr("选一条路径，核对它使用的输入、前提和结论。","Inspect the inputs, assumptions and result of a selected proof.");
 $("stats").replaceChildren();
 for(const [n,caption] of [[new Set(data.entries.map(e=>e.name)).size,tr("项目","Projects")],
   [countFiles("inputs"),tr("输入文件","Inputs")],[countFiles("proofs"),tr("Lean 源文件","Lean files")]]){
   const stat=element("div","");stat.className="stat";
   stat.append(element("b",n),caption);$("stats").append(stat);
 }
 $("q").placeholder=tr("搜索项目、定理或输入","Find a project, rule or input");
 $("q").setAttribute("aria-label",$("q").placeholder);
 $("th").textContent=tr("查看编译后的三个命题","Inspect the three compiled statements");
 $("certs").textContent=tr("Lean 源码","Lean sources");
 $("in").textContent=tr("复验输入","Replay inputs");
 $("run").textContent=tr("重新生成证书","Regenerate the certificate");
 $("wdir").textContent=tr("在上方链接的总仓版本中运行，使用新的输出路径。","Run in the linked portfolio revision with fresh output paths.");
 $("limit").textContent=tr("L5 限于列出的命令和结论。Lean 内核核验解析后的值。数据来源、采集和解析仍依赖外部实现。页面离线运行，标有 ↗ 的链接在 GitHub 打开。","L5 applies to the listed commands and statements. Lean checks parsed values. Provenance, collection and decoding depend on external implementations. The reader works offline. Links marked ↗ open GitHub.");
 show();directory(true);
}
$("toggle").onclick=()=>{en=!en;draw();setAddress()};
$("q").oninput=()=>directory(false);
draw();
