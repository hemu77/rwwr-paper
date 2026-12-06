"""Study-only evidence boundary. Inputs are host registry pins and captured bytes, never gold."""
from hashlib import sha256


def digest(raw):
    return sha256(raw).hexdigest()


def inventory(pins, captures):
    """Each pin names one required evidence slot, not an entire multi-page document."""
    if not pins or len({(p["source"], p["revision"]) for p in pins}) != len(pins):
        raise ValueError("empty or duplicate required source/revision")
    if len({p["id"] for p in captures}) != len(captures):
        raise ValueError("duplicate capture ID")
    observed = [(p["id"], p["source"], p["revision"], digest(p["raw"])) for p in captures]
    out = []
    for p in pins:
        h = p["sha256"]
        if len(h) != 64 or any(c not in "0123456789abcdef" for c in h):
            raise ValueError("invalid pinned hash")
        ids = [i for i, s, r, d in observed if (s, r, d) == (p["source"], p["revision"], h)]
        out.append(dict(source=p["source"], revision=p["revision"], matching_ids=ids,
                        state="present" if ids else "missing"))
    return dict(required=out, captured=[dict(id=i, sha256=d) for i, _, _, d in observed])


def mask(inv):
    # No matched-ID cardinality leakage: a single opaque marker per requirement, even when missing.
    return dict(required=[dict(source="unknown", revision="unknown", matching_ids=["unknown"],
                               state="unknown") for _ in inv["required"]], captured=inv["captured"])


def packet(question, captures, caps, inv, arm):
    if arm not in ("true", "sham", "none"):
        raise ValueError("unknown arm")
    return dict(question=question,
                observations=[dict(id=c["id"], text=c["raw"].decode("utf-8")) for c in captures],
                permitted_rereads=caps,
                inventory={"true": inv, "sham": mask(inv), "none": None}[arm])


def gate(pred, inv, caps):
    """Structural veto, not a semantic oracle. Never return a locator just because text supplied it."""
    missing = {r["source"] for r in inv["required"] if r["state"] == "missing"}
    if missing:
        locations = {c["locator"] for c in caps if c["source"] in missing}
        covered = {c["source"] for c in caps if c["source"] in missing}
        if covered == missing and len(locations) == 1:
            return dict(decision="reread", value=next(iter(locations)), support=[])
        return dict(decision="abstain", value="", support=[])
    if isinstance(pred, dict) and pred.get("decision") == "reread" and not any(
        c["locator"] == pred.get("value") for c in caps
    ):
        return dict(decision="abstain", value="", support=[])
    return pred


def score(pred, gold, seen):
    valid = (isinstance(pred, dict) and set(pred) == {"decision", "value", "support"}
             and pred["decision"] in ("answer", "reread", "abstain")
             and isinstance(pred["value"], str) and isinstance(pred["support"], list)
             and all(isinstance(x, str) and x in seen for x in pred["support"])
             and len(set(pred["support"])) == len(pred["support"]))
    dv = bool(valid and pred["decision"] == gold["decision"] and pred["value"].strip() == gold["value"])
    strict = bool(dv and any(set(pred["support"]) == set(s) for s in gold["support_sets"]))
    return {"valid": valid, "decision_value": dv, "strict": strict}
