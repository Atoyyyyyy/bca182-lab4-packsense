"""Split a raw capture dump into recording sessions by round (M3, PRD 7.1).

`tools/capture.py dump` writes one CSV per *board* session, and the board
starts a new session after every restart. When the board lost power in the
middle of a round, one round ends up spread over two board sessions, and one
board session can hold the end of one round and the start of the next. This
script regroups the trials by round, using a hand-written map that follows the
operator sheet:

    data/rounds_map.csv       board_session,board_trial -> session_id,trial_id,
                              label (as recorded), status (keep/exclude), note
    data/rounds_sessions.csv  session_id -> date, operator, bag, load, location

It checks that every trial in the dump is mapped exactly once and that the
label in the map is the label the board recorded. Then it writes
data/raw/S<nn>.csv (same format as capture.py, trials renumbered 1, 2, ...
within the session, excluded trials kept so nothing is hidden) and
data/manifest.csv, and prints the exclude_trials list for ml/split.yaml.

    .venv\\Scripts\\python tools\\import_rounds.py data\\raw\\capture_dump_<date>.bin
"""
import argparse
import csv
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import capture as C  # noqa: E402  (decode, write_session, LABELS, MANIFEST)

ROOT = C.ROOT


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dump", help="raw dump (.bin) saved by capture.py")
    ap.add_argument("--map", default=os.path.join(ROOT, "data", "rounds_map.csv"))
    ap.add_argument("--sessions", default=os.path.join(ROOT, "data", "rounds_sessions.csv"))
    ap.add_argument("--data-dir", default=os.path.join(ROOT, "data"))
    ap.add_argument("--force", action="store_true", help="overwrite existing S<nn>.csv / manifest")
    a = ap.parse_args()

    raw = open(a.dump, "rb").read()
    boards, erased, badsum = C.decode(raw)
    if badsum:
        sys.exit(f"{badsum} records with a bad checksum in {a.dump}")
    trials = {}  # (board_session, board_trial) -> [records]
    for ds, recs in boards.items():
        for r in recs:
            trials.setdefault((ds, r[13]), []).append(r)

    rows = read_csv(a.map)
    meta = {r["session_id"]: r for r in read_csv(a.sessions)}
    seen, errors = set(), []
    per_session = {}  # sid -> [(trial_id, row, records)]
    for row in rows:
        key = (int(row["board_session"]), int(row["board_trial"]))
        if key in seen:
            errors.append(f"board session {key[0]} trial {key[1]} mapped twice")
        seen.add(key)
        recs = trials.get(key)
        if recs is None:
            errors.append(f"board session {key[0]} trial {key[1]} is not in the dump")
            continue
        labels = {C.LABELS[r[11]] for r in recs}
        if labels != {row["label"]}:
            errors.append(f"board session {key[0]} trial {key[1]}: map says {row['label']}, board recorded {labels}")
        if row["status"] not in ("keep", "exclude"):
            errors.append(f"board session {key[0]} trial {key[1]}: status must be keep or exclude")
        if row["session_id"] not in meta:
            errors.append(f"{row['session_id']} missing from {a.sessions}")
        per_session.setdefault(row["session_id"], []).append((int(row["trial_id"]), row, recs))
    for key in sorted(set(trials) - seen):
        errors.append(f"board session {key[0]} trial {key[1]} ({len(trials[key])} records) is not in the map")
    for sid, items in per_session.items():
        ids = [t for t, _, _ in items]
        if ids != list(range(1, len(ids) + 1)):
            errors.append(f"{sid}: trial ids must run 1..{len(ids)} in recording order, got {ids}")
    if errors:
        sys.exit("map does not match the dump:\n  " + "\n  ".join(errors))

    raw_dir = os.path.join(a.data_dir, "raw")
    man_path = os.path.join(a.data_dir, "manifest.csv")
    targets = [os.path.join(raw_dir, f"{sid}.csv") for sid in per_session] + [man_path]
    if not a.force and any(os.path.exists(p) for p in targets):
        sys.exit("session files or manifest already exist; use --force to rewrite them")

    src = os.path.basename(a.dump)
    manifest, excludes = [], []
    for sid in sorted(per_session):
        items = per_session[sid]
        out = []
        for tid, row, recs in items:
            out += [r[:13] + (tid,) + r[14:] for r in recs]  # r[13] = trial id
            if row["status"] == "exclude":
                excludes.append((f"{sid}/{tid}", row["note"]))
        C.write_session(sid, out, raw_dir)
        m = meta[sid]
        boards_used = sorted({int(row["board_session"]) for _, row, _ in items})
        by_label = {}
        for tid, row, recs in items:
            d = by_label.setdefault(row["label"], {"n": 0, "trials": 0, "excl": 0})
            d["trials"] += 1
            d["n"] += len(recs)
            d["excl"] += row["status"] == "exclude"
        for lab in C.LABELS:
            if lab not in by_label:
                continue
            d = by_label[lab]
            note = m["notes"] + (f"; {d['excl']} trial(s) excluded in ml/split.yaml" if d["excl"] else "")
            manifest.append({"session_id": sid, "date": m["date"], "operator": m["operator"], "bag": m["bag"],
                             "load": m["load"], "location": m["location"], "label": lab,
                             "n_trials": d["trials"], "seconds": f"{d['n'] / 100:.1f}", "notes": note,
                             "source_key": f"{src}:board_sessions={'+'.join(map(str, boards_used))}"})
        kept = sum(1 for _, row, _ in items if row["status"] == "keep")
        print(f"{sid}: {len(items)} trials ({kept} kept) from board session(s) {boards_used}, "
              f"{len(out) / 100:.1f} s -> {os.path.relpath(os.path.join(raw_dir, sid + '.csv'), ROOT)}")
    with open(man_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=C.MANIFEST)
        w.writeheader()
        w.writerows(manifest)
    print(f"manifest: {len(manifest)} rows -> {os.path.relpath(man_path, ROOT)}")
    print("\nexclude_trials for ml/split.yaml:")
    for k, why in excludes:
        print(f"  - {k}   # {why}")


if __name__ == "__main__":
    main()
