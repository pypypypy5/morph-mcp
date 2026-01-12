"""Agent for generating and testing scraper code until success."""
import ast
import asyncio
import tempfile
import traceback
from pathlib import Path
from typing import Optional

from .llm_client import LLMClient


def build_prompt(target: str, description: str, error_feedback: Optional[str] = None) -> str:
    """Build prompt for LLM code generation.

    Args:
        target: Target site name (e.g., "나무위키")
        description: Description of what to scrape
        error_feedback: Optional error message from previous attempt

    Returns:
        Formatted prompt string
    """
    base_prompt = f"""정적 사이트 크롤러를 만들어줘.

타겟: {target}
목적: {description}

요구사항:
1. 함수명: async def scrape(query: str) -> str
2. httpx, beautifulsoup4만 사용 (import httpx, from bs4 import BeautifulSoup)
3. query를 받아서 HTML 텍스트를 반환
4. 에러는 예외로 raise
5. User-Agent 헤더 포함
6. follow_redirects=True 사용

예시:
```python
import httpx
from bs4 import BeautifulSoup

async def scrape(query: str) -> str:
    async with httpx.AsyncClient() as client:
        url = f"https://example.com/search?q={{query}}"
        response = await client.get(
            url,
            headers={{"User-Agent": "Mozilla/5.0"}},
            follow_redirects=True,
            timeout=10.0
        )
        response.raise_for_status()
        return response.text
```

코드만 작성하고 설명은 하지 마."""

    if error_feedback:
        base_prompt += f"\n\n이전 코드에서 에러 발생:\n{error_feedback}\n\n위 에러를 수정해서 다시 작성해줘."

    return base_prompt


async def test_code(code: str, test_query: str, timeout: float = 15.0) -> tuple[bool, Optional[str]]:
    """Test generated code with a sample query.

    Args:
        code: Generated Python code
        test_query: Sample query to test with
        timeout: Maximum execution time in seconds

    Returns:
        Tuple of (success: bool, error_message: Optional[str])
    """
    # Syntax check
    try:
        ast.parse(code)
    except SyntaxError as e:
        return False, f"Syntax error: {e}"

    # Security check - basic patterns
    dangerous_patterns = ["eval(", "exec(", "__import__", "os.system", "subprocess"]
    for pattern in dangerous_patterns:
        if pattern in code:
            return False, f"Dangerous pattern detected: {pattern}"

    # Check required function exists
    if "async def scrape(query: str)" not in code and "async def scrape(query:str)" not in code:
        return False, "Function signature must be: async def scrape(query: str) -> str"

    # Runtime test
    try:
        # Write to temporary file and import
        with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f:
            f.write(code)
            temp_path = Path(f.name)

        # Dynamic import
        import importlib.util
        spec = importlib.util.spec_from_file_location("test_scraper", temp_path)
        if not spec or not spec.loader:
            return False, "Failed to load module"

        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

        # Execute with timeout
        async def run_with_timeout():
            result = await module.scrape(test_query)
            if not isinstance(result, str):
                raise ValueError(f"scrape() must return str, got {type(result)}")
            if len(result) == 0:
                raise ValueError("scrape() returned empty string")
            return result

        result = await asyncio.wait_for(run_with_timeout(), timeout=timeout)

        # Clean up
        temp_path.unlink()

        return True, None

    except asyncio.TimeoutError:
        temp_path.unlink(missing_ok=True)
        return False, f"Timeout: execution exceeded {timeout} seconds"
    except Exception as e:
        temp_path.unlink(missing_ok=True)
        error_msg = f"{type(e).__name__}: {str(e)}\n{traceback.format_exc()}"
        return False, error_msg


async def generate_until_success(
    llm: LLMClient,
    target: str,
    description: str,
    test_query: str,
    max_attempts: int = 10
) -> str:
    """Generate scraper code until it works.

    Args:
        llm: LLM client instance
        target: Target site name
        description: Description of scraping task
        test_query: Sample query for testing
        max_attempts: Maximum number of generation attempts

    Returns:
        Working scraper code

    Raises:
        RuntimeError: If max attempts reached without success
    """
    error_feedback = None

    for attempt in range(1, max_attempts + 1):
        print(f"[Agent] Attempt {attempt}/{max_attempts}")

        # Generate code
        prompt = build_prompt(target, description, error_feedback)
        try:
            code = await llm.generate(prompt)
        except Exception as e:
            print(f"[Agent] LLM generation failed: {e}")
            error_feedback = f"LLM API error: {e}"
            await asyncio.sleep(2)  # Rate limiting
            continue

        print(f"[Agent] Generated {len(code)} characters of code")

        # Test code
        success, error = await test_code(code, test_query)

        if success:
            print(f"[Agent] ✅ Success on attempt {attempt}!")
            return code
        else:
            print(f"[Agent] ❌ Test failed: {error}")
            error_feedback = error
            await asyncio.sleep(1)

    raise RuntimeError(f"Failed to generate working code after {max_attempts} attempts")
