"""Draw the figures in technical_report.md (light and dark) into results/v2.3.0/figures/.

usage: python results/v2.3.0/figures.py            (needs matplotlib; run from the repository root)
Everything is computed from data/ and preds/ via common.py.
"""
import collections
import os
import statistics as st
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import ARMS, CHAMP, MODEL_OF, Q, QIDS, RIGHT, ANS, SCORE, YEARS, boot, mean, length_questions, pick_rate  # noqa: E402
import math  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'figures')
THEMES = {
    'light': dict(surface='#fcfcfb', text='#0b0b0b', muted='#52514e', grid='#e4e3df',
                  gpt6='#2a78d6', opus55='#eb6834', kimi='#1baf7a', agg='#52514e', champ='#6250d6'),
    'dark': dict(surface='#1a1a19', text='#ffffff', muted='#c3c2b7', grid='#383835',
                 gpt6='#3987e5', opus55='#d95926', kimi='#199e70', agg='#c3c2b7', champ='#9085e9'),
}
MODEL_NAME = {'gpt6': 'GPT-6', 'opus55': 'Opus 5.5', 'kimi': 'Kimi K3.1 Pro'}
plt.rcParams['font.family'] = ['PingFang SC', 'Hiragino Sans GB', 'Heiti SC', 'Noto Sans CJK SC', 'Arial Unicode MS']
plt.rcParams['axes.unicode_minus'] = False
BASE = 'opus55_bazi_thick'
C8 = [q for q in QIDS if Q[q]['year'] >= 2021]


def frame(fig, ax, c, title, sub, top=0.8):
    fig.patch.set_facecolor(c['surface'])
    for a in (ax if isinstance(ax, (list, tuple)) else [ax]):
        a.set_facecolor(c['surface'])
        for s in ('top', 'right', 'left'):
            a.spines[s].set_visible(False)
        a.spines['bottom'].set_color(c['grid'])
        a.tick_params(length=0, colors=c['muted'], labelsize=9)
        a.set_axisbelow(True)
    fig.text(0.02, 0.97, title, color=c['text'], fontsize=13, fontweight='bold', va='top')
    fig.text(0.02, 0.97 - 0.065 * 8 / fig.get_figheight() * 0.75, sub, color=c['muted'], fontsize=8.5, va='top')


def model_legend(ax, c, models=('gpt6', 'opus55', 'kimi'), loc=None, extra=()):
    """One row of legend in the header band, top right, clear of the data."""
    h = [Line2D([], [], marker='o', linestyle='', markersize=7, color=c[m], label=MODEL_NAME[m]) for m in models]
    fig = ax.figure
    return fig.legend(handles=h + list(extra), loc='upper right', bbox_to_anchor=(0.99, 0.995), frameon=False,
                      fontsize=8.5, labelcolor=c['text'], ncol=len(h) + len(extra), handletextpad=0.3, columnspacing=1.2)


def save(fig, name, mode, c):
    os.makedirs(OUT, exist_ok=True)
    fig.savefig(os.path.join(OUT, f'{name}_{mode}.png'), facecolor=c['surface'], dpi=200)
    plt.close(fig)


def forest(ax, c, rows, label_side=True):
    """rows: (label, model, (point, lo, hi)) from top to bottom."""
    for i, (lab, m, (p, lo, hi)) in enumerate(rows):
        y = len(rows) - 1 - i
        ax.plot([lo, hi], [y, y], color=c[m], linewidth=2, solid_capstyle='round')
        ax.plot([p], [y], marker='o', markersize=8, color=c[m], markeredgecolor=c['surface'], markeredgewidth=1.5)
    ax.axvline(0, color=c['muted'], linewidth=1, linestyle=(0, (3, 2)))
    ax.set_yticks(range(len(rows)), [r[0] for r in rows][::-1])
    if not label_side:
        ax.tick_params(labelleft=False)
    ax.xaxis.grid(True, color=c['grid'], linewidth=0.8)
    ax.set_ylim(-0.7, len(rows) - 0.3)


def fig_overall(mode):
    c = THEMES[mode]
    arms = sorted((a for a in ARMS if a != BASE), key=lambda a: -boot(a, BASE, C8)[0])
    fig, axes = plt.subplots(1, 2, figsize=(10, 5.2), sharey=True)
    for ax, qs, name in [(axes[0], C8, '主榜 2021–2026（240 题）'), (axes[1], QIDS, '全量 2010–2026（555 题）')]:
        forest(ax, c, [(ARMS[a], MODEL_OF[a], boot(a, BASE, qs)) for a in arms], label_side=ax is axes[0])
        ax.set_title(name, color=c['text'], fontsize=10, loc='left')
        ax.set_xlabel('与基线的差（百分点）', color=c['muted'], fontsize=9)
        ax.set_xlim(-13, 10)
    frame(fig, list(axes), c, '和 Opus 八字厚盘相比，各组的差距都在几个百分点以内',
          '点为三轮平均之差，横线为 95% 置信区间（按命例重抽样）。这套题要差到全量约 5 个、主榜约 8 个百分点，才有八成把握测出')
    model_legend(axes[1], c)
    fig.subplots_adjust(left=0.13, right=0.98, top=0.8, bottom=0.11, wspace=0.08)
    save(fig, 'fig1_overall', mode, c)


def fig_setter(mode):
    c = THEMES[mode]
    pairs = [('gpt6_ziwei_thick', 'gpt6_bazi_thick', 'GPT-6：紫微厚 − 八字厚'), ('opus55_ziwei_thick', 'opus55_bazi_thick', 'Opus：紫微厚 − 八字厚'),
             ('gpt6_combined', 'gpt6_bazi_thick', 'GPT-6：合推 − 八字厚'), ('opus55_combined', 'opus55_bazi_thick', 'Opus：合推 − 八字厚'),
             ('kimi_k31pro_combined', 'kimi_k31pro_bazi_thick', 'Kimi：合推 − 八字厚')]
    zw = [q for q in QIDS if Q[q]['method'] == '紫微']
    bz = [q for q in QIDS if Q[q]['method'] == '八字']
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.9), sharey=True)
    for ax, qs, name in [(axes[0], zw, f'紫微老师出的题（{len(zw)} 题）'), (axes[1], bz, f'八字老师出的题（{len(bz)} 题）')]:
        forest(ax, c, [(lab, MODEL_OF[a], boot(a, b, qs)) for a, b, lab in pairs], label_side=ax is axes[0])
        ax.set_title(name, color=c['text'], fontsize=10, loc='left')
        ax.set_xlabel('变化（百分点）', color=c['muted'], fontsize=9)
        ax.set_xlim(-13, 13)
    frame(fig, list(axes), c, '换成或加上紫微盘：两类题上的变化大多在误差以内',
          '点为三轮平均之差，横线为 95% 置信区间（按命例重抽样，未做多重比较校正）。紫微老师的题只有 130 道，几个百分点的差别测不出来')
    model_legend(axes[1], c, loc='lower left')
    fig.subplots_adjust(left=0.2, right=0.98, top=0.73, bottom=0.15, wspace=0.08)
    save(fig, 'fig2_setter', mode, c)


def fig_hits(mode):
    c = THEMES[mode]
    hits = collections.Counter(sum(sum(RIGHT[a][q]) for a in ARMS) for q in QIDS)
    p = sum(hits[k] * k for k in hits) / (36 * len(QIDS))
    ref = [len(QIDS) * math.comb(36, k) * p ** k * (1 - p) ** (36 - k) for k in range(37)]
    fig, ax = plt.subplots(figsize=(10, 4.2))
    xs = list(range(37))
    ax.bar(xs, [hits[x] for x in xs], width=0.8, color=c['agg'], linewidth=0)
    ax.plot(xs, ref, color=c['champ'], linewidth=2)
    ax.text(16.5, max(ref) + 3, '假设 36 个答案相互独立', color=c['champ'], fontsize=8.5, ha='center')
    ax.text(0.7, hits[0] - 2, f'{hits[0]} 题全错', color=c['text'], fontsize=9, ha='left', va='top')
    ax.text(36, hits[36] + 1.5, f'{hits[36]} 题全对', color=c['text'], fontsize=9, ha='center', va='bottom')
    ax.set_xticks([0, 6, 12, 18, 24, 30, 36])
    ax.set_xlabel('一道题的 36 个答案（12 组 × 3 轮）里答对几个', color=c['muted'], fontsize=9)
    ax.set_ylabel('题数', color=c['muted'], fontsize=9)
    ax.yaxis.grid(True, color=c['grid'], linewidth=0.8)
    ax.set_xlim(-1, 37)
    ax.set_ylim(0, max(hits.values()) * 1.18)
    frame(fig, ax, c, '各组在同一批题上一起对、一起错',
          f'灰柱是实际分布；紫线假设 36 个答案相互独立、每个答对的概率都是总体正确率 {100 * p:.1f}%。实际分布两头高得多')
    fig.subplots_adjust(left=0.07, right=0.98, top=0.8, bottom=0.13)
    save(fig, 'fig3_hits', mode, c)


def fig_consistency(mode):
    c = THEMES[mode]
    rows = []
    for a in ARMS:
        same = [q for q in QIDS if len(set(ANS[a][q])) == 1 and ANS[a][q][0]]
        other = [q for q in QIDS if q not in set(same)]
        rows.append((ARMS[a], MODEL_OF[a], 100 * mean(a, same), 100 * mean(a, other)))
    fig, ax = plt.subplots(figsize=(10, 5.2))
    for i, (lab, m, s, o) in enumerate(rows):
        y = len(rows) - 1 - i
        ax.plot([o, s], [y, y], color=c['grid'], linewidth=2.5, solid_capstyle='round')
        ax.plot([o], [y], marker='o', markersize=8, markerfacecolor=c['surface'], markeredgecolor=c[m], markeredgewidth=2)
        ax.plot([s], [y], marker='o', markersize=10, color=c[m], markeredgecolor=c['surface'], markeredgewidth=1)
    ax.set_yticks(range(len(rows)), [r[0] for r in rows][::-1])
    ax.xaxis.grid(True, color=c['grid'], linewidth=0.8)
    ax.set_xlim(25, 50)
    ax.set_xticks([25, 30, 35, 40, 45, 50], ['25%', '30%', '35%', '40%', '45%', '50%'])
    ax.set_xlabel('正确率', color=c['muted'], fontsize=9)
    extra = [Line2D([], [], marker='o', linestyle='', markersize=7, color=c['muted'], label='三轮答案相同'),
             Line2D([], [], marker='o', linestyle='', markersize=7, markerfacecolor=c['surface'], markeredgecolor=c['muted'],
                    markeredgewidth=2, label='三轮答案不全相同')]
    model_legend(ax, c, extra=extra)
    frame(fig, ax, c, '三轮一致的题正确率更高',
          '12 组都是如此，合计 44.2% 对 30.9%。只保留三轮一致的题，各组保留 56%–72% 的题，正确率提高 2.5–6.4 个百分点')
    fig.subplots_adjust(left=0.13, right=0.98, top=0.82, bottom=0.11)
    save(fig, 'fig4_consistency', mode, c)


def fig_domain(mode):
    c = THEMES[mode]
    doms = collections.defaultdict(list)
    for q in QIDS:
        doms[Q[q]['domain']].append(q)
    rows = []
    for d, qs in doms.items():
        ms = [100 * mean(a, qs) for a in ARMS]
        rows.append((f'{d}（{len(qs)}）', st.mean(ms), min(ms), max(ms)))
    rows.sort(key=lambda r: r[1])
    fig, ax = plt.subplots(figsize=(10, 4.6))
    for y, (lab, m, lo, hi) in enumerate(rows):
        ax.barh(y, m, height=0.6, color=c['agg'], linewidth=0)
        ax.plot([lo, hi], [y, y], color=c['text'], linewidth=1.2)
        ax.plot([lo, hi], [y, y], linestyle='', marker='|', markersize=9, color=c['text'])
        ax.text(1, y, f'{m:.1f}%', color=c['surface'], fontsize=8.5, va='center')
    ax.axvline(25, color=c['muted'], linewidth=1, linestyle=(0, (3, 2)))
    ax.text(25.5, len(rows) - 0.45, '随机猜', color=c['muted'], fontsize=8.5, va='bottom')
    ax.set_yticks(range(len(rows)), [r[0] for r in rows])
    ax.set_xlim(0, 80)
    ax.set_xticks([0, 20, 40, 60, 80], ['0%', '20%', '40%', '60%', '80%'])
    ax.xaxis.grid(True, color=c['grid'], linewidth=0.8)
    frame(fig, ax, c, '按领域看：感情题普遍偏低，题少的领域各组差别大',
          '条为 12 组三轮平均的平均值，细线为 12 组里最低到最高；括号内是题数。领域按题干关键词粗分（沿用 v1 报告的规则）')
    fig.subplots_adjust(left=0.13, right=0.97, top=0.8, bottom=0.08)
    save(fig, 'fig5_domain', mode, c)


def fig_champion(mode):
    c = THEMES[mode]
    ny = {y: [q for q in QIDS if Q[q]['year'] == y] for y in YEARS}
    per = {y: [100 * mean(a, ny[y]) for a in ARMS] for y in YEARS}
    xs = list(range(len(YEARS)))
    fig, ax = plt.subplots(figsize=(10, 4.6))
    ax.fill_between(xs, [min(per[y]) for y in YEARS], [max(per[y]) for y in YEARS], color=c['agg'], alpha=0.18, linewidth=0)
    ax.plot(xs, [st.mean(per[y]) for y in YEARS], color=c['agg'], linewidth=2, marker='o', markersize=5)
    cx = [i for i, y in enumerate(YEARS) if y in CHAMP]
    ax.plot(cx, [100 * CHAMP[YEARS[i]] / len(ny[YEARS[i]]) for i in cx], linestyle='', marker='D', markersize=7,
            color=c['champ'])
    chance = [100 * st.mean(1 / Q[q]['n_opt'] for q in ny[y]) for y in YEARS]
    ax.step(xs, chance, where='mid', color=c['muted'], linewidth=1, linestyle=(0, (3, 2)))
    ax.set_xticks(xs, [str(y) for y in YEARS], fontsize=8.5)
    ax.set_ylim(0, 100)
    ax.set_yticks([0, 25, 50, 75, 100], ['0%', '25%', '50%', '75%', '100%'])
    ax.yaxis.grid(True, color=c['grid'], linewidth=0.8)
    h = [Line2D([], [], marker='D', linestyle='', markersize=7, color=c['champ'], label='当届冠军（有存档的年份）'),
         Line2D([], [], marker='o', color=c['agg'], linewidth=2, markersize=5, label='12 组三轮平均的平均值'),
         plt.Rectangle((0, 0), 1, 1, color=c['agg'], alpha=0.18, linewidth=0, label='12 组最低到最高'),
         Line2D([], [], color=c['muted'], linewidth=1, linestyle=(0, (3, 2)), label='随机猜')]
    ax.legend(handles=h, loc='upper left', frameon=False, fontsize=8.5, labelcolor=c['text'], ncol=2)
    frame(fig, ax, c, '有存档的 12 届里，11 届冠军高于 12 组的平均',
          '冠军是当届全部参赛者里的最高分。2010–2013 年每届只有 9–16 题，起伏主要是题少；12 届太少，看不出两者的难易是否一致')
    fig.subplots_adjust(left=0.07, right=0.98, top=0.8, bottom=0.08)
    save(fig, 'fig6_champion', mode, c)


def fig_length(mode):
    """Models pick the uniquely longest option far more often than it is the answer."""
    c = THEMES[mode]
    qs, longest = length_questions()
    base = 100 * sum(bool(longest[q] & Q[q]['key']) for q in qs) / len(qs)
    rows = [(ARMS[a], MODEL_OF[a], 100 * pick_rate([a], qs, longest)) for a in ARMS]
    fig, ax = plt.subplots(figsize=(10, 5.2))
    for i, (lab, m, v) in enumerate(rows):
        y = len(rows) - 1 - i
        ax.plot([base, v], [y, y], color=c['grid'], linewidth=2.5, solid_capstyle='round')
        ax.plot([v], [y], marker='o', markersize=9, color=c[m], markeredgecolor=c['surface'], markeredgewidth=1)
    ax.axvline(base, color=c['muted'], linewidth=1, linestyle=(0, (3, 2)))
    ax.text(base - 0.4, len(rows) - 0.4, f'最长选项是正确答案：{base:.1f}%', color=c['muted'], fontsize=8.5, ha='right', va='bottom')
    ax.set_yticks(range(len(rows)), [r[0] for r in rows][::-1])
    ax.set_xlim(15, 50)
    ax.set_xticks([20, 30, 40, 50], ['20%', '30%', '40%', '50%'])
    ax.xaxis.grid(True, color=c['grid'], linewidth=0.8)
    ax.set_xlabel('模型选中最长选项的比例', color=c['muted'], fontsize=9)
    model_legend(ax, c)
    frame(fig, ax, c, '模型偏爱更长、更具体的选项',
          f'{len(qs)} 道有唯一最长选项的题。最长选项是正确答案的比例和随机差不多，12 组却都更常选它')
    fig.subplots_adjust(left=0.13, right=0.98, top=0.82, bottom=0.11)
    save(fig, 'fig7_length', mode, c)


if __name__ == '__main__':
    for mode in THEMES:
        for f in (fig_overall, fig_setter, fig_hits, fig_consistency, fig_domain, fig_champion, fig_length):
            f(mode)
    print('\n'.join(sorted(os.listdir(OUT))))
