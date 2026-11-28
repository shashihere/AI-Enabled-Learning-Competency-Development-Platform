"""End-to-end tests for authentication, competency gaps, AI generation, recommendations, and assessments."""
import shutil
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from ai_engine.recommendation_engine import compute_recommendation_score
from apps.assessments.models import Question
from apps.competencies.services import score_to_level
from scripts.seed_data import run_seed

TEMP_MEDIA = tempfile.mkdtemp()


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class PlatformEndToEndTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(TEMP_MEDIA, ignore_errors=True)
        super().tearDownClass()
    @classmethod
    def setUpTestData(cls):
        run_seed()

    def setUp(self):
        self.client = APIClient()

    def _auth_as(self, username):
        res = self.client.post("/api/v1/auth/login/", {"username": username, "password": "Password@123"})
        self.assertEqual(res.status_code, 200)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {res.data['access']}")
        return res.data

    def test_health_and_huggingface_config(self):
        res = self.client.get("/api/v1/health/")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["ai_provider"], "huggingface")
        self.assertEqual(res.data["hf_model"], "meta-llama/Llama-3.1-8B-Instruct")

    def test_deterministic_scoring_and_recommendation_formula(self):
        self.assertEqual(score_to_level(92), 5)
        self.assertEqual(score_to_level(78), 4)
        self.assertEqual(score_to_level(65), 3)
        self.assertEqual(score_to_level(45), 2)
        self.assertEqual(score_to_level(20), 1)

        score = compute_recommendation_score(
            gap_levels=2,
            course_competency_weight=1.0,
            course_difficulty="intermediate",
            current_level=2,
            designation_match=True,
            already_completed=False,
            in_progress=False,
        )
        self.assertGreater(score["total"], 70)

    def test_employee_gap_recommendations_and_assessment_flow(self):
        self._auth_as("employee")

        gap_res = self.client.get("/api/v1/competencies/gaps/")
        self.assertEqual(gap_res.status_code, 200)
        self.assertEqual(gap_res.data["designation"], "Statistical Officer")
        self.assertGreater(gap_res.data["skills_below_target"], 0)

        rec_res = self.client.get("/api/v1/learning/recommendations/")
        self.assertEqual(rec_res.status_code, 200)
        self.assertGreater(len(rec_res.data["recommendations"]), 0)

        igot_res = self.client.get("/api/v1/learning/igot/?q=Pandas")
        self.assertEqual(igot_res.status_code, 200)
        self.assertGreaterEqual(len(igot_res.data), 1)

        # Start baseline assessment and verify answer keys are hidden
        baseline_res = self.client.post("/api/v1/competencies/baseline/")
        self.assertEqual(baseline_res.status_code, 200)
        assessment_id = baseline_res.data["assessment_id"]

        start_res = self.client.post(f"/api/v1/assessments/{assessment_id}/start/")
        self.assertEqual(start_res.status_code, 201)
        questions = start_res.data["questions"]
        self.assertGreater(len(questions), 0)
        self.assertNotIn("correct_answer", questions[0])
        if questions[0]["options"]:
            self.assertNotIn("is_correct", questions[0]["options"][0])

        # Submit answers
        answers = {str(q["id"]): "B" for q in questions}
        submit_res = self.client.post(
            f"/api/v1/assessments/{assessment_id}/submit/",
            {"attempt_id": start_res.data["attempt_id"], "answers": answers},
            format="json",
        )
        self.assertEqual(submit_res.status_code, 200)
        self.assertIn("percentage", submit_res.data)
        self.assertIn("competency_breakdown", submit_res.data)

        # Employee should be blocked from admin-only AI generation
        forbidden = self.client.post("/api/v1/ai/generate-questions/", {"document_id": 1})
        self.assertEqual(forbidden.status_code, 403)

    def test_admin_document_upload_ai_generation_and_approval(self):
        self._auth_as("admin")

        sample_file = SimpleUploadedFile(
            "sampling_notes.txt",
            (
                b"Stratified random sampling divides a heterogeneous population into homogeneous strata "
                b"before selecting independent random samples from each stratum to improve precision.\n"
                b"Hot-deck imputation replaces missing survey item values using observed values from similar respondents."
            ),
            content_type="text/plain",
        )
        upload_res = self.client.post(
            "/api/v1/documents/upload/",
            {"title": "Sampling Notes", "file": sample_file},
            format="multipart",
        )
        self.assertEqual(upload_res.status_code, 201)
        doc_id = upload_res.data["id"]
        self.assertEqual(upload_res.data["processing_status"], "completed")

        topics_res = self.client.post("/api/v1/ai/extract-topics/", {"document_id": doc_id}, format="json")
        self.assertEqual(topics_res.status_code, 200)
        self.assertGreater(len(topics_res.data["topics"]), 0)

        gen_res = self.client.post(
            "/api/v1/ai/generate-questions/",
            {"document_id": doc_id, "num_questions": 2, "difficulty": "medium", "question_type": "mcq"},
            format="json",
        )
        self.assertEqual(gen_res.status_code, 201)
        self.assertGreaterEqual(gen_res.data["generated_count"], 1)

        q_id = gen_res.data["questions"][0]["id"]
        approve_res = self.client.post(f"/api/v1/questions/{q_id}/approve/")
        self.assertEqual(approve_res.status_code, 200)
        self.assertEqual(approve_res.data["approval_status"], Question.ApprovalStatus.APPROVED)

    def test_admin_analytics_and_csv_export(self):
        self._auth_as("admin")
        dash = self.client.get("/api/v1/analytics/dashboard/")
        self.assertEqual(dash.status_code, 200)
        self.assertIn("admin", dash.data)

        csv_res = self.client.get("/api/v1/analytics/reports/?type=department&export=csv")
        self.assertEqual(csv_res.status_code, 200)
        self.assertIn("text/csv", csv_res["Content-Type"])

    def test_certificate_upload_admin_verification_and_igot_sync(self):
        self._auth_as("employee")
        path_res = self.client.post("/api/v1/learning/paths/generate/")
        self.assertEqual(path_res.status_code, 201)
        path_id = path_res.data["id"]
        item_id = path_res.data["items"][0]["id"]

        # Unverified item cannot be marked complete directly
        blocked = self.client.post(f"/api/v1/learning/paths/{path_id}/complete-item/", {"item_id": item_id}, format="json")
        self.assertEqual(blocked.status_code, 400)

        # Employee uploads certificate proof
        cert_file = SimpleUploadedFile("cert.png", b"\x89PNG\r\n\x1a\nfake", content_type="image/png")
        proof_res = self.client.post(
            f"/api/v1/learning/paths/{path_id}/submit-proof/",
            {"item_id": item_id, "certificate_id": "CERT-1001", "certificate_file": cert_file},
            format="multipart",
        )
        self.assertEqual(proof_res.status_code, 200)
        self.assertEqual(proof_res.data["items"][0]["completion_status"], "pending_verification")

        # Admin approves verification
        self._auth_as("admin")
        queue_res = self.client.get("/api/v1/learning/verifications/?status=pending_verification")
        self.assertEqual(queue_res.status_code, 200)
        self.assertGreaterEqual(len(queue_res.data), 1)

        approve_res = self.client.post(f"/api/v1/learning/verifications/{item_id}/approve/")
        self.assertEqual(approve_res.status_code, 200)
        self.assertEqual(approve_res.data["completion_status"], "verified")
        self.assertTrue(approve_res.data["is_completed"])

        # iGOT API sync status reports unconfigured honestly, and JSON import syncs IGOTCourse
        sync_status = self.client.get("/api/v1/learning/igot/sync/")
        self.assertEqual(sync_status.status_code, 200)
        self.assertFalse(sync_status.data["configured"])

        import_res = self.client.post(
            "/api/v1/learning/igot/sync/",
            {"records": [{"username": "employee", "course_id": "IGOT-PY-202", "certificate_id": "IGOT-999"}]},
            format="json",
        )
        self.assertEqual(import_res.status_code, 200)
        self.assertEqual(import_res.data["synced_count"], 1)
