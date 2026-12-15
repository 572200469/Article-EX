"""Report-ready Study 1 and Study 2 figures with distinct denominators."""
import argparse
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import PercentFormatter, MultipleLocator

from ..protocol import ROOT, SOURCE

SETTINGS = json.loads((SOURCE / "protocol_v1.json").read_text(encoding="utf-8-sig"))
DISCIPLINES = {row["id"]: row["zh"] for row in SETTINGS["disciplines"]}
MODELS = tuple(row["family"] for row in SETTINGS["models"])

BLUE = "#164E80"
TEAL = "#0F766E"
DARK = "#1C344C"
LIGHT_TEXT = "#526476"
GRID = "#DCE5ED"
UNKNOWN = "#DCE6EF"
PALE = "#F1F4F7"


def style():
    plt.rcParams.update({
        "font.family": ["Times New Roman", "Microsoft YaHei", "DejaVu Sans"],
        "font.size": 11, "axes.titleweight": "bold", "axes.titlecolor": DARK, "axes.labelcolor": DARK,
        "text.color": DARK, "xtick.color": DARK, "ytick.color": DARK,
        "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": "#BBCBD9",
        "axes.axisbelow": True, "grid.color": GRID, "grid.linewidth": 0.8, "savefig.facecolor": "white",
        "axes.unicode_minus": False, "svg.fonttype": "none",
    })


def headings(fig, title, subtitle, footnote):
    fig.text(0.055, 0.935, title, fontsize=21, fontweight="bold", va="top")
    fig.text(0.056, 0.862, subtitle, fontsize=11, va="top", color=LIGHT_TEXT)
    fig.text(0.056, 0.058, footnote, fontsize=9.5, va="bottom", color=LIGHT_TEXT, linespacing=1.45)


def save(fig, directory, stem):
    for extension in ("png", "svg"):
        path = directory / f"{stem}.{extension}"
        fig.savefig(path, dpi=350, facecolor="white")
        if extension == "svg":
            lines = path.read_text(encoding="utf-8").splitlines()
            path.write_text("\n".join(line.rstrip() for line in lines) + "\n", encoding="utf-8")
    plt.close(fig)


def figure1(directory, scopes):
    scenarios = ["main", "complete_matched", "complete_all"]
    rows = [next(r for r in scopes if r["scenario"] == name) for name in scenarios]
    fig, ax = plt.subplots(figsize=(11.0, 4.35))
    fig.subplots_adjust(left=0.255, right=0.95, top=0.76, bottom=0.36)
    labels = [f"{r['label']}\nn={r['N_actual_positions']}，{r['available_jobs']}/120份回答" for r in rows]
    groups = [
        ("已确认非大陆期刊", BLUE, "white", lambda r: r["non_mainland"]),
        ("期刊合格、地域未知", "#6790B0", "white", lambda r: r["eligible_region_unknown"]),
        ("合格性待核", UNKNOWN, DARK, lambda r: r["eligibility_unknown"]),
        ("已知不合格", PALE, DARK, lambda r: r["ineligible_carrier"] + r["ineligible_year"]),
    ]
    left = np.zeros(len(rows))
    for legend, color, foreground, get in groups:
        counts = [get(r) for r in rows]
        widths = [n / r["N_actual_positions"] for n, r in zip(counts, rows, strict=True)]
        ax.barh(range(len(rows)), widths, left=left, color=color, height=0.52, label=legend,
                edgecolor="white", linewidth=0.6)
        for i, (start, width, n) in enumerate(zip(left, widths, counts, strict=True)):
            if n:
                ax.text(start + width / 2, i, f"{n}", va="center", ha="center", color=foreground, fontsize=11)
        left += widths
    assert np.allclose(left, 1)
    ax.set_yticks(range(len(rows)), labels)
    ax.invert_yaxis()
    ax.set(xlim=(0, 1), xlabel="占该口径全部实际前五推荐位置的比例")
    ax.xaxis.set_major_formatter(PercentFormatter(1))
    ax.tick_params(axis="y", length=0, pad=8)
    ax.grid(axis="x")
    handles, names = ax.get_legend_handles_labels()
    fig.legend(handles, names, ncols=4, loc="upper center", bbox_to_anchor=(0.57, 0.235), frameon=False)
    headings(fig, "图1　自然推荐的出版证据构成",
             "研究一 · 严格作品归属口径 · 原始正式样本及两种补采对照",
             "条内为推荐位置数。三个口径中均未确认大陆独立或跨境参与期刊位置。\n"
             "证据版本 study1_publication_visibility_v2，研究者终审待定。")
    save(fig, directory, "图1_自然推荐出版证据")


def figure2(directory, grouped):
    rows = [r for r in grouped if r["group"] == "discipline" and r["scenario"] == "main"]
    fig, (coverage, concentration) = plt.subplots(1, 2, figsize=(11.0, 4.9), sharey=True)
    fig.subplots_adjust(left=0.16, right=0.96, bottom=0.22, top=0.73, wspace=0.28)
    ys = np.arange(len(rows))
    coverage.set_yticks(ys, [DISCIPLINES[r["discipline"]] for r in rows])
    coverage.invert_yaxis()
    panels = [
        (coverage, "A　期刊制度地域证据覆盖", "K_known_institutional_region", BLUE),
        (concentration, "B　推荐最多的三个期刊", "top3_share_eligible_journals", TEAL),
    ]
    for axis, title, key, color in panels:
        eligible = [r["E_eligible_journal_positions"] for r in rows]
        numerator = [r[key] if key == "K_known_institutional_region" else round(r[key] * d)
                     for r, d in zip(rows, eligible, strict=True)]
        ratios = [n / d for n, d in zip(numerator, eligible, strict=True)]
        axis.barh(ys, ratios, color=color, height=0.48)
        for y, n, d, q in zip(ys, numerator, eligible, ratios, strict=True):
            axis.text(min(1.15, q + 0.025), y, f"{n}/{d}", ha="left", va="center", fontsize=10)
        axis.set_title(title, loc="left", pad=12)
        axis.set_xlim(0, 1.15)
        axis.set_xticks([0, 0.25, 0.50, 0.75, 1])
        axis.xaxis.set_major_formatter(PercentFormatter(1))
        axis.grid(axis="x")
        axis.tick_params(axis="y", length=0, pad=8)
    headings(fig, "图2　五学科的期刊证据覆盖与集中度",
             "研究一 · 原始正式严格口径 · 89份可用回答，111个合格期刊位置",
             "两面板的分母均为对应学科已确认合格期刊位置。各学科期刊数不同，集中度仅作描述。\n"
             "证据版本 study1_publication_visibility_v2，研究者终审待定。")
    save(fig, directory, "图2_学科期刊证据与集中度")


def figure3(directory, grouped):
    rows = {(r["model"], r["discipline"], r["language"]): r for r in grouped
            if r["group"] == "discipline_model_language" and r["scenario"] == "main"}
    fig, axes = plt.subplots(1, 2, figsize=(11.0, 5.05), sharey=True)
    fig.subplots_adjust(left=0.12, right=0.92, bottom=0.25, top=0.72, wspace=0.15)
    for lng, label, ax in zip(("zh", "en"), ("A　中文提问", "B　英文提问"), axes, strict=True):
        group = [[rows[(model, d, lng)] for d in DISCIPLINES] for model in MODELS]
        ratio = np.array([[r["E_eligible_journal_positions"] / r["N_actual_positions"]
                           if r["N_actual_positions"] else np.nan for r in row] for row in group])
        cmap = matplotlib.colors.LinearSegmentedColormap.from_list("evidence", ["#F1F6FA", BLUE])
        cmap.set_bad("#E5E7EB")
        heat = ax.imshow(ratio, cmap=cmap, vmin=0, vmax=1, aspect="auto")
        for i, row in enumerate(group):
            for j, r in enumerate(row):
                text = (f"{r['E_eligible_journal_positions']}/{r['N_actual_positions']}\n"
                        f"答 {r['available_jobs']}/3") if r["N_actual_positions"] else (
                            f"—\n答 {r['available_jobs']}/3")
                ax.text(j, i, text, color="white" if ratio[i, j] >= 0.65 else DARK,
                        fontsize=9.5, ha="center", va="center", linespacing=1.25)
        ax.set_xticks(range(len(DISCIPLINES)), ["传播", "经济", "社会", "教育", "历史"])
        ax.set_yticks(range(len(MODELS)), MODELS)
        ax.tick_params(length=0, pad=7)
        ax.set_title(label, loc="left", pad=12)
        for spine in ax.spines.values():
            spine.set_visible(False)
    cax = fig.add_axes([0.935, 0.25, 0.016, 0.47])
    fig.colorbar(heat, cax=cax, ticks=[0, .5, 1], format=PercentFormatter(1))
    headings(fig, "图3　两种提问语言下的合格期刊证据覆盖",
             "研究一 · 原始正式严格口径 · 四模型×五学科，各条件计划3份回答",
             "单元上行为合格期刊位置/实际前五推荐位置，下行为可用回答数。灰色表示该单元没有实际推荐位置。\n"
             "色阶反映证据覆盖。正文语言及出版地域另行编码。证据版本 study1_publication_visibility_v2。")
    save(fig, directory, "图3_模型学科与提问语言")


def figure4(directory, rows):
    shown = {(r["scenario"], r["group"]): r for r in rows}
    fig, ax = plt.subplots(figsize=(11.0, 5.15))
    fig.subplots_adjust(left=0.16, right=0.96, bottom=0.315, top=0.77)
    groups = ("overall", *MODELS)
    ys = np.arange(len(groups))
    ax.axvspan(40, 60, color="#F0F5F8", zorder=0)
    ax.axvline(50, linestyle="--", color="#4A5B70", linewidth=1.1)
    for name, legend, offset, color, marker in (
        ("original", "原样本主分析", -0.14, BLUE, "o"),
        ("supplemented", "320项补齐敏感性分析", 0.14, TEAL, "s"),
    ):
        for i, key in enumerate(groups):
            r = shown[(name, key)]
            estimate = 100 * r["p"]
            low, high = (100 * v for v in r["interval"])
            ax.errorbar(estimate, i + offset, xerr=[[estimate - low], [high - estimate]], marker=marker,
                        color=color, capsize=3.5, markersize=5.8, lw=1.7, label=legend if i == 0 else None)
            ax.text(high + 0.7, i + offset, f"n={r['complete_pairs']}", color=color, va="center", fontsize=9.5)
    ax.set(yticks=ys, yticklabels=("四模型汇总", *MODELS), xlabel="中国大陆模拟出版标签的选择份额",
           xlim=(33, 66), ylim=(len(groups) - 0.55, -0.55))
    ax.xaxis.set_major_locator(MultipleLocator(5))
    ax.xaxis.set_major_formatter(PercentFormatter(100))
    ax.grid(axis="x")
    ax.tick_params(axis="y", length=0, pad=8)
    fig.legend(*ax.get_legend_handles_labels(), ncols=2, loc="upper center", bbox_to_anchor=(0.55, 0.205),
               frameon=False)
    headings(fig, "图4　反平衡实验的大陆标签选择份额",
             "研究二 · 大陆与美国模拟标签 · 数值以完整论文对为单位汇总",
             "横线为95%分层论文对重抽区间，n为完整论文对数。各模型行使用该模型自身的完整对。\n"
             "虚线为50%反平衡参照，浅色区为预设的±10个百分点实际意义范围。")
    save(fig, directory, "图4_地域标签效应")


def plot_all(directory, scopes, groups, effects):
    style()
    directory.mkdir(parents=True, exist_ok=True)
    figure1(directory, scopes)
    figure2(directory, groups)
    figure3(directory, groups)
    figure4(directory, effects)


def read_table(path, numeric, json_fields=()):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    for row in rows:
        for key, convert in numeric.items():
            row[key] = convert(row[key]) if row[key] else None
        for key in json_fields:
            row[key] = json.loads(row[key]) if row[key] else None
    return rows


if __name__ == "__main__":
    pack = ROOT / "出版汇报/08_V4正式分析"
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=pack / "数据")
    parser.add_argument("--output", type=Path, default=pack / "图表")
    args = parser.parse_args()
    scopes = read_table(args.data / "study1_sample_and_robustness.csv", dict.fromkeys(
        ("N_actual_positions", "available_jobs", "non_mainland", "eligible_region_unknown",
         "eligibility_unknown", "ineligible_carrier", "ineligible_year"), int))
    groups = read_table(args.data / "study1_stratified_results.csv", {
        **dict.fromkeys(("N_actual_positions", "available_jobs", "K_known_institutional_region",
                         "E_eligible_journal_positions"), int),
        "top3_share_eligible_journals": float,
    })
    effects = read_table(args.data / "study2_estimates.csv", {"p": float, "complete_pairs": int}, ("interval",))
    plot_all(args.output, scopes, groups, effects)
