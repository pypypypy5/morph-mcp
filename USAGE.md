# Morph-MCP 사용 가이드

## 설치 및 실행

### 1. 의존성 설치

```bash
cd morph-mcp
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. API 키 설정

```bash
# OpenAI 사용 시
export OPENAI_API_KEY="sk-..."

# 또는 Anthropic 사용 시
export ANTHROPIC_API_KEY="sk-ant-..."
```

### 3. MCP 서버 실행

```bash
fastmcp run src/main.py
```

또는 개발 모드:

```bash
fastmcp dev src/main.py
```

## Claude Desktop 연동

`claude_desktop_config.json`에 추가:

```json
{
  "mcpServers": {
    "morph-mcp": {
      "command": "fastmcp",
      "args": ["run", "/absolute/path/to/morph-mcp/src/main.py"],
      "env": {
        "OPENAI_API_KEY": "sk-..."
      }
    }
  }
}
```

## 사용 예시

### 예시 1: 나무위키 크롤러

```
User: 나무위키에서 키워드로 검색하는 크롤러를 만들어줘

Claude: [morph tool 호출]
- target: "나무위키"
- description: "키워드로 문서 검색하고 본문 가져오기"
- test_query: "Python"
- provider: "openai"

MCP: ✅ 나무위키 scraper generated successfully!
     Use fetch(query) to scrape content.

User: 나무위키에서 "인공지능" 검색해줘

Claude: [fetch tool 호출]
- query: "인공지능"

MCP: <html>... 나무위키 인공지능 문서 내용 ...</html>
```

### 예시 2: 공식 문서 크롤러

```
User: Python 공식 문서 크롤러 만들어줘

Claude: [morph tool 호출]
- target: "Python 공식 문서"
- description: "docs.python.org에서 특정 페이지 가져오기"
- test_query: "tutorial"
- provider: "openai"

MCP: ✅ Python 공식 문서 scraper generated successfully!

User: Python tutorial 페이지 가져와줘

Claude: [fetch tool 호출]
- query: "tutorial"

MCP: <html>... Python tutorial 내용 ...</html>
```

### 예시 3: GitHub README 크롤러

```
User: GitHub README를 가져오는 크롤러 만들어줘

Claude: [morph tool 호출]
- target: "GitHub"
- description: "github.com/{owner}/{repo}의 README 가져오기"
- test_query: "anthropics/claude-code"
- provider: "openai"

MCP: ✅ GitHub scraper generated successfully!

User: anthropics/claude-code의 README 가져와줘

Claude: [fetch tool 호출]
- query: "anthropics/claude-code"

MCP: <html>... README 내용 ...</html>
```

## Tools 설명

### morph(target, description, test_query, provider, api_key)

크롤러를 생성합니다. **한 번만 실행 가능**합니다.

**Parameters**:
- `target` (str): 타겟 사이트 이름 (예: "나무위키", "Python Docs")
- `description` (str): 무엇을 크롤링할지 상세 설명
- `test_query` (str): 테스트에 사용할 샘플 쿼리
- `provider` (str, optional): "openai" 또는 "anthropic" (기본값: "openai")
- `api_key` (str, optional): API 키 (환경변수 있으면 생략 가능)

**Returns**:
- 성공: `"✅ {target} scraper generated successfully!"`
- 실패: `"❌ Failed to generate scraper: {error}"`
- 이미 morphed: `"❌ Already morphed into {existing}-server"`

**Example**:
```python
morph(
    target="나무위키",
    description="키워드로 https://namu.wiki/w/{query} 페이지 가져오기",
    test_query="Python",
    provider="openai"
)
```

### fetch(query)

생성된 크롤러로 콘텐츠를 가져옵니다.

**Parameters**:
- `query` (str): 검색어, URL, 또는 크롤러에 전달할 파라미터

**Returns**:
- 성공: HTML 텍스트
- 실패: `"❌ Scraper failed: {error}"`
- 아직 morph 안 함: `"❌ Not morphed yet. Call morph() first"`

**Example**:
```python
fetch("인공지능")
fetch("tutorial/intro")
fetch("https://example.com/page")
```

### status()

현재 morph-mcp 상태를 확인합니다.

**Returns**:
- Morph 모드: `"🔄 Morph mode: Ready to generate scraper"`
- Morphed 상태: `"📡 Morphed into: {target}-server"`

**Example**:
```python
status()
# → "📡 Morphed into: 나무위키-server"
```

### reset()

초기 상태로 리셋합니다. **생성된 크롤러가 삭제됩니다.**

**Returns**:
- `"✅ Reset complete. Back to morph mode."`

**Example**:
```python
reset()
# → "✅ Reset complete. Back to morph mode."
```

## 작동 원리

### morph 실행 시

1. LLM에게 타겟 사이트 크롤러 코드 생성 요청
2. 생성된 코드를 `test_query`로 실제 테스트
3. 실패하면 에러 메시지와 함께 LLM에게 재요청
4. 성공할 때까지 반복 (최대 10회)
5. 성공한 코드를 `generated/scraper.py`에 저장
6. `state.json`을 `{"morphed": true, "target": "..."}`로 업데이트

### fetch 실행 시

1. `state.json` 확인 (morphed 여부)
2. `generated/scraper.py` import
3. `scraper.scrape(query)` 실행
4. 결과 반환

## 제한사항

### 1. 한 번만 morph 가능

```python
# ✅ 첫 번째 morph
morph("나무위키", "...", "test")

# ❌ 두 번째 morph 불가
morph("다른사이트", "...", "test")
# → "❌ Already morphed into 나무위키-server"

# ✅ reset 후 다시 가능
reset()
morph("다른사이트", "...", "test")
```

### 2. 정적 사이트만 지원

- ✅ SSR (Server-Side Rendered) 사이트
- ✅ 나무위키, 위키피디아, 공식 문서
- ❌ SPA (Single Page Application)
- ❌ JavaScript로 동적 렌더링되는 사이트

### 3. 최대 10회 재시도

LLM이 10번 시도해도 작동하는 코드를 생성하지 못하면 실패합니다.

```python
morph("매우복잡한사이트", "...", "test")
# [Agent] Attempt 1/10 ❌
# [Agent] Attempt 2/10 ❌
# ...
# [Agent] Attempt 10/10 ❌
# → "❌ Failed to generate working code after 10 attempts"
```

## 디버깅

### 생성된 코드 확인

```bash
cat generated/scraper.py
```

### 상태 확인

```bash
cat state.json
```

### 수동으로 크롤러 테스트

```python
import asyncio
from generated.scraper import scrape

result = asyncio.run(scrape("test_query"))
print(result)
```

### 로그 확인

morph 실행 시 콘솔에 출력됩니다:

```
[Agent] Attempt 1/10
[Agent] Generated 450 characters of code
[Agent] ❌ Test failed: HTTPStatusError: 404 Not Found
[Agent] Attempt 2/10
[Agent] Generated 420 characters of code
[Agent] ✅ Success on attempt 2!
```

## 고급 사용법

### Anthropic Claude 사용

```python
morph(
    target="example.com",
    description="...",
    test_query="test",
    provider="anthropic",  # ← OpenAI 대신 Anthropic 사용
    api_key="sk-ant-..."
)
```

### 복잡한 크롤링 로직

`description`에 상세하게 작성하면 LLM이 더 정확한 코드를 생성합니다:

```python
morph(
    target="나무위키",
    description="""
    1. query를 받으면 https://namu.wiki/w/{query} 형식으로 URL 생성
    2. GET 요청으로 HTML 가져오기
    3. .wiki-content 클래스의 내용만 추출
    4. 전체 HTML 텍스트 반환
    """,
    test_query="Python"
)
```

## 문제 해결

### Q: "❌ Failed to generate scraper" 에러

**A**: LLM이 작동하는 코드를 생성하지 못한 경우입니다.

해결 방법:
1. `description`을 더 명확하게 작성
2. `test_query`를 실제 작동하는 값으로 변경
3. 다른 LLM provider 시도 (openai ↔ anthropic)

### Q: "❌ Scraper failed" 에러

**A**: 생성된 크롤러가 실행 중 에러가 발생한 경우입니다.

해결 방법:
1. `generated/scraper.py` 확인
2. 수동으로 테스트해서 어떤 에러인지 확인
3. 필요하면 `reset()` 후 더 나은 설명으로 재생성

### Q: API 키 관련 에러

**A**: 환경변수나 파라미터로 API 키가 제공되지 않은 경우입니다.

해결 방법:
```bash
export OPENAI_API_KEY="sk-..."
# 또는
morph(..., api_key="sk-...")
```

## 기여

버그 리포트나 기능 제안은 GitHub Issues에 올려주세요.

## 라이선스

MIT
