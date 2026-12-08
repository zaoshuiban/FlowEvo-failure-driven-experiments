"""Phase1 offline only. No live entry point, no Worker or scorer."""
import sys,json,hashlib,collections,copy,tempfile
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'FlowEvo/src'))
from failure_evo.workflow_memory_v1 import Memory,metadata,canonical,sha
from failure_evo import compiled_v31 as core
from failure_evo.compiled_v31_provenance import VerifiedCheckLock
OUT=ROOT/'runs/flowevo_memory_v1_phase1_20261208';REPORT=ROOT/'reports/flowevo_memory_v1_phase1_20261208'
def read(p):return json.loads(p.read_text())
def save(p,x):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n')
def main():
    if (OUT/'Selection_Freeze.json').exists():raise RuntimeError('ALREADY_PREVIEWED_NO_THRESHOLD_RETUNING')
    cards=read(OUT/'Cards.json');mem=Memory(OUT/'Cards.json',ROOT/cards['tokenizer_path'])
    pins=read(ROOT/'runs/compiled_v31_router_dev_20261207/Freeze.json')['files'];code={n:h for n,h in pins.items() if n.endswith('.py')}
    for n,h in code.items():assert sha((ROOT/n).read_bytes())==h,n
    # Freeze rule/card/module identities BEFORE reading any Dev public feature.
    frozen={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in [OUT/'Cards.json',OUT/'Public_Whitelist.json',Path(sys.modules[Memory.__module__].__file__),Path(__file__)]}
    save(OUT/'Selection_Freeze.json',{'files':frozen,'sha256':sha(canonical(frozen).encode()),'selection':'Before first Dev feature preview; no retuning','core_pins':code})
    tests=[]
    meta={'max_nonempty_row':10,'max_nonempty_column':4,'sheet_count':1,'formula_count':0,'merged_cells':False}
    selections=[mem.select('Make the title bold.',meta),mem.select('Transpose this table.',meta),mem.select('Find the maximum for previous dates using a formula.',meta)]
    assert [len(s['card_ids']) for s in selections]==[0,1,2];assert selections[0]['text']=='';tests.append('0/1/2 cards and exact zero bytes/tokens for no feature hit')
    public={'id':'mock','instruction':'Transpose this table.','instruction_type':'Cell-Level Manipulation','answer_position':'A1','group_id':'mock','input_sha256':'mock'}
    w,b=core.build_compiled_request(public,[],0,0,0,200000,32000,[])
    for sel in selections:
        wb,bb,ab=mem.wrap(w,b,sel,'B',200000,32000);wr,br,ar=mem.wrap(w,b,sel,'R',200000,32000)
        assert wb==w and wr['tools']==w['tools'];before=w['messages'][0]['content'];assert wr['messages'][0]['content']==before+sel['text']
        assert wr['messages'][1:]==w['messages'][1:];assert ar['serialized_wire_tokens']==mem.count(canonical(wr));assert br['input_token_upper']==len(canonical(wr).encode())+256
        if not sel['text']:assert canonical(wr)==canonical(wb) and br==bb
    tests.append('B/R same core/schema/examples; actual serialized wire tokenizer and byte reservation; no-hit wire identical')
    valid={'kind':'workflow','plan':{'output_file':'/workspace/output.xlsx'},'script':'pass','public_checks':[]}
    for sel in selections:
        assert core.normalize_delivery(copy.deepcopy(valid),0,VerifiedCheckLock('',{}))[0]['public_checks']==[]
        for v,index,code_expected in [({**valid,'plan':'text'},0,'PLAN_TYPE'),({**valid,'kind':'probe'},1,'PROBE_ONLY_FIRST')]:
            try:core.normalize_delivery(v,index,VerifiedCheckLock('',{}));raise AssertionError('accepted invalid')
            except core.v2.DeliveryError as e:assert e.detail['error_code']==code_expected
    tests.append('Identical mock deliveries retain acceptance and exact original PLAN_TYPE/PROBE_ONLY_FIRST rejection; no synthetic hard checks')
    try:mem.wrap(w,b,selections[2],'R',len(canonical(w).encode())+256,32000);raise AssertionError('oversize accepted')
    except core.EpisodeLimit:pass
    tests.append('Post-injection capacity enforced before send')
    with tempfile.TemporaryDirectory() as tmp:
        seen=[]
        def mock(w,b,i,stage):seen.append((w,b.copy()));return {'usage':{'prompt_tokens':20,'completion_tokens':10}}
        fn=mem.bind(mock,selections[2],'R',tmp+'/wire');bound=copy.deepcopy(b);fn(w,bound,0,'compiled');assert bound['input_token_upper']==seen[0][1]['input_token_upper']>b['input_token_upper'];assert read(Path(tmp)/'wire/0_Actual_Wire.json')==seen[0][0]
    tests.append('Frozen callback sees updated reservation bound; actual R wire and capacity durable before mock send')
    # Trigger drop with synthetic long cards, retaining the same limit and priority algorithm.
    trial=copy.deepcopy(mem.bundle)
    for c in mem.bundle['cards']:c['text']=' '.join(['word']*119)
    dropped=mem.select('maximum previous formula',meta);assert dropped['dropped'] and dropped['tokens']<=350 and len(dropped['card_ids'])==1
    mem.bundle=trial;tests.append('Over-cap drops whole lowest-priority card; no sentence truncation')
    # Complete frozen router mock; no processes or mathematical execution.
    fixture=ROOT/'runs/spreadsheet_learn96_v22_20261202/public/44913'
    class Session:
        def __init__(self,*a,**kw):pass
        def __enter__(self):return self
        def __exit__(self,*a):pass
        def execute_workflow(self,*a):return {'exit_code':0},{'fresh':True,'script_exit_code':0,'cleared_before_execution':True}
        def artifact(self,*a):return fixture/'input.xlsx'
    class Guard:
        def __init__(self,*a):pass
        def check(self,c,checks):assert checks==[];return {'status':'PASS','evidence_path':'mock_only'}
    class Pool:image='not_used'
    for arm in ['B','R']:
        def send(w,b,i,stage):return {'choices':[{'finish_reason':'tool_calls','message':{'role':'assistant','content':None,'tool_calls':[{'id':'x','function':{'name':'deliver_workflow','arguments':canonical(valid)}}]}}],'usage':{'prompt_tokens':20,'completion_tokens':10}}
        with patch.object(core.v2,'CompiledEpisode',Session),patch.object(core,'GuardService',Guard):
            res=core.run_router(public,fixture,Pool(),mem.bind(send,selections[2],arm,OUT/f'mock/{arm}/wire'),OUT/f'mock/{arm}/router')
        assert res['status']=='LOCKED_UNSCORED' and res['requests']==1 and not res['verified_locked_checks']
    tests.append('Same frozen run_router invoked for B/R with mock response/session/checker; no Worker, no scorer, no public-check contamination')
    # Now perform the one-time static Dev preview, solely public input and public task.
    old=ROOT/'runs/compiled_v31_router_dev_20261207/live/episodes';ids=[p.name for p in old.iterdir() if (p/'Public_Task.json').exists()];assert len(ids)==40
    distribution=[]
    for tid in sorted(ids):
        pub=read(old/tid/'Public_Task.json');inp=old/tid/'public/input.xlsx';sel=mem.select(pub['instruction'],metadata(inp));save(OUT/'dev_static'/tid/'Retrieval_Audit.json',sel)
        wire,bound=core.build_compiled_request(pub,[],0,0,0,200000,32000,[])
        for arm in ['B','R']:
            aw,ab,aa=mem.wrap(wire,bound,sel,arm,200000,32000);save(OUT/'dev_static'/tid/f'{arm}_Capacity.json',aa)
        distribution.append({'id':tid,'input_sha256':sha(inp.read_bytes()),'public_task_sha256':sha((old/tid/'Public_Task.json').read_bytes()),'cards':sel['card_ids'],'dual':sel['dual'],'tokens':sel['tokens'],'bytes':sel['bytes']})
    save(OUT/'Static_Hits.json',{'rows':distribution,'card_count_distribution':dict(collections.Counter(len(x['cards']) for x in distribution)),'zero_injection':sum(x['bytes']==0 for x in distribution),'dual_only':sum(x['dual'] and not x['cards'] for x in distribution),'dual_count':sum(x['dual'] for x in distribution),'max_tokens':max(x['tokens'] for x in distribution),'per_card':dict(collections.Counter(c for x in distribution for c in x['cards']))})
    for n,h in code.items():assert sha((ROOT/n).read_bytes())==h
    save(OUT/'Acceptance.json',{'passed':True,'tests':tests,'model':0,'teacher':0,'worker':0,'official_scoring':0,'core_unchanged':True,'future_reads':0,'limitations':['Mock validates plumbing, NOT live format compliance probability.','Local tokenizer wire count is not exact provider native-tool framing or invoice usage.'],'status':'AWAITING_PHASE2_APPROVAL'})
    print(canonical(read(OUT/'Static_Hits.json')|{'rows':'omitted'}))
if __name__=='__main__':
    with patch('subprocess.run',side_effect=AssertionError('NO_WORKER')),patch('socket.socket.connect',side_effect=AssertionError('NO_NETWORK')):main()
