import os


class Settings:
    APP_NAME = "TaskFlow Mini"
    DEBUG = os.getenv("DEBUG", "false").lower() == "true"
    MAX_TASKS = int(os.getenv("MAX_TASKS", "100"))
    DEFAULT_PRIORITY = "medium"


settings = Settings()
