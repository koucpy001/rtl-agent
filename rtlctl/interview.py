"""S0 design-interview record parsing and validation.

The interviewer writes a single Markdown table.  The table header is kept in
English so the deterministic check works for both zh-CN and en design
documents; question/answer text follows the task language.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

INTERVIEW_REL = "S0_intake/interview.md"
COLUMNS = ["ID", "Question", "Answer", "Decision", "Status", "Owner", "Affects"]
FINAL_STATUSES = {"resolved", "waived"}
DEFAULT_MIN_QUESTIONS = 5


def _cells(line: str) -> list[str] | None:
    stripped = line.strip()
    if not stripped.startswith("|"):
        return None
    return [cell.strip() for cell in stripped.strip("|").split("|")]


def _is_separator(cells: list[str]) -> bool:
    return bool(cells) and all(
        cell and set(cell) <= {"-", ":", " "} for cell in cells
    )


def parse_interview(path: Path) -> tuple[list[dict[str, Any]], list[str]]:
    """Return (rows, errors) for the first interview table in *path*."""
    if not path.is_file():
        return [], ["interview.md missing"]

    lines = path.read_text(encoding="utf-8").splitlines()
    header_index: int | None = None
    for index, line in enumerate(lines):
        cells = _cells(line)
        if cells is not None and cells[: len(COLUMNS)] == COLUMNS:
            header_index = index
            break

    if header_index is None:
        return [], [
            "interview table header missing: | "
            + " | ".join(COLUMNS)
            + " |"
        ]

    rows: list[dict[str, Any]] = []
    errors: list[str] = []
    for line_number, line in enumerate(lines[header_index + 1 :], start=header_index + 2):
        cells = _cells(line)
        if cells is None:
            if rows:
                break
            continue
        if _is_separator(cells):
            continue
        if len(cells) < len(COLUMNS):
            errors.append(
                f"line {line_number}: expected {len(COLUMNS)} columns, got {len(cells)}"
            )
            continue
        row: dict[str, Any] = dict(zip(COLUMNS, cells[: len(COLUMNS)]))
        row["_line"] = line_number
        rows.append(row)

    return rows, errors


def validate_interview(path: Path, min_questions: int = DEFAULT_MIN_QUESTIONS) -> list[str]:
    """Return deterministic errors for an interview record.

    A gate may only pass when every row is resolved or explicitly waived.
    Waivers need a human owner and a recorded decision; the gate review still
    surfaces them to the human reviewer.
    """
    if min_questions < 1:
        min_questions = DEFAULT_MIN_QUESTIONS

    if not path.is_file():
        return ["interview.md missing"]

    rows, errors = parse_interview(path)
    if errors:
        return errors

    if len(rows) < min_questions:
        errors.append(
            f"interview needs at least {min_questions} questions, found {len(rows)}"
        )

    seen: set[str] = set()
    for row in rows:
        row_id = row["ID"]
        label = row_id or f"line {row['_line']}"
        if not row_id:
            errors.append(f"{label}: ID is empty")
        elif row_id in seen:
            errors.append(f"{label}: duplicate ID")
        else:
            seen.add(row_id)

        status = row["Status"].strip().lower()
        if status not in FINAL_STATUSES:
            errors.append(
                f"{label}: status {row['Status']!r} must be resolved or waived"
            )
            continue

        if not row["Question"].strip():
            errors.append(f"{label}: Question is empty")
        if not row["Decision"].strip():
            errors.append(f"{label}: Decision is empty")
        if not row["Owner"].strip():
            errors.append(f"{label}: Owner is empty")
        if not row["Affects"].strip():
            errors.append(f"{label}: Affects is empty")

        if status == "resolved" and not row["Answer"].strip():
            errors.append(f"{label}: resolved question needs an Answer")
        if status == "waived":
            owner = row["Owner"].strip().lower()
            if owner in {"", "tbd", "todo", "none"}:
                errors.append(f"{label}: waived question needs a human Owner")
            if "waiv" not in row["Decision"].lower() and "豁免" not in row["Decision"]:
                errors.append(
                    f"{label}: waived question needs a waiver reason in Decision"
                )

    return errors
