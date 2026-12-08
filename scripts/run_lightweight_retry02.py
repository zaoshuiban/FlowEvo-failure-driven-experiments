"""One explicitly authorized fifteen-minute retry, preserving parent ledger."""
import datetime as dt
import json
import run_lightweight_actor_probe as p
import lightweight_probe_provider as q
from failure_evo.persistent_budget import PersistentBudget
from request_time_guard import RunClock

def main():
 plan=p.verify();p.check_authorization(plan,p.RUN/'Authorization.json')
 root=p.RUN/'retry_02';proposal=p.read(root/'Time_Extension_Proposal.json')
 assert p.fingerprint(proposal)=='74ccf4d001698884da2acd4999f70a2a5abfabb2b6cc4ec2450b0603b79d8db4'
 if (root/'Result.json').exists():return p.read(root/'Result.json')
 parent=p.account(plan).snapshot()
 assert parent['calls']==2 and parent['charged_or_reserved_cost_microusd']==1108
 p.immutable(root/'Authorization_Record.json',dict(user_authorized=True,user_statement='授权,开始运行',proposal_sha256=p.fingerprint(proposal),script_sha256=p.sha(__file__),recorded_at_utc=dt.datetime.now(dt.timezone.utc).isoformat(),new_window_seconds=900,cumulative_cap_microusd=1000000))
 old=list(p.LIVE.glob('episodes/*/http/*/Response_Complete.json'))
 assert len(old)==1 and p.read(old[0])['http_status']==403
 original=next(x['payload'] for x in p.EvidenceStore(old[0].parents[2]/'requests.jsonl').records() if x['kind']=='NO_GOLD_REQUEST')
 body=original['wire'];rid=original['request_id']+'/user_retry_02'
 assert q.prepare_openrouter(body['messages']).sha256==original['wire_sha256']
 p.immutable(root/'Aggregate_Budget_Bound.json',dict(parent_cost_reserved_microusd=1108,child_max_cost_microusd=998892,cumulative_cap_microusd=1000000,parent_ledger_sha256=p.sha(p.LIVE/'budget.jsonl'),parent_clock_reset=False,new_window_authorized=True))
 budget=PersistentBudget(root/'budget.jsonl',run_id=p.RUN.name+'/retry02',protocol_hash=p.fingerprint(proposal),max_calls=1,max_tokens=36864,max_tools=0,max_cost_microusd=998892,token_rate_microusd_per_million=80000,model_rates={'openrouter-actor':[50000,80000]},tool_cost_upper_microusd=0,max_tool_milliseconds=0,tool_milliseconds_upper=15000,wall_seconds=900)
 clock=RunClock(budget,p.DEADLINE)
 def validate(messages,policy,request_id):
  assert request_id==rid and messages==body['messages'] and policy==p.POLICY
 solver=q.OpenRouterSolver(root/'execution',budget,clock=clock,network_policy=plan['network_policy'],authorization=q.authorization_grant(budget),allowed_request_ids={rid},message_validator=validate)
 result=dict(request_id=rid,parent_records_unchanged=True,future_read=False,automatic_further_retry=False)
 try:
  response=solver.generate_no_gold(messages=body['messages'],policy=p.POLICY,request_id=rid)
  p.immutable(root/'Actor_Response.json',response)
  result.update(status='USABLE_RESPONSE_RECEIVED',usable_content=True)
 except BaseException as exc:
  result.update(status='STOPPED_AFTER_SINGLE_ATTEMPT',usable_content=False,error_type=type(exc).__name__,reason=str(exc))
 receipts=list((root/'execution').glob('http/*/Response_Complete.json'))
 if receipts:
  receipt=p.read(receipts[0]);raw=json.loads(receipts[0].with_name('response.complete.bin').read_bytes())
  result.update(http_status=receipt['http_status'],provider_error=raw.get('error'),response_receipt=str(receipts[0]))
 result['budget']=budget.snapshot()
 result['cumulative_calls']=parent['calls']+result['budget']['calls']
 result['cumulative_charged_or_reserved_microusd']=1108+result['budget']['charged_or_reserved_cost_microusd']
 assert result['cumulative_charged_or_reserved_microusd']<=1000000
 assert p.sha(p.LIVE/'budget.jsonl')==p.read(root/'Aggregate_Budget_Bound.json')['parent_ledger_sha256']
 p.immutable(root/'Result.json',result)
 return result
if __name__=='__main__':print(p.canonical(main()))
