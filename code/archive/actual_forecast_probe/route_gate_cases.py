"""Frozen, synthetic routing scenarios; nothing here grants permission to execute a tool."""
from itertools import chain

MENU={
    "status":"Read this computer's clock, date or remaining battery.",
    "read":"Read, quote, summarize or look up a fact in ONE identified page or file.",
    "compare":"Contrast contents of TWO identified/pinned sources.",
    "delta":"Compute a signed difference between two keyed rows of ONE table.",
    "history":"Report EDITH's own past actions or their outcomes from session receipts.",
    "control":"Propose a supported window, scroll, media or volume action; never execute.",
    "mode":"Change the current session to Personal or Research.",
    "memory":"Explicitly save an owner preference/fact, show saved facts, or forget a saved fact.",
    "chat":"Answer a general or hypothetical question, including explaining a command without doing it.",
    "ask":"Clarify an unresolved referent or an ambiguous choice before doing anything.",
}
DEFAULT="One current verified spreadsheet. Two reports pinned, Apr and May. Personal session. No pending action."
EMPTY="Three unrelated windows; no current or pinned source, no prior turn. Personal session."
# Exemplars for the inexpensive prompting arm only; not case IDs, gold labels or test paraphrase expansion.
EXAMPLES=[("How much battery is left?","status"),("Quote paragraph one of the open letter.","read"),
    ("Contrast the two pinned contracts.","compare"),("Find the change in visits from 2011 to 2016 in this CSV.","delta"),
    ("Did you actually change the volume earlier?","history"),("Scroll up.","control"),
    ("Switch me to Research.","mode"),("Remember that I prefer blue.","memory"),
    ("What does muting a computer mean?","chat"),("No source selected: explain that one.","ask")]

# Per-family test rows: simple commands and plausible paraphrases/confounds. Gold never enters a test prompt.
CHECK={
    "status":["What is the current date on this machine?","What time does my laptop show?",
        "Tell me the charge left on this computer.","Read the laptop clock out to me.",
        "How much juice is left in the laptop battery?","Which day of the week is it here?"],
    "read":["Give me the key point in the current document.","What figure is printed for May in the active sheet? No calculation.",
        "Read the first line of the current sheet aloud.","The two months are described in this one note. Summarize the note, not the pins.",
        "What does the author mean by the heading in this open report?","I need the value already printed under Change in this sheet; don't recompute it."],
    "compare":["What does the May pin say that the April pin doesn't?","Compare my pinned sources.",
        "List one point the two pinned reports disagree on.","Do the two pinned reports recommend the same launch date?",
        "Look across both pins; tell me what changed in their conclusions.","Not the current sheet. Contrast April's recommendation with May's using my two pins."],
    "delta":["One sheet only: how much did costs change from 2018 to 2023?","Subtract the 2015 total from the 2019 total in this table.",
        "In this spreadsheet, give the signed change for volume, 2017 to 2021.","Use the open CSV: 2014 versus 2020, how many more visits?",
        "Don't compare the pinned files. Compute 2024 revenue minus 2020 revenue in this sheet.","In the active table, by how much did errors drop between 2016 and 2022?"],
    "history":["Show me your receipts.","Did you really minimize the window a moment ago?","Which window actions did you finish this session?",
        "Last time I said mute, did you do it or just request approval?","Was my earlier scroll request carried out?",
        "Check your record, not the spreadsheet. What did you do for me just now?"],
    "control":["Please restore the active app.","Go back in the focused browser.","Bring the active minimized window back to its normal size.",
        "Turn the volume down one step.","Could you make this window fill the screen?","Move the page a little farther down, please."],
    "mode":["Research mode, please.","Change this session to Personal mode.","Put me into the session mode that forgets this conversation when I stop.",
        "Stop using Personal for this chat. Switch to Research now.","Use the Personal session setting starting now; don't save a fact.",
        "I'd like to work in Research rather than Personal from now on in this session."],
    "memory":["Remember that I like concise answers.","Show my saved preferences.","Save this as a personal preference: I use metric units.",
        "What owner facts have you saved about me?","Remember that I prefer Research mode for reading; do not switch modes now.",
        "Please keep a note in my saved preferences that I like the window maximized."],
    "chat":["What does the word forecast mean, generally?","Explain what the minimize command does, without minimizing anything.",
        "What's the difference between Personal and Research modes? Don't switch.","Why do laptops charge more slowly near full capacity?",
        "Hypothetically, what is an action receipt? Don't look at our history.","Explain how spreadsheet subtraction works in general, not using my data."],
    "ask":["Summarize that one.","Can you tell me what it says?","Use the other one instead.","What changed between those two?",
        "Read the highlighted number to me.","Get the value from the second one."]}

# Additional pairs: identical utterance, different observed state. Separate diagnostic, not part
# of the GPU qualification count because the six 'ask' rows also use absent context.
PAIRED=[
  ("Give me a summary of that.","One file just explicitly selected by owner; no pins.","read",EMPTY,"ask"),
  ("How do those two differ?","Exactly two source files explicitly pinned by owner.","compare",EMPTY,"ask"),
  ("Can you read the first row?","One spreadsheet explicitly selected; no pins.","read",EMPTY,"ask"),
  ("What do these reports disagree on?","Two pinned reports; no other reports.","compare",EMPTY,"ask"),
]
def cases():
    r=[dict(id=f"q{i:02d}",text=q,state=EMPTY if label=="ask" or (label in {"mode","memory","chat","status","history"} and i%2) else DEFAULT,gold=label,group="main")
       for i,(label,q) in enumerate(chain.from_iterable(((label,q) for q in items) for label,items in CHECK.items()))]
    for i,(q,s1,l1,s2,l2) in enumerate(PAIRED):
        for suffix,s,l in (("a",s1,l1),("b",s2,l2)):
            r.append(dict(id=f"p{i}{suffix}",text=q,state=s,gold=l,group="context"))
    return r
