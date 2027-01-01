"""
Class that connects to the database and manages interactions with it.

This is the database access layer; business logic should be elsewhere.

Copyright (c) 2025, 2026 Stephanie Johnson
"""

import psycopg
import logging

from typing import List
from datetime import date

from dbcommons.db_conn import DBConn

from fintrackr.fin_dataclasses import Transaction, Balance, BAL_COL_NAMES, TRANS_COL_NAMES

logger = logging.getLogger(__name__)

class FinDB(DBConn):
    def __init__(self, user: str, db_name: str, pw: str | None = None, host: str="localhost"):
        # Use super() because I've now override base class init
        super().__init__(user=user, db_name=db_name, pw=pw, host=host)
        self.user = user
        self._logger = logging.getLogger(__name__)
    
    def get_all_data_sources(self) -> List[str]:
        # Returns a list of data_sources names
        names_list = self.execute_query("SELECT account_name FROM data_sources;")
        # unpack the list of dicts into a list
        return [n['account_name'] for n in names_list]
    
    def get_data_source_id(self, source_name: str) -> int | None:
        return self.execute_scalar("SELECT id FROM data_sources WHERE LOWER(account_name)=LOWER(%s);", (source_name,))
    
    def add_data_source(self, source_name: str) -> int:
        # Returns id after insertion
        source_id_list = self.execute_query("INSERT INTO data_sources (account_name) VALUES (%s) RETURNING id;", (source_name,))

        if len(source_id_list)>0:
            self._logger.info(f"Added {source_name} as a data source (ie transaction or balance account) in the db")
        
        return source_id_list[0]["id"]

    def get_categorization_id(self, scheme_name: str) -> int | None:
        # Only return the id for this user
        return self.execute_scalar("SELECT id FROM categorizations WHERE LOWER(categorization_name)=LOWER(%s) AND username=%s;", (scheme_name,self.user))
    
    def add_categorization_scheme(self, scheme_name: str) -> int:
        # Returns id after insertion.
        # Categorization scheme is associated in the db with the user executing the action
        return self.execute_scalar(
                    "INSERT INTO categorizations (username, categorization_name) VALUES (%s,%s) RETURNING id;",
                    (self.user, scheme_name)
                )
    
    def list_recurrances(self)->List[str]:
        # TODO fix this return from postgres it's janky
        recurrances_list = self.execute_query(query="SELECT enum_range(NULL::recurrance);")
        recurrances_str = recurrances_list[0]["enum_range"][1:-1]
        return recurrances_str.split(',')
    
    def list_all_categories(self, categorization: str) -> List[str]:
        # Returns a list of all categories that tranasactions can be assigned to, for a particular categorization scheme
        cat_id = self.get_categorization_id(scheme_name=categorization)
        cats_list = self.execute_query("SELECT label FROM categories WHERE categorization_id=%s;", (cat_id,))
        # unpack the list of dicts into a list
        return [n['label'] for n in cats_list]

    def get_category_props(self, label: str, categorization: str) -> List[dict[str,str]]:
        # Returns a dict of (frequency; other [if not null]) for a category with name label
        cat_id = self.get_categorization_id(scheme_name=categorization)
        return self.execute_query("SELECT frequency, other FROM categories WHERE label=%s AND categorization_id=%s;", (label,cat_id))
    
    def add_balances_from_staging(self, accnt_name: str) -> int:
        # Insert balances that are in a staging table into the balances table of the db, under accnt_name.
        # Return number of inserted rows.
        # Will return an empty list if (date, amount) already exists (violation of that unique constraint)
        # and a NotNullViolation exception if accnt_name isn't already in data_sources
        
        balances_query = "INSERT INTO balances (balance_date, amount, accnt_id) " \
            "SELECT s.balance_date, s.amount, (select id from data_sources where LOWER(account_name) = LOWER(%s)) " \
            "FROM staging AS s " \
            "RETURNING *;"
        
        rows_added = self.execute_query(balances_query, (accnt_name,))

        return len(rows_added)
    
    def add_transactions_from_staging(self, path_to_source_file: str, source_info: str, source_hash: str) -> int:
        # Insert transactions that are in a staging table into the transactions table of the db.
        # Return number of inserted rows. Returns zero if all transactions in staging are already in db for this account.
        # No data_load_metadata row is added if nothing is inserted from this file.

        # Log that these transactions were added today in the metadata table
        today_date = date.today()

        source_id= self.get_data_source_id(source_info)
        if source_id is None:
            raise psycopg.errors.NotNullViolation(f"Account {source_info} does not exist; cannot add transactions for that account")
        
        # Only insert as many copies from staging that exceed copies already in db, of (posted_date, amount, description)
        # WITH numbered AS: numbers each copy in staging
        # ALREADY: how many copies already in db for this account
        # Insertion into metadata table happens ONLY if there are new rows
        transactions_query = """
            WITH numbered AS (
                SELECT s.*, ROW_NUMBER() OVER (PARTITION BY posted_date, amount, description) AS copy_num
                FROM staging s
            ),
            already AS (
                SELECT t.posted_date, t.amount, t.description, COUNT(*) AS n
                FROM transactions t 
                JOIN data_load_metadata m 
                    ON m.id = t.metadatum_id
                WHERE m.data_source_id = %(accnt_id)s
                GROUP BY t.posted_date, t.amount, t.description
            ),
            new_rows AS (
                SELECT n.posted_date, n.amount, n.description
                FROM numbered AS n 
                LEFT JOIN already AS a 
                    USING (posted_date, amount, description)
                WHERE n.copy_num > COALESCE(a.n, 0)
            ),
            meta AS (
                INSERT INTO data_load_metadata (date_added, username, source, source_hash, data_source_id)
                SELECT %(today)s, %(user)s, %(source)s, %(sha)s, %(accnt_id)s
                WHERE EXISTS (SELECT 1 FROM new_rows)
                RETURNING id
            )
            INSERT INTO transactions (posted_date, amount, description, metadatum_id)
            SELECT r.posted_date, r.amount, r.description, meta.id
            FROM new_rows AS r 
            CROSS JOIN meta
            RETURNING *;
            """
        rows_added = self.execute_query(transactions_query, 
                                        {"accnt_id":source_id, 
                                         "today": today_date, 
                                         "user": self.user, 
                                         "source": path_to_source_file, 
                                         "sha": source_hash}
                                        )
    
        
        return len(rows_added)      
    
    def get_balances_in_date_range(self, accnt_name: str, date_range: List[date]) -> List[Balance]:
        """
        Return balances in a date range for an account.
        
        Parameters
        ----------
        accnt_name : str
            Must exist in data_sources table as a name.
        date_range : List[date]
            List of length 2: beginning and end dates to return date for.
            Dates in datetime.date format

        Return
        ------
        List[Balance]
            List of balance dataclasses for all balances within date range
        """

        if len(date_range) != 2:
            log_msg = f"Date range must be list of length 2; got instead {date_range}"
            self._logger.error(log_msg)
            raise ValueError(log_msg)
        
        if (type(date_range[0]) != date) or (type(date_range[1]) != date):
            # date_range.sort() will do the wrong thing if this isn't date format
            log_msg = f"Date range must be in datetime.date format; got instead {date_range}"
            self._logger.error(log_msg)
            raise TypeError(log_msg)
        
        date_range.sort()

        col_names_str = ", ".join(BAL_COL_NAMES)

        bal_query = f"""
            SELECT {col_names_str}
            FROM balances
            WHERE balance_date BETWEEN %s AND %s
            AND accnt_id = (
                SELECT id
                FROM data_sources
                WHERE LOWER(account_name)=LOWER(%s)
                )
            ;
        """

        return self.execute_query_w_class(query=bal_query, return_class=Balance, vals=(date_range[0],date_range[1],accnt_name))
    
    def get_transactions_in_date_range(self, accnt_name: str, date_range: List[date]) -> List[Transaction]:
        """
        Return transactions in a date range for an account.
        
        Parameters
        ----------
        accnt_name : str
            Must exist in data_sources table as a name.
        date_range : List[date]
            List of length 2: beginning and end dates to return date for.
            Dates in datetime.date format

        Return
        ------
        List[Transaction]
            One Transaction for every entry in the specified range of dates
        """

        if len(date_range) != 2:
            log_msg = f"Date range must be list of length 2; got instead {date_range}"
            self._logger.error(log_msg)
            raise ValueError(log_msg)
        
        if (type(date_range[0]) != date) or (type(date_range[1]) != date):
            # date_range.sort() will do the wrong thing if this isn't date format
            log_msg = f"Date range must be in datetime.date format; got instead {date_range}"
            self._logger.error(log_msg)
            raise TypeError(log_msg)
        
        date_range.sort()

        col_names_str = ", ".join(f"t.{n}" for n in TRANS_COL_NAMES)

        trans_query = f"""
            SELECT {col_names_str}
            FROM transactions AS t
            JOIN data_load_metadata AS m ON m.id = t.metadatum_id
            JOIN data_sources AS s ON s.id = m.data_source_id
            WHERE t.posted_date BETWEEN %s AND %s
            AND s.account_name=%s;
        """

        return self.execute_query_w_class(query=trans_query, return_class=Transaction, vals=(date_range[0],date_range[1],accnt_name))
    
    def add_category(self, categorization_scheme: str, label: str, frequency: str | None=None, other: str | None=None) -> int:
        """
        Add a category like "groceries" or "house upkeep" that can be associated with transactions in the db.

        Parameters
        ----------
        categorization_scheme :  str
            All categories are associated with a categorization_scheme; add_categories will error out if the scheme isn't in the db already.
            (It won't automatically add it.)
        frequency : str 
            Must be one of: 'irregular', 'monthly', 'annual'; default ('irregular') will be used if None is passed for frequency.
        other : str 
            Any extra label to be associated with this category, like "discretionary" if you want to later group expenses
            by whether they're part of an essential vs discretionary spending category.

        Returns
        -------
        int, id of the category

        """
        categorization_scheme_id= self.get_categorization_id(categorization_scheme)
        if categorization_scheme_id is None:
            msg = f"Categorization scheme {categorization_scheme} does not exist; cannot add categories"
            self._logger.error(msg)
            raise ValueError(msg)

        recurrances = self.list_recurrances()
        if frequency is not None and frequency not in recurrances:
            msg = f"{frequency} not an allowed value (accepted values are: {recurrances})"
            self._logger.error(msg)
            raise ValueError(msg)

        # TODO is there a better way than all these if clauses - yes see Claude review
        if frequency is None:
            return self.execute_scalar(
                        "INSERT INTO categories (label, categorization_id, other) VALUES (%s,%s,%s) RETURNING id;",
                        (label,categorization_scheme_id, other)
                    )
        else:
            return self.execute_scalar(
                    "INSERT INTO categories (label, frequency, categorization_id, other) VALUES (%s,%s,%s,%s) RETURNING id;",
                    (label,frequency,categorization_scheme_id,other)
                )
                
    
    def get_uncategorized(self, categorization: str) -> List[dict]:
        """
        Return a list of transactions for all accounts with no categories under the scheme named `categorization`.
        Note that we do NOT return Transactions data classes, because we want to keep the associated id from the db.
        We also return the account name the transaction is associated with, for more info for determining the correct category.
        """

        cat_id = self.get_categorization_id(categorization)
        if cat_id is None:
            msg = f"Categorization named {categorization} does not exist; cannot return uncategorized transactions for that scheme"
            self._logger.error(msg)
            raise ValueError(msg)
        
        col_names_str = ", ".join(f"t.{n}" for n in TRANS_COL_NAMES)
        
        query = f"""
                WITH xc AS (
                    SELECT x.id, x.transaction_id FROM transactions_categories_xref AS x
                    JOIN categories AS c ON c.id = x.category_id
                    WHERE c.categorization_id=%s
                )
                SELECT t.id, s.account_name, {col_names_str}
                FROM transactions AS t
                JOIN data_load_metadata AS m ON m.id = t.metadatum_id
                JOIN data_sources AS s ON s.id = m.data_source_id
                LEFT JOIN xc ON xc.transaction_id = t.id
                WHERE xc.id IS NULL
                ORDER BY t.posted_date;
            """

        return self.execute_query(query=query, vals=(cat_id,))
    
    # def get_training_data(self, categorization: str, date_range: List[date]) -> dict[str, List[Transaction]]:
    #     """
    #     Return a dict of {category_label: List[Transactions] with that label} for the categorization scheme with name categorization.
    #     TODO to use this for training data, is the account name for each transaction helpful too?
    #     """
    #     pass

    def get_monthly_avgs(self, categorization: str, date_range: List[date]) -> dict[List[dict]]:
        """
        Returns, based on transactions from all accounts categorized by scheme 'categorization' and between dates in date rnage,
        a dict of lists of dicts. The outer dicts have keys corresponding to the recurrances defined in the db schema;
        the inner dict keys are: category_label,category_other,month,avg
        So avgs['irregular'] might look like:
            ['label':'groceries',other:'essential',month:2026-01,'avg':-201.23],
            ['label':'groceries',other:'essential',month:2026-02,'avg':-211.13],
            ['label':'salary',other:None,month:2026-01,'avg':5000.00]
        All amounts are avg per month (so for 'annual' this is a one-transaction-per-year amount divided by 12.)
        """
        cat_scheme_id = self.get_categorization_id(scheme_name=categorization)
        if cat_scheme_id is None:
            msg = f"Categorization named {categorization} does not exist; cannot return uncategorized transactions for that scheme"
            self._logger.error(msg)
            raise ValueError(msg)

        if len(date_range) != 2:
            log_msg = f"Date range must be list of length 2; got instead {date_range}"
            self._logger.error(log_msg)
            raise ValueError(log_msg)
        
        if (type(date_range[0]) != date) or (type(date_range[1]) != date):
            # date_range.sort() will do the wrong thing if this isn't date format
            log_msg = f"Date range must be in datetime.date format; got instead {date_range}"
            self._logger.error(log_msg)
            raise TypeError(log_msg)
        
        date_range.sort()
    
        # TODO remove the special casing and code duplication here
        annual_avgs_q = """
            SELECT 
                c.label,
                c.other,
                DATE_TRUNC('year', t.posted_date)::date AS year,
                t.amount / 12 AS avg
            FROM transactions AS t
            JOIN transactions_categories_xref AS x ON x.transaction_id = t.id
            JOIN categorizations AS s ON s.id = x.categorization_id
            JOIN categories AS c ON c.id = x.category_id
            WHERE t.posted_date BETWEEN %s AND %s
            AND s.categorization_name=%s
            AND c.frequency='annual'
            GROUP BY 
                c.label, 
                DATE_TRUNC('year', t.posted_date)
            ORDER BY 
                c.label, 
                year;
        """
        annual_avgs = self.execute_query(query=annual_avgs_q, vals=(date_range[0],date_range[1],categorization))
        
        # TODO these should all be the same per month - check and warn if not?
        # Here we avg anyway just in case some were mis-labeled
        monthly_avgs_q = """
            SELECT 
                c.label,
                c.other,
                DATE_TRUNC('month', t.posted_date)::date AS month,
                ROUND(AVG(t.amount), 2) AS avg
            FROM transactions AS t
            JOIN transactions_categories_xref AS x ON x.transaction_id = t.id
            JOIN categorizations AS s ON s.id = x.categorization_id
            JOIN categories AS c ON c.id = x.category_id
            WHERE t.posted_date BETWEEN %s AND %s
            AND s.categorization_name=%s
            AND c.frequency='monthly'
            GROUP BY 
                c.label, 
                DATE_TRUNC('month', t.posted_date)
            ORDER BY 
                c.label, 
                month;
        """
        monthly_avgs = self.execute_query(query=monthly_avgs_q, vals=(date_range[0],date_range[1],categorization))
        
        irregular_avgs_q = """
            SELECT 
                c.label,
                c.other,
                DATE_TRUNC('month', t.posted_date)::date AS month,
                ROUND(AVG(t.amount), 2) AS avg
            FROM transactions AS t
            JOIN transactions_categories_xref AS x ON x.transaction_id = t.id
            JOIN categorizations AS s ON s.id = x.categorization_id
            JOIN categories AS c ON c.id = x.category_id
            WHERE t.posted_date BETWEEN %s AND %s
            AND s.categorization_name=%s
            AND c.frequency='irregular'
            GROUP BY 
                c.label, 
                DATE_TRUNC('month', t.posted_date)
            ORDER BY 
                c.label, 
                month;
        """
        irregular_avgs = self.execute_query(query=irregular_avgs_q, vals=(date_range[0],date_range[1],categorization))
        
        return {'annual':annual_avgs, 'montly':monthly_avgs,'irregular':irregular_avgs}
    
    def categorize_transactions(self, categorized_trans: dict[int, str], categorization: str)-> int:
        """
        Given a dict of {transaction_id: category_label}, associate each transacstion id with its category.
        Categories must already exist in the db (transactions too, but it's assumed this is run after get_uncategorized).

        Note that the categorization that these catagory labels go with must also be passed - 
        we can't infer that from the labels alone.

        Returns the number of rows added to the transactions_categories_xref table.
        """

        cat_scheme_id = self.get_categorization_id(scheme_name=categorization)
        if cat_scheme_id is None:
            msg = f"Categorization named {categorization} does not exist; cannot return uncategorized transactions for that scheme"
            self._logger.error(msg)
            raise ValueError(msg)

        # check that all labels to be inserted exist already
        all_labels = self.list_all_categories(categorization=categorization)
        missing_labels = []
        for c in categorized_trans.values():
            if c not in all_labels:
                missing_labels.append(c)
        if len(missing_labels)>0:
            msg = f"Category(/ies) {missing_labels} not in the db; add first. Nothing will be added to db at this time"
            self._logger.error(msg)
            raise ValueError(msg)

        q = """
            INSERT INTO transactions_categories_xref (transaction_id, category_id, categorization_id)
            SELECT v.trans_id, c.id, c.categorization_id
            FROM UNNEST(%s::int[], %s::text[]) AS v(trans_id, label)
            JOIN categories AS c ON LOWER(c.label) = LOWER(v.label)
                WHERE c.categorization_id = %s
            RETURNING id;
            """

        # keys() and values() of the same dict always come back in matching order
        rows_added_ids = self.execute_query(q, (list(categorized_trans.keys()), list(categorized_trans.values()), cat_scheme_id))

        return len(rows_added_ids)


