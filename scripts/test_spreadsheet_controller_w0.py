import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'FlowEvo/src'))
from failure_evo.spreadsheet_domain import *
RUN=ROOT/'runs/spreadsheet_workflow_w0_20261201';OUT=RUN/'controller_zero_api'
def main():
 OUT.mkdir(exist_ok=False)
 image=json.loads((RUN/'zero_api/Acceptance.json').read_text())['image'];pool=DockerPool(image,RUN/'zero_api/slots',1)
 public={'id':'fixture','instruction':'Put the sum of A1:A5 in B1. Save a completed workbook.','instruction_type':'Cell-Level Manipulation','answer_position':'Sheet!B1'}
 answers=[{'action':'bash','command':"python - <<'END'\nimport openpyxl\nw=openpyxl.load_workbook('/input/input.xlsx');w.active['B1']='=SUM(A1:A5)';w.save('/workspace/output.xlsx')\nEND"},{'action':'bash','command':"python -c \"from pathlib import Path; assert Path('/workspace/output.xlsx').exists(); print('file persisted')\""},{'action':'finish','output_path':'/workspace/output.xlsx'}]
 def mock(wire,bound,index):
  assert not any('golden' in m['content'] for m in wire['messages'])
  if index==1:assert 'COMPLETED' in wire['messages'][-1]['content']
  return {'model':'MOCK_NO_NETWORK','choices':[{'message':{'content':canonical(answers[index])},'finish_reason':'stop'}],'usage':{'prompt_tokens':100,'completion_tokens':100}}
 with DockerEpisode(pool,RUN/'zero_api/actor_input',OUT/'container') as sess:
  result=run_episode(public,sess,mock,OUT/'episode')
 assert result['status']=='LOCKED_UNSCORED' and result['requests']==3 and result['tool_calls']==2
 score=score_output(pool,RUN/'zero_api/fixture/golden.xlsx',result['output_path'],public,OUT/'private_score',RUN/'upstream/evaluation.py')
 assert score['verdict']=='PASS'
 # Cumulative limits and terminal formats do not receive a free retry.
 class FakeSession:
  remaining=100;calls=0
  def artifact(self,p):return None
 def truncated(w,b,i):return {'choices':[{'message':{'content':'{"action":'},'finish_reason':'length'}],'usage':{'prompt_tokens':1,'completion_tokens':w['max_tokens']}}
 exhausted=run_episode(public,FakeSession(),truncated,OUT/'truncation')
 assert exhausted['status']=='FAIL' and exhausted['output_tokens']==32000 and exhausted['requests']==4
 from failure_evo.runtime import BudgetExhausted
 def no_money(*a):raise BudgetExhausted('fixture')
 stopped=run_episode(public,FakeSession(),no_money,OUT/'budget_stop');assert stopped['status']=='INCOMPLETE' and stopped['requests']==0
 (OUT/'Acceptance.json').write_text(json.dumps({'passed':True,'real_model_requests':0,'mock_responses':7,'docker_jobs':2,'persistent_workspace':True,'return_delivered_to_next_request':True,'candidate_recalculated_and_officially_scored':'PASS','truncation_budget_result':'FAIL','global_budget_result':'INCOMPLETE'},indent=2))
 print('CONTROLLER_ZERO_API_PASS')
if __name__=='__main__':main()
