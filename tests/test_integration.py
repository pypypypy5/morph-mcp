"""Integration tests for morph-mcp."""
import json
import pytest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from src.main import morph, fetch, status, reset, load_state, save_state
from src.llm_client import LLMClient


@pytest.fixture
def temp_state(tmp_path, monkeypatch):
    """Temporary state file for testing."""
    state_file = tmp_path / "state.json"
    generated_dir = tmp_path / "generated"
    scraper_file = generated_dir / "scraper.py"

    # Patch paths
    monkeypatch.setattr("src.main.STATE_FILE", state_file)
    monkeypatch.setattr("src.main.GENERATED_DIR", generated_dir)
    monkeypatch.setattr("src.main.SCRAPER_FILE", scraper_file)

    # Initialize state
    state_file.write_text('{"morphed": false, "target": null}')

    return {
        "state_file": state_file,
        "generated_dir": generated_dir,
        "scraper_file": scraper_file
    }


def test_load_state_initial(temp_state):
    """Test loading initial state."""
    state = load_state()
    assert state["morphed"] is False
    assert state["target"] is None


def test_save_state(temp_state):
    """Test saving state."""
    save_state(True, "나무위키")
    state = load_state()

    assert state["morphed"] is True
    assert state["target"] == "나무위키"


def test_status_initial(temp_state):
    """Test status in morph mode."""
    result = status()
    assert "Morph mode" in result
    assert "morph(" in result


def test_status_morphed(temp_state):
    """Test status after morphing."""
    save_state(True, "나무위키")
    result = status()

    assert "Morphed into" in result
    assert "나무위키" in result


def test_reset(temp_state):
    """Test reset functionality."""
    # Setup: morph state
    save_state(True, "나무위키")
    temp_state["generated_dir"].mkdir()
    temp_state["scraper_file"].write_text("# test")

    # Reset
    result = reset()

    assert "Reset complete" in result
    assert not temp_state["scraper_file"].exists()

    state = load_state()
    assert state["morphed"] is False


@pytest.mark.asyncio
async def test_morph_success(temp_state):
    """Test successful morph operation."""
    # Mock LLM
    with patch("src.main.create_llm_client") as mock_create:
        mock_llm = AsyncMock(spec=LLMClient)
        mock_llm.generate.return_value = """
import httpx

async def scrape(query: str) -> str:
    return f"<html>Mock {query}</html>"
"""
        mock_create.return_value = mock_llm

        # Execute morph
        result = await morph(
            target="테스트사이트",
            description="테스트 설명",
            test_query="테스트쿼리",
            provider="openai",
            api_key="test-key"
        )

        assert "✅" in result
        assert "테스트사이트" in result

        # Check state
        state = load_state()
        assert state["morphed"] is True
        assert state["target"] == "테스트사이트"

        # Check file created
        assert temp_state["scraper_file"].exists()


@pytest.mark.asyncio
async def test_morph_already_morphed(temp_state):
    """Test morph when already morphed."""
    save_state(True, "기존사이트")

    result = await morph(
        target="새사이트",
        description="설명",
        test_query="쿼리",
        api_key="test-key"
    )

    assert "❌" in result
    assert "Already morphed" in result


@pytest.mark.asyncio
async def test_fetch_not_morphed(temp_state):
    """Test fetch before morphing."""
    result = await fetch("query")

    assert "❌" in result
    assert "Not morphed" in result


@pytest.mark.asyncio
async def test_fetch_success(temp_state):
    """Test successful fetch operation."""
    # Setup: create scraper
    save_state(True, "테스트")
    temp_state["generated_dir"].mkdir()

    scraper_code = """
async def scrape(query: str) -> str:
    return f"<html>Result for {query}</html>"
"""
    temp_state["scraper_file"].write_text(scraper_code)

    # Execute fetch
    result = await fetch("Python")

    assert "Result for Python" in result
    assert "<html>" in result


@pytest.mark.asyncio
async def test_fetch_scraper_error(temp_state):
    """Test fetch when scraper raises error."""
    # Setup: create scraper that raises error
    save_state(True, "테스트")
    temp_state["generated_dir"].mkdir()

    scraper_code = """
async def scrape(query: str) -> str:
    raise ValueError("Test error")
"""
    temp_state["scraper_file"].write_text(scraper_code)

    # Execute fetch
    result = await fetch("query")

    assert "❌" in result
    assert "Test error" in result


@pytest.mark.asyncio
async def test_full_flow(temp_state):
    """Test complete morph -> fetch flow."""
    # 1. Check initial status
    result = status()
    assert "Morph mode" in result

    # 2. Morph
    with patch("src.main.create_llm_client") as mock_create:
        mock_llm = AsyncMock(spec=LLMClient)
        mock_llm.generate.return_value = """
async def scrape(query: str) -> str:
    return f"<html>Content: {query}</html>"
"""
        mock_create.return_value = mock_llm

        result = await morph(
            target="Example",
            description="Example scraper",
            test_query="test",
            api_key="test-key"
        )

        assert "✅" in result

    # 3. Check status after morph
    result = status()
    assert "Morphed into" in result
    assert "Example" in result

    # 4. Fetch
    result = await fetch("TestQuery")
    assert "Content: TestQuery" in result

    # 5. Try to morph again (should fail)
    result = await morph(
        target="Another",
        description="desc",
        test_query="test",
        api_key="test-key"
    )
    assert "❌" in result
    assert "Already morphed" in result
