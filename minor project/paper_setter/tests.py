import json
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import Client, TestCase

from .ai_engine import extract_topics_from_text, find_semantic_duplicates
from .models import ExamPaper, PaperFeedback, Question, Subject


class ExamForgeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_examforge")

    def setUp(self):
        self.client = Client()

    def test_seed_data_loaded(self):
        self.assertGreaterEqual(Subject.objects.count(), 7)
        self.assertGreaterEqual(Question.objects.filter(question_type="Case-Based").count(), 5)

    def test_nlp_topic_extraction_and_semantic_duplicate(self):
        text = (
            "Unit 1: Process Scheduling and CPU Scheduling\n"
            "Deadlock avoidance using Banker's Algorithm, semaphores, and virtual memory paging."
        )
        topics = extract_topics_from_text(text)
        self.assertTrue(len(topics) > 0)

        corpus = [{"id": 1, "text": "Explain Banker's Algorithm for deadlock avoidance.", "source": "Bank"}]
        dup = find_semantic_duplicates("Explain deadlock avoidance using Banker's Algorithm.", corpus, threshold=0.45)
        self.assertTrue(dup["max_similarity"] > 45.0)

    def test_trial_end_to_end_workflow_case_based_and_exports(self):
        # 1. Start Free Trial
        r = self.client.post("/api/trial/start/")
        self.assertEqual(r.status_code, 200)

        # Trial users cannot access Blueprints or Profile (registered-only)
        self.assertEqual(self.client.get("/api/blueprints/").status_code, 403)
        self.assertEqual(self.client.get("/api/profile/").status_code, 403)

        # 2. Create first trial paper with custom subject & Case-Based section
        r = self.client.post(
            "/api/papers/",
            data=json.dumps({
                "title": "Quantum Mechanics Mid-Term",
                "subject_name_custom": "Quantum Mechanics",
                "subject_code_custom": "PHY-302",
                "duration_mins": 90,
                "sections_config": [
                    {"name": "Section A: MCQs", "question_type": "MCQ", "count": 2, "compulsory_count": 2, "marks_per_q": 2},
                    {"name": "Section B: Case-Based", "question_type": "Case-Based", "count": 1, "compulsory_count": 1, "marks_per_q": 10},
                ],
            }),
            content_type="application/json",
        )
        self.assertEqual(r.status_code, 201)
        paper_id = r.json()["paper"]["id"]

        # 3. Ingest arbitrary file type (.csv) + syllabus notes
        csv_file = SimpleUploadedFile("syllabus.csv", b"Topic,Unit\nWave-Particle Duality,Unit 1\nSchrodinger Equation,Unit 2\n")
        r = self.client.post(
            f"/api/papers/{paper_id}/syllabus/",
            data={
                "files": csv_file,
                "pasted_text": "Quantum tunneling, Heisenberg Uncertainty Principle, Quantum Superposition",
            },
        )
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.json()["paper"]["syllabus_docs"]), 2)

        # 4. Generate questions (including Case-Based for custom subject)
        r = self.client.post(
            f"/api/papers/{paper_id}/generate/",
            data=json.dumps({"difficulty_mix": {"Easy": 40, "Medium": 40, "Hard": 20}}),
            content_type="application/json",
        )
        self.assertEqual(r.status_code, 200)
        qs = r.json()["paper"]["questions"]
        self.assertEqual(len(qs), 3)
        self.assertTrue(any(q["question_type"] == "Case-Based" for q in qs))

        # 5. Shuffle SET B & enable rubric
        r = self.client.post(f"/api/papers/{paper_id}/shuffle/", data="{}", content_type="application/json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["paper"]["set_label"], "SET B")

        r = self.client.patch(
            f"/api/papers/{paper_id}/",
            data=json.dumps({"include_marking_scheme": True}),
            content_type="application/json",
        )
        self.assertEqual(r.status_code, 200)

        # 6. Export PDF & DOCX
        pdf_resp = self.client.get(f"/api/papers/{paper_id}/export/pdf/")
        self.assertEqual(pdf_resp.status_code, 200)
        self.assertEqual(pdf_resp["Content-Type"], "application/pdf")
        self.assertTrue(pdf_resp.content.startswith(b"%PDF"))

        docx_resp = self.client.get(f"/api/papers/{paper_id}/export/docx/")
        self.assertEqual(docx_resp.status_code, 200)
        self.assertIn("wordprocessingml", docx_resp["Content-Type"])

        # 7. Submit feedback
        fb = self.client.post(
            f"/api/papers/{paper_id}/feedback/",
            data=json.dumps({"rating": 5, "comments": "Great balance!"}),
            content_type="application/json",
        )
        self.assertEqual(fb.status_code, 200)
        self.assertEqual(PaperFeedback.objects.count(), 1)

        # 8. Enforce 2-paper trial limit
        r2 = self.client.post("/api/papers/", data=json.dumps({"title": "Second Trial Paper"}), content_type="application/json")
        self.assertEqual(r2.status_code, 201)
        r3 = self.client.post("/api/papers/", data=json.dumps({"title": "Third Trial Paper"}), content_type="application/json")
        self.assertEqual(r3.status_code, 403)
        self.assertTrue(r3.json().get("trial_limit_reached"))

    def test_faculty_registration_profile_and_isolation(self):
        r = self.client.post(
            "/api/auth/register/",
            data=json.dumps({
                "full_name": "Dr. Aarya Solanki",
                "institution": "Greenfield Institute of Technology",
                "department": "Computer Science",
                "email": "aarya@greenfield.edu",
                "password": "password123",
            }),
            content_type="application/json",
        )
        self.assertEqual(r.status_code, 200)
        state = self.client.get("/api/state/").json()
        self.assertTrue(state["authenticated"])
        self.assertEqual(state["profile"]["full_name"], "Dr. Aarya Solanki")

        # Registered user can access and update Profile & Blueprints
        prof_res = self.client.patch(
            "/api/profile/",
            data=json.dumps({
                "full_name": "Prof. Aarya Solanki",
                "designation": "Head of Department",
                "institution": "National Tech University",
            }),
            content_type="application/json",
        )
        self.assertEqual(prof_res.status_code, 200)
        self.assertEqual(prof_res.json()["profile"]["designation"], "Head of Department")
        self.assertEqual(self.client.get("/api/blueprints/").status_code, 200)

        # Create a paper owned by user 1
        p = self.client.post("/api/papers/", data=json.dumps({"title": "User 1 Confidential Paper"}), content_type="application/json")
        self.assertEqual(p.status_code, 201)

        # New client cannot see User 1's paper
        other_client = Client()
        other_client.post("/api/trial/start/")
        other_papers = other_client.get("/api/papers/").json()["papers"]
        self.assertEqual(len(other_papers), 0)
        self.assertEqual(ExamPaper.objects.count(), 1)
