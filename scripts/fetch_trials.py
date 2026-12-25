"""Make the extract of public trial records in ``evaluation/trials/`` (M10, ADR-0014).

    python scripts/fetch_trials.py FOLDER
    python scripts/fetch_trials.py FOLDER --go
    python scripts/fetch_trials.py FOLDER --others --go

The first downloads the November 2022 copy (290 MB) into FOLDER, which should be outside the
repository, and says which trials it selects. With ``--go`` it also reads what the registry
says about those trials now, and writes the extract. ``--others`` makes the second set, of
sponsors not classed as industry (ADR-0015). The committed ones were made once and are not
kept current: running this again gives later outcomes and so a different test.

Needs a network and no key. One request a second at most.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
import time
import urllib.parse
import urllib.request
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from portfolio_agent.forecast import trials

REPOSITORY = Path(__file__).resolve().parent.parent

COPY = "https://zenodo.org/api/records/10058991/files/AACT_studies.txt/content"
COPY_MD5 = "d043fb7704bcff8cfb5be95d4f5ced85"
REGISTRY = "https://clinicaltrials.gov/api/v2"
AGENT = {"User-Agent": "python-urllib (one-time research extract)"}
A_REQUEST = 100
SECONDS_BETWEEN = 1.0
FOLDER = REPOSITORY / "evaluation" / "trials"
OTHERS = REPOSITORY / "evaluation" / "trials-other-sponsors"

DESCRIPTION = """\
# Public trial records, for one {test}

`trials.csv` has {count} clinical trials: when each was planned to reach its primary
completion **as of November 2022**, and what the registry said about it on {today}. It is used
by `scripts/{script}` and by nothing else ({adr}).

**It is a frozen copy and is not kept current.** For anything about a trial, look it up at
[ClinicalTrials.gov](https://clinicaltrials.gov). The dates here may be out of date, and this
is not a source for medical decisions.

## Sources

| What | From | Data as of | Processed |
|---|---|---|---|
| The plan | the AACT database of the Clinical Trials Transformation Initiative (CTTI), made from ClinicalTrials.gov; archived by Panagiotis Nikolaos Lalagkas at <https://doi.org/10.5281/zenodo.10058991> under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | {copied} | {today} |
| The outcome | ClinicalTrials.gov, U.S. National Library of Medicine, through its public interface (version {version}) | {current} | {today} |

Neither the National Library of Medicine, CTTI nor the archiver has reviewed or endorsed this
extract or what is done with it.

## Columns

| Column | What it is | From |
|---|---|---|
| `number` | registry number | plan |
| `sponsor` | a number standing for the lead sponsor | plan, changed |
| `phase` | phase | plan |
| `start` | start date | plan |
| `planned_end` | anticipated primary completion date, as of November 2022 | plan |
| `status` | overall status now | outcome |
| `end` | primary completion date now | outcome |
| `end_is_actual` | 1 if that date is marked as actual | outcome |

## What was changed

- Only some trials were kept: {count} of {total}. The rest were left out for the first of
  these reasons that applied:

{left_out}

- Only the columns above were kept.
- Each lead sponsor, by its exact name, was replaced by a number. No name is kept.
- A date given only as a month became the last day of that month.
- Columns were renamed, and the two sources joined on the registry number. {missing} of the
  trials had no record under their number any more, and have no status.
"""


def download(to: Path) -> None:
    request = urllib.request.Request(COPY, headers=AGENT)
    with urllib.request.urlopen(request, timeout=60) as answer, to.open("wb") as file:
        while block := answer.read(1 << 20):
            file.write(block)


def ask(path: str, **query: str) -> dict:
    url = f"{REGISTRY}/{path}?{urllib.parse.urlencode(query)}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=60) as answer:
        return json.load(answer)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("folder", type=Path)
    parser.add_argument("--others", action="store_true", help="the second set of trials")
    parser.add_argument("--go", action="store_true", help="read the outcomes too")
    options = parser.parse_args()

    copy = options.folder / "AACT_studies.txt"
    if not copy.exists():
        download(copy)
    with copy.open("rb") as file:
        if hashlib.file_digest(file, "md5").hexdigest() != COPY_MD5:
            print(f"{copy} is not the archived file.", file=sys.stderr)
            return 1

    csv.field_size_limit(1 << 24)
    with copy.open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file, delimiter="|"))
    copied = trials.copied_on(rows)
    plans, reasons = trials.select(rows, copied, industry=not options.others)
    print(f"{len(rows)} trials, as of {copied}. Selected {len(plans)}.")
    left_out = "\n".join(f"  - {reason}: {n}" for reason, n in reasons.most_common())
    print(left_out)
    print("phases:", dict(Counter(p.phase for p in plans)))
    print("sponsors:", len({p.sponsor for p in plans}))
    if not options.go:
        return 0

    version = ask("version")
    records: dict[str, dict] = {}
    for first in range(0, len(plans), A_REQUEST):
        time.sleep(SECONDS_BETWEEN)
        numbers = [p.number for p in plans[first : first + A_REQUEST]]
        found = ask(
            "studies",
            **{
                "filter.ids": ",".join(numbers),
                "fields": "NCTId,StatusModule",
                "pageSize": str(A_REQUEST),
            },
        )
        for study in found["studies"]:
            section = study["protocolSection"]
            records[section["identificationModule"]["nctId"]] = section["statusModule"]
        print(f"{first + len(numbers)} asked, {len(records)} found", flush=True)
    # Kept outside the repository, so that a defect here can be found without asking again.
    (options.folder / f"outcomes{'-others' if options.others else ''}.json").write_text(
        json.dumps(records), encoding="utf-8"
    )

    folder = OTHERS if options.others else FOLDER
    folder.mkdir(exist_ok=True)
    trials.write(
        [trials.with_outcome(p, records.get(p.number)) for p in plans], folder / "trials.csv"
    )
    (folder / "README.md").write_text(
        DESCRIPTION.format(
            test="more test" if options.others else "backtest",
            script="backtest_fresh_trials.py" if options.others else "backtest_trials.py",
            adr="ADR-0015" if options.others else "ADR-0014",
            count=len(plans),
            total=len(rows),
            copied=copied,
            today=datetime.now(UTC).date(),
            version=version["apiVersion"],
            current=version["dataTimestamp"][:10],
            left_out=left_out,
            missing=sum(p.number not in records for p in plans),
        ),
        encoding="utf-8",
        newline="\n",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
