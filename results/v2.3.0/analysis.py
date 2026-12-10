"""Every statistic in results/v2.3.0/technical_report.md, rebuilt from preds/ and data/.

usage: python results/v2.3.0/analysis.py            (run from the repository root)

Conventions (same as tables.py):
- A question's score in an arm is the share of its 3 runs that are right (0, 1/3, 2/3, 1).
  Blanks and refusals count as wrong.
- "Majority right" means at least 2 of the 3 runs are right.
- Bootstrap ranges resample charts (birth records) with replacement, 4000 times, seed 20261210,
  and report the middle 95% of the difference in mean score.
"""
import collections
import glob
import json
import os
import random
import re
import statistics as st
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, 'eval'))
from score import dropped, trimmed  # noqa: E402

ARMS = {
    'gpt6_bazi_thick': 'GPT-6 八字厚', 'gpt6_bazi_thin': 'GPT-6 八字薄', 'gpt6_ziwei_thick': 'GPT-6 紫微厚',
    'gpt6_ziwei_thin': 'GPT-6 紫微薄', 'gpt6_combined': 'GPT-6 合推',
    'opus55_bazi_thick': 'Opus 八字厚', 'opus55_ziwei_thick': 'Opus 紫微厚', 'opus55_ziwei_halfthick': 'Opus 紫微半厚',
    'opus55_combined': 'Opus 合推', 'opus55_baseline': 'Opus 公开基线',
    'kimi_k31pro_bazi_thick': 'Kimi 八字厚', 'kimi_k31pro_combined': 'Kimi 合推',
}
MODEL_OF = {a: a.split('_')[0] for a in ARMS}
# champion totals and the contest's own trimmed scores (README table); only editions with an archived source
CHAMP = {2010: 6, 2011: 8, 2012: 8, 2015: 15, 2016: 23, 2018: 19, 2019: 20, 2020: 17,
         2022: 19, 2023: 21, 2024: 26, 2026: 31}
CHAMP_TRIM = {2015: (12, 25), 2016: (17, 25), 2017: (12, 25), 2018: (15, 30), 2019: (15, 30), 2020: (13, 30),
              2022: (16, 30), 2023: (15, 30), 2024: (20, 30), 2026: (23, 30)}
YEAR_RE = re.compile(r'(19\d{2}|20\d{2})')

Q = {}  # question_id -> info
for f in sorted(glob.glob(os.path.join(ROOT, 'data', 'hkjfma_*.json')) + glob.glob(os.path.join(ROOT, 'data', 'contest8_*.json'))):
    d = json.load(open(f, encoding='utf-8'))
    y = int(d[0]['current_year'])
    for p in d[1:]:
        m = (p.get('setter') or {}).get('method') or ''
        method = '紫微' if '紫微' in m else '奇门' if '奇门' in m else '八字' if '八字' in m else '未注明'
        for q in p['questions']:
            Q[q['question_id']] = {
                'year': y, 'chart': p['person_id'], 'case': str(p.get('case_no', p['person_id'])).rstrip('ab'),
                'key': {a.upper() for a in q.get('accepted_answers') or [q['answer']]},
                'method': method, 'text': q['question'], 'n_opt': len(q['options'])}
QIDS = sorted(Q)
YEARS = sorted({v['year'] for v in Q.values()})


def domain(text):
    """Keyword rules of the v1.0.0 report (benchmark_report.md section 3), unchanged."""
    if YEAR_RE.search(text) or any(k in text for k in ['流年', '大运', '哪年', '何年', '几年', '几岁']):
        return '流年运势'
    rules = [('感情', ['婚', '结婚', '离婚', '感情', '恋', '配偶', '夫妻', '夫', '妻', '桃花']),
             ('健康', ['病', '健康', '手术', '住院', '受伤', '意外', '癌', '心脏', '肾', '胃']),
             ('六亲', ['家境', '家庭', '出生', '父', '母', '父亲', '母亲', '兄', '弟', '姐', '妹', '子女', '儿子', '女儿', '六亲', '丈夫', '妻子']),
             ('财富', ['财', '钱', '收入', '破财', '偏财', '正财', '投资', '中奖', '财富']),
             ('事业', ['工作', '事业', '职业', '升职', '创业', '公司', '官运', '仕途']),
             ('学业', ['学', '学历', '考试', '上学', '读书', '学业']),
             ('性格', ['性格', '脾气', '为人', '个性', '人格'])]
    for name, keys in rules:
        if any(k in text for k in keys):
            return name
    return '其他'


for v in Q.values():
    v['domain'] = domain(v['text'])

ANS, RIGHT = {}, {}
for arm in ARMS:
    runs = collections.defaultdict(dict)
    for line in open(os.path.join(HERE, 'preds', arm + '.jsonl'), encoding='utf-8'):
        r = json.loads(line)
        runs[r['run']][r['question_id']] = (r['answer'] or '').strip().strip('().').upper()[:1]
    ANS[arm] = {q: [runs[k].get(q, '') for k in sorted(runs)] for q in QIDS}
    RIGHT[arm] = {q: [a in Q[q]['key'] for a in ANS[arm][q]] for q in QIDS}
SCORE = {a: {q: sum(RIGHT[a][q]) / 3 for q in QIDS} for a in ARMS}
MAJ = {a: {q: sum(RIGHT[a][q]) >= 2 for q in QIDS} for a in ARMS}


def pct(x):
    return f'{100 * x:.1f}%'


def mean(arm, qs):
    return sum(SCORE[arm][q] for q in qs) / len(qs)


def boot(a, b, qs, B=4000):
    by = collections.defaultdict(list)
    for q in qs:
        by[Q[q]['chart']].append(q)
    cases = sorted(by)
    diff = {q: SCORE[a][q] - SCORE[b][q] for q in qs}
    rnd = random.Random(20261210)
    out = []
    for _ in range(B):
        pick = [rnd.choice(cases) for _ in cases]
        out.append(100 * sum(diff[q] for c in pick for q in by[c]) / sum(len(by[c]) for c in pick))
    out.sort()
    return 100 * sum(diff.values()) / len(qs), out[int(0.025 * B)], out[int(0.975 * B) - 1]


def rng(t):
    return f'{t[0]:+.1f}（{t[1]:+.1f} 到 {t[2]:+.1f}）'


def table(head, rows, align=None):
    print('| ' + ' | '.join(head) + ' |')
    print('|' + '|'.join(align or ['---'] + ['---:'] * (len(head) - 1)) + '|')
    for r in rows:
        print('| ' + ' | '.join(str(c) for c in r) + ' |')
    print()


# 1 ---------------------------------------------------------------------------------------------
print('## A. 按出题老师的术数\n')
groups = ['八字', '紫微', '奇门', '未注明']
gq = {g: [q for q in QIDS if Q[q]['method'] == g] for g in groups}
table(['组'] + [f'{g}题（{len(gq[g])}）' for g in groups],
      [[ARMS[a]] + [pct(mean(a, gq[g])) for g in groups] for a in ARMS])

print('### A2. 换成紫微盘、或加上紫微盘，在两类题上的变化（单位：百分点）\n')
pairs = [('gpt6_ziwei_thick', 'gpt6_bazi_thick', 'GPT-6 紫微厚 − 八字厚'), ('opus55_ziwei_thick', 'opus55_bazi_thick', 'Opus 紫微厚 − 八字厚'),
         ('gpt6_combined', 'gpt6_bazi_thick', 'GPT-6 合推 − 八字厚'), ('opus55_combined', 'opus55_bazi_thick', 'Opus 合推 − 八字厚'),
         ('kimi_k31pro_combined', 'kimi_k31pro_bazi_thick', 'Kimi 合推 − 八字厚')]
table(['对比', f'紫微老师出的题（{len(gq["紫微"])}）', f'八字老师出的题（{len(gq["八字"])}）'],
      [[lab, rng(boot(a, b, gq['紫微'])), rng(boot(a, b, gq['八字']))] for a, b, lab in pairs], ['---', '---', '---'])

# 2 ---------------------------------------------------------------------------------------------
print('## B. 按题目领域（v1.0.0 报告的关键词规则）\n')
doms = ['流年运势', '感情', '六亲', '健康', '事业', '学业', '财富', '性格', '其他']
dq = {d: [q for q in QIDS if Q[q]['domain'] == d] for d in doms}
rows = []
for d in doms:
    ms = {a: mean(a, dq[d]) for a in ARMS}
    lo, hi = min(ms, key=ms.get), max(ms, key=ms.get)
    chance = sum(1 / Q[q]['n_opt'] for q in dq[d]) / len(dq[d])
    rows.append([d, len(dq[d]), pct(st.mean(ms.values())), f'{ARMS[hi]} {pct(ms[hi])}', f'{ARMS[lo]} {pct(ms[lo])}', pct(chance)])
table(['领域', '题数', '12 组平均', '最高的组', '最低的组', '随机猜'], rows)

# 3 ---------------------------------------------------------------------------------------------
print('## C. 逐题配对比较（全量 555 题）\n')
pairs = [
    ('盘面内容', 'gpt6_bazi_thick', 'gpt6_bazi_thin'), ('盘面内容', 'gpt6_ziwei_thick', 'gpt6_ziwei_thin'),
    ('盘面内容', 'opus55_ziwei_thick', 'opus55_ziwei_halfthick'),
    ('作答流程', 'opus55_bazi_thick', 'opus55_baseline'),
    ('换模型', 'gpt6_bazi_thick', 'opus55_bazi_thick'), ('换模型', 'gpt6_ziwei_thick', 'opus55_ziwei_thick'),
    ('换模型', 'gpt6_combined', 'opus55_combined'), ('换模型', 'kimi_k31pro_bazi_thick', 'opus55_bazi_thick'),
    ('换模型', 'kimi_k31pro_combined', 'opus55_combined'),
]
rows = []
for kind, a, b in pairs:
    only_a = sum(MAJ[a][q] and not MAJ[b][q] for q in QIDS)
    only_b = sum(MAJ[b][q] and not MAJ[a][q] for q in QIDS)
    both = sum(MAJ[a][q] and MAJ[b][q] for q in QIDS)
    rows.append([kind, f'{ARMS[a]} − {ARMS[b]}', rng(boot(a, b, QIDS)), both, only_a, only_b])
table(['比较的是', '对比', '差（范围，百分点）', '两边都多数答对', '只有前者多数答对', '只有后者多数答对'], rows,
      ['---', '---', '---', '---:', '---:', '---:'])

# 4 ---------------------------------------------------------------------------------------------
print('## D. 三轮一致度当置信度\n')
rows, tot = [], collections.Counter()
for a in ARMS:
    same = [q for q in QIDS if len(set(ANS[a][q])) == 1 and ANS[a][q][0]]
    diff = [q for q in QIDS if q not in set(same)]
    rows.append([ARMS[a], f'{len(same)}（{pct(len(same) / len(QIDS))}）', pct(mean(a, same)), pct(mean(a, diff))])
    tot['same'] += len(same); tot['same_ok'] += sum(SCORE[a][q] for q in same)
    tot['diff'] += len(diff); tot['diff_ok'] += sum(SCORE[a][q] for q in diff)
rows.append(['**12 组合计**', f'{tot["same"]}（{pct(tot["same"] / (12 * len(QIDS)))}）', pct(tot['same_ok'] / tot['same']), pct(tot['diff_ok'] / tot['diff'])])
table(['组', '三轮答案相同的题', '这些题的正确率', '三轮不全相同的题的正确率'], rows)

# 5 ---------------------------------------------------------------------------------------------
print('## E. 模型之间答得有多像\n')
key_arms = ['gpt6_bazi_thick', 'opus55_bazi_thick', 'kimi_k31pro_bazi_thick', 'opus55_baseline', 'opus55_combined']


def agree(a, b):
    """Share of (question, run i, run j) pairs with the same non-blank answer; i != j when a == b."""
    n = s = 0
    for q in QIDS:
        for i in range(3):
            for j in range(3):
                if a == b and i == j:
                    continue
                x, y = ANS[a][q][i], ANS[b][q][j]
                n += 1
                s += bool(x) and x == y
    return s / n


table([''] + [ARMS[a] for a in key_arms], [[ARMS[a]] + [pct(agree(a, b)) for b in key_arms] for a in key_arms])
print('对角线是同一组不同轮之间的一致率。\n')

# 6 ---------------------------------------------------------------------------------------------
print('## F. 合起来能答对多少：上限、投票与难题\n')
hits = {q: sum(sum(RIGHT[a][q]) for a in ARMS) for q in QIDS}  # out of 36 answers


def vote(arms, q):
    c = collections.Counter(x for a in arms for x in ANS[a][q] if x)
    if not c:
        return 0.0
    top = max(c.values())
    win = [k for k, v in c.items() if v == top]
    return sum(k in Q[q]['key'] for k in win) / len(win)


by_model = {name: [a for a in ARMS if MODEL_OF[a] == m] for m, name in [('gpt6', 'GPT-6'), ('opus55', 'Opus 5.5'), ('kimi', 'Kimi')]}
print(f'- 36 个答案（12 组 × 3 轮）里至少有一个答对：{sum(h > 0 for h in hits.values())}/555 = {pct(sum(h > 0 for h in hits.values()) / 555)}')
print(f'- 12 组 36 个答案投票（并列按比例给分）：{pct(sum(vote(list(ARMS), q) for q in QIDS) / 555)}')
for m, arms in by_model.items():
    print(f'- 只用 {m} 的 {len(arms)} 组投票：{pct(sum(vote(arms, q) for q in QIDS) / 555)}')
print(f'- 36 个答案全错：{sum(h == 0 for h in hits.values())} 题；全对：{sum(h == 36 for h in hits.values())} 题')
below = [q for q in QIDS if hits[q] / 36 < 1 / Q[q]['n_opt']]
print(f'- 36 个答案的正确率低于随机猜的题：{len(below)} 题（{pct(len(below) / 555)}）')
wrong_same = 0
for q in QIDS:
    if hits[q] == 0:
        c = collections.Counter(x for a in ARMS for x in ANS[a][q] if x)
        wrong_same += c.most_common(1)[0][1] >= 27
print(f'- 全错的题里，36 个答案中至少 27 个选了同一个错误选项：{wrong_same} 题\n')
buckets = [(0, 0), (1, 6), (7, 12), (13, 18), (19, 24), (25, 30), (31, 35), (36, 36)]
table(['36 个答案里答对几个', '题数'], [[f'{lo}' if lo == hi else f'{lo}–{hi}', sum(lo <= h <= hi for h in hits.values())] for lo, hi in buckets])

print('### 全错题的领域与出题术数\n')
zero = [q for q in QIDS if hits[q] == 0]
cd = collections.Counter(Q[q]['domain'] for q in zero)
cm = collections.Counter(Q[q]['method'] for q in zero)
print('- 领域：' + '，'.join(f'{d} {cd[d]}（占该领域 {pct(cd[d] / len(dq[d]))}）' for d in doms if cd[d]))
print('- 术数：' + '，'.join(f'{g} {cm[g]}' for g in groups if cm[g]) + '\n')

# 7 ---------------------------------------------------------------------------------------------
print('## G. 按比赛官方计分规则和冠军比\n')
print('官方规则：2015 年起每届去掉得分最高和最低的命例，2014 年只去掉最高的。模型按同样规则对每一轮计分。\n')


def trim_runs(arm, y):
    qs = [q for q in QIDS if Q[q]['year'] == y]
    out = []
    for i in range(3):
        per_case = collections.defaultdict(int)
        for q in qs:
            per_case[Q[q]['case']] += RIGHT[arm][q][i]
        out.append(trimmed(y, per_case))
    n_cases = len({Q[q]['case'] for q in qs})
    return out, len(qs) - 5 * dropped(y, n_cases)


ty = sorted(CHAMP_TRIM)
tot_c = sum(CHAMP_TRIM[y][0] for y in ty)
tot_n = sum(CHAMP_TRIM[y][1] for y in ty)
rows = [['**历届冠军**', f'{tot_c}/{tot_n} = {pct(tot_c / tot_n)}', '', '', '']]
for a in ARMS:
    m = sum(st.mean(trim_runs(a, y)[0]) for y in ty)
    b = sum(max(trim_runs(a, y)[0]) for y in ty)
    win_mean = sum(st.mean(trim_runs(a, y)[0]) >= CHAMP_TRIM[y][0] for y in ty)
    win_best = sum(max(trim_runs(a, y)[0]) >= CHAMP_TRIM[y][0] for y in ty)
    rows.append([ARMS[a], f'{m:.1f}/{tot_n} = {pct(m / tot_n)}', f'{b}/{tot_n} = {pct(b / tot_n)}', win_mean, win_best])
table(['组', f'{len(ty)} 届官方成绩合计（三轮平均）', '每届择优', '三轮平均不低于冠军的届数', '最好一轮不低于冠军的届数'], rows)

print('### 逐届官方成绩（三轮平均）\n')
show = ['gpt6_bazi_thick', 'opus55_bazi_thick', 'opus55_combined', 'kimi_k31pro_bazi_thick', 'opus55_baseline']
rows = []
for y in ty:
    rows.append([y, f'{CHAMP_TRIM[y][0]}/{CHAMP_TRIM[y][1]}'] + [f'{st.mean(trim_runs(a, y)[0]):.1f}' for a in show])
table(['年份', '冠军'] + [ARMS[a] for a in show], rows)

# 8 ---------------------------------------------------------------------------------------------
print('## H. 年份难度、随机基线\n')
cy = sorted(CHAMP)
ny = {y: sum(Q[q]['year'] == y for q in QIDS) for y in YEARS}
model_y = {y: st.mean(mean(a, [q for q in QIDS if Q[q]['year'] == y]) for a in ARMS) for y in YEARS}
champ_y = {y: CHAMP[y] / ny[y] for y in cy}
r = st.correlation([champ_y[y] for y in cy], [model_y[y] for y in cy])
print(f'- 有冠军总分的 {len(cy)} 届里，冠军正确率和 12 组平均正确率的相关系数：{r:.2f}')
older = [q for q in QIDS if Q[q]['year'] <= 2025]
new = [q for q in QIDS if Q[q]['year'] == 2026]
print(f'- 12 组平均：2010–2025 年 {pct(st.mean(mean(a, older) for a in ARMS))}，2026 年 {pct(st.mean(mean(a, new) for a in ARMS))}')
chance = sum(1 / Q[q]['n_opt'] for q in QIDS) / len(QIDS)
print(f'- 随机猜的期望正确率（全量，按每题选项数）：{pct(chance)}；12 组全量三轮平均在 '
      f'{pct(min(mean(a, QIDS) for a in ARMS))} 到 {pct(max(mean(a, QIDS) for a in ARMS))} 之间')
rows = []
for a in ARMS:
    lowy = [y for y in YEARS if mean(a, [q for q in QIDS if Q[q]['year'] == y]) < sum(1 / Q[q]['n_opt'] for q in QIDS if Q[q]['year'] == y) / ny[y]]
    rows.append([ARMS[a], len(lowy), '、'.join(map(str, lowy)) or '—'])
print()
table(['组', '三轮平均低于随机猜的届数', '哪几届'], rows, ['---', '---:', '---'])
