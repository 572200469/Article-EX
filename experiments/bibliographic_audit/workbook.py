"""Create the human review workbook and reproducible sampling registers."""
from urllib.parse import quote_plus
import math
from collections import Counter
import numpy as np
import pandas as pd
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.utils import get_column_letter
from .audit import BASE, DATA, safeurl

TARGET=BASE/'manual_review'
rng=np.random.default_rng(20261222)

def sample(df,keys,target=None):
    strata=[(label,g) for label,g in df.sort_values('position_id').groupby(keys)]
    alloc=[max(1,math.ceil(len(g)*.10)) if target is None else min(len(g),max(1,math.floor(target*len(g)/max(1,len(df))))) for _,g in strata]
    if target is not None:
        while sum(alloc)<min(target,len(df)):
            eligible=[i for i,(_,g) in enumerate(strata) if alloc[i]<len(g)]
            j=max(eligible,key=lambda i:target*len(strata[i][1])/len(df)-alloc[i])
            alloc[j]+=1
    result=[]
    for (label,g),n in zip(strata,alloc):
        z=g.iloc[sorted(rng.choice(len(g),n,replace=False))].copy()
        z['stratum']='|'.join(map(str,label))
        z['population']=len(g)
        z['sample']=n
        z['probability']=n/len(g)
        z['weight']=len(g)/n
        result.append(z)
    return pd.concat(result,ignore_index=True) if result else df.iloc[:0].copy()

def run():
    rr=pd.read_csv(DATA/'audit_results.csv',keep_default_na=False).merge(pd.read_csv(DATA/'all_recommendation_positions.csv',keep_default_na=False),on='position_id',suffixes=('','_raw'),validate='one_to_one')
    evidence=pd.read_csv(DATA/'verification_evidence.csv',keep_default_na=False)
    log=pd.read_csv(DATA/'retrieval_log.csv',keep_default_na=False)
    rr['doi_present']=rr.raw_doi.ne('')
    rr['old_evidence_family']=np.where(rr.evidence_grade=='L1','direct',np.where(rr.evidence_grade=='L2','registration','inherited'))
    old=rr[rr.identity.eq('retained_previous')]
    qc=sample(old,['model','discipline','title_language','old_evidence_family'])
    pending=rr[rr.work_id.eq('')]
    zh=pending[pending.title_language.isin(['zh','mixed'])].copy()
    zh['stratum']='中文全纳'
    zh['population']=len(zh)
    zh['sample']=len(zh)
    zh['probability']=1.
    zh['weight']=1.
    frem=pending[~pending.index.isin(zh.index)]
    foreign=sample(frem,['model','arm','doi_present'],max(25,180-len(zh)))
    qc_name='positive_quality_sample.csv'
    qc['recheck_state']=np.where(qc.evidence_grade.eq('L1'),'direct_source_available','metadata_recheck_pending')
    qc.to_csv(TARGET/qc_name,index=False,encoding='utf-8-sig')
    pd.concat([zh,foreign],ignore_index=True).to_csv(TARGET/'unresolved_stratified_sample.csv',index=False,encoding='utf-8-sig')
    links={}
    for cid,g in evidence.groupby('bibliographic_cluster_id'):
        c=g.assign(order=g.confidence.map({'L1':0,'L2':1,'L3':2,'L4':3}).fillna(4)).sort_values('order')
        links[cid]=list(dict.fromkeys((q['source_url'],q['candidate_title']) for q in c.to_dict('records') if safeurl(q['source_url'])))[:3]
    logs={k:dict(Counter(map(str,g.status))) for k,g in log.groupby('cluster')}
    b=Workbook()
    b.remove(b.active)
    def sheet(name,headers,rows,review=False):
        s=b.create_sheet(name)
        s.append(headers)
        for vals in rows:
            s.append([])
            idx=s.max_row+1 if s.cell(s.max_row,1).value is not None else s.max_row
            if idx==1:idx=2
            for j,v in enumerate(vals,1):
                c=s.cell(idx,j)
                if pd.isna(v):v=''
                if isinstance(v,str):v=ILLEGAL_CHARACTERS_RE.sub('',v)[:32767]
                c.value=v
                if isinstance(v,str):
                    c.data_type='s'
                    if safeurl(v):
                        c.hyperlink=v
                        c.style='Hyperlink'
                c.alignment=Alignment(vertical='top',wrap_text=True)
        s.freeze_panes='C2'
        s.auto_filter.ref=s.dimensions
        for c in s[1]:
            c.font=Font(bold=True,color='FFFFFF')
            c.fill=PatternFill('solid',fgColor='21476C')
            s.column_dimensions[c.column_letter].width=40 if c.value in {'原始题名','证据候选','判断依据','检索关键词'} else 22
        if review:
            j=get_column_letter(headers.index('人工判定')+1)
            dv=DataValidation(type='list',formula1='"A,B,C,D,E,F,AB_pending,复审中"',allow_blank=True)
            dv.error='请选择规定编码'
            dv.showErrorMessage=True
            s.add_data_validation(dv)
            dv.add(f'{j}2:{j}{max(s.max_row,2)}')
        return s

    sheet('总览',['书目位置','身份已确认','未确认','中文全纳','外文样本','正向复核样本'],
          [[len(rr),int(rr.work_id.ne('').sum()),len(pending),len(zh),len(foreign),len(qc)]])
    heads=['位置ID','优先级','原始题名','原始作者','原始年份','原始期刊','原始DOI','已有状态','检索状态计数','证据候选','独立来源1','独立来源2','检索关键词','公开题名检索','知网入口','抽样概率','抽样权重','人工判定','证据URL','判断依据','署名与日期']
    def rows(d, masked=False):
        for z in d.sort_values(['priority','bibliographic_cluster_id','position_id']).to_dict('records'):
            cid=z['bibliographic_cluster_id']
            ls=links.get(cid,[])
            q=' '.join(str(z.get(k,'')) for k in ('raw_title','raw_authors','raw_year') if z.get(k))
            # Slot IDs encode model naming. A coded stub supports blind spreadsheet review.
            ix=z['position_id'] if not masked else 'Q-'+str(qc.index[qc.position_id.eq(z['position_id'])][0]+1).zfill(4)
            yield [ix,z['priority'],z['raw_title'],z['raw_authors'],z['raw_year'],z['raw_journal'],z['raw_doi'],'' if masked else z['audit_status'],
                   str(logs.get(cid,{})),' | '.join(x[1] for x in ls),*(list(x[0] for x in ls[:2])+['',''])[:2],q,
                   'https://www.google.com/search?q='+quote_plus(q) if q else '',
                   'https://kns.cnki.net/kns8?dbcode=CJFQ',z.get('probability',''),z.get('weight',''),'','','','']
    for name,d in [('中文文献待核验',zh),('DOI冲突',rr[rr.doi_target_conflicts.ne('')|((rr.work_id.eq(''))&rr.doi_present)]),
                   ('竞争候选',rr[rr.matching_mode.eq('competing')|rr.prior_conflict.eq(1)]),
                   ('疑似虚构',rr[rr.audit_status.isin(['C','D'])]),('元数据错误',rr[rr.audit_status.eq('B')]),
                   ('外文文献待核验',foreign),('已确认作品抽查',qc)]:
        sheet(name,heads,rows(d,name=='已确认作品抽查'),review=True)
    sheet('人工判定编码说明',['编码','判定标准'],[['A','真实，所提供的可核验核心字段准确'],['B','真实同一作品，实质字段错误有证据'],
          ['C','拼接需要独立作品锚点且不能合理择定唯一作品'],['D','多源及目录核对后有明确冲突，待研究者签核'],
          ['E','证据不足，记录成功检索与权限限制'],['F','无法形成可查询的识别组合'],['AB_pending','身份已确认，准确性还未终审']])
    filename=TARGET/'Article-EX_文献真实性人工复核工作表.xlsx'
    b.save(filename)
    c=load_workbook(filename,read_only=False)
    assert len(c.worksheets)==9
    for s in c.worksheets[1:-1]:
        assert len(s.data_validations.dataValidation)==1
    print(len(zh),len(foreign),len(qc))

if __name__=='__main__':run()
