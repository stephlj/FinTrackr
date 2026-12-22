"""
Plot various data like account balance over time

Copyright (c) 2026 Stephanie Johnson
"""

import logging
import yaml
import sys
import mplcursors
import matplotlib.pyplot as plt

from typing import List
from datetime import date
from decimal import Decimal
from datetime import datetime

from fintrackr.fin_db import FinDB
from fintrackr.fin_dataclasses import Transaction, Balance
from fintrackr.utils import DEFAULT_LOGGING_FORMAT, CONFIG_PATH, date_format

logger = logging.getLogger(__name__)


def relative_bal_by_date(references: List[Balance], transactions: List[Transaction]) -> List[Transaction]:
    """
    Return a list of Transactions calculated relative to the amount on date in reference balance.
    If references is a List of len>1, uses the chronologically *most recent* account balance.
    If references is empty, the end-of-day balance on the *earliest* date in transactions will be zero.

    Design decisions: 
    - Balances represent account balance at end of day. 
    - Transactions are a delta. Include an "initial balance" to make the deltas more obvious. Also include
    the reference balance - so the length of the return will be 2 longer than the `transactions` input arg.

    Parameters
    ----------
    references : List[Balance]
        Calculate all balances relative to the amount for the most recent date
    transactions : List[Transactions]
        Calculate account balance as a result of each transaction in this list
    
    Return
    ------
    List[Transaction]
        Account balances as a result of the list of dated transactions.
        If there are multiple transactions per day, there will be multiple balances - 
        not aggregated per day.
        Returning a list of Transactions, rather than Balances, so that I can include the description associated 
        with each transaction (e.g. for plotting later).
    """

    if len(transactions) == 0:
        return []
    
    # Set a single absolute account balance on a date, which all subsequent balances will be relative to
    if len(references) >= 1:
        ref = sorted(references, key=lambda r: r.balance_date)[-1] # [date, amount] of chronologically most recent account balance
    else:
        ref = Balance(balance_date=sorted(transactions, key=lambda t: t.posted_date)[0].posted_date, amount = Decimal('0.00')) # Set balance for first transaction date to zero

    # balances have to be cumulative relative to ref, by date
    transactions.sort(key=lambda a: a.posted_date)

    # First: Calculate the earliest balance. Earliest balance = reference - (sum of transactions up to that date)
    trans_before_ref = [t for t in transactions if t.posted_date<=ref.balance_date] # Balances are for end of day, hence <= not <
    earliest_bal = ref.amount - sum([t.amount for t in trans_before_ref])
    
    # All relative transactions are then additions on this earliest balance. Include the reference, and then sort by date
    rel_trans = [Transaction(posted_date=transactions[0].posted_date,amount=earliest_bal,description="Initial balance")]
    running_bal = Decimal('0.00')
    for t in transactions:
        running_bal+=t.amount
        rel_trans.append(Transaction(posted_date=t.posted_date, amount=earliest_bal+running_bal, description=t.description))
    rel_trans.append(Transaction(posted_date=ref.balance_date, amount=ref.amount, description="Reference"))
    return sorted(rel_trans, key=lambda d: d.posted_date)

def plot_balances(all_balances: List[Balance], calculated_balances: List[Transaction], block_bool:bool = True) -> None:
    """
    Plot calculated account balances (from transactions) as well as any stored balances in 
    the same range of dates. Dates are on x, balances are on y
    
    Parameters
    ----------
    all_balances : List[Balance]
        Any balances stored in the db. Plotted as red o's for comparison to calculated values.
        Hopefully they match, but there's no guarantee they will (e.g. if some transactions
        are missing from the db)
    calculated_balances : List[Transaction]
        Account balances calcualted from list of transactions. Plotted as blue .'s   

    Returns
    -------
    None, but a plot is displayed

    """
    
    # Rearrange inputs into tuple of lists
    calc_date, calc_amt, descriptions = zip(*calculated_balances)
    calculated = (list(calc_date), list(calc_amt))

    if len(all_balances)>0:
        input_date, input_amt = zip(*all_balances)
        inputted = (list(input_date), list(input_amt))
    else:
        inputted = []

    # Keep a handle to the plotted line
    calc_line, = plt.plot(calculated[0], calculated[1], ".b")
    if len(inputted)>0:
        plt.plot(inputted[0], inputted[1], "or", markerfacecolor='none')
        plt.legend(["Balances calculated from transactions","Balances in db"])
    else:
        plt.legend(["Balances calculated from transactions"])

    # hover=True shows the label on mouseover instead of on click.
    # Passing calc_line means only the blue points respond, not the red db-balance circles.
    cursor = mplcursors.cursor(calc_line, hover=True)
    # this relies on the ".b" format, which draws markers with no connecting line. 
    # Hover then snaps to actual points and sel.index is a whole number. 
    # If I later add a line (e.g. ".-b"), hovering between points gives a fractional index, 
    # and I'll need: descriptions[round(sel.index)]
    # Show just description:
    # cursor.connect("add", lambda sel: sel.annotation.set_text(descriptions[sel.index]))
    # Show date and amount too:
    cursor.connect("add", lambda sel: sel.annotation.set_text(f"{descriptions[sel.index]}\n{calc_date[sel.index]}: ${calc_amt[sel.index]}"))

    plt.xlabel("Date")
    plt.ylabel("Amount ($)")

    plt.show(block=block_bool) # Block=false makes CI not block

def plot_accnt_balances(accnt_name: str, date_range: List[date], username: str, pw: str | None=None, db_config: str = '', host: str = "localhost", block_bool: bool=True) -> None:
    """
    Plot specified account data within date range.
    If no point-in-time account balance is saved in the db, 
    balances will be relative to the first date in the date range.
    If there are multiple balances in date range, balances will be
    relative to the most recent; and the rest will be plotted for references.

    Uses the db name in config.yml.

    Parameters
    ----------
    accnt_name : str:
        Account for which to plot balances
        TODO set a default primary account in config?
    date_range : List[datetime.date]:
        Date range to plot
    username : str
        username to use to connect to db
    pw : str, optional
        pw to use to connect to db. If not given, asked for in the terminal
    db_config : str, optional
        path to config file for db.
        Will use default in utils if not specified.
    host : str, optional
        machine the db is on; "localhost" (the default) for this machine

    Returns
    -------
    None, but a plot is displayed
    """

    if db_config=='':
        db_config = CONFIG_PATH

    with open(db_config, "r") as config_file:
        config = yaml.safe_load(config_file)
        db_name = config["db"]["db_name"]

    with FinDB(user=username, pw=pw, db_name=db_name, host=host) as db_conn:
        balances = db_conn.get_balances_in_date_range(accnt_name=accnt_name, date_range=date_range)  
        transactions = db_conn.get_transactions_in_date_range(accnt_name=accnt_name, date_range=date_range)

    abs_trans = relative_bal_by_date(references = balances, transactions = transactions)

    plot_balances(all_balances=balances, calculated_balances=abs_trans, block_bool=block_bool)

if __name__ == "__main__":
    logging.basicConfig(level="INFO", format=DEFAULT_LOGGING_FORMAT)

    if len(sys.argv) not in (5,6):
        raise TypeError("plot_accnt_balances.py takes 4 or 5 input args: (1) account name to plot balances of; (2) earliest date; (3) latest date; (4) db username; (5) optionally: address of the machine the db is on (default: this machine)")

    host = sys.argv[5] if len(sys.argv) == 6 else "localhost"
    plot_accnt_balances(accnt_name = sys.argv[1], 
                        date_range = [datetime.strptime(sys.argv[2], date_format).date(), 
                                      datetime.strptime(sys.argv[3], date_format).date()], 
                        username = sys.argv[4], 
                        host=host)
