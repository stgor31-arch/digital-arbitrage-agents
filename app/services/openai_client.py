from app.services.config import settings


def get_openai_client():
    if not settings.openai_api_key:
        return None

    from openai import OpenAI

    return OpenAI(api_key=settings.openai_api_key)
