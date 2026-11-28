from app.llm.providers.openai_compatible import OpenAICompatibleProvider


class TogetherProvider(OpenAICompatibleProvider):
    provider_key = "together"
    label = "Together AI"
    default_base_url = "https://api.together.xyz/v1"
    default_model = "meta-llama/Llama-3.3-70B-Instruct-Turbo"
    default_models = ["meta-llama/Llama-3.3-70B-Instruct-Turbo", "Qwen/Qwen2.5-72B-Instruct-Turbo"]
    supports_tools = True
