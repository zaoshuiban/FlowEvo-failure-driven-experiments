"""Atomic integer episode-envelope ledger; no network capability."""
import fcntl,json,os,time
from pathlib import Path
from contextlib import contextmanager
CAP=98400
class EnvelopeLedger:
    def __init__(self,path,limit=10000000,clock=time.time):
        self.path=Path(path);self.clock=clock;self.limit=limit
        with self.locked() as s:
            if not s:s.update(limit=limit,deadline=clock()+43200,episodes={},requests={},batch=None)
            elif s['limit']!=limit:raise ValueError('CONFIG_DRIFT')
    @contextmanager
    def locked(self):
        with self.path.with_suffix('.lock').open('a+b') as f:
            fcntl.flock(f,fcntl.LOCK_EX)
            try:
                s=json.loads(self.path.read_text()) if self.path.exists() else {}
                yield s
                tmp=self.path.with_suffix('.writing')
                with tmp.open('w') as out:json.dump(s,out,sort_keys=True);out.flush();os.fsync(out.fileno())
                os.replace(tmp,self.path)
                fd=os.open(self.path.parent,os.O_RDONLY)
                try:os.fsync(fd)
                finally:os.close(fd)
            finally:fcntl.flock(f,fcntl.LOCK_UN)
    @staticmethod
    def effective(r):return 0 if r['status']=='NOT_SENT' else r['actual'] if r['status']=='SETTLED' else r['reserve']
    def episode_used(self,s,e):return sum(self.effective(r) for r in s['requests'].values() if r['episode']==e)
    def occupied(self,s):
        used=sum(self.effective(r) for r in s['requests'].values())
        for e,state in s['episodes'].items():
            n=self.episode_used(s,e)
            if n>CAP:raise ValueError('ENVELOPE_OVERFLOW')
            if state=='ACTIVE':used+=CAP-n
        return used
    def admit(self,batch):
        with self.locked() as s:
            if s['batch'] is not None or self.clock()>=s['deadline'] or s['limit']-self.occupied(s)<48*CAP:raise ValueError('BATCH_ADMISSION')
            s['batch']=batch
    def open_episode(self,e):
        with self.locked() as s:
            if e in s['episodes'] or not s['batch'] or self.clock()>=s['deadline'] or s['limit']-self.occupied(s)<CAP:raise ValueError('EPISODE_ADMISSION')
            s['episodes'][e]='ACTIVE'
    def reserve(self,e,q,amount):
        if type(amount)!=int or amount<0:raise ValueError('AMOUNT')
        with self.locked() as s:
            if any(r['status']=='UNKNOWN' for r in s['requests'].values()) or q in s['requests'] or s['episodes'].get(e)!='ACTIVE' or self.clock()>=s['deadline'] or self.episode_used(s,e)+amount>CAP:raise ValueError('REQUEST_ADMISSION')
            s['requests'][q]={'episode':e,'reserve':amount,'status':'PENDING'}
    def reconcile_usage(self,q,amount,response_sha):
        with self.locked() as s:
            r=s['requests'][q]
            if type(amount)!=int or not 0<=amount<=r['reserve'] or len(response_sha)!=64 or r['status']!='PENDING':raise ValueError('RECONCILIATION')
            r.update(status='SETTLED',actual=amount,response_sha=response_sha)
    def unknown(self,q):
        with self.locked() as s:
            if s['requests'][q]['status']!='PENDING':raise ValueError('STATE')
            s['requests'][q]['status']='UNKNOWN'
    def close_episode(self,e):
        with self.locked() as s:
            if s['episodes'].get(e)!='ACTIVE' or any(r['episode']==e and r['status'] not in ('SETTLED','NOT_SENT') for r in s['requests'].values()):raise ValueError('UNRESOLVED')
            s['episodes'][e]='CLOSED'
    def snapshot(self):
        with self.locked() as s:return {'occupied':self.occupied(s),'remaining':s['limit']-self.occupied(s),'deadline':s['deadline']}

class IntegratedBudget:
    """Outer stage lock encloses legacy journal operations; envelopes never count as requests."""
    def __init__(self,folder,protocol_sha,clock=time.time):
        from safety_runtime.spreadsheet_budget_v2 import UsageUpperBudget
        self.folder=Path(folder);self.folder.mkdir(parents=True,exist_ok=True);self.clock=clock
        self.envelopes=EnvelopeLedger(self.folder/'envelopes.json',clock=clock)
        self.requests=UsageUpperBudget(self.folder/'requests.jsonl',run_id='phase1_actor',protocol_hash=protocol_sha,max_calls=4608,max_tokens=33408000,max_tools=4608,max_cost_microusd=10000000,token_rate_microusd_per_million=0,tool_cost_upper_microusd=0,max_tool_milliseconds=158400000,tool_milliseconds_upper=110000,wall_seconds=43200,clock=clock,model_rates={'actor':[300000,1200000]})
    def reserve_network(self,e,q,input_upper,output_upper,wire_sha,policy):
        cost=(input_upper*300000+output_upper*1200000+999999)//1000000
        with self.envelopes.locked() as s:
            requests=self.requests._state(self.requests_rows())[0]
            if any(x['status']=='unknown' for x in requests.values()):raise ValueError('SEND_UNKNOWN_STOP')
            if q in requests or q in s['requests']:raise ValueError('NO_AUTOMATIC_RESEND')
            if s['episodes'].get(e)!='ACTIVE':raise ValueError('EPISODE_INACTIVE')
            er=[x for x in requests.values() if x['job_id']==e]
            effective=lambda r:r.get('usage_upper',{}).get('cost_upper_microusd',0 if r['status']=='not_sent' else r['cost_upper_microusd'])
            if sum(effective(x) for x in er)+cost>CAP:raise ValueError('ENVELOPE_LIMIT')
            if len(er)>=32 or sum(x.get('usage_upper',{}).get('input_tokens',x['input_upper']) for x in er)+input_upper>200000 or sum(x.get('usage_upper',{}).get('output_tokens',x['output_upper']) for x in er)+output_upper>32000 or output_upper>8192:raise ValueError('EPISODE_TOKEN_LIMIT')
            # Write-ahead envelope allocation protects crash between journals.
            s['requests'][q]={'episode':e,'reserve':cost,'status':'PENDING'}
            # Persist before invoking legacy journal. An interruption keeps conservative allocation.
            tmp=self.envelopes.path.with_suffix('.intent')
            with tmp.open('w') as f:json.dump(s,f);f.flush();os.fsync(f.fileno())
            os.replace(tmp,self.envelopes.path)
            fd=os.open(self.envelopes.path.parent,os.O_RDONLY)
            try:os.fsync(fd)
            finally:os.close(fd)
            self.requests.reserve_network(input_upper,output_upper,job_id=e,capability='actor',request_id=q,request_hash=wire_sha,policy=policy,wire_hash=wire_sha)
    def requests_rows(self):
        with self.requests._locked() as rows:return list(rows)
    def reconcile_usage(self,q,usage,response_sha):
        with self.envelopes.locked() as s:
            self.requests.reconcile_usage(q,usage,response_sha256=response_sha)
            actual=self.requests.request_state(q)['usage_upper']['cost_upper_microusd']
            s['requests'][q].update(status='SETTLED',actual=actual,response_sha=response_sha)
    def recover(self):
        with self.envelopes.locked() as s:
            rows=self.requests._state(self.requests_rows())[0]
            for q,r in rows.items():
                if q not in s['requests']:raise ValueError('ORPHAN_REQUEST_STOP')
                if r['status']=='settled' and 'usage_upper'in r:s['requests'][q].update(status='SETTLED',actual=r['usage_upper']['cost_upper_microusd'])
                elif r['status']=='unknown':s['requests'][q]['status']='UNKNOWN'
                elif r['status']=='not_sent':s['requests'][q]['status']='NOT_SENT'
