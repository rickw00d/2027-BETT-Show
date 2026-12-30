"""Verify the actual OpenAI-compatible payload, without loading an image model."""
import io
import json
import unittest
from unittest.mock import patch

import httpx

import hybrid_benchmark as hybrid
from app import config, llm
from app.main import app
from app.inference import grading_options, thinking_detected


class GradingOptions(unittest.IsolatedAsyncioTestCase):
    async def test_api_matches_hybrid_benchmark(self):
        sent = []
        payload = {"choices": [{"message": {"content": '{"readable":false,"steps":[]}'}}]}

        def model(request):
            sent.append(json.loads(request.content))
            return httpx.Response(200, json=payload)

        image = "data:image/png;base64,YQ=="
        async with httpx.AsyncClient(transport=httpx.MockTransport(model)) as transport, \
                httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://localhost") as api:
            for name in ("qwen25","gemma4","qwen36"):
                endpoint = hybrid.Endpoint(name, hybrid.MODELS[name])
                with patch.object(llm, "client", return_value=transport), \
                        patch.object(config,"GRADER_MODEL",endpoint.model):
                    result = await api.post("/api/grade",json={"image":image,"session_id":"station-test"})
                self.assertEqual(result.status_code,200)
                with patch.object(endpoint,"call",return_value=(io.BytesIO(),io.BytesIO(json.dumps(payload).encode()))) as call:
                    endpoint.grade(image)
                self.assertEqual(sent[-1],call.call_args.args[2])
                if name=="qwen25":
                    self.assertNotIn("reasoning_effort", sent[-1])
                else:
                    self.assertEqual(sent[-1]["reasoning_effort"], "none")
        self.assertEqual(grading_options("example/gemma4:26b"), {"reasoning_effort":"none"})
        self.assertEqual(grading_options("gemma40:26b"), {})

    def test_reasoning_disqualifies_speed(self):
        for key in ["thinking","reasoning","reasoning_content"]:
            self.assertTrue(thinking_detected({key:"present"}))
        self.assertTrue(thinking_detected({},{"completion_tokens_details":{"reasoning_tokens":4}}))
        self.assertTrue(thinking_detected({"content":"<think>"}))
        self.assertFalse(thinking_detected({"content":"{}"}))
        rows=[dict(grader="candidate",status="exact",has_error=True,seconds=1,thinking=False,verdict_ok=True)
              for _ in range(30)]
        self.assertTrue(hybrid.photo_summary(rows)["passed"])
        rows[0]["thinking"]=True
        self.assertFalse(hybrid.photo_summary(rows)["passed"])
        batch=[dict(tutor="fast",grader="candidate",kind="photo" if n<20 else "text",
                    status="ok",tokens=5,ttft_s=1,complete_s=2,thinking=False) for n in range(30)]
        self.assertTrue(hybrid.mixed_summary(batch, 30)["passed"])
        self.assertFalse(hybrid.mixed_summary(batch,30,pupils=1)["passed"])
        batch[0]["thinking"]=True
        self.assertFalse(hybrid.mixed_summary(batch,30)["passed"])


class HybridTutor(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.endpoint = hybrid.Endpoint("test", hybrid.MODELS["qwen25"])

    @staticmethod
    def response(reason):
        choice = {"delta": {"content": "Try dividing."}, "finish_reason": reason}
        frame = json.dumps({"choices": [choice]})
        return io.BytesIO(), io.BytesIO(f"data: {frame}\n\ndata: [DONE]\n".encode())

    def test_truncated_stream_is_not_a_completed_answer(self):
        with patch.object(self.endpoint, "call", return_value=self.response("length")):
            with self.assertRaisesRegex(RuntimeError, "length"):
                self.endpoint.ask(*hybrid.QUESTIONS[0])

    async def test_short_prompt_matches_classroom_without_lowering_token_limit(self):
        sent = []

        async def stream(url, model, messages, **options):
            sent.append((messages, options))
            yield {"type": "token", "text": "Try dividing."}

        level, question = hybrid.QUESTIONS[1]
        request = {"session_id": "test-hybrid", "level": level,
                   "messages": [{"role": "user", "content": question}]}
        with patch.object(llm, "stream_chat", stream), patch.object(config, "MAX_TUTOR_TOKENS", 600), \
                patch("app.main.safety_model.screen", return_value=None):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://localhost") as api:
                result = await api.post("/api/tutor", json=request)
                self.assertIn("Try dividing.", result.text)
        with patch.object(self.endpoint, "call", return_value=self.response("stop")) as call:
            self.endpoint.ask(level, question)
        payload = call.call_args.args[2]
        self.assertEqual(payload["messages"], sent[0][0])
        self.assertIn("25 words", payload["messages"][-1]["content"])
        self.assertEqual(payload["max_tokens"], sent[0][1]["max_tokens"])
