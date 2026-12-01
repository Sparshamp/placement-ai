import unittest
from unittest.mock import patch

from app.features.job_recommendation import skill_gap_llm
from app.features.job_recommendation.tailoring import resume_tailoring


def grounded_analysis():
    return {
        "candidate": {"name": "Asha Rao"},
        "resume_excerpt": "Python developer with JavaScript and Docker project experience.",
        "resume_skills": ["Python", "JavaScript"],
        "job_breakdown": [
            {
                "title": "Backend Engineer",
                "company": "Example Co",
                "matching_skills": ["Python"],
                "missing_skills": ["Docker"],
                "job_skills": ["Python", "Docker"],
                "job_description": "Build Python APIs and deploy services with Docker.",
                "match_ratio": 0.5,
            },
            {
                "title": "Frontend Engineer",
                "company": "Other Co",
                "matching_skills": ["JavaScript"],
                "missing_skills": ["React", "CSS"],
                "job_skills": ["JavaScript", "React", "CSS"],
                "job_description": "Develop user interfaces using JavaScript, React, and CSS.",
                "match_ratio": 0.33,
            },
        ],
        "learning_path": [
            {"skill": name, "category": "Engineering", "blocks_roles": 1,
             "readiness": "start_fresh", "note": f"Rule note for {name}."}
            for name in ("Docker", "React", "CSS", "Kubernetes", "AWS", "Git")
        ],
        "repeated_gaps": [{"skill": "Docker", "blocks_roles": 2, "roles": ["Backend Engineer"]}],
        "closest_roles": [],
        "focus_track": None,
    }


class SkillGapLlmTests(unittest.TestCase):
    def test_partial_ollama_output_uses_complete_fallback(self):
        grounded = grounded_analysis()
        partial = {
            "headline": "Build toward your target roles",
            "summary": "Ollama summary only.",
            "job_advice": [{"title": "Backend Engineer", "advice": "Learn Docker."}],
        }
        with patch.object(skill_gap_llm, "_call_ollama_json", return_value=partial):
            result = skill_gap_llm.explain_with_llm(grounded)

        self.assertFalse(result["used_llm"])
        self.assertEqual(len(result["job_advice"]), 2)
        self.assertNotIn("Ollama summary only.", result["summary"])

    def test_complete_ollama_output_stays_concise_and_does_not_mix_rule_notes(self):
        grounded = grounded_analysis()
        model_result = {
            "headline": "Prioritize shared platform skills",
            "summary": "Docker is the shared gap across the roles. Build it first to strengthen both applications.",
            "job_advice": [
                {"job": "Backend Engineer", "advice": "Add Docker only after documenting relevant project use."},
                {"job": "Frontend Engineer", "advice": "Develop React and CSS through a portfolio project."},
            ],
            "strategic_learning_sequence": ["Docker", "React"],
            "closing": "Build one small project that demonstrates the first skill.",
        }
        with patch.object(skill_gap_llm, "_call_ollama_json", return_value=model_result):
            result = skill_gap_llm.explain_with_llm(grounded)

        self.assertTrue(result["used_llm"])
        self.assertEqual(result["strategic_learning_sequence"], ["Docker", "React"])
        self.assertEqual(len(result["job_advice"]), 2)
        self.assertNotIn("Rule note", str(result))

    def test_prompt_payload_contains_resume_and_each_job_description(self):
        payload = skill_gap_llm._build_llm_payload(grounded_analysis())
        self.assertIn("Python developer", payload["resume_text"])
        self.assertEqual(len(payload["jobs"]), 2)
        self.assertIn("deploy services with Docker", payload["jobs"][0]["job_description"])
        self.assertIn("React, and CSS", payload["jobs"][1]["job_description"])
        self.assertNotIn("note", payload["learning_path"][0])

    def test_generic_office_skill_is_not_coached_for_an_engineering_role(self):
        grounded = grounded_analysis()
        grounded["job_breakdown"][0]["missing_skills"] = ["Docker", "Excel"]
        grounded["job_breakdown"][0]["job_description"] += " Strong communication and Excel are a plus."
        payload = skill_gap_llm._build_llm_payload(grounded)
        flags = {
            item["skill"]: item["stated_in_job_description"]
            for item in payload["jobs"][0]["missing_skills"]
        }
        self.assertTrue(flags["Docker"])
        self.assertFalse(flags["Excel"])
        self.assertNotIn("Excel", [step["skill"] for step in payload["learning_path"]])

    def test_role_advice_cannot_import_a_skill_from_another_job(self):
        bad = {
            "headline": "Prioritize the backend gap",
            "summary": "Docker is the concrete gap in the backend description.",
            "job_advice": [
                {
                    "title": "Backend Engineer",
                    "advice": "Learn Angular before applying to this backend role this week.",
                    "learn": ["Angular"],
                },
                {
                    "title": "Frontend Engineer",
                    "advice": "Develop React and CSS through a portfolio project for this interface role.",
                    "learn": ["React", "CSS"],
                },
            ],
            "strategic_learning_sequence": ["Docker", "React"],
            "closing": "Build one small project that demonstrates the first skill.",
        }
        with self.assertRaisesRegex(RuntimeError, "does not support"):
            skill_gap_llm._validate_llm_explanation(bad, grounded_analysis())


class ResumeTailoringTests(unittest.TestCase):
    def test_tailoring_payload_contains_original_resume_and_selected_job_description(self):
        preprocessed = {
            "filename": "asha.txt",
            "raw_text": "Asha Rao\nBuilt a Python API and deployed it with Docker.",
            "sections": {"experience": "Built a Python API and deployed it with Docker."},
            "entities": {"skills": ["Python", "Docker"]},
        }
        rec = {
            "job_index": -1,
            "title": "Backend Engineer",
            "company": "Example Co",
            "description": "Maintain Python APIs and deploy services using Docker.",
            "matching_skills": ["Python", "Docker"],
        }
        with patch.object(resume_tailoring, "job_row_from_rec", return_value={}), \
             patch.object(resume_tailoring, "extract_job_skills", return_value=["Python", "Docker"]):
            payload = resume_tailoring._build_payload(preprocessed, rec)

        self.assertIn("Built a Python API", payload["resume"]["raw_text"])
        self.assertIn("Maintain Python APIs", payload["job"]["job_description"])

    def test_invented_number_or_tool_in_a_rewrite_is_rejected(self):
        source = "Built a Python API for internal reporting"
        ok = "Built a Python API used for internal reporting"
        self.assertEqual(resume_tailoring._check_rewrite(ok, source, min_overlap=0.5, max_words=40), "")
        for bad in (
            "Built a Python API for internal reporting, cutting load time by 40%",
            "Built a Python API for internal reporting and deployed it on Kubernetes",
        ):
            self.assertNotEqual(resume_tailoring._check_rewrite(bad, source, min_overlap=0.5, max_words=40), "")

    def test_alias_wording_from_the_job_is_allowed(self):
        source = "Built natural language processing models for reviews"
        new = "Built NLP models for reviews"
        self.assertEqual(resume_tailoring._check_rewrite(new, source, min_overlap=0.5, max_words=40), "")

    def test_incomplete_trailing_sentence_is_dropped_not_copied(self):
        text = "Data Scientist with 4 years of experience. Strong in NLP. Experienced at"
        trimmed, changed = resume_tailoring._trim_incomplete(text)
        self.assertTrue(changed)
        self.assertEqual(trimmed, "Data Scientist with 4 years of experience. Strong in NLP.")
        self.assertEqual(resume_tailoring._trim_incomplete("Complete sentence here.")[1], False)

    def test_structure_separates_headers_bullets_and_details(self):
        entries = resume_tailoring._parse_entries(
            "Senior Data Scientist / Flipkart, Hyderabad\n"
            "Led a team of 4 to build a recommender\n"
            "Developed NLP models for customer review sentiment analysis using BERT and PyTorch\n"
            "Fake News Detector\n"
            "U-Net based model for lung X-ray segmentation using PyTorch\n"
            "Tech used: Python, Flask"
        )
        self.assertEqual([e["header"] for e in entries], ["Senior Data Scientist / Flipkart, Hyderabad", "Fake News Detector"])
        self.assertEqual(len(entries[0]["bullets"]), 2)
        self.assertEqual(entries[1]["details"], ["Tech used: Python, Flask"])

    def test_tailoring_reorders_by_job_and_never_adds_skills_only_found_in_job(self):
        payload = {
            "resume": {
                "raw_text": "Asha Rao\nPython developer.",
                "sections": {
                    "other": "Asha Rao\nAsha Rao",
                    "skills": "Excel\nPython",
                    "experience": "Backend Developer / Acme\nMaintained Excel macros\nBuilt Python services",
                },
                "current_skills": ["Python", "React"],
                "name": "Asha Rao",
            },
            "job": {
                "title": "Backend Engineer",
                "company": "Example Co",
                "job_description": "Build Python services.",
                "matching_skills": ["React"],
                "job_skills": ["Python", "React"],
            },
        }
        result = resume_tailoring._heuristic_tailor(payload)
        md = result["resume_markdown"]

        self.assertEqual(md.count("Asha Rao"), 1)                       # name not duplicated
        self.assertLess(md.index("Python"), md.index("Excel"))          # job skill first
        self.assertLess(md.index("Built Python services"), md.index("Maintained Excel macros"))
        self.assertNotIn("React", md)                                   # job-only skill not added
        self.assertNotIn("React", result["ats_focus"])

    def test_llm_outage_is_not_cached_as_a_final_result(self):
        payload = {"resume": {"raw_text": "Asha Rao\nBuilt Python APIs", "sections": {"skills": "Python"}, "current_skills": ["Python"]},
                   "job": {"title": "Dev", "job_skills": ["Python"]}}
        with patch.object(resume_tailoring, "_ollama_chat", side_effect=resume_tailoring._LLMUnavailable("down")):
            result = resume_tailoring._tailor(payload, "llama3")
        self.assertTrue(result["_llm_unavailable"])
        self.assertEqual(result["_llm_backend"], "deterministic")


if __name__ == "__main__":
    unittest.main()