import unittest
from fastapi.testclient import TestClient
from app.main import app
from app.stats import STATS


class ClassroomSync(unittest.TestCase):
    def test_delivery_is_specific_to_browser_and_latest_approval(self):
        c = TestClient(app, base_url="http://localhost", client=("127.0.0.1", 8000))
        headers = {"x-teacher": "local"}
        admin = "/api/teacher/"
        first, second = "a"*32, "b"*32
        self.addCleanup(c.close)
        self.addCleanup(c.post, admin+"reset", headers=headers)
        c.post(admin+"reset", headers=headers)
        for sid in (first, second):
            self.addCleanup(STATS.sessions.pop, sid, None)
            c.post("/api/hello", json={"session_id": sid})
            c.post("/api/submit", json={"session_id": sid, "work": "3x=12\nx=4"})

        def poll(sid, receipt=None):
            return c.post("/api/inbox", json={"session_id": sid, "sync": True,
                                              "received": receipt}).json()

        def counts():
            return c.get("/api/stats").json()["feedback"]

        def state():
            return c.get(admin+"state", headers=headers).json()

        self.assertEqual(counts(), dict(submitted=2, approved=0, received=0))
        self.assertFalse(poll(first)["text"])
        entry = state()["entries"][0]
        approval = {"ids": [entry["id"]], "text": "Try dividing both sides."}
        self.assertEqual(c.post(admin+"approve", headers=headers, json=approval).status_code, 200)
        token = poll(first)["receipt"]
        self.assertTrue(token)
        self.assertEqual(poll(second, token)["text"], "")
        self.assertEqual(counts()["received"], 0)
        self.assertEqual(poll(first, token)["stage"], "Received")
        poll(first, token)
        self.assertEqual(counts(), dict(submitted=2, approved=1, received=1))
        self.assertTrue(state()["entries"][0]["received"])
        public = c.get("/api/stats").text
        for value in (first, token, entry["student"], approval["text"], "3x=12"):
            self.assertNotIn(value, public)
        c.post(admin+"approve", headers=headers, json=approval)
        self.assertEqual(poll(first, token)["stage"], "Approved")
        self.assertEqual(counts()["received"], 0)
        c.post("/api/submit", json={"session_id": first, "work": "x+1=3\nx=2"})
        self.assertEqual(poll(first, token)["stage"], "Submitted")
        c.post(admin+"reset", headers=headers)
        self.assertEqual(poll(first, token)["stage"], "Connected")
        self.assertEqual(counts(), dict(submitted=0, approved=0, received=0))
