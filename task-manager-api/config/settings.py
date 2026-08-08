"""Configuração da aplicação — única fonte de valores que mudam por ambiente.

Recebe o mapa de ambiente por parâmetro (em vez de ler `os.environ` direto) para
que um teste consiga construir `Settings({"DATABASE_URI": "sqlite://"})` sem
alterar o processo.
"""
import os


class Settings:
    def __init__(self, env=None):
        env = os.environ if env is None else env

        self.app_env = env.get("APP_ENV", "development")
        self.debug = self._as_bool(env.get("DEBUG"), default=self.app_env != "production")
        self.host = env.get("HOST", "127.0.0.1")
        self.port = int(env.get("PORT", "5000"))
        self.database_uri = env.get("DATABASE_URI", "sqlite:///tasks.db")
        self.log_level = env.get("LOG_LEVEL", "INFO")
        self.cors_origins = env.get("CORS_ORIGINS", "*")
        self.secret_key = self._require_secret(env, "SECRET_KEY")

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @staticmethod
    def _require_secret(env, key: str) -> str:
        """Segredo sem default em produção.

        Um fallback silencioso em produção é o mesmo bug de segredo hardcoded com
        um passo a mais: melhor a aplicação não subir.
        """
        value = env.get(key)
        if value:
            return value
        if env.get("APP_ENV") == "production":
            raise RuntimeError(f"{key} é obrigatório quando APP_ENV=production")
        return "dev-only-insecure-secret-key"

    @staticmethod
    def _as_bool(raw, default: bool) -> bool:
        if raw is None:
            return default
        return raw.strip().lower() in ("1", "true", "yes", "on")
