from app.llm.providers.openai_compatible import OpenAICompatibleProvider


class GroqProvider(OpenAICompatibleProvider):
    provider_key = "groq"
    label = "Groq"
    default_base_url = "https://api.groq.com/openai/v1"
    # Llama chat models left Groq's free plan in 2026; these are the free-tier models.
    default_model = "openai/gpt-oss-120b"
    default_models = ["openai/gpt-oss-120b", "openai/gpt-oss-20b", "qwen/qwen3.8-27b"]
    supports_tools = True
