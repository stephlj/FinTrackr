"""
Opens a connection to the db and adds categories for transactions.

Copyright (c) 2026 Stephanie Johnson
"""

import yaml
import logging
import os

from dbcommons.utils import check_csv_path
from fintrackr.fin_db import FinDB
from fintrackr.utils import CONFIG_PATH, read_rows, write_header_csv

CATEGORY_COLUMN = 'category_label'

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
            if cat_id_list is not None:
                self._logger.info(f"Added {categorization_name} as a categorization scheme for user {self.user}")

    def add_category(self, categorization_name: str, label: str, frequency: str | None=None, other: str | None=None) -> None:
        # TODO should I move the input handling out of fin_db.add_category here?
        success = self.conn.add_category(categorization_scheme=categorization_name,label=label,frequency=frequency,other=other)
        if success is not None:
            self._logger.info(f"Added category {label} to categorization scheme {categorization_name}")
        else:
            # Warn, since I'm not sure what case this would occur under that doesn't raise an error in add_category
            self._logger.warning(f"Unsuccessful in adding category {label} to categorization scheme {categorization_name}")

    def categorize(self, categorization_scheme: str, model: str | None=None, out_path: str | None=None, manual_results: str | None=None) -> None:
        """
        Categorize transactions with no assigned categories in categorization_scheme.

        Parameters
        ----------
        categorization_scheme : str
            Name of categorization to categorize transactions under
        model : str
            'manual', 'ML', 'LLM'
            How to categorize: if 'manual', a csv with uncategorized transactions under categorization_scheme
            is saved. It should be re-uploaded under manual_results after manual categorization.
            ML or LLM: classical ML or LLM inference will be used for categorization.
            If manual_results is also passed, it is ignored.
        out_path : str
            If model = manual: where to save a csv of uncategorized transactions, for user to categorize.
        manual_results : str
            Path to a csv containing at least columns 'id' and 'category_label', where
            'id' is the id of the transaction row in the db, and 'category_label' is the name
            of the category.
            If passed, the model parameter is ignored and the categories in this csv
            are logged in the db.

        Return
        ------
        None
        """

        if manual_results is not None:
            # Basic input checking
            check_csv_path(path_to_file=manual_results)

            rows = read_rows(path=manual_results)
            if len(rows)==0:
                msg = f"No rows read from {manual_results}"
                self._logger.error(msg)
                raise ValueError(msg)

            # Rows is a List[List[str]]. We need a dict of {id:category_label}. We assume
            # the csv has the expected header which contains both id and category_label.
            # TODO some error handling here. Also there has got to be a better way!
            id_idx = [h for h in range(0,len(rows[0])) if rows[0][h]=='id'][0]
            cat_idx = [h for h in range(0,len(rows[0])) if rows[0][h]==CATEGORY_COLUMN][0]
            labels_dict = {}
            for r in rows[1:]:
                # skip rows that user didn't categorize (ie category_label is empty str)
                if len(r[cat_idx]) > 0:
                    # TODO some testing/handling around this cast to int
                    labels_dict[int(r[id_idx])] = r[cat_idx]
            num_categorized = self.conn.categorize_transactions(categorized_trans=labels_dict, categorization=categorization_scheme)
            self._logger.info(f"Added categories for {num_categorized} transactions in the db, out of {len(rows)-1} passed in file {manual_results}")
            
        else:
            # First get any uncategorized transactions
            uncategorized = self.conn.get_uncategorized(categorization=categorization_scheme)
            if len(uncategorized)==0:
                self._logger.info("All transactions are categorized already")
                return

            if model=='manual':
                if os.path.isfile(out_path):
                    msg = f"{out_path} already exists! Aborting"
                    self._logger.error(msg)
                    raise ValueError(msg)
                if not os.path.splitext(out_path)[1] == ".csv":
                    self._logger.warning(f"Saving to {out_path}, with csv extension, rather than provided extension of {os.path.splitext(out_path)[1]}")
                    out_path = os.path.splitext(out_path)[0] + ".csv"
                # Create a list of dicts to write: Add column category_label for user to fill
                for r in uncategorized:
                    r[CATEGORY_COLUMN]=''
                write_header_csv(path=out_path, header=uncategorized[0].keys(), rows=uncategorized)
                existing_categories = self.conn.list_all_categories(categorization=categorization_scheme)
                self._logger.info(f"Saved uncategorized transactions to {out_path}; awaiting user's manual edits and re-upload")
                self._logger.info(f"Note: existing categories that can be used as labels: {existing_categories}")
            
            elif model=='ML':
                self._logger.warning('ML model categorization not implemented yet')
            elif model=='LLM':
                self._logger.warning('LLM categorization not implemented yet')

            
                    