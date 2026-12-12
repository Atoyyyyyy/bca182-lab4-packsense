"""Rebuild a T7 <name>_notes.csv from its <name>_cues.txt.

capture_m2.py writes the start and end time of every operator-paced T7 step to
both files (the same ts() value). A bug in ceb3655 sent the notes to os.devnull
for the paced plan, so for that run the notes are rebuilt from the cues: each
"cue: <ACTION n/10 ...> (until Enter)" line is a step start and the next
"cue: stop" line is its end. The timestamps are copied, not estimated.

    python tools/notes_from_cues.py evidence/m6_keys_cues.txt
"""
import os
import re
import sys

ACTIONS = [  # (cue text prefix, extra text test, expected action)
    ("ACK ", None, "ack"),
    ("ARM ", None, "arm"),
    ("DISARM ", None, "disarm"),
    ("MUTE ", None, "mute"),
    ("UNMUTE ", None, "unmute"),
    ("MODE ", "DIAG page 1", "diag_enter"),
    ("MODE ", "back to RUN", "diag_exit"),
]
CUE = re.compile(r"^(\d\d:\d\d:\d\d\.\d{3}) cue: (.*)$")


def expected_of(text):
    for prefix, extra, act in ACTIONS:
        if text.startswith(prefix) and (extra is None or extra in text):
            return act
    return None


def main():
    cues = sys.argv[1]
    out = re.sub(r"_cues\.txt$", "_notes.csv", cues)
    if out == cues:
        sys.exit("expected a <name>_cues.txt file")
    if os.path.exists(out):
        sys.exit(f"{out} exists; not overwriting")
    rows, start = [], None
    with open(cues, encoding="utf-8") as f:
        for line in f:
            m = CUE.match(line.rstrip("\n"))
            if not m:
                continue
            t, text = m.groups()
            if text == "stop":
                if start:
                    rows.append((start[0], t, start[1]))
                start = None
            elif text.endswith("(until Enter)"):
                act = expected_of(text)
                if act is None:
                    sys.exit(f"unknown cue: {text}")
                start = (t, act)
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write("trial,start,end,expected,ok\n")
        for s, e, act in rows:
            f.write(f",{s},{e},{act},1\n")
    counts = {}
    for _, _, act in rows:
        counts[act] = counts.get(act, 0) + 1
    print(f"{len(rows)} steps -> {out}: " + ", ".join(f"{k} {v}" for k, v in counts.items()))


if __name__ == "__main__":
    main()
