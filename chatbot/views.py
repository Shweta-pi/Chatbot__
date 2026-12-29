import json
import logging
from uuid import UUID

from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_POST

from .ai_service import (
    AIConfigurationError,
    AIRateLimitError,
    AIUnavailableError,
    generate_reply,
)
from .models import ChatMessage, Conversation


logger = logging.getLogger(__name__)
MAX_MESSAGE_LENGTH = 2000
MAX_CONTEXT_MESSAGES = 20


@ensure_csrf_cookie
def chat_home(request):
    return render(request, "chatbot/index.html")


def _session_conversation(request, create=False):
    conversation = None
    raw_conversation_id = request.session.get("conversation_id")

    if raw_conversation_id:
        try:
            conversation_id = UUID(str(raw_conversation_id))
        except (TypeError, ValueError):
            conversation_id = None

        if conversation_id is not None:
            conversation = Conversation.objects.filter(pk=conversation_id).first()

    if conversation is None and create:
        conversation = Conversation.objects.create()
        request.session["conversation_id"] = str(conversation.pk)

    return conversation


@require_GET
def chat_history(request):
    conversation = _session_conversation(request)
    messages = []

    if conversation is not None:
        messages = [
            {
                "sender": message.sender,
                "content": message.content,
                "timestamp": message.created_at.isoformat(),
            }
            for message in conversation.messages.all()
        ]

    return JsonResponse({
        "conversation_id": str(conversation.pk) if conversation else None,
        "messages": messages,
    })


@require_POST
def chatbot_response(request):
    if request.content_type != "application/json":
        return JsonResponse(
            {"error": "Content-Type must be application/json."},
            status=415,
        )

    try:
        data = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({"error": "Invalid message format."}, status=400)

    if not isinstance(data, dict):
        return JsonResponse({"error": "Invalid message format."}, status=400)

    user_message = data.get("message")
    if not isinstance(user_message, str):
        return JsonResponse({"error": "Message must be a string."}, status=400)

    user_message = user_message.strip()
    if not user_message:
        return JsonResponse({"error": "Please enter a message."}, status=400)

    if len(user_message) > MAX_MESSAGE_LENGTH:
        return JsonResponse(
            {"error": f"Messages must be {MAX_MESSAGE_LENGTH} characters or fewer."},
            status=400,
        )

    conversation = _session_conversation(request)
    history = []
    if conversation is not None:
        prior_messages = list(
            conversation.messages.order_by("-created_at", "-pk")[:MAX_CONTEXT_MESSAGES]
        )
        prior_messages.reverse()
        history = [
            {
                "role": "user" if message.sender == ChatMessage.Sender.USER else "model",
                "content": message.content,
            }
            for message in prior_messages
        ]

    try:
        bot_reply = generate_reply(history, user_message)
    except AIConfigurationError:
        logger.error("Gemini API configuration is missing or invalid.")
        return JsonResponse(
            {"error": "The AI assistant is not configured. Please contact support."},
            status=503,
        )
    except AIRateLimitError:
        logger.warning("Gemini API quota or rate limit was reached.")
        return JsonResponse(
            {"error": "The assistant is busy right now. Please try again shortly."},
            status=429,
        )
    except AIUnavailableError:
        logger.warning("Gemini API is temporarily unavailable.")
        return JsonResponse(
            {"error": "The assistant is temporarily unavailable. Please try again."},
            status=503,
        )

    with transaction.atomic():
        if conversation is None:
            conversation = Conversation.objects.create()
            request.session["conversation_id"] = str(conversation.pk)

        ChatMessage.objects.create(
            conversation=conversation,
            sender=ChatMessage.Sender.USER,
            content=user_message,
        )
        assistant_message = ChatMessage.objects.create(
            conversation=conversation,
            sender=ChatMessage.Sender.ASSISTANT,
            content=bot_reply,
        )

    return JsonResponse({
        "response": bot_reply,
        "conversation_id": str(conversation.pk),
        "timestamp": assistant_message.created_at.isoformat(),
    })


@require_POST
def clear_conversation(request):
    conversation = _session_conversation(request)
    if conversation is not None:
        conversation.delete()

    request.session.pop("conversation_id", None)
    return JsonResponse({"cleared": True})
