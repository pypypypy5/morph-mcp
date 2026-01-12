"""Test MCP functions directly without FastMCP wrapper."""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

# Reset state
state_file = Path("state.json")
state_file.write_text('{"morphed": false, "target": null}')

# Import internal functions (before decoration)
from src.main import load_state, save_state
from src.llm_client import create_llm_client
from src.agent import generate_until_success


async def test_direct():
    """Test MCP logic directly."""

    if len(sys.argv) < 2:
        print("Usage: python test_mcp_direct.py <api_key>")
        sys.exit(1)

    api_key = sys.argv[1]

    print("=" * 60)
    print("Testing MCP Core Logic")
    print("=" * 60)

    # Test 1: State management
    print("\n[Test 1] State management")
    state = load_state()
    print(f"Initial state: {state}")
    assert state["morphed"] is False
    print("✅ Initial state correct")

    # Test 2: Generate scraper
    print("\n[Test 2] Generate scraper for example.com")
    llm = create_llm_client("openai", api_key)

    code = await generate_until_success(
        llm=llm,
        target="example.com",
        description="Fetch HTML from https://example.com (ignore query parameter)",
        test_query="test",
        max_attempts=5
    )

    print(f"✅ Generated {len(code)} characters")

    # Test 3: Save scraper
    print("\n[Test 3] Save scraper")
    generated_dir = Path("generated")
    generated_dir.mkdir(exist_ok=True)
    scraper_file = generated_dir / "scraper.py"
    scraper_file.write_text(code)
    print(f"✅ Saved to {scraper_file}")

    # Test 4: Update state
    print("\n[Test 4] Update state")
    save_state(morphed=True, target="example.com")
    state = load_state()
    print(f"Updated state: {state}")
    assert state["morphed"] is True
    assert state["target"] == "example.com"
    print("✅ State updated")

    # Test 5: Load and run scraper
    print("\n[Test 5] Load and run scraper")
    import importlib.util
    spec = importlib.util.spec_from_file_location("scraper", scraper_file)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    result = await module.scrape("test")
    print(f"✅ Fetched {len(result)} characters")
    assert len(result) > 0
    print("✅ Scraper works correctly")

    # Test 6: Verify state persistence
    print("\n[Test 6] Verify state persistence")
    state2 = load_state()
    assert state2 == state
    print("✅ State persists correctly")

    print("\n" + "=" * 60)
    print("🎉 All core logic tests passed!")
    print("=" * 60)
    print("\nSummary:")
    print("- State management: ✅")
    print("- LLM code generation: ✅")
    print("- Scraper execution: ✅")
    print("- Persistence: ✅")


if __name__ == "__main__":
    asyncio.run(test_direct())
