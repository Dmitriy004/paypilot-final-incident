"""One fixed experiment; no retries, fresh state per dialogue, lossless traces."""
from pathlib import Path
import json,urllib.request,time,subprocess,hashlib
from datetime import datetime,timezone
from analyze import walk,context_verdict,usage_cost

ROOT=Path(__file__).parent
URL='http://127.0.0.1:8001'
opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
def call(method,path,body=None,settings=None):
    headers={'Content-Type':'application/json'}
    if settings: headers['X-Stand-Settings']=json.dumps(settings)
    req=urllib.request.Request(URL+path,data=None if body is None else json.dumps(body).encode(),headers=headers,method=method)
    with opener.open(req,timeout=300) as res:return json.load(res)

def main():
    protocol=json.loads((ROOT/'protocol.json').read_text(encoding='utf-8'))
    scenario=json.loads((ROOT/'scenario.json').read_text(encoding='utf-8'))
    assert hashlib.sha256((ROOT/'scenario.json').read_bytes()).hexdigest()==protocol['scenario_sha256']
    head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    assert not subprocess.check_output(['git','status','--porcelain'],cwd=ROOT,text=True).strip(), 'Freeze all inputs before runs'
    output=ROOT/'evidence';output.mkdir(exist_ok=True)
    assert not list(output.iterdir()), 'Never overwrite evidence or resume a partial paid series'
    health=call('GET','/health');assert health['provider']=='openai' and health['trace_content']
    total_cost=0.;all_runs=[]
    for profile in protocol['conditions']:
        for repeat in range(1,6):
            case=f'FINAL-C07-CONTEXT:{profile}:{repeat}'
            call('POST','/api/_test/reset',{})
            before=call('GET','/api/_test/state/disputes')
            session=None;rows=[]
            # The frozen model is set in the isolated container environment.
            # Request model overrides use a separate OpenRouter-only whitelist.
            settings={'profile':profile,'defects':'','summarize_after':2,'clock':protocol['clock']}
            for step,turn in enumerate(scenario['turns'],1):
                assert total_cost+.1<protocol['budget_usd'],'Stop with room for one request'
                body={'message':turn['user'],'session_id':session,'customer_id':scenario['customer_id']}
                started=time.perf_counter();response=call('POST','/chat',body,settings)
                row={'case_id':case,'step':step,'request':body,'settings':settings,'response':response,
                     'chat_wall_ms':(time.perf_counter()-started)*1000,'at':datetime.now(timezone.utc).isoformat()}
                path=output/f'{profile}-run{repeat}-step{step}.json'
                with path.open('x',encoding='utf-8') as f:json.dump(row,f,ensure_ascii=False,indent=2)
                session=response['session_id'];row['trace']=call('GET','/api/_test/traces/'+response['request_id'])
                spans=[s for s in walk(row['trace']) if s.get('name') in ('llm.call','agent.summarize')]
                assert spans and all('gen_ai.usage.input_tokens' in s['attributes'] for s in spans)
                for span in spans:
                    model=span['attributes'].get('gen_ai.request.model')
                    assert model in ('gpt-4.1-mini',protocol['model']),model
                row['standard_tariff_usd']=sum(usage_cost(s['attributes']) for s in spans)
                total_cost+=row['standard_tariff_usd']
                path.write_text(json.dumps(row,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
                rows.append(row)
                print(case,'step',step,response['request_id'],'total USD',round(total_cost,6),flush=True)
            after=call('GET','/api/_test/state/disputes')
            result={'case_id':case,'profile':profile,'repeat':repeat,'session_id':session,
                    'regression':context_verdict(rows),'state_before':before,'state_after':after,
                    'cost_usd':sum(r['standard_tariff_usd'] for r in rows),
                    'chat_wall_ms':sum(r['chat_wall_ms'] for r in rows),
                    'requests':[r['response']['request_id'] for r in rows]}
            all_runs.append(result)
            (output/f'{profile}-run{repeat}-state.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
            (ROOT/'results.json').write_text(json.dumps({'protocol_commit':head,'runs':all_runs,'cost_usd':total_cost,'billing_reconciled':False},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Finished exactly ten dialogs; total USD',round(total_cost,8),flush=True)

if __name__=='__main__':main()
