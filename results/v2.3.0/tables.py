"""Rebuild every table in results/v2.3.0/README.md from the prediction files in preds/.

usage: python results/v2.3.0/tables.py            (run from the repository root)

- 3-run mean: correct answers / (questions x 3 runs); refusals and blanks count as wrong.
- Macro average: mean of the per-edition 3-run means (the headline convention in eval/README.md).
- Best per edition: the best of the 3 runs in each edition, summed; optimistic, an upper bound.
- Bootstrap: resample charts (birth records) with replacement, 4000 times, seed 20261210;
  the range is the middle 95% of the difference in 3-run mean against the baseline arm.
"""
import collections
import glob
import json
import os
import random

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HERE = os.path.dirname(os.path.abspath(__file__))
BASE = 'opus55_bazi_thick'
ARMS = [
    ('gpt6_bazi_thick', 'GPT-6', '八字厚盘'),
    ('gpt6_bazi_thin', 'GPT-6', '八字薄盘'),
    ('gpt6_ziwei_thick', 'GPT-6', '紫微厚盘'),
    ('gpt6_ziwei_thin', 'GPT-6', '紫微薄盘'),
    ('gpt6_combined', 'GPT-6', '合推'),
    ('opus55_bazi_thick', 'Opus', '八字厚盘'),
    ('opus55_ziwei_thick', 'Opus', '紫微厚盘'),
    ('opus55_ziwei_halfthick', 'Opus', '紫微半厚盘'),
    ('opus55_combined', 'Opus', '合推'),
    ('opus55_baseline', 'Opus', '公开基线'),
    ('kimi_k31pro_bazi_thick', 'Kimi', '八字厚盘'),
    ('kimi_k31pro_combined', 'Kimi', '合推'),
]
# champion totals with an archived source (README table); 2013, 2014, 2017, 2021, 2025 excluded
CHAMP = {2010: 6, 2011: 8, 2012: 8, 2015: 15, 2016: 23, 2018: 19, 2019: 20, 2020: 17,
         2022: 19, 2023: 21, 2024: 26, 2026: 31}
FULL, C8 = list(range(2010, 2027)), list(range(2021, 2027))

key, chart, year = {}, {}, {}
for f in glob.glob(os.path.join(ROOT, 'data', 'hkjfma_*.json')) + glob.glob(os.path.join(ROOT, 'data', 'contest8_*.json')):
    d = json.load(open(f, encoding='utf-8'))
    y = int(d[0]['current_year'])
    for p in d[1:]:
        for q in p['questions']:
            key[q['question_id']] = {a.upper() for a in q.get('accepted_answers') or [q['answer']]}
            chart[q['question_id']], year[q['question_id']] = p['person_id'], y
n_year = collections.Counter(year.values())

right, blank = {}, {}
for arm, _, _ in ARMS:
    runs = collections.defaultdict(dict)
    for line in open(os.path.join(HERE, 'preds', arm + '.jsonl'), encoding='utf-8'):
        r = json.loads(line)
        runs[r['run']][r['question_id']] = (r['answer'] or '').strip().strip('().').upper()[:1]
    assert len(runs) == 3, arm
    right[arm] = {q: [runs[k].get(q, '') in key[q] for k in sorted(runs)] for q in key}
    blank[arm] = sum(runs[k].get(q, '') == '' for k in runs for q in key)


def year_runs(arm, y):
    qs = [q for q in key if year[q] == y]
    return [sum(right[arm][q][i] for q in qs) for i in range(3)]


def mean_pct(arm, years):
    n = sum(n_year[y] for y in years)
    return 100 * sum(sum(year_runs(arm, y)) for y in years) / (3 * n)


def macro_pct(arm, years):
    return 100 * sum(sum(year_runs(arm, y)) / (3 * n_year[y]) for y in years) / len(years)


def best(arm, years):
    return sum(max(year_runs(arm, y)) for y in years)


def boot(arm, years, base=BASE, B=4000):
    qs = [q for q in key if year[q] in years]
    by = collections.defaultdict(list)
    for q in qs:
        by[chart[q]].append(q)
    cases = sorted(by)
    diff = {q: (sum(right[arm][q]) - sum(right[base][q])) / 3 for q in qs}
    rnd = random.Random(20261210)
    out = []
    for _ in range(B):
        pick = [rnd.choice(cases) for _ in cases]
        out.append(100 * sum(diff[q] for c in pick for q in by[c]) / sum(len(by[c]) for c in pick))
    out.sort()
    return 100 * sum(diff.values()) / len(qs), out[int(0.025 * B)], out[int(0.975 * B) - 1]


def pp(x):
    return f'{x:+.1f}'


print('## 正文总表\n')
Y12 = sorted(CHAMP)
C12 = 100 * sum(CHAMP[y] for y in Y12) / sum(n_year[y] for y in Y12)
print('| 组 | 主榜 2021–2026（240 题） | 全量 2010–2026（555 题） | 比冠军低（有存档的 12 届） |')
print('|---|---:|---:|---:|')
for arm, model, inp in sorted(ARMS, key=lambda a: -mean_pct(a[0], C8)):
    print(f'| {model} {inp} | {mean_pct(arm, C8):.1f}% | {mean_pct(arm, FULL):.1f}% | {C12 - mean_pct(arm, Y12):.1f} 个百分点 |')
print()
print('## 总表\n')
print('| 模型 | 输入 | 主榜 2021–2026 三轮平均 | 与基线差（95% 置信区间） | 全量 按年宏平均 | 全量 三轮平均 | 与基线差（95% 置信区间） | 全量 每届择优 | 空答（共 1665 个答案） |')
print('|---|---|---:|---|---:|---:|---|---:|---:|')
for arm, model, inp in sorted(ARMS, key=lambda a: -mean_pct(a[0], C8)):
    c8, full = boot(arm, C8), boot(arm, FULL)
    tag = '基线' if arm == BASE else None
    print(f'| {model} | {inp} | {mean_pct(arm, C8):.1f}% | {tag or f"{pp(c8[0])}（{c8[1]:+.1f} 到 {c8[2]:+.1f}）"} '
          f'| {macro_pct(arm, FULL):.1f}% | {mean_pct(arm, FULL):.1f}% | {tag or f"{pp(full[0])}（{full[1]:+.1f} 到 {full[2]:+.1f}）"} '
          f'| {best(arm, FULL)}/555 = {100 * best(arm, FULL) / 555:.1f}% | {blank[arm]} |')

print('\n## 冠军对比\n')
Y12 = sorted(CHAMP)
Y4 = [y for y in Y12 if y >= 2021]
N12, N4 = sum(n_year[y] for y in Y12), sum(n_year[y] for y in Y4)
C12, C4 = sum(CHAMP[y] for y in Y12), sum(CHAMP[y] for y in Y4)
print(f'| | | 有冠军存档的 12 届（{N12} 题）三轮平均 | 每届择优 | 其中主榜 4 届（{N4} 题）三轮平均 | 每届择优 |')
print('|---|---|---:|---:|---:|---:|')
print(f'| **历届冠军** | 只答一次 | {C12}/{N12} = {100 * C12 / N12:.1f}% | | {C4}/{N4} = {100 * C4 / N4:.1f}% | |')
for arm, model, inp in ARMS:
    m12 = sum(sum(year_runs(arm, y)) for y in Y12) / 3
    m4 = sum(sum(year_runs(arm, y)) for y in Y4) / 3
    print(f'| {model} | {inp} | {100 * m12 / N12:.1f}% | {100 * best(arm, Y12) / N12:.1f}% | {100 * m4 / N4:.1f}% | {100 * best(arm, Y4) / N4:.1f}% |')
print('\n## 逐届三轮平均\n')
SHORT = {'GPT-6': 'GPT-6', 'Opus': 'Opus', 'Kimi': 'Kimi'}
print('| 年份 | 题数 | 冠军 | ' + ' | '.join(SHORT[m] + ' ' + i.replace('盘', '').replace('（eval/run_baseline.py）', '').replace('八字+紫微', '') for _, m, i in ARMS) + ' |')
print('|---|---:|---:|' + '---:|' * len(ARMS))
for y in FULL:
    cells = [f'{100 * sum(year_runs(a, y)) / (3 * n_year[y]):.1f}%' for a, _, _ in ARMS]
    ch = f'{CHAMP[y]}/{n_year[y]}' if y in CHAMP else '—'
    print(f'| {y} | {n_year[y]} | {ch} | ' + ' | '.join(cells) + ' |')

print('\n## 同一输入，两个模型（GPT-6 减 Opus 5.5）\n')
print('| 输入 | 主榜差（范围） | 全量差（范围） |')
print('|---|---|---|')
for g, o, inp in [('gpt6_bazi_thick', 'opus55_bazi_thick', '八字厚盘'), ('gpt6_ziwei_thick', 'opus55_ziwei_thick', '紫微厚盘'),
                  ('gpt6_combined', 'opus55_combined', '八字+紫微合推')]:
    a, b = boot(g, C8, base=o), boot(g, FULL, base=o)
    print(f'| {inp} | {pp(a[0])}（{a[1]:+.1f} 到 {a[2]:+.1f}） | {pp(b[0])}（{b[1]:+.1f} 到 {b[2]:+.1f}） |')

print('\n## 三轮之间的波动\n')
y40 = [y for y in FULL if n_year[y] == 40]
spread = {a: sum(max(year_runs(a, y)) - min(year_runs(a, y)) for y in y40) / len(y40) for a, _, _ in ARMS}
print(f'{len(y40)} 届 40 题的比赛里，同一组三轮最高与最低平均相差 {min(spread.values()):.1f}–{max(spread.values()):.1f} 题')
