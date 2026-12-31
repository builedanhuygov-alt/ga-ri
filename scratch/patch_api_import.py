from pathlib import Path

path = Path("api_server.py")
text = path.read_text(encoding="utf-8")

target = "import gari_agent_orchestrator\n"
if target not in text:
    target = "import gari_agent_orchestrator\r\n"

replacement = target + ("import gari_smart_calendar\r\n" if "\r\n" in target else "import gari_smart_calendar\n")
assert target in text, "Target not found in api_server.py"

text = text.replace(target, replacement, 1)
path.write_text(text, encoding="utf-8")
print("Successfully added import gari_smart_calendar")
