from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    DATABASE_URL: str
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    CORS_ORIGINS: list[str] = ["http://localhost:5173"]

    # S5-21: recuperação de senha. Os valores reais ficam só no .env (nunca no repositório).
    FRONTEND_URL: str = "http://localhost:5173"
    REDEFINICAO_SENHA_EXPIRA_MINUTOS: int = 30
    SMTP_HOST: str | None = None
    SMTP_PORT: int = 587
    SMTP_USER: str | None = None
    SMTP_PASSWORD: str | None = None
    SMTP_FROM: str | None = None

    model_config = SettingsConfigDict(env_file=".env")


settings = Settings()