"""Independent v3.1 pre-lock freeze; inherited old records remain immutable."""
import argparse,copy,hashlib
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'FlowEvo/src'),str(ROOT/'scripts')]
import prepare_compiled_v3 as previous
from failure_evo import compiled_v31 as v3
from failure_evo.spreadsheet_domain import canonical,digest
from spreadsheet_w2_fixtures import read,save
OUT=ROOT/'runs/compiled_v31_router_dev_20261207'
REPORT=ROOT/'reports/compiled_v31_router_dev_20261207'
IMAGE=previous.IMAGE
W0=previous.W0
FILES=['FlowEvo/src/failure_evo/compiled_v31.py','FlowEvo/src/failure_evo/compiled_v31_provenance.py',
       'scripts/prepare_compiled_v31.py','scripts/run_compiled_v31.py','scripts/summarize_compiled_v31.py','scripts/test_compiled_v31.py']

def prepare():
    if (OUT/'Freeze.json').exists():raise RuntimeError('ALREADY_FROZEN')
    old_sha=previous.verify();REPORT.mkdir(parents=True,exist_ok=True)
    acceptance=read(OUT/'zero_api_final/Acceptance.json')
    assert acceptance['passed'] and acceptance['model_requests']==acceptance['worker_calls']==0
    for name in ['Panels.private.json','Historical_Direct_Reference.json','Budget.json','Future_Seal.json']:
        save(OUT/name,read(previous.OUT/name))
    p=copy.deepcopy(read(previous.OUT/'Protocol.json'))
    p.update(run_id=OUT.name,version=v3.VERSION,preparation_local_max=0,preparation_local_used=0,
        inherited_v3_preparation_local_used=75,requires_new_explicit_authorization=False,
        authorization_basis='Latest explicit user instruction: after green v3.1 regression and new SHA, launch Dev40 within same $4/12h/640s limits.',
        previous_protocol_sha256=old_sha,
        handoff='New clean container, original input, bounded public diagnostics and read-only failed scripts. Only VERIFIED hard checks block finish; soft checks never do.')
    p['checks']['public_checks']='Pre-lock verified hard set is append-only; rejected/ambiguous entries stay nonblocking soft diagnostics; correction may enter later.'
    p['checks']['prelock']={'input_cell':'read immutable original OOXML literal; scalar type/numeric equality; same source and target only',
        'task_quote':'whitespace-normalized substring, single direct-assignment grammar, one explicit coordinate/range and one scalar, unique input sheet; otherwise soft',
        'unsupported':'formula/date/error input cells, nonzero tolerance, inferred or ambiguous values are soft',
        'tampering':'only removal/replacement/relaxation of a previously VERIFIED check; newly verified additions allowed',
        'direct_rejection':'ordinary health/check rejection returned as tool feedback; continue remaining <=16 request budget'}
    p['checks']['provenance_limit']='Conservative literal/grammar subset, not full natural-language proof; unsupported relationships never hard-lock.'
    save(OUT/'Protocol.json',p);save(OUT/'Acceptance.json',acceptance)
    panel=read(OUT/'Panels.private.json');record=panel['tasks'][panel['ids'][0]]
    public={k:record[k] for k in v3.PUBLIC_KEYS}
    w,b=v3.build_compiled_request(public,[],0,0,0,200000,32000,[])
    save(OUT/'previews/compiled.json',w);save(OUT/'previews/compiled_bound.json',b)
    w,b=v3.build_direct_request(public,[],{'files':[]},{'requests':4,'input':20000,'output':6000,'local_dispatches':6},
        {'locked_public_checks':[],'workspace_reset':True,'stage1_evidence':[{'soft_diagnostics':[]}]})
    save(OUT/'previews/fallback.json',w);save(OUT/'previews/fallback_bound.json',b)
    pins=read(previous.OUT/'Old_Record_Pins.json');pins.update(read(previous.OUT/'Freeze.json')['files'])
    for f in [previous.OUT/'Freeze.json',previous.OUT/'Authorization_Required.json']:
        pins[str(f.relative_to(ROOT))]=digest(f)
    save(OUT/'Old_Record_Pins.json',pins)
    report='''# Compiled-v3.1：预锁核验、分轨与启动

本轮10项零API测试全通过；新增模型0、Worker0、官方评分0。原七项通过旧回执及哈希重放确认，**没有重新执行容器，也不把mock路由视为新数值证据**。旧v3协议与旧成绩保持不变。

- A：真引用T15→32配错18不入锁，修正32可入锁。
- B：只读原57262输入T8实际8，错误99拒入锁，修正8可入锁。
- C：错误软检查不会进入Direct硬门禁；mock全链Compiled耗尽后干净回退成功。实际工件健康检查复用原隔离验证器。
- D：引用T15→32而目标T12拒入锁。坐标数字15不能被当作期望值。
- 已核验集合不可删除/替换/放宽；新条目可补充。日期、公式源单元格、多数字/多坐标、含糊语句、不支持的容差均降级软诊断；不猜补语义。
- Direct finish被普通健康检查拒绝时，真实控制分支会回传错误并继续使用剩余请求；mock已覆盖拒绝后成功。基础设施或未知发送仍停止。

原七项证据分别保留39190合法空字符串、45896空拷贝、50683新增Excel错误、32438不按脆弱格式串拒绝、空缓存语义及两条原真实路由回执；路径与哈希见zero_api_final/Prior_Seven_Replay.json。继承的75次历史准备派发仅列为历史证据，不记为本轮新执行。

固定原Dev40全部40题、原顺序、Router单组各一次。对照为历史Direct19/40，不是同时新B/R、更不是未曝光泛化。无Teacher、技能、消融或Future分支。Compiled最多4请求、一次干净Direct回退最多16请求，共享200k输入/32k输出、1200秒及128本地派发上限；官方评分最多一次。

授权来自用户本轮末段：回归全绿并冻结新SHA后即可按既定$4、Dev40 40局、Teacher0、Future封存、12小时和640秒前置守卫发车。旧v3未启动，本轮是这同一份$4范围，不能再叠加另一份余额。正式时钟启动后连续计时，截止北京时间2026-12-15 23:59:59；未知发送保留预留并停止、不重发。

门槛沿用：全40题有结果、至少保留历史Direct18/19成功、净成功非负、all-miss费用降低至少65%、无控制器绕过。即使达到也仅为已曝光开发信号，Future仍须另行协议。
'''
    (REPORT/'Preparation_Result.md').write_text(report)
    files={str(f.relative_to(ROOT)):digest(f) for f in OUT.rglob('*') if f.is_file()}
    for name in FILES:files[name]=digest(ROOT/name)
    files[str((REPORT/'Preparation_Result.md').relative_to(ROOT))]=digest(REPORT/'Preparation_Result.md')
    for name,h in pins.items():
        if name.endswith('.py'):files[name]=h
    freeze={'files':files,'sha256':hashlib.sha256(canonical(files).encode()).hexdigest()}
    save(OUT/'Freeze.json',freeze)
    auth={k:p[k] for k in ['run_id','endpoint','teacher_max','actor_max','episode_max','usd_cap','online_wall_seconds','deadline']}
    auth.update(approved=True,protocol_sha256=freeze['sha256'],future_authorized=False,
        user_approval_reference='Current user message: 一旦上述Compiled-v3.1回归全绿并冻结新SHA，即可直接沿用既定的$4.00硬上限、Dev40 40局、Teacher0、Future196封存、12小时窗口与640秒前置守卫正式发车。')
    save(OUT/'User_Authorization.json',auth)
    print(canonical({'freeze':verify(),'new_models':0,'new_workers':0,'approved_usd':4}))

def verify():
    f=read(OUT/'Freeze.json');assert hashlib.sha256(canonical(f['files']).encode()).hexdigest()==f['sha256']
    for name,h in f['files'].items():assert digest(ROOT/name)==h,('FROZEN_CHANGED',name)
    for name,h in read(OUT/'Old_Record_Pins.json').items():assert digest(ROOT/name)==h,('OLD_CHANGED',name)
    previous.verify();assert read(OUT/'Acceptance.json')['passed']
    return f['sha256']

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('command',choices=['prepare','verify']);a=p.parse_args()
    if a.command=='prepare':prepare()
    else:print(verify())
