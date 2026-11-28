from app.llm.providers.openai_compatible import OpenAICompatibleProvider


class MistralProvider(OpenAICompatibleProvider):
    provider_key = "mistral"
    label = "Mistral AI"
    default_base_url = "https://api.mistral.ai/v1"
    default_model = "mistral-small-latest"
    default_models = ["mistral-small-latest", "mistral-large-latest", "open-mistral-nemo"]
    supports_tools = True
