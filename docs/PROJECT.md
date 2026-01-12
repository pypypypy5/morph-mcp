# Morph-MCP 프로젝트 설계서

## 1. 프로젝트 개요

### 1.1 목적
정적 사이트를 크롤링하는 MCP를 LLM으로 즉석 생성. 성공할 때까지 무한 반복.

### 1.2 핵심 개념
- **초기**: morph 명령으로 크롤러 생성
- **변환 후**: fetch 명령으로 크롤링만 수행
- **최소 기능**: 단순 HTML 가져오기만 성공하면 OK

### 1.3 기술 스택
- **프레임워크**: FastMCP
- **언어**: Python 3.10+
- **LLM API**: 추상화 (OpenAI/Anthropic 교체 가능)
- **크롤링**: httpx, beautifulsoup4만
- **테스트**: pytest

---

## 2. 시스템 아키텍처

### 2.1 모듈 구조 (최소화)

```
morph-mcp/
├── src/
│   ├── main.py              # FastMCP 서버 (morph/fetch tool)
│   ├── llm_client.py        # LLM 추상화 (OpenAI/Anthropic)
│   └── agent.py             # 성공할때까지 반복 루프
├── tests/
│   ├── test_llm_client.py
│   ├── test_agent.py
│   └── test_integration.py
├── generated/
│   └── scraper.py           # 생성된 크롤러 (고정 이름)
├── state.json               # {"morphed": bool, "target": str}
└── requirements.txt
```

### 2.2 모듈 설명

#### 2.2.1 `main.py`
**책임**: FastMCP 서버

**Tools**:
1. `morph(target: str, description: str)`
   - state.json 읽기 → morphed면 에러
   - agent.generate_until_success() 호출
   - generated/scraper.py 저장
   - state.json 업데이트

2. `fetch(query: str) -> str`
   - state.json 읽기 → morphed 아니면 에러
   - generated/scraper.py import 후 실행
   - 결과 반환

**Input/Output**:
```python
morph("나무위키", "키워드로 문서 검색") → "크롤러 생성 완료"
fetch("Python") → "HTML 내용..."
```

#### 2.2.2 `llm_client.py`
**책임**: LLM API 추상화

**인터페이스**:
```python
class LLMClient(ABC):
    @abstractmethod
    async def generate(self, prompt: str) -> str:
        pass

class OpenAIClient(LLMClient):
    async def generate(self, prompt: str) -> str:
        # OpenAI API 호출

class AnthropicClient(LLMClient):
    async def generate(self, prompt: str) -> str:
        # Anthropic API 호출
```

**Input/Output**:
- Input: 프롬프트 문자열
- Output: 생성된 코드 문자열
- Side Effect: API 호출

#### 2.2.3 `agent.py`
**책임**: 성공할 때까지 코드 생성 반복

**인터페이스**:
```python
async def generate_until_success(
    llm: LLMClient,
    target: str,
    description: str,
    test_query: str
) -> str:
    """성공할 때까지 무한 반복"""
    while True:
        code = await llm.generate(build_prompt(target, description))
        if await test_code(code, test_query):
            return code
```

**로직**:
1. LLM에게 코드 생성 요청
2. 임시로 코드 실행해서 테스트
3. 성공하면 return, 실패하면 에러 메시지 포함해서 재요청
4. 무한 반복 (최대 10회 제한)

**Input/Output**:
- Input: target, description, test_query
- Output: 검증된 크롤러 코드
- Side Effect: LLM API 호출, 임시 코드 실행

---

## 3. 데이터 흐름

### 3.1 morph 플로우

```
[User] morph("나무위키", "키워드로 검색")
  ↓
[main.py]
  ↓ state.json 체크 (morphed == false)
  ↓
[agent.py] generate_until_success()
  ↓ 루프 시작
  ├─→ [llm_client.py] 코드 생성
  ├─→ [agent.py] test_code() 실행
  ├─→ 실패? → 에러 메시지 + 재시도
  └─→ 성공? → 코드 반환
  ↓
[main.py]
  ↓ generated/scraper.py 저장
  ↓ state.json 업데이트 {"morphed": true, "target": "나무위키"}
  ↓
[User] ← "✅ 나무위키 크롤러 생성 완료"
```

### 3.2 fetch 플로우

```
[User] fetch("Python")
  ↓
[main.py]
  ↓ state.json 체크 (morphed == true)
  ↓ import generated.scraper
  ↓ scraper.scrape("Python")
  ↓
[generated/scraper.py]
  ↓ HTTP 요청 → HTML 파싱
  ↓
[User] ← HTML 내용
```

---

## 4. 테스트 전략

### 4.1 단위 테스트

#### `test_llm_client.py`
```python
@pytest.mark.asyncio
async def test_openai_client():
    # Mock API로 generate() 테스트

async def test_anthropic_client():
    # Mock API로 generate() 테스트
```

#### `test_agent.py`
```python
@pytest.mark.asyncio
async def test_generate_until_success():
    # Mock LLM: 첫 시도 실패 → 두 번째 성공
    # 반환된 코드가 test_code 통과하는지 확인

async def test_max_retry():
    # 10회 실패 시 에러
```

### 4.2 통합 테스트

#### `test_integration.py`
```python
@pytest.mark.asyncio
async def test_full_flow():
    # 1. morph 호출 (Mock LLM)
    # 2. state.json 확인
    # 3. fetch 호출
    # 4. 결과 확인
```

---

## 5. LLM 프롬프트

### 5.1 코드 생성 프롬프트 (초안)

```python
PROMPT = f"""
정적 사이트 크롤러를 만들어줘.

타겟: {target}
목적: {description}

요구사항:
1. 함수명: async def scrape(query: str) -> str
2. httpx, beautifulsoup4만 사용
3. query를 받아서 HTML 텍스트를 반환
4. 에러는 예외로 raise

예시:
async def scrape(query: str) -> str:
    async with httpx.AsyncClient() as client:
        response = await client.get(...)
        return response.text
"""
```

### 5.2 재시도 프롬프트

```python
RETRY_PROMPT = f"""
이전 코드에서 에러 발생:
{error_message}

수정해서 다시 작성해줘.
"""
```

---

## 6. 개발 순서

1. `llm_client.py` 구현 (OpenAI만 먼저)
2. `agent.py` 구현 (무한 반복 로직)
3. `main.py` FastMCP 서버 (morph/fetch tool)
4. 테스트 작성
5. Anthropic 클라이언트 추가

---

## 7. 의존성

```txt
fastmcp
httpx
beautifulsoup4
openai
anthropic
pytest
pytest-asyncio
```

---

## 8. 생성된 크롤러 예시

```python
# generated/scraper.py
import httpx
from bs4 import BeautifulSoup

async def scrape(query: str) -> str:
    async with httpx.AsyncClient() as client:
        url = f"https://namu.wiki/w/{query}"
        response = await client.get(url, follow_redirects=True)
        return response.text
```

---

## 9. 성공 기준

- ✅ morph 실행 → 크롤러 생성 → state.json 업데이트
- ✅ fetch 실행 → HTML 반환
- ✅ LLM 생성 코드가 실제 작동
- ✅ 재시도 로직 작동 (실패 → 재생성)

---

## 10. 제약사항

- 1회만 morph 가능 (reset() 으로 초기화 가능)
- 정적 사이트만 지원 (JS 렌더링 불가)
- 최대 10회 재시도 후 실패

---

## 11. 테스트 결과

### 실제 API 테스트 결과 (2025-01-12)

**Test 1: example.com**
```
[Agent] Attempt 1/5 ❌ 404 에러
[Agent] Attempt 2/5 ❌ 404 에러
[Agent] Attempt 3/5 ✅ 성공!
✅ 513자 HTML 가져옴
```

**Test 2: 전체 워크플로우**
```
✅ State management 작동
✅ LLM code generation 성공 (1회 시도)
✅ Scraper execution 성공
✅ Persistence 작동
```

### 생성된 크롤러 예시

```python
import httpx
from bs4 import BeautifulSoup

async def scrape(query: str) -> str:
    async with httpx.AsyncClient() as client:
        url = "https://example.com"
        response = await client.get(
            url,
            headers={"User-Agent": "Mozilla/5.0"},
            follow_redirects=True,
            timeout=10.0
        )
        response.raise_for_status()
        return response.text
```

---

## 12. 구현 완료 사항

- ✅ LLM 추상화 (OpenAI/Anthropic)
- ✅ 재시도 로직 (성공 시까지 반복)
- ✅ FastMCP 서버 (4개 tool)
- ✅ 상태 관리 (JSON 기반)
- ✅ 안전성 (generated/ 격리, 위험 패턴 검사)
- ✅ 단위 테스트
- ✅ 통합 테스트
- ✅ 실제 API 검증
