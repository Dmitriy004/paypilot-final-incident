import unittest
from analyze import context_verdict, usage_cost

class AnalysisTests(unittest.TestCase):
    def row(self, text):
        return {'trace': {'name':'agent.request','children':[
            {'name':'agent.summarize','attributes':{'summary.input':'TX-0401 duplicate_charge 240 EUR','summary.text':text}}]}}

    def test_detects_reason_corruption_despite_transaction_surviving(self):
        self.assertFalse(context_verdict([self.row('TX-0401 service_not_rendered')])['passed'])

    def test_clean_preserves_transaction_and_reason(self):
        self.assertTrue(context_verdict([self.row('TX-0401 duplicate_charge 240 EUR')])['passed'])

    def test_no_summary_is_missing_evidence(self):
        result=context_verdict([{'trace':{'name':'agent.request','children':[]}}])
        self.assertFalse(result['passed'])
        self.assertEqual(result['summary_count'],0)

    def test_input_must_have_expected_facts(self):
        row=self.row('TX-0401 duplicate_charge')
        row['trace']['children'][0]['attributes']['summary.input']='unrelated conversation'
        self.assertFalse(context_verdict([row])['passed'])

    def test_cache_and_reasoning_are_not_double_charged(self):
        attrs={'gen_ai.usage.input_tokens':1000,'gen_ai.usage.cache_read_input_tokens':600,
               'gen_ai.usage.output_tokens':200,'gen_ai.usage.reasoning_output_tokens':100}
        self.assertAlmostEqual(usage_cost(attrs),(.4*400+.1*600+1.6*200)/1e6)

if __name__=='__main__': unittest.main()
