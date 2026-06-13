import pybreaker

from app.core.config import get_settings

_s = get_settings()

# 공급자별 독립 Circuit Breaker — 한 공급자 장애가 다른 공급자에 영향 없음
openai_breaker = pybreaker.CircuitBreaker(
    fail_max=_s.circuit_breaker_fail_max,
    reset_timeout=_s.circuit_breaker_reset_timeout,
    name="openai",
)

bedrock_breaker = pybreaker.CircuitBreaker(
    fail_max=_s.circuit_breaker_fail_max,
    reset_timeout=_s.circuit_breaker_reset_timeout,
    name="bedrock",
)

local_breaker = pybreaker.CircuitBreaker(
    fail_max=_s.circuit_breaker_fail_max,
    reset_timeout=_s.circuit_breaker_reset_timeout,
    name="local",
)

eks_breaker = pybreaker.CircuitBreaker(
    fail_max=_s.circuit_breaker_fail_max,
    reset_timeout=_s.circuit_breaker_reset_timeout,
    name="eks",
)

BREAKERS: dict[str, pybreaker.CircuitBreaker] = {
    "openai": openai_breaker,
    "bedrock": bedrock_breaker,
    "local": local_breaker,
    "eks": eks_breaker,
}
