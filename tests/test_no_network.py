import ast
from pathlib import Path

_FORBIDDEN = {"socket", "http", "urllib", "httpx", "requests", "aiohttp", "urllib3"}

_SRC = Path(__file__).resolve().parents[1] / "src" / "spindle"


def test_src_does_not_import_network_clients() -> None:
    offenders: list[str] = []
    for path in sorted(_SRC.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [alias.name.split(".")[0] for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module.split(".")[0]]
            else:
                continue
            hit = sorted(set(names) & _FORBIDDEN)
            if hit:
                offenders.append(f"{path.name}: {', '.join(hit)}")
    assert offenders == []
