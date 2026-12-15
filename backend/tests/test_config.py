from app.core.config import Settings


def test_normalizes_render_style_postgres_url() -> None:
    settings = Settings(DATABASE_URL="postgres://user:pass@db.example/app")

    assert settings.DATABASE_URL == "postgresql+psycopg://user:pass@db.example/app"


def test_normalizes_standard_postgres_url() -> None:
    settings = Settings(DATABASE_URL="postgresql://user:pass@db.example/app")

    assert settings.DATABASE_URL == "postgresql+psycopg://user:pass@db.example/app"


def test_preserves_explicit_postgres_driver_url() -> None:
    url = "postgresql+psycopg://user:pass@db.example/app"

    settings = Settings(DATABASE_URL=url)

    assert settings.DATABASE_URL == url
