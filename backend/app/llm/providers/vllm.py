from app.llm.providers.openai_compatible import OpenAICompatibleProvider


class VLLMProvider(OpenAICompatibleProvider):
    provider_key = "vllm"
    label = "vLLM"
    default_base_url = "http://localhost:8000/v1"
    default_model = "meta-llama/Llama-3.1-8B-Instruct"
    default_models = []
    requires_api_key = False
    is_local = True
    category = "local"
