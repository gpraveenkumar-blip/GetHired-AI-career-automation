from app.llm.providers.openai_compatible import OpenAICompatibleProvider


class LlamaCppProvider(OpenAICompatibleProvider):
    provider_key = "llama_cpp"
    label = "llama.cpp server"
    default_base_url = "http://localhost:8080/v1"
    default_model = "local-model"
    default_models = []
    requires_api_key = False
    is_local = True
    category = "local"
