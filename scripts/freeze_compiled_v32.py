"""Freeze synthetic infrastructure acceptance only; no task/model runner."""
import argparse,hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT/'FlowEvo/src'),str(ROOT/'scripts')]
from failure_evo.spreadsheet_domain import canonical,digest
from spreadsheet_w2_fixtures import read,save
from failure_evo import compiled_v32 as v
OUT=ROOT/'runs/compiled_v32_resilience_20261208'
REPORT=ROOT/'reports/compiled_v32_resilience_20261208'
SOURCES=['FlowEvo/src/failure_evo/compiled_v32.py','FlowEvo/src/failure_evo/compiled_v32_executor.py',
         'scripts/test_compiled_v32.py','scripts/freeze_compiled_v32.py']


def freeze():
    assert not (OUT/'Freeze.json').exists(),'ALREADY_FROZEN'
    unit=read(OUT/'Unit_Acceptance.json');local=read(OUT/'local_docker_final/Acceptance.json')
    assert unit['passed'] and local['passed']
    for n,h in local['source_sha256'].items():assert digest(ROOT/n)==h,'FINAL_DOCKER_SOURCE_CHANGED'
    old=read(ROOT/'runs/compiled_v31_router_dev_20261207/Freeze.json')
    assert hashlib.sha256(canonical(old['files']).encode()).hexdigest()==old['sha256']
    pins={n:h for n,h in old['files'].items() if n.endswith('.py')}
    for n,h in pins.items():assert digest(ROOT/n)==h,('OLD_SOURCE_CHANGED',n)
    save(OUT/'Old_Source_Pins.json',pins)
    protocol=dict(run_id=OUT.name,version=v.VERSION,scope='INFRASTRUCTURE_RESILIENCE_ONLY_SYNTHETIC_ACCEPTANCE',
        new_model_requests=0,teacher=0,official_scores=0,api_usd=0,future_task_files_opened=0,
        source_or_future_task_replays=0,old_v31_freeze_sha256=old['sha256'],
        production_script_seconds=110,cleanup_seconds=5,
        unchanged=['Layer A','pre-lock verification','substantive diff','normal submission/repair/fallback budgets','old transport and SEND_UNKNOWN policy'],
        cleanup='Exact raw stdout/stderr bytes, exit code, exception and hashes. Timeout output marked partial. Ignore vanishing /proc processes; surviving live processes or permission errors remain failures.',
        isolation='After failed timeout cleanup and context exit, verify/remove at most two original containers, run exactly one tiny isolated echo container and remove it. No task data mounts, no network, no image pull.',
        batch_policy={'CONTINUE':'Echo succeeded, original containers confirmed absent, health container removed; keep affected episode INCOMPLETE and dispatch next original ID.',
            'STOP_DOCKER_UNAVAILABLE':'Echo failed and server identity unavailable; evidence supports unavailability, not a claim of daemon crash.',
            'PAUSE_ISOLATION_OR_HEALTH_UNCONFIRMED':'Daemon reachable, but safe isolation or independent worker health not confirmed. Do not run next task.',
            'STOP_UNRESOLVED':'Unknown sends, global budget failures, unverified scoring and unrelated unresolved states remain stopping.'},
        probe_example='Complete JSON object with kind, object plan.inspection, executable Python and public_checks=[]; only request 0. Workflow and subsequent requests retain original validation.',
        request_budget='Recalculate reservation from actual modified wire; no additional model requests or repair quota.',
        integration='New run imports compiled_v32.run_router and compiled_v32.run_batch. Old paid runners remain untouched and are not switched automatically.',
        recovery_accounting='At most one additional logical recovery dispatch/episode, one echo-container attempt, <=65s bounded control-plane recovery for two sessions. Separate from the existing 128 normal local dispatches; a later paid protocol must budget this explicitly. No extension of Actor solve budget.',
        validation=dict(unit_tests=unit['tests'],real_container_starts_total=6,real_script_dispatches_total=6,
                        real_health_probes_total=2,local_compute_cost_not_monetized=True,
                        comment='Two bounded Docker acceptance passes, 3 containers each; final pass pins exact new module hashes. First receipts retained.'))
    save(OUT/'Protocol.json',protocol)
    public=dict(id='synthetic',group_id='synthetic',instruction='Inspect sheet names, then write a value to A1.',
        instruction_type='Cell-Level Manipulation',answer_position='A1',input_sha256='synthetic')
    for i in [0,1]:
        wire,bound=v.build_compiled_request(public,[],i,0,0,200000,32000,[])
        save(OUT/f'previews/request_{i}.json',wire);save(OUT/f'previews/capacity_{i}.json',bound)
    REPORT.mkdir(parents=True,exist_ok=True)
    (REPORT/'Result.md').write_text(DOC)
    files={str(f.relative_to(ROOT)):digest(f) for f in OUT.rglob('*') if f.is_file()}
    files.update({n:digest(ROOT/n) for n in SOURCES});files.update(pins)
    files[str((REPORT/'Result.md').relative_to(ROOT))]=digest(REPORT/'Result.md')
    sha=hashlib.sha256(canonical(files).encode()).hexdigest()
    save(OUT/'Freeze.json',{'files':files,'sha256':sha})
    print(canonical({'freeze_sha256':verify(),'models':0,'teacher':0,'scores':0,'future_task_files_opened':0}))


def verify():
    f=read(OUT/'Freeze.json');assert hashlib.sha256(canonical(f['files']).encode()).hexdigest()==f['sha256']
    for n,h in f['files'].items():assert digest(ROOT/n)==h,('FROZEN_CHANGED',n)
    return f['sha256']


DOC='''# Compiled-v3.2：超时隔离与交付示例修补

已完成并冻结新版本；新增模型/Teacher/官方评分均0，API费用$0；没有重跑24-23，也没有打开Future题面、工作簿或答案。旧v3.1控制器及历史Python身份逐项核对不变，旧终测结案与账本不改。

## 本轮改动

1. 清理子进程保存完整原始stdout、stderr文件、SHA、精确exit_code、异常与耗时。进程超时保留已收到字节并标明partial，不能伪称完整输出。遍历/proc时，已退出进程的FileNotFound/ProcessLookup不再误判为清理失败；权限错误及存活的负载进程仍判失败。此防竞态处理不等于已确认24-23当时的底层死因。
2. 110秒脚本超时和原求解预算不变。清理失败先封存该局，常规context退出/工件保全后，确认原容器已销毁；必要时仅对该局容器做一次强制移除，再核验。新建一次极小echo容器，禁网络、禁止拉镜像、不挂载题目数据，记录其启动/销毁与确认回执。
3. Docker和隔离均确认正常：该局仍为INCOMPLETE，批处理继续下一个原ID，不重发本局、不伪造PASS、不走额外补救采样。echo失败且Docker服务不可达：熔断。Docker可达但隔离/健康未确认：暂停派发，不冒称daemon已崩溃，也不带着残留负载继续。
4. 新版包含完整合法probe JSON示例：plan必须为对象，含inspection；Python示例真实可解析执行，public_checks=[]。probe仅request 0合法；后续仍要求workflow。真实wire重新计算预留。无字符串plan猜补、无放松旧契约。

Layer A、预锁、Diff、常规修复/回退、官方评分器与旧传输均复用原字节。新模块通过局部函数绑定实现可选接入，不修改旧模块全局。新批处理必须使用compiled_v32.run_batch消费batch_action；旧实验入口不自动切换。

## 验收

12项离线单测通过，覆盖完整/部分回执、消失进程与权限错误、健康隔离继续、daemon不可达停机、隔离不明暂停、未知发送不重试、真实新router的mock两任务串行路径、probe完整示例/后续轮拒绝/真实wire容量，以及旧v3.1全局不变。

另外进行了两次有界本地容器验收（最终源码身份见local_docker_final/Acceptance.json）：累计6个容器启动，6次synthetic脚本派发、2次echo健康探针。每次仅用sleep/printf及注入的清理exit=23，没有真实题目、没有官方评分。最终验收真实保存了exit=23、stdout和stderr；原容器确认消失后echo成功且销毁，batch_action=CONTINUE。成功清理的超时也验证了同容器继续执行普通命令。测试用0.2秒缩短时限只在测试子类，生产仍110秒。

daemon不可达及残留隔离失败分支采用mock故障注入，未关闭用户Docker守护进程。上述验证证明控制流和回执路径可用，不能宣称真实模型PLAN_TYPE拒收率已经为0，也不能补写旧24-23的算法结果或清理stderr。

## 新版本使用边界

新任务可以选择这个冻结执行器；本轮不启动任何新实验。保留INCOMPLETE在整批分母中。SEND_UNKNOWN、账本失配、UNVERIFIED评分等仍停止，不被超时隔离例外吞掉。

每局可额外发生1次恢复逻辑派发，其中最多1次echo容器；最多两原会话的恢复控制命令总时限65秒，全部计入Run墙钟。它不提供额外Actor步骤，未来预算须显式计入：128次原本地执行之外的1次恢复，再加至多1次官方评分（若适用），不能藏在原派发上限内。

最强结论：新版本已验证“完整清理回执＋确认隔离后仅终止单局＋合法probe示例”的基础设施行为。Future196维持原永久结案，本轮无Future访问入口、无续跑授权。
'''

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('command',choices=['freeze','verify']);a=p.parse_args()
    if a.command=='freeze':freeze()
    else:print(verify())
