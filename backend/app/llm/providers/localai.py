from app.llm.providers.openai_compatible import OpenAICompatibleProvider


class LocalAIProvider(OpenAICompatibleProvider):
    provider_key = "localai"
    label = "LocalAI"
    default_base_url = "http://localhost:8080/v1"
    default_model = "gpt-4"
    default_models = []
    requires_api_key = False
    is_local = True
    category = "local"
