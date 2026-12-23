"""
Opens a connection to the db and adds categories for transactions.

Copyright (c) 2026 Stephanie Johnson
"""

import yaml
import logging

from fintrackr.fin_db import FinDB
from fintrackr.utils import CONFIG_PATH

class Categorizer:
    def __init__(self, user: str, pw: str | None=None, db_config: str="", host: str="localhost"):
        if db_config=='':
            self.db_config = CONFIG_PATH
        else:
            self.db_config=db_config

        with open(self.db_config, "r") as config_file:
            config = yaml.safe_load(config_file)
            self.db_name = config["db"]["db_name"]

        self.conn = FinDB(user=user, pw=pw, db_name=self.db_name, host=host)

        self._logger = logging.getLogger(__name__)

    def close(self):
        if getattr(self, "conn", None) is None:
            return
        try:
            self.conn.close()
        except Exception:
            self._logger.exception("Categorizer failed to close db connection cleanly")
        finally:
            self.conn = None

    def __del__(self):
        # Fall back safety net to make sure connection is closed when garbage collected
        self.close()

    def __enter__(self):
        # Use Categorizer within a "with" clause
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()

    def add_categorization(self, categorization_name: str)->None:
        # Check if already exists
        # log success
        pass