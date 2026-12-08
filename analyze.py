"""Frozen context regression and token estimator, independent of final answers."""
def walk(span):
    yield span
    for child in span.get('children',[]):
        yield from walk(child)

def context_verdict(rows):
    summaries=[]
    for row in rows:
        for span in walk(row['trace']):
            if span.get('name')!='agent.summarize':
                continue
            attrs=span['attributes']
            fields={key:all(value in str(attrs.get(key,'')) for value in ('TX-0401','duplicate_charge'))
                    for key in ('summary.input','summary.text')}
            summaries.append({'request_id':row.get('response',{}).get('request_id'),
                              'span_id':span.get('span_id'), 'fields':fields})
    return {'passed': bool(summaries) and all(all(s['fields'].values()) for s in summaries),
            'summary_count':len(summaries),'summaries':summaries}

def usage_cost(attrs):
    total=attrs['gen_ai.usage.input_tokens']
    cached=attrs.get('gen_ai.usage.cache_read_input_tokens',0)
    output=attrs['gen_ai.usage.output_tokens']
    assert 0<=cached<=total
    return ((total-cached)*.4+cached*.1+output*1.6)/1_000_000
