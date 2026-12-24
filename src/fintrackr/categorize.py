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

        self.user=user

        self.conn = FinDB(user=self.user, pw=pw, db_name=self.db_name, host=host)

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
        # Check if this scheme already exists
        cat_id= self.conn.get_categorization_id(categorization_name)
        if cat_id is not None:
            msg = f"Categorization named {categorization_name} already exists; adding nothing to the db"
            self._logger.warning(msg)
 
        else:
            cat_id_list = self.conn.add_categorization_scheme(scheme_name=categorization_name)
            if len(cat_id_list)>0:
                self._logger.info(f"Added {categorization_name} as a categorization scheme for user {self.user}")

    def add_category(self, categorization_name: str, label: str, frequency: str | None=None, other: str | None=None) -> None:
        # TODO should I move the input handling out of fin_db.add_category here?
        success = self.conn.add_category(categorization_scheme=categorization_name,label=label,frequency=frequency,other=other)
        if success is not None:
            self._logger.info(f"Added category {label} to categorization scheme {categorization_name}")
        else:
            # Warn, since I'm not sure what case this would occur under that doesn't raise an error in add_category
            self._logger.warning(f"Unsuccessful in adding category {label} to categorization scheme {categorization_name}")

            
                    