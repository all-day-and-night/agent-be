from botocore.exceptions import ClientError
from langchain_aws import ChatBedrock
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from app.core.config import Settings


def _is_throttling_error(exc: Exception) -> bool:
    if isinstance(exc, ClientError):
        code = exc.response.get("Error", {}).get("Code", "")
        return code in ("ThrottlingException", "TooManyRequestsException", "ServiceUnavailableException")
    return False


def create_bedrock_llm(settings: Settings, **kwargs) -> ChatBedrock:
    return ChatBedrock(
        model_id=kwargs.get("model_id", settings.bedrock_model_id),
        region_name=settings.aws_default_region,
        model_kwargs={
            "max_tokens": kwargs.get("max_tokens", 2048),
            "temperature": kwargs.get("temperature", 0.7),
        },
        streaming=kwargs.get("streaming", True),
    )


bedrock_retry = retry(
    retry=retry_if_exception_type(ClientError),
    wait=wait_exponential(multiplier=1, min=2, max=60),
    stop=stop_after_attempt(5),
    reraise=True,
)
