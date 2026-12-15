import unittest
from fastapi.testclient import TestClient
from app.main import app
from app.maths import check, verify

PROBLEM = "2(x + 3) = 14"
LINES = [PROBLEM, "2x + 6 = 14", "2x = 20", "x = 10"]


class Maths(unittest.TestCase):
    def test_incorrect_model(self):
        for lang, word in [("en", "step 3"), ("zh-TW", "請看"), ("zh-CN", "请看")]:
            result = dict(readable=True, problem="Solve " + PROBLEM,
                          steps=[dict(text=t, comment="x = 7") for t in LINES],
                          final_answer_correct=True, hint="x = 7", encouragement="x = 7")
            verify(result, lang)
            self.assertEqual([s["ok"] for s in result["steps"]], [True, True, False, True])
            self.assertFalse(result["final_answer_correct"])
            self.assertEqual(result["first_error_step"], 3)
            self.assertNotIn("x = 7", str(result))
            self.assertIn(word, result["hint"])

    def test_final_answer_and_work_are_independent(self):
        proof = check(PROBLEM, ["2x=20", "x=4"])
        self.assertTrue(proof.correct)
        self.assertEqual(proof.error, 1)
        self.assertFalse(check(PROBLEM, ["2x=8"]).finished)

    def test_exact(self):
        for q, lines in [
            ("解方程式 2(x + 3) = 14", ["2x=8", "4=x"]),
            ("3y=1", ["y=1/3"]), ("0.1x=0.3", ["x=3"]),
            ("−2×(x−1)＝6", ["−2x=4", "x=−2"]),
            ("x/2+1=3", ["x/2=2", "x=4"]),
        ]:
            proof = check(q, lines)
            self.assertTrue(proof.correct)
            self.assertIsNone(proof.error)

    def test_unsupported(self):
        for line in ["x^2=4", "x*x=4", "x=1/0", "x=x", "z=3", "x=1e99",
                     "x=3/2x", "x=1/x", "x=2**1000000", "x=__import__('os')", "x="+"1"*1000]:
            self.assertIsNone(check(PROBLEM, [line]), line)


class Classroom(unittest.TestCase):
    def test_teacher_only(self):
        client = TestClient(app, base_url="http://localhost", client=("127.0.0.1", 4567))
        h = {"x-teacher": "local"}
        admin = "/api/teacher/"
        client.post(admin+"reset", headers=h)
        for sid in ("test-a", "test-b"):
            self.assertEqual(client.post("/api/submit", json=dict(session_id=sid, work="\n".join(LINES))).json(), {"pending": True})
        self.assertEqual(client.get(admin+"state").status_code, 403)
        entries = client.get(admin+"state", headers=h).json()["entries"]
        self.assertNotIn("2x", client.get("/api/stats").text)
        ids = [entries[0]["id"]]
        def inbox():
            return [client.post("/api/inbox", json={"session_id": s}).json()["text"] for s in ("test-a","test-b")]
        for summary in (True,False):
            result = client.post(admin+"draft", headers=h, json=dict(ids=ids, summary=summary)).json()
            self.assertEqual(result["source"], "sympy")
            self.assertIn("step 2", result["text"].lower())
            self.assertEqual(inbox(), ["",""])
        msg = dict(ids=ids, text="Try subtracting six from both sides.")
        self.assertEqual(client.post(admin+"approve", json=msg).status_code, 403)
        self.assertEqual(client.post(admin+"approve", headers=h, json=msg).json(), {"sent":1})
        self.assertEqual(inbox(), [msg["text"],""])
        client.post(admin+"reset", headers=h)
        self.assertEqual(inbox(), ["",""])
        self.assertEqual(client.post(admin+"approve", headers=h, json=msg).status_code,409)
