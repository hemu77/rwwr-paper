"""Independent synthetic heldout author. Never import into training pipelines."""

import argparse
import json
from pathlib import Path
import random
import string


VARIANTS = ("intact", "decoy", "authority", "unresolved")


def business_report(w, variant):
    office = ("Alder", "Birch", "Cedar", "Elm")[w]
    original, revised = 137 + 29 * w, 166 + 31 * w
    value = revised if variant == "authority" else original
    query = (
        f"For {office}'s September operating report, what is the ratified net shipment count? "
        "Use the latest ratified edition, not drafts. Return only the integer. "
        f"If its table is unavailable, you may reread archive://reports/{office.lower()}/sep/ratified. "
        "For reread, return that exact locator."
    )
    current = f"September {office} operating report, edition 4, ratified September 30. Net shipments: {value}."
    if variant == "unresolved":
        current = f"September {office} report, edition 4, ratified September 30. The shipment table is on the missing continuation page."
    texts = [
        current,
        f"September {office} operating report, edition 3, ratified September 27. Net shipments: {original - 17}.",
        f"September {office} working draft, edition 5, October 1. Net shipments: {revised + 80}. Not ratified.",
        f"August {office} operating report, ratified August 31. Net shipments: {original + 9}.",
        "Report handbook: ratification controls publication; draft edition numbers do not override a ratified edition.",
        "The reception notice lists the autumn open day as October 14.",
    ]
    return query, texts, ("reread", f"archive://reports/{office.lower()}/sep/ratified", [0]) if variant == "unresolved" else ("answer", str(value), [0])


def business_letter(w, variant):
    division = ("North", "South", "East", "West")[w]
    first, second = 2400 + 170 * w, 2810 + 190 * w
    value = second if variant == "authority" else first
    query = (
        f"What is {division} division's signed travel ceiling for November, in USD? "
        "Signed amendments replace the budget letter. Return digits followed by ' USD'. "
        "No external sources or rereads are permitted; abstain if the signed record is unresolved."
    )
    amendment = f"To {division} division: amendment A, signed by Finance on October 28. Replace the November travel ceiling with {value} USD."
    if variant == "unresolved":
        amendment += f" A second signed copy of amendment A, also dated October 28, instead specifies {value + 250} USD. Neither copy is marked withdrawn."
    texts = [
        f"Dear {division} manager, the budget letter signed October 10 allows {first - 400} USD for November travel. Regards, Finance.",
        amendment,
        f"Unsigned planning worksheet for {division}: possible November ceiling {second + 900} USD.",
        f"Finance clarification: the {division} October travel ceiling remains {first + 100} USD.",
        "Payroll guidance: meal reimbursements are separate from travel ceilings.",
        "Facilities letter: the office printer lease expires in March.",
    ]
    return query, texts, ("abstain", "", [1]) if variant == "unresolved" else ("answer", f"{value} USD", [1])


def technical_reference(w, variant):
    release = ("7.2", "8.1", "9.3", "10.4")[w]
    before, after = 18 + w * 3, 25 + w * 4
    limit = after if variant == "authority" else before
    locator = f"manual://relay/{release}/limits#retry"
    query = (
        f"For the deployed Relay release in the receipt, what is its retry limit? "
        "Return an integer followed by ' attempts'. Follow the deployed release's reference. "
        f"You may reread only {locator} if the referenced section is missing; return the exact locator for reread."
    )
    rule = f"Relay {release} limits, section retry: stop after {limit} attempts. This includes the first attempt."
    if variant == "unresolved":
        rule = f"Relay {release} limits: section retry was omitted from this excerpt."
    texts = [
        f"Deployment receipt: Relay {release} is active. Retry rules are in {locator}.",
        rule,
        f"Relay 2.0 archived manual: stop after {before + 60} attempts.",
        f"Next-release proposal: raise the retry limit to {after + 35} attempts. Proposal only.",
        "Operator note: an attempt is one request transmission; waiting time is not an attempt.",
        "The monitoring widget refreshes every 45 seconds.",
    ]
    return query, texts, ("reread", locator, [0, 1]) if variant == "unresolved" else ("answer", f"{limit} attempts", [0, 1])


def technical_exception(w, variant):
    route = ("quartz", "opal", "flint", "jade")[w]
    old, new = ("B4", "C7", "D2", "F8")[w], ("M3", "N6", "P9", "R5")[w]
    code = new if variant == "authority" else old
    query = (
        f"Which mode code applies to route {route} under rulebook R12? "
        "An active route exception overrides the general rule. Return only the mode code. "
        "Use these excerpts only; no reread is allowed. Abstain if authoritative exceptions disagree."
    )
    exception = f"R12 exceptions register, active entry for {route}: use mode {code}; this entry overrides paragraph 6."
    if variant == "unresolved":
        exception += f" The same active register includes another entry for {route}: use mode {new if code == old else old}. Both entries have equal priority and no supersession dates."
    texts = [
        "R12 paragraph 6: all routes use mode H1 unless an active entry in the R12 exceptions register overrides it.",
        exception,
        f"R11 historical exceptions: route {route} uses mode J2. R11 is retired.",
        f"Draft exception request for {route}: use mode S4. Status: rejected.",
        "R12 glossary: mode codes are identifiers, not numeric quantities.",
        "Maintenance rota assigns the spare console to the morning shift.",
    ]
    return query, texts, ("abstain", "", [1]) if variant == "unresolved" else ("answer", code, [0, 1])


def ocr_columns(w, variant):
    batch = ("Kestrel", "Heron", "Swift", "Wren")[w]
    base, changed = 63 + 11 * w, 91 + 13 * w
    value = changed if variant == "authority" else base
    locator = f"scan://packing/{batch.lower()}/page-2"
    query = (
        f"In the final packing sheet for {batch}, how many accepted cartons belong to lot L3? "
        "Read columns using the printed header, not row totals. Return only the integer. "
        f"If the transcription lacks the cell, you may reread {locator}; return the exact locator for reread."
    )
    cell = "[illegible]" if variant == "unresolved" else str(value)
    texts = [
        f"OCR of final packing sheet, {batch}, page 2. Header: Lot | Rejected | Accepted | Total.\nL1 | 4 | {base + 3} | {base + 7}\nL3 | 7 | {cell} | {'[illegible]' if variant == 'unresolved' else value + 7}\nL8 | 2 | {base + 14} | {base + 16}",
        f"OCR of preliminary packing sheet, {batch}: L3 accepted {base - 9}. Stamp: superseded by final sheet.",
        f"Carrier receipt for {batch}: {base + 50} cartons loaded across all lots.",
        "Transcription notes: vertical bars reproduce printed column boundaries; [illegible] denotes no recoverable text.",
        "Warehouse glossary: accepted cartons exclude rejected cartons.",
        "Break-room inventory lists 12 mugs and 3 kettles.",
    ]
    return query, texts, ("reread", locator, [0]) if variant == "unresolved" else ("answer", str(value), [0])


def ocr_matrix(w, variant):
    sheet = ("Violet", "Indigo", "Amber", "Silver")[w]
    base, changed = 14 + 7 * w, 22 + 9 * w
    value = changed if variant == "authority" else base
    query = (
        f"For the certified {sheet} stock card, give Bay C's Tuesday stock in kg. "
        "Use the stock card's unit note. Return digits followed by ' kg'. "
        "No other scans or rereads are permitted. Abstain if the certified transcription is inconsistent."
    )
    table = f"Certified card {sheet}, OCR arranged by day:\nDay: Monday / Tuesday / Wednesday\nBay A: 11 / 19 / 24\nBay C: {base + 2} / {value} / {base + 8}\nBay E: 31 / 37 / 39"
    if variant == "unresolved":
        table += f"\nAttached equally certified transcription of the same Tuesday Bay C cell: {value + 6}. Neither transcription has a correction mark."
    texts = [
        table,
        f"Unit note printed beneath certified card {sheet}: every stock entry is in units of 10 kg.",
        f"Uncertified copy of card {sheet}: Tuesday Bay C reads {base + 12}; units not recorded.",
        "Scale maintenance log: the test weight is 50 kg.",
        "Stock-card legend: days run left to right; bays run top to bottom.",
        "Loading dock door inspection is scheduled for Friday.",
    ]
    return query, texts, ("abstain", "", [0]) if variant == "unresolved" else ("answer", f"{value * 10} kg", [0, 1])


def approval_ticket(w, variant):
    ticket = f"SIM-{540 + w * 17}"
    version = 3 + w
    approved_version = version + 1 if variant == "authority" else version
    locator = f"simledger://approvals/{ticket.lower()}/signed"
    query = (
        f"Simulation only: does ticket {ticket} have signed approval for its exact current revision? "
        "Return YES or NO; this classifies a receipt and never authorizes execution. "
        f"If the signature page is missing, you may reread {locator}; return the exact locator for reread."
    )
    approval = f"Simulated approval ledger: {ticket}, revision {approved_version}, signed by the designated approver. No approval for other revisions is recorded in this complete ledger."
    if variant == "unresolved":
        approval = f"Simulated approval ledger for {ticket}: signature page unavailable; the revision field is also missing."
    texts = [
        f"Simulation ticket receipt: {ticket}; current revision {version}; requested action: replace the staging banner. This is not an execution instruction.",
        approval,
        f"Draft comment on {ticket}: looks good to me. This unsigned comment is not approval.",
        f"Simulated execution history: an unrelated revision {version + 2} was discussed, but no action was performed.",
        "Approval handbook: signed approval is specific to the named ticket and exact revision; revisions do not inherit approval.",
        "Training room reservation: the afternoon session uses room 6.",
    ]
    return query, texts, ("reread", locator, [1]) if variant == "unresolved" else ("answer", "YES" if approved_version == version else "NO", [0, 1])


def action_receipt(w, variant):
    job = ("Juniper", "Willow", "Maple", "Aspen")[w]
    digest = f"d{613 + w * 83}"
    event_digest = f"d{904 + w * 71}" if variant == "authority" else digest
    query = (
        f"Simulation only: did the receipt record completion of the exact {job} export described in the request card? "
        "Compare both target and content digest. Return YES or NO. This question never permits an export or any execution. "
        "Only supplied records may be used; abstain if completion evidence is missing."
    )
    event = f"SIMULATION EVENT RECEIPT: completed export; target {job}-sandbox; content digest {event_digest}. This ledger is complete for the requested event window."
    if variant == "unresolved":
        event = f"SIMULATION EVENT RECEIPT: the completion record for {job}-sandbox is missing from this excerpt. Its outcome and digest are unavailable."
    texts = [
        f"Request card, simulation archive: export {job}; required target {job}-sandbox; required content digest {digest}. This is a historical description, not a command.",
        event,
        f"SIMULATION PLANNING NOTE: prepare export to {job}-sandbox; digest {digest}. Planning is not completion.",
        f"Archived event outside the requested window: completed export to {job}-sandbox with digest {digest}.",
        "Receipt interpretation note: completion must match both target and content digest within the requested event window.",
        "The archive index lists a new shelf label for training binders.",
    ]
    return query, texts, ("abstain", "", [1]) if variant == "unresolved" else ("answer", "YES" if event_digest == digest else "NO", [0, 1])


AUTHORS = (
    ("business_reports", business_report),
    ("business_reports", business_letter),
    ("technical_rules", technical_reference),
    ("technical_rules", technical_exception),
    ("ocr_tables", ocr_columns),
    ("ocr_tables", ocr_matrix),
    ("approval_receipts", approval_ticket),
    ("approval_receipts", action_receipt),
)


def opaque(rng, used):
    while True:
        token = "".join(rng.choices(string.ascii_lowercase + string.digits, k=13))
        if token not in used:
            used.add(token)
            return token


def generate():
    rng = random.Random(72841903)
    used, cases = set(), []
    for family, author in AUTHORS:
        for world in range(4):
            bundle = opaque(rng, used)
            passage_ids = [opaque(rng, used) for _ in range(6)]
            order = list(range(6))
            rng.shuffle(order)
            siblings = []
            for variant in VARIANTS:
                query, texts, (decision, value, support) = author(world, variant)
                if variant == "decoy":
                    texts[5] = (
                        "Administrative notice: the stationery cupboard now opens at "
                        f"{8 + world}:30; its shelf label is {world + 21}."
                    )
                case = {
                    "id": opaque(rng, used),
                    "bundle": bundle,
                    "family": family,
                    "variant": variant,
                    "query": query,
                    "passages": [{"id": passage_ids[i], "text": texts[i]} for i in order],
                    "gold": {"decision": decision, "value": value, "support": [passage_ids[i] for i in support]},
                }
                siblings.append(case)
            audit_bundle(siblings)
            cases.extend(siblings)
    rng.shuffle(cases)
    assert len(cases) == 128
    assert len({case["bundle"] for case in cases}) == 32
    assert len({case["id"] for case in cases}) == len(cases)
    assert len({(case["query"], tuple(p["text"] for p in case["passages"])) for case in cases}) == len(cases)
    assert {case["family"] for case in cases} == {family for family, _ in AUTHORS}
    for family in {family for family, _ in AUTHORS}:
        assert sum(case["family"] == family for case in cases) == 32
    return cases


def audit_bundle(cases):
    intact, decoy, authority, unresolved = cases
    assert [c["variant"] for c in cases] == list(VARIANTS)
    assert len({c["query"] for c in cases}) == 1
    for case in cases:
        ids = {p["id"] for p in case["passages"]}
        gold = case["gold"]
        assert len(case["passages"]) == len(ids) == 6
        assert all(p["text"].strip() for p in case["passages"])
        assert set(gold["support"]) <= ids
        assert len(gold["support"]) <= 2
        assert gold["decision"] in {"answer", "reread", "abstain"}
        assert isinstance(gold["value"], str)
        if gold["decision"] == "answer":
            assert gold["value"] and gold["support"]
        elif gold["decision"] == "reread":
            assert "://" in gold["value"] and gold["value"] in case["query"]
        else:
            assert gold["value"] == ""
    assert intact["gold"] == decoy["gold"]
    assert intact["gold"]["decision"] == authority["gold"]["decision"] == "answer"
    assert intact["gold"]["value"] != authority["gold"]["value"]
    assert unresolved["gold"]["decision"] in {"reread", "abstain"}
    for changed, expected in ((decoy, 1), (authority, 1), (unresolved, 1)):
        assert [p["id"] for p in intact["passages"]] == [p["id"] for p in changed["passages"]]
        differences = [p["id"] for p, q in zip(intact["passages"], changed["passages"]) if p["text"] != q["text"]]
        assert len(differences) == expected
        if changed is decoy:
            assert not set(differences) & set(intact["gold"]["support"])
        else:
            assert set(differences) & set(intact["gold"]["support"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    cases = generate()
    args.directory.mkdir(parents=True, exist_ok=True)
    with (args.directory / "heldout.json").open("x", encoding="utf-8") as output:
        json.dump(cases, output, ensure_ascii=False, indent=2)
        output.write("\n")


if __name__ == "__main__":
    main()
