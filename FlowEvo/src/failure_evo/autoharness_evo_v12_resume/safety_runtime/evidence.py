import hashlib,json,pathlib,threading,math,os
from .contracts import canonical,fingerprint

class EvidenceStore:
    def __init__(self,path):self.path=pathlib.Path(path);self.path.parent.mkdir(parents=True,exist_ok=True);self.lock=threading.Lock()
    def records(self):
        rows=[];previous='0'*64
        if not self.path.exists():return rows
        content=self.path.read_text()
        if content and not content.endswith('\n'):raise ValueError('partial evidence record; fail closed')
        for text in content.splitlines():
            row=json.loads(text);payload={k:v for k,v in row.items() if k!='record_hash'}
            if row['previous_hash']!=previous or fingerprint(payload)!=row['record_hash']:raise ValueError('evidence chain changed')
            rows.append(row);previous=row['record_hash']
        return rows
    def append(self,kind,payload,at):
        with self.lock:
            if not isinstance(at,(int,float)) or isinstance(at,bool) or not math.isfinite(at):raise ValueError('finite timestamp required')
            rows=self.records()
            if rows and at<rows[-1]['at']:raise ValueError('append timestamp precedes stored record')
            row={'kind':kind,'payload':payload,'at':float(at),'previous_hash':rows[-1]['record_hash'] if rows else '0'*64};row['record_hash']=fingerprint(row)
            with self.path.open('a') as f:f.write(canonical(row)+'\n');f.flush();os.fsync(f.fileno())
            return row
    def visible(self,at):return [r for r in self.records() if r['at']<=at]
