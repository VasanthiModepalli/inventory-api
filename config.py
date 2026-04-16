from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    MONGO_URI: str = "mongodb://localhost:27017"
    DB_NAME: str = "inventory_db"
    APP_ENV: str = "development"

    class Config:
        env_file = ".env"

settings = Settings()