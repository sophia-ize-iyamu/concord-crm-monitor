# Concord: a CRM data-quality and release-testing console

<p>
  <img alt="C#" height="28" src="https://img.shields.io/badge/C%23-512BD4?style=plastic">
  <img alt=".NET 10" height="28" src="https://img.shields.io/badge/.NET%2010-512BD4?logo=dotnet&amp;logoColor=white&amp;style=plastic">
  <img alt="SQL" height="28" src="https://img.shields.io/badge/SQL-336791?style=plastic">
  <img alt="SQLite" height="28" src="https://img.shields.io/badge/SQLite-003B57?logo=sqlite&amp;logoColor=white&amp;style=plastic">
</p>

Concord is a C# and SQL console for the data checks in user acceptance testing (UAT), before a CRM release goes live. Every record is checked against 7 rules, and each break that's new in the release is logged as a defect. The release then gets a verdict of OK, WATCH or HOLD.

## Main result

![Figure 1: the 8 records after the sample release, with the 7 broken fields marked](docs/figure1_records.svg)

The sample release is on **HOLD**: 7 of its 8 records break a rule, and 3 of those breaks are high severity. The baseline has none.

- **High:** a won deal with no amount, a dropped account link and a stage that isn't on the approved list.
- **Medium:** a blank owner, a close date in the past and a currency that isn't approved.
- **Low:** a duplicate opportunity.

I added 1 fault for each rule on purpose, and all 7 were found.

## Process

![Figure 2: process flow from the 2 snapshots to a verdict](docs/figure2_process.svg)

- **Snapshots:** the same opportunity-to-engagement (O2E) pipeline before the release (PRE, the baseline) and after it (POST, the candidate).
- **Regression:** a break that's in the candidate and not in the baseline. Older data problems don't count against the release.
- **Defect register:** a log of every defect, with a status of OPEN, TRIAGED, RESOLVED or VALIDATED.
- **Verdict:** HOLD for any high-severity regression, WATCH for a medium one and OK otherwise.

## Rules

![Table 1: the 7 rules, with their severity, check and sample break](docs/table1_rules.svg)

Each rule is 1 SQL query in [Rules.cs](Rules.cs). The approved lists contain 6 stages and 4 currencies.

## Release health

![Figure 3: open defects before and after the sample release](docs/figure3_register.svg)

The open backlog went from 2 defects to 9. Of the 5 older defects, 3 were resolved in 3 days on average, and 2 of those (67%) were validated.

The full report is in [out/findings.md](out/findings.md).

## Run it

Requires the .NET 10 SDK.

```bash
dotnet run
```

The regressions, the verdict and the release-health numbers are printed in the console. The full report is written to `out/findings.md`.

After `dotnet run`, you can redraw the figures from the new database (requires Python and matplotlib):

```bash
python make_figures.py
```

## References

- **DAMA-DMBOK:** the data-quality dimensions in these rules (completeness, validity, integrity, timeliness and uniqueness) and the use of reference data.

## Limitations

- Record-level CRM data isn't public, so both snapshots and the 5 older defects are synthetic.
- I wrote the faults as well as the rules. Finding 7 of 7 means the rules work on these cases. Other faults, such as a record deleted by the release, aren't flagged.
- Close dates are set from the day you run it, so the close date in the report changes. The counts don't.
- A live CRM connection and a user interface are out of scope.
