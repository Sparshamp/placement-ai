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
    def grounded(self):
        g = grounded_analysis()
        g["resume_excerpt"] = "Python developer with JavaScript and Docker project experience."
        return g

    def good_model_output(self):
        return {
            "headline": "Add React to your JavaScript base",
            "encouragement": "Your Python and JavaScript work is a solid base for these roles.",
            "strengths": [{"skill": "Python", "proof": "Python developer"}, {"skill": "Rust", "proof": "made up"}],
            "roadmap": [
                {"skill": "React", "why": "Frontend role builds interfaces with it", "builds_on": "JavaScript",
                 "weeks": 3, "practice": "Build a small todo app"},
                {"skill": "CSS", "why": "Needed for interface work", "builds_on": "React", "weeks": 1, "practice": ""},
                {"skill": "Docker", "why": "already known", "weeks": 1},          # on the resume -> dropped
                {"skill": "Kubernetes", "why": "invented", "weeks": 2},           # in no description -> dropped
                {"skill": "Communication", "why": "generic", "weeks": 1},         # generic -> dropped
            ],
            "next_step": "Build one small React page this week.",
        }

    def test_valid_plan_is_kept_and_unsupported_items_are_dropped(self):
        with patch.object(skill_gap_llm, "_call_ollama_json", return_value=self.good_model_output()):
            plan = skill_gap_llm.build_plan(self.grounded())
        self.assertTrue(plan["used_llm"])
        # React depends on CSS in the prerequisite map, so CSS is moved ahead of it.
        self.assertEqual([s["skill"] for s in plan["roadmap"]], ["CSS", "React"])
        self.assertEqual([s["skill"] for s in plan["strengths"]], ["Python"])  # Rust not on resume
        react = plan["roadmap"][1]
        self.assertEqual(react["roles"], ["Frontend Engineer"])                # computed, not model-claimed
        self.assertEqual(react["builds_on"], "JavaScript")
        self.assertEqual(plan["roadmap"][0]["builds_on"], "")                  # "React" is a later step -> cleared
        self.assertEqual([s["order"] for s in plan["roadmap"]], [1, 2])

    def test_roadmap_never_exceeds_five_steps(self):
        out = self.good_model_output()
        g = self.grounded()
        names = ["React", "CSS", "Kubernetes", "AWS", "Git", "Redis", "Kafka"]
        g["job_breakdown"][0]["job_description"] += " " + " ".join(names)
        out["roadmap"] = [{"skill": n, "why": "x", "weeks": 2} for n in names]
        with patch.object(skill_gap_llm, "_call_ollama_json", return_value=out):
            plan = skill_gap_llm.build_plan(g)
        self.assertEqual(len(plan["roadmap"]), 5)

    def test_prerequisites_are_moved_ahead_of_the_skill_that_needs_them(self):
        g = self.grounded()
        g["job_breakdown"][0]["job_description"] += " Kubernetes and Docker"
        g["resume_excerpt"] = "Python developer."
        g["resume_skills"] = ["Python"]
        out = self.good_model_output()
        out["roadmap"] = [{"skill": "Kubernetes", "why": "x", "weeks": 4}, {"skill": "Docker", "why": "x", "weeks": 2}]
        with patch.object(skill_gap_llm, "_call_ollama_json", return_value=out):
            plan = skill_gap_llm.build_plan(g)
        self.assertEqual([s["skill"] for s in plan["roadmap"]], ["Docker", "Kubernetes"])

    def test_unusable_model_output_falls_back_to_same_shape(self):
        with patch.object(skill_gap_llm, "_call_ollama_json", return_value={"headline": "x"}):
            plan = skill_gap_llm.build_plan(self.grounded())
        self.assertFalse(plan["used_llm"])
        self.assertLessEqual(len(plan["roadmap"]), 5)
        for key in ("headline", "encouragement", "strengths", "roadmap", "next_step"):
            self.assertIn(key, plan)

    def test_unreachable_ollama_does_not_retry_and_uses_fallback(self):
        class ConnectionError(Exception):
            pass
        with patch.object(skill_gap_llm, "_call_ollama_json", side_effect=ConnectionError("down")) as call:
            plan = skill_gap_llm.build_plan(self.grounded())
        self.assertEqual(call.call_count, 1)
        self.assertEqual(plan["backend"], "grounded-fallback")

    def test_fallback_skips_generic_and_known_skills_and_lists_roles(self):
        g = self.grounded()
        g["job_breakdown"][0]["missing_skills"] = ["Docker", "Excel"]
        g["job_breakdown"][0]["job_description"] += " Excel is a plus."
        g["resume_skills"] = ["Python", "JavaScript"]
        g["resume_excerpt"] = "Python and JavaScript developer."
        plan = skill_gap_llm._fallback_plan(g)
        skills = [s["skill"] for s in plan["roadmap"]]
        self.assertIn("Docker", skills)
        self.assertNotIn("Excel", skills)
        self.assertTrue(all(step["roles"] for step in plan["roadmap"]))

    def test_prompt_payload_contains_resume_and_each_job_description(self):
        payload = skill_gap_llm._build_llm_payload(self.grounded())
        self.assertIn("Python developer", payload["resume_text"])
        self.assertEqual([j["id"] for j in payload["jobs"]], ["J1", "J2"])
        self.assertIn("deploy services with Docker", payload["jobs"][0]["description"])
        self.assertIn("React, and CSS", payload["jobs"][1]["description"])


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