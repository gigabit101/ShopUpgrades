// Presentation only. Every purchase uses a native cart item and native checkout.
const KEY="shop_upgrades_levels", PREFIX="shop_upgrades_", UI="shopUpgradesUI";
export const TRACKS=[
 {id:"relic",name:"Relic Shelf",icon:"✦",color:"#79dcf5",slots:1,unit:"relic slots",prices:[100,200,350]},
 {id:"single",name:"Card Display",icon:"▥",color:"#9be6b9",slots:2,unit:"single-card slots",prices:[60,120,200]},
 {id:"pack",name:"Booster Rack",icon:"▣",color:"#f5d283",slots:1,unit:"booster slots",prices:[80,160,260]}
];
const OPEN="data-shop-upgrades-open", TILE="data-shop-upgrades-hidden", SECTION="data-shop-upgrades-hide-section", MODAL="shop-upgrades-dialog";
const esc=x=>String(x??"").replace(/[&<>"']/g,m=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"})[m]);
export function ownedLevel(run,id){const v=run?.[KEY]?.[id];return Number.isInteger(v)?Math.max(0,Math.min(3,v)):0;}
export function upgradeOffer(run,track){
 const level=ownedLevel(run,track);
 if(level>=3)return null;
 const index=(run?.shop||[]).findIndex(x=>x?.kind==="mod"&&x.id===PREFIX+track+"_"+(level+1)&&x.upgrade_track===track&&x.upgrade_rank===level+1&&!x.sold);
 return index<0?null:{index,item:run.shop[index]};
}
export function install(api,doc=document){
 let popup=null,lastKey="",scheduled=false,timer=null,pending=new Map(),previousRun="";
 const style=doc.createElement("style");
 style.textContent=`
 [${TILE}],[${SECTION}]{display:none!important}
 [${OPEN}]{white-space:nowrap;border:1px solid #4eaac6!important;color:#c7f4ff!important;background:#173443!important;font-weight:700;padding:6px 10px!important}
 #${MODAL}{width:min(590px,calc(100vw - 32px));max-height:calc(100vh - 36px);overflow:auto;box-sizing:border-box;border:1px solid #52768a;border-radius:12px;padding:22px;background:#0d2632;color:#e6f4fa;box-shadow:0 20px 80px #000b;font:inherit}
 #${MODAL}::backdrop{background:rgba(0,9,15,.74)}
 #${MODAL} .su-header{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:5px}
 #${MODAL} h2{font-size:21px;margin:0;color:#f2fbff}
 #${MODAL} .su-balance{color:#ffdb86;font-weight:700}
 #${MODAL} .su-subtitle{color:#a0bbca;font-size:13px;line-height:1.4;margin:6px 0 16px}
 #${MODAL} .su-card{display:grid;grid-template-columns:48px 1fr auto;gap:12px;align-items:center;background:#132f40;border:1px solid #34596c;border-radius:9px;padding:12px;margin:9px 0}
 #${MODAL} .su-icon{font:700 24px system-ui;display:grid;place-items:center;width:48px;height:48px;border:1px solid currentColor;border-radius:9px;background:#0e2330}
 #${MODAL} h3{margin:0 0 4px;font-size:16px}
 #${MODAL} .su-detail{font-size:12px;color:#afd0dc;line-height:1.4}
 #${MODAL} .su-progress{display:flex;gap:4px;margin-top:7px}
 #${MODAL} .su-pip{width:22px;height:5px;border-radius:2px;background:#344f5d}
 #${MODAL} .su-pip.on{background:#71d8f4}
 #${MODAL} button{border:1px solid #407c99;background:#173b54;color:#d5f5ff;border-radius:5px;padding:9px 11px;font-weight:700;cursor:pointer;white-space:nowrap}
 #${MODAL} button:disabled{opacity:.48;cursor:not-allowed}
 #${MODAL} button.su-selected{border-color:#74deb6;background:#1d5449}
 #${MODAL} .su-footer{display:flex;justify-content:flex-end;gap:8px;align-items:center;margin-top:16px;flex-wrap:wrap}
 #${MODAL} .su-checkout{background:#1769af;border-color:#4ccaff;color:white}
 #${MODAL} .su-note{font-size:12px;color:#a8c1cd;line-height:1.4;margin:8px 0 0}
 @media(max-width:520px){#${MODAL}{padding:14px}#${MODAL} .su-card{grid-template-columns:35px 1fr;gap:8px}#${MODAL} .su-icon{width:35px;height:35px;font-size:19px}#${MODAL} .su-card button{grid-column:2;justify-self:start}}
 `;doc.head.append(style);
 const runNow=()=>api.state?.()?.run;
 const rootNow=()=>doc.querySelector(".shop-compact:not(.closed-shop-page) .shop-layout");
 const isTag=run=>run?.history_mode==="tag";
 const buyButton=run=>rootNow()?.querySelector(isTag(run)?'[data-tag="shop-lock"][data-intent="buy"]':'[data-do="buy-selected"]');
 const soloCheck=i=>rootNow()?.querySelector(`[data-shop-item="${i}"] [data-do="select-purchase"]`);
 const runKey=r=>[r?.started_at,r?.loop,r?.round,r?.shop_rerolls,r?.shop_visit_rerolls].join(":");
 function selected(run,offer){
   if(!isTag(run))return soloCheck(offer.index)?.getAttribute("aria-checked")==="true";
   const m=run[UI],server=!!m?.carts?.[m.seat]?.includes(offer.index),p=pending.get(offer.item.id);
   if(p&&p.until>Date.now()&&p.selected!==server)return p.selected;
   if(p)pending.delete(offer.item.id);return server;
 }
 function partner(run,i){const m=run[UI];return !!m?.carts?.[1-m.seat]?.includes(i)}
 function canSelect(run,offer,sel){
   if(!offer)return false;
   if(!isTag(run)){const native=soloCheck(offer.index);return !!native&&!native.disabled&&(sel||run.gold>=offer.item.price);}
   const m=run[UI],c=api.content?.()?.characters?.[run.character];if(!m||m.paused||m.choosing||m.locks?.[m.seat]||partner(run,offer.index)||c?.copycat||c?.engine_deck)return false;
   const indexes=new Set((m.carts||[]).flat());
   for(const p of pending.values())if(p.until>Date.now()){if(p.selected)indexes.add(p.index);else indexes.delete(p.index)}
   const total=[...indexes].reduce((sum,i)=>sum+(run.shop[i]?.price||0),0);
   return sel||total+offer.item.price<=run.gold;
 }
 function toggle(run,offer,sel){
   if(!canSelect(run,offer,sel))return;
   if(!isTag(run))soloCheck(offer.index)?.click();
   else{
     // Native Tag selection owns validation, queueCart, multiplayer transport and lock.
     const proxy=doc.createElement("button");proxy.type="button";proxy.hidden=true;proxy.dataset.tag="select";proxy.dataset.index=String(offer.index);doc.body.append(proxy);
     pending.set(offer.item.id,{index:offer.index,selected:!sel,until:Date.now()+2000});
     try{proxy.click()}finally{proxy.remove()}
   }
   lastKey="";schedule();
 }
 function renderPopup(){
   const run=runNow();if(!popup?.open||!run||!rootNow())return;
   const btn=buyButton(run),total=btn?.querySelector("strong")?.textContent||"";
   const data=TRACKS.map(t=>{const level=ownedLevel(run,t.id),offer=upgradeOffer(run,t.id),sel=!!offer&&selected(run,offer),other=!!offer&&partner(run,offer.index);
      return {t,level,offer,sel,other,enabled:canSelect(run,offer,sel)};});
   const fingerprint=JSON.stringify([run.gold,total,btn?.disabled,data.map(d=>[d.level,d.offer?.item.id,d.offer?.item.price,d.sel,d.other,d.enabled]),run[UI]?.locks]);
   if(fingerprint===lastKey)return;lastKey=fingerprint;
   popup.querySelector("[data-su-content]").innerHTML=`
     <div class="su-header"><h2>Shop upgrades</h2><span class="su-balance">${Number(run.gold||0).toLocaleString()} coins</span></div>
     <p class="su-subtitle">Permanent for this run. Purchased slots appear now and remain on future shops and rerolls.</p>
     ${data.map(({t,level,offer,sel,other,enabled})=>{
       const label=level===3?"MAXIMUM":other?"Partner selected":sel?"Remove from cart":offer?`${offer.item.price} coins · Add`:"Next restock";
       return `<section class="su-card"><span class="su-icon" style="color:${t.color}">${t.icon}</span><div>
       <h3>${t.name} <span class="su-detail">Tier ${level}/3</span></h3>
       <div class="su-detail">+${level*t.slots} ${t.unit} active${level<3?` · Next: +${(level+1)*t.slots} total`:" · Fully upgraded"}</div>
       <div class="su-progress" aria-hidden="true">${[1,2,3].map(n=>`<i class="su-pip ${n<=level?"on":""}"></i>`).join("")}</div></div>
       <button type="button" data-su-track="${t.id}" class="${sel?"su-selected":""}" ${!enabled?"disabled":""}>${esc(label)}</button></section>`;
     }).join("")}
     <p class="su-note">${isTag(run)?"Shared team upgrades. Add to the cart and both players press the normal Buy button.":"Add upgrades to the normal shop cart."} One tier per track per stock; next tiers appear after restocking.</p>
     <div class="su-footer"><button type="button" data-su-close>Close</button><button type="button" class="su-checkout" data-su-buy ${!btn||btn.disabled?"disabled":""}>Checkout selected${total?" · "+esc(total):""}</button></div>`;
 }
 function open(){
   if(popup?.open||!rootNow())return;
   if(!popup){
     popup=doc.createElement("dialog");popup.id=MODAL;popup.setAttribute("aria-label","Shop upgrades");const content=doc.createElement("div");content.setAttribute("data-su-content","");popup.append(content);doc.body.append(popup);
     popup.addEventListener("click",e=>{const target=e.target.closest("button");if(!target)return;
       if(target.hasAttribute("data-su-close")){popup.close();return}
       if(target.hasAttribute("data-su-buy")){const btn=buyButton(runNow());if(!btn||btn.disabled)return;popup.close();btn.click();return}
       if(target.dataset.suTrack){const run=runNow(),offer=upgradeOffer(run,target.dataset.suTrack);if(offer)toggle(run,offer,selected(run,offer))}
     });
     popup.addEventListener("close",()=>{lastKey="";if(timer){clearInterval(timer);timer=null}});
   }
   lastKey="";popup.showModal();renderPopup();timer=setInterval(renderPopup,220);
 }
 function scan(){
   scheduled=false;const run=runNow(),root=rootNow();
   if(!root||!run){if(popup?.open)popup.close();pending.clear();previousRun="";return}
   const key=runKey(run);if(key!==previousRun){previousRun=key;pending.clear()}
   const buttons=root.querySelector(".shop-reference-buttons");
   if(buttons&&!buttons.querySelector("["+OPEN+"]")){const button=doc.createElement("button");button.type="button";button.setAttribute(OPEN,"");button.textContent="Shop upgrades";button.addEventListener("click",open);buttons.prepend(button)}
   if(!isTag(run)){
     for(const tile of root.querySelectorAll(".mod-shop-items [data-shop-item]")){
       const item=run.shop?.[Number(tile.dataset.shopItem)],product=tile.closest(".shop-product");
       if(!product)continue;
       if(item?.kind==="mod"&&String(item.id||"").startsWith(PREFIX))product.setAttribute(TILE,"");else product.removeAttribute(TILE);
     }
     const section=root.querySelector(".mod-shop-items"),products=section?[...section.querySelectorAll(".shop-product")]:[];
     if(section){const hide=products.length>0&&products.every(p=>p.hasAttribute(TILE));const heading=section.previousElementSibling;
       section.toggleAttribute(SECTION,hide);if(heading?.classList.contains("mod-shop-heading"))heading.toggleAttribute(SECTION,hide);}
   }
   renderPopup();
 }
 function schedule(){if(!scheduled){scheduled=true;queueMicrotask(scan)}}
 const observer=new MutationObserver(records=>{if(records.some(r=>!popup||!popup.contains(r.target)))schedule()});
 observer.observe(doc.body,{childList:true,subtree:true});schedule();
 const cleanup=()=>{observer.disconnect();if(timer)clearInterval(timer);if(popup?.open)popup.close();popup?.remove();style.remove()};
 addEventListener("pagehide",cleanup,{once:true});return cleanup;
}
export default install;
