from pathlib import Path
import re

p = Path("scripts/p02_r8_research_export_controller_r5.py")
s = p.read_text(encoding="utf-8")
patterns = [
    r"\ndef _check_container_view\(.*?(?=\ndef _docker_source_matches)",
    r"\n    def verify_postgres_route\(.*?(?=\n    def start_postgres)",
    r"\n    def remove_control_files\(.*?(?=\n    def validate_output)",
    r"\n    def remove_network\(.*?(?=\n    def persist_receipt)",
]
for pattern in patterns:
    s, count = re.subn(pattern, "", s, flags=re.S)
    if count != 1:
        raise SystemExit(f"expected one dead-code block, got {count}: {pattern}")
p.write_text(s, encoding="utf-8")
