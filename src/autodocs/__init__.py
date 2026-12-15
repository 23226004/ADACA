"""autodocs — AI Harness Engineering Standard 엔진 (init / adopt / audit / check)."""


def __getattr__(name: str) -> str:
    """소스·플러그인은 자체 체크아웃, 설치한 휠은 해당 배포 메타데이터를 읽는다."""
    if name != "__version__":
        raise AttributeError(name)
    from pathlib import Path

    source = Path(__file__).resolve().parents[1]
    project = source.parent / "pyproject.toml"
    if source.name == "src" and project.is_file():
        try:
            import tomllib
        except ModuleNotFoundError:  # Python 3.10 개발 환경
            import tomli as tomllib
        return tomllib.loads(project.read_text(encoding="utf-8"))["project"]["version"]

    from importlib.metadata import version
    return version("autodocs")
