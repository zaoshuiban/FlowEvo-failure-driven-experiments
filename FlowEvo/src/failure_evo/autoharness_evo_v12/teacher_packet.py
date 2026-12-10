"""Independent messages only; no current-chat inheritance or sender."""
import hashlib,json
from projection import project
SYSTEM='Propose at most two patches within the supplied frozen operator schema. Use only supplied public training evidence. Never modify budgets, isolation, scoring or reading permissions.'
def preview(raw_public_records,schema):
    records=[project(raw)['projection'] for raw in raw_public_records]
    body={'model':'deepseek-v4-pro','thinking':{'type':'enabled'},'reasoning_effort':'high','stream':True,'stream_options':{'include_usage':True},'max_tokens':32768,'messages':[{'role':'system','content':SYSTEM},{'role':'user','content':json.dumps({'schema':schema,'public_records':records},ensure_ascii=False,sort_keys=True)}]}
    wire=json.dumps(body,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()
    return {'body':body,'sha256':hashlib.sha256(wire).hexdigest(),'send_enabled':False}
def send(*args,**kwargs):raise PermissionError('PREPARATION_ONLY_MODEL_API_DISABLED')
