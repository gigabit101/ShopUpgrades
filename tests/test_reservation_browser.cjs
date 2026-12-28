const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const { spawnSync } = require("node:child_process");
const own = process.argv[2] ? path.resolve(process.argv[2]) : path.resolve(__dirname, "../code/reservation.js");
const peer = process.argv[2] ? path.resolve(process.argv[2]) : own;
const paths = [
  process.env.BROWSER_PATH,
  process.platform === "win32" && path.join(process.env["ProgramFiles(x86)"] || "C:/Program Files (x86)", "Microsoft/Edge/Application/msedge.exe"),
  process.platform === "win32" && path.join(process.env.ProgramFiles || "C:/Program Files", "Google/Chrome/Application/chrome.exe"),
  "/usr/bin/chromium", "/usr/bin/chromium-browser", "/usr/bin/google-chrome", "/usr/bin/microsoft-edge",
  "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
].filter(Boolean);
const browser = paths.find(p => fs.existsSync(p));
if (!browser) throw new Error("Chromium/Edge not found; set BROWSER_PATH to a Chromium executable.");

async function browserTest(A){
 let checks=0,run={shop_upgrades_levels:{reservation:0},shop:[{kind:'single',id:10,shop_reservation_token:-(2**51)-15},{kind:'pack',id:'P',shop_reservation_token:-(2**51)-19},{kind:'artifact',id:'R'},{kind:'single',id:99,sold:true,shop_reservation_token:-(2**51)-20}]};
 const root=document.querySelector('.shop-layout'),tag=()=>run.history_mode==='tag',sent=[],ok=(yes,msg)=>{if(!yes)throw Error(msg);checks++};
 const btn=i=>root.querySelector(`[data-shop-item="${i}"] [data-shop-reservation]`),count=()=>root.querySelector('[data-shop-reservation-count]')?.textContent;
 const draw=()=>{root.innerHTML='<div class="shop-reference-buttons"></div>'+run.shop.map((r,i)=>`<div class="shop-product"><div class="product-art" data-shop-item="${i}">${r.kind==='artifact'?'<button class="relic-lock" data-do="relic-lock" data-index="2">native</button>':''}<img><span class="price-badge">35</span></div></div>`).join('')};
 document.addEventListener('click',e=>{const el=e.target.closest('button');if(el?.dataset[tag()?'tag':'do']==='relic-lock')sent.push([tag(),Number(el.dataset.index)])});
 const wait=()=>new Promise(r=>setTimeout(r,0));
 try{
   draw();const cleanup=A.installReservation({state:()=>({run})});await wait();ok(!btn(0)&&!count(),'locked behind paid tier');ok(root.querySelector('[data-index="2"]'),'native relic lock retained');
   run.shop_upgrades_levels.reservation=1;draw();await wait();ok(btn(0)&&btn(1)&&!btn(2)&&!btn(3),'only unsold single and pack receive controls');ok(count()==='Reserved 0/1','count');ok(btn(0).classList.contains('relic-lock'),'native gesture exclusion');
   btn(0).click();ok(sent.length===1&&sent[0][0]===false&&sent[0][1]===run.shop[0].shop_reservation_token,'solo native index transport');
   run.shop[0].shop_reserved=true;run.shop[0].shop_reservation_token-=100;draw();await wait();ok(count()==='Reserved 1/1'&&btn(1).disabled,'cap blocks other item');ok(btn(0).getAttribute('aria-pressed')==='true'&&!btn(0).disabled,'release remains enabled');ok(btn(0).closest('.shop-product').hasAttribute('data-shop-reserved'),'reserved outline');
   btn(0).click();ok(sent[1][1]===run.shop[0].shop_reservation_token,'release transport uses updated token');
   run.history_mode='tag';run.shopUpgradesUI={seat:1,locks:[null,null],paused:false,choosing:false};delete run.shop[0].shop_reserved;draw();await wait();btn(1).click();ok(sent[2][0]===true&&sent[2][1]===run.shop[1].shop_reservation_token&&!btn(1).hasAttribute('data-do'),'guest native delegated tag transport');
   run.shopUpgradesUI.locks=['buy',null];draw();await wait();ok(btn(0).disabled&&btn(1).disabled,'native checkout in progress');
   run.shopUpgradesUI.locks=[null,null];run.shopUpgradesUI.choosing=true;draw();await wait();ok(btn(1).disabled,'choice blocks');
   run.shopUpgradesUI.choosing=false;run.shop[1].sold=true;draw();await wait();ok(!btn(1)&&btn(0),'sold removed');
   draw();await wait();ok(root.querySelectorAll('[data-shop-reservation]').length===1,'idempotent rerender');cleanup();ok(!btn(0)&&!count()&&root.querySelector('[data-index="2"]'),'cleanup preserves native relic');
   document.body.dataset.result='PASS';document.body.dataset.checks=String(checks);
 }catch(e){document.body.dataset.result='FAIL: '+e.message}
}
const uri = f=>"data:text/javascript;base64,"+Buffer.from(fs.readFileSync(f),"utf8").toString("base64");
const html='<!doctype html><html><body><div class="shop-compact"><div class="shop-layout"></div></div><script type="module">const A=await import('+JSON.stringify(uri(own))+');await ('+browserTest.toString()+')(A);</script></body></html>';
const root = path.resolve(os.tmpdir());
const tmp = fs.mkdtempSync(path.join(root,"reservation-ui-test-"));
const tempFile = path.join(tmp,"index.html");
try {
  fs.writeFileSync(tempFile,html,"utf8");
  const result = spawnSync(browser,["--headless","--disable-gpu","--no-first-run","--no-default-browser-check",
    "--disable-extensions","--disable-background-networking","--no-sandbox",
    "--user-data-dir="+path.join(tmp,"profile"),"--virtual-time-budget=10000","--dump-dom",
    require("node:url").pathToFileURL(tempFile).href],{encoding:"utf8",timeout:45000,maxBuffer:8*1024*1024});
  if (result.error) throw result.error;
  const match=result.stdout?.match(/<body[^>]*data-result="([^"]+)"[^>]*>/);
  if (result.status!==0||!match||match[1]!=="PASS")throw new Error(match?.[1]||"Browser test failed: "+result.stderr);
  const checks=result.stdout.match(/data-checks="(\d+)"/)?.[1];
  console.log("PASS: reservation buttons, native delegated transport, capacity, rerenders, cleanup ("+checks+" checks)");
} finally {
  const resolved=path.resolve(tmp);
  if(path.dirname(resolved)===root && path.basename(resolved).startsWith("reservation-ui-test-"))
    fs.rmSync(resolved,{recursive:true,force:true});
}
