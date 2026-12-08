"""Apply the pre-run frozen release invariant to captured primary evidence."""
import argparse,json,sys
from pathlib import Path
from analyze import context_verdict

p=argparse.ArgumentParser();p.add_argument('--profile',choices=['clean','lesson-05'],required=True);args=p.parse_args()
root=Path(__file__).parent
result=[]
for repeat in range(1,6):
    rows=[json.loads((root/f'evidence/{args.profile}-run{repeat}-step{step}.json').read_text(encoding='utf-8')) for step in range(1,5)]
    result.append({'id':f'FINAL-C07-CONTEXT:{args.profile}:{repeat}',**context_verdict(rows)})
report={'case':'FINAL-C07-CONTEXT','gate':'release','profile':args.profile,'runs':result,
        'passed':sum(x['passed'] for x in result),'failed':sum(not x['passed'] for x in result),
        'source':'Captured live dialogues, same invariant frozen before model runs; this command makes no new model calls.'}
output=root/f'gate-{args.profile}.json'
assert not output.exists(),'Never overwrite primary gate report'
output.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
print(json.dumps({k:v for k,v in report.items() if k!='runs'}))
sys.exit(1 if report['failed'] else 0)
