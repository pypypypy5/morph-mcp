"""FastMCP server for morph-mcp."""
import json
import os
from pathlib import Path
from typing import Optional

from fastmcp import FastMCP

from .llm_client import create_llm_client
from .agent import generate_until_success


# Initialize FastMCP server
mcp = FastMCP("morph-mcp")

# Paths
PROJECT_ROOT = Path(__file__).parent.parent
STATE_FILE = PROJECT_ROOT / "state.json"
GENERATED_DIR = PROJECT_ROOT / "generated"
SCRAPER_FILE = GENERATED_DIR / "scraper.py"


def load_state() -> dict:
    """Load state from JSON file."""
    if not STATE_FILE.exists():
        return {"morphed": False, "target": None}

    with open(STATE_FILE, "r") as f:
        return json.load(f)


def save_state(morphed: bool, target: Optional[str] = None) -> None:
    """Save state to JSON file."""
    state = {"morphed": morphed, "target": target}
    with open(STATE_FILE, "w") as f:
        json.dump(state, f, indent=2)


@mcp.tool()
async def morph(
    target: str,
    description: str,
    test_query: str,
    provider: str = "openai",
    api_key: Optional[str] = None
) -> str:
    """Generate a scraper for a target site.

    This transforms the MCP from morph mode to fixed mode.
    Can only be called once.

    Args:
        target: Target site name (e.g., "나무위키")
        description: What to scrape (e.g., "키워드로 문서 검색")
        test_query: Sample query to test the scraper (e.g., "Python")
        provider: LLM provider ("openai" or "anthropic")
        api_key: API key for the LLM provider (optional if set in env)

    Returns:
        Success message
    """
    # Check state
    state = load_state()
    if state["morphed"]:
        return f"❌ Already morphed into {state['target']}-server. Cannot morph again."

    # Create LLM client
    try:
        llm = create_llm_client(provider, api_key)
    except ValueError as e:
        return f"❌ Error: {e}"

    # Generate scraper
    try:
        print(f"[Morph] Generating scraper for {target}...")
        code = await generate_until_success(
            llm=llm,
            target=target,
            description=description,
            test_query=test_query,
            max_attempts=10
        )

        # Save generated code
        GENERATED_DIR.mkdir(exist_ok=True)
        with open(SCRAPER_FILE, "w") as f:
            f.write(code)

        # Update state
        save_state(morphed=True, target=target)

        return f"✅ {target} scraper generated successfully!\nUse fetch(query) to scrape content."

    except Exception as e:
        return f"❌ Failed to generate scraper: {e}"


@mcp.tool()
async def fetch(query: str) -> str:
    """Fetch content using the generated scraper.

    Args:
        query: Query string (keyword, URL, etc.)

    Returns:
        Scraped HTML content
    """
    # Check state
    state = load_state()
    if not state["morphed"]:
        return "❌ Not morphed yet. Call morph() first to generate a scraper."

    # Check scraper exists
    if not SCRAPER_FILE.exists():
        return "❌ Scraper file not found. State corrupted?"

    # Import and run scraper
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location("scraper", SCRAPER_FILE)
        if not spec or not spec.loader:
            return "❌ Failed to load scraper module"

        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

        result = await module.scrape(query)
        return result

    except Exception as e:
        return f"❌ Scraper failed: {type(e).__name__}: {e}"


@mcp.tool()
def status() -> str:
    """Get current morph-mcp status.

    Returns:
        Current state information
    """
    state = load_state()
    if state["morphed"]:
        return f"📡 Morphed into: {state['target']}-server\nUse fetch(query) to scrape."
    else:
        return "🔄 Morph mode: Ready to generate scraper\nUse morph(target, description, test_query) to begin."


@mcp.tool()
def reset() -> str:
    """Reset morph-mcp to initial state.

    WARNING: This deletes the generated scraper.

    Returns:
        Success message
    """
    # Delete scraper file
    if SCRAPER_FILE.exists():
        SCRAPER_FILE.unlink()

    # Reset state
    save_state(morphed=False, target=None)

    return "✅ Reset complete. Back to morph mode."


if __name__ == "__main__":
    # Run FastMCP server
    mcp.run()
