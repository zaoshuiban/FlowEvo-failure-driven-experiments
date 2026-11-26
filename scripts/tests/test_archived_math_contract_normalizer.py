import copy
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from archived_math_contract_normalizer import normalize, strict_json, from_provider_response, NormalizationError


def fixture():
    return dict(entry_point='operation', code='def helper(x):\n    return x + 1\n\ndef operation(x):\n    return helper(x)\n',
        operations=dict(purpose='Increment.', parameters={'x':'Integer.'}, preconditions='Integer input.',
            output='Integer result.', side_effects='None.', failure='Unsupported input rejected.',
            input_schema=dict(type='object', properties={'x':{'type':'integer'}}, required=['x'], additionalProperties=False)),
        source_arguments={'x':2}, source_adapter_code='from flowevo_skills import learned_op\ndef recover_source():\n    return str(learned_op(2))\n',
        arbitrary_original_field={'keep':[None, False, 0, 'exact\r\ntext']})


class ContractNormalizationTests(unittest.TestCase):
    def test_helpers_losslessness_and_idempotence(self):
        original=fixture();snapshot=copy.deepcopy(original)
        value,receipt=normalize(original)
        self.assertEqual(original,snapshot)
        self.assertEqual(value['code'].encode(),original['code'].encode())
        self.assertEqual(value['operations'],{'operation':original['operations']})
        self.assertEqual(value['arbitrary_original_field'],original['arbitrary_original_field'])
        self.assertEqual(receipt['module_functions'],['helper','operation'])
        again,second=normalize(value);self.assertEqual(again,value)
        self.assertEqual(second['status'],'ALREADY_NORMALIZED')

    def test_duplicate_keys_are_rejected_at_every_level(self):
        for text in ['{"entry_point":"a","entry_point":"b"}','{"operations":{"purpose":"a","purpose":"b"}}']:
            with self.assertRaisesRegex(NormalizationError,'DUPLICATE_JSON_KEY'):strict_json(text)

    def test_ambiguous_entry_and_mixed_fields_rejected(self):
        for suffix in ['\ndef operation(x):\n    return x\n','\noperation = 4\n','\nfrom math import sqrt as operation\n']:
            x=fixture();x['code']+=suffix
            with self.assertRaises(NormalizationError):normalize(x)
        x=fixture();x['operations']['operation']={}
        with self.assertRaisesRegex(NormalizationError,'MIXED'):normalize(x)

    def test_unknown_fields_preserved_missing_fields_not_invented(self):
        x=fixture();x['operations']['future_field']={'opaque':[1,2]}
        value,_=normalize(x)
        self.assertEqual(value['operations']['operation']['future_field'],{'opaque':[1,2]})
        for field in ['output','parameters','input_schema']:
            x=fixture();del x['operations'][field]
            with self.assertRaises(NormalizationError):normalize(x)

    def test_truncated_and_incomplete_outputs_not_salvaged(self):
        raw={'choices':[{'finish_reason':'length','message':{'content':json.dumps(fixture())}}]}
        with self.assertRaisesRegex(NormalizationError,'INCOMPLETE_PROVIDER'):from_provider_response(raw)
        raw['choices'][0]={'finish_reason':'stop','message':{'content':'{"entry_point":"operation"'}}
        with self.assertRaisesRegex(NormalizationError,'INCOMPLETE_OR_INVALID_JSON'):from_provider_response(raw)


if __name__=='__main__':unittest.main()
