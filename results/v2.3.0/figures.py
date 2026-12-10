"""Draw the figures in technical_report.md (light and dark) into results/v2.3.0/figures/.

usage: python results/v2.3.0/figures.py            (needs matplotlib; run from the repository root)
Everything is computed from data/ and preds/ via common.py, except the output-token medians in
COST, which come from the run records (not part of this repository).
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
from common import ARMS, CHAMP, MODEL_OF, Q, QIDS, RIGHT, ANS, SCORE, YEARS, boot, mean  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'figures')
THEMES = {
    'light': dict(surface='#fcfcfb', text='#0b0b0b', muted='#52514e', grid='#e4e3df',
                  gpt6='#2a78d6', opus55='#eb6834', kimi='#1baf7a'),
    'dark': dict(surface='#1a1a19', text='#ffffff', muted='#c3c2b7', grid='#383835',
                 gpt6='#3987e5', opus55='#d95926', kimi='#199e70'),
}
MODEL_NAME = {'gpt6': 'GPT-6', 'opus55': 'Opus 5.5', 'kimi': 'Kimi K3.1 Pro'}
plt.rcParams['font.family'] = ['PingFang SC', 'Hiragino Sans GB', 'Heiti SC', 'Noto Sans CJK SC', 'Arial Unicode MS']
plt.rcParams['axes.unicode_minus'] = False
BASE = 'opus55_bazi_thick'
C8 = [q for q in QIDS if Q[q]['year'] >= 2021]
# median output tokens per chart, both turns (run records); the public baseline was not logged this way
COST = {'gpt6_bazi_thick': 5902, 'gpt6_bazi_thin': 6782, 'gpt6_ziwei_thick': 9675, 'gpt6_ziwei_thin': 15664,
        'gpt6_combined': 12843, 'opus55_bazi_thick': 6003, 'opus55_ziwei_thick': 10759,
        'opus55_ziwei_halfthick': 9980, 'opus55_combined': 15399, 'kimi_k31pro_bazi_thick': 11204,
        'kimi_k31pro_combined': 16917}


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
    frame(fig, list(axes), c, '和基线相比，几乎所有组的差距都在波动范围内',
          '基线是 Opus 八字厚盘。点为三轮平均之差，横线为按命例重抽样的 95% 范围，跨过虚线 0 说明差距可能只是波动')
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
    frame(fig, list(axes), c, '用紫微盘答八字老师的题，GPT-6 明显变差',
          '换成紫微盘、或加上紫微盘之后，两类题各自的变化。点为三轮平均之差，横线为按命例重抽样的 95% 范围')
    model_legend(axes[1], c, loc='lower left')
    fig.subplots_adjust(left=0.2, right=0.98, top=0.73, bottom=0.15, wspace=0.08)
    save(fig, 'fig2_setter', mode, c)


def fig_hits(mode):
    c = THEMES[mode]
    hits = collections.Counter(sum(sum(RIGHT[a][q]) for a in ARMS) for q in QIDS)
    fig, ax = plt.subplots(figsize=(10, 4.2))
    xs = list(range(37))
    ax.bar(xs, [hits[x] for x in xs], width=0.8, color=c['gpt6'], linewidth=0)
    ax.axvline(9, color=c['muted'], linewidth=1, linestyle=(0, (3, 2)))
    ax.text(9.3, max(hits.values()) * 0.95, '随机猜（4 选 1）\n平均答对 9 个', color=c['muted'], fontsize=8.5, va='top')
    ax.text(0, hits[0] + 1.5, f'{hits[0]} 题全错', color=c['text'], fontsize=9, ha='center', va='bottom')
    ax.text(36, hits[36] + 1.5, f'{hits[36]} 题全对', color=c['text'], fontsize=9, ha='center', va='bottom')
    ax.set_xticks([0, 6, 12, 18, 24, 30, 36])
    ax.set_xlabel('一道题的 36 个答案（12 组 × 3 轮）里答对几个', color=c['muted'], fontsize=9)
    ax.set_ylabel('题数', color=c['muted'], fontsize=9)
    ax.yaxis.grid(True, color=c['grid'], linewidth=0.8)
    ax.set_xlim(-1, 37)
    ax.set_ylim(0, max(hits.values()) * 1.18)
    some = sum(v for k, v in hits.items() if k > 0) / len(QIDS)
    frame(fig, ax, c, '正确答案常常出现过，但只是少数派',
          f'{100 * some:.1f}% 的题至少有一个答案答对；把 36 个答案投票，正确率只有 41.0%。'
          f'{hits[0]} 道全错的题里，一半以上有四分之三的答案选了同一个错误选项')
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
    model_legend(ax, c)
    frame(fig, ax, c, '三轮答案一致的题更可能答对，12 组无一例外',
          '实心点：三轮选了同一个选项的题；空心点：其余的题。合计 44.2% 对 30.9%，不需要额外调用模型就能标出更可信的答案')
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
        ax.barh(y, m, height=0.6, color=c['gpt6'], linewidth=0)
        ax.plot([lo, hi], [y, y], color=c['text'], linewidth=1.2)
        ax.plot([lo, hi], [y, y], linestyle='', marker='|', markersize=9, color=c['text'])
        ax.text(hi + 1, y, f'{m:.1f}%', color=c['text'], fontsize=8.5, va='center')
    ax.axvline(25, color=c['muted'], linewidth=1, linestyle=(0, (3, 2)))
    ax.text(25.5, len(rows) - 0.45, '随机猜', color=c['muted'], fontsize=8.5, va='bottom')
    ax.set_yticks(range(len(rows)), [r[0] for r in rows])
    ax.set_xlim(0, 80)
    ax.set_xticks([0, 20, 40, 60, 80], ['0%', '20%', '40%', '60%', '80%'])
    ax.xaxis.grid(True, color=c['grid'], linewidth=0.8)
    frame(fig, ax, c, '性格题最容易，健康题和「其他」最难，感情题也偏低',
          '条为 12 组三轮平均的平均值，细线为 12 组里最低到最高；括号内是题数。领域按题干关键词粗分（沿用 v1 报告的规则）')
    fig.subplots_adjust(left=0.13, right=0.97, top=0.8, bottom=0.08)
    save(fig, 'fig5_domain', mode, c)


def fig_champion(mode):
    c = THEMES[mode]
    ny = {y: [q for q in QIDS if Q[q]['year'] == y] for y in YEARS}
    per = {y: [100 * mean(a, ny[y]) for a in ARMS] for y in YEARS}
    xs = list(range(len(YEARS)))
    fig, ax = plt.subplots(figsize=(10, 4.6))
    ax.fill_between(xs, [min(per[y]) for y in YEARS], [max(per[y]) for y in YEARS], color=c['gpt6'], alpha=0.18, linewidth=0)
    ax.plot(xs, [st.mean(per[y]) for y in YEARS], color=c['gpt6'], linewidth=2, marker='o', markersize=5)
    cx = [i for i, y in enumerate(YEARS) if y in CHAMP]
    ax.plot(cx, [100 * CHAMP[YEARS[i]] / len(ny[YEARS[i]]) for i in cx], linestyle='', marker='D', markersize=7,
            color=c['text'])
    chance = [100 * st.mean(1 / Q[q]['n_opt'] for q in ny[y]) for y in YEARS]
    ax.step(xs, chance, where='mid', color=c['muted'], linewidth=1, linestyle=(0, (3, 2)))
    ax.set_xticks(xs, [str(y) for y in YEARS], fontsize=8.5)
    ax.set_ylim(0, 100)
    ax.set_yticks([0, 25, 50, 75, 100], ['0%', '25%', '50%', '75%', '100%'])
    ax.yaxis.grid(True, color=c['grid'], linewidth=0.8)
    h = [Line2D([], [], marker='D', linestyle='', markersize=7, color=c['text'], label='当届冠军（有存档的年份）'),
         Line2D([], [], marker='o', color=c['gpt6'], linewidth=2, markersize=5, label='12 组三轮平均的平均值'),
         plt.Rectangle((0, 0), 1, 1, color=c['gpt6'], alpha=0.18, linewidth=0, label='12 组最低到最高'),
         Line2D([], [], color=c['muted'], linewidth=1, linestyle=(0, (3, 2)), label='随机猜')]
    ax.legend(handles=h, loc='upper left', frameon=False, fontsize=8.5, labelcolor=c['text'], ncol=2)
    frame(fig, ax, c, '有存档的 12 届里，11 届冠军高于 12 组的平均',
          '冠军觉得难的届，模型不一定也觉得难（两者相关系数约为 0）；2010–2013 年每届只有 9–16 题，起伏主要是题少')
    fig.subplots_adjust(left=0.07, right=0.98, top=0.8, bottom=0.08)
    save(fig, 'fig6_champion', mode, c)


def fig_cost(mode):
    c = THEMES[mode]
    fig, ax = plt.subplots(figsize=(10, 4.6))
    offsets = {'gpt6_bazi_thin': (8, 6), 'opus55_bazi_thick': (8, -12), 'gpt6_bazi_thick': (-60, 4),
               'opus55_ziwei_halfthick': (8, -12), 'opus55_ziwei_thick': (8, 4), 'gpt6_ziwei_thick': (-52, -4),
               'kimi_k31pro_bazi_thick': (8, -4), 'gpt6_combined': (8, 4), 'gpt6_ziwei_thin': (8, -4),
               'opus55_combined': (-64, 4), 'kimi_k31pro_combined': (8, -4)}
    for a, tok in COST.items():
        m = MODEL_OF[a]
        y = 100 * mean(a, QIDS)
        ax.plot([tok], [y], marker='o', markersize=9, color=c[m], markeredgecolor=c['surface'], markeredgewidth=1.5)
        ax.annotate(ARMS[a].split(' ')[1], (tok, y), xytext=offsets.get(a, (8, 4)), textcoords='offset points',
                    color=c['text'], fontsize=8.5)
    ax.set_xlim(4000, 19000)
    ax.set_ylim(36, 43.5)
    ax.set_xticks([5000, 10000, 15000], ['5,000', '10,000', '15,000'])
    ax.set_yticks([36, 38, 40, 42], ['36%', '38%', '40%', '42%'])
    ax.set_xlabel('每个命例两轮合计的输出 token（中位数）', color=c['muted'], fontsize=9)
    ax.set_ylabel('全量三轮平均', color=c['muted'], fontsize=9)
    ax.xaxis.grid(True, color=c['grid'], linewidth=0.8)
    ax.yaxis.grid(True, color=c['grid'], linewidth=0.8)
    model_legend(ax, c, loc='upper right')
    frame(fig, ax, c, '输出多不等于答得好',
          '同一个模型，合推和紫微盘的输出是八字厚盘的 1.5–2.7 倍，分数没有提高。三家统计 token 的方式不同，只能粗略比较')
    fig.subplots_adjust(left=0.08, right=0.98, top=0.8, bottom=0.12)
    save(fig, 'fig7_cost', mode, c)


if __name__ == '__main__':
    for mode in THEMES:
        for f in (fig_overall, fig_setter, fig_hits, fig_consistency, fig_domain, fig_champion, fig_cost):
            f(mode)
    print('\n'.join(sorted(os.listdir(OUT))))
