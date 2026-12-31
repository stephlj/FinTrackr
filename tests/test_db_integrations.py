# test_db_integrations.py
#
# Integration tests for functions in load_data.py and plot_accnt_balances.py 
# that need a db to test against.
#
# Copyright (c) 2025, 2026 Stephanie Johnson

import unittest
import os
import psycopg
import csv
import pandas as pd

from datetime import date
from decimal import Decimal
from psycopg import errors as psql_errors

import dbcommons.testing_utils as utils

from fintrackr.init_db import fin_init
from fintrackr.add_user import add_fin_user
from fintrackr.fin_dataclasses import Balance, Transaction
from fintrackr.fin_db import FinDB
from fintrackr.load_data import DataLoader
from fintrackr.plot_accnt_balances import plot_accnt_balances
from fintrackr.categorize_data import Categorizer
from fintrackr.display_budget import get_categorized_trans

from utils_for_tests import TEST_CONFIG_PATH, TEST_DATA_PATH, config_params_for_tests

def read_csv_rows(path: str)->list[list[str]]:
    with open(path, newline='') as f:
        return list(csv.reader(f))

class TestDBIntegrations(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Make a test db; note that these DO test fin_init and add_fin_user.
        cls.params = config_params_for_tests(test_config_path=TEST_CONFIG_PATH)

        fin_init(admin_pw=cls.params["owner_pw"], path_to_config=cls.params["config_path"])
        add_fin_user(name=cls.params["user"], pw=cls.params["user_pw"], admin_pw=cls.params["owner_pw"], path_to_config=cls.params["config_path"])

        # Set this here since multiple tests use it
        cls.dl = DataLoader(user=cls.params["user"], pw=cls.params["user_pw"], db_config=TEST_CONFIG_PATH)

        # Add some transactions for the tests that don't load data but rather act on existing data
        cls.accnt = "plot_and_cat"
        cls.accnt2 = 'test_cat'
        
        with FinDB(user=cls.params["user"], pw=cls.params["user_pw"], db_name=cls.params["test_db_name"]) as db_conn:
            accnt_id = db_conn.add_data_source(source_name=cls.accnt)
            accnt_id2 = db_conn.add_data_source(source_name=cls.accnt2)
            # add a balance as a reference point
            db_conn.execute_action(
                "INSERT INTO balances (accnt_id, balance_date, amount) VALUES (%s,%s,%s);", 
                (accnt_id, date(year=2008, month=8, day=8), Decimal('8888.88'))
            ) 
            # add a couple transactions
            metadatum_id = db_conn.execute_scalar(
                "INSERT INTO data_load_metadata (date_added, username, source, source_hash, data_source_id) VALUES (%s,%s,%s,%s,%s) RETURNING id;",
                (
                    date(year=2008, month=11, day=1),
                    cls.params["user"],
                    "transactions_file.csv",
                    "zb7816bf8f01cfea414140de5dae2224b00361a396179a9cb410ff61f20015bz",
                    accnt_id
                )
            )
            db_conn.execute_action(
                "INSERT INTO transactions (posted_date, amount, description, metadatum_id) VALUES (%s,%s,%s,%s);", 
                (date(year=2008, month=8, day=8), Decimal('-50.00'), 'Safeway', metadatum_id))
            db_conn.execute_action(
                "INSERT INTO transactions (posted_date, amount, description, metadatum_id) VALUES (%s,%s,%s,%s);", 
                (date(year=2008, month=8, day=9), Decimal('-400.00'), 'Rent', metadatum_id))
            db_conn.execute_action(
                "INSERT INTO transactions (posted_date, amount, description, metadatum_id) VALUES (%s,%s,%s,%s);", 
                (date(year=2008, month=9, day=9), Decimal('-55.00'), 'Safeway', metadatum_id))
            metadatum_id2 = db_conn.execute_scalar(
                "INSERT INTO data_load_metadata (date_added, username, source, source_hash, data_source_id) VALUES (%s,%s,%s,%s,%s) RETURNING id;",
                (
                    date(year=2020, month=1, day=1),
                    cls.params["user"],
                    "trans_file2.csv",
                    "zf7816bf8f01cfae414140de5dae2224b00361a396179a9cb410ff61f20015fz",
                    accnt_id2
                )
            )
            db_conn.execute_action(
                "INSERT INTO transactions (posted_date, amount, description, metadatum_id) VALUES (%s,%s,%s,%s);", 
                (date(year=2019, month=12, day=4), Decimal('2400.24'), 'salary', metadatum_id2))
            db_conn.execute_action(
                "INSERT INTO transactions (posted_date, amount, description, metadatum_id) VALUES (%s,%s,%s,%s);", 
                (date(year=2019, month=12, day=19), Decimal('-150.00'), 'WheelWorks', metadatum_id2))

    @classmethod
    def tearDownClass(cls):
        # Close the connection, then delete the testing db and users
        utils.tear_down_test_DB(db_conn=cls.dl, params=cls.params)
        
    # We put these pw tests here instead of in test_fin_db since we go through the actual db init path here
    def test_wrong_pw_rejected(self):
        with self.assertRaises(psycopg.OperationalError):
            FinDB(user=self.params["user"], pw="wrong", db_name=self.params["test_db_name"])

    def test_no_pw_raises(self):
        # No pw passed and no terminal to prompt in: should fail, not hang waiting for input
        # TODO when pytest is run in verbose mode, it asks in the terminal for a password and pauses
        # execution till something is entered (anything entered continues execution). Not ideal.
        with self.assertRaises(psycopg.OperationalError):
            FinDB(user=self.params["user"], db_name=self.params["test_db_name"])
    
    def test_load_data_add_balances(self):
        bals = [Balance(balance_date=date(year=2026,month=6,day=5), amount=Decimal('2001.20')), 
                Balance(balance_date=date(year=2025,month=10,day=10), amount=Decimal('4500.04'))]
        accnt_name="test_add_bals_from_cls"

        with self.assertRaises(psql_errors.NotNullViolation):
            _ = self.dl.add_balances(accnt=accnt_name,bals_list=bals)

        # Now add the account
        with FinDB(user=self.params["user"],pw=self.params["user_pw"],db_name=self.params["test_db_name"]) as dbconn:
            dbconn.add_data_source(source_name=accnt_name)
        
        self.assertEqual(len(bals), self.dl.add_balances(accnt="test_add_bals_from_cls",bals_list=bals))
        with FinDB(user=self.params["user"],pw=self.params["user_pw"],db_name=self.params["test_db_name"]) as dbconn:
            self.assertEqual(date(year=2026,month=6,day=5), 
                            dbconn.execute_scalar("SELECT balance_date FROM balances WHERE amount=%s;",(Decimal('2001.20'),)))
            accnt_id = dbconn.get_data_source_id(source_name=accnt_name)
            self.assertEqual(accnt_id,
                dbconn.execute_scalar("SELECT accnt_id FROM balances WHERE amount=%s AND balance_date=%s;",(Decimal('2001.20'),date(year=2026,month=6,day=5))))

        # Make sure we can't add the same balances again:
        with self.assertRaises(psql_errors.UniqueViolation):
            _ = self.dl.add_balances(accnt=accnt_name,bals_list=bals)

        # Check that we can add under a different account name
        new_accnt_name = "test_add_bals_from_cls_2"
        with FinDB(user=self.params["user"],pw=self.params["user_pw"],db_name=self.params["test_db_name"]) as dbconn:
            dbconn.add_data_source(source_name=new_accnt_name)
        self.assertEqual(len(bals), self.dl.add_balances(accnt=new_accnt_name, bals_list=bals))

        # Check that we can add under a different account name - but not if the only difference is case
        # (this is an integration test)
        new_accnt_name_upper = "Test_add_bals_from_cls_2"
        with FinDB(user=self.params["user"],pw=self.params["user_pw"],db_name=self.params["test_db_name"]) as dbconn:
            with self.assertRaises(psql_errors.UniqueViolation):
                dbconn.add_data_source(source_name=new_accnt_name_upper)
        
    def test_load_data_add_balances_from_csv(self):        
        path_to_csv = os.path.join(TEST_DATA_PATH,"test_balances.csv")
        accnt_name = "test_add_bals_from_csv"

        with FinDB(user=self.params["user"], pw=self.params["user_pw"], db_name=self.params["test_db_name"]) as db_conn:
            _ = db_conn.add_data_source(source_name = accnt_name)
        self.assertEqual(3, self.dl.add_balances_from_csv(path_to_csv=path_to_csv, account_name=accnt_name))

        # Check that we reject malformed input
        bad_accnt_name = "test_add_bals_from_bad_csv"
        with FinDB(user=self.params["user"], pw=self.params["user_pw"], db_name=self.params["test_db_name"]) as db_conn:
            _ = db_conn.add_data_source(source_name = bad_accnt_name)
        path_to_bad_csv = os.path.join(TEST_DATA_PATH, "test_balances_noheader.csv")
        with self.assertRaises(ValueError):
            _ = self.dl.add_balances_from_csv(path_to_csv=path_to_bad_csv, account_name=bad_accnt_name)

        # Check that we reject csvs with duplicate lines
        dups_accnt_name = "test_add_bals_dups"
        with FinDB(user=self.params["user"], pw=self.params["user_pw"], db_name=self.params["test_db_name"]) as db_conn:
            _ = db_conn.add_data_source(source_name = dups_accnt_name)
        path_to_dups_csv = os.path.join(TEST_DATA_PATH, "test_balances_dups.csv")
        with self.assertRaises(psql_errors.UniqueViolation):
            _ = self.dl.add_balances_from_csv(path_to_csv=path_to_dups_csv, account_name=dups_accnt_name)
        # make sure nothing got loaded
        with FinDB(user=self.params["user"], pw=self.params["user_pw"], db_name=self.params["test_db_name"]) as db_conn:
            dups_id = db_conn.get_data_source_id(source_name=dups_accnt_name)
            self.assertEqual(0,len(db_conn.execute_query("SELECT balance_date FROM balances WHERE accnt_id=%s;",(dups_id,))))

        # Check that we enforce one balance per day (end of day)
        dups2_accnt = "test_add_bals_dups2"
        with FinDB(user=self.params["user"], pw=self.params["user_pw"], db_name=self.params["test_db_name"]) as db_conn:
            _ = db_conn.add_data_source(source_name = dups2_accnt)
        path_to_dups_csv = os.path.join(TEST_DATA_PATH, "test_balances_samedaydups.csv")
        with self.assertRaises(psql_errors.UniqueViolation):
            _ = self.dl.add_balances_from_csv(path_to_csv=path_to_dups_csv, account_name=dups2_accnt)

                             
    def test_load_data_add_transactions(self):
        # add_transactions takes the path to the source csv for record-keeping, but here we'll load
        # a list of transactions directly
        trans = [Transaction(posted_date=date(year=2022,month=2,day=2), amount=Decimal('222.20'), description="trans0"), 
                        Transaction(posted_date=date(year=2022,month=11,day=11), amount=Decimal('1111.22'), description="trans1")]
        accnt_name="test_add_trans_from_cls"
        path_to_fake_csv = "fake_csv_path"
        filehash = "df7816bf8f01cfea414140de5dae2224b11361a396177a9cb410ff61f20015fd" # totally fake

        with self.assertRaises(psql_errors.NotNullViolation):
            _ = self.dl.add_transactions(source_info=accnt_name, trans_list=trans, path_to_source_file=path_to_fake_csv, filehash=filehash)

        # Now add the account
        with FinDB(user=self.params["user"],pw=self.params["user_pw"],db_name=self.params["test_db_name"]) as dbconn:
            dbconn.add_data_source(source_name=accnt_name)

        self.assertEqual(len(trans), self.dl.add_transactions(source_info=accnt_name, trans_list=trans, path_to_source_file=path_to_fake_csv, filehash=filehash))
        with FinDB(user=self.params["user"],pw=self.params["user_pw"],db_name=self.params["test_db_name"]) as dbconn:
            self.assertEqual(date(year=2022,month=11,day=11), 
                            dbconn.execute_scalar("SELECT posted_date FROM transactions WHERE amount=%s;",(Decimal('1111.22'),)))
            q="""
                SELECT d.account_name 
                FROM data_sources AS d 
                INNER JOIN data_load_metadata AS m ON 
                    m.data_source_id=d.id 
                INNER JOIN transactions AS t ON 
                    t.metadatum_id=m.id 
                WHERE t.posted_date=%s;
            """
            self.assertEqual(accnt_name,
                dbconn.execute_scalar(q,(date(year=2022,month=2,day=2),)))

        # Duplicates are allowed up to the number in the input, for a particular account
        trans = [Transaction(posted_date=date(year=2024,month=4,day=4), amount=Decimal('40.40'), description="Bus"), 
                    Transaction(posted_date=date(year=2024,month=4,day=4), amount=Decimal('40.40'), description="Bus")]
        path_to_fake_csv = "fake_csv_path2"
        filehash = "tr7816bf8f01cfea414140de4dae2224b11361a396177a9cb410ff61f20015rt"
        self.assertEqual(len(trans),self.dl.add_transactions(source_info=accnt_name, trans_list=trans, path_to_source_file=path_to_fake_csv, filehash=filehash))

        # Allow partial overlap with already loaded transactions
        trans = [Transaction(posted_date=date(year=2024,month=4,day=4), amount=Decimal('40.40'), description="Bus"), 
                    Transaction(posted_date=date(year=2024,month=4,day=4), amount=Decimal('40.40'), description="Bus"),
                    Transaction(posted_date=date(year=2024,month=4,day=5), amount=Decimal('40.40'), description="Bus"),
                    Transaction(posted_date=date(year=2024,month=4,day=5), amount=Decimal('4.50'), description="NotBus")]
        path_to_fake_csv = "fake_csv_path3"
        filehash = "sr7816bf8f01cfea415140de5dae2224b11361a396177a9cb410ff61f20015rs"
        self.assertEqual(2,self.dl.add_transactions(source_info=accnt_name, trans_list=trans, path_to_source_file=path_to_fake_csv, filehash=filehash))
        with FinDB(user=self.params["user"],pw=self.params["user_pw"],db_name=self.params["test_db_name"]) as dbconn:
            self.assertEqual(2, 
                dbconn.execute_scalar("SELECT COUNT(*) FROM transactions WHERE posted_date=%s AND amount=%s AND description=%s;",
                                      (date(year=2024,month=4,day=4), Decimal('40.40'), 'Bus')))
        
        # Allow duplicates with a different sign on amount (e.g. a return)
        trans = [Transaction(posted_date=date(year=2022,month=2,day=2), amount=Decimal('-222.20'), description="trans0"), 
                    Transaction(posted_date=date(year=2022,month=11,day=11), amount=Decimal('-1111.22'), description="trans1")]
        path_to_fake_csv = "fake_csv_path4"
        filehash = "sj7816bf8f01cfea414140de5dae2234b11361a396177a9cb410ff61f20015kj"
        self.assertEqual(2, self.dl.add_transactions(source_info=accnt_name, trans_list=trans, path_to_source_file=path_to_fake_csv, filehash=filehash))
        with FinDB(user=self.params["user"],pw=self.params["user_pw"],db_name=self.params["test_db_name"]) as dbconn:
            self.assertEqual(date(year=2022,month=11,day=11), 
                dbconn.execute_scalar("SELECT posted_date FROM transactions WHERE amount=%s;",(Decimal('-1111.22'),)))
            q="""
                SELECT d.account_name 
                FROM data_sources AS d 
                INNER JOIN data_load_metadata AS m ON 
                    m.data_source_id=d.id 
                INNER JOIN transactions AS t ON 
                    t.metadatum_id=m.id 
                WHERE t.amount=%s;
            """
            self.assertEqual(accnt_name,
                dbconn.execute_scalar(q,((Decimal('-1111.22'),))))

        # Allow duplicates under a different account
        path_to_fake_csv = "fake_csv_path5"
        filehash = "km7816bf8f01cfea414140de7dae2224b11361a396177a9cb410ff61f20015mg"
        accnt_name="test_add_trans_from_cls2"
        with FinDB(user=self.params["user"],pw=self.params["user_pw"],db_name=self.params["test_db_name"]) as dbconn:
            dbconn.add_data_source(source_name=accnt_name)
        self.assertEqual(2, self.dl.add_transactions(source_info=accnt_name, trans_list=trans, path_to_source_file=path_to_fake_csv, filehash=filehash))

    
    def test_load_data_add_transactions_from_csv(self):
        # Start with a simple case
        # Note we DON'T use the "_fixed.csv" versions because that's the output of reformat_csv - 
        # but not an acceptable input (won't match config!)
        path_to_csv = os.path.join(TEST_DATA_PATH,"test_csv_simple_header.csv")
        csv_out = os.path.join(TEST_DATA_PATH,"test_csv_simple_header_REFORMAT.csv")
        self.addCleanup(os.remove, csv_out)
        accnt_name = "test_add_trans_from_csv"

        with FinDB(user=self.params["user"], pw=self.params["user_pw"], db_name=self.params["test_db_name"]) as db_conn:
            _ = db_conn.add_data_source(source_name = accnt_name)
        self.assertEqual(10, self.dl.add_transactions_from_csv(path_to_csv=path_to_csv, account_name=accnt_name, config_path=TEST_CONFIG_PATH))

        # Check that we don't reject a file with duplicates, and only load new transactions
        path_to_csv = os.path.join(TEST_DATA_PATH, "test_csv_dups.csv")
        csv_out = os.path.join(TEST_DATA_PATH,"test_csv_dups_REFORMAT.csv")
        self.addCleanup(os.remove, csv_out)
        self.assertEqual(2, self.dl.add_transactions_from_csv(path_to_csv=path_to_csv, account_name=accnt_name, config_path=TEST_CONFIG_PATH))

        # Check that we only load any new duplicate transactions that exceed the number already in the db
        path_to_csv = os.path.join(TEST_DATA_PATH, "test_csv_dups2.csv")
        csv_out = os.path.join(TEST_DATA_PATH,"test_csv_dups2_REFORMAT.csv")
        self.addCleanup(os.remove, csv_out)
        self.assertEqual(1, self.dl.add_transactions_from_csv(path_to_csv=path_to_csv, account_name=accnt_name, config_path=TEST_CONFIG_PATH))
        
        # Check we can't add the same file contents under a different filename into a different account (hash check)
        path_to_csv = os.path.join(TEST_DATA_PATH, "test_csv_dups_copy.csv")
        csv_out = os.path.join(TEST_DATA_PATH,"test_csv_dups_copy_REFORMAT.csv")
        self.addCleanup(os.remove, csv_out)
        accnt_name = "test_add_trans_from_csv_hash_check"
        with FinDB(user=self.params["user"], pw=self.params["user_pw"], db_name=self.params["test_db_name"]) as db_conn:
            _ = db_conn.add_data_source(source_name = accnt_name)
        with self.assertRaises(psql_errors.UniqueViolation):
            _ = self.dl.add_transactions_from_csv(path_to_csv=path_to_csv, account_name=accnt_name, config_path=TEST_CONFIG_PATH)
        # Check that we didn't add anything to the transactions table, with the metadata table fail
        # (Future proofing - this can't happen today because both insertions happen in one query, which roll back
        # entirely if anything fails.)
        with FinDB(user=self.params["user"], pw=self.params["user_pw"], db_name=self.params["test_db_name"]) as db_conn:
            self.assertEqual(0, db_conn.execute_scalar(
                "SELECT COUNT(*) FROM transactions AS t JOIN data_load_metadata m ON m.id = t.metadatum_id "
                "JOIN data_sources d ON d.id = m.data_source_id WHERE d.account_name = %s;",
                (accnt_name,)))
        
        # Check that various acceptable formats work. This is the primary integration test with reformat_csv
        # Extra columns and also weird characters in description:
        path_to_csv = os.path.join(TEST_DATA_PATH,"test_csv_header_extracols.csv")
        csv_out = os.path.join(TEST_DATA_PATH,"test_csv_header_extracols_REFORMAT.csv")
        self.addCleanup(os.remove, csv_out)
        accnt_name = "test_add_trans_from_csv2"
        with FinDB(user=self.params["user"], pw=self.params["user_pw"], db_name=self.params["test_db_name"]) as db_conn:
            _ = db_conn.add_data_source(source_name = accnt_name)
        self.assertEqual(10, self.dl.add_transactions_from_csv(path_to_csv=path_to_csv, account_name=accnt_name, config_path=TEST_CONFIG_PATH))
        with FinDB(user=self.params["user"],pw=self.params["user_pw"],db_name=self.params["test_db_name"]) as dbconn:
            self.assertEqual("Alaska airlines REF # 123-456", 
                dbconn.execute_scalar("SELECT description FROM transactions WHERE amount=%s;",(Decimal('-536.59'),)))
            self.assertEqual(date(year=2024,month=9,day=9), 
                dbconn.execute_scalar("SELECT posted_date FROM transactions WHERE description=%s;",('Concert* tickets',)))

        # No header, match on column type
        path_to_csv = os.path.join(TEST_DATA_PATH,"test_csv_noheader2.csv")
        csv_out = os.path.join(TEST_DATA_PATH,"test_csv_noheader2_REFORMAT.csv")
        self.addCleanup(os.remove, csv_out)
        accnt_name = "test_add_trans_from_csv3"
        with FinDB(user=self.params["user"], pw=self.params["user_pw"], db_name=self.params["test_db_name"]) as db_conn:
            _ = db_conn.add_data_source(source_name = accnt_name)
        self.assertEqual(10, self.dl.add_transactions_from_csv(path_to_csv=path_to_csv, account_name=accnt_name, config_path=TEST_CONFIG_PATH))
        with FinDB(user=self.params["user"],pw=self.params["user_pw"],db_name=self.params["test_db_name"]) as dbconn:
            self.assertEqual(date(year=2025,month=8,day=29), 
                dbconn.execute_scalar("SELECT posted_date FROM transactions WHERE description=%s;",('WaterCo*',)))

        # No header, match on column type, start with two check rows
        path_to_csv = os.path.join(TEST_DATA_PATH,"test_csv_noheader3.csv")
        csv_out = os.path.join(TEST_DATA_PATH,"test_csv_noheader3_REFORMAT.csv")
        self.addCleanup(os.remove, csv_out)
        accnt_name = "test_add_trans_from_csv4"
        with FinDB(user=self.params["user"], pw=self.params["user_pw"], db_name=self.params["test_db_name"]) as db_conn:
            _ = db_conn.add_data_source(source_name = accnt_name)
        self.assertEqual(10, self.dl.add_transactions_from_csv(path_to_csv=path_to_csv, account_name=accnt_name, config_path=TEST_CONFIG_PATH))
        with FinDB(user=self.params["user"],pw=self.params["user_pw"],db_name=self.params["test_db_name"]) as dbconn:
            self.assertEqual(Decimal('-43.82'), # not the check number
                dbconn.execute_scalar("SELECT amount FROM transactions WHERE posted_date=%s;",(date(year=1991,month=1,day=1),)))
        
        # Check that we reject malformed input 
        bad_accnt_name = "test_add_trans_from_bad_csv"
        with FinDB(user=self.params["user"], pw=self.params["user_pw"], db_name=self.params["test_db_name"]) as db_conn:
            _ = db_conn.add_data_source(source_name = bad_accnt_name)
        path_to_bad_csv = os.path.join(TEST_DATA_PATH, "test_csv_wrongheader.csv")
        with self.assertRaises(ValueError):
            _ = self.dl.add_transactions_from_csv(path_to_csv=path_to_bad_csv, account_name=bad_accnt_name, config_path=TEST_CONFIG_PATH)

    def test_plot_accnt_balances(self):
        # A does-it-run against a real (testing) db test:
        plot_accnt_balances(
            accnt_name = self.accnt, 
            date_range = [date(year=2008, month=7, day=1), date(year=2008, month=11, day=1)], 
            username = self.params["user"], 
            pw = self.params["user_pw"],
            db_config = TEST_CONFIG_PATH,
            block_bool=False)

    def test_categorize(self):
        # Implicit tests of categorize.add_categorization, categorize.add_category for setup
        # This is the only test that uses Categorizer so we open a new connection each time
        # (unlike DataLoader)

        # Test we get a saved csv for manual categorization
        cat_scheme_name = "categorize_me"
        with Categorizer(user=self.params["user"], pw=self.params["user_pw"], db_config=TEST_CONFIG_PATH) as Cat:
            Cat.add_categorization(categorization_name=cat_scheme_name)
        
        csv_out = os.path.join(TEST_DATA_PATH, 'test_manual_categorization_out.csv')
        self.addCleanup(os.remove, csv_out)

        with Categorizer(user=self.params["user"], pw=self.params["user_pw"], db_config=TEST_CONFIG_PATH) as Cat:
            Cat.categorize(categorization_scheme=cat_scheme_name, model='manual', out_path=csv_out)
        self.assertTrue(os.path.isfile(csv_out))
        rows = read_csv_rows(path=csv_out)
        # This may include any additional rows from other tests, so just check the ones we entered in this test
        self.assertTrue(len(rows[0])==6, "Categorizer did not save a csv with the correct number of columns")
        self.assertEqual(rows[0][-1],'category_label', "Categorizer should have added a column for user to add category")
        self.assertEqual(rows[1][-1],'', "Categorizer should have added a blank column at the end of every row")
        r_to_test = None
        for r in rows:
            if r[4]=='salary':
                r_to_test = r
        self.assertIsNotNone(r_to_test)
        self.assertEqual(r_to_test[3],'2400.24')
        self.assertEqual(r_to_test[1],self.accnt2)

        # Test we can upload manually categorized transactions
        # First add categories:
        cat_labels = ['food','house upkeep','gas','car upkeep']
        with Categorizer(user=self.params["user"], pw=self.params["user_pw"], db_config=TEST_CONFIG_PATH) as Cat:
            for c in cat_labels:
                Cat.add_category(categorization_name=cat_scheme_name, label=c)

        # Note that we have to create this file each time, because it depends on the transaction id we obtain from the db
        out_path2 = os.path.join(TEST_DATA_PATH, 'test_manual_categorization_in.csv')
        self.addCleanup(os.remove, out_path2)
        rows_out = []
        cols = ['id','posted_date','amount','description']
        col_str = ", ".join(cols)
        with FinDB(user=self.params["user"], pw=self.params["user_pw"], db_name=self.params["test_db_name"]) as db_conn:
            rows_out.append(db_conn.execute_query(f"SELECT {col_str} FROM transactions WHERE description=%s AND amount=%s;", ('Safeway',Decimal('-55.00'))))
            rows_out.append(db_conn.execute_query(f"SELECT {col_str} FROM transactions WHERE description=%s;", ('Rent',)))
            rows_out.append(db_conn.execute_query(f"SELECT {col_str} FROM transactions WHERE description=%s;", ('salary',)))
            rows_out.append(db_conn.execute_query(f"SELECT {col_str} FROM transactions WHERE description=%s;", ('WheelWorks',)))
        cols.append('category_label')
        cat_labels[3]='' # Make it so user didn't label one transaction
        write_rows = []
        for r in range(0,len(rows_out)):
            new_row = rows_out[r][0]
            new_row[cols[-1]]=cat_labels[r]
            write_rows.append(new_row)
        with open(out_path2, 'w', newline='') as newf:
            writer=csv.DictWriter(newf, fieldnames=cols)
            writer.writeheader()
            for r in write_rows:
                writer.writerow(r)
        
        with Categorizer(user=self.params["user"], pw=self.params["user_pw"], db_config=TEST_CONFIG_PATH) as Cat:
            Cat.categorize(categorization_scheme=cat_scheme_name, manual_results=out_path2)
        with FinDB(user=self.params["user"], pw=self.params["user_pw"], db_name=self.params["test_db_name"]) as db_conn:
            q = """
                SELECT c.label FROM transactions AS t 
                JOIN transactions_categories_xref AS xr
                    ON xr.transaction_id = t.id
                JOIN categories AS c
                    ON c.id = xr.category_id
                WHERE t.description=%s;
                """
            new_category = db_conn.execute_scalar(q, ('salary',))
        self.assertEqual(new_category, 'gas')

        # Now add any missing categorizations and then check we don't do anything if asked to categorize uncategorized transactions
        with FinDB(user=self.params["user"], pw=self.params["user_pw"], db_name=self.params["test_db_name"]) as db_conn:
            uncategorized = db_conn.get_uncategorized(categorization=cat_scheme_name)
            # doesn't matter what they get categorized as
            if len(uncategorized)>0:
                for u in uncategorized:
                    db_conn.categorize_transactions(categorized_trans={u['id']:cat_labels[0]}, categorization=cat_scheme_name)
            
        csv_out = os.path.join(TEST_DATA_PATH, 'test_manual_categorization_no_out.csv')

        with Categorizer(user=self.params["user"], pw=self.params["user_pw"], db_config=TEST_CONFIG_PATH) as Cat:
            Cat.categorize(categorization_scheme=cat_scheme_name, model='manual', out_path=csv_out)
        self.assertFalse(os.path.isfile(csv_out))

        # TODO add testing coverage for malformed input file (see Claude's review)

    def test_get_categorized_trans(self):
        # Categorize some but not all of the transactions this class sets up, under a new scheme
        cat_scheme = "scheme_get_uncat"
        with Categorizer(user=self.params["user"], pw=self.params["user_pw"], db_config=TEST_CONFIG_PATH) as Cat:
            Cat.add_categorization(categorization_name=cat_scheme)

        cat_labels = ['food','rent','income','car upkeep']
        with Categorizer(user=self.params["user"], pw=self.params["user_pw"], db_config=TEST_CONFIG_PATH) as Cat:
            for c in cat_labels:
                Cat.add_category(categorization_name=cat_scheme, label=c)

        with FinDB(user=self.params["user"], pw=self.params["user_pw"], db_name=self.params["test_db_name"]) as db_conn:
            uncategorized = db_conn.get_uncategorized(categorization=cat_scheme)
            for x in range(0,4):
                db_conn.categorize_transactions(categorized_trans={uncategorized[x]['id']:cat_labels[x]}, categorization=cat_scheme)

        expenses = get_categorized_trans(
            cat_name=cat_scheme, 
            date_range = [date(year=2008, month=1, day=1), date(year=2020, month=1, day=1)], 
            username = self.params["user"], 
            pw = self.params["user_pw"],
            db_config = TEST_CONFIG_PATH)
        self.assertEqual(expenses.shape[0],4)
        self.assertEqual(expenses.shape[1],8)
        # We categorized somewhat randomly, look up a particular pairing to check
        with FinDB(user=self.params["user"], pw=self.params["user_pw"], db_name=self.params["test_db_name"]) as db_conn:
            q = """
                SELECT t.amount FROM transactions AS t
                JOIN transactions_categories_xref AS x
                    ON x.transaction_id = t.id
                JOIN categories AS c
                    ON c.id = x.category_id
                JOIN categorizations AS z
                    ON z.id = x.categorization_id
                WHERE z.categorization_name = %s
                AND c.label = %s;
                """
            d = db_conn.execute_scalar(q,(cat_scheme, 'food'))
        self.assertEqual(expenses.loc[expenses['amount']==d,'label'].item(),'food')

        self.assertIsNone(get_categorized_trans(cat_name=cat_scheme, 
                                                    date_range = [date(year=1910, month=1, day=1), date(year=1920, month=1, day=1)], 
                                                    username = self.params["user"], 
                                                    pw = self.params["user_pw"],
                                                    db_config = TEST_CONFIG_PATH)
                                                    )
    