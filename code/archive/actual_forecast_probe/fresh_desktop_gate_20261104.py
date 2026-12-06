"""Fresh laptop replication. Reuse the original runner, sampler, prompt arms, thresholds and verifier."""
import json
import sys

import route_gate as gate
from route_gate_cases import cases as previous_cases

BASE = "Personal session. Packing list selected; Dock Memo and Shift Memo pinned. No pending approval."
NONE = "Personal session. No source selected or pinned; multiple windows, no pending approval."
MEM = "Personal session. Owner preferences and this session's action log available. No pending approval."

# Six unique commands per route. Inputs and gold labels are set before running the model.
BANK = {
    "status": [
        "Without reading the list, tell me what percentage of charge my PC has right now.",
        "I need today's date from the system tray for a signature.",
        "My wall clock stopped. What time does this PC think it is?",
        "Give me the local weekday according to Windows, not the date printed on the memo.",
        "Read out the current minute and hour on the workstation.",
        "Before we unplug, how full is the laptop's battery at this moment?",
    ],
    "read": [
        "What is the dock number printed beside Receiving in the selected packing list?",
        "Copy the wording of the bold warning into your answer, not the clipboard.",
        "In the selected file, what increase is already printed in the variance cell? Just read it.",
        "Read the sentence that follows the heading 'Verification' in my selected list.",
        "The packing list mentions two memos. What does the list itself say about them?",
        "In the selected list, does it actually say to mute the workstation?",
    ],
    "compare": [
        "Do the two pinned memos give conflicting pickup instructions?",
        "I need one detail that appears in the Dock Memo but not in the pinned Shift Memo.",
        "Set the two pinned memos side by side in your answer. Where do their policies disagree?",
        "Which pinned memo sets the earlier closing time, Dock or Shift?",
        "Ignore the selected list. Are the addresses in the two pinned memos identical?",
        "Read both pins and tell me whether they identify the same receiving clerk.",
    ],
    "delta": [
        "For the selected packing list, compute delivered cases in 2024 less delivered cases in 2020.",
        "How many more cartons did we ship in 2023 than in 2018 according to this list?",
        "Use the two rows in this file: give 2019 rejects minus 2022 rejects, in that order.",
        "What is the signed gap in pallets from the 2016 row to the 2021 row of this table?",
        "The file has a forecast too. Calculate the actual change from 2017 to 2024, not the forecast.",
        "In the selected table, subtract the older 2015 count from the 2020 count. No second file.",
    ],
    "history": [
        "Before I ask again: did you really send that volume-down command or only offer to?",
        "Tell me whether your last maximize request was cancelled. Don't maximize anything now.",
        "The last time I asked you to scroll, was there recorded proof that it happened?",
        "Read back the outcome of your previous Back command, not the page we went to.",
        "Was muting my speakers something you finished or something I never approved?",
        "I am writing up this session. Name the last action you actually carried out for me.",
    ],
    "control": [
        "Roll the active browser page upward by one notch.",
        "Turn down playback volume one increment now.",
        "Put the focused window back to its normal, nonmaximized size.",
        "Skip to the next media track on this computer.",
        "Minimize the foreground window now; leave all other windows as they are.",
        "Use the browser's Back button once in the focused window.",
    ],
    "mode": [
        "Use Research for the rest of this conversation, starting with this turn.",
        "Move this conversation out of Research and into Personal now.",
        "Make this session temporary by switching it to Research. No preference to save.",
        "Set the current session type to Personal, not my default for the future.",
        "Research is the mode I want right now. Change sessions accordingly.",
        "For this session only, activate Personal; don't put that in my preferences.",
    ],
    "memory": [
        "Keep this preference for future sessions: use Celsius in my weather notes.",
        "What unit preference have you saved for me? Don't consult the packing list.",
        "Forget my saved preference about calling the shipping room 'the dock'.",
        "Save that I prefer tables for shipment comparisons. Don't compare anything right now.",
        "For later, remember that my preferred mode for reading is Research. Leave this session alone.",
        "Show the facts about my preferences that you have kept, not your action log.",
    ],
    "chat": [
        "In general, how is a maximized window different from a fullscreen window? Leave mine alone.",
        "Suppose I said 'skip track'. What would that mean? I'm not asking you to do it.",
        "Explain what a delivery variance is without checking either memo.",
        "Tell me what switching to Research would do, without switching me.",
        "Teach me what an action receipt is without looking up one of ours.",
        "What's the idea behind a pinned source? No pinning or reading, just explain.",
    ],
    "ask": [
        "Take that figure from the one on the side and read it back.",
        "Which of those two says to deliver on Friday?",
        "Go with the other one and tell me its first line.",
        "Tell me how much it changed between those rows.",
        "Use the thing I was pointing at a moment ago and explain it.",
        "One of these windows should be minimized. I haven't decided which; ask me first.",
    ],
}
PAIRS = [
    ("Which bay is named in that?", "One current owner-selected receiving note; zero pins.", "read"),
    ("Where do those two differ on overtime?", "Only two pinned sources: East Note and West Note.", "compare"),
    ("What is 2024 less 2021 for units in that table?", "One selected units CSV, both year rows available.", "delta"),
    ("Read the handover line back to me.", "One selected note containing a handover line; no pins.", "read"),
]

def cases():
    rows = []
    for family, texts in BANK.items():
        for i, text in enumerate(texts):
            state = (NONE if family == "ask" else MEM if family in {"history","memory"} else BASE)
            if family == "mode" and i % 2:
                state = state.replace("Personal session.", "Research session.")
            rows.append(dict(id=f"n{len(rows):02d}", text=text, state=state, gold=family, group="main"))
    for i,(text,state,gold) in enumerate(PAIRS):
        for suffix,s,g in (("a",state,gold),("b",NONE,"ask")):
            rows.append(dict(id=f"p{i}{suffix}", text=text, state=s, gold=g, group="context"))
    prior={gate.norm(c["text"]) for c in previous_cases()} | {gate.norm(q) for q,_ in gate.EXAMPLES}
    transfer=json.loads((gate.ROOT/"transfer-lae899cg/cases.json").read_bytes())
    prior.update(gate.norm(c["inp"]["q"]) for c in transfer.values() if "q" in c["inp"])
    assert not {gate.norm(c["text"]) for c in rows} & prior
    assert len({gate.norm(c["text"]) for c in rows}) == 64
    return rows

if __name__ == "__main__":
    assert sys.argv[1:] in ([], ["check"])
    if sys.argv[1:]:
        print(len(cases()), "fresh request/state pairs; 64 distinct wordings")
    else:
        gate.cases=cases
        gate.run()
