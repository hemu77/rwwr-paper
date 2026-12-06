"""Pure request/receipt adapters, no access to weights, host, network, documents or scoring keys."""
import hashlib
import json

MODELS={"qwen3-4b","qwen35-4b","ministral3-3b-instruct"}
BACKENDS={"vllm-bf16","llamacpp-q4_k_m"}
def sha(v):
    return hashlib.sha256(json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()).hexdigest()
def render(logical,backend,family,served_model,thinking,max_tokens,seed=412):
    if backend not in BACKENDS or family not in MODELS or not isinstance(served_model,str) or not served_model.strip():raise ValueError("unknown serving identity")
    if type(max_tokens)!=int or not 16<=max_tokens<=8192 or type(seed)!=int:raise ValueError("token cap/seed")
    if type(thinking)!=bool or (family=="ministral3-3b-instruct" and thinking):
        raise ValueError("requested checkpoint has no run-time thinking toggle")
    if set(logical)!={"id","arm","logical_sha256","messages","json_schema"}:raise ValueError("not a frozen logical request")
    spec={k:logical[k] for k in ("messages","json_schema")}
    if sha(spec)!=logical["logical_sha256"]:raise ValueError("logical request changed")
    body={"model":served_model,"messages":spec["messages"],"temperature":0,"seed":seed,"stream":False,"max_tokens":max_tokens}
    if family.startswith("qwen"):body["chat_template_kwargs"]={"enable_thinking":thinking}
    schema=spec["json_schema"]
    if schema is not None:
        if backend=="vllm-bf16":body["structured_outputs"]={"json":schema}
        else:body["response_format"]={"type":"json_schema","json_schema":{"name":"answer_record","strict":True,"schema":schema}}
    return {"id":logical["id"],"arm":logical["arm"],"logical_sha256":logical["logical_sha256"],
            "wire_sha256":sha(body),"body":body}

def read_reply(response,served_model):
    """Nonterminal/absent messages never become abstentions; retain unmodified final and reasoning channels."""
    if not isinstance(response,dict) or response.get("model")!=served_model:
        raise ValueError("server did not identify the requested served model")
    if "error" in response or len(response.get("choices",[]))!=1:raise ValueError("missing or multiple completions")
    choice=response["choices"][0];msg=choice["message"]
    if msg.get("role")!="assistant" or type(msg.get("content")) is not str or msg.get("tool_calls"):
        raise ValueError("no single textual assistant response")
    channels={k:msg[k] for k in ("reasoning","reasoning_content") if msg.get(k) is not None}
    if any(type(v) is not str for v in channels.values()):raise ValueError("invalid reasoning channel")
    return {"raw":msg["content"],"stop":choice.get("finish_reason"),"reasoning_channels":channels,
            "usage":response.get("usage"),"server_model":response["model"],"server_id":response.get("id")}
