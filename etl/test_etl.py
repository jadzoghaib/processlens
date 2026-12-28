"""Run from etl/ with: uv run --with pytest pytest"""
import pandas as pd
import pytest

import etl

AFTER = "3-way match, invoice after GR"
CANCEL_IR = "Cancel Invoice Receipt"


def log(cases):
    """{case: (category, [(activity, day), ...])} -> event log; day 0 is 1 January 2018."""
    rows = []
    for name, (category, events) in cases.items():
        for activity, day in events:
            rows.append({**{a: "x" for a in etl.ATTRS}, etl.CAT: category, etl.CASE: name, etl.ACT: activity,
                         etl.TS: pd.Timestamp("2018-01-01") + pd.Timedelta(days=day), etl.NW: 100.0})
    return pd.DataFrame(rows).sort_values([etl.CASE, etl.TS], kind="stable").reset_index(drop=True)


@pytest.fixture
def result(monkeypatch):
    out = {}
    monkeypatch.setattr(etl, "dump", lambda name, obj: out.update({name: obj}))
    paid = {f"paid{i}": (AFTER, [(etl.PO, i), (etl.GR, i + 5), (etl.IR, i + 10), (etl.PAY, i + 40)]) for i in range(0, 300, 10)}
    df = log({
        **paid,
        "overdue": (AFTER, [(etl.PO, 0), (etl.GR, 5), (etl.IR, 10)]),
        "not due yet": (AFTER, [(etl.PO, 290), (etl.GR, 300), (etl.IR, 320)]),
        "invoice cancelled": (AFTER, [(etl.PO, 0), (etl.GR, 5), (etl.IR, 10), (CANCEL_IR, 11)]),
        "two deliveries": (AFTER, [(etl.PO, 0), (etl.GR, 5), (etl.IR, 6), (etl.GR, 8), (etl.IR, 9), (etl.PAY, 30)]),
        "entered again": (AFTER, [(etl.PO, 0), (etl.GR, 5), (etl.IR, 6), (CANCEL_IR, 7), (etl.IR, 8), (etl.PAY, 30)]),
        "two invoices": (AFTER, [(etl.PO, 0), (etl.GR, 5), (etl.IR, 6), (etl.IR, 8), (etl.PAY, 30)]),
        "two-way": ("2-way match", [(etl.PO, 0), (etl.IR, 6), (etl.IR, 8), (etl.PAY, 30)]),
        "invoice first": ("3-way match, invoice before GR", [(etl.PO, 0), (etl.IR, 5), (etl.GR, 9), (etl.PAY, 35)]),
    })
    case = etl.build_case_table(df)
    ms = etl.artifact_throughput(df, case)
    case = etl.artifact_compliance(df, case, ms)
    etl.artifact_opportunities(df, case)
    etl.artifact_worst_cases(df, case)
    return case, out


def test_only_old_unpaid_invoices_count_as_overdue(result):
    case, out = result
    assert list(case.index[case["no_payment"]]) == ["overdue"]
    assert out["compliance"]["unpaid"] == {"cases": 2, "overdue": 1, "overdue_after_days": 30.0, "log_end": "2018-11-27"}


def test_deliveries_in_parts_and_new_entries_are_no_duplicates(result):
    case, _ = result
    assert list(case.index[case["repeat_invoice"]]) == ["two invoices"]


def test_cases_with_the_invoice_first_are_counted(result):
    assert result[1]["throughput"]["overall"]["invoice_first"] == 1


def test_every_opportunity_matches_its_evidence(result):
    case, out = result
    evidence = out["worst_cases"]["cases"]
    assert out["opportunities"]["ranked"]
    for theme in out["opportunities"]["ranked"]:
        assert theme["cases"] == case[theme["flag"]].sum()
        assert sum(theme["flag"] in c["flags"] for c in evidence) == min(12, theme["cases"])
