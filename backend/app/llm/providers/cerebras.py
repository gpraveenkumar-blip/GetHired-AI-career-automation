from app.llm.providers.openai_compatible import OpenAICompatibleProvider


class CerebrasProvider(OpenAICompatibleProvider):
    provider_key = "cerebras"
    label = "Cerebras"
    default_base_url = "https://api.cerebras.ai/v1"
    default_model = "llama3.1-8b"
    default_models = ["llama3.1-8b", "llama-3.3-70b"]
    supports_tools = False
