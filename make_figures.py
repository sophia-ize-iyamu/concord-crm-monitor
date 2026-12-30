"""Concord: the README's figures and table, typeset like a LaTeX paper and drawn from concord.db.

Run `dotnet run` first to build concord.db, then: python make_figures.py [path to concord.db]
Writes figure1_records.svg, figure2_process.svg, figure3_register.svg and table1_rules.svg to docs/.
Set FIGURE_PREVIEW_DIR to a folder to also write PNG copies for checking by eye.
"""
import os
import re
import sqlite3
import sys
from datetime import date
from pathlib import Path

from matplotlib.patches import Polygon, Rectangle

import paperfig as pf
from paperfig import BODY, CAPTION, GREY, HEAVY, INK, LIGHT, LINE, SMALL

HERE = os.path.dirname(os.path.abspath(__file__))
DOCS = os.path.join(HERE, "docs")
DB = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "concord.db")
W = 620                                  # every figure and table is 620 pt wide
# Each color means 1 thing in every figure.
SEVERITY = {"HIGH": ("high", "#f2a893"), "MED": ("medium", "#fbd97d"), "LOW": ("low", "#a9cdf0")}
DATA_T, DECIDE_T, GOOD_T = "#e3edf8", "#fdf6d5", "#cfe8c9"      # stored data, decision, clear to promote
RULE_GREY = "#c4c4c4"
# In cmr10 and cmb10 these ASCII slots hold other glyphs, so they're kept out of roman and bold runs.
NOT_IN_CM = set('"<>\\_{|}^~$')
# The field each rule is about, its short name and the check in plain words.
RULES = {
    "INVALID_STAGE": ("stage", "stage", "the stage is on the approved list"),
    "BAD_AMOUNT": ("amount", "amount", "a won deal has an amount above 0"),
    "ORPHAN_ACCOUNT": ("account", "account", "the account is in the accounts table"),
    "MISSING_OWNER": ("owner", "owner", "an owner is named"),
    "STALE_OPEN": ("close_date", "close date", "an open deal closes today or later"),
    "BAD_CURRENCY": ("currency", "currency", "the currency is on the approved list"),
    "DUP_OPP": ("name", "duplicate", "no earlier record has the same account and name"),
}
pf.set_salt("concord-crm-monitor")


# ---------------------------------------------------------------- data

def load():
    con = sqlite3.connect(Path(DB).resolve().as_uri() + "?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    records = ("SELECT o.*, a.name AS account FROM opportunities o LEFT JOIN accounts a ON a.id = o.account_id "
               "WHERE o.release_tag = ? ORDER BY o.id")
    pre = {r["opp_number"]: dict(r) for r in con.execute(records, ("PRE",))}
    post = {r["opp_number"]: dict(r) for r in con.execute(records, ("POST",))}
    defects = [dict(r) for r in con.execute("SELECT * FROM defects ORDER BY id")]
    con.close()
    new = {d["entity_ref"]: d for d in defects if d["entity_ref"] in post}
    old = [d for d in defects if d["entity_ref"] not in post and d["status"] in ("OPEN", "TRIAGED")]
    with open(os.path.join(HERE, "Rules.cs"), encoding="utf-8") as f:
        in_code = dict(re.findall(r'\("([A-Z_]+)", "(HIGH|MED|LOW)"', f.read()))
    if set(in_code) != set(RULES):
        raise SystemExit(f"Rules.cs has {sorted(in_code)}, this script has {sorted(RULES)}")
    for opp, rec in post.items():        # only the field a rule flagged may differ from the baseline
        if opp in pre:
            changed = {k for k in ("name", "account", "stage", "amount", "currency", "close_date", "owner", "status")
                       if rec[k] != pre[opp][k]}
            flagged = {RULES[new[opp]["rule_code"]][0]} if opp in new else set()
            if changed != flagged:
                raise SystemExit(f"{opp}: changed {changed}, flagged {flagged}")
    order = list(SEVERITY)
    return dict(pre=pre, post=post, old=sorted(old, key=lambda d: order.index(d["severity"])),
                new=sorted(new.values(), key=lambda d: (order.index(d["severity"]), d["entity_ref"])),
                by_record=new, severity=in_code, run=date.fromtimestamp(os.path.getmtime(DB)))


def shown(d, rec, field):
    v = rec[field]
    if v is None or v == "":
        return "blank"
    if field == "amount":
        return f"{v:,.0f}"
    if field == "close_date":
        n = (date.fromisoformat(v) - d["run"]).days
        return f"in {n} days" if n > 0 else "today" if n == 0 else f"{-n} days ago"
    return str(v)


def before(d, opp, field):
    """The value before the release, worded to follow "was"."""
    return re.sub(r"^in (\d+) days$", r"\1 days away", shown(d, d["pre"][opp], field))


def twin(d, opp):
    """The earlier record with the same account and name."""
    rec = d["post"][opp]
    return next(o for o, r in d["post"].items() if r["id"] < rec["id"]
                and (r["account_id"], r["name"]) == (rec["account_id"], rec["name"]))


def tally(defects):
    counts = [(sum(x["severity"] == s for x in defects), SEVERITY[s][0]) for s in SEVERITY]
    return ", ".join(f"{n} {name}" for n, name in counts if n)


# ---------------------------------------------------------------- drawing

class Fig(pf.Page):
    """paperfig's Page with checks: Computer Modern's misprinted slots, question marks, and text that overlaps
    other text or runs past the page edge."""

    def __init__(self, h, w=W):
        super().__init__(w, h)
        self.spans = []

    def text(self, x, y, runs, size=BODY, align="left", color=INK, backing=False):
        runs = [(runs, "r")] if isinstance(runs, str) else runs
        for t, s in runs:
            if "?" in t:
                raise ValueError(f"a question mark in a label: {t!r}")
            if s in "rb" and any(c in NOT_IN_CM or ord(c) > 126 for c in t):
                raise ValueError(f"{t!r} has a character cmr10 and cmb10 print as another glyph; use a cmtt10 run")
        total = pf.runs_width(runs, size)
        x0 = x - total / 2 if align == "center" else x - total if align == "right" else x
        if total:
            self.spans.append((x0, y - 0.72 * size, x0 + total, y + 0.22 * size, "".join(t for t, _ in runs)))
        return super().text(x, y, runs, size, align, color, backing)

    def rect(self, x, y, w, h, fill="white", edge=INK, lw=LINE, z=1.5):
        self.ax.add_patch(Rectangle((x, y), w, h, facecolor=fill, edgecolor=edge, lw=lw, joinstyle="miter", zorder=z))

    def step(self, cx, y, w, h, runs, fill="white", size=BODY):
        self.rect(cx - w / 2, y, w, h, fill=fill)
        self.text(cx, y + h / 2 + 0.33 * size, runs, size, "center")

    def decision(self, cx, cy, w, h, label):
        self.ax.add_patch(Polygon([(cx, cy - h / 2), (cx + w / 2, cy), (cx, cy + h / 2), (cx - w / 2, cy)],
                                  closed=True, facecolor=DECIDE_T, edgecolor=INK, lw=LINE, joinstyle="miter"))
        self.text(cx, cy + 3.4, label, BODY, "center")

    def legend(self, y, x=24):
        for name, color in SEVERITY.values():
            self.rect(x, y - 7.5, 10, 9, fill=color)
            x += 15 + self.text(x + 15, y, f"{name} severity", SMALL) + 18

    def save(self, name):
        problems = []
        for i, a in enumerate(self.spans):
            if a[0] < 1 or a[2] > self.w - 1 or a[1] < 1 or a[3] > self.h - 1:
                problems.append(f"text past the edge: {a[4]!r}")
            for b in self.spans[i + 1:]:
                if min(a[2], b[2]) - max(a[0], b[0]) > 0.5 and min(a[3], b[3]) - max(a[1], b[1]) > 0.5:
                    problems.append(f"text overlaps: {a[4]!r} and {b[4]!r}")
        if problems:
            raise SystemExit(f"{name}:\n  " + "\n  ".join(problems))
        out = super().save(os.path.join(DOCS, name))
        print(f"  wrote docs/{name} ({self.w:g} by {self.h:.0f} pt)")
        return out


def caption(label, text):
    return pf.wrap([(text, "r")], CAPTION, W - 48 - pf.width(label + " ", "r", CAPTION))


def records(d):
    """The release candidate as a CRM list, with each broken field marked."""
    cols = [("Record", "opp_number"), ("Opportunity", "name"), ("Account", "account"), ("Stage", "stage"),
            ("Amount", "amount"), ("Currency", "currency"), ("Close date", "close_date"), ("Owner", "owner")]
    rows = []
    for opp, rec in d["post"].items():
        defect = d["by_record"].get(opp)
        cells = []
        for _, field in cols:
            lines, fill = [shown(d, rec, field)], None
            if field == "opp_number" and opp not in d["pre"]:
                lines.append("new")
            if defect and field == RULES[defect["rule_code"]][0]:
                fill = SEVERITY[defect["severity"]][1]
                lines.append(f"was {before(d, opp, field)}" if opp in d["pre"] else
                             f"same as {twin(d, opp)}" if field == "name" else "not approved")
            cells.append((lines, fill))
        rows.append(cells)
    need = [max([pf.width(head, "b", SMALL)] + [pf.width(ln, "r", SMALL) for r in rows for ln in r[i][0]])
            for i, (head, _) in enumerate(cols)]
    pad = (W - 48 - sum(need)) / len(cols)
    if pad < 7:
        raise SystemExit(f"the record columns need more room: {pad:.1f} pt of padding")
    widths = [n + pad for n in need]
    label = "Figure 1:"
    cap = caption(label, f"The {len(rows)} records after the sample release. Each colored cell breaks 1 rule. Its 2nd line "
                         "is the value before the release or, for a new record, the reason.")
    top, head_h, row_h = 14, 19, 27
    bottom = top + head_h + row_h * len(rows)
    p = Fig(bottom + 46 + 12.5 * len(cap))
    p.rect(24, top, W - 48, head_h, fill=DATA_T, edge="none", lw=0, z=0.5)
    x = 24
    for i, (head, _) in enumerate(cols):
        p.text(x + pad / 2, top + 13, [(head, "b")], SMALL)
        for j, r in enumerate(rows):
            y = top + head_h + j * row_h
            lines, fill = r[i]
            if fill:
                p.rect(x, y, widths[i], row_h, fill=fill, z=2.5)
            for k, ln in enumerate(lines):
                p.text(x + pad / 2, y + (17 if len(lines) == 1 else 11.5 + 10.5 * k), ln, SMALL,
                       color=GREY if k and not fill else INK)
        x += widths[i]
        if i < len(cols) - 1:
            p.line([x, x], [top, bottom], lw=LIGHT, color=RULE_GREY)
    for j in range(1, len(rows)):
        y = top + head_h + j * row_h
        p.line([24, W - 24], [y, y], lw=LIGHT, color=RULE_GREY)
    p.line([24, W - 24], [top + head_h, top + head_h])
    p.box(24, top, W - 48, bottom - top)
    p.legend(bottom + 17)
    p.caption(bottom + 39, label, cap)
    p.save("figure1_records.svg")


def process(d):
    label = "Figure 2:"
    cap = caption(label, "Process from the 2 snapshots to a verdict and a report.")
    p = Fig(424 + 12.5 * len(cap))
    cx, bw, bh = 165, 200, 26
    steps = [("Build 2 snapshots", DATA_T, [f"baseline (PRE): {len(d['pre'])} records before the release",
                                            f"candidate (POST): {len(d['post'])} records after it"]),
             (f"Check {len(RULES)} rules in SQL", "white", ["every record in both snapshots, with approved lists",
                                                            "for stage and currency"]),
             ("Compare with the baseline", "white", ["a break in the candidate only is a regression,",
                                                     "so the release caused it"]),
             ("Log each regression", "white", ["1 OPEN defect for each, with its severity"])]
    for i, (name, fill, notes) in enumerate(steps):
        y = 14 + 54 * i
        p.step(cx, y, bw, bh, name, fill)
        for k, ln in enumerate(notes):
            p.text(cx + bw / 2 + 14, y + (16 if len(notes) == 1 else 10.5 + 11.5 * k), ln, SMALL, color=GREY)
        p.arrow([(cx, y + bh), (cx, y + 54)])
    d1, d2, dw, dh = 255, 325, 190, 50
    p.decision(cx, d1, dw, dh, "Any high severity")
    p.arrow([(cx, d1 + dh / 2), (cx, d2 - dh / 2)])
    p.text(cx + 6, d1 + dh / 2 + 13, "no", SMALL)
    p.decision(cx, d2, dw, dh, "Any medium severity")
    p.arrow([(cx, d2 + dh / 2), (cx, 374)])
    p.text(cx + 6, d2 + dh / 2 + 14, "no", SMALL)
    p.step(cx, 374, 80, bh, [("OK", "b")], GOOD_T)
    for y, verdict, sev in ((d1, "HOLD", "HIGH"), (d2, "WATCH", "MED")):
        p.arrow([(cx + dw / 2, y), (340, y)])
        p.text(cx + dw / 2 + 10, y - 5, "yes", SMALL)
        p.step(380, y - bh / 2, 80, bh, [(verdict, "b")], SEVERITY[sev][1])
        p.line([420, 520], [y, y])
    p.arrow([(520, d1), (520, 374)])
    p.step(520, 374, 110, bh, [("out/findings.md", "t")], DATA_T, SMALL)
    p.arrow([(cx + 40, 387), (465, 387)])
    p.caption(423, label, cap)
    p.save("figure2_process.svg")


def register(d):
    label = "Figure 3:"
    after = d["old"] + d["new"]
    cap = caption(label, f"Open defects before and after the sample release. Each box is 1 defect, with its record "
                         "and the field at fault.")
    p = Fig(186 + 12.5 * len(cap))
    n, gap = len(after), 4
    bw = (W - 48 - gap * (n - 1)) / n
    for title, group, y in (("Before the release", d["old"], 28), ("After the release", after, 92)):
        p.text(24, y - 8, [(title, "b"), (f": {len(group)} open ({tally(group)})", "r")], BODY)
        for i, x in enumerate(group):
            left = 24 + i * (bw + gap)
            p.rect(left, y, bw, 30, fill=SEVERITY[x["severity"]][1])
            p.text(left + bw / 2, y + 12.5, x["entity_ref"], SMALL, "center")
            p.text(left + bw / 2, y + 23.5, RULES[x["rule_code"]][1], SMALL, "center")
    x0, x1 = 24 + len(d["old"]) * (bw + gap), W - 24
    p.line([x0, x0, x1, x1], [126, 131, 131, 126])
    p.text((x0 + x1) / 2, 142, f"{len(d['new'])} added by this release", SMALL, "center")
    p.legend(163)
    p.caption(185, label, cap)
    p.save("figure3_register.svg")


def rules_table(d):
    label = "Table 1:"
    cap = caption(label, f"The {len(RULES)} rules, with the record that breaks each one in the sample release.")
    head, col_x = ("Rule", "Severity", "Check", "Record"), (24, 128, 200, 434)
    rows = sorted(d["new"], key=lambda x: list(RULES).index(x["rule_code"]))
    if [x["rule_code"] for x in rows] != list(RULES):
        raise SystemExit("the sample release should break each rule once")
    y0, line_h = 20 + 12.5 * len(cap) + 4, 17
    p = Fig(y0 + 24 + line_h * len(rows) + 22)
    p.caption(20, label, cap)
    p.line([24, W - 24], [y0, y0], lw=HEAVY)
    for x, h in zip(col_x, head):
        p.text(x, y0 + 14, [(h, "b")], BODY)
    p.line([24, W - 24], [y0 + 20, y0 + 20], lw=LIGHT)
    for i, x in enumerate(rows):
        y, code, opp = y0 + 35 + i * line_h, x["rule_code"], x["entity_ref"]
        name, color = SEVERITY[d["severity"][code]]
        field, _, check = RULES[code]
        value = f"same as {twin(d, opp)}" if code == "DUP_OPP" else shown(d, d["post"][opp], field)
        p.text(col_x[0], y, [(code, "t")], SMALL + 0.4)
        p.rect(col_x[1], y - 7.5, 10, 9, fill=color)
        p.text(col_x[1] + 15, y, name, BODY)
        p.text(col_x[2], y, check, BODY)
        p.text(col_x[3], y, f"{opp}: {value}", BODY)
    end = y0 + 35 + (len(rows) - 1) * line_h + 9
    p.line([24, W - 24], [end, end], lw=HEAVY)
    p.save("table1_rules.svg")


if __name__ == "__main__":
    data = load()
    records(data)
    process(data)
    register(data)
    rules_table(data)
