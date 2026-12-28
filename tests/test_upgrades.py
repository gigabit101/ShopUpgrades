"""Portable unit tests for upgrade rank, eligibility, rows and purchase validation."""
import importlib.util
from pathlib import Path
import random
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("upgrades", ROOT / "code/python/hooks.py")
su = importlib.util.module_from_spec(spec)
spec.loader.exec_module(su)

class Upgrades(unittest.TestCase):
    def test_sanitized_levels_and_offers(self):
        self.assertEqual(su.levels({}), {"relic":0,"single":0,"pack":0})
        self.assertEqual(su.levels({su.LEVELS:{"relic":50,"single":-4,"pack":True}}), {"relic":3,"single":0,"pack":0})
        for k in su.TRACKS:
            for rank in range(1,4):
                item=su.offer(k,rank)
                self.assertEqual(su.parse_offer(item),(k,rank))
                self.assertEqual(item["price"],su.TRACKS[k][2][rank-1])
                self.assertFalse(item["sold"])
                self.assertNotIn("code",item)
        self.assertIsNone(su.parse_offer({"kind":"artifact","id":"shop_upgrades_relic_1"}))
        self.assertIsNone(su.parse_offer({"kind":"mod","id":"shop_upgrades_relic_4"}))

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
            self.assertEqual(len([x for x in items if su.parse_offer(x)]),3)
            self.assertIn(su.offer_id("relic",3),{x["id"] for x in items})
            before=list(items);su.on_shop_stocked(run,items,random.Random(1));self.assertEqual(items,before)

if __name__ == "__main__":
    unittest.main()
