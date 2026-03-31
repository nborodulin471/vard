from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: str = "development"
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    database_url: str = "postgresql+psycopg://collab_user:collab_pass@localhost:5432/collab_ide"
    cors_origins: str = "http://localhost:5173"
    python_execution_timeout_seconds: int = 5
    python_execution_max_source_size: int = 10_000
    r_execution_timeout_seconds: int = 5
    r_execution_max_source_size: int = 10_000
    rscript_binary: str = "Rscript"
    csv_import_storage_dir: str = "/tmp/vard_csv_imports"
    jwt_secret_key: str = "change-me-in-prod"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 60 * 24

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @property
    def cors_origins_list(self) -> list[str]:
        # Supports comma-separated value: "url1,url2,url3".
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


settings = Settings()
