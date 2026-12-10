"""Opt-in usage-based upper-cost reconciliation; historical ledgers unchanged."""
from .persistent_budget import PersistentBudget
from .runtime import BudgetExhausted
class UsageUpperBudget(PersistentBudget):
 @staticmethod
 def _state(rows):
  requests,shards=PersistentBudget._state(rows)
  for row in rows:
   if row['kind']=='USAGE_UPPER_RECONCILED':
    p=row['payload'];requests[p['request_id']].update(status='settled',usage_upper=p,settlement={'tokens':p['input_tokens']+p['output_tokens']})
  return requests,shards
 def _totals(self,rows):
  total=super()._totals(rows);requests,_=self._state(rows)
  for r in requests.values():
   if 'usage_upper' in r:total['cost']+=r['usage_upper']['cost_upper_microusd']-r['cost_upper_microusd']
  return total
 def reconcile_usage(self,key,usage,*,response_sha256):
  if not response_sha256:raise ValueError('DURABLE_RESPONSE_IDENTITY_REQUIRED')
  i=usage.get('prompt_tokens');o=usage.get('completion_tokens');t=usage.get('total_tokens')
  if any(type(x)!=int or x<0 for x in [i,o,t]) or t!=i+o:raise ValueError('INVALID_USAGE')
  with self._locked() as rows:
   requests,_=self._state(rows);r=requests[key]
   if r['status'] in ('not_sent','unknown'):raise ValueError('UNCONFIRMED_REQUEST_CANNOT_RELEASE_RESERVE')
   if r['kind']!='model' or i>r['input_upper'] or o>r['output_upper']:raise BudgetExhausted('USAGE_OUTSIDE_RESERVATION')
   rates=self.config['model_rates'][r['capability']]
   cost=(i*rates[0]+o*rates[1]+999999)//1000000
   if cost>r['cost_upper_microusd']:raise BudgetExhausted('COST_OUTSIDE_RESERVATION')
   p=dict(request_id=key,input_tokens=i,output_tokens=o,cost_upper_microusd=cost,response_sha256=response_sha256,price_rates=rates,method='ACTUAL_USAGE_ALL_INPUT_CACHE_MISS_FROZEN_PEAK',invoice_actual=None)
   if 'usage_upper' in r:
    if r['usage_upper']!=p:raise ValueError('CONFLICTING_USAGE_RECONCILIATION')
    return
   if r['status']=='settled':raise ValueError('LEGACY_SETTLEMENT_NOT_REWRITTEN')
   self._append(rows,'USAGE_UPPER_RECONCILED',p)
