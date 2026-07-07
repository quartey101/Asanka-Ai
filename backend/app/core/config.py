from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    database_url: str
    twilio_account_sid: str
    twilio_auth_token: str
    khaya_api_key: str
    clover_api_key: str
    clover_merchant_id: str

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"

settings = Settings()