// Presentation only. Every purchase uses a native cart item and native checkout.
const KEY="shop_upgrades_levels", PREFIX="shop_upgrades_", UI="shopUpgradesUI";
export const TRACKS=[
 {id:"relic",name:"Relic Shelf",icon:"✦",color:"#79dcf5",slots:1,unit:"relic slots",prices:[25,100,175,275,400]},
 {id:"single",name:"Card Display",icon:"▥",color:"#9be6b9",slots:2,unit:"single-card slots",prices:[15,60,100,150,225]},
 {id:"pack",name:"Booster Rack",icon:"▣",color:"#f5d283",slots:1,unit:"booster slots",prices:[20,80,130,200,300]},
 {id:"bargain",name:"Bargain Bin",icon:"◇",color:"#f3bc72",slots:1,unit:"discounted slots",prices:[20,80,140]},
 {id:"specialist",name:"Specialist Counter",icon:"◎",color:"#7adcd0",slots:1,unit:"deck-matched slots",prices:[28,110,180]},
 {id:"premium",name:"Premium Display",icon:"★",color:"#e7c181",slots:1,unit:"premium slots",prices:[35,140,225]},
 {id:"reservation",name:"Reservation Desk",icon:"🔒",color:"#afc9f8",slots:1,unit:"reservations",prices:[25,100,175]},
 {id:"reroll",name:"Reroll Pass",icon:"⟳",color:"#abb9fd",slots:10,unit:"% off paid rerolls",prices:[25,100,175]},
 {id:"workshop",name:"Pack Workshop",icon:"▤",color:"#c5a3f6",slots:1,unit:"cards per booster",prices:[35,140,225]},
 {id:"pawn",name:"Pawn Shop",icon:"₵",color:"#f6c77c",slots:10,base:10,unit:"card sales per visit",prices:[15,40,75]}
];
export const UPGRADE_HELP={
 relic:"Adds 1 extra eligible relic offer per tier to the current shop and every future stock. If the relic pool is exhausted, fewer offers may appear.",
 single:"Adds 2 extra eligible single-card offers per tier to the current shop and future stocks. The normal card and copy limits still apply.",
 pack:"Adds 1 extra booster pack offer per tier to the current shop and future stocks, where eligible packs are available.",
 bargain:"Adds 1 extra eligible card or relic offer per tier at 30% off its usual shop price. Bargain stock is marked in the shop.",
 specialist:"Adds 1 extra single-card offer per tier matching the dominant archetypes in your selected deck. One-off tech cards do not qualify. In Tag, offers alternate between teammates when eligible matches exist; no unrelated filler.",
 premium:"Adds 1 extra premium offer per tier: an eligible Ultra Rare card or rare relic. No ordinary filler if the premium pool runs out.",
 reservation:"Reserve 1 single card or booster per tier using the lock button on its shop tile. Reserved items keep their advertised prices through rerolls and later shops, while eligible. Buying or releasing an item frees its reservation.",
 reroll:"Reduces paid shop reroll costs by 10% per tier, up to 30%. Free rerolls stay free. The discount applies to future paid rerolls immediately.",
 workshop:"Adds 1 extra eligible card per tier to ordinary shop boosters. Already reserved, revealed, forced, random-seeded and custom-layout packs are excluded. The price stays the same.",
 pawn:"Sell spare cards for 3 coins each or 5 coins for Ultra Rares. 10 sales are available from the first shop without buying an upgrade; each upgrade permits 10 more sales per shop visit (shared in Tag); rerolls do not reset the allowance. Active and saved decks, signature cards, golden cards, misprints and starred favourites are protected."
};
export function tierSummary(track,level,cap){
 const end=cap===0?"Disabled":level>=cap?"Fully upgraded":null;
 if(track.id==="pawn"){const n=cap===0?0:track.base+level*track.slots;return cap===0?"Disabled":`${n} card sales per visit · ${end||"Next: "+(n+track.slots)+" total"}`;}
 if(track.id==="reroll")return `${level*10}% off paid rerolls${end?" · "+end:` · Next: ${(level+1)*10}% off`}`;
 return `+${level*track.slots} ${track.unit} active${end?" · "+end:` · Next: +${(level+1)*track.slots} total`}`;
}
const OPEN="data-shop-upgrades-open", TILE="data-shop-upgrades-hidden", SECTION="data-shop-upgrades-hide-section", MODAL="shop-upgrades-dialog";
const esc=x=>String(x??"").replace(/[&<>"']/g,m=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"})[m]);
const PERCENTS=[25,50,75,100,125,150,200];
const maxFor=id=>TRACKS.find(t=>t.id===id)?.prices.length||0;
const choose=(v,values,fallback)=>values.find(n=>["string","number"].includes(typeof v)&&String(n)===String(v))??fallback;
export function configFor(run,options={}){
 const server=run?.[UI]?.config;
 return {percent:choose(server?.percent??options?.price_percent,PERCENTS,100),caps:Object.fromEntries(TRACKS.map(t=>[t.id,choose(server?.caps?.[t.id]??options?.[t.id+"_tiers"],Array.from({length:t.prices.length+1},(_,i)=>i),3)]))};
}
export function ownedLevel(run,id){const v=run?.[KEY]?.[id];return Number.isInteger(v)?Math.max(0,Math.min(maxFor(id),v)):0;}
export function upgradeOffer(run,track){
 const level=ownedLevel(run,track);
 if(level>=maxFor(track))return null;
 const index=(run?.shop||[]).findIndex(x=>x?.kind==="mod"&&x.id===PREFIX+track+"_"+(level+1)&&x.upgrade_track===track&&x.upgrade_rank===level+1&&!x.sold);
 return index<0?null:{index,item:run.shop[index]};
}
// The native deck UI uses the live cardImages registry. Installed card packs
// can store lazily decoded art there without exposing any assets/cards JPG.
// Resolve the registry from the application's own current module import,
// rather than hardcoding a minified export name or reading another mod's files.
export function cardRegistryBinding(source){
 for(const m of String(source).matchAll(/import\s*\{([^}]+)\}\s*from\s*["']\.\/(client-mod-loader-[A-Za-z0-9_-]+\.js)["']/g)){
   const binding=m[1].match(/(?:^|,)\s*([\w$]+)\s+as\s+cardImages\s*(?:,|$)/);
   if(binding)return {file:m[2],name:binding[1]};
 }
 // Unbundled native builds expose the named export directly.
 if(/from\s*["']\.\/card-assets\.js["']/.test(source))
   return {file:"card-assets.js",name:"cardImages"};
 return null;
}
export async function loadCardRegistry(doc,fetchImpl=globalThis.fetch,importImpl=url=>import(url)){
 try{
   const entry=new URL("mobile.js",doc.baseURI),response=await fetchImpl(entry.href);
   if(!response.ok)return null;
   const binding=cardRegistryBinding(await response.text());
   if(!binding)return null;
   const url=new URL(binding.file,entry);
   // Only reuse the game's own local bundle; never import third-party URLs.
   if(url.origin!==entry.origin)return null;
   const module=await importImpl(url.href),registry=module[binding.name];
   return registry instanceof Map?registry:null;
 }catch{return null}
}
export function install(api,doc=document,getRegistry=()=>loadCardRegistry(doc)){
  const stopReleaseLink=installGithubReleaseLink(doc);
 let popup=null,lastKey="",scheduled=false,timer=null,pending=new Map(),previousRun="",helpTrack=null,pawnOpen=false,pawnSearch="",pawnSort="name",pawnPage=0,pawnSelected=new Set(),pawnNonce=null,pawnBatch=null,pawnNotice="",pawnCardsRef=null,nativeCardImages=null,registryRequest=null;
 const style=doc.createElement("style");
 style.textContent=`
 [${TILE}],[${SECTION}]{display:none!important}
 [data-su-stock-label]{position:absolute;bottom:3px;left:4px;right:38px;margin-inline:auto;width:max-content;max-width:calc(100% - 42px);box-sizing:border-box;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;pointer-events:none;padding:3px 7px;font-size:clamp(13px,1.15vw,15px);line-height:1.2;font-weight:800;letter-spacing:.1px;color:#ffe3a1;background:#0d2632f5;border:1px solid #d7b866;border-radius:5px;text-shadow:0 1px 2px #000;z-index:2}
 [${OPEN}]{white-space:nowrap;border:1px solid #4eaac6!important;color:#c7f4ff!important;background:#173443!important;font-weight:700;padding:6px 10px!important}
 #${MODAL}{width:min(1000px,calc(100vw - 32px));max-height:calc(100vh - 36px);overflow:auto;box-sizing:border-box;border:1px solid #52768a;border-radius:12px;padding:22px;background:#0d2632;color:#e6f4fa;box-shadow:0 20px 80px #000b;font:inherit}
 #${MODAL}::backdrop{background:rgba(0,9,15,.74)}
 #${MODAL} .su-header{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:5px}
 #${MODAL} h2{font-size:21px;margin:0;color:#f2fbff}
 #${MODAL} .su-balance{color:#ffdb86;font-weight:700}
 #${MODAL} .su-subtitle{color:#a0bbca;font-size:13px;line-height:1.4;margin:6px 0 16px}
 #${MODAL} .su-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:9px;}
 #${MODAL} .su-card{display:grid;grid-template-columns:42px 1fr;gap:9px;align-items:center;background:#132f40;border:1px solid #34596c;border-radius:9px;padding:12px;margin:0}
 #${MODAL} .su-card button{grid-column:2;justify-self:start;max-width:100%;white-space:normal}
 #${MODAL} .su-icon{font:700 24px system-ui;display:grid;place-items:center;width:48px;height:48px;border:1px solid currentColor;border-radius:9px;background:#0e2330}
 #${MODAL} h3{margin:0 0 4px;font-size:16px}
 #${MODAL} .su-title{display:flex;align-items:center;gap:6px;flex-wrap:wrap}
 #${MODAL} .su-title h3{min-width:0}
 #${MODAL} button.su-info{display:inline-grid;place-items:center;flex:none;width:24px;height:24px;padding:0!important;border-radius:50%!important;border:1px solid #629bac!important;background:#11303e!important;color:#bdeaf7!important;font:700 14px/1 system-ui!important;clip-path:none!important;text-transform:none!important;box-shadow:none!important;align-self:flex-start}
 #${MODAL} button.su-info:hover,#${MODAL} button.su-info:focus-visible,#${MODAL} button.su-info[aria-expanded=true]{background:#245366!important;border-color:#9deaff!important;color:#fff!important}
 #${MODAL} .su-help{grid-column:1/-1;font-size:13px;line-height:1.45;color:#d9eaf2;background:#0e2533;border:1px solid #456777;border-radius:6px;padding:10px 12px}
 #${MODAL} .su-help[hidden]{display:none!important}
 #${MODAL}[data-su-pawn-gallery]{width:min(1120px,calc(100vw - 32px));scrollbar-color:#52768a #0c202c;scrollbar-width:thin}
 #${MODAL}[data-su-pawn-gallery] [data-su-content]{display:flex;flex-direction:column;max-height:calc(100vh - 84px)}
 #${MODAL}[data-su-pawn-gallery] [data-su-content]>:not(.su-pawn-list){flex:none}
 #${MODAL}[data-su-pawn-gallery] .su-footer{position:static;margin-top:10px;padding:5px 0 0}
 #${MODAL} .su-pawn-toolbar{display:flex;flex-wrap:wrap;align-items:center;gap:10px;margin:12px 0}
 #${MODAL} .su-pawn-search{flex:1;min-width:160px;padding:10px;color:#eef9ff;background:#132f40;border:1px solid #52768a;border-radius:6px;box-sizing:border-box;font:inherit}
 #${MODAL} .su-pawn-sort{min-width:145px;padding:9px;color:#eef9ff;background:#132f40;border:1px solid #52768a;border-radius:6px;font:inherit}
 #${MODAL} .su-pawn-allowance{display:flex;align-items:center;justify-content:space-between;gap:12px;background:#122e3b;border:1px solid #34596c;border-radius:8px;padding:10px 13px}
 #${MODAL} .su-pawn-allowance strong{font-size:18px;color:#9ae6f2}
 #${MODAL} .su-pawn-meter{flex:0 1 180px;height:8px;border-radius:5px;background:#294758;overflow:hidden}
 #${MODAL} .su-pawn-meter span{display:block;height:100%;background:#69d8c1;border-radius:5px}
 #${MODAL} .su-pawn-list{flex:1 1 auto;min-height:80px;max-height:min(53vh,540px);overflow:auto;overscroll-behavior:contain;display:grid;grid-template-columns:repeat(auto-fill,minmax(138px,1fr));align-content:start;gap:10px;padding:3px 5px 6px 2px;scrollbar-color:#52768a #0c202c;scrollbar-width:thin}
 #${MODAL} .su-pawn-tile{display:flex;flex-direction:column;min-width:0;gap:7px;padding:8px;background:#132f40;border:1px solid #34596c;border-radius:8px;text-align:center}
 #${MODAL} .su-pawn-tile[data-su-chosen]{border-color:#8ce8ff;box-shadow:0 0 0 1px #8ce8ff;background:#194458}
 #${MODAL} .su-pawn-art{position:relative;display:grid;place-items:center;aspect-ratio:59/86;border-radius:5px;background:#0a1c28;overflow:hidden}
 #${MODAL} .su-pawn-art img{width:100%;height:100%;object-fit:contain;display:block;min-width:0;min-height:0;}
 #${MODAL} .su-pawn-art .su-pawn-placeholder{display:none;position:absolute;inset:0;place-content:center;padding:10px;color:#9ebdce;font-size:13px;font-weight:600}
 #${MODAL} .su-pawn-art[data-su-no-art] .su-pawn-placeholder{display:grid}
 #${MODAL} .su-pawn-art[data-su-no-art] img{display:none}
 #${MODAL} .su-pawn-count{position:absolute;top:5px;right:5px;background:#0b2535ef;border:1px solid #5d9eab;border-radius:5px;color:#d4f8fc;font-size:12px;font-weight:800;padding:3px 5px;z-index:1}
 #${MODAL} .su-pawn-name{font-size:13px;line-height:1.25;min-height:2.5em;display:flex;align-items:center;justify-content:center;overflow-wrap:anywhere;flex:1;color:#e6f4fa}
 #${MODAL} .su-pawn-type{font-size:11px;color:#a2c2d0;line-height:1.3;overflow-wrap:anywhere}
 #${MODAL} .su-pawn-tile button{width:100%;padding:8px 4px;white-space:normal;font-size:12px;min-height:35px;color:#ffe29a}
 #${MODAL} .su-pawn-tile[data-su-ultra] button{border-color:#c5a961;background:#403722;color:#fff0b6}
 #${MODAL} .su-pawn-empty{grid-column:1/-1;text-align:center;padding:28px 16px;color:#bad3de}
 #${MODAL} .su-pawn-pagination{display:flex;align-items:center;justify-content:space-between;gap:8px;color:#afcbd7;font-size:13px;margin-top:9px}
 #${MODAL} .su-pawn-pagination div{display:flex;gap:6px}
 #${MODAL} .su-pawn-confirm{position:static;background:#102f3e;border:1px solid #75c9dc;border-radius:8px;padding:10px;margin-top:10px;display:flex;flex-wrap:wrap;align-items:center;gap:10px}
 #${MODAL} .su-pawn-confirm strong{flex:1;min-width:160px}
 #${MODAL} .su-pawn-quantity{display:flex;gap:5px;align-items:center}
 #${MODAL} .su-pawn-quantity [data-su-pawn-minus]{width:34px;flex:none;padding:6px}
 #${MODAL} .su-pawn-quantity [data-su-pawn-pick]{flex:1;min-width:0}
 #${MODAL} .su-pawn-notice{color:#ffdf9b;font-size:13px;margin:6px 0 0}
 #${MODAL} .su-pawn-quantity button[aria-pressed=true]{border-color:#8ce8ff;background:#195269;color:#d5faff}
 #${MODAL} .su-pawn-confirm button[data-su-pawn-confirm]{color:#ffdfa0;border-color:#cbac60;background:#443722}
 @media(max-width:600px){#${MODAL} .su-pawn-list{grid-template-columns:repeat(auto-fill,minmax(112px,1fr));gap:6px}#${MODAL} .su-pawn-tile{padding:5px}#${MODAL} .su-pawn-meter{flex-basis:80px}#${MODAL} .su-pawn-sort{min-width:110px}#${MODAL} .su-pawn-toolbar{gap:6px}}
 #${MODAL} .su-detail{font-size:12px;color:#afd0dc;line-height:1.4}
 #${MODAL} .su-progress{display:flex;gap:4px;margin-top:7px}
 #${MODAL} .su-pip{width:22px;height:5px;border-radius:2px;background:#344f5d}
 #${MODAL} .su-pip.on{background:#71d8f4}
 #${MODAL} button{border:1px solid #407c99;background:#173b54;color:#d5f5ff;border-radius:5px;padding:9px 11px;font-weight:700;cursor:pointer;white-space:nowrap}
 #${MODAL} button:disabled{opacity:.48;cursor:not-allowed}
 #${MODAL} button.su-selected{border-color:#74deb6;background:#1d5449}
 #${MODAL} .su-footer{position:sticky;bottom:-22px;background:#0d2632;padding:12px 0;display:flex;justify-content:flex-end;gap:8px;align-items:center;margin-top:16px;flex-wrap:wrap}
 #${MODAL} .su-checkout{background:#1769af;border-color:#4ccaff;color:white}
 #${MODAL} .su-note{font-size:12px;color:#a8c1cd;line-height:1.4;margin:8px 0 0}
 @media(max-width:660px){#${MODAL} .su-grid{grid-template-columns:1fr}}
 @media(max-width:520px){#${MODAL}{padding:14px}#${MODAL} .su-card{grid-template-columns:35px 1fr;gap:8px}#${MODAL} .su-icon{width:35px;height:35px;font-size:19px}#${MODAL} .su-card button{grid-column:2;justify-self:start}}
 `;doc.head.append(style);
 const cleanupReservation=installReservation(api,doc);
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
 function upgradeInCart(run){
   return TRACKS.some(t=>{const offer=upgradeOffer(run,t.id);return offer&&(selected(run,offer)||(isTag(run)&&partner(run,offer.index)));});
 }
 function nativeArt(id){
   try{
     let src=nativeCardImages?.get(id);
     // Older unbundled maps may retain a lazy function rather than resolving
     // it in Map.get. Both representations are owned by the native loader.
     if(typeof src==="function")src=src();
     return typeof src==="string"&&src.length?src:"";
   }catch{return ""}
 }
 function requestCardRegistry(){
   if(registryRequest)return;
   registryRequest=Promise.resolve().then(getRegistry).then(registry=>{
     if(registry instanceof Map){nativeCardImages=registry;lastKey="";renderPopup()}
   }).catch(()=>{});
 }
 function pawnArtwork(row){
   const id=Number(row.cid);
   if(!Number.isSafeInteger(id)||id<=0)return {src:"",fallback:[]};
   const full="assets/cards/"+id+".jpg",thumb="assets/cards-thumb/"+id+".jpg";
   let resolved=full;
   try{resolved=api.asset?.(full)||full}catch{}
   const own=row.card?.image;
   const safeOwn=typeof own==="string"&&(/^(blob:|data:image\/(?:png|jpeg|webp);base64,)/i.test(own)||/^assets\/cards\/[^/]+\.(?:jpg|png|webp)$/i.test(own))?own:"";
   // Live native map is authoritative for installed packed/custom art.
   // A regular path is lower priority than an actual mod-provided image.
   const live=nativeArt(id);
   const sources=[live!==full?live:"",resolved!==full?resolved:"",safeOwn,full,thumb];
   const unique=[...new Set(sources.filter(Boolean))];
   return {src:unique.shift()||"",fallback:unique};
 }
 function pawnRows(run,cards=api.content?.()?.cards||[],filter=true){
   const meta=run?.shopPawnUI, codes=meta?.codes||"", pool=run?.pool||[];
   const byId=new Map(cards.map(c=>[Number(c.id),c])), groups=new Map(), blocked=new Set(run?.selected||[]);
   for(const slot of run?.deck_slots||[])for(const pair of slot||[])if(pool[pair[0]]===pair[1])blocked.add(pair[0]);
   for(let i=0;i<codes.length&&i<pool.length;i++){
     const price=Number(codes[i]),cid=pool[i];if(blocked.has(i)||Number(run?.card_marks?.[cid])===1||(price!==3&&price!==5))continue;
     const key=cid+":"+price,old=groups.get(key),card=byId.get(Number(cid));
     if(old){old.count++;old.indices.push(i)}else groups.set(key,{index:i,cid,price,card,name:card?.name||String(cid),count:1,indices:[i]});
   }
   const byName=(a,b)=>a.name.localeCompare(b.name)||Number(a.cid)-Number(b.cid);
   return [...groups.values()].filter(row=>!filter||row.name.toLowerCase().includes(pawnSearch.toLowerCase())).sort((a,b)=>{
     if(pawnSort==="copies")return b.count-a.count||byName(a,b);
     if(pawnSort==="price")return b.price-a.price||byName(a,b);
     return byName(a,b);
   });
 }
 function renderPawn(run){
   popup.toggleAttribute("data-su-pawn-gallery",true);
   const meta=run.shopPawnUI, ready=!!meta?.ready, nonce=meta?.nonce;
   advancePawnBatch(run);
   if(pawnSelected.size&&(!ready||pawnNonce!==nonce)){pawnSelected.clear();pawnNotice="Selection cleared because shop state changed."}
   pawnNonce=nonce;
   const cards=api.content?.()?.cards||[];
   const fingerprint=()=>JSON.stringify(["pawn",run.gold,meta,run.pool,run.selected,run.deck_slots,run.card_marks,pawnSearch,pawnSort,pawnPage,[...pawnSelected],pawnBatch&&[pawnBatch.done,pawnBatch.total],pawnNotice,cards.length]);
   // The interval and native mutation observer both call renderPopup.
   // No catalog map, grouping, layout reads or DOM rebuild for an unchanged view.
   if(cards===pawnCardsRef&&fingerprint()===lastKey)return;
   pawnCardsRef=cards;
   const focus=doc.activeElement,searchFocused=focus?.hasAttribute?.("data-su-pawn-search");
   const sortFocused=focus?.hasAttribute?.("data-su-pawn-sort"),focusedPick=focus?.dataset?.suPawnPick;
   const selection=searchFocused?[focus.selectionStart,focus.selectionEnd]:null;
   const scroll=popup.querySelector(".su-pawn-list")?.scrollTop||0;
   const allRows=pawnRows(run,cards,false),eligible=new Set(allRows.flatMap(r=>r.indices));
   if([...pawnSelected].some(i=>!eligible.has(i))){pawnSelected.clear();pawnNotice="Selection cleared because card protection changed."}
   const rows=allRows.filter(r=>r.name.toLowerCase().includes(pawnSearch.toLowerCase()));
   let total=[...pawnSelected].reduce((sum,i)=>sum+Number(meta.codes[i]),0);
   if(pawnSelected.size>(meta?.remaining??0)||total>(meta?.walletRoom??Infinity)){pawnSelected.clear();total=0;pawnNotice="Selection cleared because the sale allowance or wallet changed.";}
   const perPage=48,pages=Math.max(1,Math.ceil(rows.length/perPage));
   pawnPage=Math.min(pawnPage,pages-1);
   const visible=rows.slice(pawnPage*perPage,(pawnPage+1)*perPage);
   const cap=meta?.cap??ownedLevel(run,"pawn")*10,remaining=meta?.remaining??0;
   const progress=cap?Math.max(0,Math.min(100,100*remaining/cap)):0;
   lastKey=fingerprint();
   popup.querySelector("[data-su-content]").innerHTML=`
    <div class="su-header"><h2>Pawn Shop</h2><span class="su-balance">${Number(run.gold||0).toLocaleString()} coins</span></div>
    <p class="su-subtitle">Sell spare cards permanently. Active and saved decks, signatures, golden cards, misprints and starred favourites are protected. Rerolls do not reset your allowance. Select cards and copies, then confirm the total.</p>
    <div class="su-pawn-allowance"><div><strong>${remaining} / ${cap}</strong> sales remaining <span class="su-detail">${isTag(run)?"· Shared team allowance":"· This shop visit"}</span></div><div class="su-pawn-meter" role="progressbar" aria-label="Sales remaining" aria-valuenow="${remaining}" aria-valuemax="${cap}"><span style="width:${progress}%"></span></div></div>
    <div class="su-pawn-toolbar"><input data-su-pawn-search class="su-pawn-search" aria-label="Search spare cards" placeholder="Search spare cards…" value="${esc(pawnSearch)}"><select data-su-pawn-sort class="su-pawn-sort" aria-label="Sort spare cards"><option value="name" ${pawnSort==="name"?"selected":""}>Name A–Z</option><option value="copies" ${pawnSort==="copies"?"selected":""}>Most spare copies</option><option value="price" ${pawnSort==="price"?"selected":""}>Highest sale price</option></select><button type="button" data-su-pawn-back ${pawnBatch?"disabled":""}>Back to upgrades</button></div>
    <div class="su-pawn-list" aria-label="Eligible spare cards">${!ready?`<p class="su-pawn-empty">${remaining?"Finish the current checkout or choice before selling cards.":"You've used all available sales this shop visit."}</p>`:rows.length?visible.map(r=>{
      const art=pawnArtwork(r),qty=r.indices.filter(i=>pawnSelected.has(i)).length,selected=qty>0;
      const addDisabled=!!pawnBatch||qty===r.count||pawnSelected.size>=remaining||total+r.price>(meta.walletRoom??Infinity);
      return `<article class="su-pawn-tile" ${selected?"data-su-chosen":""} ${r.price===5?"data-su-ultra":""}>
        <div class="su-pawn-art" ${!art.src?"data-su-no-art":""}><span class="su-pawn-placeholder">${esc(r.card?.type||"Card artwork unavailable")}</span>${art.src?`<img loading="lazy" decoding="async" draggable="false" src="${esc(art.src)}" data-su-art-id="${r.cid}" data-su-art-fallback="${esc(JSON.stringify(art.fallback))}" alt="${esc(r.name)}">`:""}<span class="su-pawn-count">${r.count} spare</span></div>
        <strong class="su-pawn-name">${esc(r.name)}</strong><span class="su-pawn-type">${esc(r.card?.type||"Card")}${r.price===5?" · Ultra Rare":""}</span>
        <div class="su-pawn-quantity">${selected?`<button type="button" data-su-pawn-minus="${r.index}" aria-label="Remove one ${esc(r.name)}" ${pawnBatch?"disabled":""}>−</button>`:""}<button type="button" data-su-pawn-pick="${r.index}" aria-label="Select ${esc(r.name)} for ${r.price} coins" aria-pressed="${selected}" ${addDisabled?"disabled":""}>${selected?`${qty} selected${qty<r.count?` · +${r.price}`:""}`:`Select · ${r.price} coins`}</button></div></article>`
    }).join(""):`<p class="su-pawn-empty">No eligible spare cards match your search.</p>`}</div>
    ${ready?`<div class="su-pawn-pagination"><span>${rows.length.toLocaleString()} card types · ${rows.reduce((n,r)=>n+r.count,0).toLocaleString()} spare copies</span><div>${pages>1?`<button type="button" data-su-pawn-page="-1" ${pawnPage===0?"disabled":""}>Previous</button><span>Page ${pawnPage+1} / ${pages}</span><button type="button" data-su-pawn-page="1" ${pawnPage+1===pages?"disabled":""}>Next</button>`:""}</div></div>`:""}
    ${pawnBatch?`<div class="su-pawn-confirm" role="status"><strong>Selling ${pawnBatch.done} / ${pawnBatch.total} cards · ${pawnBatch.earned} coins received</strong><button type="button" data-su-pawn-stop>Stop remaining</button></div>`:pawnSelected.size?`<div class="su-pawn-confirm"><strong>${pawnSelected.size} ${pawnSelected.size===1?"card":"cards"} selected · ${total} coins</strong><button type="button" data-su-pawn-confirm>Confirm sale · ${total} coins</button><button type="button" data-su-pawn-cancel>Clear selection</button></div>`:""}
    ${pawnNotice?`<p class="su-pawn-notice" role="status">${esc(pawnNotice)}</p>`:""}
    <div class="su-footer"><button type="button" data-su-close ${pawnBatch?"disabled":""}>Close</button></div>`;
   const grid=popup.querySelector(".su-pawn-list");if(grid)grid.scrollTop=scroll;
   if(searchFocused){const next=popup.querySelector("[data-su-pawn-search]");next?.focus({preventScroll:true});if(selection)next?.setSelectionRange(...selection)}
   else if(sortFocused)popup.querySelector("[data-su-pawn-sort]")?.focus({preventScroll:true});
   else if(focusedPick!==undefined)popup.querySelector(`[data-su-pawn-pick="${focusedPick}"]`)?.focus({preventScroll:true});
 }
 // Bulk sale uses the native authoritative single-copy command. Never send the
 // next physical index until the preceding removal is confirmed by fresh state.
 function pawnSnapshot(run){
   return {key:runKey(run)+":"+isTag(run)+":"+String(run[UI]?.seat??""),pool:[...(run.pool||[])],gold:Number(run.gold),remaining:run.shopPawnUI?.remaining,nonce:run.shopPawnUI?.nonce};
 }
 function samePawnState(a,b){return a.key===b.key&&a.gold===b.gold&&a.remaining===b.remaining&&JSON.stringify(a.pool)===JSON.stringify(b.pool)}
 function finishPawnBatch(message){pawnBatch=null;pawnSelected.clear();pawnNotice=message;lastKey="";}
 function advancePawnBatch(run){
   const b=pawnBatch;if(!b)return;
   const now=Date.now(),snap=pawnSnapshot(run),meta=run.shopPawnUI;
   if(b.pending){
     if(samePawnState(snap,b.pending.after)&&snap.nonce!==b.pending.before.nonce){
       b.done++;b.earned+=b.pending.price;b.pending=null;b.snapshot=snap;b.nextAt=now+350;
       if(!b.queue.length){finishPawnBatch(`Sold ${b.done} ${b.done===1?"card":"cards"} for ${b.earned} coins.`);return;}
     }else if(!samePawnState(snap,b.pending.before)||snap.nonce!==b.pending.before.nonce||now>=b.pending.until){
       finishPawnBatch(`Sale stopped after ${b.done} confirmed cards. Shop state changed or no confirmation arrived. Check your collection before retrying.`);return;
     }else return;
   }
   if(b.stop){finishPawnBatch(`Stopped after ${b.done} confirmed cards (${b.earned} coins).`);return;}
   if(!meta?.ready||!samePawnState(snap,b.snapshot)||snap.nonce!==b.snapshot.nonce){finishPawnBatch(`Sale stopped after ${b.done} confirmed cards. Shop state changed.`);return;}
   if(now<b.nextAt)return;
   const next=b.queue[0],available=pawnRows(run,undefined,false).some(r=>r.price===next.price&&r.cid===next.cid&&r.indices.includes(next.index));
   if(!available||!meta.remaining||next.price>(meta.walletRoom??Infinity)){finishPawnBatch(`Sale stopped after ${b.done} confirmed cards. Remaining cards are no longer eligible.`);return;}
   const token=-(2**50)-meta.nonce*65536-next.index;
   if(!Number.isSafeInteger(token)||token<=-(2**51)||token>-(2**50)){finishPawnBatch("Sale stopped: invalid quote.");return;}
   const after={...snap,pool:snap.pool.filter((_,i)=>i!==next.index),gold:snap.gold+next.price,remaining:snap.remaining-1};
   b.queue.shift();b.pending={before:snap,after,price:next.price,until:now+8000};
   const proxy=doc.createElement("button");proxy.type="button";proxy.hidden=true;proxy.dataset.index=String(token);
   if(isTag(run))proxy.dataset.tag="relic-lock";else proxy.dataset.do="relic-lock";
   doc.body.append(proxy);try{proxy.click()}finally{proxy.remove()}
   lastKey="";schedule();
 }
 function sellPawn(run){
   const meta=run?.shopPawnUI;if(!meta?.ready||!pawnSelected.size||pawnNonce!==meta.nonce||pawnBatch)return;
   const valid=new Map(pawnRows(run,undefined,false).flatMap(r=>r.indices.map(index=>[index,{index,cid:r.cid,price:r.price}])));
   const queue=[...pawnSelected].sort((a,b)=>b-a).map(i=>valid.get(i));
   if(queue.some(x=>!x)||queue.length>meta.remaining||queue.reduce((n,x)=>n+x.price,0)>(meta.walletRoom??Infinity))return;
   // Descending physical indices mean no later queued index shifts on removal.
   pawnBatch={queue,total:queue.length,done:0,earned:0,snapshot:pawnSnapshot(run),nextAt:0,pending:null,stop:false};
   pawnSelected.clear();pawnNotice="";lastKey="";renderPopup();
 }
 function pickPawn(run,index,remove=false){
   const meta=run?.shopPawnUI;if(!meta?.ready||pawnBatch||pawnNonce!==meta.nonce)return;
   const row=pawnRows(run,undefined,false).find(r=>r.index===index);if(!row)return;
   if(remove){const picked=row.indices.filter(i=>pawnSelected.has(i)).pop();if(picked!==undefined)pawnSelected.delete(picked);}
   else{const i=row.indices.find(i=>!pawnSelected.has(i)),total=[...pawnSelected].reduce((n,j)=>n+Number(meta.codes[j]),0);
     if(i!==undefined&&pawnSelected.size<meta.remaining&&total+row.price<=(meta.walletRoom??Infinity))pawnSelected.add(i);}
   pawnNotice="";lastKey="";renderPopup();
 }
 function renderPopup(){
   const run=runNow();if(!popup?.open||!run||!rootNow())return;
   if(pawnOpen){renderPawn(run);return;} popup.removeAttribute("data-su-pawn-gallery");
   const btn=buyButton(run),total=btn?.querySelector("strong")?.textContent||"";
   const config=configFor(run,api.options),checkout=upgradeInCart(run)&&!!btn&&!btn.disabled;
   const data=TRACKS.map(t=>{const level=ownedLevel(run,t.id),offer=upgradeOffer(run,t.id),sel=!!offer&&selected(run,offer),other=!!offer&&partner(run,offer.index);
      const cap=Math.max(level,config.caps[t.id],offer?.item.upgrade_rank||0);
      const nextPrice=level<t.prices.length?Math.max(1,Math.floor((t.prices[level]*config.percent+50)/100)):0;
      return {t,level,cap,nextPrice,offer,sel,other,enabled:canSelect(run,offer,sel)};});
   const fingerprint=JSON.stringify([run.gold,total,checkout,config,helpTrack,data.map(d=>[d.level,d.cap,d.offer?.item.id,d.offer?.item.price,d.sel,d.other,d.enabled]),run[UI]?.locks,run.shopPawnUI?.cap??0]);
   if(fingerprint===lastKey)return;lastKey=fingerprint;
   const focused=doc.activeElement?.dataset?.suInfo;
   popup.querySelector("[data-su-content]").innerHTML=`
     <div class="su-header"><h2>Shop upgrades</h2><span class="su-balance">${Number(run.gold||0).toLocaleString()} coins</span></div>
     <p class="su-subtitle">Permanent for this run. Purchased slots appear now and remain on future shops and rerolls.</p>
     <div class="su-grid">${data.map(({t,level,cap,nextPrice,offer,sel,other,enabled})=>{
       const label=cap===0?"Disabled":level>=cap?"Maximum":other?"Partner selected":sel?"Remove from cart":offer?`${offer.item.price} coins${enabled?" · Add":""}`:`${nextPrice} coins · Next stock`;
       return `<section class="su-card"><span class="su-icon" style="color:${t.color}">${t.icon}</span><div>
       <div class="su-title"><h3>${t.name} <span class="su-detail">${t.id==="pawn"?"Upgrades":"Tier"} ${level}/${cap}</span></h3><button type="button" class="su-info" data-su-info="${t.id}" aria-label="About ${esc(t.name)}" aria-expanded="${helpTrack===t.id}" aria-controls="su-help-${t.id}" title="${esc(UPGRADE_HELP[t.id])}">i</button></div>
       <div class="su-detail">${esc(tierSummary(t,level,cap))}</div>
       <div class="su-progress" aria-hidden="true">${Array.from({length:cap},(_,i)=>i+1).map(n=>`<i class="su-pip ${n<=level?"on":""}"></i>`).join("")}</div></div>
       <button type="button" data-su-track="${t.id}" class="${sel?"su-selected":""}" ${!enabled?"disabled":""}>${esc(label)}</button>${t.id==="pawn"&&run.shopPawnUI?.cap>0?`<button type="button" data-su-pawn-open>Sell cards</button>`:""}
       <div class="su-help" id="su-help-${t.id}" ${helpTrack===t.id?"":"hidden"}>${esc(UPGRADE_HELP[t.id])}</div></section>`;
     }).join("")}</div>
     <p class="su-note">${isTag(run)?"Shared team upgrades. Add to the cart and both players press the normal Buy button.":"Add upgrades to the normal shop cart."} One tier per track per stock; next tiers appear after restocking. Checkout includes the entire shared cart when an upgrade is selected.</p>
     <div class="su-footer"><button type="button" data-su-close>Close</button><button type="button" class="su-checkout" data-su-buy ${!checkout?"disabled":""}>Checkout cart${checkout&&total?" · "+esc(total):""}</button></div>`;
   if(focused)popup.querySelector(`[data-su-info="${focused}"]`)?.focus({preventScroll:true});
 }
 function open(){
   if(popup?.open||!rootNow())return;
   if(!popup){
     popup=doc.createElement("dialog");popup.id=MODAL;popup.setAttribute("aria-label","Shop upgrades");const content=doc.createElement("div");content.setAttribute("data-su-content","");popup.append(content);doc.body.append(popup);
     popup.addEventListener("click",e=>{const target=e.target.closest("button");if(!target)return;
       if(target.hasAttribute("data-su-pawn-open")){pawnOpen=true;pawnSearch="";pawnSort="name";pawnPage=0;pawnSelected.clear();pawnNonce=null;pawnNotice="";lastKey="";requestCardRegistry();renderPopup();return}
       if(target.hasAttribute("data-su-pawn-back")){if(pawnBatch)return;pawnOpen=false;pawnSelected.clear();pawnNotice="";lastKey="";renderPopup();return}
       if(target.dataset.suPawnPage!==undefined){pawnPage=Math.max(0,pawnPage+Number(target.dataset.suPawnPage));popup.querySelector(".su-pawn-list").scrollTop=0;lastKey="";renderPopup();return}
       if(target.hasAttribute("data-su-pawn-cancel")){pawnSelected.clear();lastKey="";renderPopup();return}
       if(target.hasAttribute("data-su-pawn-stop")){if(pawnBatch)pawnBatch.stop=true;lastKey="";renderPopup();return}
       if(target.hasAttribute("data-su-pawn-confirm")){sellPawn(runNow());return}
       if(target.dataset.suPawnMinus!==undefined){pickPawn(runNow(),Number(target.dataset.suPawnMinus),true);return}
       if(target.dataset.suPawnPick!==undefined){pickPawn(runNow(),Number(target.dataset.suPawnPick));return}
       if(target.dataset.suInfo){helpTrack=helpTrack===target.dataset.suInfo?null:target.dataset.suInfo;lastKey="";renderPopup();return}
       if(target.hasAttribute("data-su-close")){popup.close();return}
       if(target.hasAttribute("data-su-buy")){const btn=buyButton(runNow());if(!btn||btn.disabled||!upgradeInCart(runNow()))return;popup.close();btn.click();return}
       if(target.dataset.suTrack){const run=runNow(),offer=upgradeOffer(run,target.dataset.suTrack);if(offer)toggle(run,offer,selected(run,offer))}
     });
     popup.addEventListener("input",e=>{if(e.target?.hasAttribute("data-su-pawn-search")){pawnSearch=e.target.value;pawnPage=0;popup.querySelector(".su-pawn-list").scrollTop=0;lastKey="";renderPopup()}});
     popup.addEventListener("change",e=>{if(e.target?.hasAttribute("data-su-pawn-sort")){pawnSort=e.target.value;pawnPage=0;popup.querySelector(".su-pawn-list").scrollTop=0;lastKey="";renderPopup()}});
     popup.addEventListener("error",e=>{
       const img=e.target;if(!img?.matches?.("img[data-su-art-fallback]"))return;
       let fallback=[];try{fallback=JSON.parse(img.dataset.suArtFallback||"[]")}catch{}
       if(!Array.isArray(fallback))fallback=[];
       // If the registry has just decoded a different URL, use it once before
       // trying the remaining local sources. Never retry the same failed URL.
       const current=img.getAttribute("src"),live=nativeArt(Number(img.dataset.suArtId));
       if(!img.hasAttribute("data-su-live-retry")&&live&&live!==current&&!fallback.includes(live)){
         img.setAttribute("data-su-live-retry","");fallback.unshift(live);
       }
       const next=fallback.shift();img.dataset.suArtFallback=JSON.stringify(fallback);
       if(next&&next!==current){img.src=next;return}
       img.closest(".su-pawn-art")?.setAttribute("data-su-no-art","");
     },true);
     popup.addEventListener("cancel",e=>{if(pawnBatch){e.preventDefault();pawnBatch.stop=true;lastKey="";renderPopup()}});
     popup.addEventListener("close",()=>{if(popup.open)return;lastKey="";helpTrack=null;pawnOpen=false;pawnSearch="";pawnSelected.clear();pawnNonce=null;pawnBatch=null;pawnNotice="";if(timer){clearInterval(timer);timer=null}});
   }
   lastKey="";helpTrack=null;pawnOpen=false;pawnSearch="";pawnSort="name";pawnPage=0;pawnSelected.clear();pawnNonce=null;pawnBatch=null;pawnNotice="";if(timer){clearInterval(timer);timer=null}popup.showModal();renderPopup();timer=setInterval(renderPopup,220);
 }
 function badgeStock(root,run){
   for(const art of root.querySelectorAll(".product-art[data-shop-item]")){
     const item=run.shop?.[Number(art.dataset.shopItem)];
     const text=item?.shop_reserved===true?"Reserved":item?.shop_upgrade_bonus==="bargain"?"Bargain · -30%":item?.shop_upgrade_bonus==="specialist"?"Deck match":item?.shop_upgrade_bonus==="premium"?"Premium":item?.kind==="pack"&&Number.isInteger(item.shop_upgrade_pack_bonus)&&item.shop_upgrade_pack_bonus>0?("Workshop +"+item.shop_upgrade_pack_bonus+" cards"):"";
     let badge=art.querySelector("[data-su-stock-label]");
     if(!text){badge?.remove();continue}
     if(!badge){badge=doc.createElement("span");badge.setAttribute("data-su-stock-label","");art.append(badge)}
     if(badge.textContent!==text)badge.textContent=text;
   }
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
   badgeStock(root,run);renderPopup();
 }
 function schedule(){if(!scheduled){scheduled=true;queueMicrotask(scan)}}
 const observer=new MutationObserver(records=>{if(records.some(r=>!popup||!popup.contains(r.target)))schedule()});
 observer.observe(doc.body,{childList:true,subtree:true});schedule();
 const cleanup=()=>{stopReleaseLink();cleanupReservation();observer.disconnect();if(timer)clearInterval(timer);if(popup?.open)popup.close();popup?.remove();doc.querySelectorAll("[data-su-stock-label]").forEach(x=>x.remove());style.remove()};
 addEventListener("pagehide",cleanup,{once:true});return cleanup;
}
export default install;

// Concatenate this function into code/main.js. The native loader only imports main.js as a blob.
export function installReservation(api,doc=document){
 const FLAG="data-shop-reservation", MARK="data-shop-reservation-product", ACTIVE="data-shop-reserved", LABEL="data-shop-reservation-count";
 const lockSvg=on=>`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="5" y="10" width="14" height="11" rx="2"/><path d="${on?'M8 10V7a4 4 0 0 1 8 0v3':'M8 10V7a4 4 0 0 1 7.5-2'}"/><path d="M12 14v3"/></svg>`;
 const style=doc.createElement("style");style.textContent=`
 .shop-product[${MARK}] .price-badge{left:23px}
 .shop-product[${ACTIVE}] .product-art{outline:2px solid #7ce3f6;outline-offset:-2px;border-radius:6px}
 button[${FLAG}]:disabled{cursor:not-allowed;opacity:.45}
 [${LABEL}]{white-space:nowrap;color:#a7e7f4;font-size:12px;font-weight:700;align-self:center}
 `;doc.head.append(style);
 let scheduled=false,disposed=false;
 const cap=run=>Math.min(3,Math.max(0,Number.isInteger(run?.shop_upgrades_levels?.reservation)?run.shop_upgrades_levels.reservation:0));
 const ready=it=>it&&!it.sold&&(it.kind==="single"||it.kind==="pack")&&Number.isSafeInteger(it.shop_reservation_token)&&it.shop_reservation_token<=-(2**51)&&it.shop_reservation_token>-(2**52);
 const attr=(node,key,value)=>{if(node.getAttribute(key)!==String(value))node.setAttribute(key,String(value))};
 function scan(){
   scheduled=false;if(disposed)return;
   const run=api.state?.()?.run,root=doc.querySelector(".shop-compact:not(.closed-shop-page) .shop-layout"),limit=cap(run),rows=run?.shop||[];
   const active=rows.filter(it=>ready(it)&&it.shop_reserved===true).length,tag=run?.history_mode==="tag",meta=run?.shopUpgradesUI;
   const blocked=tag&&(!meta||meta.paused||meta.choosing||meta.locks?.some(Boolean));
   for(const product of doc.querySelectorAll(`[${MARK}]`)){if(!root?.contains(product)){product.removeAttribute(MARK);product.removeAttribute(ACTIVE);product.querySelector(`[${FLAG}]`)?.remove()}}
   for(const count of doc.querySelectorAll(`[${LABEL}]`))if(!root?.contains(count)||!limit)count.remove();
   if(!root)return;
   for(const art of root.querySelectorAll(".product-art[data-shop-item]")){
     const product=art.closest(".shop-product");if(!product)continue;
     const i=Number(art.dataset.shopItem),row=rows[i],show=limit>0&&ready(row),on=row?.shop_reserved===true;
     let btn=art.querySelector(`[${FLAG}]`);
     if(!show){btn?.remove();product.removeAttribute(MARK);product.removeAttribute(ACTIVE);continue}
     if(!btn){btn=doc.createElement("button");btn.type="button";btn.className="relic-lock";btn.setAttribute(FLAG,"");art.prepend(btn)}
     product.setAttribute(MARK,"");product.toggleAttribute(ACTIVE,on);
     // Native delegates both actions, including guest transport, save queue, result errors and rerender.
     if(tag){btn.removeAttribute("data-do");attr(btn,"data-tag","relic-lock")}else{btn.removeAttribute("data-tag");attr(btn,"data-do","relic-lock")}
     attr(btn,"data-index",row.shop_reservation_token);
     if(btn.getAttribute("aria-pressed")!==String(on)){attr(btn,"aria-pressed",on);btn.innerHTML=lockSvg(on)}
     const label=on?"Release reserved item":"Reserve item",help=on?"Reserved: survives rerolls until bought or released":active>=limit?"Reservation Desk full: release another item first":"Reserve this item through rerolls";
     attr(btn,"aria-label",label);attr(btn,"title",help);
     btn.disabled=blocked||(!on&&active>=limit);
   }
   const bar=root.querySelector(".shop-reference-buttons");
   if(bar&&limit){let count=bar.querySelector(`[${LABEL}]`);if(!count){count=doc.createElement("span");count.setAttribute(LABEL,"");bar.append(count)}const msg=`Reserved ${active}/${limit}`;if(count.textContent!==msg)count.textContent=msg}
 }
 function schedule(){if(!scheduled&&!disposed){scheduled=true;queueMicrotask(scan)}}
 const observer=new MutationObserver(schedule);observer.observe(doc.body,{childList:true,subtree:true});schedule();
 return ()=>{disposed=true;observer.disconnect();style.remove();for(const x of doc.querySelectorAll(`[${FLAG}],[${LABEL}]`))x.remove();for(const x of doc.querySelectorAll(`[${MARK}],[${ACTIVE}]`)){x.removeAttribute(MARK);x.removeAttribute(ACTIVE)}};
}
/* Mod-menu share link (UI only; no automatic clipboard or network access). */
export function installGithubReleaseLink(doc=globalThis.document) {
  const id="shop-upgrades", repository="https://github.com/gigabit101/ShopUpgrades";
  const link=repository.replace(/\/+$/,"")+"/releases/latest";
  const noop=()=>{};
  if(!doc?.body||!doc.querySelectorAll||!doc.createElement)return noop;
  const view=doc.defaultView||globalThis;
  const Observer=view.MutationObserver;
  if(typeof Observer!=="function")return noop;
  const toggleSelector='.mod-manager [data-mod-do="auto-update"][data-mod="'+id+'"]';
  const controlSelector='[data-gigabit-copy-release="'+id+'"]';
  let stopped=false;
  function add(toggle){
    const row=toggle.closest(".mod-update");
    if(!row||row.querySelector(controlSelector))return;
    const group=doc.createElement("span");
    group.setAttribute("data-gigabit-copy-release",id);
    group.setAttribute("data-no-i18n","");
    group.style.cssText="display:inline-flex;flex-wrap:wrap;align-items:center;gap:4px;max-width:100%;margin-inline-start:6px;vertical-align:middle";
    const button=doc.createElement("button");
    button.type="button";
    button.textContent="Copy GitHub link";
    button.title=link;
    button.setAttribute("aria-label","Copy GitHub link for "+"Shop Upgrades");
    button.style.cssText="max-width:100%;white-space:normal;overflow-wrap:anywhere";
    const status=doc.createElement("span");
    status.className="mod-update-note";
    status.setAttribute("role","status");
    status.hidden=true;
    const manual=doc.createElement("input");
    manual.type="text";
    manual.readOnly=true;
    manual.value=link;
    manual.hidden=true;
    manual.setAttribute("aria-label","GitHub release link");
    manual.style.cssText="flex:1 0 100%;max-width:100%;min-width:0;box-sizing:border-box";
    manual.addEventListener("click",()=>manual.select());
    button.addEventListener("click",async event=>{
      event.preventDefault();
      event.stopPropagation();
      manual.hidden=true;
      status.hidden=true;
      try {
        await view.navigator.clipboard.writeText(link);
        if(stopped||!group.isConnected)return;
        status.textContent="Copied!";
      } catch {
        if(stopped||!group.isConnected)return;
        status.textContent="Copy this link:";
        manual.hidden=false;
        manual.focus();
        manual.select();
      }
      status.hidden=false;
    });
    group.append(button,status,manual);
    toggle.after(group);
  }
  function inspect(node){
    if(stopped||!node||!node.querySelectorAll)return;
    if(node.matches?.(toggleSelector))add(node);
    for(const toggle of node.querySelectorAll(toggleSelector))add(toggle);
  }
  const observer=new Observer(records=>{
    for(const record of records){
      // Native menu rerenders replace the row or button. Ignore unrelated
      // game mutations and never scan the full duel/shop on each update.
      if(record.target.nodeType===1&&record.target.closest?.(".mod-update")){
        inspect(record.target.closest(".mod-update"));
      }
      for(const node of record.addedNodes)if(node.nodeType===1)inspect(node);
    }
  });
  const host=doc.getElementById?.("modal")||doc.body;
  observer.observe(host,{childList:true,subtree:true});
  inspect(host);
  function cleanup(){
    if(stopped)return;
    stopped=true;
    observer.disconnect();
    view.removeEventListener?.("pagehide",cleanup);
    for(const node of doc.querySelectorAll(controlSelector))node.remove();
  }
  view.addEventListener?.("pagehide",cleanup,{once:true});
  return cleanup;
}
