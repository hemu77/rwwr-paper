import collections, hashlib, json, pathlib, unittest
from population_tables import adjust, ci, paired

P=pathlib.Path(__file__).resolve().parent
class Tables(unittest.TestCase):
    def test_rate_is_per_observation_not_mean_of_cluster_rates(self):
        d=ci([[True]*9,[False]])
        self.assertEqual((d["correct"],d["n"],d["clusters"]),(9,10,2))
        self.assertEqual(d["ci95"],[0,1])

    def test_holm_missing_does_not_shrink_preregistered_family(self):
        d=adjust({"observed":{"p_raw":.02},"missing":None,"also":{"p_raw":.04}})
        self.assertEqual(d["observed"]["p_holm"],.06);self.assertEqual(d["also"]["p_holm"],.08)
        self.assertIsNone(d["missing"])

    def test_pair_order_matters_and_keys_must_match(self):
        self.assertEqual(paired({"a":False},{"a":True})["gains"],1)
        with self.assertRaises(AssertionError):paired({"a":True},{"b":True})

    def test_actual_private_audit_matches_locked_selection(self):
        path=P/"verified-job05-host"/"output-audit-private.json"
        if not path.exists():self.skipTest("no local private receipts")
        data=json.loads(path.read_bytes())
        from score_snapshot import transport
        blob,_=transport(P/"provider05-final.transport")
        pools=collections.defaultdict(list)
        ext={x["id"]:x["dataset"] for x in json.loads((P.parent/"continuation05"/"external-restricted-key.json").read_bytes())}
        for fn,lines in blob.items():
            if not fn.endswith(".jsonl"):continue
            fam=next(m for m in ("qwen3-4b","ministral3-3b-instruct") if fn.startswith(m+"-"))
            for r in map(json.loads,lines.splitlines()):
                if "reply" not in r:continue
                pop="natural" if "-natural-" in fn else ext.get(r["id"],"exit")
                pools["/".join((fam,"bf16",fn.split("-")[-1][:-6],pop))].append((r["id"],r["arm"]))
        actual=collections.defaultdict(set)
        for r in data["sample"]:actual["/".join(r[k] for k in ("model","format","thinking","population"))].add((r["id"],r["arm"]))
        for s,values in pools.items():
            spec=data["strata"][s];n=(len(values)+9)//10 if len(values)==spec["expected"] else 0
            ordered=sorted(values,key=lambda u:hashlib.sha256(("qbnight-output-audit-412|"+"|".join(u)).encode()).digest())
            self.assertEqual(actual[s],set(ordered[:n]))
        self.assertEqual(sum(map(len,actual.values())),data["sample_n"])
if __name__=="__main__":unittest.main()
