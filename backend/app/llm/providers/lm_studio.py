from app.llm.providers.openai_compatible import OpenAICompatibleProvider


class LMStudioProvider(OpenAICompatibleProvider):
    provider_key = "lm_studio"
    label = "LM Studio"
    default_base_url = "http://localhost:1234/v1"
    default_model = "local-model"
    default_models = []
    requires_api_key = False
    is_local = True
    category = "local"
