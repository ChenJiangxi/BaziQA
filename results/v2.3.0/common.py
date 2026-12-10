"""Shared loading and helpers for analysis.py and figures.py: answer keys and question metadata
from data/, the 12 prediction files from preds/, per-question scores and the chart bootstrap."""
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
    'gpt6_bazi_thick': 'GPT-6 八字厚盘', 'gpt6_bazi_thin': 'GPT-6 八字薄盘', 'gpt6_ziwei_thick': 'GPT-6 紫微厚盘',
    'gpt6_ziwei_thin': 'GPT-6 紫微薄盘', 'gpt6_combined': 'GPT-6 合推',
    'opus55_bazi_thick': 'Opus 八字厚盘', 'opus55_ziwei_thick': 'Opus 紫微厚盘', 'opus55_ziwei_halfthick': 'Opus 紫微半厚盘',
    'opus55_combined': 'Opus 合推', 'opus55_baseline': 'Opus 公开基线',
    'kimi_k31pro_bazi_thick': 'Kimi 八字厚盘', 'kimi_k31pro_combined': 'Kimi 合推',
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




# ---- option texts, the length bias and the detectable difference (added for the error analysis) ----
OPTS = {}
for f in sorted(glob.glob(os.path.join(ROOT, 'data', 'hkjfma_*.json')) + glob.glob(os.path.join(ROOT, 'data', 'contest8_*.json'))):
    for p in json.load(open(f, encoding='utf-8'))[1:]:
        for q in p['questions']:
            OPTS[q['question_id']] = {o.strip()[0].upper(): o.split('.', 1)[1].strip() for o in q['options']}


def length_questions():
    """Questions with a single longest option (by characters), and that option's letter."""
    longest = {}
    for q in QIDS:
        lens = {k: len(v) for k, v in OPTS[q].items()}
        top = [k for k, v in lens.items() if v == max(lens.values())]
        if len(top) == 1:
            longest[q] = {top[0]}
    return sorted(longest), longest


def pick_rate(arms, qs, longest):
    """Mean share, over questions, of the arms' non-blank answers that chose the longest option."""
    tot = 0.0
    for q in qs:
        xs = [x for a in arms for x in ANS[a][q] if x]
        tot += sum(x in longest[q] for x in xs) / len(xs) if xs else 0
    return tot / len(qs)


def boot_stat(fn, qs, B=4000):
    """Chart bootstrap of a statistic fn(question list) -> number; middle 95%."""
    by = collections.defaultdict(list)
    for q in qs:
        by[Q[q]['chart']].append(q)
    cases = sorted(by)
    rnd = random.Random(20261210)
    out = sorted(fn([q for c in (rnd.choice(cases) for _ in cases) for q in by[c]]) for _ in range(B))
    return fn(qs), out[int(0.025 * B)], out[int(0.975 * B) - 1]


def boot_p(a, b, qs, B=4000):
    """Like boot(), plus a two-sided bootstrap p-value for 'no difference'."""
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
    p = min(1.0, 2 * min(sum(x <= 0 for x in out), sum(x >= 0 for x in out)) / B)
    return 100 * sum(diff.values()) / len(qs), out[int(0.025 * B)], out[int(0.975 * B) - 1], p


def holm(ps):
    """Holm-adjusted p-values, same order as the input."""
    order = sorted(range(len(ps)), key=lambda i: ps[i])
    adj, run = [0.0] * len(ps), 0.0
    for rank, i in enumerate(order):
        run = max(run, min(1.0, (len(ps) - rank) * ps[i]))
        adj[i] = run
    return adj
