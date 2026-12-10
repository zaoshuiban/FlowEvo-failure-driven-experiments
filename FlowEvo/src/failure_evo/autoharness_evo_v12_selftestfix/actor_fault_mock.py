"""Synthetic messages only; the transport child denies all real sockets."""
import json
from .mock_transport import MockConnection,MockResponse,seal_network
class FaultConnection(MockConnection):
 def getresponse(self):
  b=self.body
  if b['model']!='deepseek-flash':return super().getresponse()
  seal_network();assert b['stream'] is False and b['thinking']=={'type':'disabled'}
  names=[x['function']['name'] for x in b['tools']];assert names in (['bash'],['bash','finish'])
  text='\n'.join(m.get('content') or '' for m in b['messages']);compiled=names==['bash'];probe='This is a read-only probe;' in text
  seen_feedback='DELIVERY_FORMAT_ERROR' in text;had_tool=any(m['role']=='tool' for m in b['messages'])
  if 'SYNTHETIC_SEND_UNKNOWN' in text:raise ConnectionResetError('synthetic unknown send')
  bad=(compiled and 'SYNTHETIC_FORMAT_ALWAYS' in text) or ('SYNTHETIC_FORMAT_ONCE' in text and not seen_feedback and (compiled or 'DIRECT_FORMAT_ONCE' in text)) or ('SYNTHETIC_PROBE_FORMAT' in text and probe and not seen_feedback)
  if bad:message={'role':'assistant','content':'Synthetic explanation without a tool submission.\n```python\nprint("synthetic")\n```'};finish='stop'
  elif 'SYNTHETIC_BAD_ARGUMENTS' in text and not seen_feedback:
   message={'role':'assistant','content':None,'tool_calls':[{'id':'malformed','type':'function','function':{'name':'bash','arguments':'{"command":'}}]};finish='tool_calls'
  else:
   command='cp /public/input.xlsx /workspace/output.xlsx'
   if probe:command='python -c "print(1)"'
   elif compiled and 'SYNTHETIC_NO_OUTPUT' in text:command='python -c "print(1)"'
   elif compiled and 'SYNTHETIC_ISOLATION' in text:command='cp /public/input.xlsx /workspace/output.xlsx; nohup sleep 60 >/tmp/synthetic-bg 2>&1 </dev/null &'
   fn={'name':'finish','arguments':json.dumps({'output_path':'/workspace/output.xlsx'})} if not compiled and had_tool else {'name':'bash','arguments':json.dumps({'command':command})}
   message={'role':'assistant','content':None,'tool_calls':[{'id':'call_'+str(sum(m.get('role')=='assistant' for m in b['messages'])),'type':'function','function':fn}]};finish='tool_calls'
  value={'id':'mock-only','model':b['model'],'choices':[{'index':0,'message':message,'finish_reason':finish}],'usage':{'prompt_tokens':100,'completion_tokens':20,'total_tokens':120}}
  if 'SYNTHETIC_USAGE_UNKNOWN' in text:value.pop('usage')
  return MockResponse(json.dumps(value).encode())
def factory(policy,timeout):return FaultConnection(policy,timeout)

class NoSendConnection(FaultConnection):
 def connect(self):raise ConnectionRefusedError('synthetic pre-send connection failure')
def no_send_factory(policy,timeout):return NoSendConnection(policy,timeout)
