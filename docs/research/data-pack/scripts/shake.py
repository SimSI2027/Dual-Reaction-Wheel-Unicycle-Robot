"""The drive wheel's shake at 11 to 16 Hz (flight 4's "jagged movements"), on flights 1 to 5, measured alike.

Two measures. From the fast data, brought to 25 rows a second: the seconds in which the drive command changes its way, by 700 PWM or more, at least
6 times. (A row's command is the mean since the row before. Until flight 5 every second row of 50 a second was left out, so its command was the mean of
4 ticks and not of 8, and such rows shook far too often: flight 5's 4 % read as 16 %, flight 4's 14 % as 16 %. Now two rows are joined to one.) From the black boxes, 200 rows a second: the pitch's size between 9 and 17 Hz in windows of 0.3 s, with the firm law and with the gentle one.

    python docs/research/data-pack/scripts/shake.py [more recording folders]        about 3 s
"""

import gzip
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[4]
sys.path[:0] = [str(ROOT / p) for p in ("firmware/scripts", "docs/research/data-pack/prep", "firmware/tests/model", "firmware/tests")]
import flight_report  # noqa: E402

INCOMING = ROOT / "docs/research/data-pack/incoming"
FLIGHTS = {"flight 1 (2.3.0)": [f"2026-12-24-{c}" for c in "abcdefg"], "flight 2 (2.4.0)": [f"2026-12-24-{c}" for c in "hijk"],
           "flight 3 (2.6.1)": ["2026-12-25-a", "2026-12-25-b"], "flight 4 (2.9.0)": ["2026-12-26-a"],
           "flight 5 (2.9.2)": [f"2026-12-27-{c}" for c in "abcde"]}


def at_25(fast):
    """The rows at 25 a second: as they came, or two of 50 a second joined to one (the commands and speeds are means, the angles the later row's)."""
    out, before = [], None
    for x in fast:
        if x["tick"] % 8 == 0:
            if x.get("every", 8) == 8:
                out.append(x)
            elif before is not None and x["tick"] - before["tick"] == 4:
                out.append({**x, **{k: (x[k] + before[k]) / 2 for k in ("fly_a", "fly_b", "drive", "pwm_a", "pwm_b", "pwm_c")}})
        before = x
    return out


def seconds_that_shake(fast, began, tot):
    on = [x["t"] for x in fast if x["pwm_a"] or x["pwm_b"] or x["pwm_c"]]
    rows = [x for x in fast if on and x["t"] <= on[-1]]
    if len(rows) < 50:
        return
    t = np.array([x["t"] - began for x in rows])
    c, d = (np.array([x[k] for x in rows], float) for k in ("pwm_c", "drive"))
    turned = np.r_[0, (np.sign(c[1:]) * np.sign(c[:-1]) < 0) & (np.abs(np.diff(c)) >= 700)]
    for s in range(1, int(t[-1])):
        m = (t >= s) & (t < s + 1)
        if m.sum() > 12:
            v = abs(d[m].mean())
            q = tot.setdefault("first 6 s" if s < 6 else "stands" if v < 1.5 else "creeps (1.5 to 6 counts a tick)" if v < 6 else "drives", [0, 0])
            q[0] += turned[m].sum() >= 6
            q[1] += 1


def windows(rows, out):
    n, x = 60, np.arange(60)
    f = np.fft.rfftfreq(n, 0.005)
    for i in range(0, len(rows) - n + 1, n):
        w = rows[i:i + n]
        p = np.array([r["pitch"] for r in w])
        size = np.abs(np.fft.rfft((p - np.polyval(np.polyfit(x, p, 3), x)) * np.hanning(n))) * 4 / n
        out.append((np.sqrt((size[(f > 9) & (f < 17)] ** 2).sum()), np.mean([bool(r["firm"]) for r in w]) > 0.5, abs(np.mean([r["drive"] for r in w]))))


def main():
    flights = dict(FLIGHTS)
    if len(sys.argv) > 1:
        flights["the folders given"] = sys.argv[1:]
    for name, folders in flights.items():
        tot, wins = {}, []
        for folder in folders:
            path = Path(folder) if Path(folder).exists() else INCOMING / folder
            lines = [json.loads(x) for x in gzip.open(path / "recording.jsonl.gz", "rt", encoding="utf-8")]
            starts = [x["t"] for x in lines if x["k"] == "tx" and x["name"] == "start"]
            fast = at_25([x for x in lines if x["k"] == "fd"])
            state = next((x for x in lines if x["k"] == "state"), {})
            if state.get("running"):                     # a run that a lost link cut: this recording begins in the middle of it
                starts = [min([fast[0]["t"] - 6.0] if fast else [0.0]), *starts]
            for a, z in zip(starts, [*starts[1:], 1e9]):
                seconds_that_shake([x for x in fast if a <= x["t"] < z], a, tot)
                for slot in flight_report.box_of(lines, a, z):
                    windows([r for r in slot["rows"] if r.get("running", True)], wins)
        print(f"\n{name}\n  seconds that shake: " + "; ".join(f"{k} {q[0]} of {q[1]} ({100 * q[0] / q[1]:.0f} %)" for k, q in sorted(tot.items()))
              + f"; all {100 * sum(q[0] for q in tot.values()) / max(1, sum(q[1] for q in tot.values())):.0f} %")
        for what, keep in (("gentle law", lambda w: not w[1]), ("firm law", lambda w: w[1]), ("gentle, creeping", lambda w: not w[1] and 1.5 < w[2] < 6),
                           ("firm, creeping", lambda w: w[1] and 1.5 < w[2] < 6)):
            a = [w[0] for w in wins if keep(w)]
            if len(a) > 3:
                print(f"  black box, {what}: {len(a)} windows, pitch at 9 to 17 Hz {np.median(a):.2f} deg in the middle, 9 in 10 under {np.percentile(a, 90):.2f}")


if __name__ == "__main__":
    main()
