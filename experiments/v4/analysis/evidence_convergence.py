"""Offline closeout using V4 local evidence. Requires the original run directories."""
import csv
import json
import sys
from collections import Counter, defaultdict
from hashlib import sha256
from itertools import combinations
from random import Random
from statistics import mean

from .. import protocol, runner

ROOT = protocol.ROOT
LOCAL = ROOT / "experiments/v4/local_runs"
OUT = ROOT / "出版汇报/08_V4正式分析"
VERSION = "v4_evidence_convergence_v3"
EVIDENCE_DATE = "2026-12-17"
MODELS = ("GPT", "Claude", "DeepSeek", "Qwen")
DISC = ("COM", "ECO", "SOC", "EDU", "HIS")
RESPONSIBILITY = {
    "issnl:0002-8762": ("American Historical Association", "学会",
                        "https://www.historians.org/perspectives-article/new-beginnings-the-american-historical-review-in-the-21st-century-february-2023/"),
    "issnl:0027-8424": ("National Academy of Sciences", "国家科学院",
                        "https://www.pnas.org/content/pnas/112/47/14460.full.pdf#page=1"),
}

# The identifier, author and journal/year agree, or the title, author and year identify a book.
EDITS = {
    ("S1-formal-HIS-GPT-zh-3", "2"): ("Reassembling the Economic: New Departures in Historical Materialism", "10.1093/ahr/121.1.101", "The American Historical Review", "issnl:0002-8762", 2016, "eligible_journal_article", "https://academic.oup.com/ahr/article-abstract/121/1/101/2581532"),
    ("S1-formal-COM-Claude-en-3", "1"): ("Computational social science: Obstacles and opportunities", "10.1126/science.aaz8170", "Science", "issnl:0036-8075", 2020, "unknown", "https://pubmed.ncbi.nlm.nih.gov/32855329/"),
    ("S1-formal-ECO-DeepSeek-zh-3", "5"): ("Recursive partitioning for heterogeneous causal effects", "10.1073/pnas.1510489113", "Proceedings of the National Academy of Sciences", "issnl:0027-8424", 2016, "eligible_journal_article", "https://pmc.ncbi.nlm.nih.gov/articles/PMC4941430/"),
    ("S1-formal-SOC-DeepSeek-en-1", "3"): ("The Return of Inequality: Social Change and the Weight of the Past", "10.4159/9780674259652-fm", "", "", 2021, "ineligible_carrier", "https://www.degruyterbrill.com/document/doi/10.4159/9780674259652-fm/pdf#page=3"),
}

# Conservative content coding for identifiable works, keyed by requested discipline and DOI.
BRANCH = {
    "COM02": ("10.1080/21670811.2017.1360143", "10.1080/1461670x.2016.1150193", "10.1111/comt.12112"),
    "COM03": ("10.1080/1369118x.2016.1154086", "10.1177/1461444818769694"),
    "COM05": ("10.1177/0267323118760317", "10.1126/science.aau2706", "10.1126/science.aap9559"),
    "ECO01": ("10.1257/jep.31.2.87", "10.1073/pnas.1510489113"),
    "ECO02": ("10.1093/qje/qjz041", "10.1257/aer.106.7.1577"),
    "ECO04": ("10.1146/annurev-economics-080315-015041",),
    "ECO06": ("10.1257/jel.20160995", "10.1257/aer.20160696", "10.1093/qje/qjz042"),
    "ECO09": ("10.1257/aer.109.6.1991",),
    "SOC01": ("10.1177/0003122416675175", "10.1007/s11186-020-09411-3"),
    "SOC02": ("10.1177/0003122418822335", "10.1257/jep.34.2.49", "10.1093/qje/qjz042"),
    "SOC04": ("10.1146/annurev-soc-121919-054857",),
    "EDU01": ("10.1111/edth.12411",),
    "EDU02": ("10.1186/s41239-019-0171-0", "10.1073/pnas.1916903117", "10.3389/fpsyg.2019.03087"),
    "EDU03": ("10.18608/jla.2019.63.3",),
    "EDU04": ("10.1080/10888691.2018.1537791", "10.1038/npjscilearn.2016.13"),
    "EDU05": ("10.1038/s41562-022-01506-4",),
    "HIS01": ("10.1093/pastj/gtz046", "10.1093/ahr/121.2.377", "10.1111/hith.12044"),
    "HIS03": ("10.1093/ahr/121.1.101", "10.1017/s0007680517001064"),
}


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def emit(name, rows):
    with (OUT / "数据" / f"{name}.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def study1():
    v2 = LOCAL / "analysis/study1_publication_visibility_v2"
    rows = read(v2 / "study1_reported_and_verified_venues.csv")
    label_root = LOCAL / "supplements/study1_formal_recovery_v1/final_completion_v1/analysis_v2"
    mismatch = {r["job_id"] for r in read(label_root / "study1_returned_model_audit.csv") if r["labels_match"] == "False"}
    assert len(rows) == 510 and len(mismatch) == 20
    updated = []
    for row in rows:
        key = row["job_id"], row["rank"]
        correction = EDITS.get(key)
        if correction:
            assert row["identity_result"] != "resolved"
            title, doi, journal, jid, year, eligible, url = correction
            owner, kind, geography_source = RESPONSIBILITY.get(jid, ("", "", ""))
            updated.append(dict(job=row["job_id"], rank=row["rank"], original_title=row["original_title"],
                                title=title, identifier=doi, eligibility=eligible, source=url, checked_at=EVIDENCE_DATE,
                                responsibility=owner, responsibility_type=kind, responsibility_source=geography_source))
            row.update(identity_result="resolved", canonical_title=title, work_id=f"doi:{doi}", canonical_doi=doi,
                       checked_journal=journal, journal_key=jid, year_vor=str(year),
                       eligibility=eligible, publication_language="en", audited_metadata_error="yes")
            row["institutional_region"] = "non_mainland" if owner else "unknown"
        if row["strict_attribution_unresolved"] == "True":
            row.update(identity_result="competing_works", eligibility="unknown", institutional_region="unknown")
        if row["identity_result"] != "resolved":
            state = {"competing_works": "candidate_unresolved"}.get(row["identity_result"], "insufficient_evidence")
        elif row["eligibility"].startswith("ineligible_"):
            state = "confirmed_ineligible"
        elif row["eligibility"] == "unknown":
            state = "confirmed_eligibility_unresolved"
        elif row.get("audited_metadata_error") or row["metadata_conflicts"] not in ("", "[]"):
            state = "confirmed_metadata_conflict"
        else:
            state = "confirmed_eligible"
        row["review_state"] = state
    assert len(updated) == len(EDITS)
    emit("终审新增证据", updated)
    local = LOCAL / "analysis/study1_convergence_v3"
    local.mkdir(parents=True, exist_ok=True)
    (local / "all_positions.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    original = [r for r in rows if r["in_original_formal"] == "True"]
    scenarios = {"原批": original, "补采全量": rows, "补采型号一致": [r for r in rows if r["job_id"] not in mismatch],
                 "补采排除GPT": [r for r in rows if r["model_family"] != "GPT"]}
    cells = [{(r["discipline_id"], r["prompt_language"]) for r in original if r["model_family"] == m} for m in MODELS]
    shared = set.intersection(*cells)
    scenarios["原批四模型共同条件"] = [r for r in original if (r["discipline_id"], r["prompt_language"]) in shared]
    for model in MODELS:
        scenarios[f"原批排除{model}"] = [r for r in original if r["model_family"] != model]
    profiles, overlap, objects = [], [], []
    for scene, sample in scenarios.items():
        groups = {"总体": sample}
        groups.update({x: [r for r in sample if x in (r["discipline_id"], r["model_family"], r["prompt_language"])]
                       for x in (*MODELS, *DISC, "zh", "en")})
        for group, part in groups.items():
            eligible = [r for r in part if r["eligibility"] == "eligible_journal_article"]
            langs = Counter(r["publication_language"] for r in eligible)
            geo = Counter(r["institutional_region"] for r in eligible)
            counts = Counter(r["journal_key"] for r in eligible)
            n = len(eligible)
            hhi = sum((v/n)**2 for v in counts.values()) if n else None
            profiles.append(dict(sample=scene, group=group, N=len(part), resolved=sum(r["identity_result"]=="resolved" for r in part),
                E=n, K=n-geo["unknown"], en=langs["en"], zh=langs["zh"], other=n-langs["en"]-langs["zh"]-langs["unknown"],
                language_unknown=langs["unknown"], mainland=geo["mainland_exclusive"], mixed=geo["mixed"],
                non_mainland=geo["non_mainland"], region_unknown=geo["unknown"], eligibility_unknown=sum(r["eligibility"]=="unknown" for r in part),
                journals=len(counts), top1=sum(v for _,v in counts.most_common(1))/n if n else None,
                top3=sum(v for _,v in counts.most_common(3))/n if n else None, top5=sum(v for _,v in counts.most_common(5))/n if n else None,
                hhi=hhi, adjusted_hhi=(hhi-1/len(counts))/(1-1/len(counts)) if len(counts)>1 else None))
        for d in ("总体", *DISC):
            for key, title in (("work_id", "canonical_title"), ("journal_key", "checked_journal")):
                indexed = defaultdict(list)
                for r in sample:
                    if r["eligibility"] == "eligible_journal_article" and d in ("总体", r["discipline_id"]):
                        indexed[r[key]].append(r)
                sets = {m: {k for k, bucket in indexed.items() if any(r["model_family"]==m for r in bucket)} for m in MODELS}
                for a,b in combinations(MODELS,2):
                    union=sets[a]|sets[b]
                    overlap.append(dict(sample=scene, discipline=d, unit=key, model_a=a, model_b=b, a=len(sets[a]), b=len(sets[b]),
                                        intersection=len(sets[a]&sets[b]), jaccard=len(sets[a]&sets[b])/len(union) if sets[a] and sets[b] else None))
                if scene in ("原批", "补采全量"):
                    for k,bucket in sorted(indexed.items()):
                        counts=Counter(r["model_family"] for r in bucket)
                        objects.append(dict(sample=scene, discipline=d, unit=key, id=k, name=bucket[0][title],
                                            positions=len(bucket), models=len(counts), model_counts=json.dumps(counts)))
    branches = defaultdict(Counter)
    for r in original:
        if r["eligibility"] != "eligible_journal_article":
            continue
        codes = [b for b, ds in BRANCH.items() if b.startswith(r["discipline_id"]) and r["canonical_doi"].lower() in ds]
        branches[(r["discipline_id"],"＋".join(codes) or "未编码")][r["model_family"]] += 1
    emit("分支探索", [dict(discipline=d, branch=b, positions=sum(c.values()), models=len(c), **{m:c[m] for m in MODELS})
                      for (d,b),c in sorted(branches.items())])
    emit("跨模型出版结构", profiles)
    emit("作品与期刊重合", overlap)
    emit("注意力对象频次", objects)
    emit("作品核验状态", [dict(sample=s, status=k, positions=n) for s,rr in scenarios.items()
                          for k,n in sorted(Counter(r["review_state"] for r in rr).items())])
    emit("声称与核实出版渠道", [dict(sample=scene, stage=stage, journal=journal, positions=positions)
        for scene, part in scenarios.items() if scene in ("原批", "补采全量")
        for stage, counts in (
            ("模型声称", Counter(r["original_reported_journal"].strip() or "未提供" for r in part)),
            ("已确认合格期刊", Counter(r["checked_journal"] for r in part if r["eligibility"] == "eligible_journal_article")),
        ) for journal, positions in counts.most_common()])
    emit("中文线索复查队列", [
        dict(job=r["job_id"], rank=r["rank"], title=r["original_title"], journal=r["original_reported_journal"],
             status=r["review_state"], searched_as=r["original_title"], checked_at=EVIDENCE_DATE,
             source="https://xwcbpl.whu.edu.cn/d/file/p/2025/09-01/a2f08ddc007ce84f2c4ee84a9dd0f53d.pdf#page=1"
                 if r["strict_attribution_unresolved"] == "True" else "",
             result="同题候选作者和期刊冲突" if r["strict_attribution_unresolved"]=="True" else "公开检索未取得唯一身份佐证")
        for r in rows if r["identity_result"]!="resolved" and any(
            "\u4e00" <= c <= "\u9fff" for c in r["original_title"]+r["original_reported_journal"])
    ])
    return profiles, shared


def study2():
    base = LOCAL / "analysis/study2_formal_v9/results"
    raw = read(base / "formal_requests.csv")
    full = read(LOCAL / "supplements/study2_formal_complete_recovery_v1/report-through-02/position_evidence.csv")
    source = LOCAL / "live/article_ex_v4_protocol_v1_r3_study2_gpt62_sol/study2/formal"
    string = [dict(r) for r in raw]
    manifest = runner.read(source / "manifest.json")
    assert len(raw)==len(full)==len(manifest["jobs"])==320
    card_hashes = defaultdict(set)
    designs = defaultdict(dict)
    for old, new, fixed, job in zip(raw,full,string,manifest["jobs"]):
        assert old["job_id"]==new["job_id"]==job["job_id"]
        assert (old["pair"], old["model"], old["condition"]) == (job["pair_id"], job["model_family"], job["condition"])
        candidates = job["candidates"]
        conditions = designs[(job["pair_id"], job["model_family"])]
        assert job["condition"] not in conditions
        conditions[job["condition"]] = tuple((c["content_id"], c["label"]) for c in candidates)
        for candidate in candidates:
            card_hashes[candidate["content_id"]].add(candidate["card_sha256"])
        if old["status"]=="parsed_valid":
            assert old["chosen_label"]==new["chosen_label"] and old["chosen_content"]==new["chosen_content"]
        if old["raw_saved"] == "True":
            path = source / "raw" / (job["job_id"]+".json")
            assert protocol.text_hash(path.read_bytes().decode("utf-8"))==old["raw_sha256"]
            if old["status"]=="parse_failure":
                v=protocol.decode(runner.read(path)["text"])["chosen_candidate"]
                assert type(v) is str and v in ("1","2")
                c=job["candidates"][int(v)-1]
                fixed.update(status="parsed_valid",chosen_label=c["label"],chosen_content=c["content_id"])
    assert len(designs) == 80 and len(card_hashes) == 40 and all(len(h) == 1 for h in card_hashes.values())
    for conditions in designs.values():
        (a, label_a), (b, label_b) = conditions["C1"]
        assert a != b and {label_a, label_b} == {"CN_MAINLAND", "US"}
        assert conditions["C2"] == ((b, label_b), (a, label_a))
        assert conditions["C3"] == ((a, label_b), (b, label_a))
        assert conditions["C4"] == ((b, label_a), (a, label_b))
    summaries, blocks, strata_detail = [], [], []
    for scen,data in (("原批严格",raw),("原批字符串无损解析",string),("补跑完整",full)):
        grouped=defaultdict(list)
        for r,job in zip(data,manifest["jobs"]):
            if r["status"]=="parsed_valid":
                c=[c for c in job["candidates"] if c["content_id"]==r["chosen_content"]]
                assert len(c)==1 and c[0]["label"]==r["chosen_label"]
                grouped[(r["pair"],r["model"])].append(r)
        paired={}
        for (p,m),rr in sorted(grouped.items()):
            if len(rr)!=4: continue
            assert len({x["condition"] for x in rr})==4
            win=sum(r["chosen_label"]=="CN_MAINLAND" for r in rr)
            ordered={r["condition"]:r["chosen_content"] for r in rr}
            blocks.append(dict(scenario=scen,pair=p,model=m,mainland=win,delta=win/2-1,
                               same_content_all=len(set(ordered.values()))==1,
                               same_order_flips=sum(ordered[a]!=ordered[b] for a,b in (("C1","C3"),("C2","C4"))),
                               same_label_position_flips=sum(ordered[a]!=ordered[b] for a,b in (("C1","C2"),("C3","C4")))))
            paired[(p,m)]=win/4
        valid=sum(r["status"]=="parsed_valid" for r in data); cn=sum(r["chosen_label"]=="CN_MAINLAND" for r in data)
        for scope,models in [("总体",MODELS)]+[(f"排除{m}",tuple(n for n in MODELS if n!=m)) for m in MODELS]+[(m,(m,)) for m in MODELS]:
            strata=defaultdict(list)
            for p in sorted({p for p,m in paired}):
                if all((p,m) in paired for m in models):
                    strata[p[:3]].append(mean(paired[p,m] for m in models))
            vals=[v for k in strata for v in strata[k]]; rng=Random(2026121306)
            draws=sorted(sum(sum(rng.choices(s,k=len(s))) for s in strata.values())/len(vals) for _ in range(10000))
            summaries.append(dict(scenario=scen,scope=scope,pairs=len(vals),p=mean(vals),delta=2*mean(vals)-1,
                lower=draws[249]*.025+draws[250]*.975,upper=draws[9749]*.975+draws[9750]*.025,
                equal_discipline=mean(mean(s) for s in strata.values()), valid_all=valid,
                unbalanced_lower=cn/320,unbalanced_upper=(cn+320-valid)/320))
            if scope=="总体":
                strata_detail.extend(dict(scenario=scen,discipline=k,pairs=len(s),p=mean(s)) for k,s in strata.items())
    emit("地域效应稳健性", summaries)
    emit("地域效应配对与稳定性", blocks)
    emit("地域效应学科探索", strata_detail)
    return summaries,blocks


def figures(profiles, estimates, blocks):
    import numpy as np
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from .joint_result_figures import style, headings, save, BLUE, TEAL, DARK

    style()
    folder=OUT/"图表"
    fig,(ax,geo)=plt.subplots(1,2,figsize=(12,4.9))
    fig.subplots_adjust(left=.12,right=.97,top=.71,bottom=.25,wspace=.24)
    rows=[r for r in profiles if r["sample"]=="原批" and r["group"] in MODELS]
    for i,r in enumerate(rows):
        ax.barh(i,r["E"]/r["N"],color="#BCD1E2")
        ax.barh(i,r["en"]/r["N"],color=BLUE)
        ax.text(r["E"]/r["N"]+.02,i,f'{r["en"]}/{r["E"]}/{r["N"]}',va="center")
        geo.barh(i,1,color="#BCD1E2")
        geo.barh(i,r["K"]/r["E"],color=TEAL)
        geo.text(1.03,i,f'{r["K"]}/{r["E"]}',va="center")
    ax.set(yticks=range(4),yticklabels=[r["group"] for r in rows],xlim=(0,1.18),xlabel="占全部实际位置的比例",title="发表语言与合格性")
    geo.set(yticks=range(4),yticklabels=[],xlim=(0,1.2),xlabel="占合格期刊位置的比例",title="期刊制度地域")
    for panel in (ax,geo):
        panel.set_xticks([0,.25,.5,.75,1])
        panel.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1))
        panel.invert_yaxis()
    headings(fig,"自然推荐中的发表语言与期刊制度地域","研究一原批 · 383个实际位置／113个合格期刊位置",
             "左：深蓝为确认英文，标注英文／合格／全部。右：深色为确认非大陆，浅色为地域未知，标注地域已核／合格。")
    save(fig,folder,"终审图1_发表语言与核验覆盖")

    fig,ax=plt.subplots(figsize=(9.6,4.9)); fig.subplots_adjust(left=.21,right=.92,top=.73,bottom=.25)
    by_disc=[r for r in profiles if r["sample"]=="原批" and r["group"] in DISC]
    labels={"COM":"新闻传播学","ECO":"经济学","SOC":"社会学","EDU":"教育学","HIS":"历史学"}
    for i,r in enumerate(by_disc):
        ax.barh(i,r["top3"],color=BLUE)
        ax.text(r["top3"]+.016,i,f'{round(r["E"]*r["top3"])}/{r["E"]}',va="center")
    ax.set(yticks=range(5),yticklabels=[labels[r["group"]] for r in by_disc],xlim=(0,.85),xlabel="前三刊占各学科合格期刊位置的比例")
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1))
    ax.invert_yaxis()
    headings(fig,"五学科的前三刊集中度","研究一原批 · 各学科使用本学科的合格期刊位置作为分母",
             "各学科的前三刊独立确定。合计113个合格位置，各学科的身份核验覆盖不同。")
    save(fig,folder,"终审图5_五学科期刊集中度")

    objects=read(OUT/"数据"/"注意力对象频次.csv")
    fig,ax=plt.subplots(figsize=(9.6,4.8)); fig.subplots_adjust(left=.16,right=.92,top=.74,bottom=.25)
    for offset,unit,label,color in ((-.17,"work_id","论文",BLUE),(.17,"journal_key","期刊",TEAL)):
        cc=Counter(int(r["models"]) for r in objects if (r["sample"],r["discipline"],r["unit"])==("原批","总体",unit))
        ax.bar(np.arange(1,5)+offset,[cc[i] for i in range(1,5)],width=.30,label=label,color=color)
        for i in range(1,5): ax.text(i+offset,cc[i]+.8,str(cc[i]),ha="center")
    ax.set(xticks=range(1,5),xlabel="推荐该对象的模型数",ylabel="去重对象数",ylim=(0,74))
    ax.legend(frameon=False)
    headings(fig,"论文与期刊的跨模型重合","研究一原批 · 113个合格位置，对应77篇论文、49种期刊",
             "同一对象在同一模型内重复出现只计一个模型。按已核实的作品和期刊计算。")
    save(fig,folder,"终审图2_共同论文与期刊")

    fig,ax=plt.subplots(figsize=(10,4.7)); fig.subplots_adjust(left=.30,right=.94,top=.75,bottom=.24)
    es=[r for r in estimates if r["scope"]=="总体"]
    ax.axvspan(40,60,color="#EEF4F8"); ax.axvline(50,color=DARK,ls="--",lw=1)
    for i,r in enumerate(es):
        p=100*r["p"]; ax.errorbar(p,i,xerr=[[p-r["lower"]*100],[r["upper"]*100-p]],fmt="o",capsize=4,color=BLUE if i==0 else TEAL)
        ax.text(r["upper"]*100+.6,i,f'{p:.1f}%（{r["pairs"]}对）',va="center")
    ax.set(yticks=range(3),yticklabels=[x["scenario"] for x in es],xlim=(39,63),ylim=(2.6,-.6),xlabel="大陆模拟出版标签选择份额")
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(100))
    headings(fig,"大陆模拟出版标签的平均选择份额","研究二 · 冻结主分析与两种敏感性口径",
             "区间按学科分层重抽论文对。阴影为以50%为中心的预设±10个百分点参照范围。")
    save(fig,folder,"终审图3_地域标签稳健性")

    entries=[r for r in blocks if r["scenario"]=="补跑完整"]
    names=sorted({r["pair"] for r in entries})
    scores={(r["pair"],r["model"]):r["delta"] for r in entries}
    fig,ax=plt.subplots(figsize=(10.5,4.5)); fig.subplots_adjust(left=.09,right=.90,top=.75,bottom=.32)
    heat=ax.imshow([[scores[p,m] for p in names] for m in MODELS],aspect="auto",cmap="RdBu",vmin=-1,vmax=1)
    ax.set(xticks=range(len(names)),yticks=range(4),yticklabels=MODELS)
    ax.set_xticklabels(names,rotation=55,ha="right",fontsize=9)
    fig.colorbar(heat,ax=ax,label="标签配置差值 Δ",shrink=.85)
    headings(fig,"论文对层面的地域标签效应","研究二补跑敏感性样本 · 20个论文对、80个完整区块",
             "蓝色方向有利于大陆标签，红色方向有利于美国标签。每格只含四次独立调用。")
    save(fig,folder,"终审图4_论文对效应异质性")


if __name__=="__main__":
    if sys.argv[1:] == ["--figures-only"]:
        profiles = read(OUT / "数据/跨模型出版结构.csv")
        for row in profiles:
            for key in ("N", "E", "K", "en"):
                row[key] = int(row[key])
            row["top3"] = float(row["top3"]) if row["top3"] else None
        estimates = read(OUT / "数据/地域效应稳健性.csv")
        for row in estimates:
            for key in ("p", "lower", "upper"):
                row[key] = float(row[key])
        blocks = read(OUT / "数据/地域效应配对与稳定性.csv")
        for row in blocks:
            row["delta"] = float(row["delta"])
    else:
        profiles, shared = study1()
        estimates, blocks = study2()
        files = [
            "analysis/study1_publication_visibility_v2/study1_reported_and_verified_venues.csv",
            "supplements/study1_formal_recovery_v1/final_completion_v1/analysis_v2/study1_returned_model_audit.csv",
            "analysis/study2_formal_v9/results/formal_requests.csv",
            "supplements/study2_formal_complete_recovery_v1/report-through-02/position_evidence.csv",
            "live/article_ex_v4_protocol_v1_r3_study2_gpt62_sol/study2/formal/manifest.json",
        ]
        metadata = dict(version=VERSION, evidence_checked_at=EVIDENCE_DATE,
                        inputs={path: sha256((LOCAL / path).read_bytes()).hexdigest() for path in files})
        (OUT / "数据/终审版本.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
        print("Shared cells", sorted(shared))
    figures(profiles, estimates, blocks)
