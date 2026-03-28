from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "postgresql://tdnet:tdnet@db:5432/tdnet"
    anthropic_api_key: str = ""
    discord_webhook_url: str = ""
    line_channel_access_token: str = ""
    line_user_id: str = ""
    scrape_interval_minutes: int = 15
    notification_time: str = "16:30"
    twitter_api_key: str = ""
    twitter_admin_token: str = ""
    twitter_fetch_interval_hours: int = 6

    model_config = {"env_file": ".env"}


settings = Settings()
