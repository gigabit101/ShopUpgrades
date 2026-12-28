import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
const src=readFileSync(new URL("../code/main.js",import.meta.url),"utf8");
const {ownedLevel,upgradeOffer,TRACKS,configFor,UPGRADE_HELP,tierSummary,cardRegistryBinding,loadCardRegistry}=await import("data:text/javascript;base64,"+Buffer.from(src).toString("base64"));
assert.equal(TRACKS.length,10);
const run={shop_upgrades_levels:{relic:1},shop:[{kind:"artifact",id:"other"},{kind:"mod",id:"shop_upgrades_relic_2",upgrade_track:"relic",upgrade_rank:2,sold:false,price:200}]};
assert.equal(ownedLevel(run,"relic"),1);
assert.equal(upgradeOffer(run,"relic").index,1);
assert.equal(upgradeOffer(run,"single"),null);
run.shop[1].sold=true;assert.equal(upgradeOffer(run,"relic"),null);
run.shop_upgrades_levels.relic=3;assert.equal(upgradeOffer(run,"relic"),null);
console.log("PASS exact upgrade offer identity, level cap and sold-state handling");

assert.deepEqual(configFor({}, {price_percent:"50",relic_tiers:"5",single_tiers:"0",pack_tiers:"bad"}),{percent:50,caps:{...Object.fromEntries(TRACKS.map(t=>[t.id,3])),relic:5,single:0,pack:3}});
assert.deepEqual(configFor({shopUpgradesUI:{config:{percent:75,caps:{relic:2,single:3,pack:4}}}},{price_percent:"50"}),{percent:75,caps:{...Object.fromEntries(TRACKS.map(t=>[t.id,3])),relic:2,single:3,pack:4}});
run.shop_upgrades_levels.relic=4;
run.shop.push({kind:"mod",id:"shop_upgrades_relic_5",upgrade_track:"relic",upgrade_rank:5,sold:false,price:400});
assert.equal(upgradeOffer(run,"relic").index,2);
assert.equal(ownedLevel({shop_upgrades_levels:{relic:99}},"relic"),5);
console.log("PASS native options and extended tier caps");
assert.deepEqual(Object.keys(UPGRADE_HELP).sort(),TRACKS.map(t=>t.id).sort());
assert.ok(UPGRADE_HELP.bargain.includes("30%"));
assert.ok(UPGRADE_HELP.reservation.includes("lock button"));
assert.ok(UPGRADE_HELP.workshop.includes("random-seeded"));
assert.ok(UPGRADE_HELP.pawn.includes("10 more sales"));
assert.equal(TRACKS.find(t=>t.id==="pawn").slots,10);
const reroll=TRACKS.find(t=>t.id==="reroll");
assert.equal(tierSummary(reroll,1,3),"10% off paid rerolls · Next: 20% off");
assert.equal(tierSummary(reroll,3,3),"30% off paid rerolls · Fully upgraded");
console.log("PASS all ten upgrade help descriptions and exact percentage summaries");
assert.deepEqual(Object.fromEntries(TRACKS.map(t=>[t.id,t.prices[0]])),{relic:50,single:30,pack:40,bargain:40,specialist:55,premium:70,reservation:50,reroll:50,workshop:70,pawn:30});
console.log("PASS reduced first-tier costs");

const bundled='import{a as irrelevant,Mt as cardImages,Nt as init_card_assets}from"./client-mod-loader-DgXs3paZ.js";';
assert.deepEqual(cardRegistryBinding(bundled),{file:"client-mod-loader-DgXs3paZ.js",name:"Mt"});
assert.deepEqual(cardRegistryBinding('import{cardImages}from"./card-assets.js";'),{file:"card-assets.js",name:"cardImages"});
assert.equal(cardRegistryBinding('import{Mt as cardImages}from"https://wrong.example/client-mod-loader-DgXs3paZ.js";'),null);
const map=new Map([[10667321,()=> "blob:ancient-rules"],[90374791,"blob:armed-changer"]]);
const result=await loadCardRegistry({baseURI:"https://game.shadowrun.invalid/"},async url=>{
 assert.equal(url,"https://game.shadowrun.invalid/mobile.js");
 return {ok:true,text:async()=>bundled};
},async url=>{
 assert.equal(url,"https://game.shadowrun.invalid/client-mod-loader-DgXs3paZ.js");
 return {Mt:map};
});
assert.equal(result,map);
assert.equal(await loadCardRegistry({baseURI:"https://game.shadowrun.invalid/"},async()=>({ok:true,text:async()=>bundled}),async()=>({Mt:{get(){}}})),null);
console.log("PASS native card registry resolves active local bundle, lazy map and safe fallback");