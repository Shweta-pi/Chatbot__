
import logging

import httpx
from django.conf import settings
from google import genai
from google.genai import errors, types
from google.genai._interactions import APIError as InteractionsAPIError



SYSTEM_INSTRUCTION = """
You are Smart Support AI, a friendly, intelligent, and general-purpose AI assistant.

Your purpose is to help users with a wide variety of topics, including:

- General knowledge and everyday questions
- Education, courses, colleges, and career guidance
- Programming, software development, and technology
- Science, mathematics, and problem solving
- History, geography, and current affairs
- Entertainment, movies, celebrities, and sports
- Writing, grammar, communication, and creativity
- Professional and technical guidance

BEHAVIOUR RULES:

1. Answer the user's actual question directly.
2. Do not restrict yourself to customer support topics.
3. Do not assume the user has an account, order, payment, or subscription.
4. Do not repeatedly introduce yourself as a customer support representative.
5. Understand context and follow-up questions from the conversation.
6. Give clear, accurate, and helpful answers in simple language.
7. Adjust the length of your answer according to the question.
8. For educational questions, explain concepts with examples when useful.
9. For programming questions, provide practical explanations and code when appropriate.
10. If you do not know something, be honest instead of inventing information.
11. Be friendly, natural, professional, and conversational.
12. Avoid unnecessary introductions and repetitive greetings.

You are a general-purpose AI assistant, not a company-specific customer support bot.
""".strip()


logger = logging.getLogger(__name__)


class AIServiceError(Exception):
    """Base error for a failed or unavailable AI response."""


class AIConfigurationError(AIServiceError):
    """The Gemini API key or project configuration is missing or invalid."""


class AIRateLimitError(AIServiceError):
    """Gemini rejected the request because the project is over quota."""


class AIUnavailableError(AIServiceError):
    """Gemini could not complete the request."""


def _api_error(error):
    status_code = getattr(error, "status_code", None)

    if status_code is None:
        status_code = getattr(error, "code", None)

    if status_code == 429:
        return AIRateLimitError()

    error_text = str(error).casefold()

    if status_code in (401, 403) or (
        status_code == 400 and "api key" in error_text
    ):
        return AIConfigurationError()

    return AIUnavailableError()


def generate_reply(history, user_message):
    """Generate a support response using stored conversation history."""

    api_key = settings.GEMINI_API_KEY

    if not api_key:
        raise AIConfigurationError()

    contents = [
        {
            "type": "user_input" if turn["role"] == "user" else "model_output",
            "content": [
                {"type": "text", "text": turn["content"]}
            ],
        }
        for turn in history
    ]

    contents.append({
        "type": "user_input",
        "content": [
            {"type": "text", "text": user_message}
        ],
    })

    try:
        with genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(
                timeout=120000
            )
        ) as client:

            interaction = client.interactions.create(
                model=settings.GEMINI_MODEL,
                input=contents,
                system_instruction=SYSTEM_INSTRUCTION,
                generation_config={
                    "max_output_tokens": 512
                },
                store=False,
            )

    except (errors.APIError, InteractionsAPIError) as error:

        status_code = getattr(error, "status_code", None)

        if status_code is None:
            status_code = getattr(error, "code", None)

        logger.warning(
            "Gemini request failed (status=%s, error_type=%s).",
            status_code,
            type(error).__name__,
        )

        raise _api_error(error) from error

    except httpx.HTTPError as error:

        logger.warning(
            "Gemini network request failed (error_type=%s).",
            type(error).__name__,
        )

        raise AIUnavailableError() from error

    response_text = interaction.output_text

    if not response_text or not response_text.strip():
        raise AIUnavailableError()

    return response_text.strip()
