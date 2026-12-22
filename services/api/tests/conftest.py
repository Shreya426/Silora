"""Keep tests independent of developer credentials, including during app imports."""

from app.config import Settings

Settings.model_config["env_file"] = None
