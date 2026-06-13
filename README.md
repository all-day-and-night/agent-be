# agent-be

LangChain 기반 AI 서비스 백엔드. 대규모 트래픽 처리를 위한 시맨틱 캐시, Redis Streams 실시간 SSE, Kafka 비동기 처리, Circuit Breaker, Rate Limiting 등 프로덕션 패턴 학습용 프로젝트.

## 기술 스택

| 레이어 | 기술 |
|--------|------|
| API 서버 | FastAPI + Uvicorn |
| AI 체인 | LangChain (OpenAI / AWS Bedrock / Ollama / EKS vLLM) |
| 캐시 | Redis Stack (시맨틱 캐시 + 세션 히스토리) |
| 실시간 스트리밍 | Redis Streams (XADD / XREAD BLOCK) |
| 비동기 처리 | Kafka (KRaft) + aiokafka |
| 백그라운드 태스크 | Celery + Redis Broker |
| 관측성 | Prometheus metrics + OpenTelemetry tracing + structlog |
| 컨테이너 | Docker / Kubernetes (Rancher Desktop) |

---

## 아키텍처

### 동기 경로

```
POST /v1/chat/completions
  → Rate Limit → Semantic Cache 조회
  ├─ 캐시 히트 → 즉시 반환
  └─ 캐시 미스 → LangChain LCEL (Circuit Breaker + Retry) → LLM → 응답

POST /v1/chat/stream/direct
  → LangChain astream() → SSE 토큰 단위 전송
```

### 비동기 패턴 A — LLM 채팅 (Kafka + Redis Streams + SSE)

```
① POST /v1/chat/async
     Idempotency 체크 → Kafka (llm-requests) 발행 → job_id 즉시 반환

② Kafka Worker
     chat_stream() 실행
     ├─ 청크마다   XADD stream:llm:{job_id} {type:chunk}
     ├─ 완료 시    XADD stream:llm:{job_id} {type:end}
     └─ 완성 결과  Redis SET llm:result:{job_id}  ← 폴링 호환용

③ Client 수신 (택 1)
     GET /v1/chat/stream/{job_id}  →  XREAD BLOCK  →  SSE 청크 단위 실시간
     GET /v1/chat/job/{job_id}     →  Redis GET    →  JSON 완성 결과 폴링
```

> **왜 2단계인가 (POST → job_id → GET SSE)?**
> - API 서버와 Worker 완전 분리 — 서버 재시작해도 Worker 처리는 계속됨
> - SSE 연결 끊겨도 재연결 시 Redis Streams(`last_id=0`)에서 처음부터 재수신
> - 로드밸런서가 다른 서버로 라우팅해도 Redis Streams가 공유 상태이므로 동일하게 수신
> - SSE 미지원 클라이언트는 동일 job_id로 GET 폴링 fallback 가능

### 비동기 패턴 B — 장시간 작업 (Kafka + GET 폴링) `[구현 예정]`

```
① POST /v1/image/async
     Kafka (image-requests) 발행 → job_id 즉시 반환

② Kafka Worker
     generate_image() 실행 (수십 초 ~ 수 분)
     └─ 완료 시 Redis SET image:result:{job_id}   ← Streams XADD 없음

③ GET /v1/image/job/{job_id}
     Redis GET 폴링 → 완성 결과 1회 반환
```

> 중간 청크가 없는 작업은 SSE 불필요 — 완성 후 1회 폴링이 적합

### 패턴 선택 기준

| | 패턴 A (Redis Streams + SSE) | 패턴 B (GET 폴링) |
|---|---|---|
| 언제 | LLM 응답처럼 청크 단위 중간 결과가 있을 때 | 이미지·동영상처럼 완성 전까지 중간 결과 없을 때 |
| 결과 전달 | XADD → XREAD BLOCK → SSE | Redis SET → GET 폴링 |
| Kafka 토픽 | `llm-requests` | `image-requests` (구현 예정) |

### Celery Worker (배치·스케줄 전용)

```
Celery Worker  ←  Redis Broker (DB2)
  ├── process_batch_llm_request   llm queue        (지수 백오프 6회)
  ├── embed_and_store_document    embedding queue  (지수 백오프 4회)
  └── cleanup_expired_sessions    maintenance      (Beat 매일 03:00)
```

### Redis DB 구성

```
DB 0  시맨틱 캐시         RediSearch 벡터 인덱스
DB 1  세션 히스토리        RedisChatMessageHistory
DB 2  Celery Broker
DB 3  Celery Backend
DB 4  Idempotency Key    job_id dedup (TTL 300s)
DB 5  Rate Limit 카운터   slowapi
DB 6  Redis Streams      LLM 청크 실시간 전달 (TTL 3600s)
```

> DB0 시맨틱 캐시는 RediSearch 모듈 필요 → `redis/redis-stack-server` 이미지 사용

---

## LLM Provider

| provider 값 | 모델 | 비고 |
|-------------|------|------|
| `openai` | gpt-4o | 기본값, OPENAI_API_KEY 필요 |
| `bedrock` | claude-3-5-sonnet | AWS 자격증명 필요 |
| `local` | Ollama (llama3.1 등) | 로컬 실행, 키 불필요 |
| `eks` | vLLM / TGI 엔드포인트 | 클러스터 내부 서빙 |

---

## 실행 방법

### docker-compose (개발용 전체 스택)

```bash
cp .env.example .env
# .env에 OPENAI_API_KEY 입력

docker-compose up -d
```

Ollama 포함:
```bash
docker-compose --profile local-llm up -d
```

모니터링 포함:
```bash
docker-compose --profile monitoring up -d
```

### Rancher Desktop k8s 하이브리드 (앱은 k8s, 인프라는 docker-compose)

```bash
vi kubernetes/secret.yaml   # 실제 키 입력

./scripts/k8s-local-deploy.sh

kubectl port-forward svc/agent-be 8000:80
```

종료:
```bash
./scripts/k8s-local-teardown.sh
```

---

## API 엔드포인트

| 메서드 | 경로 | 설명 |
|--------|------|------|
| GET | `/v1/health` | 헬스체크 (Redis, Kafka 연결 확인) |
| POST | `/v1/chat/completions` | 동기 채팅 (시맨틱 캐시 적용) |
| POST | `/v1/chat/stream/direct` | 동기 SSE 스트리밍 (토큰 단위) |
| POST | `/v1/chat/async` | 비동기 채팅 — Kafka 발행, job_id 반환 |
| GET | `/v1/chat/stream/{job_id}` | 비동기 결과 SSE — Redis Streams XREAD BLOCK |
| GET | `/v1/chat/job/{job_id}` | 비동기 결과 폴링 — Redis GET |
| GET | `/metrics` | Prometheus 메트릭 |

### 요청 예시

```bash
# 동기 채팅
curl -X POST http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"input": "LangChain이 뭔가요?", "provider": "local"}'

# 비동기 채팅 — ① job_id 발급
curl -X POST http://localhost:8000/v1/chat/async \
  -H "Content-Type: application/json" \
  -d '{"job_id": "my-job-001", "session_id": "s1", "input": "안녕", "provider": "openai"}'

# 비동기 채팅 — ② SSE 스트리밍 수신 (Redis Streams XREAD BLOCK)
curl -N http://localhost:8000/v1/chat/stream/my-job-001

# 비동기 채팅 — ② 결과 폴링 (SSE 미지원 클라이언트)
curl http://localhost:8000/v1/chat/job/my-job-001
```

---

## 환경 변수

`.env.example` 참고. 핵심 변수:

```env
OPENAI_API_KEY=sk-...

# Redis
REDIS_URL=redis://localhost:6379/0
REDIS_STREAM_DB=6
STREAM_CHUNK_TTL_SECONDS=3600

# Kafka
KAFKA_BOOTSTRAP_SERVERS=localhost:9092

# Celery
CELERY_BROKER_URL=redis://localhost:6379/2

# Local LLM
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3.1:8b-instruct-q4_K_M
```

---

## 주요 패턴

| 패턴 | 해결 문제 |
|------|-----------|
| **시맨틱 캐시** | 유사 질문 반복 LLM 호출 제거 — Redis 벡터 검색으로 즉시 응답 |
| **2단계 비동기 (job_id)** | API-Worker 분리, SSE 재연결 복구, 수평 확장 시 어느 서버에서도 수신 가능 |
| **Redis Streams SSE** | Kafka Worker LLM 청크를 XADD, 클라이언트 XREAD BLOCK으로 토큰 단위 실시간 수신 |
| **비동기 패턴 분리** | 청크 스트리밍(Redis Streams + SSE) vs 완성 결과 폴링(Redis SET + GET)을 Kafka 토픽으로 구분 |
| **Idempotency** | job_id Redis dedup으로 중복 Kafka 발행 차단 |
| **Circuit Breaker** | LLM 연속 실패 시 자동 차단 후 복구 (`pybreaker`) |
| **Rate Limiting** | 엔드포인트별 분당 호출 제한 (`slowapi`) |
| **지수 백오프 재시도** | Celery autoretry + LangChain with_retry 이중 적용 |
