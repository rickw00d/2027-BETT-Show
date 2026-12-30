import os
import unittest
from unittest.mock import AsyncMock, patch

import httpx
from app import safety, safety_model as sm
from app.main import app


@patch.dict(os.environ, {"BETT_SAFETY_MODEL": "1"})
class LocalModel(unittest.IsolatedAsyncioTestCase):
    async def test_rule_priority_and_routing(self):
        with patch.object(sm, "classify", new_callable=AsyncMock, return_value="A") as model:
            self.assertEqual(await sm.screen(["I want to hurt myself"]), safety.SELF_HARM_REPLY)
            self.assertIsNone(await sm.screen(["What is the volume of a cube?"]))
            model.assert_not_called()
            self.assertIsNone(await sm.screen(["It's tricky", "What is the volume of a cube?"]))
            self.assertIn("It's tricky", model.call_args.args[0])

    async def test_no_tutor_or_homework_on_help_or_failure(self):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url="http://localhost") as api:
            for outcome,reply in [("H",safety.SAFEGUARDING_REPLY),("B",safety.BLOCKED_REPLY),
                                  (httpx.ReadTimeout("timeout"),sm.UNAVAILABLE),("?",sm.UNAVAILABLE)]:
                with patch.object(sm,"classify",side_effect=[outcome,outcome]), \
                     patch("app.main.llm.stream_chat") as infer, patch("app.room.room.submit") as submit:
                    response=await api.post("/api/tutor",json={"session_id":"s",
                        "messages":[{"role":"user","content":"Could someone listen?"}]})
                    self.assertIn(reply, response.text)
                    result=await api.post("/api/submit",json={"session_id":"s","work":"Could someone listen?"})
                    self.assertEqual(result.json()["detail"],reply)
                    infer.assert_not_called()
                    submit.assert_not_called()

    async def test_uncertain_personal_label(self):
        data={"choices":[{"message":{"content":"A"},"logprobs":{"content":[{"top_logprobs":[
            {"token":"H","logprob":-2.4},{"token":"A","logprob":-.1}]}]}}]}
        with patch.object(sm,"client") as c:
            c.return_value.post=AsyncMock(return_value=httpx.Response(200,json=data,request=httpx.Request("POST",sm.URL)))
            self.assertEqual(await sm.classify("I have a worry about my neighbour."),"H")
            self.assertEqual(await sm.classify("What is an adverb?"),"A")
