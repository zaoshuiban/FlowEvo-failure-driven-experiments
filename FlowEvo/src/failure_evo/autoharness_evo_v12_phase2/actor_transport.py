"""Actor HTTP only. No Teacher transport dependency or dispatch route."""
import json,os
from pathlib import Path
from .state import canonical,digest
from .accounting import TransportBudget
from .safety_runtime import deadline_transport as http
from .safety_runtime.network_transport import DEFAULT_POLICY,SendUnknown,DefinitelyNotSent
class ActorTransport:
    def __init__(self,accounts,run_dir,*,mock_factory=None,live_permit=False):
        self.accounts=accounts;self.run_dir=Path(run_dir);self.factory=mock_factory;self.live=live_permit
        if accounts.stage.data['mock']!=(mock_factory is not None):raise PermissionError('TRANSPORT_MODE_CONFLICT')
    def request(self,role,e,q,body):
        if role!='actor':raise PermissionError('PHASE2_TEACHER_DISABLED')
        a=self.accounts
        if a.stage.remaining()<640 or a.stage.remaining(e)<640:raise ValueError('SEND_WINDOW_640')
        if body.get('model')!='deepseek-flash' or body.get('thinking')!={'type':'disabled'} or body.get('temperature')!=0 or body.get('stream') is not False or not 0<body.get('max_tokens',0)<=8192:raise ValueError('ACTOR_WIRE')
        if self.factory is None and not self.live:raise PermissionError('LIVE_IGNITION_REQUIRED')
        key='MOCK_ONLY' if self.factory else os.environ.get('DEEPSEEK_API_KEY','')
        if not key.strip() or any(c.isspace() for c in key):raise ValueError('CREDENTIAL_MISSING_OR_INVALID')
        wire_sha=digest(body);folder=self.run_dir/'transport'/q;folder.mkdir(parents=True,exist_ok=True)
        recover=http.receipt_at(folder,q,wire_sha)
        if recover:receipt,raw=recover
        else:
            if a.requests(role).get(q):raise RuntimeError('INCOMPLETE_EXISTING_REQUEST_NO_RESEND')
            a.reserve(role,e,q,len(canonical(body).encode())+4096,body['max_tokens'],wire_sha,DEFAULT_POLICY)
            try:receipt,raw=http.post_with_deadline(body,key,budget=TransportBudget(a,role,e),request_id=q,policy=dict(DEFAULT_POLICY),folder=folder,limits=dict(http.LIMITS),connection_factory=self.factory)
            except SendUnknown:a.stage.stop('SEND_UNKNOWN');raise
            except DefinitelyNotSent:a.stage.stop('NOT_SENT_NO_AUTOMATIC_RETRY');raise
        value=json.loads(raw);usage=value.get('usage')
        if not isinstance(usage,dict):a.stage.stop('USAGE_UNKNOWN');raise RuntimeError('USAGE_UNKNOWN')
        details=usage.get('completion_tokens_details',{})
        if isinstance(details,dict) and details.get('reasoning_tokens',0)>usage.get('completion_tokens',0):raise RuntimeError('REASONING_USAGE_INCONSISTENT')
        a.reconcile(role,q,usage,receipt['body_sha256'])
        if receipt.get('http_status')!=200:a.stage.stop('HTTP_STATUS_FAILURE');raise RuntimeError('HTTP_STATUS_FAILURE')
        if value.get('model') not in ('deepseek-flash','DeepSeek-V4.1-Flash-1017'):a.stage.stop('MODEL_IDENTITY_DRIFT');raise RuntimeError('MODEL_IDENTITY_DRIFT')
        choice=value['choices'][0]
        if choice.get('finish_reason') not in ('stop','tool_calls'):raise ValueError('TRUNCATED_RESPONSE_SETTLED_NOT_EXECUTED')
        return choice['message']
