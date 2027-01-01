const fs=require("node:fs"), p=require("node:path"), os=require("node:os"), {spawnSync}=require("node:child_process"), {pathToFileURL}=require("node:url");
const code=fs.readFileSync(p.join(__dirname,"../code/main.js"),"utf8");
const test=`
const app=document.getElementById("app");window.addEventListener("error",e=>document.body.dataset.error=e.message);
let run={history_mode:"solo",started_at:1,round:1,shop_rerolls:0,gold:420,character:0,shop:[]};
const mk=(id,rank,price)=>({kind:"mod",id:"shop_upgrades_"+id+"_"+rank,upgrade_track:id,upgrade_rank:rank,price,sold:false});
run.shop=[{kind:"artifact",id:"base",price:45,sold:false,shop_upgrade_bonus:"bargain"},mk("relic",1,25),mk("single",1,15),mk("pack",1,20),{kind:"mod",id:"other_mod",price:50,sold:false}];
let picks=new Set(),tag=false,checkout=0,sales=0,lastTransport='';
function render(){
 let total=[...new Set([...picks,...(tag?(run.shopUpgradesUI?.carts[1]||[]):[])])].reduce((s,i)=>s+run.shop[i].price,0);
 app.innerHTML='<div class="page shop-compact '+(tag?'tag-shop':'')+'"><div class="shop-layout"><div class="shop-stock"><div class="shop-product" id="badge-tile"><div class="product-art" data-shop-item="0" style="position:relative;width:250px;height:300px"><button id="badge-checkbox" style="position:absolute;right:0;bottom:0;width:34px;height:32px">□</button></div></div></div><aside><div class="shop-balance">'+run.gold+' coins</div>'+(tag?'':'<h3 class="mod-shop-heading">Specials</h3><div class="mod-shop-items">'+run.shop.map((x,i)=>x.kind==='mod'?'<div class="shop-product"><div data-shop-item="'+i+'"><button data-do="select-purchase" data-index="'+i+'" aria-checked="'+picks.has(i)+'">Native check</button></div></div>':'').join('')+'</div>')+'<button class="shop-buy" '+(tag?'data-tag="shop-lock" data-intent="buy"':'data-do="buy-selected"')+' '+(!total?'disabled':'')+'>BUY <strong>'+total+'</strong></button><div class="shop-reference-buttons"><button>Relics</button></div></aside></div></div>';
}
function activate(e){const el=e.target.closest("[data-do],[data-tag]");if(!el)return;const a=el.dataset.do||el.dataset.tag;
 if(a==="select"||a==="select-purchase"){const i=+el.dataset.index;if(picks.has(i))picks.delete(i);else picks.add(i);if(tag)run.shopUpgradesUI.carts[0]=[...picks];render();}
 else if(a==="relic-lock"&&+el.dataset.index<=-(2**50)&&+el.dataset.index>-(2**51)){
   const m=run.shopPawnUI, token=+el.dataset.index, idx=(-(2**50)-token)%65536;
   if(run.selected.includes(idx)||m.codes[idx]==="0")throw Error("Protected sale attempt");
   const price=+m.codes[idx];const transport=el.dataset.tag?"tag":"solo";
   setTimeout(()=>{if(run.shopPawnUI.nonce!==m.nonce)return;sales++;lastTransport=transport;
   run.gold+=price;run.pool.splice(idx,1);run.selected=run.selected.map(j=>j-(j>idx));run.deck_slots=run.deck_slots.map(slot=>slot.map(([j,id])=>[j-(j>idx),id]));run.shopPawnUI={...m,nonce:m.nonce+1,codes:m.codes.slice(0,idx)+m.codes.slice(idx+1),remaining:m.remaining-1};render();},100);}
 else if(a==="buy-selected"||a==="shop-lock"){checkout++;for(const i of picks){const row=run.shop[i];run.gold-=row.price;row.sold=true;run.shop_upgrades_levels??={};run.shop_upgrades_levels[row.upgrade_track]=row.upgrade_rank;}picks.clear();if(tag)run.shopUpgradesUI.carts[0]=[];render();}
}
document.addEventListener("click",activate,true);
const pixel="data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jKOcAAAAASUVORK5CYII=";
const cards=[{id:100,name:"Spare Alpha",type:"Effect Monster"},{id:200,name:"Active Beta",type:"Trap Card"},{id:300,name:"Ultra Gamma",type:"Fusion Monster"},{id:400,name:"Saved Delta",type:"Spell Card"},...Array.from({length:51},(_,i)=>({id:501+i,name:"Zed "+String(i).padStart(2,"0"),type:"Normal Monster"}))];
const api={state:()=>({run}),content:()=>({characters:[{}],cards}),asset:path=>path.includes("/300.jpg")||path.includes("/501.jpg")?"bad-local-image.jpg":pixel};
let lazyReads=0;const nativeImages=new Map([[300,()=>{lazyReads++;return pixel}]]);render();install(api,document,async()=>nativeImages);
const wait=()=>new Promise(r=>setTimeout(r,300));const expect=(value,msg)=>{if(!value)throw Error(msg)};
try{
 await wait();
 expect(document.querySelector("[data-shop-upgrades-open]"),"missing shop button");
 const badge=document.querySelector("[data-su-stock-label]"), art=document.querySelector(".product-art"), check=document.querySelector("#badge-checkbox");
 expect(badge&&badge.textContent.includes("Bargain")&&badge.textContent.includes("30%"),"missing bargain stock badge");
 expect(parseFloat(getComputedStyle(badge).fontSize)>=13,"badge font is still too small");
 expect(badge.getBoundingClientRect().right<=check.getBoundingClientRect().left,"full-width badge overlaps checkbox");
 art.style.width="112px";await wait();
 expect(badge.getBoundingClientRect().right<=check.getBoundingClientRect().left,"narrow badge overlaps checkbox");
 expect(getComputedStyle(badge).pointerEvents==="none","badge intercepts clicks");
 art.style.width="250px";await wait();
 expect(document.querySelectorAll("[data-shop-upgrades-hidden]").length===3,"only upgrades hidden");
 expect(!document.querySelector(".mod-shop-items").hasAttribute("data-shop-upgrades-hide-section"),"other mod's section hidden");
 document.querySelector("[data-shop-upgrades-open]").click();
 await wait();expect(document.querySelector("dialog[open]"),"popup not open");
 expect(document.querySelector("[data-su-track=relic]").textContent.includes("25"),"incorrect price");
 expect(document.querySelectorAll("[data-su-info]").length===10,"missing upgrade info buttons");
 for(const item of document.querySelectorAll("[data-su-info]")){
   expect(item.title.length>50&&item.getAttribute("aria-controls"),"missing hover help");
 }
 const bargain=()=>document.querySelector("[data-su-info=bargain]");
 bargain().focus();bargain().click();await wait();
 expect(!document.querySelector("#su-help-bargain").hidden&&document.querySelector("#su-help-bargain").textContent.includes("30%"),"bargain help not shown");
 expect(picks.size===0&&checkout===0,"info click selected a shop product");
 expect(document.activeElement===bargain(),"keyboard focus lost after help opens");
 run.gold=421;render();await wait();
 expect(!document.querySelector("#su-help-bargain").hidden&&document.activeElement===bargain(),"help or focus lost on native render");
 document.querySelector("[data-su-info=reroll]").click();await wait();
 expect(document.querySelector("#su-help-bargain").hidden&&!document.querySelector("#su-help-reroll").hidden,"help panels did not switch");
 expect(document.querySelector("[data-su-info=reroll]").closest(".su-card").textContent.includes("Next: 10% off"),"incorrect reroll percentage");
 document.querySelector("[data-su-info=reroll]").click();await wait();
 expect(document.querySelector("#su-help-reroll").hidden,"help not collapsible");
 run.gold=420;render();await wait();
 document.querySelector("[data-su-track=relic]").click();await wait();expect(picks.has(1),"solo native cart not selected");
 expect(document.querySelector("[data-su-track=relic]").textContent.includes("Remove"),"selection state stale");
 document.querySelector("[data-su-buy]").click();await wait();
 expect(checkout===1&&run.gold===395&&run.shop_upgrades_levels.relic===1,"solo checkout or close failed");
 tag=true;run.history_mode="tag";run.shopUpgradesUI={seat:0,carts:[[],[0]],locks:[null,null],paused:false,choosing:false,revision:1,config:{percent:50,caps:{relic:5,single:3,pack:1}}};render();await wait();
 document.querySelector("[data-shop-upgrades-open]").click();await wait();
 expect(document.querySelector("[data-su-buy]").disabled,"partner normal card incorrectly enabled upgrade checkout");
 expect(document.querySelector("[data-su-content]").textContent.includes("Tier 1/5"),"host options cap not displayed");
 run.shopUpgradesUI.carts[1]=[3];render();await wait();
 expect(!document.querySelector("[data-su-buy]").disabled,"partner upgrade did not enable shared checkout");
 expect(document.querySelector("[data-su-track=pack]").disabled,"partner selection allowed");
 document.querySelector("[data-su-track=single]").click();await wait();expect(picks.has(2),"Tag native selection proxy failed");
 expect(document.querySelector("[data-su-track=single]").textContent.includes("Remove"),"Tag selection state stale");
 document.querySelector("[data-su-buy]").click();await wait();expect(checkout===2&&run.shop_upgrades_levels.single===1,"Tag checkout did not use native button");
 // Render a large collection in the actual Pawn Shop dialog. One protected
 // active copy and one saved-deck copy must remain hidden even if quoted.
 run.shop_upgrades_levels.pawn=0;
 run.pool=[100,100,200,300,400,...cards.slice(4).map(c=>c.id)];
 run.selected=[2];run.deck_slots=[[[4,400]]];
 run.shopPawnUI={ready:true,nonce:31,cap:10,remaining:10,codes:"33353"+"3".repeat(51)};
 run.shopUpgradesUI.carts=[[],[]];render();await wait();
 document.querySelector("[data-shop-upgrades-open]").click();await wait();
 expect(document.querySelector("[data-su-pawn-open]"),"tier zero Pawn Shop is not accessible");
 expect(document.querySelector("[data-su-info=pawn]").closest(".su-card").textContent.includes("10 card sales per visit"),"free quota not shown");
 document.querySelector("[data-su-pawn-open]").click();expect(document.querySelector("[data-su-pawn-gallery]"),"click did not switch to gallery");await wait();
 const tiles=()=>[...document.querySelectorAll(".su-pawn-tile")];
 expect(tiles().length===48,"gallery must page at 48 cards: "+tiles().length);
 expect(tiles()[0].textContent.includes("Spare Alpha")&&tiles()[0].textContent.includes("2 spare"),"grouped copies not shown");
 expect(!document.querySelector(".su-pawn-list").textContent.includes("Active Beta")&&!document.querySelector(".su-pawn-list").textContent.includes("Saved Delta"),"protected cards visible");
 expect(tiles()[0].querySelector("img").getAttribute("src")===pixel,"mod asset resolver not used");
 const stableImage=tiles()[0].querySelector("img");await wait();await wait();expect(tiles()[0].querySelector("img")===stableImage,"idle gallery rebuilt artwork");
 expect(tiles()[1].querySelector("img").getAttribute("src")===pixel&&lazyReads>0,"lazy installed mod image must override missing local card art");
 const missing=tiles()[2].querySelector("img");for(let i=0;i<4;i++)missing.dispatchEvent(new Event("error"));expect(tiles()[2].querySelector(".su-pawn-art").hasAttribute("data-su-no-art"),"missing art fallback did not terminate");
 const gallery=document.querySelector(".su-pawn-list");
 expect(getComputedStyle(gallery).gridTemplateColumns.split(" ").length>=2,"gallery not responsive");
 document.querySelector("[data-su-pawn-page='1']").click();await wait();
 expect(tiles().length===5,"wrong second-page count");
 document.querySelector("[data-su-pawn-page='-1']").click();await wait();
 const sort=()=>document.querySelector("[data-su-pawn-sort]");
 sort().value="price";sort().dispatchEvent(new Event("change",{bubbles:true}));await wait();
 expect(tiles()[0].textContent.includes("Ultra Gamma"),"price sort failed");
 const search=()=>document.querySelector("[data-su-pawn-search]");
 search().focus();search().value="Spare Alpha";search().dispatchEvent(new Event("input",{bubbles:true}));await wait();
 expect(tiles().length===1&&document.activeElement===search(),"search or focus not preserved");
 // Mark a grouped type as a favourite while its old sale quote is still visible.
 tiles()[0].querySelector("button").click();await wait();
 run.card_marks={"100":1};render();await wait();
 expect(tiles().length===0&&!document.querySelector("[data-su-pawn-confirm]"),"favourite or stale confirmation still visible");
 run.card_marks={"100":-1};render();await wait();
 expect(tiles().length===1&&tiles()[0].textContent.includes("2 spare")&&!document.querySelector("[data-su-pawn-confirm]"),"crossed mark should not protect spare cards or restore stale selection");
 tiles()[0].querySelector("button").click();await wait();
 expect(sales===0&&document.querySelector("[data-su-pawn-confirm]"),"sale must require confirmation");
 document.querySelector("[data-su-pawn-cancel]").click();await wait();
 expect(sales===0&&!document.querySelector("[data-su-pawn-confirm]"),"cancel sold a card");
 tiles()[0].querySelector("button").click();await wait();
 run.shopPawnUI.nonce++;render();await wait();
 expect(!document.querySelector("[data-su-pawn-confirm]"),"stale selection survived shared update");
 tiles()[0].querySelector("button").click();await wait();
 const goldBeforeSale=run.gold;
 document.querySelector("[data-su-pawn-confirm]").click();await wait();
 expect(sales===1&&lastTransport==="tag"&&run.gold===goldBeforeSale+3&&run.pool[run.selected[0]]===200&&tiles()[0].textContent.includes("1 spare"),"native Tag sale, deck or refreshed quantity failed");
 expect(document.querySelector(".su-pawn-allowance").textContent.includes("9 / 10"),"allowance not updated");
 // Multi-select across filters, quantity controls, and pages. The existing
 // protected copy and saved slot must survive all index remaps.
 const pick=()=>tiles()[0].querySelector("[data-su-pawn-pick]");
 run.pool.push(100);run.shopPawnUI.codes+="3";run.shopPawnUI.nonce++;render();await wait();
 pick().click();pick().click();await wait();
 expect(document.querySelector(".su-pawn-confirm").textContent.includes("2 cards selected")&&sales===1,"duplicate quantity selection failed");
 tiles()[0].querySelector("[data-su-pawn-minus]").click();await wait();
 expect(document.querySelector(".su-pawn-confirm").textContent.includes("1 card selected"),"decrement failed");
 pick().click();await wait();
 search().value="Ultra Gamma";search().dispatchEvent(new Event("input",{bubbles:true}));await wait();
 pick().click();await wait();
 expect(document.querySelector(".su-pawn-confirm").textContent.includes("3 cards selected")&&document.querySelector(".su-pawn-confirm").textContent.includes("11 coins"),"cross-search selection or total failed");
 search().value="";search().dispatchEvent(new Event("input",{bubbles:true}));await wait();
 document.querySelector("[data-su-pawn-page='1']").click();await wait();
 pick().click();await wait();
 expect(document.querySelector(".su-pawn-confirm").textContent.includes("4 cards selected"),"cross-page selection lost");
 const beforeBulk=run.gold;
 document.querySelector("[data-su-pawn-confirm]").click();
 for(let i=0;i<12;i++)await wait();
 expect(sales===5&&run.gold===beforeBulk+14&&run.shopPawnUI.remaining===5,"bulk confirmation did not sell exactly four copies");
 expect(run.pool[run.selected[0]]===200&&run.pool[run.deck_slots[0][0][0]]===400,"bulk sale damaged active or saved deck");
 expect(document.querySelector(".su-pawn-notice").textContent.includes("Sold 4 cards for 14 coins"),"bulk completion summary missing");
 // A partner sale changes the shared nonce/allowance. Stop before sending
 // another local sale, even when the remaining local card is still eligible.
 search().value="";search().dispatchEvent(new Event("input",{bubbles:true}));await wait();
 sort().value="name";sort().dispatchEvent(new Event("change",{bubbles:true}));await wait();
 tiles()[0].querySelector("[data-su-pawn-pick]").click();
 tiles()[1].querySelector("[data-su-pawn-pick]").click();
 const beforeStop=sales;
 document.querySelector("[data-su-pawn-confirm]").click();await wait();
 run.shopPawnUI={...run.shopPawnUI,nonce:run.shopPawnUI.nonce+1,remaining:run.shopPawnUI.remaining-1};run.gold+=3;render();
 for(let i=0;i<6;i++)await wait();
 expect(sales===beforeStop+1&&document.querySelector(".su-pawn-notice").textContent.includes("stopped"),"partner allowance change did not stop bulk sale");
 // Selection limited by shared quota and wallet, no overselling.
 run.shopPawnUI={...run.shopPawnUI,remaining:1,walletRoom:3,nonce:run.shopPawnUI.nonce+1};render();await wait();
 tiles()[0].querySelector("[data-su-pawn-pick]").click();await wait();
 expect(tiles().every(t=>t.querySelector("[data-su-pawn-pick]").disabled),"can select beyond wallet or shared allowance");
 document.querySelector("[data-su-pawn-cancel]").click();await wait();

 expect(document.querySelector(".su-pawn-list").scrollHeight>=document.querySelector(".su-pawn-list").clientHeight,"gallery overflow invalid");
 document.querySelector("[data-su-pawn-back]").click();await wait();
 expect(!document.querySelector("dialog").hasAttribute("data-su-pawn-gallery"),"gallery width leaked into upgrades");
 run.shop_upgrades_levels.pawn=1;run.shopPawnUI.cap=20;render();await wait();
 expect(document.querySelector("[data-su-info=pawn]").closest(".su-card").textContent.includes("20 card sales per visit"),"paid upgrade quota not shown");
 document.querySelector("[data-su-close]").click();await wait();
 document.querySelector("[data-shop-upgrades-open]").click();await wait();app.innerHTML="<div>Next duel</div>";await wait();
 expect(!document.querySelector("dialog[open]"),"stale popup across screens");
 document.body.dataset.result="PASS";
}catch(e){document.body.dataset.result="FAIL: "+e.stack}
`;
const browser=[process.env.BROWSER_PATH,process.platform==="win32"&&p.join(process.env["ProgramFiles(x86)"]||"C:/Program Files (x86)","Microsoft/Edge/Application/msedge.exe"),"/usr/bin/google-chrome","/usr/bin/chromium","/usr/bin/chromium-browser","/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"].filter(Boolean).find(x=>fs.existsSync(x));
if(!browser) throw Error("Chromium not installed; set BROWSER_PATH.");
const root=p.resolve(os.tmpdir()), dir=fs.mkdtempSync(p.join(root,"shop-upgrades-test-")),htmlFile=p.join(dir,"ui-test.html");
try {
 fs.writeFileSync(htmlFile,'<html><meta charset="utf-8"><style>body{background:#142b36;color:#defaff;font:16px Arial}.shop-layout{display:flex;gap:20px}aside{background:#10202e;padding:20px}.shop-stock{flex:1;padding:40px;background:#39505c}</style><body><div id="app"></div><script type="module">'+code+'\n'+test+'</script></body></html>');
 const result=spawnSync(browser,["--headless","--disable-gpu","--no-first-run","--no-default-browser-check","--disable-extensions","--disable-background-networking","--no-sandbox","--user-data-dir="+p.join(dir,"profile"),"--virtual-time-budget=45000","--dump-dom",pathToFileURL(htmlFile).href],{encoding:"utf8",timeout:45000,maxBuffer:8*1024*1024});
 const match=result.stdout?.match(/<body[^>]*data-result="([^"]+)"/);
 if(result.error||result.status!==0||match?.[1]!=="PASS") throw Error((match?.[1]||result.error||"Browser test failed: "+result.stderr)+" "+result.stdout?.match(/data-error="([^"]+)"/)?.[1]);
 console.log("PASS solo and Tag cart controls, all ten help descriptions and protected Pawn Shop multi-select and sequential solo/Tag sales, click/focus/rerender, configured tiers and popup lifecycle");
} finally {
 const resolved=p.resolve(dir);
 if(p.dirname(resolved)===root&&p.basename(resolved).startsWith("shop-upgrades-test-"))fs.rmSync(resolved,{recursive:true,force:true});
}
