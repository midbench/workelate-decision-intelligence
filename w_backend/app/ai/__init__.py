"""Optional Gemini explanation layer. Never modifies the decision engine."""

from .service import ask_ai, ai_status

__all__ = ["ask_ai", "ai_status"]
