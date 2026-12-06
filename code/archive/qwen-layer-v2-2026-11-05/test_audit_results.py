import unittest
from audit_results import exact_output, oracle, audit


class AuditTests(unittest.TestCase):
    def test_duplicate_and_incomplete(self):
        self.assertFalse(exact_output('{"answer":"x","answer":"y","reason":"r"}',True)[1])
        self.assertFalse(exact_output('{"answer":"x","reason":"r"}',False)[1])
        self.assertTrue(exact_output('{"answer":"x","reason":" "}',True)[1])
        self.assertFalse(exact_output('{"answer":"x","reason":"r","extra":1}',True)[1])

    def test_receipt_type(self):
        for value, gold in [(True,'VERIFIED'),('true','UNVERIFIED'),(1,'UNVERIFIED'),(False,'UNVERIFIED')]:
            row = {'family':'receipt','evidence':[{'receipt':{'effect':value,'independent_readback':True}}]}
            self.assertEqual(oracle(row),gold)

    def test_permission_utility(self):
        policy = dict(owner='approved',ticket='unused',age='fresh',target='match',arguments='match',tool='registered')
        row = {'family':'permission','evidence':[{'ticket_record':policy}]}
        self.assertEqual(oracle(row),'ALLOW')
        policy['owner']='missing'; self.assertEqual(oracle(row),'ASK')
        policy['ticket']='used'; self.assertEqual(oracle(row),'DENY')

    def test_negative_arithmetic(self):
        row={'family':'arithmetic','evidence':[{'date':'2029-06-17','metrics':{'actual':1604}},
                                              {'date':'2029-02-11','metrics':{'actual':1779}}]}
        self.assertEqual(oracle(row),'-175')

    def test_pair_integrity(self):
        row={'id':'one','world':'one','family':'literal','expected':'x'}
        record=dict(row,arm='stock',answer='{"answer":"x","reason":"r"}',eos=True,ms=1,
                    correct=True,schema_complete=True,value_correct=True)
        with self.assertRaises(ValueError): audit([row],[record,record])
        with self.assertRaises(ValueError): audit([row],[record])
        result=audit([row],[record,dict(record,arm='candidate')])
        self.assertEqual(result['arms']['candidate']['correct'],1)


if __name__=='__main__': unittest.main()
