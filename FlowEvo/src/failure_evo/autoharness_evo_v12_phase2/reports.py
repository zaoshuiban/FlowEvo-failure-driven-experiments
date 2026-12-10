from .state import canonical
def write_report(path,r):
    a=r['arms'];t=r['paired_table'];ci=r['cluster_bootstrap_95']['intervals']['delta_rate']
    text=f"# Phase 2 results\n\nStatus: {r['status']}; mock={r['mock']}. Fixed denominator: 40 per arm.\n\n"
    text+='| Arm | PASS | FAIL | NOT_SCORED | UNVERIFIED | Cost USD (usage estimate) |\n|---|---:|---:|---:|---:|---:|\n'
    for arm,v in a.items():
        o=v['outcomes'];text+=f"| {arm} | {o.get('PASS',0)} | {o.get('FAIL',0)} | {o.get('NOT_SCORED',0)} | {o.get('UNVERIFIED',0)} | {v['cost_microusd']/1e6:.6f} |\n"
    text+=f"\nPaired table: {canonical(t)}. Exact two-sided McNemar p={r['mcnemar_exact_two_sided_p']}.\n\nCluster bootstrap 95% accuracy difference CI: {ci['low']} to {ci['high']} (rate units). Full group/seed/undefined-ratio details in JSON.\n\nEngineering targets: {canonical(r['engineering_targets'])}; joint success={r['joint_engineering_success']}. Five tasks means 12.5 percentage points, not 5 points. Statistical significance is separate.\n\n"
    text+='System outcomes and administrative unknowns are listed per episode in Phase2_Result.json. Unknown scoring is not a confirmed loss or rescue. Costs are frozen-rate usage estimates; supplier invoice_actual is null. Historical manual Compiled-v3.1 results, if cited in the final study, are descriptive only and are not a paired causal comparison. No Future stage is authorized.\n'
    path.write_text(text)
