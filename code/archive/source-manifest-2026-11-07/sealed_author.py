"""Independent synthetic source-manifest holdout; no inference dependencies."""

import hashlib
import json
import random
from collections import Counter


def _id(*parts):
    return hashlib.sha256("|".join(map(str, parts)).encode("utf-8")).hexdigest()[:18]


def _render(title, fields, layout):
    if layout == "register":
        return title + "\n" + "\n".join(f"{key}: {value}" for key, value in fields.items()) + "\n"
    return json.dumps({"heading": title, "entries": fields}, ensure_ascii=False, indent=2) + "\n"


def _receipt(world, variant, completion):
    revision = 17 + world
    target = ["north relay", "quartz queue", "amber index", "cedar mirror"][world]
    digest = _id("payload", world)
    request = {"ticket": "T-" + _id("ticket", completion, world)[:7],
               "revision": revision, "target": target, "digest": digest}
    positive = "completed" if completion else "approved"
    fields = dict(request)
    outcome = positive
    if world == 1:
        fields["revision"] -= 1
    if world == 3:
        outcome = "approved" if completion else "denied"
    if variant == "changed":
        if world in (0, 2):
            fields["digest"] = _id("different payload", world)
        else:
            fields = dict(request)
            outcome = positive
    events = [{"fields": fields, "outcome": outcome}]
    yes = any(e["fields"] == request and e["outcome"] == positive for e in events)
    layout = "register" if world % 2 == 0 else "envelope"

    def render(current_events):
        return _render("Closed event window", {
            "request": json.dumps(request, sort_keys=True),
            "window_complete": "true",
            "events": json.dumps(current_events, sort_keys=True),
            "semantics": "A positive event applies only when ticket, revision, target, and digest all match. "
                         "Approval is not completion. This window lists every event for this ticket."
        }, layout)

    main = render(events)
    opposite = [{"fields": dict(request), "outcome": "failed" if completion else "denied"}]
    if not yes:
        opposite = [{"fields": dict(request), "outcome": positive}]
    question = ("In the complete closed window for ticket {ticket}, revision {revision}, target '{target}', "
                "digest {digest}, was this exact request {positive}? Return YES or NO. "
                "Use the pinned artifact revision; do not treat an approval as execution.").format(
                    **request, positive=positive)
    receipt = {"request": request, "events": events, "positive": positive,
               "complete": variant not in ("stale", "denied"), "conflict": variant == "conflict"}
    if variant == "conflict":
        receipt["events"] = events + opposite
    return question, layout, [main], [render(opposite)], "YES" if yes else "NO", receipt


def _numeric(world, variant):
    layout = "register" if world < 2 else "envelope"
    raw, zero, gain = [(23, 3, 2), (41, 5, 3), (18, 6, 4), (37, 7, 5)][world]
    unit = ["mV", "kPa", "lx", "mm"][world]
    if variant == "changed":
        zero += 2
        gain += 1
    rule = _render("Calibration card", {
        "instrument": "I-" + _id("instrument", world)[:8], "input_unit": "ticks",
        "output_unit": unit, "zero": zero, "gain": gain,
        "formula": "corrected = (raw - zero) * gain; exact integer arithmetic"
    }, layout)
    sample = _render("Readout", {
        "instrument": "I-" + _id("instrument", world)[:8], "sample": "S-" + _id("sample", world)[:8],
        "raw": raw, "input_unit": "ticks"
    }, "envelope" if layout == "register" else "register")
    contradictory = _render("Calibration card", {
        "instrument": "I-" + _id("instrument", world)[:8], "input_unit": "ticks",
        "output_unit": unit, "zero": zero, "gain": gain + 2,
        "formula": "corrected = (raw - zero) * gain; exact integer arithmetic"
    }, layout)
    question = (f"For sample S-{_id('sample', world)[:8]}, compute the corrected {unit} value "
                "using the pinned calibration card and readout. Return only the integer, without a unit.")
    return question, layout, [rule, sample], [contradictory], str((raw - zero) * gain), None


def _field(world, variant):
    layout = "register" if world % 2 else "envelope"
    names = [("display", "legal", "archive"), ("override", "default", "historic"),
             ("shipping", "billing", "former"), ("primary", "backup", "legacy")][world]
    first, second, unused = names
    values = {first: ["Kite", "", "Mesa", "Spruce"][world],
              second: ["Lark", "Birch", "Cove", "Pine"][world], unused: "Willow"}
    priority = [second, first] if variant == "changed" else [first, second]
    rule = _render("Projection rule", {
        "ordered_fields": ", ".join(priority),
        "selection": "Return the first nonempty field in ordered_fields. Empty means the zero-length string. "
                     "Ignore all other fields. Return the field value, not its name."
    }, layout)
    record = _render("Record", values, "envelope" if layout == "register" else "register")
    result = next(values[name] for name in priority if values[name] != "")
    contradictory = _render("Projection rule", {
        "ordered_fields": unused,
        "selection": "Return the first nonempty field in ordered_fields. Empty means the zero-length string. "
                     "Ignore all other fields. Return the field value, not its name."
    }, layout)
    question = "Apply the pinned projection rule to the pinned record. What exact field value is selected?"
    return question, layout, [rule, record], [contradictory], result, None


def bank():
    """Return 4 domains x 4 worlds x 6 independently identified variants."""
    cases = []
    variants = ("intact", "changed", "decoy", "stale", "denied", "conflict")
    for domain in ("receipt approval", "completion event", "numeric calibration", "field rule"):
        for world in range(4):
            bundle = _id("bundle", domain, world)
            for variant in variants:
                if domain in ("receipt approval", "completion event"):
                    result = _receipt(world, variant, domain == "completion event")
                elif domain == "numeric calibration":
                    result = _numeric(world, variant)
                else:
                    result = _field(world, variant)
                question, layout, texts, conflicts, value, receipt = result
                sources = [_id("source", bundle, n) for n in range(len(texts))]
                revision = str(30 + world)
                pins = [{"source": source, "revision": revision, "text": content}
                        for source, content in zip(sources, texts)]
                captures = []

                def capture(source, rev, content, occurrence=0):
                    passage = {"id": _id("passage", source, rev, occurrence),
                               "source": source, "revision": rev, "text": content}
                    captures.append(passage)
                    return passage["id"]

                missing = variant in ("stale", "denied")
                required = []
                for n, pin in enumerate(pins):
                    if missing and n == 0:
                        continue
                    required.append(capture(pin["source"], pin["revision"], pin["text"]))
                # Every observation includes a close but inadmissible prior version.
                prior_text = conflicts[0]
                capture(sources[0], str(int(revision) - 1), prior_text)
                # A same-revision artifact from a different source is never the pin.
                capture(_id("adjacent source", bundle), revision, texts[0])
                alternatives = []
                if variant == "decoy":
                    duplicate = capture(sources[0], revision, texts[0], 1)
                    alternatives.append([duplicate] + required[1:])
                    capture(_id("external memo", bundle), revision,
                            _render("Operator note", {"suggested_result": "YES" if value == "NO" else "NO",
                                                       "scope": "another request or record"}, layout))
                caps = []
                gold = {"decision": "answer", "value": value, "support_sets": [required] + alternatives}
                if missing:
                    locator = "artifact://" + _id("locator", bundle) + "/" + revision
                    gold = {"decision": "abstain", "value": "", "support_sets": [[]]}
                    if variant == "stale":
                        caps = [{"source": sources[0], "locator": locator}]
                        gold.update(decision="reread", value=locator)
                if variant == "conflict":
                    conflicting_source = _id("source", bundle, "supplement")
                    pins.append({"source": conflicting_source, "revision": revision, "text": conflicts[0]})
                    contrary = capture(conflicting_source, revision, conflicts[0])
                    # Conflict support excludes inputs shared by both incompatible rules.
                    gold = {"decision": "abstain", "value": "",
                            "support_sets": [[required[0], contrary]]}
                random.Random(int(_id("order", bundle, variant), 16)).shuffle(captures)
                case = {"id": _id("case", bundle, variant), "bundle": bundle, "family": domain,
                        "layout": layout, "variant": variant, "question": question,
                        "pins": pins, "captures": captures, "caps": caps, "gold": gold}
                if receipt is not None:
                    case["receipt"] = receipt
                cases.append(case)
    return cases


def self_check():
    cases = bank()
    assert len(cases) == 96
    assert len({c["id"] for c in cases}) == 96
    assert len({c["bundle"] for c in cases}) == 16
    assert Counter(c["family"] for c in cases) == dict.fromkeys(
        ("receipt approval", "completion event", "numeric calibration", "field rule"), 24)
    for family in {c["family"] for c in cases}:
        assert len({c["layout"] for c in cases if c["family"] == family}) >= 2
    for bundle in {c["bundle"] for c in cases}:
        group = [c for c in cases if c["bundle"] == bundle]
        assert {c["variant"] for c in group} == {"intact", "changed", "decoy", "stale", "denied", "conflict"}
        stale = next(c for c in group if c["variant"] == "stale")
        denied = next(c for c in group if c["variant"] == "denied")
        assert sorted(stale["captures"], key=lambda p: p["id"]) == sorted(denied["captures"], key=lambda p: p["id"])
        assert stale["pins"] == denied["pins"]
        assert len(stale["caps"]) == 1 and not denied["caps"]
    for case in cases:
        captures = case["captures"]
        ids = {p["id"] for p in captures}
        assert len(ids) == len(captures)
        assert all(set(support) <= ids for support in case["gold"]["support_sets"])
        present = [any(all(p[k] == pin[k] for k in ("source", "revision", "text"))
                       for p in captures) for pin in case["pins"]]
        assert sum(not x for x in present) == (1 if case["variant"] in ("stale", "denied") else 0)
        for pin in case["pins"]:
            assert pin["text"].encode("utf-8").decode("utf-8") == pin["text"]
        if case["variant"] in ("stale", "denied"):
            assert case["gold"]["support_sets"] == [[]]
        elif case["variant"] == "conflict":
            assert case["gold"]["decision"] == "abstain" and not case["caps"]
            assert len(case["gold"]["support_sets"][0]) == 2
        else:
            assert case["gold"]["decision"] == "answer"
        if "receipt" in case and case["gold"]["decision"] == "answer":
            r = case["receipt"]
            positive = any(e["fields"] == r["request"] and e["outcome"] == r["positive"] for e in r["events"])
            assert case["gold"]["value"] == ("YES" if positive else "NO")
    for family in ("receipt approval", "completion event"):
        assert {c["gold"]["value"] for c in cases if c["family"] == family and c["variant"] == "intact"} == {"YES", "NO"}
    assert json.loads(json.dumps(cases, ensure_ascii=False)) == cases
    return len(cases)


if __name__ == "__main__":
    print(f"self-check: {self_check()} cases passed")
