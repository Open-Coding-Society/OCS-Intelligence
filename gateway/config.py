"""Configuration from environment variables."""

import os


class Settings:
    UPSTREAM_URL: str = os.environ.get(
        "UPSTREAM_URL", "http://100.75.123.203:9000"
    ).rstrip("/")
    GATEWAY_INBOUND_API_KEY: str = os.environ.get("GATEWAY_INBOUND_API_KEY", "").strip()
    RIG1_UPSTREAM_API_KEY: str = os.environ.get("RIG1_UPSTREAM_API_KEY", "").strip()
    GROUP_A_MODEL_ALIAS: str = os.environ.get("GROUP_A_MODEL_ALIAS", "qwen3.8:27b")
    GROUP_B_MODEL_ALIAS: str = os.environ.get("GROUP_B_MODEL_ALIAS", "bonsai2.5:27b")
    # Optional Rig 2 lane uses its own stored orchestrator credential.
    RIG2_MODEL_ALIAS: str = os.environ.get("RIG2_MODEL_ALIAS", "")
    RIG2_UPSTREAM_URL: str = os.environ.get(
        "RIG2_UPSTREAM_URL", "http://100.75.127.192:9000"
    ).rstrip("/")
    RIG2_UPSTREAM_API_KEY: str = os.environ.get("RIG2_UPSTREAM_API_KEY", "").strip()
    RIG2_INFLIGHT: int = int(os.environ.get("RIG2_INFLIGHT", "2"))
    # Optional Mac mini lane: the front door on Mac mini #0 (Nginx over 30 llama-servers), own key.
    MACMINI_MODEL_ALIAS: str = os.environ.get("MACMINI_MODEL_ALIAS", "")
    MACMINI_UPSTREAM_URL: str = os.environ.get(
        "MACMINI_UPSTREAM_URL", "http://100.75.222.204:9000"
    ).rstrip("/")
    MACMINI_UPSTREAM_API_KEY: str = os.environ.get("MACMINI_UPSTREAM_API_KEY", "").strip()
    MACMINI_INFLIGHT: int = int(os.environ.get("MACMINI_INFLIGHT", "30"))
    GROUP_A_INFLIGHT: int = int(os.environ.get("GROUP_A_INFLIGHT", "1"))
    GROUP_B_INFLIGHT: int = int(os.environ.get("GROUP_B_INFLIGHT", "1"))
    MAX_WAITERS_PER_WORKER: int = int(os.environ.get("MAX_WAITERS_PER_WORKER", "4"))
    KEEPALIVE_INTERVAL: float = float(
        os.environ.get("KEEPALIVE_INTERVAL_SECONDS", "15")
    )
    CONNECT_TIMEOUT: float = float(os.environ.get("CONNECT_TIMEOUT_SECONDS", "5"))
    UPSTREAM_TIMEOUT: float = float(
        os.environ.get("UPSTREAM_TIMEOUT_SECONDS", "3600")
    )


    def validate_credentials(self) -> None:
        credentials = {
            "GATEWAY_INBOUND_API_KEY": self.GATEWAY_INBOUND_API_KEY,
            "RIG1_UPSTREAM_API_KEY": self.RIG1_UPSTREAM_API_KEY,
        }
        if self.RIG2_MODEL_ALIAS:
            credentials["RIG2_UPSTREAM_API_KEY"] = self.RIG2_UPSTREAM_API_KEY
        if self.MACMINI_MODEL_ALIAS:
            credentials["MACMINI_UPSTREAM_API_KEY"] = self.MACMINI_UPSTREAM_API_KEY
        for name, value in credentials.items():
            if not value or value.startswith("CHANGE_ME"):
                raise RuntimeError(f"{name} must contain a service credential")
        if len(set(credentials.values())) != len(credentials):
            raise RuntimeError("Each admission gateway hop requires a separate credential")


settings = Settings()
