import copy,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"release/qb-night"))
from requests_grid import logical,ARMS
from wire import render,read_reply
class Controls(unittest.TestCase):
    def setUp(self):
        self.item={"id":"demo","question":"Which drawer?","records":[{"status":"archived","date":"2010","text":"A"},{"status":"current","date":"2011","text":"B"}]}
    def test_all_arms_without_leaking_format_or_archives(self):
        for a in ARMS:
            s=logical(self.item,a)
            for backend,field in [("vllm-bf16","structured_outputs"),("llamacpp-q4_k_m","response_format")]:
                z=render(s,backend,"qwen3-4b","exact-server-alias",False,256)
                self.assertEqual(z["body"]["messages"],s["messages"])
                self.assertEqual(field in z["body"],a.grammar)
                self.assertEqual("archived" in str(z["body"]["messages"]),not a.filtered)
                self.assertFalse(z["body"]["chat_template_kwargs"]["enable_thinking"])
    def test_hash_and_ministral(self):
        s=logical(self.item,ARMS[-1]);orig=copy.deepcopy(s)
        z=render(s,"vllm-bf16","ministral3-3b-instruct","mini",False,256)
        self.assertNotIn("chat_template_kwargs",z["body"])
        with self.assertRaises(ValueError):render(orig,"vllm-bf16","ministral3-3b-instruct","mini",True,256)
        s["messages"][1]["content"]="post-freeze edit"
        with self.assertRaises(ValueError):render(s,"vllm-bf16","qwen35-4b","model",False,256)
    def test_never_repair_truncation(self):
        r={"model":"frozen","choices":[{"message":{"role":"assistant","content":"{\"answer\":","reasoning":"private scratch"},"finish_reason":"length"}]}
        o=read_reply(r,"frozen");self.assertEqual((o["stop"],o["raw"]),("length",'{"answer":'));self.assertNotIn("scratch",o["raw"])
        with self.assertRaises(ValueError):read_reply(r,"wrong-checkpoint")
if __name__=="__main__":unittest.main()
