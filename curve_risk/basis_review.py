"""Generate an offline sovereign basis investigation and scenario lab."""

import json
from datetime import date
from pathlib import Path

from .basis import (
    LATER_PERIOD,
    CurvePair,
    case_payload,
    evaluate_basis,
    peak_joint_exceptions,
    validation_rows,
    write_audit,
)
from .backtest import TEST_START

CASES = {
    date(2026, 10, 2): "October 2026 widening",
    date(2022, 12, 15): "December 2022 widening",
    date(2020, 3, 9): "March 2020 stress",
}
TEMPLATE = Path(__file__).with_name("basis_template.html")


def write_basis_review(pairs: dict[date, CurvePair], output: Path) -> dict:
    marks = evaluate_basis(pairs)
    by_date = {mark.realized_on: mark for mark in marks}
    cases = [case_payload(by_date[day], pairs) | {"title": name} for day, name in CASES.items()]
    validation = validation_rows(marks)
    history = []
    for day, pair in pairs.items():
        if day >= TEST_START:
            tenors = pair.basis_bp()
            history.append([str(day), round(tenors[1], 4), round(tenors[9], 4)])
    follow_up = [mark for mark in marks if mark.realized_on >= LATER_PERIOD]
    window = peak_joint_exceptions(follow_up)
    payload = {
        "cases": cases, "validation": validation,
        "window": {
            "first": str(window.first), "last": str(window.last),
            "sessions": window.sessions, "exceptions": window.exceptions,
        },
    }
    encoded = json.dumps(payload, allow_nan=False, separators=(",", ":")).replace("<", "\\u003c")
    write_audit(marks, validation, cases, window, output)
    html = TEMPLATE.read_text(encoding="utf-8").replace("__BASIS_DATA__", encoded)
    (output / "basis.html").write_text(html, encoding="utf-8")
    return payload | {
        "history": history,
        "follow_up": [
            (mark.realized_on, -mark.attribution.total, mark.joint_var, mark.filtered_var)
            for mark in follow_up
        ],
    }
