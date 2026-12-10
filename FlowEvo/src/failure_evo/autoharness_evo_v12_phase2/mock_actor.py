"""Deterministic Actor-only HTTP peer; all Python network sends denied."""
import json,socket
def deny(*a,**k):raise PermissionError('MOCK_NETWORK_SOCKET_BLOCKED')
def seal_network():
    for k in ('connect','connect_ex','send','sendall','sendto'):setattr(socket.socket,k,deny)
    socket.create_connection=deny
class Sock:
    def settimeout(self,t):pass
class Response:
    status=200
    def __init__(self,raw):self.raw=raw;self.pos=0;self.length=len(raw)
    def read1(self,n):r=self.raw[self.pos:self.pos+n];self.pos+=len(r);self.length-=len(r);return r
    def getheader(self,k):return 'application/json'
class Connection:
    def __init__(self,policy,timeout):seal_network();self.sock=Sock()
    def connect(self):pass
    def close(self):pass
    def request(self,method,path,body,headers):self.body=json.loads(body)
    def getresponse(self):
        b=self.body
        if b['model']!='deepseek-flash':raise PermissionError('TEACHER_DISABLED')
        text='\n'.join(m.get('content') or '' for m in b['messages']);compiled=len(b['tools'])==1;had=any(m['role']=='tool' for m in b['messages'])
        if 'SIMULATE_SEND_UNKNOWN' in text:raise ConnectionResetError('synthetic unknown')
        if compiled and 'SIMULATE_INVALID_JSON' in text and 'DELIVERY_FORMAT_ERROR' not in text:
            f={'name':'bash','arguments':'{"command":'}
        else:
            command='sleep 5' if compiled and 'SIMULATE_TIMEOUT' in text else 'cp /public/input.xlsx /workspace/output.xlsx'
            f={'name':'finish','arguments':json.dumps({'output_path':'/workspace/output.xlsx'})} if had and not compiled else {'name':'bash','arguments':json.dumps({'command':command})}
        msg={'role':'assistant','content':None,'tool_calls':[{'id':'call_'+str(len(b['messages'])),'type':'function','function':f}]}
        return Response(json.dumps({'model':b['model'],'choices':[{'message':msg,'finish_reason':'tool_calls'}],'usage':{'prompt_tokens':100,'completion_tokens':20,'total_tokens':120}}).encode())
def factory(policy,timeout):return Connection(policy,timeout)
