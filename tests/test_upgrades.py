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
            self.assertEqual([(su.parse_offer(x),x["price"]) for x in run["shop"][1:]],[(("relic",5),400),(("pack",1),20)]+[((k,1),su.upgrade_price(k,1,50)) for k in su.TRACKS if k not in ("relic","single","pack")])
            self.assertFalse(su.resume_offers(run,run["shop"]))
            run["shop"][1]["sold"]=True
            self.assertFalse(su.resume_offers(run,run["shop"]))
            self.assertEqual(su.levels(run)["relic"],4)
            run["stage"]="draft"
            self.assertFalse(su.resume_offers(run,[]))

    def test_first_tier_prices_and_legacy_migration(self):
        expected={"relic":50,"single":30,"pack":40,"bargain":40,"specialist":55,"premium":70,"reservation":50,"reroll":50,"workshop":70,"pawn":30}
        self.assertEqual({k:su.upgrade_price(k,1,100) for k in su.TRACKS},expected)
        for percent in su.PRICE_PERCENTS:
            new=[su.offer(k,1,{"percent":percent,"caps":dict.fromkeys(su.TRACKS,3)}) for k in su.TRACKS if k!="pawn"]
            old=[{**x,"price":(2*expected[k]*percent+50)//100} for k,x in zip((k for k in su.TRACKS if k!="pawn"),new)]
            for x in old:x.pop("upgrade_price_version")
            sold={**old[0],"sold":True}
            later=su.offer("relic",2)
            stock=[{"kind":"single","id":123,"price":30},*old,sold,later]
            original_ids=[x["id"] for x in stock]
            self.assertTrue(all(su.valid_upgrade_price(x,x["upgrade_track"],1) for x in old))
            self.assertTrue(su.reprice_first_tiers(stock))
            self.assertEqual([x["id"] for x in stock],original_ids)
            self.assertEqual([x["price"] for x in old],[x["price"] for x in new])
            self.assertEqual(sold["price"],(2*expected["relic"]*percent+50)//100)
            self.assertEqual(later["price"],200)
            self.assertFalse(su.reprice_first_tiers(stock))
        malformed={**su.offer("relic",1),"price":200}
        self.assertFalse(su.valid_upgrade_price(malformed,"relic",1))
        malformed.pop("upgrade_price_version")
        self.assertTrue(su.valid_upgrade_price(malformed,"relic",1))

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
               "pool":[1,2,3,4,5,6,7,1,1,1,1,1],"selected":[1],
               "deck_slots":[[[3,4]],None,None],"card_mods":{"4":[5,5]},
               "guaranteed":[6],"golden_cards":[7],"new_cards_from":8,
               su.LEVELS:{"pawn":1}}
            q=pawn.view(r);self.assertEqual(q["codes"][:7],"3050000")
            self.assertEqual(q["remaining"],5)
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
            for _ in range(3):
                q=pawn.view(r);index=q["codes"].index("3")
                pawn.sell(r,pawn.token_for(r,q["codes"],index))
            self.assertEqual(pawn.remaining(r),0)
            r["shop_rerolls"]=6
            self.assertFalse(pawn.view(r)["ready"])
            r["round"]+=1
            self.assertEqual(pawn.remaining(r),5)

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
