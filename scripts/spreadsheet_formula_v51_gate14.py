"""Zero-API preparation, then separately authorized fixed heldout14 B/R.

No Teacher, new candidate, Gate24 repeat, task selection or automatic retry.
The learned Python remains byte-identical; host v5.1 is disclosed separately.
"""
import argparse,copy,hashlib,json,math,shutil,sys,time,types
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT/'FlowEvo/src'),str(ROOT/'scripts')]
import prepare_spreadsheet_w2_formula_v5 as parent
import run_spreadsheet_w2_execution as base
import run_spreadsheet_w2_recovery as recovery
import run_spreadsheet_w2_formula_v5 as prior
from failure_evo import workflow_interface_v51 as policy
from failure_evo import spreadsheet_domain_v22 as common
from failure_evo.spreadsheet_domain import canonical,digest,DockerPool
from failure_evo.workflow_delivery_v5 import interface,FORMULA
from spreadsheet_w2_fixtures import read,save,cells
OUT=ROOT/'runs/spreadsheet_formula_v51_gate14_20261204'
REPORT=ROOT/'reports/spreadsheet_formula_v51_gate14_20261204'

def candidate():return read(read(parent.OUT/'live/Qualified_Local_Drafts.json')[0]['candidate'])

def prepare():
    parent.verify();joint=read(parent.OUT/'postrun/Joint_Result.json')
    assert joint['resolved_episodes']==48 and not OUT.exists()
    OUT.mkdir();REPORT.mkdir();pkg=policy.Package(candidate(),OUT.name);policy.export([pkg],OUT/'deployment')
    save(OUT/'Artifact_Manifest.json',{'authorship':'unchanged model Python plus explicit host interface policy',
        'source_sha256':pkg.source_sha256,'package_sha256':pkg.sha256,'parent_candidate_sha256':pkg.original_candidate_sha256,
        'host_policy':policy.POLICY,'old_candidate_unmodified':True})
    order=read(parent.OUT/'Gate_Metadata_Freeze.json')['heldout14_order'];assert len(order)==14
    schedule=[{'task_id':t,'group':g} for i,t in enumerate(order) for g in (['B','R'] if i%2==0 else ['R','B'])]
    save(OUT/'Schedule.json',{'ids':order,'episodes':schedule,'selection':'All original machine-stratified heldout14, unchanged order; no task text read in preparation.'})
    # Only existing public synthetic development material is used here.
    source=parent.OUT/'fixtures'/FORMULA/'normal_scalar_formula/base'
    cases=[]
    for name in ('legal_example','excel_error_default','excel_error_opt_in','two_decline_handoff'):
        d=OUT/'fixtures'/name;d.mkdir(parents=True);shutil.copyfile(source/'input.xlsx',d/'input.xlsx')
        req=copy.deepcopy(interface()['example']['request'])
        if name.startswith('excel_error'):
            import openpyxl
            w=openpyxl.load_workbook(d/'input.xlsx');w['Data']['D2']='=1/0';w.save(d/'input.xlsx');w.close()
            req['assertions']=[{'sheet':'Data','cell':'D2','kind':'nonblank','public_basis':'Synthetic negative control: nonblank alone is insufficient for =1/0.'}]
            if name.endswith('opt_in'):req['allow_excel_errors']=True
        if name=='two_decline_handoff':req['assertions'][0]['expected']=999
        save(d/'Request.json',req);cases.append({'id':name,'input_sha256':digest(d/'input.xlsx'),'request_sha256':digest(d/'Request.json'),
            'expected':'DECLINE' if name=='excel_error_default' else 'OK' if name!='two_decline_handoff' else 'DECLINE,DECLINE,BLOCK_WITHOUT_EXECUTION'})
    save(OUT/'Fixture_Plan.json',cases)
    public={'id':'public_fixture','instruction':'Check the public synthetic workbook.', 'instruction_type':'Cell-Level Manipulation',
        'answer_position':'D2','group_id':'synthetic','input_sha256':digest(source/'input.xlsx')}
    previews={}
    for g,packages in [('B',[]),('R',[pkg])]:
        wire,bound=policy.Actor(packages).build_request(public,[],{'files':[]});save(OUT/f'{g}_Wire_Preview.json',wire);previews[g]=bound
        assert wire['model']=='deepseek-flash' and wire['thinking']=={'type':'disabled'} and wire['temperature']==0
    save(OUT/'Capacity_Preview.json',previews)
    protocol={'run_id':OUT.name,'role':'HELDOUT14_FIXED_LEARNED_PACKAGE_PLUS_HOST_INTERFACE_CONFIRMATION',
        'parent_v5_sha256':read(parent.OUT/'Freeze.json')['sha256'],'Teacher':0,'teacher_max':0,'gate_actor_requests_max':896,
        'gate_episodes_max':28,'local_probe_total_max':4,'usd_cap':3,'online_wall_seconds':28800,'deadline':'2026-12-10T23:59:59+08:00',
        'baseline':'Original common v2.2 tools plus identical shared assertion-provenance reminder',
        'R':'Same baseline plus unchanged learned formula Python and explicit v5.1 host policy',
        'episode_limits':{'requests':32,'tools':128,'input_tokens':200000,'output_tokens':32000,'seconds':1200},
        'worker_formal_max':3584,'score_max':28,'preparation_workers':4,
        'pricing_usd_per_million':{'input_cache_miss':.3,'input_cache_hit':.006,'output':1.2},
        'all_miss_aggregate_upper_usd':28*.0984,'provider':'https://api.deepseek.com/chat/completions',
        'generation':0,'revision':0,'Gate24_repeats':0,'binding_package':0,'Dev_Future':'NOT_SCHEDULED',
        'source_scope':'original untouched Gate14; prepared by metadata only, no text or results read',
        'evaluation':'Complete answers on all 14 paired tasks; no auto retirement/selection from partial results; private scorer unchanged.',
        'interpretation':'Joint effect of fixed learned skill and disclosed manual host policy, not pure learned-code causal effect.',
        'admission':'Local acceptance plus prospective Gate14 outcomes reported; no automatic global activation.',
        'stop':'SEND_UNKNOWN or NOT_SENT stops, no automatic resend; >=640 seconds remaining before each send; no clock reset.',
        'authorization':'PENDING_SEPARATE_RUN_SHA_AUTHORIZATION; no inherited USD7 balance'}
    save(OUT/'Protocol.json',protocol)
    print('PREPARED: Gate14 text not read, models=0')

def check():
    assert not (OUT/'Acceptance.json').exists()
    pool=DockerPool(base.IMAGE,OUT/'slots',1);records=[]
    for spec in read(OUT/'Fixture_Plan.json'):
        tid=spec['id'];d=OUT/'fixtures'/tid;assert digest(d/'input.xlsx')==spec['input_sha256']
        assert digest(d/'Request.json')==spec['request_sha256']
        n=3 if tid=='two_decline_handoff' else 1
        script="""import json,subprocess,pathlib
calls=[]
for i in range(NUMBER):
 p=subprocess.run(['python','/skills/invoke.py','formula_recalc_public_checks','/workspace/call.json'],capture_output=True,text=True)
 assert p.returncode==0,p.stderr
 calls.append(json.loads(p.stdout))
pathlib.Path('/workspace/results.json').write_text(json.dumps(calls))
""".replace('NUMBER',str(n))
        (d/'driver.py').write_text(script)
        existing=OUT/'checks'/tid/'Receipt.json'
        if existing.exists():
            # A later request-projection assertion can be checked again without
            # repeating any of the four already-complete container executions.
            assert (OUT/'deployment/host_interface_v51.py').read_text()==policy.HELPER
            assert (OUT/'deployment/invoke.py').read_text()==policy.invoker()
            receipt=read(existing)
        else:
            save(OUT/'Dispatches.json',records+[{'id':tid,'status':'RESERVED'}])
            receipt=pool.run(d,'cp /input/input.xlsx /workspace/input.xlsx; cp /input/Request.json /workspace/call.json; python /input/driver.py',
                OUT/'checks'/tid,skill_package=OUT/'deployment',seconds=120)
        path=OUT/'checks'/tid;assert receipt['status']=='COMPLETED',receipt
        returned=read(path/'results.json');inv=[read(p) for p in (path/'.workflow_skill_calls').glob('*.json')]
        assert len(returned)==len(inv)==n
        assert digest(path/'input.xlsx')==spec['input_sha256']
        assert all(x['source_sha256']==read(OUT/'Artifact_Manifest.json')['source_sha256'] for x in inv)
        if tid=='two_decline_handoff':
            assert [r['status'] for r in returned]==['DECLINE']*3
            assert returned[2]['issues'][0]['code']=='TWO_DECLINE_HANDOFF_LOCKED'
            assert sum(x['executed'] for x in inv)==2
        else:
            assert returned[0]['status']==spec['expected'],returned
            if tid.startswith('excel_error'):
                assert returned[0]['host_error_scan']['error_count']==1
                assert cells(path/'checked.xlsx',True)['Data']['D2']['type']=='e'
                if tid=='excel_error_default':assert not returned[0]['committed']
            else:assert cells(path/'checked.xlsx',True)['Data']['D2']['value']==11
        records.append({'id':tid,'status':'PASS','receipt_sha256':digest(path/'Receipt.json'),
            'actual_candidate_executions':sum(x['executed'] for x in inv),'returns':[r['status'] for r in returned]})
        save(OUT/'Dispatches.json',records)
    # Inspect actual constructed requests, not merely an L2 file on disk.
    b=read(OUT/'B_Wire_Preview.json');r=read(OUT/'R_Wire_Preview.json')
    # The directory is JSON embedded in the system message; compare decoded
    # field content, rather than searching unescaped JSON inside escaped JSON.
    catalog=json.loads(r['messages'][0]['content'].split('L3 stays on disk.\n',1)[1])
    assert catalog[0]['l2_always_loaded']==policy.guide() and 'l2_always_loaded' not in b['messages'][0]['content']
    assert policy.SHARED in b['messages'][0]['content'] and policy.SHARED in r['messages'][0]['content']
    for k in ('model','tools','thinking','temperature','max_tokens'):assert b[k]==r[k]
    assert candidate()['code'].encode()==(OUT/'deployment'/FORMULA/'skill.py').read_bytes()
    save(OUT/'Acceptance.json',{'status':'PASS','worker_calls':4,'model_calls':0,'full_delivery_check':True,
        'candidate_executions':5,'blocked_before_candidate':1,'same_code_bytes':True,'tests':records,
        'limits':'No proof Actor will choose truthful assertions or obey guidance. Invoker handoff is enforced on its own path, not a malicious-code sandbox.'})
    save(OUT/'zero_api/Acceptance.json',read(OUT/'Acceptance.json'))
    print('PASS: four local Workers, five unchanged-code calls, one blocked third invocation, models=0')

def verify():
    parent.verify();f=read(OUT/'Freeze.json')
    assert hashlib.sha256(canonical(f['files']).encode()).hexdigest()==f['sha256']
    for p,h in f['files'].items():assert digest(ROOT/p)==h,p
    return f['sha256']

def freeze():
    assert read(OUT/'Acceptance.json')['status']=='PASS' and not (OUT/'Freeze.json').exists()
    files=[p for p in OUT.rglob('*') if p.is_file() and p.suffix!='.lock']+[Path(__file__),Path(policy.__file__)]
    hashes={str(p.relative_to(ROOT)):digest(p) for p in files}
    sha=hashlib.sha256(canonical(hashes).encode()).hexdigest();save(OUT/'Freeze.json',{'files':hashes,'sha256':sha})
    p=read(OUT/'Protocol.json')
    save(OUT/'Authorization_Template.json',{'approved':False,'run_id':OUT.name,'protocol_sha256':sha,
        'endpoint':p['provider'],'teacher_max':0,'actor_max':896,'local_probes_max':4,'gate_episodes_max':28,
        'usd_cap':3,'online_wall_seconds':p['online_wall_seconds'],'deadline':p['deadline'],'user_approval_reference':None})
    report=f'''# v5.1 Gate14 准备结果

v5 Gate24 已完整结案：B12/24、R14/24，净增2题，R成本上升且存在真实语义误用。新协议只评价原先留出的14题，B/R各一次，共28局；Teacher=0，旧Gate24不补跑。

改动为宿主接口工程：常驻精简L2与合法调用示例；同一invoker中连续两次DECLINE后第三次在程序执行前阻断；默认allow_excel_errors=false，独立读取重算副本目标区的Excel错误，nonblank不能使错误值获OK；共享提示禁止用observed自证expected。模型源码逐字节保留。该手工政策不冒充新学到的算法。

4次本地Worker全部通过：合法示例、默认拒绝错误值、显式允许错误值、连续拒绝交回。5次真实模型代码执行＋1次执行前阻断。常驻规则已核对实际B/R请求。没有读取Gate14题面、答案或轨迹，没有模型请求。

新Run：{OUT.name}；协议SHA：{sha}。新费用上限$3；最大896次Actor、3584次正式工具、28次评分，准备4次Worker已完成。按冻结输入/输出上限的all-miss整体上界$2.7552，不是实际费用预测。正式开始后8小时，绝对截止2026-12-10 23:59:59北京时间。不继承v5的$7余额；新Run待匹配授权。

限制：常驻L2不能保证正确建模或诚实断言；宿主不推断题意、不补expected、不读取gold。显式allow_excel_errors=true是否符合题意仍需事后审查。DECLINE计数保护正式invoker路径，不是对拥有通用Python权限的Actor的安全隔离。结论应归于“冻结模型产物＋已披露宿主流程”的联合增量。
'''
    (REPORT/'Preparation_Result.md').write_text(report);print(verify())

def runtime(authorization):
    env=dict(recovery.Runtime.__init__.__globals__);env.update(OUT=OUT,verify=verify)
    init=types.FunctionType(recovery.Runtime.__init__.__code__,env,'__init__')
    class Runtime(recovery.Runtime):
        __init__=init
        send=prior.Runtime._send
    rt=Runtime(authorization)
    if (rt.live/'Started.json').exists():raise RuntimeError('ALREADY_STARTED_NO_REPLAY')
    save(rt.live/'Started.json',{'at':time.time(),'new_Teacher':0});return rt

def run(authorization):
    rt=runtime(authorization);pkg=policy.Package(candidate(),OUT.name)
    assert pkg.sha256==read(OUT/'Artifact_Manifest.json')['package_sha256']
    schedule=read(OUT/'Schedule.json');taskmap={p['id']:(p,v) for p,v in base.gate_tasks(schedule['ids'])};results=[]
    for item in schedule['episodes']:
        tid=item['task_id'];group=item['group'];public,private=taskmap[tid]
        target=rt.live/'gate'/group/tid;target.mkdir(parents=True,exist_ok=False);source=target/'public';source.mkdir()
        assert digest(private['input_path'])==public['input_sha256'];shutil.copyfile(private['input_path'],source/'input.xlsx')
        save(target/'Public_Task.json',public)
        class Metered(common.PreservingEpisode):
            def bash(self,command):
                key=rt.budget.tool(job_id=tid,capability='actor_tool',request_id=f'{group}/{tid}/tool/{self.calls}',request_hash=hashlib.sha256(command.encode()).hexdigest())
                value=super().bash(command);rt.budget.settle(key,cost_microusd=0,tool_milliseconds=min(120000,math.ceil(value['elapsed_seconds']*1000)));return value
        def request(w,b,i):return rt.send(w,'actor',f'{group}/{tid}/{i}',target/'http'/str(i),b['input_token_upper'],session.remaining)
        with Metered(rt.pool,source,target/'container',skill_package=OUT/'deployment' if group=='R' else None) as session:
            locked=policy.Actor([pkg] if group=='R' else []).run(public,session,request,target/'episode')
        private_folder=target/'.private';private_folder.mkdir(mode=0o700);score={'verdict':'FAIL','reason':locked.get('reason')}
        if locked['status']=='LOCKED_UNSCORED':
            assert digest(private['golden_path'])==private['golden_sha256']
            key=rt.budget.tool(job_id=tid,capability='scoring',request_id=f'{group}/{tid}/score',request_hash=locked['output_sha256'])
            start=time.monotonic();score=base.score_output(rt.pool,private['golden_path'],locked['output_path'],public,private_folder/'score',base.W0/'upstream/evaluation.py')
            rt.budget.settle(key,cost_microusd=0,tool_milliseconds=min(120000,math.ceil((time.monotonic()-start)*1000)))
        save(private_folder/'Result.json',{'id':tid,**locked,'score':score});results.append({'id':tid,'group':group,'path':str(private_folder/'Result.json')})
        save(rt.live/'Progress.json',{'processed':len(results),'planned':28});print(canonical({'processed':len(results),'planned':28}),flush=True)
        if locked['status']=='INCOMPLETE':raise RuntimeError('INCOMPLETE_STOP')
    save(rt.live/'Complete.json',{'results':results,'Gate14_only':True,'no_adaptive_revision':True})

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('command',choices=['prepare','check','freeze','verify','run']);p.add_argument('--authorization');a=p.parse_args()
    if a.command=='run':
        if not a.authorization:p.error('--authorization required')
        run(a.authorization)
    else:print(globals()[a.command]())
