"""Portable unit tests for upgrade rank, eligibility, rows and purchase validation."""
import importlib.util
from pathlib import Path
import random
import sys
from types import SimpleNamespace, ModuleType
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
package = ModuleType("shop_upgrades_test")
package.__path__ = [str(ROOT / "code/python")]
sys.modules[package.__name__] = package
spec = importlib.util.spec_from_file_location(package.__name__ + ".hooks", ROOT / "code/python/hooks.py")
su = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = su
spec.loader.exec_module(su)

class Upgrades(unittest.TestCase):
    def test_sanitized_levels_and_offers(self):
        self.assertEqual(su.levels({}), dict.fromkeys(su.TRACKS,0))
        self.assertEqual(su.levels({su.LEVELS:{"relic":50,"single":-4,"pack":True}}), {**dict.fromkeys(su.TRACKS,0),"relic":5})
        for k in su.TRACKS:
            for rank in range(1,len(su.TRACKS[k][2])+1):
                item=su.offer(k,rank)
                self.assertEqual(su.parse_offer(item),(k,rank))
                self.assertEqual(item["price"],su.TRACKS[k][2][rank-1])
                self.assertFalse(item["sold"])
                self.assertNotIn("code",item)
        self.assertIsNone(su.parse_offer({"kind":"artifact","id":"shop_upgrades_relic_1"}))
        self.assertIsNone(su.parse_offer({"kind":"mod","id":"shop_upgrades_relic_6"}))

    def test_native_options_and_resume(self):
        mod_events=SimpleNamespace(options=lambda:{"shop-upgrades":{"price_percent":"50","relic_tiers":"5","single_tiers":"0","pack_tiers":"bad"}})
        with patch.dict(sys.modules,{"mod_events":mod_events}), patch.object(su,"INSTALLED",True), patch.object(su,"can_offer",return_value=True):
            self.assertEqual(su.settings(),{"percent":50,"caps":{**dict.fromkeys(su.TRACKS,3),"relic":5,"single":0}})
            old={"kind":"single","id":123,"price":30}
            run={"stage":"shop","shop":[old],su.LEVELS:{"relic":4}}
            self.assertTrue(su.resume_offers(run,run["shop"]))
            self.assertIs(run["shop"][0],old)
            self.assertEqual([(su.parse_offer(x),x["price"]) for x in run["shop"][1:]],[(("relic",5),200),(("pack",1),10)]+[((k,1),su.upgrade_price(k,1,50)) for k in su.TRACKS if k not in ("relic","single","pack")])
            self.assertFalse(su.resume_offers(run,run["shop"]))
            run["shop"][1]["sold"]=True
            self.assertFalse(su.resume_offers(run,run["shop"]))
            self.assertEqual(su.levels(run)["relic"],4)
            run["stage"]="draft"
            self.assertFalse(su.resume_offers(run,[]))

    def test_all_prices_and_legacy_migration(self):
        expected={"relic":25,"single":15,"pack":20,"bargain":20,"specialist":28,"premium":35,"reservation":25,"reroll":25,"workshop":35,"pawn":15}
        self.assertEqual({k:su.upgrade_price(k,1,100) for k in su.TRACKS},expected)
        for k, (_,_,prices,_) in su.TRACKS.items():
            for rank,base in enumerate(prices,1):
                old_base=su.LEGACY_PRICES[k][rank-1]
                self.assertEqual(base,(old_base+1)//2)
                self.assertEqual(su.upgrade_price(k,rank,100),su.price_at(old_base,50))
                for percent in su.PRICE_PERCENTS:
                    config={"percent":percent,"caps":dict.fromkeys(su.TRACKS,3)}
                    new=su.offer(k,rank,config)
                    legacy={**new,"price":su.price_at(old_base,percent),"upgrade_price_version":2}
                    oldest={**legacy,"price":su.price_at(old_base*(2 if rank==1 and k!="pawn" else 1),percent)}
                    oldest.pop("upgrade_price_version")
                    sold={**legacy,"sold":True}
                    stock=[{"kind":"single","id":123,"price":30},legacy,oldest,sold,new.copy()]
                    original_ids=[x["id"] for x in stock]
                    self.assertTrue(su.valid_upgrade_price(legacy,k,rank))
                    self.assertTrue(su.valid_upgrade_price(oldest,k,rank))
                    self.assertTrue(su.reprice_offers(stock))
                    self.assertEqual([x["id"] for x in stock],original_ids)
                    self.assertEqual(legacy,new)
                    self.assertEqual(oldest,new)
                    self.assertEqual(sold["price"],su.price_at(old_base,percent))
                    self.assertEqual(sold["upgrade_price_version"],2)
                    self.assertFalse(su.reprice_offers(stock))
        malformed={**su.offer("relic",1),"price":200}
        self.assertFalse(su.valid_upgrade_price(malformed,"relic",1))
        malformed.pop("upgrade_price_version")
        self.assertTrue(su.valid_upgrade_price(malformed,"relic",1))

    def test_saved_cart_price_lock(self):
        with patch.object(su,"INSTALLED",True),patch.object(su,"ensure_runtime"),patch.object(su,"missing_offers",return_value=[]):
            original={**su.offer("relic",2),"price":200,"upgrade_price_version":2}
            run={"stage":"shop","shop":[original.copy()],su.LEVELS:{"relic":1}}
            self.assertFalse(su.resume_offers(run,run["shop"],reprice=False))
            self.assertEqual(run["shop"],[original])
            self.assertTrue(su.resume_offers(run,run["shop"],reprice=True))
            self.assertEqual(run["shop"][0]["price"],100)
            self.assertEqual(run["shop"][0]["upgrade_price_version"],3)

    def test_pawn_protected_copies_and_visit_limit(self):
        pawn=su.pawn
        cards={i:{"id":i,"sets":[{"rarity":"Ultra Rare"}] if i==3 else []} for i in range(1,8)}
        native={"campaign":SimpleNamespace(BY_ID=cards),
                "content":SimpleNamespace(fixed_deck=lambda r:False,MAX_COINS=9999),
                "payment":SimpleNamespace(in_lp=lambda r:False),
                "card_rarity":SimpleNamespace(ULTRA=set()),
                "cursed_relics":SimpleNamespace(require_choice=lambda r:None)}
        with patch.dict(sys.modules,native),patch.object(pawn,"INSTALLED",True):
            r={"stage":"shop","loop":0,"round":3,"gold":20,"tag_seat":0,
               "pool":[1,2,3,4,5,6,7]+[1]*12,"selected":[1],
               "deck_slots":[[[3,4]],None,None],"card_mods":{"4":[5,5]},
               "guaranteed":[6],"golden_cards":[7],"new_cards_from":8,
               su.LEVELS:{"pawn":0}}
            q=pawn.view(r);self.assertEqual(q["codes"][:7],"3050000")
            self.assertEqual(q["remaining"],10)
            original=r["pool"][:]
            for index in (1,3,4,5,6):
                with self.assertRaises(ValueError):pawn.sell(r,pawn.token_for(r,q["codes"],index))
            self.assertEqual(r["pool"],original)
            token=pawn.token_for(r,q["codes"],0)
            self.assertEqual(pawn.sell(r,token)["coins"],3)
            self.assertEqual(r["pool"][r["selected"][0]],2)
            self.assertEqual(r["deck_slots"],[[[2,4]],None,None])
            self.assertEqual(r["card_mods"],{"3":[5,5]})
            self.assertEqual(r["new_cards_from"],7)
            with self.assertRaises(ValueError):pawn.sell(r,token)
            q=pawn.view(r);self.assertEqual(pawn.sell(r,pawn.token_for(r,q["codes"],1))["coins"],5)
            for _ in range(8):
                q=pawn.view(r);index=q["codes"].index("3")
                pawn.sell(r,pawn.token_for(r,q["codes"],index))
            self.assertEqual(pawn.remaining(r),0)
            r["shop_rerolls"]=6
            self.assertFalse(pawn.view(r)["ready"])
            r["round"]+=1
            self.assertEqual(pawn.remaining(r),10)

    def test_pawn_starred_cards_all_copies_and_stale_quotes(self):
        pawn=su.pawn
        cards={i:{"id":i,"sets":[]} for i in (100,200,300)}
        native={"campaign":SimpleNamespace(BY_ID=cards),
                "content":SimpleNamespace(fixed_deck=lambda r:False,MAX_COINS=9999),
                "payment":SimpleNamespace(in_lp=lambda r:False),
                "card_rarity":SimpleNamespace(ULTRA=set()),
                "cursed_relics":SimpleNamespace(require_choice=lambda r:None)}
        with patch.dict(sys.modules,native),patch.object(pawn,"INSTALLED",True):
            r={"stage":"shop","round":3,"gold":20,"pool":[100,100,200,300],
               "selected":[],"card_marks":{"200":-1},su.LEVELS:{"pawn":1}}
            q=pawn.view(r);self.assertEqual(q["codes"],"3333")
            token=pawn.token_for(r,q["codes"],1)
            r["card_marks"]["100"]=1
            marked=pawn.view(r);self.assertEqual(marked["codes"],"0033")
            self.assertNotEqual(marked["nonce"],q["nonce"])
            for i in (0,1):
                with self.assertRaises(ValueError):pawn.sell(r,pawn.token_for(r,marked["codes"],i))
            with self.assertRaises(ValueError):pawn.sell(r,token)
            self.assertEqual(r["pool"],[100,100,200,300])
            self.assertEqual(r["gold"],20)
            # Crossed/Marked No is not a favourite, and remains sellable.
            self.assertEqual(pawn.sell(r,pawn.token_for(r,marked["codes"],2))["coins"],3)
            self.assertEqual(r["card_marks"],{"100":1,"200":-1})
            r["card_marks"].pop("100")
            self.assertEqual(pawn.view(r)["codes"],"333")
            r["card_marks"]="invalid"
            self.assertFalse(pawn.view(r)["ready"])

    def test_pawn_free_allowance_saved_usage_and_max_tier(self):
        pawn=su.pawn
        for tier in range(4):
            run={"stage":"shop","loop":2,"round":4,su.LEVELS:{"pawn":tier},
                 pawn.COUNTER:{"visit":[2,4],"count":5}}
            self.assertEqual(pawn.capacity(run),10+tier*10)
            self.assertEqual(pawn.remaining(run),10+tier*10-5)
        run[su.LEVELS]["pawn"]=3
        for sold in range(41):
            run[pawn.COUNTER]["count"]=sold
            self.assertEqual(pawn.remaining(run),40-sold)
        run["shop_rerolls"]=10
        self.assertEqual(pawn.remaining(run),0)
        run["round"]+=1
        self.assertEqual(pawn.remaining(run),40)

    def test_pawn_disabled_and_existing_purchases(self):
        pawn=su.pawn
        with patch.dict(sys.modules,{"mod_events":SimpleNamespace(options=lambda:{"shop-upgrades":{"pawn_tiers":"0"}})}):
            self.assertEqual(pawn.capacity({}),0)
            self.assertEqual(pawn.capacity({su.LEVELS:{"pawn":1}}),20)
        run={"round":1,pawn.COUNTER:{"visit":[0,1],"count":9}}
        self.assertEqual(pawn.remaining(run),1)
        run[su.LEVELS]={"pawn":1}
        self.assertEqual(pawn.remaining(run),11)

    def test_late_tag_command_wrappers_restore_missing_offers(self):
        class TagCampaign:
            def apply(self, seat, action, value):
                return (seat,action,value)
            def sync(self):
                pass
            def view(self, seat):
                return {"seat":seat}
        def lock_relic(run,index):
            return index
        native={"campaign":SimpleNamespace(lock_relic=lock_relic),
                "tag_campaign":SimpleNamespace(TagCampaign=TagCampaign),
                "shop_rewards":SimpleNamespace(normalize_run=lambda run:None),
                "content":SimpleNamespace(CHARACTERS=[{}]),
                "payment":SimpleNamespace(in_lp=lambda r:False)}
        with patch.dict(sys.modules,native),patch.object(su,"INSTALLED",True), \
             patch.object(su.reservation,"INSTALLED",False),patch.object(su.pawn,"INSTALLED",False), \
             patch.object(su.pawn,"SOLO_VIEW",False),patch.object(su.rerolls,"INSTALLED",True), \
             patch.object(su.rerolls,"refresh"),patch.object(su.bargains,"install_workshop",return_value=True):
            self.assertTrue(su.reservation.install())
            self.assertTrue(su.pawn.install())
            su.ensure_runtime()
            self.assertTrue(su.reservation.INSTALLED and su.pawn.INSTALLED)
            # Complete Collection installs these exact public signatures late,
            # deliberately without functools.wraps metadata.
            old_apply,old_view=TagCampaign.apply,TagCampaign.view
            def command(self,seat,action,value):
                if action=="external-fusion":
                    return "external"
                return old_apply(self,seat,action,value)
            def view(self,seat):
                return old_view(self,seat)
            TagCampaign.apply,TagCampaign.view=command,view
            self.assertFalse(getattr(TagCampaign.apply,"_shop_pawn",False))
            run={"stage":"shop","character":0,"gold":415}
            prev=[su.offer(k,1) for k in su.TRACKS if k not in ("pawn","reservation")]
            stock=list(prev)
            self.assertTrue(su.resume_offers(run,stock))
            self.assertEqual(stock[:len(prev)],prev)
            self.assertEqual([su.parse_offer(x) for x in stock[len(prev):]],[("reservation",1),("pawn",1)])
            self.assertEqual(run["gold"],415)
            apply,view=TagCampaign.apply,TagCampaign.view
            self.assertTrue(su.reservation.INSTALLED and su.pawn.INSTALLED)
            self.assertFalse(su.resume_offers(run,stock))
            self.assertIs(TagCampaign.apply,apply)
            self.assertIs(TagCampaign.view,view)
            self.assertEqual(TagCampaign().apply(0,"external-fusion",None),"external")
            self.assertEqual(TagCampaign().apply(1,"shop-cart",42),(1,"shop-cart",42))
            # Unknown command signature must not advertise either feature.
            TagCampaign.apply=lambda self, payload: payload
            su.ensure_runtime()
            self.assertFalse(su.reservation.INSTALLED)
            self.assertFalse(su.pawn.INSTALLED)

    def test_specialist_dominant_archetypes_per_seat(self):
        sp=su.special_stock
        # Ojama deck with Stratos and generic Fusion support, plus a real
        # hybrid teammate. Unselected pool cards cannot influence themes.
        cards={
            1:{"id":1,"name":"Ojama Yellow","data":{"setcodes":[15]}},
            2:{"id":2,"name":"Ojama Knight","data":{"setcodes":[15]}},
            3:{"id":3,"name":"Elemental HERO Stratos","data":{"setcodes":[0x3008]}},
            4:{"id":4,"name":"Polymerization","data":{"setcodes":[0x46]}},
            5:{"id":5,"name":"Evil HERO Infernal Sniper","data":{"setcodes":[0x6008]}},
            6:{"id":6,"name":"Harpie Lady","data":{"setcodes":[0x64]}},
            7:{"id":7,"name":"Ojama Red","data":{"setcodes":[15]}},
        }
        a={"tag_seat":0,"pool":[1]*9+[2]*3+[3]+[4]*4+[5]*20,"selected":list(range(17))}
        b={"tag_seat":1,"pool":[6]*6+[3]*4,"selected":list(range(10))}
        native={"campaign":SimpleNamespace(BY_ID=cards),
                "shop_rewards":SimpleNamespace(is_randomized=lambda c:False,is_core=lambda c,k:False)}
        with patch.dict(sys.modules,native):
            self.assertEqual(sp._selected_codes(a),{15:12})
            self.assertEqual(sp._selected_codes(b),{0x64:6,8:4})
            self.assertEqual(sp._selected_codes({"pool":[3],"selected":[0]}),{})
            # A real hybrid can qualify; unrelated single-copy tech is never
            # selected for seat zero, even when its ordinary weights are high.
            options=[cards[i] for i in (5,6,7)]
            with patch.object(sp,"_team",return_value=[a,b]), \
                 patch.object(sp,"_candidate_cards",return_value=(options,{},dict.fromkeys([5,6,7],{0,1}))), \
                 patch.object(sp,"_card_weights",return_value={5:1000,6:1000,7:1}), \
                 patch.object(sp,"_row",side_effect=lambda r,c,b,rng,bonus:{"id":c["id"],sp.BONUS:bonus}), \
                 patch.object(sp,"_without_identity",side_effect=lambda opts,c,b:[x for x in opts if x["id"]!=c["id"]]):
                rows=sp.specialist_rows({"round":0},[],2,random.Random(5))
                self.assertEqual(rows[0]["id"],7)
                self.assertEqual(rows[0][sp.SPECIALIST_SEAT],0)
                self.assertIn(rows[1]["id"],(5,6))
                self.assertEqual(rows[1][sp.SPECIALIST_SEAT],1)

    def test_specialist_prefilter_preserves_eligibility(self):
        sp=su.special_stock
        cards=[{"id":1,"name":"Ojama","data":{"setcodes":[15]}},
               {"id":2,"name":"HERO","data":{"setcodes":[0x3008]}},
               {"id":3,"name":"Ojama candidate","data":{"setcodes":[15]}}]
        team=[{"pool":[1,1,1]},{"pool":[]}]
        calls=[]
        def limit(run,cid):
            calls.append(cid)
            return 3
        native={"campaign":SimpleNamespace(CARDS=cards),
                "random_cards":SimpleNamespace(has_pool=lambda run:False),
                "shop_rewards":SimpleNamespace(limit_key=lambda cid:cid,maxed_identities=lambda run:set(),
                                               is_randomized=lambda c:False,is_core=lambda c,k:False),
                "storage":SimpleNamespace(profile=lambda:{}),
                "unlocks":SimpleNamespace(card_allowed=lambda c,p:True),
                "campaign_expansion":SimpleNamespace(buys_cards=lambda r:True),
                "approved_relics":SimpleNamespace(card_limit=limit)}
        with patch.dict(sys.modules,native):
            all_cards,bundles,legal=sp._candidate_cards({},[],team)
            expected=[c for c in all_cards if sp._codes(c)&{15}]
            expected_legal={c["id"]:legal[c["id"]] for c in expected}
            calls.clear()
            filtered,bundles,actual=sp._candidate_cards({},[],team,eligible=lambda c:bool(sp._codes(c,{15})))
            self.assertEqual(filtered,expected)
            self.assertEqual(actual,expected_legal)
            self.assertNotIn(2,calls)
            self.assertEqual(set(calls),{1,3})
            self.assertEqual(actual[1],{1}) # seat zero already owns three copies
            for c in cards:
                self.assertEqual(sp._codes(c,{15}),sp._codes(c)&{15})

    def test_purchase_uses_native_payment(self):
        def native_buy(run,item,rng): return [123]
        mod=SimpleNamespace(buy=native_buy)
        payment=SimpleNamespace(in_lp=lambda r:False)
        content=SimpleNamespace(CHARACTERS=[{}])
        with patch.dict(sys.modules,{"mod_shop_items":mod,"payment":payment,"content":content}), patch.dict(su.ROW_CREATORS,{"relic":lambda r,i,n,rng:[{"kind":"artifact","id":"new","price":45,"sold":False}]}):
            self.assertTrue(su.install_buy())
            wrapped=mod.buy
            self.assertTrue(su.install_buy())
            self.assertIs(wrapped,mod.buy)
            item=su.offer("relic",1)
            run={"stage":"shop","character":0,"gold":100,"shop":[item]}
            self.assertEqual(mod.buy(run,item,random.Random(0)),[])
            self.assertEqual(su.levels(run)["relic"],1)
            self.assertEqual(run["gold"],100) # native campaign.buy pays later
            self.assertEqual(run["shop"][1]["id"],"new")
            with self.assertRaises(ValueError):mod.buy(run,item,random.Random())
            self.assertEqual(mod.buy(run,{"kind":"mod","id":"other"},random.Random()),[123])

    def test_stock_rank_and_failure_atomic(self):
        def sample(run,items,n,rng):return [{"kind":"artifact","id":"x",su.BONUS:"relic"} for _ in range(n)]
        with patch.object(su,"INSTALLED",True),patch.object(su,"can_offer",return_value=True),patch.dict(su.ROW_CREATORS,{"relic":sample}):
            run={su.LEVELS:{"relic":2}}
            items=[]
            su.on_shop_stocked(run,items,random.Random(1))
            self.assertEqual(sum(x.get(su.BONUS)=="relic" for x in items),2)
            self.assertEqual(len([x for x in items if su.parse_offer(x)]),len(su.TRACKS))
            self.assertIn(su.offer_id("relic",3),{x["id"] for x in items})
            before=list(items);su.on_shop_stocked(run,items,random.Random(1));self.assertEqual(items,before)

if __name__ == "__main__":
    unittest.main()
