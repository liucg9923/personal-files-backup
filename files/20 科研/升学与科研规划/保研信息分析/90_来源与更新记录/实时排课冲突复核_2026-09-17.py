"""只读复核实时 DOM 快照；不连接选课系统，不提交选课。"""
from pathlib import Path
import argparse
import itertools
import json
import re

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / '01_个人材料/课表与学业进度/2026-09-17/实时选课与候选教学班.json'
data = json.loads(SOURCE.read_text())
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--drop-micro', action='store_true', help='仅在模拟方案中移除微机实验；不会退课')
args = parser.parse_args()
pattern = re.compile(r'((?:\d+(?:-\d+)?周,?)+)\s+星期([一二三四五六日])\s+第(\d+)节-第(\d+)节\s+([^,]+)')

def slots(course):
    result = set()
    matches = list(pattern.finditer(course['times']))
    assert len(matches) == course['times'].count('星期'), course
    for match in matches:
        weeks, weekday, first, last, _ = match.groups()
        for part in weeks.rstrip(',').split(','):
            ends = list(map(int, part.removesuffix('周').split('-')))
            for week in range(ends[0], ends[-1] + 1):
                for period in range(int(first), int(last) + 1):
                    result.add((week, weekday, period))
    return result

def conflicts(courses):
    result = []
    for left, right in itertools.combinations(courses, 2):
        common = slots(left) & slots(right)
        if common:
            result.append({'a': left['name'] + '[' + left['section'] + ']',
                           'b': right['name'] + '[' + right['section'] + ']',
                           'overlap_periods': len(common),
                           'weeks': sorted({x[0] for x in common}),
                           'weekday_periods': sorted({(x[1], x[2]) for x in common})})
    return result

selected = data['selected']
assert len(selected) == 7
assert sum(c['credits'] for c in selected) == 17.5
assert not conflicts(selected)
groups = {g['code']: [dict(s, code=g['code'], name=g['name']) for s in g['sections']]
          for g in data['candidates']}
planning_selected = [c for c in selected if not (args.drop_micro and c['code'] == 'ae22213009')]
variable = ['ae22211007', 'ae22211008', 'ae22211009']
if not args.drop_micro:
    variable.append('ae22213009')
fixed = [c for c in planning_selected if c['code'] not in variable]
linear = groups['ae22931201'][0]
current = {c['code']: c['section'] for c in selected}
solutions = []
examined = 0
for combination in itertools.product(*(groups[code] for code in variable)):
    examined += 1
    courses = fixed + list(combination) + [linear]
    if not conflicts(courses):
        mapping = {c['code']: c['section'] for c in combination}
        changes = sum(mapping[k] != current[k] for k in variable)
        solutions.append({'sections': mapping, 'changed_existing_courses': changes})
assert examined == (36 if args.drop_micro else 180)
solutions.sort(key=lambda s: (s['changed_existing_courses'], list(s['sections'].values())))
assert solutions and solutions[0]['changed_existing_courses'] == (2 if args.drop_micro else 3)

proposed = fixed + [next(c for c in groups[k] if c['section'] == section)
                    for k, section in zip(variable, ['02', '01', '02', '05'])] + [linear]
assert not conflicts(proposed)
recommended_credits = sum(c['credits'] for c in planning_selected) + 2.5
assert len(proposed) == (7 if args.drop_micro else 8)
assert recommended_credits == (18 if args.drop_micro else 20)
loads = {week: sum(sum(s[0] == week for s in slots(c)) for c in proposed)
         for week in range(1, 19)}
alternate_compatible = [a for a in data['alternatives']
                        if a['code'] != linear['code'] and not conflicts(planning_selected + [a])]
assert [a['section'] for a in alternate_compatible] == ['01', '02', '03']
print(json.dumps({
    'source': str(SOURCE),
    'current_course_count': len(selected), 'current_credits': 17.5,
    'scenario': 'drop_micro_simulation' if args.drop_micro else 'keep_micro_simulation',
    'courses_removed_in_simulation': ['ae22213009'] if args.drop_micro else [],
    'current_conflicts': conflicts(selected),
    'if_add_original_linear_without_switching': conflicts(selected + [linear]),
    'combinations_examined': examined,
    'feasible_solutions_ignoring_seats_and_permissions': solutions,
    'minimum_existing_courses_to_switch': solutions[0]['changed_existing_courses'],
    'recommended_course_count': len(proposed), 'recommended_credits': recommended_credits,
    'recommended_conflicts': conflicts(proposed),
    'recommended_weekly_scheduled_periods': loads,
    'different_code_no_conflict_but_not_recognized': alternate_compatible,
    'limitations': '只检查已知上课周次、星期和节次；未计考试、临时补课、课间通行与隐性作业负担。候选资格及名额另核。'
}, ensure_ascii=False, indent=2))
