from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent


def test_skill_file_exists_with_matching_frontmatter_name():
    skill_path = REPO_ROOT / "skills" / "memo-house-style" / "SKILL.md"
    content = skill_path.read_text()
    assert content.startswith("---\n")
    assert "name: memo-house-style" in content
    assert "description:" in content
    assert "Demo output for illustration only" in content


def test_memory_file_exists_with_seeded_preferences():
    memory_path = REPO_ROOT / "memory" / "AGENTS.md"
    content = memory_path.read_text()
    assert "Quantify risk in concrete terms" in content
    assert "Never use definitive buy/sell language" in content
