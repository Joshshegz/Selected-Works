from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from resume.gemini import GeminiError, generate_json


class Command(BaseCommand):
    help = "Check Gemini connectivity with synthetic input."

    def handle(self, *args, **options):
        if not settings.GEMINI_API_KEY:
            raise CommandError("Set GEMINI_API_KEY in this terminal first.")
        try:
            response = generate_json(
                "Set ready to true.",
                {"example": "synthetic connectivity test"},
                {
                    "type": "object",
                    "properties": {"ready": {"type": "boolean"}},
                    "required": ["ready"],
                },
            )
        except GeminiError as error:
            raise CommandError(str(error)) from None
        if not isinstance(response, dict) or response.get("ready") is not True:
            raise CommandError("Gemini returned an unexpected response.")
        self.stdout.write(self.style.SUCCESS("Gemini accepted the key and returned structured output."))
