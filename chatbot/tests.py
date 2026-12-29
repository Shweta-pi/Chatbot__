import json
from types import SimpleNamespace
from unittest.mock import patch

import httpx
from django.test import Client, TestCase, override_settings
from google.genai import errors
from google.genai._interactions import BadRequestError, RateLimitError

from .ai_service import (
    AIConfigurationError,
    AIRateLimitError,
    AIUnavailableError,
    generate_reply,
)
from .models import ChatMessage, Conversation


class ChatHistoryTests(TestCase):
    def post_message(self, message):
        return self.client.post(
            "/chat/",
            data=json.dumps({"message": message}),
            content_type="application/json",
        )

    @patch("chatbot.views.generate_reply", return_value="AI answer")
    def test_chat_creates_conversation_and_stores_both_senders(self, generate_reply_mock):
        response = self.post_message("  Where is my order?  ")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Conversation.objects.count(), 1)
        self.assertEqual(ChatMessage.objects.count(), 2)

        messages = list(ChatMessage.objects.order_by("created_at", "id"))
        self.assertEqual(
            [(message.sender, message.content) for message in messages],
            [
                (ChatMessage.Sender.USER, "Where is my order?"),
                (ChatMessage.Sender.ASSISTANT, "AI answer"),
            ],
        )
        self.assertEqual(
            str(messages[0].conversation_id),
            response.json()["conversation_id"],
        )
        self.assertEqual(response.json()["timestamp"], messages[1].created_at.isoformat())
        generate_reply_mock.assert_called_once_with([], "Where is my order?")

    @patch("chatbot.views.generate_reply", return_value="first answer")
    def test_history_is_sent_as_context_and_session_conversation_is_reused(
        self,
        generate_reply_mock,
    ):
        self.post_message("hello")
        first_conversation_id = self.client.get("/history/").json()["conversation_id"]
        generate_reply_mock.return_value = "second answer"

        self.post_message("What did I just ask?")

        self.assertEqual(Conversation.objects.count(), 1)
        self.assertEqual(ChatMessage.objects.count(), 4)
        self.assertEqual(
            generate_reply_mock.call_args.args,
            (
                [
                    {"role": "user", "content": "hello"},
                    {"role": "model", "content": "first answer"},
                ],
                "What did I just ask?",
            ),
        )
        self.assertEqual(
            self.client.get("/history/").json()["conversation_id"],
            first_conversation_id,
        )

    @patch("chatbot.views.generate_reply", return_value="AI answer")
    def test_history_is_scoped_to_the_current_session(self, generate_reply_mock):
        self.post_message("hello")

        history = Client().get("/history/")

        self.assertEqual(history.status_code, 200)
        self.assertIsNone(history.json()["conversation_id"])
        self.assertEqual(history.json()["messages"], [])

    def test_empty_and_invalid_messages_are_rejected_without_storage(self):
        empty_response = self.post_message("   ")
        invalid_json_response = self.client.post(
            "/chat/",
            data="{",
            content_type="application/json",
        )
        non_object_response = self.client.post(
            "/chat/",
            data=json.dumps(["hello"]),
            content_type="application/json",
        )
        non_string_response = self.client.post(
            "/chat/",
            data=json.dumps({"message": 42}),
            content_type="application/json",
        )
        too_long_response = self.post_message("x" * 2001)

        self.assertEqual(empty_response.status_code, 400)
        self.assertEqual(invalid_json_response.status_code, 400)
        self.assertEqual(non_object_response.status_code, 400)
        self.assertEqual(non_string_response.status_code, 400)
        self.assertEqual(too_long_response.status_code, 400)
        self.assertEqual(Conversation.objects.count(), 0)
        self.assertEqual(ChatMessage.objects.count(), 0)

    def test_chat_endpoint_rejects_non_json_and_get_requests(self):
        content_type_response = self.client.post("/chat/", {"message": "hello"})
        method_response = self.client.get("/chat/")

        self.assertEqual(content_type_response.status_code, 415)
        self.assertEqual(method_response.status_code, 405)

    @patch("chatbot.views.generate_reply", side_effect=AIRateLimitError())
    def test_api_quota_errors_are_user_friendly_and_not_saved(self, _generate_reply_mock):
        response = self.post_message("Can you help me?")

        self.assertEqual(response.status_code, 429)
        self.assertIn("try again", response.json()["error"])
        self.assertEqual(ChatMessage.objects.count(), 0)

    @patch("chatbot.views.generate_reply", side_effect=AIConfigurationError())
    def test_missing_gemini_configuration_returns_a_clear_error(self, _generate_reply_mock):
        response = self.post_message("hello")

        self.assertEqual(response.status_code, 503)
        self.assertIn("not configured", response.json()["error"])
        self.assertEqual(ChatMessage.objects.count(), 0)

    @patch("chatbot.views.generate_reply", return_value="AI answer")
    def test_clear_chat_removes_current_conversation(self, _generate_reply_mock):
        self.post_message("hello")

        response = self.client.post("/chat/clear/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Conversation.objects.count(), 0)
        self.assertEqual(ChatMessage.objects.count(), 0)
        self.assertEqual(self.client.get("/history/").json()["messages"], [])

    @patch("chatbot.views.generate_reply", return_value="AI answer")
    def test_chat_endpoint_requires_a_csrf_token(self, _generate_reply_mock):
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.get("/")

        rejected_response = csrf_client.post(
            "/chat/",
            data=json.dumps({"message": "hello"}),
            content_type="application/json",
        )
        self.assertEqual(rejected_response.status_code, 403)

        csrf_token = csrf_client.cookies["csrftoken"].value
        accepted_response = csrf_client.post(
            "/chat/",
            data=json.dumps({"message": "hello"}),
            content_type="application/json",
            HTTP_X_CSRFTOKEN=csrf_token,
        )
        self.assertEqual(accepted_response.status_code, 200)


class GeminiServiceTests(TestCase):
    @override_settings(GEMINI_API_KEY="test-key", GEMINI_MODEL="gemini-helium")
    @patch("chatbot.ai_service.genai.Client")
    def test_generate_reply_uses_gemini_with_system_instruction_and_history(
        self,
        client_class,
    ):
        fake_interaction = SimpleNamespace(output_text="  Gemini response  ")
        fake_client = client_class.return_value.__enter__.return_value
        fake_client.interactions.create.return_value = fake_interaction

        response = generate_reply(
            [
                {"role": "user", "content": "I need help with an order."},
                {"role": "model", "content": "I can help with that."},
            ],
            "Can you check it?",
        )

        self.assertEqual(response, "Gemini response")
        client_class.assert_called_once_with(api_key="test-key")
        request = fake_client.interactions.create.call_args.kwargs
        self.assertEqual(request["model"], "gemini-helium")
        self.assertEqual(
            request["input"],
            [
                {
                    "type": "user_input",
                    "content": [{"type": "text", "text": "I need help with an order."}],
                },
                {
                    "type": "model_output",
                    "content": [{"type": "text", "text": "I can help with that."}],
                },
                {
                    "type": "user_input",
                    "content": [{"type": "text", "text": "Can you check it?"}],
                },
            ],
        )
        self.assertIn("Do not invent company policies", request["system_instruction"])
        self.assertFalse(request["store"])

    @override_settings(GEMINI_API_KEY="")
    def test_missing_api_key_is_reported_as_configuration_error(self):
        with self.assertRaises(AIConfigurationError):
            generate_reply([], "Hello")

    @override_settings(GEMINI_API_KEY="test-key", GEMINI_MODEL="gemini-helium")
    @patch("chatbot.ai_service.genai.Client")
    def test_network_error_is_reported_as_ai_unavailable(self, client_class):
        fake_client = client_class.return_value.__enter__.return_value
        fake_client.interactions.create.side_effect = httpx.ConnectError(
            "network unavailable"
        )

        with self.assertRaises(AIUnavailableError):
            generate_reply([], "Hello")

    @override_settings(GEMINI_API_KEY="test-key", GEMINI_MODEL="gemini-helium")
    @patch("chatbot.ai_service.genai.Client")
    def test_gemini_invalid_key_and_quota_errors_are_classified(self, client_class):
        fake_client = client_class.return_value.__enter__.return_value
        fake_client.interactions.create.side_effect = errors.ClientError(
            400,
            {"error": {"message": "API key not valid."}},
        )
        with self.assertRaises(AIConfigurationError):
            generate_reply([], "Hello")

        fake_client.interactions.create.side_effect = errors.ClientError(
            429,
            {"error": {"message": "Quota exceeded."}},
        )
        with self.assertRaises(AIRateLimitError):
            generate_reply([], "Hello")

    @override_settings(GEMINI_API_KEY="test-key", GEMINI_MODEL="gemini-helium")
    @patch("chatbot.ai_service.genai.Client")
    def test_interactions_api_errors_are_classified(self, client_class):
        fake_client = client_class.return_value.__enter__.return_value
        request = httpx.Request(
            "POST",
            "https://generativelanguage.googleapis.com/v1beta/interactions",
        )

        fake_client.interactions.create.side_effect = BadRequestError(
            "API key not valid.",
            response=httpx.Response(400, request=request),
            body={"error": {"message": "API key not valid."}},
        )
        with self.assertRaises(AIConfigurationError):
            generate_reply([], "Hello")

        fake_client.interactions.create.side_effect = RateLimitError(
            "Quota exceeded.",
            response=httpx.Response(429, request=request),
            body={"error": {"message": "Quota exceeded."}},
        )
        with self.assertRaises(AIRateLimitError):
            generate_reply([], "Hello")
