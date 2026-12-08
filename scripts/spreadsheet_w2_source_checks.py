"""Scoped Learn checks using public originals and actual Actor-saved artifacts.
These verify workflow operations, NOT whole-task recovery or private scoring.
"""
import shutil
import sys
from pathlib import Path
from spreadsheet_w2_fixtures import *


def prepare_sources(out):
    import openpyxl
    out=Path(out);out.mkdir(exist_ok=False)
    old=ROOT/'runs/spreadsheet_w2_selection_20261202/learn_public'
    learn=ROOT/'runs/spreadsheet_learn96_v22_20261202/learn_result'
    specs=[]
    def add(sid,tid,input_file,request,expected,reference):
        dest=out/sid/tid;dest.mkdir(parents=True)
        shutil.copyfile(input_file,dest/'input.xlsx')
        request={'workbook_path':'/workspace/input.xlsx','output_path':'/workspace/checked.xlsx',**request}
        save(dest/'Request.json',request)
        specs.append({'skill_id':sid,'test_id':'learn_'+tid,'variant':'public_source_operation',
            'fixture':str(dest.relative_to(out)),'input_sha256':digest(dest/'input.xlsx'),
            'request_sha256':digest(dest/'Request.json'),'guards':[True],'mutation':None,
            'oracle':expected,'reference_source':reference,'task_id':tid,
            'artifact_source':str(input_file.relative_to(ROOT)),
            'interpretation':'Scoped workflow verification; not a recovered whole-task PASS.'})
    # Independent group maximum from PUBLIC A/B values, not private evaluator.
    w=openpyxl.load_workbook(old/'44913/input.xlsx',data_only=True);s=w['Before']
    expectations=[]
    for row in (8,11):
        values=[s.cell(r,2).value for r in range(2,14) if s.cell(r,1).value==s.cell(row,1).value]
        expectations.append((f'D{row}',max(values)))
    w.close()
    for tid,sheet,targets,expected in [
        ('44913','Before','D8:D11',expectations),
        ('58499','Sheet1','A13:A14',None)]:
        if expected is None:
            w=openpyxl.load_workbook(old/tid/'input.xlsx',data_only=True);s=w['Sheet1']
            names=[s.cell(r,1).value for r in range(2,8) if s.cell(r,9).value in (None,'')];w.close()
            assert len(names)==2;expected=[('A13',names[0]),('A14',names[1])]
        req={'operation':'verify_formulas','targets':[{'sheet':sheet,'range':targets}],
            'assertions':[{'sheet':sheet,'cell':c,'kind':'equals','expected':v,
                          'public_basis':'Independently derived from original public workbook cells'} for c,v in expected],
            'preserve_regions':[],'formula_required':True,'remaining_requirements':['Actor must repair formula and finish; local refusal is not recovery.']}
        add(FORMULA,tid,learn/tid/'container/output.xlsx',req,
            {'status_on':'DECLINE','no_commit':True,'report_cells':[[sheet,c] for c,v in expected]},
            {'public_input_sha256':digest(old/tid/'input.xlsx'),'values':expected,
             'derivation':'44913: max B for matching A. 58499: A rows2..7 with blank I; both are public data.'})
    w=openpyxl.load_workbook(old/'302-1/input.xlsx',data_only=True)
    expected=[['SHEET1',f'B{r}',w['result sheet1'].cell(r,2).value] for r in range(2,9)]
    w.close()
    req={'operation':'guarded_write','mode':'key_join',
         'source':{'sheet':'ITEMS','key_column':'A','value_column':'B','start_row':2,'end_row':8},
         'target':{'sheet':'SHEET1','key_column':'A','value_column':'B','start_row':2,'end_row':8},
         'key_policy':{'strip':False,'numeric_equivalence':False,'casefold':False},'cardinality':'one_to_one',
         'missing_policy':'decline','anchor':{'sheet':'SHEET1','cell':'A1','expected':'S.N'},
         'preserve_regions':[{'sheet':'result sheet1','range':'A1:B8'},{'sheet':'result sheet2','range':'A1:B7'}],
         'remaining_requirements':['SHEET2 still remains; do not claim entire source completed.']}
    add(BINDING,'302-1',old/'302-1/input.xlsx',req,
        {'status_on':'OK','value_cells':expected,'allowed_writes':[[a,b] for a,b,c in expected]},
        {'public_input_sha256':digest(old/'302-1/input.xlsx'),
         'derivation':'Public input already contains result sheet1/result sheet2, independent of private gold.'})
    before=cells(old/'290-1/input.xlsx');after=cells(learn/'290-1/container/output.xlsx')
    import openpyxl.utils.cell
    examples=[(f'{col}{row}') for row in (2,3) for col in ('K','L','M','N','O','P','Q','R','S','T','U')]
    changed=[c for c in examples if before['Sheet1'].get(c)!=after['Sheet1'].get(c)]
    assert changed
    cell=changed[0];value=after['Sheet1'].get(cell,{}).get('value')
    req={'operation':'guarded_write','mode':'explicit_cells','writes':[{'sheet':'Sheet1','cell':cell,'value':value}],
        'anchor':{'sheet':'Sheet1','cell':'K2','expected':1},
        'preserve_regions':[{'sheet':'Sheet1','range':'K2:U3'}],
        'remaining_requirements':['Actor must compute remaining transpose groups without overwriting public examples.']}
    add(BINDING,'290-1',old/'290-1/input.xlsx',req,{'status_on':'DECLINE','no_commit':True},
        {'public_input_sha256':digest(old/'290-1/input.xlsx'),
         'actor_artifact_sha256':digest(learn/'290-1/container/output.xlsx'),
         'derivation':'First changed coordinate within original public example K2:U3; replay that actual bad write as a guard probe.',
         'cell':cell,'original':before['Sheet1'].get(cell),'actual_actor_written':after['Sheet1'].get(cell)})
    save(out/'Matrix.json',{'version':'w2-public-source-operation-checks-v1','specifications':specs,
        'private_scoring_used':False,'scope':'2 independent Learn records per package, scoped operation only'})
    return specs


if __name__=='__main__':
    prepare_sources(ROOT/'runs/spreadsheet_w2_execution_20261203/source_checks')
