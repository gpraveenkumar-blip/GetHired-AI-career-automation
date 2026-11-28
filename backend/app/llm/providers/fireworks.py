from app.llm.providers.openai_compatible import OpenAICompatibleProvider


class FireworksProvider(OpenAICompatibleProvider):
    provider_key = "fireworks"
    label = "Fireworks AI"
    default_base_url = "https://api.fireworks.ai/inference/v1"
    default_model = "accounts/fireworks/models/llama-v3p1-70b-instruct"
    default_models = ["accounts/fireworks/models/llama-v3p1-70b-instruct",
                      "accounts/fireworks/models/qwen2p5-72b-instruct"]
    supports_tools = True
