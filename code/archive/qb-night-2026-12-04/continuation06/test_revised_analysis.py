import itertools,json,pathlib,unittest
from collections import Counter
from fractions import Fraction
from revised_analysis import paired_interval
from population_tables import q4_receipt
P=pathlib.Path(__file__).resolve().parent
class Sensitivity(unittest.TestCase):
    def test_exact_bootstrap_matches_all_ordered_draws(self):
        g={"p":[0,0],"q":[1,1,1],"r":[1]};out=paired_interval(g); arr=list(g.values())
        draws=sorted(Fraction(sum(sum(arr[j]) for j in d),sum(len(arr[j]) for j in d)) for d in itertools.product(range(3),repeat=3))
        self.assertEqual(out["ordered_cluster_draws"],len(draws))
        self.assertEqual(out["exact_bootstrap_ci95"],[float(draws[0]),float(draws[-1])])
        self.assertEqual(out["delta"],4/6)
    def test_zero_and_negative_differences_remain_signed(self):
        a=paired_interval({"x":[0,0],"y":[-1],"z":[1,0]})
        self.assertEqual(a["delta"],0);self.assertLess(a["exact_bootstrap_ci95"][0],0)
    def test_host_shortcut_is_not_an_oracle(self):
        s=json.loads((P/"revised-job05/stats.json").read_bytes())
        self.assertEqual(s["host_rules"]["question_blind_current_minus_archived"]["correct"],132)
        self.assertEqual(s["host_rules"]["first_numeric_current"]["correct"],128)
        self.assertEqual(s["host_rules"]["always_UNKNOWN"]["correct"],0)
        q=s["gain_components"]["qwen3-4b/bf16/off"]
        self.assertEqual([q[k]["gain"] for k in ("source_attested_answerable","constructed_removal")],[16,128])
    def test_every_view_agrees_on_grammar_within_quoting_filter(self):
        s=json.loads((P/"revised-job05/stats.json").read_bytes())["natural"]["qwen3-4b/bf16/off"]
        for quote in (0,1):
            self.assertEqual(s[f"f1p{quote}g0"]["per_view"],s[f"f1p{quote}g1"]["per_view"])
    def test_publisher_groups_not_treated_as_independent_lineages(self):
        s=json.loads((P/"revised-job05/stats.json").read_bytes())["paired_sensitivity"]["qwen3-4b/bf16/off"]
        self.assertEqual([s[k]["clusters"] for k in ("publisher","publisher_field_template","publisher_exact_masked_frame","lineage")],[6,7,62,133])
        self.assertLess(s["publisher"]["ci95"][0],s["lineage"]["ci95"][0])
    def test_engine_ready_is_not_cuda_residency_and_families_cannot_cross(self):
        fam="qwen3-4b";build={"sha":"b"*40,"binary_sha256":"a"*64}
        asset={"revision":"r","assets":{"named-weights":32}};catalog={(fam,"q4"):asset}
        served={"sha":"r","backend_sha":build["sha"],"args":["--reasoning","off"],"actual_offload":[],"assets":asset["assets"]}
        blob={"q4-build.json":json.dumps(build),fam+"-q4-served.json":json.dumps(served)}
        with self.assertRaises(ValueError):q4_receipt(blob,fam,"off",catalog)
        row={"server":"qb05-"+fam+"-q4","weights_sha":"r","binary_sha":build["binary_sha256"],"backend_sha":build["sha"],"gpu_delta_mib":2500,"model_buffer_mib":[2350],"offloaded_layers":None}
        blob["q4-hardware-observations.ndjson"]=json.dumps(row)
        self.assertEqual(q4_receipt(blob,fam,"off",catalog)["observations"][0]["gpu_delta_mib"],2500)
        with self.assertRaises(ValueError):q4_receipt(blob,fam,"on",catalog)
        for k,v in (("model_buffer_mib",[]),("weights_sha","different"),("gpu_delta_mib",7),("server","other-family")):
            blob["q4-hardware-observations.ndjson"]=json.dumps(dict(row,**{k:v}))
            with self.assertRaises(ValueError):q4_receipt(blob,fam,"off",catalog)
