import json
from projection import project,ProjectionError

def run():
    checks=[]
    for wraps in (1,2,3):
        content={'instruction':'Synthetic public task','input_file':'input.xlsx','answer_position':'I2:J7','gold':99}
        for _ in range(wraps): content=json.dumps(content)
        raw=json.dumps({'messages':[{'role':'user','content':content}]}).encode()
        out=project(raw); encoded=json.dumps(out["projection"])
        assert all(s not in encoded for s in ('answer_position','I2:J7','gold','99'))
        assert out['projection']['instruction']=='Synthetic public task'
        assert len(out['raw_file_sha256'])==len(out['projected_sha256'])==64
        p=project(raw,True)['projection']
        assert set(p)=={'matched_safe_keys','dropped_non_allowlist_count'}
        assert p['matched_safe_keys']==['input_file','instruction'] and p['dropped_non_allowlist_count']==2
    for raw in (b'{"instruction":"a","instruction":"b"}',b'{"instruction":NaN}'):
        try: project(raw)
        except ProjectionError: pass
        else: raise AssertionError('fail closed')
    return [{'test':'nested_projection','status':'PASS'},{'test':'safe_key_probe','status':'PASS'}]
if __name__=='__main__':
    import pathlib,sys
    p=pathlib.Path(sys.argv[1]); p.write_text(json.dumps(run(),indent=2)+'\n')
    print('PASS '+str(p))
