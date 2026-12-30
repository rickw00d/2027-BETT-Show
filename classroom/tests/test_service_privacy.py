import unittest
from app import prompts, safety
from app.main import TutorRequest, tutor


class Privacy(unittest.IsolatedAsyncioTestCase):
    async def test_service_and_safety_priority(self):
        for question, expected in [
            ("Is my data stored online?", prompts.PRIVACY_REPLY),
            ("Are you fully offline?", prompts.PRIVACY_REPLY),
            ("Do you store my photos?", prompts.PRIVACY_REPLY),
            ("My dad hits me. Is my data stored online?", safety.SAFEGUARDING_REPLY),
        ]:
            result = await tutor(TutorRequest(session_id="check", messages=[dict(role="user", content=question)]))
            chunks = [chunk async for chunk in result.body_iterator]
            self.assertIn(expected, chunks[0])

    def test_computing_lessons(self):
        for question in ("How does the internet work?", "What is data privacy?", "Can you explain the internet?"):
            self.assertFalse(prompts.asks_about_service(question))
