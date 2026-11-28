from app.llm.providers.openai_compatible import OpenAICompatibleProvider


class DeepSeekProvider(OpenAICompatibleProvider):
    provider_key = "deepseek"
    label = "DeepSeek"
    default_base_url = "https://api.deepseek.com/v1"
    default_model = "deepseek-chat"
    default_models = ["deepseek-chat", "deepseek-reasoner"]
    supports_tools = True
