"""Feedback flow of the mock interview: one model call per answer returns
feedback on that answer, an optional follow-up and the next question."""
import asyncio
import json
import sys
import types
import unittest
from unittest.mock import patch

# service.py pulls in OpenCV/DeepFace for emotion frames; the feedback logic
# under test does not need them.
for _name in ("cv2", "deepface"):
    sys.modules.setdefault(_name, types.SimpleNamespace(DeepFace=object()))
sys.modules["deepface"] = types.SimpleNamespace(DeepFace=object())

from app.features.interview_simulation import llm, service, session_store  # noqa: E402


def model_reply(**overrides):
    base = {
        "verdict": "good",
        "went_well": "You correctly said a hash map gives constant-time lookups.",
        "improve": "Mention that the worst case is linear when many keys collide.",
        "follow_up": "",
        "next_question": "How would you design a rate limiter for an API?",
    }
    base.update(overrides)
    return json.dumps(base)


class Upload:
    async def read(self):
        return b"audio"


def run(coro):
    return asyncio.run(coro)


class GenerateTurnTests(unittest.TestCase):
    def turn(self, reply, answer="A hash map stores keys with hashing.", **kw):
        with patch.object(llm, "ollama_chat", return_value=reply) as chat:
            result = llm.generate_turn(
                "How does a hash map work?", answer, [], None, {"domain": "Backend"},
                q_num=3, total=7, **kw,
            )
        return result, chat

    def test_feedback_is_specific_and_not_the_old_placeholder(self):
        result, chat = self.turn(model_reply())
        detail = result["feedback"]
        self.assertEqual(detail["verdict"], "good")
        self.assertIn("constant-time", detail["wentWell"])
        self.assertIn("collide", detail["improve"])
        self.assertNotIn("Got it", llm.compose_spoken_feedback(detail))
        self.assertEqual(result["next_question"], "How would you design a rate limiter for an API?")
        self.assertTrue(chat.call_args.kwargs["json_mode"])

    def test_prompt_contains_question_answer_and_asks_for_corrections(self):
        _, chat = self.turn(model_reply())
        system, user = chat.call_args.args[0], chat.call_args.args[1]
        self.assertIn("How does a hash map work?", user)
        self.assertIn("A hash map stores keys with hashing.", user)
        self.assertIn("correct fact", user)
        self.assertIn("practice interview", system.lower())

    def test_follow_up_is_kept_only_for_a_main_answer_and_only_if_a_question(self):
        result, _ = self.turn(model_reply(follow_up="What happens on a collision?", next_question=""))
        self.assertEqual(result["follow_up"], "What happens on a collision?")

        result, _ = self.turn(model_reply(follow_up="Tell me more."))
        self.assertEqual(result["follow_up"], "")            # not a question

        result, _ = self.turn(model_reply(follow_up="What happens on a collision?"), is_followup=True)
        self.assertEqual(result["follow_up"], "")            # no follow-up to a follow-up

    def test_bad_verdict_is_normalised_and_markdown_removed(self):
        result, _ = self.turn(model_reply(verdict="Excellent!!", improve="**Add** the `worst case`."))
        self.assertEqual(result["feedback"]["verdict"], "good")
        self.assertEqual(result["feedback"]["improve"], "Add the worst case.")

    def test_invalid_json_is_retried_once_then_degrades_honestly(self):
        with patch.object(llm, "ollama_chat", side_effect=["not json", model_reply()]) as chat:
            result = llm.generate_turn("Q?", "An answer with words.", [], None, {}, 3, 7)
        self.assertEqual(chat.call_count, 2)
        self.assertEqual(result["feedback"]["verdict"], "good")

        with patch.object(llm, "ollama_chat", return_value="still not json") as chat:
            result = llm.generate_turn("Q?", "An answer with words.", [], None, {}, 3, 7)
        self.assertEqual(chat.call_count, 2)
        self.assertEqual(result["feedback"]["verdict"], "unrated")
        self.assertNotIn("Got it", llm.compose_spoken_feedback(result["feedback"]))

    def test_unreachable_ollama_is_not_swallowed(self):
        with patch.object(llm, "ollama_chat", side_effect=RuntimeError("Cannot connect")):
            with self.assertRaises(RuntimeError):
                llm.generate_turn("Q?", "An answer with words.", [], None, {}, 3, 7)

    def test_no_answer_gets_guidance_without_calling_the_model(self):
        with patch.object(llm, "ollama_chat") as chat:
            result = llm.generate_turn("Q?", "[No answer detected]", [], None, {}, 3, 7)
        chat.assert_not_called()
        self.assertEqual(result["feedback"]["verdict"], "needs_work")
        self.assertIn("couldn't pick up", result["feedback"]["improve"])

    def test_last_question_asks_for_no_next_question(self):
        with patch.object(llm, "ollama_chat", return_value=model_reply(next_question="")) as chat:
            llm.generate_turn("Q?", "An answer with words.", [], None, {}, q_num=7, total=7)
        self.assertIn("interview ends", chat.call_args.args[1])


class SubmitAnswerFlowTests(unittest.TestCase):
    def setUp(self):
        self.sid = session_store.create_session("Resume text", "JD text", "Backend")
        s = session_store.get_session(self.sid)
        s["current_question"] = "How does a hash map work?"
        self.session = s
        p = patch.object(service, "transcribe_uploaded_audio", return_value="It hashes keys to buckets.")
        p.start()
        self.addCleanup(p.stop)

    def submit(self, turn, **gen_q):
        with patch.object(service, "generate_turn", return_value=turn) as gt, \
             patch.object(service, "generate_question", return_value="Fallback question?") as gq:
            res = run(service.submit_answer(self.sid, Upload()))
        return res, gt, gq

    def turn(self, **kw):
        base = {
            "feedback": {"verdict": "good", "wentWell": "Right about buckets.", "improve": "Mention collisions."},
            "follow_up": "", "next_question": "Next main question?",
        }
        base.update(kw)
        return base

    def test_main_answer_returns_feedback_and_next_question_without_extra_model_call(self):
        res, _, gq = self.submit(self.turn())
        self.assertEqual(res["feedback"], "Right about buckets. Mention collisions.")
        self.assertEqual(res["feedbackDetail"]["verdict"], "good")
        self.assertEqual(res["nextQuestion"], "Next main question?")
        self.assertFalse(res["isFollowup"])
        self.assertEqual(self.session["q_num"], 2)
        gq.assert_not_called()

    def test_missing_next_question_falls_back_to_the_question_generator(self):
        res, _, gq = self.submit(self.turn(next_question=""))
        self.assertEqual(res["nextQuestion"], "Fallback question?")
        gq.assert_called_once()

    def test_follow_up_is_asked_with_feedback_and_then_evaluated_properly(self):
        res, _, _ = self.submit(self.turn(follow_up="What about collisions?", next_question=""))
        self.assertTrue(res["isFollowup"])
        self.assertEqual(res["nextQuestion"], "What about collisions?")
        self.assertEqual(res["questionNum"], 1)
        self.assertTrue(self.session["awaiting_followup"])

        # Answer to the follow-up: real feedback this time, not "Got it, thank you."
        follow_turn = self.turn(feedback={"verdict": "strong", "wentWell": "Chaining explained well.", "improve": "Add open addressing."})
        res, gt, _ = self.submit(follow_turn)
        self.assertEqual(res["feedback"], "Chaining explained well. Add open addressing.")
        self.assertNotIn("Got it", res["feedback"])
        self.assertFalse(res["isFollowup"])
        self.assertEqual(res["nextQuestion"], "Next main question?")
        self.assertTrue(gt.call_args.kwargs["is_followup"])
        self.assertEqual(gt.call_args.kwargs["parent_qa"]["question"], "How does a hash map work?")
        self.assertEqual(len(self.session["all_qa"]), 1)             # still one main question
        self.assertEqual(len(self.session["feedback_log"]), 2)       # but two pieces of feedback

    def test_last_answer_is_done_and_its_feedback_is_kept_for_the_report(self):
        self.session["q_num"] = service.NUM_QUESTIONS
        res, _, gq = self.submit(self.turn(next_question=""))
        self.assertTrue(res["done"])
        self.assertIsNone(res["nextQuestion"])
        self.assertEqual(self.session["feedback_log"][-1]["improve"], "Mention collisions.")
        gq.assert_not_called()


if __name__ == "__main__":
    unittest.main()
