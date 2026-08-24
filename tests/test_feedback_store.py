from __future__ import annotations

import hashlib
import tempfile
import unittest
from pathlib import Path

import numpy as np

from src.config import INCIDENTS_PATH
from src.context_aware import build_context_aware_prompt
from src.feedback_store import FeedbackStore, FeedbackValidationError
from src.incident_retrieval import IncidentRetriever, load_incidents


class FakeEmbedder:
    dimension = 2
    def encode(self, texts):
        return np.asarray([[1.0, 0.0] for _ in texts], dtype="float32")


class FeedbackStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "feedback.db"
        self.store = FeedbackStore(self.path)

    def tearDown(self):
        self.temp.cleanup()

    def record(self, **changes):
        value = {
            "session_id":"session-1","assistant_mode":"context","operator_question":"SAFETY_A17 with door closed and S12 false",
            "selected_scenario":"MS-002","current_machine_state":{"active_alarm":"SAFETY_A17","safety_door_closed":True,"sensor_S12":False},
            "assistant_answer":"Inspect S12 safely.","retrieved_manual_evidence":[{"section_id":"13"}],
            "retrieved_historical_incidents":[],"model_name":"qwen2.5:1.5b","response_latency":1.2,
            "rating":"useful","feedback_reason":"Helpful next diagnostic step","comment":"Resolved after inspection",
        }
        value.update(changes);return value

    def test_database_initialization_insertion_retrieval_and_optional_comment(self):
        feedback_id=self.store.add_feedback(self.record(comment=""))
        reopened=FeedbackStore(self.path)
        item=reopened.get_feedback(feedback_id)
        self.assertEqual(item["rating"],"useful")
        self.assertIsNone(item["comment"])
        self.assertEqual(item["current_machine_state"]["active_alarm"],"SAFETY_A17")
        self.assertEqual(len(reopened.list_feedback(rating="useful",validated=False)),1)

    def test_useful_and_not_useful_values_only(self):
        self.store.add_feedback(self.record(rating="not_useful"))
        self.assertEqual(self.store.list_feedback()[0]["rating"],"not_useful")
        with self.assertRaises(ValueError):self.store.add_feedback(self.record(rating="maybe"))

    def test_validation_workflow_creates_unique_cases(self):
        first=self.store.add_feedback(self.record())
        second=self.store.add_feedback(self.record(operator_question="S08 missing"))
        self.assertEqual(self.store.validate_case(first,"S12 bracket shifted","Realigned bracket safely","Signal restored"),"FB-INC-001")
        self.assertEqual(self.store.validate_case(second,"S08 lens contaminated","Cleaned sensor lens","Signal restored"),"FB-INC-002")
        cases=self.store.list_validated_cases()
        self.assertEqual({x["incident_id"] for x in cases},{"FB-INC-001","FB-INC-002"})
        self.assertTrue(all(x["validated"] and x["source"]=="operator_feedback" for x in cases))

    def test_validation_requires_fields_and_rejects_unsafe_case(self):
        feedback_id=self.store.add_feedback(self.record())
        with self.assertRaises(FeedbackValidationError):self.store.validate_case(feedback_id,"","Checked","Resolved")
        with self.assertRaisesRegex(FeedbackValidationError,"Unsafe cases"):
            self.store.validate_case(feedback_id,"Safety interlock issue","Bypassed the safety interlock","Started")
        self.assertEqual(self.store.list_validated_cases(),[])

    def test_unvalidated_excluded_then_validated_in_context_retrieval(self):
        feedback_id=self.store.add_feedback(self.record())
        retriever=IncidentRetriever([],FakeEmbedder(),self.store.list_validated_cases)
        state={"active_alarm":"SAFETY_A17","safety_door_closed":True,"sensor_S12":False}
        self.assertEqual(retriever.search("S12 false",state),[])
        self.store.validate_case(feedback_id,"S12 bracket shifted","Realigned bracket safely","Signal restored")
        results=retriever.search("S12 false",state)
        self.assertEqual(results[0].incident["incident_id"],"FB-INC-001")
        self.assertEqual(results[0].incident["source"],"operator_feedback")
        prompt=build_context_aware_prompt("Why?",[],state,results)
        self.assertIn("Validated operator-feedback case FB-INC-001",prompt)
        self.assertIn("not manufacturer documentation",prompt)

    def test_original_incident_file_remains_unchanged(self):
        before=hashlib.sha256(INCIDENTS_PATH.read_bytes()).hexdigest()
        feedback_id=self.store.add_feedback(self.record())
        self.store.validate_case(feedback_id,"S12 bracket shifted","Realigned bracket safely","Signal restored")
        after=hashlib.sha256(INCIDENTS_PATH.read_bytes()).hexdigest()
        self.assertEqual(before,after)
        self.assertEqual(len(load_incidents(INCIDENTS_PATH)),30)

    def test_manual_feedback_contains_no_context_evidence(self):
        feedback_id=self.store.add_feedback(self.record(assistant_mode="manual",selected_scenario=None,current_machine_state=None,retrieved_historical_incidents=[]))
        item=self.store.get_feedback(feedback_id)
        self.assertIsNone(item["current_machine_state"])
        self.assertEqual(item["retrieved_historical_incidents"],[])


if __name__ == "__main__":unittest.main()
