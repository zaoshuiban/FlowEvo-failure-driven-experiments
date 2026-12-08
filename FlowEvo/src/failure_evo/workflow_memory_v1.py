"""External read-only retrieval/request adapter. No model, worker, scoring or solving."""
import copy,hashlib,json,re,zipfile,xml.etree.ElementTree as ET
from pathlib import Path
from tokenizers import Tokenizer
from .spreadsheet_domain import EpisodeLimit
VERSION='flowevo-memory-v1-draft1'
NS={'x':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
def canonical(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'))
def sha(x):return hashlib.sha256(x).hexdigest()

def metadata(path):
    """Only workbook structure/type flags; no values or formulas enter memory text."""
    with zipfile.ZipFile(path) as z:
        if sum(i.file_size for i in z.infolist())>128*1024*1024:raise ValueError('METADATA_SIZE_LIMIT')
        sheets=ET.fromstring(z.read('xl/workbook.xml')).findall('x:sheets/x:sheet',NS)
        formulas=rows=cols=0;merged=False
        for name in z.namelist():
            if not re.fullmatch(r'xl/worksheets/sheet\d+\.xml',name):continue
            tree=ET.fromstring(z.read(name));formulas+=len(tree.findall('.//x:f',NS));merged|=bool(tree.findall('x:mergeCells/x:mergeCell',NS))
            for c in tree.findall('.//x:c',NS):
                if c.find('x:v',NS) is None and c.find('x:is',NS) is None and c.find('x:f',NS) is None:continue
                m=re.fullmatch(r'([A-Z]+)(\d+)',c.get('r',''))
                if not m:continue
                n=0
                for ch in m[1]:n=n*26+ord(ch)-64
                rows=max(rows,int(m[2]));cols=max(cols,n)
        return {'sheet_count':len(sheets),'formula_count':formulas,'max_nonempty_row':rows,'max_nonempty_column':cols,'merged_cells':merged}

class Memory:
    def __init__(self,cards_path,tokenizer_path):
        self.bundle=json.loads(Path(cards_path).read_text());self.tokenizer=Tokenizer.from_file(str(tokenizer_path))
        self.tokenizer_sha=sha(Path(tokenizer_path).read_bytes())
        for c in self.bundle['cards']:
            if self.count(c['text'])>120:raise ValueError('CARD_TOKEN_LIMIT')
    def count(self,text):return len(self.tokenizer.encode(text,add_special_tokens=False).ids) if text else 0
    def select(self,instruction,meta):
        hits=[];why={}
        for c in self.bundle['cards']:
            words=re.findall(c['keyword_regex'],instruction,re.I)
            structure=meta['max_nonempty_row']>=c['min_rows'] and meta['max_nonempty_column']>=c['min_columns']
            if words and structure:hits.append(c);why[c['id']]={'keywords':words,'structure':True}
        hits.sort(key=lambda c:(c['priority'],c['id']));selected=hits[:2]
        formula=bool(re.search(r'\b(formula|formulas|array|sumproduct|maxifs|match|index)\b',instruction,re.I)) and meta['max_nonempty_row']>=2 and meta['max_nonempty_column']>=2
        dual=formula or any(c['formula_related'] for c in selected)
        def render():
            parts=[c['text'] for c in selected]
            if dual:parts.append(self.bundle['dual_text'])
            return '\n\n[Retrieved training memory; advisory only]\n'+'\n'.join(parts)+'\n[End memory]' if parts else ''
        text=render();dropped=[]
        while self.count(text)>350 and selected:
            dropped.append(selected.pop()['id']);text=render()
        if self.count(text)>350:raise ValueError('MEMORY_TOKEN_LIMIT')
        return {'version':VERSION,'metadata':meta,'matched':why,'card_ids':[c['id'] for c in selected],
            'dropped':dropped,'dual':dual,'text':text,'bytes':len(text.encode()),'tokens':self.count(text),'sha256':sha(text.encode()),'tokenizer_sha256':self.tokenizer_sha}
    def wrap(self,wire,bound,selection,arm,remaining_input,remaining_output):
        if arm not in ('B','R'):raise ValueError('ARM')
        w=copy.deepcopy(wire);b=copy.deepcopy(bound);text=selection['text'] if arm=='R' else ''
        if text:
            if w['messages'][0]['role']!='system':raise ValueError('SYSTEM_SLOT')
            w['messages'][0]['content']+=text
        raw=canonical(w);upper=len(raw.encode())+256
        if upper>min(remaining_input,96000):raise EpisodeLimit('INPUT_BUDGET_AFTER_MEMORY')
        if w['max_tokens']>remaining_output:raise EpisodeLimit('OUTPUT_BUDGET')
        b['input_token_upper']=upper
        audit={'arm':arm,'wire_sha256':sha(raw.encode()),'wire_bytes':len(raw.encode()),
            'serialized_wire_tokens':self.count(raw),'input_reservation_upper':upper,'injection_tokens':self.count(text),
            'injection_bytes':len(text.encode()),'tokenizer_sha256':self.tokenizer_sha,
            'token_scope':'Local actual tokenizer on serialized wire; provider native-tool framing is not locally verifiable. Reservation retains inherited conservative byte upper.'}
        return w,b,audit
    def bind(self,send,selection,arm,archive):
        """Wrap run_router request callback; no controller or schema mutation."""
        archive=Path(archive);archive.mkdir(parents=True,exist_ok=False)
        (archive/'Retrieval_Audit.json').write_text(canonical(selection))
        used={'input':0,'output':0}
        def request(w,b,index,stage):
            w,new_bound,a=self.wrap(w,b,selection,arm,200000-used['input'],32000-used['output'])
            b.update(new_bound) # same bound object subsequently checked by frozen router
            (archive/f'{index}_Actual_Wire.json').write_text(canonical(w))
            (archive/f'{index}_Capacity.json').write_text(canonical(a))
            raw=send(w,b,index,stage)
            u=raw['usage'];used['input']+=u['prompt_tokens'];used['output']+=u['completion_tokens']
            if used['input']>200000 or used['output']>32000:raise ValueError('SHARED_TOKEN_BUDGET')
            return raw
        return request
