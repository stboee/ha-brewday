"""Run the normal suites once and attach actual results to each operator requirement."""
from collections import Counter
import json
import os
from pathlib import Path
import unittest

from traceability import ROOT, obligations, register, review, tests


def discover():
    return unittest.TestSuite(unittest.TestLoader().discover(str(ROOT / folder))
                              for folder in ("tests", "tools"))


def case_ids(suite):
    for case in suite:
        if isinstance(case, unittest.TestSuite):
            yield from case_ids(case)
        else:
            yield case.id()


def missing(rows, suite):
    counts = Counter(case_ids(suite))
    return {name: codes for name, codes in obligations(rows).items() if counts[name] != 1}


class Observed(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.passed = set()

    def addSuccess(self, test):
        self.passed.add(test.id())
        super().addSuccess(test)


def report(rows, passed):
    records = []
    for row in rows:
        failed = [name for name in tests(row) if name not in passed]
        status = ("Mangler bestått prøve" if failed else "Delprøver bestått" if row.get("test")
                  else "Kun modell" if row.get("modell") else "Åpen")
        records.append({**row, "status": status, "uten_bestatt": failed})
    return records


def publish(records):
    sha = os.environ.get("GITHUB_SHA", "")
    title = "## Delprøver mot brukerkrav" + (f" · {sha[:8]}" if sha else "")
    lines = [title, "", "Gjelder enhetsprøver og kortmaler. HA-prøve og manuell aksept vurderes separat.", "",
             "| Krav | Oppgave | Resultat | Produkt | Modell |", "|---|---|---|---:|---:|"]
    for row in records:
        def counts(kind):
            cases = row.get(kind, [])
            return f"{len(set(cases)-set(row['uten_bestatt']))}/{len(cases)}" if cases else "–"
        lines.append(f"| {row['id']} | {row['navn']} | {row['status']} | {counts('test')} | {counts('modell')} |")
        for name in row["uten_bestatt"]:
            print(f"{row['id']}: ikke bestått eller ikke kjørt: {name}")
    text = "\n".join(lines) + "\n"
    print(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf8") as file:
            file.write(text)
    if sha:
        path = ROOT / "evidence/krav.json"
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps({"commit": sha, "krav": records}, ensure_ascii=False, indent=2)
                        + "\n", encoding="utf8")


def main():
    _, rows, marks = register()
    review(marks)
    suite = discover()
    invalid = missing(rows, suite)
    result = unittest.TextTestRunner(resultclass=Observed).run(suite)
    records = report(rows, result.passed - invalid.keys())
    publish(records)
    if invalid:
        print("Prøver som mangler eller forekommer flere ganger:", invalid)
    if not result.wasSuccessful() or any(row["uten_bestatt"] for row in records):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
