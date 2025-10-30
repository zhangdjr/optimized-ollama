from pydantic_settings import BaseSettings
from pydantic import Field


class Config(BaseSettings):
    ollama_base_url: str = Field(
        default="http://127.0.0.1:11434",
        description="Base URL of the Ollama server",
    )


config = Config()
