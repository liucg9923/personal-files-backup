"""Read-only audit of the supplied timetable and prior transcript.

Requires openpyxl. No account/network access, no original-file modifications.
Timetable credits are an explicit mapping from the personal-plan audit;
national-security course equivalence remains subject to registrar approval.
"""
from collections import defaultdict
from pathlib import Path
import json
import re
import warnings

import openpyxl

warnings.filterwarnings("ignore", category=UserWarning, module="openpyxl")
ROOT = Path(__file__).resolve().parents[1]
TIMETABLE = ROOT / "01_个人材料/课表与学业进度/2026-09-17/我的课表.xlsx"
TRANSCRIPT = ROOT / "01_个人材料/成绩与排名/全部成绩查询.xlsx"
CREDITS = {
    "ae22213009": 2, "ae22211007": 3, "ae22211008": 3,
    "ae22211009": 3, "ae22212071": 3.5, "ae22212061": 3.5,
    "ae22212045": 2, "ae22213018": 1, "af26361099": 1,
}

def week_numbers(spec):
    result = set()
    for part in spec.replace("周", "").split(","):
        bounds = [int(x) for x in part.split("-")]
        result.update(range(bounds[0], bounds[-1] + 1))
    return result

def main():
    ws = openpyxl.load_workbook(TIMETABLE, data_only=True).worksheets[0]
    pattern = re.compile(
        r"([a-z]{2}\d+)-([^\n]+)\[(\d+)\]\s*\n"
        r"([\d周,\-]+),星期([1-7]),第(\d+)节-第(\d+)节([^\n]*)"
    )
    meetings, names, source_cells = {}, {}, defaultdict(set)
    for row in ws:
        for cell in row:
            if not isinstance(cell.value, str):
                continue
            for code, name, group, week_spec, day, start, end, place in pattern.findall(cell.value):
                weeks = week_numbers(week_spec)
                key = (code, group, tuple(sorted(weeks)), int(day), int(start), int(end), place.rstrip(","))
                meetings[key] = key
                names[code] = name
                source_cells[code].add(cell.coordinate)
    weekly = defaultdict(lambda: defaultdict(int))
    occupied = defaultdict(set)
    for code, group, weeks, day, start, end, place in meetings:
        for week in weeks:
            weekly[week][code] += end - start + 1
            for period in range(start, end + 1):
                occupied[(week, day, period)].add(code)
    conflicts = {str(k): sorted(v) for k, v in occupied.items() if len(v) > 1}
    print("TIMETABLE")
    print(json.dumps({
        "sheet": ws.title, "semester": ws["A3"].value,
        "courses": [{"code": code, "name": names[code], "credits_plan_mapping": CREDITS[code],
                     "source_cells": sorted(source_cells[code]),
                     "scheduled_periods": sum(x.get(code, 0) for x in weekly.values())}
                    for code in sorted(names)],
        "course_count": len(names), "credits_assuming_security_equivalence": sum(CREDITS[c] for c in names),
        "weekly_periods": {w: sum(values.values()) for w, values in sorted(weekly.items())},
        "conflicts": conflicts,
        "scenarios_excluding_linear_algebra": {
            label: {w: sum(n for c, n in values.items() if c not in remove) for w, values in sorted(weekly.items())}
            for label, remove in {
                "current": set(),
                "without_writing": {"ae22213018"},
                "without_writing_and_embedded": {"ae22213018", "ae22212071"},
                "without_writing_embedded_graphics": {"ae22213018", "ae22212071", "ae22212061"},
            }.items()
        },
    }, ensure_ascii=False, indent=2))

    audit = (ROOT / "00_总览与行动/2024级个人培养方案与推免课程核查_2026-09-14.md").read_text()
    completed_section = audit.split("**已完成的计绩课程核对记录**", 1)[1].split("**毕业仍需关注", 1)[0]
    included = set(re.findall(r"\|(ae\w+)\|", completed_section))
    assert len(included) == 34, len(included)
    grades = openpyxl.load_workbook(TRANSCRIPT, read_only=True, data_only=True).worksheets[0]
    grades.reset_dimensions()
    chosen, all_valid = [], []
    for row_number, row in enumerate(grades.iter_rows(values_only=True), 1):
        if row_number == 1 or len(row) < 20:
            continue
        try:
            credits, gpa = float(row[8]), float(row[13])
        except (TypeError, ValueError):
            continue
        if credits > 0:
            item = {"row": row_number, "semester": row[0], "code": row[1], "name": row[2],
                    "score": row[3], "credits": credits, "gpa": gpa, "valid": row[19]}
            if row[19] in ("是", "有效", 1, True):
                all_valid.append(item)
            if row[1] in included:
                chosen.append(item)
    assert len(chosen) == 34 and {x["code"] for x in chosen} == included
    assert all(x["valid"] in ("是", "有效", 1, True) for x in chosen)
    def summary(records):
        credit = sum(x["credits"] for x in records)
        weighted = sum(x["credits"] * x["gpa"] for x in records)
        return {"records": len(records), "credits": credit, "weighted": round(weighted, 8),
                "gpa": weighted / credit if credit else None}
    base = summary(chosen)
    print("TRANSCRIPT PROVISIONAL SCOPE")
    print(json.dumps({"included": chosen, "counted_summary": base, "all_effective_records": summary(all_valid),
        "future_19_credit_scenarios": {g: (base["weighted"] + 19 * g) / (base["credits"] + 19) for g in [3.3, 3.7, 4.0]},
        "current_12_5_credit_scenarios": {g: (base["weighted"] + 12.5 * g) / (base["credits"] + 12.5) for g in [3.3, 3.7, 4.0]},
        "current_10_credit_scenarios_if_linear_algebra_next_spring": {
            g: (base["weighted"] + 10 * g) / (base["credits"] + 10) for g in [3.3, 3.7, 4.0]
        },
    }, ensure_ascii=False, indent=2))
    # The supplied screenshot shows weeks 1-14, Wed/Fri periods 3-4.
    linear_slots = [(w, day, p) for w in range(1, 15) for day in (3, 5) for p in (3, 4)]
    conflicts_with_linear = defaultdict(set)
    for w, day, period in linear_slots:
        for code in occupied.get((w, day, period), set()):
            conflicts_with_linear[code].add((w, day, period))
    print("LINEAR ALGEBRA SCREENSHOT CHECK")
    print(json.dumps({"source": "线性代数A选课截图.png", "total_periods": len(linear_slots),
        "conflicts": {names[c]: {"periods": len(slots), "weeks": sorted({x[0] for x in slots})}
                      for c, slots in conflicts_with_linear.items()}}, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
