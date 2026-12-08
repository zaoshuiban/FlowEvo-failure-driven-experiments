"""One user-authorized re-send after a complete HTTP403; no old record mutation."""
import os,time,json
from pathlib import Path
import run_lightweight_actor_probe as p
import lightweight_probe_provider as q
from failure_evo.deadline_transport import post_with_deadline,receipt_at
from request_time_guard import RunClock,require_time

def main():
 plan=p.verify();p.check_authorization(plan,p.RUN/'Authorization.json')
 root=p.RUN/'retry_01';target=root/'Result.json'
 if target.exists():return p.read(target)
 budget=p.account(plan);clock=RunClock(budget,p.DEADLINE)
 old=list(p.LIVE.glob('episodes/*/http/*/Response_Complete.json'))
 if len(old)!=1:raise RuntimeError('EXACT_SINGLE_403_REQUIRED')
 receipt=p.read(old[0]);oldid=receipt['request_id']
 if receipt['http_status']!=403 or budget.blocking_requests()!=[oldid]:raise RuntimeError('ORIGINAL_STATE_CHANGED')
 events=p.EvidenceStore(old[0].parents[2]/'requests.jsonl').records()
 original=next(x['payload'] for x in events if x['kind']=='NO_GOLD_REQUEST')
 body=original['wire'];rid=oldid+'/user_retry_01';wire=q.prepare_openrouter(body['messages'])
 assert wire.body==body and wire.sha256==receipt['wire_sha256']
 supplement=dict(version='explicit-single-403-retry-v1',user_authorization='重新尝试一下',parent_protocol_sha256=p.fingerprint(plan),original_request_id=oldid,new_request_id=rid,wire_sha256=wire.sha256,max_new_sends=1,shared_cap_usd=1,original_clock_retained=True,original_unknown_reservation_retained=True,no_provider_switch=True,no_further_retry=True)
 p.immutable(root/'Supplement.json',supplement)
 p.immutable(root/'Authorization_Record.json',dict(user_authorized=True,user_statement='重新尝试一下',supplement_sha256=p.fingerprint(supplement),script_sha256=p.sha(__file__)))
 require_time(clock,rid,root,postprocess_seconds=30)
 if budget.request_state(rid) is not None:raise RuntimeError('RETRY_ALREADY_CONSUMED_NO_RESEND')
 key=os.environ.get('OPENROUTER_API_KEY','').strip()
 if not key:raise RuntimeError('NO_KEY_NO_SEND')
 budget.reserve_network(wire.input_upper,wire.output_upper,job_id='authorized-single-retry',capability='openrouter-actor',request_id=rid,request_hash=wire.sha256,policy=plan['network_policy'],wire_hash=wire.sha256)
 require_time(clock,rid,root,postprocess_seconds=30,reserved=True)
 store=p.EvidenceStore(root/'requests.jsonl')
 def emit(kind,payload):store.append(kind,payload,time.time())
 p.immutable(root/'Request.json',dict(request_id=rid,wire=body,wire_sha256=wire.sha256))
 try:
  rec,raw=post_with_deadline(body,key,budget=budget,request_id=rid,policy=plan['network_policy'],folder=root/'http',emit=emit,connection_factory=q.openrouter_connection)
  response=json.loads(raw);usage=response.get('usage');observed=False
  if rec['http_status']==200 and response.get('model')==q.MODEL and response.get('provider') in (None,'Groq') and isinstance(usage,dict):
   observed=all(type(usage.get(k)) is int and usage[k]>=0 for k in ('prompt_tokens','completion_tokens','total_tokens')) and usage['prompt_tokens']<=wire.input_upper and usage['completion_tokens']<=wire.output_upper and usage['total_tokens']==usage['prompt_tokens']+usage['completion_tokens']
  budget.settle(rid,usage['total_tokens'] if observed else None)
  result=dict(status='COMPLETE_HTTP_RESPONSE',http_status=rec['http_status'],usable_content=bool(rec['http_status']==200 and response.get('choices')),provider_error=response.get('error'),new_sends=1,budget=budget.snapshot(),old_records_unchanged=True,future_read=False)
 except BaseException as exc:
  result=dict(status='INTERRUPTED_NO_RETRY',error_type=type(exc).__name__,reason=str(exc),new_sends=1,budget=budget.snapshot(),future_read=False)
 p.immutable(target,result)
 return result

if __name__=='__main__':print(p.canonical(main()))
