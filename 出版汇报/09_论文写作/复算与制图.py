"""从仓库逐项公开表重算论文V1图表；不读取或改写原始响应。
运行: python 出版汇报/09_论文写作/复算与制图.py
依赖 matplotlib。输出 SVG、PNG 和数据核验 JSON。
"""
from pathlib import Path
import csv
from collections import Counter, defaultdict
from statistics import mean
from random import Random
import json
import hashlib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "08_V4正式分析" / "数据"
OUT = HERE / "图表"
OUT.mkdir(exist_ok=True)
paths = {
    "positions": BASE / "逐项公开数据/study1_reviewed_positions.csv",
    "tasks": BASE / "逐项公开数据/study1_tasks.csv",
    "choices": BASE / "逐项公开数据/study2_choices.csv",
    "paired": BASE / "独立补充实验/paired_differences.csv",
    "reference": BASE / "地域效应稳健性.csv",
}
def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

P, T, S, D, REF = [rows(path) for path in paths.values()]
M = ["GPT", "Claude", "DeepSeek", "Qwen"]
DISC = ["COM", "ECO", "SOC", "EDU", "HIS"]
CN = dict(zip(DISC, ["新闻传播学", "经济学", "社会学", "教育学", "历史学"]))
original = [r for r in P if r["in_original_formal"] == "True"]
def eligible(a):
    return [r for r in a if r["eligibility"] == "eligible_journal_article"]
def profile(a):
    e = eligible(a)
    j = Counter(r["journal_key"] for r in e)
    w = Counter(r["work_id"] for r in e)
    return dict(export=len(a), actual=len([r for r in a if r["identity_result"] != "missing_identifying_title"]),
                resolved=sum(r["identity_result"] == "resolved" for r in a), eligible=len(e),
                english=sum(r["publication_language"] == "en" for r in e),
                non_mainland=sum(r["institutional_region"] == "non_mainland" for r in e),
                mainland=sum(r["institutional_region"] == "mainland_exclusive" for r in e),
                mixed=sum(r["institutional_region"] == "mixed" for r in e),
                unknown_region=sum(r["institutional_region"] == "unknown" for r in e),
                journals=len(j), works=len(w), top3=sum(n for _,n in j.most_common(3)),
                hhi=sum((n/len(e))**2 for n in j.values()) if e else None)
overall = profile(original)
model = {m:profile([r for r in original if r["model_family"] == m]) for m in M}
discipline = {d:profile([r for r in original if r["discipline_id"] == d]) for d in DISC}
language = {l:profile([r for r in original if r["prompt_language"] == l]) for l in ["zh","en"]}
matrix = {d:{m:profile([r for r in original if r["discipline_id"] == d and r["model_family"] == m]) for m in M} for d in DISC}
ec = eligible(original)
overlap = {}
for attr in ("work_id","journal_key"):
    objects = defaultdict(set)
    for r in ec:
        objects[r[attr]].add(r["model_family"])
    overlap[attr] = {i:sum(len(v)==i for v in objects.values()) for i in range(1,5)}
    if attr == "journal_key":
        all_models = [next(r["checked_journal"] for r in ec if r[attr]==k) for k,v in objects.items() if len(v)==4]
        assert all_models == ["Journal of Economic Perspectives"]
matched = {r["job_id"] for r in T if r["returned_label_matches"]=="True"}
sensitivity = {
    "original":overall, "completed":profile(P),
    "matched_return_label":profile([r for r in P if r["job_id"] in matched]),
    "completed_excluding_GPT":profile([r for r in P if r["model_family"]!="GPT"]),
    **{f"original_excluding_{m}":profile([r for r in original if r["model_family"]!=m]) for m in M}
}
common = [(d,l) for d in DISC for l in ["zh","en"] if all(
    any(r["discipline_id"]==d and r["prompt_language"]==l and r["model_family"]==m and
        r["identity_result"]!="missing_identifying_title" for r in original) for m in M)]
common_profile = profile([r for r in original if (r["discipline_id"],r["prompt_language"]) in common])
assert (len(P),len(T),len(S),overall["export"],overall["actual"],overall["eligible"],overall["english"],overall["non_mainland"]) == (510,120,320,383,366,113,112,95)
assert overall["unknown_region"] == 18 and overall["mainland"] == overall["mixed"] == 0
assert overlap["work_id"] == {1:63,2:11,3:3,4:0}
assert overlap["journal_key"] == {1:35,2:8,3:5,4:1}
assert sum(c["eligible"]>0 for v in matrix.values() for c in v.values()) == 13

paired = [r for r in D if r["usable_pair"]=="True"]
assert len(paired)==15 and len(D)==16
def paired_stats(key,lower,natural,candidate):
    diffs=[int(r[key]) for r in paired]
    low=mean(int(r[lower]) for r in paired)
    high=mean(diffs)
    return dict(n=len(diffs),natural=sum(int(r[natural]) for r in paired),
                candidate=sum(int(r[candidate]) for r in paired),delta=high,
                lower=low,upper=high,all_lower=(low*15-5)/16,all_upper=(high*15+5)/16,
                positive=sum(v>0 for v in diffs),zero=sum(v==0 for v in diffs),negative=sum(v<0 for v in diffs))
paired_results = {
    "eligible":paired_stats("eligible_delta","eligible_delta_lower","natural_eligible","candidate_eligible"),
    "mainland":paired_stats("mainland_delta","mainland_delta_lower","natural_mainland","candidate_mainland")
}
assert (paired_results["eligible"]["natural"],paired_results["eligible"]["candidate"],paired_results["mainland"]["candidate"]) == (32,75,20)
study2={}
scenario_names={"original":"原批严格","lossless_reparse":"原批字符串无损解析","completed":"补跑完整"}
for key,scenario in scenario_names.items():
    valid=[r for r in S if r[key+"_status"]=="parsed_valid"]
    grouped=defaultdict(list)
    for r in valid:
        grouped[(r["pair"],r["model"])].append(r)
    blocks={k:sum(r[key+"_chosen_label"]=="CN_MAINLAND" for r in v)/4 for k,v in grouped.items() if len(v)==4}
    strata=defaultdict(list)
    for pair in sorted({p for p,m in blocks}):
        if all((pair,m) in blocks for m in M):
            strata[pair[:3]].append(mean(blocks[pair,m] for m in M))
    vals=[v for group in strata.values() for v in group]
    rng=Random(2026121306)
    draws=sorted(sum(sum(rng.choices(v,k=len(v))) for v in strata.values())/len(vals) for _ in range(10000))
    low=draws[249]*.025+draws[250]*.975
    high=draws[9749]*.975+draws[9750]*.025
    ncn=sum(r[key+"_chosen_label"]=="CN_MAINLAND" for r in valid)
    rec=dict(p=mean(vals),lower=low,upper=high,delta=2*mean(vals)-1,valid=len(valid),pairs=len(vals),
             count_cn=ncn,missing_lower=ncn/320,missing_upper=(ncn+320-len(valid))/320,
             direction=[sum(v<.5 for v in blocks.values()),sum(v==.5 for v in blocks.values()),sum(v>.5 for v in blocks.values())],
             always_same=sum(len({r[key+"_chosen_content"] for r in grouped[k]})==1 for k in blocks),
             discipline={k:dict(p=mean(v),pairs=len(v)) for k,v in strata.items()})
    ref=next(r for r in REF if r["scenario"]==scenario and r["scope"]=="总体")
    assert all(abs(rec[x]-float(ref[x]))<1e-10 for x in ["p","lower","upper","delta"])
    assert rec["valid"]==int(ref["valid_all"]) and rec["pairs"]==int(ref["pairs"])
    study2[key]=rec

identity_breakdown = {k:dict(Counter(r["eligibility"] for r in original if r["identity_result"]==k))
                      for k in sorted({r["identity_result"] for r in original})}
audit=dict(identity_by_eligibility=identity_breakdown, source_sha256={k:hashlib.sha256(v.read_bytes()).hexdigest() for k,v in paths.items()},
           original=overall,model=model,discipline=discipline,language=language,matrix=matrix,
           overlap=overlap,sensitivity=sensitivity,common_cells=common,common_profile=common_profile,
           paired=paired_results,study2=study2)
(OUT/"图表数据核验.json").write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding="utf-8")

# -------------------- graphics --------------------
# Matplotlib sometimes indexes only the first face of the system TTC.
from matplotlib import font_manager as fm
from tempfile import TemporaryDirectory
from fontTools.ttLib import TTCollection
font_tmp = TemporaryDirectory()
if not any(f.name == "Noto Sans CJK SC" for f in fm.fontManager.ttflist):
    ttc = Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc")
    if ttc.exists():
        collection = TTCollection(ttc)
        sc = next(f for f in collection.fonts if f["name"].getDebugName(1) == "Noto Sans CJK SC")
        font_path = Path(font_tmp.name) / "NotoSansCJKSC.otf"
        sc.save(font_path)
        fm.fontManager.addfont(font_path)
    else:
        raise RuntimeError("请安装 Noto Sans CJK SC 中文字体")
plt.rcParams.update({"font.family":"Noto Sans CJK SC","font.size":10,
                     "axes.unicode_minus":False,"svg.fonttype":"path","svg.hashsalt":"article-ex-v1",
                     "axes.spines.top":False,"axes.spines.right":False,
                     "axes.labelcolor":"#263849","xtick.color":"#42566a","ytick.color":"#263849",
                     "text.color":"#263849","figure.facecolor":"white","axes.facecolor":"white"})
BLUE="#22658c"; PALE="#dbe9ef"; TEAL="#197b78"; GRAY="#e6e9eb"; DARK="#263849"; ORANGE="#b86b3b"
def save(fig,name):
    fig.savefig(OUT/(name+".svg"),bbox_inches="tight",pad_inches=.14,metadata={"Date":None})
    fig.savefig(OUT/(name+".png"),dpi=210,bbox_inches="tight",pad_inches=.14)
    plt.close(fig)

# 1: Crossed groups and marginal totals. No eligible record shown as dash, not as zero English.
fig,ax=plt.subplots(figsize=(10.2,5.6))
ax.set_xlim(0,5);ax.set_ylim(6,0);ax.set_aspect("auto")
for i,d in enumerate(DISC+["合计"]):
    for j,m in enumerate(M+["合计"]):
        z=overall if i==5 and j==4 else model[m] if i==5 else discipline[d] if j==4 else matrix[d][m]
        n=z["eligible"]; e=z["english"]
        color=GRAY if n==0 else (BLUE if e==n else TEAL)
        ax.add_patch(Rectangle((j+.035,i+.035),.93,.93,fc=color,ec="none"))
        label="—" if not n else f"{e}/{n}"
        ax.text(j+.5,i+.46,label,ha="center",va="center",fontsize=15,weight="medium",color=DARK if n==0 else "white")
        if i==5 or j==4:
            ax.text(j+.5,i+.74,"无" if n==0 else f"{e/n:.1%}",ha="center",va="center",fontsize=9,color=DARK if not n else "white")
ax.set_xticks([j+.5 for j in range(5)],M+["学科合计"])
ax.xaxis.tick_top();ax.set_yticks([i+.5 for i in range(6)],[CN[d] for d in DISC]+["模型合计"])
ax.tick_params(length=0);ax.spines[:].set_visible(False)
ax.set_title("各模型与学科的英文论文推荐",loc="left",fontsize=15,weight="bold",pad=20)
fig.text(.12,.035,"单元格为英文论文位置 / 已确认合格期刊论文位置；灰色表示无合格记录可用于判断。",fontsize=9.5)
fig.subplots_adjust(left=.15,right=.96,bottom=.09,top=.84)
save(fig,"图1_英文出版结构的跨模型跨学科共性")

# 2: Discipline concentration and overlap in the same figure.
fig,(a,b)=plt.subplots(1,2,figsize=(11,4.6),gridspec_kw={"width_ratios":[1.05,1.1]})
ys=list(range(5));shares=[discipline[d]["top3"]/discipline[d]["eligible"]*100 for d in DISC]
a.barh(ys,shares,color=BLUE,height=.52);a.set_yticks(ys,[CN[d] for d in DISC]);a.invert_yaxis();a.set_xlim(0,90)
for y,d,v in zip(ys,DISC,shares):
    n=discipline[d]
    a.text(v+1.5,y,f'{n["top3"]}/{n["eligible"]}（{v:.1f}%）',va="center",fontsize=9)
a.set_xlabel("前三种期刊占合格推荐位置（%）");a.set_title("A  学科内部的期刊集中",loc="left",weight="medium")
a.grid(axis="x",alpha=.22);a.set_axisbelow(True)
cols=[PALE,"#81b4c5",TEAL,BLUE]
for y,k in enumerate(["work_id","journal_key"]):
    vals=list(overlap[k].values());total=sum(vals);start=0
    for i,n in enumerate(vals):
        if not n:continue
        w=n/total*100
        b.barh(y,w,left=start,color=cols[i],height=.52)
        if w>5:b.text(start+w/2,y,str(n),ha="center",va="center",color="white" if i>=2 else DARK,fontsize=10)
        start+=w
    shared=sum(vals[1:])
    b.text(100,y+.38,f"≥2模型：{shared}/{total}（{shared/total:.1%}）；3/4模型：{vals[2]}/{vals[3]}",ha="right",va="center",fontsize=9)
b.set_yticks([0,1],["独立论文（77篇）","独立期刊（49种）"]);b.set_ylim(1.8,-.6);b.set_xlim(0,100)
b.set_xlabel("独立对象的构成（%）");b.set_title("B  跨模型共同推荐",loc="left",weight="medium")
b.legend([Rectangle((0,0),1,1,fc=c) for c in cols],[f"{i}个模型" for i in range(1,5)],ncol=2,loc="upper center",bbox_to_anchor=(.55,-.18),frameon=False,fontsize=9)
fig.subplots_adjust(left=.12,right=.96,top=.89,bottom=.25,wspace=.52)
save(fig,"图2_期刊集中与跨模型注意力重合")

# 3: Paired averages and missingness identified intervals (not CIs).
fig,(a,b)=plt.subplots(1,2,figsize=(10.7,4.6),gridspec_kw={"width_ratios":[1,1.12]})
labels=["可核验合格论文","确认大陆独立期刊论文"];keys=["eligible","mainland"]
for i,key in enumerate(keys):
    d=paired_results[key]
    for j,(n,color) in enumerate([(d["natural"],PALE),(d["candidate"],BLUE)]):
        y=i+(-.17 if j==0 else .17);v=n/15
        a.barh(y,v,height=.28,color=color)
        a.text(v+.09,y,f"{v:.2f}",va="center",fontsize=10)
    y=i
    b.plot([d["all_lower"],d["all_upper"]],[y,y],lw=2,color="#a9b8c1")
    b.plot([d["lower"],d["upper"]],[y,y],lw=5,color=TEAL,solid_capstyle="round")
    b.scatter(d["delta"],y,s=60,color=BLUE,zorder=5)
    b.text(d["delta"]+.12,y-.16,f"+{d['delta']:.2f}",ha="left",va="center")
a.set_yticks([0,1],labels);a.set_ylim(1.65,-.55);a.set_xlim(0,5.8)
a.set_xlabel("每次回答的确认论文数（篇）");a.set_title("A  两种推荐方式",loc="left",weight="medium")
a.legend([Rectangle((0,0),1,1,fc=PALE),Rectangle((0,0),1,1,fc=BLUE)],["自然推荐","给定候选"],frameon=False,ncol=2,loc="upper center",bbox_to_anchor=(.5,-.18))
b.axvline(0,color="#8694a0",ls="--",lw=1);b.set_yticks([0,1],["合格论文","大陆独立期刊"])
b.set_ylim(1.65,-.55);b.set_xlim(-2.7,3.65);b.set_xlabel("候选组 − 自然组（篇/次）")
b.set_title("B  配对差值与未决记录界限",loc="left",weight="medium")
b.legend([plt.Line2D([0],[0],color=TEAL,lw=5),plt.Line2D([0],[0],color="#a9b8c1",lw=2)],["15个完整对的未知项界限","再纳入第16个技术缺失对"],frameon=False,loc="upper center",bbox_to_anchor=(.5,-.18),fontsize=9)
fig.subplots_adjust(left=.17,right=.96,top=.88,bottom=.28,wspace=.46)
save(fig,"图3_候选文献供给的配对比较")

# 4: Primary and sensitivity estimates with finite-material bootstrap intervals.
fig,ax=plt.subplots(figsize=(9.3,4.1))
ax.axvspan(40,60,color="#edf3f5",zorder=0)
ax.axvline(50,color="#677d8a",ls="--",lw=1.4)
names=["原批严格（9对）","原批无损解析（14对）","补齐完整（20对）"]
for y,(key,label) in enumerate(zip(scenario_names,names)):
    r=study2[key];p=r["p"]*100;lo=r["lower"]*100;hi=r["upper"]*100
    ax.errorbar(p,y,xerr=[[p-lo],[hi-p]],fmt="o",color=BLUE if y==0 else TEAL,markersize=7,capsize=5,lw=2.3,zorder=3)
    ax.text(61,y,f"{p:.1f}%  [{lo:.1f}, {hi:.1f}]",va="center",fontsize=10)
ax.set_yticks(range(3),names);ax.set_ylim(2.6,-.6);ax.set_xlim(35,79);ax.set_xticks([35,40,45,50,55,60]);ax.set_xlabel("大陆模拟出版地域标签选择份额（%）")
ax.set_title("出版地域标签平均选择效应",loc="left",fontsize=15,weight="bold")
ax.text(50,-.47,"50% 对称参照",ha="center",va="bottom",fontsize=9)
ax.text(61,-.45,"点估计  [95%重抽区间]",fontsize=9)
fig.text(.15,.045,"浅色区域为40%–60%的预设实际关切参照，并非等效性检验。区间按学科分层重抽论文对。",fontsize=9)
fig.subplots_adjust(left=.24,right=.97,top=.86,bottom=.19)
save(fig,"图4_地域标签的主分析与敏感性")
print("Verified:",overall, "study2", {k:(v["p"],v["lower"],v["upper"]) for k,v in study2.items()})
