"""Stage adapter over the byte-identical episode/request accounting foundation."""
from pathlib import Path
from .accounting import Accounts as CoreAccounts, CAP, summarize_budget
from .state import lock,atomic
from .safety_runtime.spreadsheet_budget_v2 import UsageUpperBudget
ACTOR_CAP=8000000
class Accounts(CoreAccounts):
    def __init__(self,folder,stage):
        self.folder=Path(folder);self.folder.mkdir(parents=True,exist_ok=True)
        self.stage=stage;self.outer=self.folder/'phase2.lock';d=stage.reload()
        book=UsageUpperBudget(self.folder/'phase2_actor_ledger.jsonl',run_id='phase2_actor',protocol_hash=d['freeze_sha'],max_calls=80*32,max_tokens=80*232000,max_tools=80*33,max_cost_microusd=ACTOR_CAP,token_rate_microusd_per_million=0,tool_cost_upper_microusd=0,max_tool_milliseconds=80*33*120000,tool_milliseconds_upper=120000,wall_seconds=d['deadline']-d['start'],clock=lambda:d['start'],model_rates={'actor':[300000,1200000]})
        book.clock=stage.clock;self.books={'actor':book}
    def requests(self,role):
        if role!='actor':raise PermissionError('PHASE2_TEACHER_DISABLED')
        return super().requests(role)
    def reserve(self,role,*args,**kwargs):
        if role!='actor':raise PermissionError('PHASE2_TEACHER_DISABLED')
        return super().reserve(role,*args,**kwargs)
    def check_batch_admission(self):
        d=self.stage.reload()
        if d['stopped'] or d['batch'] is not None or d['episodes']:raise ValueError('PHASE2_BATCH_ALREADY_STARTED_OR_STOPPED')
        if ACTOR_CAP-self.occupied()<80*CAP:raise ValueError('BATCH_BALANCE')
        if self.stage.remaining()<36000:raise ValueError('PHASE2_WINDOW_36000')
    def open_episode(self,e):
        with lock(self.outer):
            d=self.stage.reload()
            if e in d['episodes'] or len(d['episodes'])>=80 or not d['batch'] or d['stopped'] or ACTOR_CAP-self.occupied()<CAP or self.stage.remaining()<640:raise ValueError('EPISODE_ADMISSION')
            now=self.stage.clock();d['episodes'][e]={'state':'ACTIVE','start':now,'deadline':min(now+1800,d['deadline'])};atomic(self.stage.path,d)
    def budget_snapshot(self):
        with lock(self.outer):return summarize_budget({'actor':self.requests('actor')},self.stage.reload()['episodes'],{'actor':ACTOR_CAP})
