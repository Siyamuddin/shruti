from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import URL, create_engine, event
from sqlalchemy.orm import sessionmaker

from .config import Settings
from .models import PROFILE, UserPreferences


class Database:
    def __init__(self, settings: Settings):
        self.settings = settings
        settings.data_dir.mkdir(parents=True, exist_ok=True)
        self.engine = create_engine(URL.create("sqlite+pysqlite", database=str(settings.db_path)))

        @event.listens_for(self.engine, "connect")
        def set_pragmas(connection, _):
            cursor = connection.cursor()
            try:
                cursor.execute("PRAGMA busy_timeout=5000")
                cursor.execute("PRAGMA foreign_keys=ON")
                cursor.execute("PRAGMA journal_mode=WAL")
                cursor.execute("PRAGMA synchronous=NORMAL")
            finally:
                cursor.close()

        self.session = sessionmaker(
            self.engine, expire_on_commit=False, info={"audio_root": settings.data_dir / "audio"}
        )

    def initialize(self):
        config = Config(Path(__file__).resolve().parents[1] / "alembic.ini")
        with self.engine.begin() as connection:
            config.attributes["connection"] = connection
            command.upgrade(config, "head")
        with self.session.begin() as session:
            if session.get(UserPreferences, PROFILE) is None:
                session.add(
                    UserPreferences(
                        profile_id=PROFILE, audio_cache_limit_mb=self.settings.audio_cache_mb
                    )
                )
