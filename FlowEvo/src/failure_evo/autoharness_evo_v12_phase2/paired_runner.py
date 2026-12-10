"""One fixed, balanced Dev40 batch; no search, updates or scoring retries."""
import hashlib
from pathlib import Path
from .binding import validate_queue
from .neutral_executor import execute
from .guard_sandbox import GuardChain
from .scorer_bridge import ScorerBridge
from .execution_errors import DeliveryFormatError,isolation_failure
from .state import atomic
class PairedRunner:
    def __init__(self,transport,queue,loader,image,root,*,mock=False,config_path=None,live_permit=False,session_options=None):
        validate_queue(queue);self.transport=transport;self.queue=queue;self.loader=loader;self.image=image;self.root=Path(root);self.mock=mock;self.config=config_path;self.live=live_permit;self.options=session_options
        if session_options and not mock:raise PermissionError('MOCK_OPTIONS_IN_LIVE')
    def run(self,harnesses):
        a=self.transport.accounts;a.batch_admit('Dev40_80');rows=[]
        for idx,item in enumerate(self.queue):
            e=f'phase2_episode_{idx:02d}';folder=self.root/e;h=harnesses[item['arm']]
            # Admission precedes any task exposure; unopened episodes stay NOT_EXECUTED.
            try:a.open_episode(e)
            except ValueError:
                a.stage.stop('PHASE2_ADMISSION_EXHAUSTED');break
            result=None;failure=None;preserve=False
            try:
                task=self.loader(item['task_id']);p=Path(task['input_path'])
                if hashlib.sha256(p.read_bytes()).hexdigest()!=task['input_sha']:raise RuntimeError('PUBLIC_INPUT_DRIFT')
                guard=GuardChain(self.image,[g['source'] for g in h.get('guards',[])],p,task['public_meta'],folder/'guards') if h.get('guards') else None
                scorer=ScorerBridge(folder/'scoring',mock=self.mock,mock_label=task.get('mock_label','PASS'),trusted_config=self.config,task_id=item['task_id'],image=self.image,live_permit=self.live)
                result=execute(h['topology'],self.transport,e,task['public_meta'],p,self.image,folder,guard,scorer,h.get('handoff'),session_options=self.options(task,item) if self.options else None)
            except DeliveryFormatError as exc:
                result={'state':'EXECUTION_FAILURE','official_outcome':'NOT_SCORED','scoring_status':'NOT_SCORED','delivery_error':exc.code}
            except BaseException as exc:
                failure=type(exc).__name__;preserve=isolation_failure(exc) or failure=='SendUnknown' or not isinstance(exc,Exception)
                if not a.stage.reload()['stopped']:a.stage.stop('ISOLATION_FAILURE' if isolation_failure(exc) else failure)
                atomic(folder/'Failure.json',{'type':failure,'isolation_failure':isolation_failure(exc)});raise
            finally:
                closure=a.finalize_episode(e,result['state'] if result else failure or 'INTERRUPTED',preserve_for_safety=preserve);atomic(folder/'Envelope_Closure.json',closure)
                if result:
                    if not closure['closed']:a.stage.stop('TERMINAL_EPISODE_UNRESOLVED');raise RuntimeError('TERMINAL_EPISODE_UNRESOLVED')
                    result['envelope_closure']=closure;atomic(folder/'Episode_Result.json',result)
            # A cleanly recovered timeout is an administrative terminal failure, not a repair retry.
            rows.append({**item,'result':result,'cost':a.totals(e)['cost']});atomic(self.root/'Phase2_Results.json',rows)
            if result['official_outcome']=='UNVERIFIED' and result['state']!='INCOMPLETE':
                a.stage.stop('SCORING_UNKNOWN');break
        if len(rows)==80:a.batch_close()
        return rows
