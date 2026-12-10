import json,hashlib,os
from pathlib import Path
from .state import canonical,digest,atomic
from .accounting import TransportBudget
from .safety_runtime import teacher_sse_transport_v2 as sse,deadline_transport as http
from .safety_runtime.network_transport import DEFAULT_POLICY,SendUnknown,DefinitelyNotSent
class ModelTransport:
 def __init__(self,accounts,run_dir,*,mock_factory=None,live_permit=False):
  self.accounts=accounts;self.run_dir=Path(run_dir);self.factory=mock_factory;self.live=live_permit
  if accounts.stage.data['mock']!=(mock_factory is not None):raise PermissionError('TRANSPORT_MODE_CONFLICT')
 def request(self,role,e,q,body):
  a=self.accounts
  if a.stage.remaining(e if role=='actor' else None)<640:raise ValueError('SEND_WINDOW_640')
  if role=='teacher':
   if body.get('model')!='deepseek-v4-pro' or body.get('stream') is not True or body.get('stream_options')!={'include_usage':True} or body.get('thinking')!={'type':'enabled'} or body.get('reasoning_effort')!='high':raise ValueError('TEACHER_WIRE')
  elif body.get('model')!='deepseek-flash' or body.get('thinking')!={'type':'disabled'} or body.get('temperature')!=0 or body.get('stream') is not False or body.get('max_tokens',0)>8192:raise ValueError('ACTOR_WIRE')
  if self.factory is None and not self.live:raise PermissionError('LIVE_IGNITION_REQUIRED')
  key='MOCK_ONLY' if self.factory else os.environ.get('DEEPSEEK_API_KEY','')
  if not key or not key.strip() or any(c.isspace() for c in key):raise ValueError('CREDENTIAL_MISSING_OR_INVALID')
  wire_sha=digest(body);folder=self.run_dir/'transport'/q;folder.mkdir(parents=True,exist_ok=True)
  recover=(sse.receipt_at if role=='teacher' else http.receipt_at)(folder,q,wire_sha)
  if recover:
   receipt,raw=recover
  else:
   old=a.requests(role).get(q)
   if old:raise RuntimeError('INCOMPLETE_EXISTING_REQUEST_NO_RESEND')
   inp=len(canonical(body).encode())+4096;output=body['max_tokens'];a.reserve(role,e,q,inp,output,wire_sha,DEFAULT_POLICY)
   budget=TransportBudget(a,role,e)
   try:
    fn=sse.post_with_deadline if role=='teacher' else http.post_with_deadline
    limits=({'total_seconds':600,'cleanup_seconds':10,'progress_seconds':15,'raw_sse_bytes_limit':33554432,'decoded_text_bytes_limit':4194304} if role=='teacher' else dict(http.LIMITS))
    receipt,raw=fn(body,key,budget=budget,request_id=q,policy=dict(DEFAULT_POLICY),folder=folder,limits=limits,connection_factory=self.factory)
   except SendUnknown:
    a.stage.stop('SEND_UNKNOWN');raise
   except DefinitelyNotSent:
    a.stage.stop('NOT_SENT_NO_AUTOMATIC_RETRY');raise
  value=json.loads(raw);usage=value.get('usage')
  if not isinstance(usage,dict):a.stage.stop('USAGE_UNKNOWN');raise RuntimeError('USAGE_UNKNOWN')
  # completion_tokens is the supplier total, including reasoning; never add details twice.
  detail=usage.get('completion_tokens_details',{})
  if isinstance(detail,dict) and detail.get('reasoning_tokens',0)>usage.get('completion_tokens',0):raise RuntimeError('REASONING_USAGE_INCONSISTENT')
  a.reconcile(role,q,usage,receipt['body_sha256'])
  if receipt.get('http_status')!=200:a.stage.stop('HTTP_STATUS_FAILURE');raise RuntimeError('HTTP_STATUS_FAILURE')
  if value.get('model') not in (body['model'], 'DeepSeek-V4.1-Flash-1017' if role=='actor' else 'DeepSeek-V4-Pro-0813'):
   a.stage.stop('MODEL_IDENTITY_DRIFT');raise RuntimeError('MODEL_IDENTITY_DRIFT')
  choice=value['choices'][0];finish=choice.get('finish_reason')
  if finish not in (('stop',) if role=='teacher' else ('stop','tool_calls')):raise ValueError('TRUNCATED_RESPONSE_SETTLED_NOT_EXECUTED')
  return choice['message']
