# Output a summary of expenses in a time period
#
# Copyright (c) 2026 Stephanie Johnson

import argparse
import datetime
import yaml
import logging
import pandas as pd

from fintrackr.fin_db import FinDB
from fintrackr.utils import CONFIG_PATH, date_format, DEFAULT_LOGGING_FORMAT

logger = logging.getLogger(__name__)

def get_categorized_trans(cat_name: str, 
                             date_range: list[datetime.date], 
                             username: str, 
                             pw: str | None=None, 
                             db_config: str = '', 
                             host: str = "localhost") -> pd.DataFrame| None:
    """
    Get categorized transactions within a date range and reformat for downtream use.

    Parameters
    ----------
    cat_name : str
        categorization scheme name
    date_range : list[datetime.date]
        [start_date, end_date] to pull transactions between
    username : str
        For connecting to db
    pw : str
        For testing - otherwise user will be prompted to enter in the terminal
    db_config : str
        Tests pass a testing config, prod looks up the prod config
    host : str
        Machine to connect to for the db (defaults to this machine)

    Return
    ------
    pd.DataFrame | None
        One row per transaction. Columns are day, month, year of transaction (one column each),
        transaction amount, category label, category frequncy, category 'other' value.
        Note 'other' can have null values; nothing else should.
        Returns None if there are no categorized transactions in this date range.
    """
    
    
    if db_config=='':
        db_config = CONFIG_PATH
    
    with open(db_config, "r") as config_file:
        config = yaml.safe_load(config_file)
        db_name = config["db"]["db_name"]

    with FinDB(user=username, pw=pw, db_name=db_name, host=host) as dbconn:
        all_accnts = dbconn.get_all_data_sources()
        total_trans = 0
        for a in all_accnts:
            total_trans += len(dbconn.get_transactions_in_date_range(accnt_name=a, date_range=date_range))
        if total_trans>0:
            expenses = dbconn.get_categorized(categorization=cat_name, date_range = date_range)
    if total_trans==0:
        logger.info(f"No transactions logged in date range {date_range[0]} to {date_range[1]}")
        return None
    elif len(expenses)==0:
        logger.info(f"No transactions are categorized in date range {date_range[0]} to {date_range[1]}")
        return None
    else:
        logger.info(f"Calculating montly budget based on {len(expenses)} transactions that are categorized, out of {total_trans} in this date range")
        vals = {keys: [d[keys] for d in expenses] for keys in expenses[0]}
        expenses_df = pd.DataFrame(vals)
        # Expand the posted_date column into year, month, day columns
        expenses_df['posted_date'] = pd.to_datetime(expenses_df['posted_date'])
        expenses_df['year'] = expenses_df['posted_date'].dt.year
        expenses_df['month'] = expenses_df['posted_date'].dt.month
        expenses_df['day'] = expenses_df['posted_date'].dt.day

        # TODO do I need to convert null 'others' to something more amenable?
        # In the df it comes out as None
        
        return expenses_df

def calc_monthly_avgs(cat_trans: pd.DataFrame)->dict:
    pass

def display_report(avgs: dict)->None:
    # TODO I decided to implemenet this with a lot of hard-coding for exactly what I want.
    # Should this be generalizable in some way?
    pass

if __name__ == "__main__":
    logging.basicConfig(level="INFO", format=DEFAULT_LOGGING_FORMAT)

    parser=argparse.ArgumentParser()
    parser.add_argument("--user",required=True, help="username")
    parser.add_argument("--categorization",required=True, help="name of the categorization scheme to use")
    parser.add_argument("--start-date",required=True, help="how far back to calculate monthly averages from")
    parser.add_argument("--end-date", default=datetime.date.today(), help="optional, if not provided monthly averages will be calculated up to today")
    parser.add_argument("--host", default="localhost", help="optional, machine IP running the db (default: this machine)")

    args=parser.parse_args()

    cat_trans = get_categorized_trans(cat_name=args.categorization, 
                                        date_range=[datetime.datetime.strptime(args.start_date, date_format).date(), 
                                                                datetime.datetime.strptime(args.end_date, date_format).date()],
                                        username=args.user,
                                        pw=args.pw,
                                        host=args.host)
    
    if cat_trans is not None:
        avgs = calc_monthly_avgs(cat_trans = cat_trans)
        
        display_report(avgs=avgs)