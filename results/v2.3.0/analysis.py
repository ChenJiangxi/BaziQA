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
import statistics as st
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *  # noqa: E402,F401,F403
from common import trimmed, dropped  # noqa: E402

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

# 9 ---------------------------------------------------------------------------------------------
print('## I. 这套题能测出多大的差别\n')
half = {}
for name, qs in [('主榜', [q for q in QIDS if Q[q]['year'] >= 2021]), ('全量', QIDS)]:
    hw = [(lambda t: (t[2] - t[1]) / 2)(boot(a, 'opus55_bazi_thick', qs)) for a in ARMS if a != 'opus55_bazi_thick']
    se = st.mean(hw) / 1.96
    half[name] = se
    print(f'- {name}：和基线之差的 95% 范围平均半宽 {st.mean(hw):.1f} 个百分点；'
          f'要有八成把握测出差别，真实差距大约要到 {2.8 * se:.1f} 个百分点')
print()

# 10 --------------------------------------------------------------------------------------------
print('## J. 模型一致选错与偏爱长选项\n')
agree = {'对': 0, '错': 0}
for q in QIDS:
    c = collections.Counter(x for a in ARMS for x in ANS[a][q] if x)
    top, k = c.most_common(1)[0]
    if k >= 27:
        agree['对' if top in Q[q]['key'] else '错'] += 1
print(f'- 36 个答案里至少 27 个选同一个选项的题：选对 {agree["对"]} 题，选错 {agree["错"]} 题')
allwrong_same = sum(1 for q in QIDS if collections.Counter(x for a in ARMS for x in ANS[a][q] if x).most_common(1)[0][1] == 36
                    and collections.Counter(x for a in ARMS for x in ANS[a][q] if x).most_common(1)[0][0] not in Q[q]['key'])
print(f'- 36 个答案全部选同一个错误选项：{allwrong_same} 题')
lq, longest = length_questions()
base = sum(bool(longest[q] & Q[q]['key']) for q in lq) / len(lq)
print(f'- 有唯一最长选项的题 {len(lq)} 道，最长选项是正确答案的比例 {pct(base)}')
ex = boot_stat(lambda qs: 100 * (pick_rate(list(ARMS), qs, longest) - sum(bool(longest[q] & Q[q]['key']) for q in qs) / len(qs)), lq)
print(f'- 12 组选中最长选项的比例 {pct(pick_rate(list(ARMS), lq, longest))}，比它是正确答案的比例高 {ex[0]:.1f} 个百分点（{ex[1]:.1f} 到 {ex[2]:.1f}）')
for m, name in [('gpt6', 'GPT-6'), ('opus55', 'Opus 5.5'), ('kimi', 'Kimi')]:
    arms = [a for a in ARMS if MODEL_OF[a] == m]
    print(f'  - {name}：{pct(pick_rate(arms, lq, longest))}')
print()
print('### 36 个答案全部选了同一个错误选项的题\n')
rows = []
for q in QIDS:
    c = collections.Counter(x for a in ARMS for x in ANS[a][q] if x)
    top, k = c.most_common(1)[0]
    if k == 36 and top not in Q[q]['key']:
        key = sorted(Q[q]['key'])[0]
        rows.append([Q[q]['year'], f'`{q}`', Q[q]['text'], f'{key}. {OPTS[q][key]}', f'{top}. {OPTS[q][top]}'])
table(['年份', '题目', '题干', '正确答案', '36 个答案都选了'], rows, ['---:', '---', '---', '---', '---'])

# 11 --------------------------------------------------------------------------------------------
print('## K. 事先定好的 12 组主要比较（全量 555 题，Holm 校正）\n')
PRIMARY = [
    ('预排关系', 'gpt6_bazi_thick', 'gpt6_bazi_thin'), ('预排关系', 'gpt6_ziwei_thick', 'gpt6_ziwei_thin'),
    ('预排关系', 'opus55_ziwei_thick', 'opus55_ziwei_halfthick'),
    ('换成紫微', 'gpt6_ziwei_thick', 'gpt6_bazi_thick'), ('换成紫微', 'opus55_ziwei_thick', 'opus55_bazi_thick'),
    ('加上紫微', 'gpt6_combined', 'gpt6_bazi_thick'), ('加上紫微', 'opus55_combined', 'opus55_bazi_thick'),
    ('加上紫微', 'kimi_k31pro_combined', 'kimi_k31pro_bazi_thick'),
    ('换模型', 'gpt6_bazi_thick', 'opus55_bazi_thick'), ('换模型', 'kimi_k31pro_bazi_thick', 'opus55_bazi_thick'),
    ('换模型', 'gpt6_bazi_thick', 'kimi_k31pro_bazi_thick'),
    ('作答流程', 'opus55_bazi_thick', 'opus55_baseline'),
]
res = [boot_p(a, b, QIDS) for _, a, b in PRIMARY]
adj = holm([r[3] for r in res])
table(['比较的是', '对比', '差（百分点）', '95% 置信区间', 'p 值', 'Holm 校正后'],
      [[k, f'{ARMS[a]} − {ARMS[b]}', f'{r[0]:+.1f}', f'{r[1]:+.1f} 到 {r[2]:+.1f}', f'{r[3]:.3f}', f'{h:.3f}']
       for (k, a, b), r, h in zip(PRIMARY, res, adj)], ['---', '---', '---:', '---', '---:', '---:'])

print('### K2. 正文用的精简版\n')
table(['比较', '差（百分点）', '95% 置信区间', '能否确定有差别'],
      [[f'{k}：{ARMS[a]} − {ARMS[b]}', f'{r[0]:+.1f}', f'{r[1]:+.1f} 到 {r[2]:+.1f}', '能' if h < 0.05 else '不能']
       for (k, a, b), r, h in zip(PRIMARY, res, adj)], ['---', '---:', '---', '---'])

# 12 --------------------------------------------------------------------------------------------
print('## L. 作答流程的差距按年份拆开（Opus 八字厚 − Opus 公开基线）\n')
print('八字提示词是早期在 2021–2025 年的题上挑出来的；2010–2020 和 2026 年没有参与挑选。\n')
rows = []
for name, lo, hi in [('2010–2020', 2010, 2020), ('2021–2025', 2021, 2025), ('2026', 2026, 2026)]:
    qs = [q for q in QIDS if lo <= Q[q]['year'] <= hi]
    r = boot_p('opus55_bazi_thick', 'opus55_baseline', qs)
    rows.append([name, len(qs), f'{r[0]:+.1f}', f'{r[1]:+.1f} 到 {r[2]:+.1f}'])
table(['年份', '题数', '差（百分点）', '95% 置信区间'], rows, ['---', '---:', '---:', '---'])

# 13 --------------------------------------------------------------------------------------------
print('## M. 答案来源：官方答案和转载答案\n')
src = {}
for f in sorted(glob.glob(os.path.join(ROOT, 'data', 'hkjfma_*.json')) + glob.glob(os.path.join(ROOT, 'data', 'contest8_*.json'))):
    d = json.load(open(f, encoding='utf-8'))
    for p in d[1:]:
        for q in p['questions']:
            src[q['question_id']] = d[0].get('answer_source', 'official')
off = [q for q in QIDS if src[q] == 'official']
sec = [q for q in QIDS if src[q] != 'official']
table(['组', f'官方答案（{len(off)} 题）', f'转载答案（{len(sec)} 题）'], [[ARMS[a], pct(mean(a, off)), pct(mean(a, sec))] for a in ARMS])
cw = [q for q in QIDS if (lambda c: c.most_common(1)[0][1] >= 27 and c.most_common(1)[0][0] not in Q[q]['key'])(
    collections.Counter(x for a in ARMS for x in ANS[a][q] if x))]
print(f'- 至少 27 个答案一致选错的 {len(cw)} 题里，转载答案的题 {sum(src[q] != "official" for q in cw)} 道'
      f'（{pct(sum(src[q] != "official" for q in cw) / len(cw))}；转载答案占全部题目的 {pct(len(sec) / len(QIDS))}）\n')

# 14 --------------------------------------------------------------------------------------------
print('## N. 只保留三轮一致的题：保留比例和正确率\n')
rows = []
for a in ARMS:
    same = [q for q in QIDS if len(set(ANS[a][q])) == 1 and ANS[a][q][0]]
    rows.append([ARMS[a], pct(mean(a, QIDS)), pct(len(same) / len(QIDS)), pct(mean(a, same))])
table(['组', '全部题', '保留的题占比', '保留的题的正确率'], rows)

# 15 --------------------------------------------------------------------------------------------
print('## O. 参照线\n')
keys = collections.Counter(sorted(Q[q]['key'])[0] for q in QIDS)
best_letter, nk = keys.most_common(1)[0]
print(f'- 随机猜：{pct(chance)}（按每题选项数）')
print(f'- 每题都选同一个字母：最好的是 {best_letter}，{nk}/{len(QIDS)} = {pct(nk / len(QIDS))}；正确答案的字母分布 '
      + '、'.join(f'{k} {v}' for k, v in sorted(keys.items())))
import math  # noqa: E402
corr = st.correlation([champ_y[y] for y in cy], [model_y[y] for y in cy])
z, se = math.atanh(corr), 1 / math.sqrt(len(cy) - 3)
print(f'- 冠军与 12 组平均的相关系数 {corr:.2f}，95% 置信区间 {math.tanh(z - 1.96 * se):.2f} 到 {math.tanh(z + 1.96 * se):.2f}（只有 {len(cy)} 届，说明不了什么）')
q26 = [q for q in QIDS if Q[q]['year'] == 2026]
print(f'- 2026 年（题目 2026-07-08 公布，答案 2026-08-08 公布）：冠军 {pct(CHAMP[2026] / len(q26))}，'
      f'12 组 {pct(min(mean(a, q26) for a in ARMS))} 到 {pct(max(mean(a, q26) for a in ARMS))}')
