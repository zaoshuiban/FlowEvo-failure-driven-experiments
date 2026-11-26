"""Run-local pre-send full-time allowance. Does not change the HTTP executor."""
import datetime as dt
import time
from contextlib import contextmanager
from unittest.mock import patch
from pathlib import Path

from failure_evo.contracts import fingerprint
from failure_evo.evidence import EvidenceStore
from failure_evo.deadline_transport import post_with_deadline as existing_post, LIMITS

VERSION='full-request-presend-allowance-v1'
ACTOR_POSTPROCESS_SECONDS=30
TEACHER_POSTPROCESS_SECONDS=180

class NotSentTimeBudget(RuntimeError):pass

class RunClock:
    """Re-anchor conservatively on restart; persisted budget deadline never moves."""
    def __init__(self,budget,absolute_deadline):
        self.budget=budget
        self.absolute=dt.datetime.fromisoformat(absolute_deadline).timestamp()
        self.monotonic_deadline=time.monotonic()+max(0,min(budget.remaining_seconds,self.absolute-time.time()))
    def remaining(self):
        return max(0,min(self.monotonic_deadline-time.monotonic(),self.budget.remaining_seconds,self.absolute-time.time()))

def require_time(clock,request_id,folder,*,postprocess_seconds,limits=None,reserved=False):
    limits=limits or LIMITS
    remaining=clock.remaining()
    required=limits['total_seconds']+limits['cleanup_seconds']+postprocess_seconds
    if remaining>=required:return dict(remaining_seconds=remaining,required_seconds=required)
    event=dict(version=VERSION,request_id=request_id,status='NOT_SENT_TIME_BUDGET',
        remaining_seconds=remaining,required_seconds=required,request_total_seconds=limits['total_seconds'],
        cleanup_seconds=limits['cleanup_seconds'],postprocess_seconds=postprocess_seconds,
        network_send_started=False,run_clock_not_extended=True)
    EvidenceStore(Path(folder)/'presend_time_checks.jsonl').append('NOT_SENT_TIME_BUDGET',event,time.time())
    if reserved:
        state=clock.budget.request_state(request_id)
        if state is None or state.get('network_send_started'):raise RuntimeError('TIME_GUARD_SEND_STATE_CONFLICT')
        clock.budget.mark_not_sent(request_id,'NOT_SENT_TIME_BUDGET',retry_allowed=False)
    raise NotSentTimeBudget('NOT_SENT_TIME_BUDGET: full request, cleanup and postprocessing do not fit')

def guarded_post(body,key,*,clock,postprocess_seconds,**kwargs):
    require_time(clock,kwargs['request_id'],kwargs['folder'],postprocess_seconds=postprocess_seconds,
                 limits=kwargs.get('limits'),reserved=True)
    return existing_post(body,key,**kwargs)

@contextmanager
def actor_transport_guard(clock):
    def send(body,key,**kwargs):
        return guarded_post(body,key,clock=clock,postprocess_seconds=ACTOR_POSTPROCESS_SECONDS,**kwargs)
    with patch('failure_evo.deadline_solver.post_with_deadline',side_effect=send):yield

def before_actor(solver,request_id,clock):
    folder=solver.path/'http'/fingerprint(request_id)
    # Existing durable replay still validates identity/body and does not send.
    if (folder/'Response_Complete.json').exists():return
    require_time(clock,request_id,solver.path,postprocess_seconds=ACTOR_POSTPROCESS_SECONDS,limits=solver.limits)
