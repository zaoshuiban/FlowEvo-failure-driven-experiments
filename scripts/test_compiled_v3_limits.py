"""No workers/API: mock exhaustion, unknown propagation, cache metadata check."""
import sys
sys.argv=['test_compiled_v3.py','zero_api_limits']
import test_compiled_v3 as t
from unittest.mock import patch


class FakeSession:
    def __init__(self,*args,**kwargs):pass
    def __enter__(self):return self
    def __exit__(self,*args):pass
    def workspace_state(self):return {'files':[],'status':'COMPLETE','fingerprint':'empty'}


def main():
    t.ZERO.mkdir(exist_ok=False)
    source=t.OUT/'zero_api_retry01/fixtures'
    pool=t.DockerPool(t.IMAGE,t.ZERO/'slots',1);observed=[]
    def request(w,b,index,stage):
        assert index==len(observed);observed.append(stage)
        assert w['max_tokens']<=8192 and b['input_token_upper']>=len(t.canonical(w).encode())
        return t.response('deliver_workflow' if stage=='compiled' else 'unknown_tool',{})
    with patch.object(t.v3.v2,'CompiledEpisode',FakeSession),patch('failure_evo.model_api.configured_api_key',side_effect=AssertionError('ZERO_API')):
        r=t.v3.run_router(t.PUBLIC,source,pool,request,t.ZERO/'exhausted')
        assert r['status']=='FAIL' and r['reason']=='FALLBACK_REQUESTS_EXHAUSTED'
        assert observed==['compiled']*3+['fallback']*16
        assert r['requests']==19 and r['input']==190 and r['output']==190
        assert r['local_dispatches']==0
        attempted=[]
        def unknown(*args):attempted.append(1);raise RuntimeError('SEND_UNKNOWN_FIXTURE')
        try:t.v3.run_router(t.PUBLIC,source,pool,unknown,t.ZERO/'unknown')
        except RuntimeError as e:assert str(e)=='SEND_UNKNOWN_FIXTURE'
        else:raise AssertionError('UNKNOWN_SWALLOWED')
        assert len(attempted)==1 and not (t.ZERO/'unknown/fallback').exists()
    assert not t.checks.explicit_empty_string_caches(source/'new_blank.xlsx')
    actual=t.OUT/'zero_api_final/new_blank/check_000/worker/recalc_candidate/candidate.xlsx'
    assert 'Sheet!A1' in t.checks.explicit_empty_string_caches(actual)
    t.save(t.ZERO/'Acceptance.json',{'passed':True,'tests':3,'model_requests':0,'local_dispatches':0,
        'mock_global_requests':r['requests'],'unknown_mock_attempts':len(attempted),
        'raw_missing_cache_distinguished_from_recalculated_empty_string':True})
    print(t.canonical({'passed':True,'mock_requests':r['requests'],'real_model_or_worker_requests':0}))


if __name__=='__main__':main()
