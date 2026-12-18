from functools import lru_cache
from pathlib import Path
from typing import Literal
from pydantic import Field, SecretStr, model_validator

from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL


AnswerMode = Literal['standard', 'deep']


class Settings(BaseSettings):
    """集中管理运行配置，开发环境可使用 .env，部署环境使用系统变量。"""

    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[3] / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "智演安巷 API"
    report_font_path: str = ""
    app_env: str = "development"
    api_prefix: str = "/api/v1"
    database_url: str = ""
    mysql_host: str = ""
    mysql_port: int = Field(default=3306, ge=1, le=65535)
    mysql_database: str = ""
    mysql_user: str = ""
    mysql_password: SecretStr = SecretStr("")
    jwt_secret: str = "replace-this-before-any-non-development-run"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    refresh_token_expire_days: int = Field(default=7, ge=1, le=30)
    bootstrap_admin_username: str = "admin"
    bootstrap_admin_password: str = "Zhiyan@2026"
    # 本地开发既支持 localhost，也支持浏览器直接打开的 127.0.0.1。
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    assistant_provider: Literal["offline", "compatible", "ollama"] = "offline"
    assistant_base_url: str = ""
    assistant_model: str = ""
    assistant_deep_model: str = ""
    assistant_api_key: SecretStr = SecretStr("")
    assistant_timeout_seconds: int = Field(default=40, ge=5, le=90)
    decision_solver: Literal['heuristic', 'ortools_cp_sat'] = 'heuristic'
    decision_intent_url: str = ''
    decision_intent_model: str = 'Qwen/Qwen3-4B-Instruct-2507'
    decision_intent_revision: str = ''
    decision_intent_timeout_seconds: int = Field(default=25, ge=2, le=60)
    speech_provider: Literal['disabled', 'xfyun_iat_v1', 'qwen_local'] = 'disabled'
    speech_asr_url: str = ''
    speech_asr_model: str = 'Qwen/Qwen3-ASR-0.6B'
    tts_provider: Literal['disabled', 'qwen_local'] = 'disabled'
    speech_tts_url: str = ''
    speech_tts_model: str = 'Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice'
    speech_tts_speaker: str = 'Vivian'
    speech_local_timeout_seconds: int = Field(default=90, ge=5, le=180)
    speech_app_id: str = ''
    speech_api_key: SecretStr = SecretStr('')
    speech_api_secret: SecretStr = SecretStr('')
    knowledge_embedding_url: str = ''
    knowledge_embedding_provider: Literal['remote', 'local'] = 'remote'
    knowledge_embedding_cache_dir: Path = Path(__file__).resolve().parents[3] / 'tmp' / 'embedding-models'
    knowledge_embedding_threads: int = Field(default=2, ge=1, le=8)
    knowledge_embedding_local_min_similarity: float = Field(default=.56, ge=0, le=1)
    knowledge_embedding_model: str = ''
    knowledge_embedding_key: SecretStr = SecretStr('')
    participant_invite_hours: int = Field(default=8, ge=1, le=72)

    @model_validator(mode="after")
    def validate_deployment(self):
        self.app_env = self.app_env.strip().lower()
        from app.core.loopback import loopback_url
        for url in (self.decision_intent_url, self.speech_asr_url, self.speech_tts_url):
            if url:
                loopback_url(url)
        mysql_fields = [self.mysql_host, self.mysql_database, self.mysql_user, self.mysql_password.get_secret_value()]
        if not self.database_url and any(mysql_fields) and not all(mysql_fields):
            raise ValueError("请完整配置 MYSQL_HOST、MYSQL_DATABASE、MYSQL_USER 和 MYSQL_PASSWORD。")
        if self.app_env != "development":
            if len(self.jwt_secret.encode()) < 32 or len(set(self.jwt_secret)) < 12 or self.jwt_secret == "replace-this-before-any-non-development-run":
                raise ValueError("非开发环境必须配置至少 32 字节的独立 JWT_SECRET。")
            if self.bootstrap_admin_password == "Zhiyan@2026" or len(self.bootstrap_admin_password) < 14:
                raise ValueError("非开发环境必须设置至少 14 字符的独立管理员初始密码。")
            if not self.cors_origin_list or any(origin == "*" or not origin.startswith("https://") for origin in self.cors_origin_list):
                raise ValueError("非开发环境 CORS_ORIGINS 必须明确列出 HTTPS 前端地址。")
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def database_connection(self) -> str | URL:
        if self.database_url:
            return self.database_url
        if self.mysql_host:
            return URL.create('mysql+pymysql', username=self.mysql_user,
                password=self.mysql_password.get_secret_value(), host=self.mysql_host,
                port=self.mysql_port, database=self.mysql_database, query={'charset': 'utf8mb4'})
        return 'postgresql+psycopg://zhiyan@localhost:5432/zhiyan_anxiang'

    def assistant_model_for(self, mode: AnswerMode) -> str:
        return self.assistant_deep_model if mode == 'deep' else self.assistant_model


@lru_cache
def get_settings() -> Settings:
    return Settings()
