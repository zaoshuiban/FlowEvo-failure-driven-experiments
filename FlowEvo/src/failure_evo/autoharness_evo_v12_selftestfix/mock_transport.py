"""Spawn-safe HTTP/SSE peer. Socket connect/send are denied in every worker."""
import json,socket
from .offline_gate import effective

def deny(*args,**kwargs):raise PermissionError('MOCK_NETWORK_SOCKET_BLOCKED')
def seal_network():
 socket.socket.connect=deny;socket.socket.connect_ex=deny;socket.socket.sendto=deny;socket.socket.send=deny;socket.socket.sendall=deny;socket.create_connection=deny
class MockSocket:
 def settimeout(self,value):self.timeout=value
class MockResponse:
 status=200
 def __init__(self,raw,sse=False):self.raw=raw;self.pos=0;self.length=len(raw);self.sse=sse
 def read1(self,n):
  result=self.raw[self.pos:self.pos+n];self.pos+=len(result);self.length-=len(result);return result
 def getheader(self,key):return 'text/event-stream' if key.lower()=='content-type' and self.sse else 'mock'
class MockConnection:
 def __init__(self,policy,timeout):seal_network();self.sock=MockSocket();self.body=None
 def connect(self):pass
 def close(self):pass
 def request(self,method,path,body,headers):self.body=json.loads(body)
 def getresponse(self):
  b=self.body
  if any(m.get('content')=='SIMULATE_SEND_UNKNOWN' for m in b['messages']):raise ConnectionResetError('synthetic send-unknown')
  if b['model']=='deepseek-v4-pro':
   payload=json.loads(b['messages'][1]['content']);parent=payload['current_harness'];revision='offline_feedback'in payload
   base={'type':'TopologyOperator','mode':'compiled','max_probe_turns':0,'max_script_turns':1,'max_repairs':0,'enable_fallback':False,'fallback_mode':None,'max_fallback_turns':0,'reset_workspace_on_fallback':False,'fallback_on':[]}
   if parent['topology']['mode']=='direct' and not revision:base['mode']='invalid'
   elif parent['topology']['mode']=='compiled':base['max_script_turns']=payload['evolution_round']
   candidate={'schema_version':'v1.2','parent_harness_sha':effective(parent),'operators':[base],'mechanism_claim':'Synthetic fixture only','evidence_refs':['mock'],'synthetic_tests':[{'python':'print("debug"); assert 1+1==2'},{'python':'print("debug"); assert 2+2==4'}],'rank':1}
   text=json.dumps({'candidates':[candidate]});usage={'prompt_tokens':120,'completion_tokens':100,'total_tokens':220,'completion_tokens_details':{'reasoning_tokens':25}}
   event={'id':'mock-teacher','model':b['model'],'choices':[{'index':0,'delta':{'role':'assistant','content':text},'finish_reason':'stop'}],'usage':usage};raw=('data: '+json.dumps(event)+'\n\ndata: [DONE]\n\n').encode();return MockResponse(raw,True)
  if 'tools'in b:
   had_tool=any(m.get('role')=='tool' for m in b['messages']);script_only=len(b['tools'])==1
   command='sleep 5' if any('SYNTHETIC_TIMEOUT_WORKLOAD' in (m.get('content') or '') for m in b['messages']) else 'cp /public/input.xlsx /workspace/output.xlsx'
   function={'name':'finish','arguments':json.dumps({'output_path':'/workspace/output.xlsx'})} if had_tool and not script_only else {'name':'bash','arguments':json.dumps({'command':command})}
   message={'role':'assistant','content':None,'tool_calls':[{'id':'call_'+str(sum(m.get('role')=='assistant' for m in b['messages'])),'type':'function','function':function}]};finish='tool_calls'
  else:message={'role':'assistant','content':json.dumps({'script':'sleep 5' if any('SYNTHETIC_TIMEOUT_WORKLOAD' in (m.get('content') or '') for m in b['messages']) else 'cp /public/input.xlsx /workspace/output.xlsx'})};finish='stop'
  value={'id':'mock-actor','model':b['model'],'choices':[{'index':0,'message':message,'finish_reason':finish}],'usage':{'prompt_tokens':100,'completion_tokens':20,'total_tokens':120}}
  return MockResponse(json.dumps(value).encode())
def factory(policy,timeout):return MockConnection(policy,timeout)
