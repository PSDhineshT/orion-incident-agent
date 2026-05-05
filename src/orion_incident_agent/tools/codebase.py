import subprocess
from pathlib import Path
from ..config import settings

def search_codebase(keyword: str) -> list[dict]:
    root = Path(settings.codebase_root)
    try:
        file_result = subprocess.run(
            ["grep", "-r", "--include=*.php", "-l", keyword, str(root)],
            capture_output=True, text=True, timeout=10,
        )
        files = file_result.stdout.strip().splitlines()[:10]
        matches = []
        for file_path in files:
            line_result = subprocess.run(
                ["grep", "-n", keyword, file_path],
                capture_output=True, text=True, timeout=5,
            )
            for line in line_result.stdout.strip().splitlines()[:5]:
                parts = line.split(":", 1)
                if len(parts) == 2:
                    lineno, content = parts
                    matches.append({
                        "file": str(Path(file_path).relative_to(root)),
                        "line": int(lineno),
                        "content": content.strip(),
                    })
        return matches
    except subprocess.TimeoutExpired:
        return []

def read_codebase_file(path: str, line_hint: int | None = None) -> dict:
    full_path = Path(settings.codebase_root) / path
    if not full_path.exists():
        return {"error": f"File not found: {path}"}
    lines = full_path.read_text(errors="replace").splitlines()
    if line_hint is not None:
        start = max(0, line_hint - 20)
        end = min(len(lines), line_hint + 20)
        content = "\n".join(f"{i+start+1}: {l}" for i, l in enumerate(lines[start:end]))
    else:
        content = "\n".join(f"{i+1}: {l}" for i, l in enumerate(lines[:200]))
    return {"path": path, "content": content}
