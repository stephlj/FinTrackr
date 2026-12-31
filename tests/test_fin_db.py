# Tests fin_db.py (the DAL)
#
# The DAL is simple enough that most of these tests are probably unnecessary.
# but they're helpful as I'm still learning!
#
# Copyright (c) 2025, 2026 Stephanie Johnson

import unittest

from datetime import date
from psycopg import errors as psql_errors
from decimal import Decimal

import dbcommons.testing_utils as utils
from fintrackr.utils import SCHEMA_PATH # We test against the real schema (but a fresh db)
from fintrackr.fin_db import FinDB

from utils_for_tests import TEST_CONFIG_PATH

class TestFinDB(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Make a test db; note that these DO NOT test fin_init and add_fin_user.
        cls.params = utils.config_params(config_path=TEST_CONFIG_PATH)
        utils.set_up_test_DB(params=cls.params, path_to_schema=SCHEMA_PATH)

        cls.FinDB = FinDB(user=cls.params["user"], pw=cls.params["user_pw"], db_name=cls.params["test_db_name"])
        
    @classmethod
    def tearDownClass(cls):
        utils.tear_down_test_DB(db_conn=cls.FinDB, params=cls.params)

    def test_add_balances_from_staging(self):
        self.addCleanup(self.FinDB.execute_action, "DROP TABLE staging;")

        # Not sure I need this test, but it confirms expected behavior for learning purposes
        
        # Create a staging table
        # Note this test will BREAK if I change the balances table schema;
        # I could load the relevant columns and types from a dataclass.
        # For test simplicity and readability, keeping as is:
        self.FinDB.execute_action("CREATE TABLE staging (balance_date date, amount numeric(12,2));")
        # Newbie note! Because I don't have a RETURNING clause, use execute_action not execute_query
        self.FinDB.execute_action("INSERT INTO staging (balance_date, amount) VALUES (%s,%s);", (date(year=2025, month=9, day=9), Decimal('5000.00')))
        accnt = "primary_checking"
        with self.assertRaises(psql_errors.NotNullViolation):
            self.FinDB.add_balances_from_staging(accnt_name=accnt)
        
        _ = self.FinDB.add_data_source(source_name = accnt)
        num_new_bals = self.FinDB.add_balances_from_staging(accnt_name=accnt)
        self.assertEqual(num_new_bals, 1)

        # Make sure I can't add duplicates
        with self.assertRaises(psql_errors.UniqueViolation):
            self.FinDB.add_balances_from_staging(accnt_name=accnt)

    def test_add_transactions_from_staging(self):
        self.addCleanup(self.FinDB.execute_action, "DROP TABLE staging;")
        
        # Create a staging table
        # Note this test will BREAK if I change the balances table schema
        self.FinDB.execute_action("CREATE TABLE staging (posted_date date, amount numeric(12,2), description text);")
        self.FinDB.execute_action("INSERT INTO staging (posted_date, amount, description) VALUES (%s,%s,%s);", (date(year=2025, month=9, day=9), Decimal('55.00'), 'Pet insurance'))
        accnt = "primary_cc"
        filepath = "trans_from_staging_test.csv"
        filehash = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad" # totally made up

        # Account must already exist in db
        with self.assertRaises(psql_errors.NotNullViolation):
            self.FinDB.add_transactions_from_staging(path_to_source_file = filepath, source_info=accnt, source_hash=filehash)
        
        _ = self.FinDB.add_data_source(source_name = accnt)
        num_new_trans = self.FinDB.add_transactions_from_staging(path_to_source_file = filepath, source_info=accnt, source_hash=filehash)
        self.assertEqual(num_new_trans, 1)

        # Test duplicate addition from staging: note add_transactions_from_staging does not clean up staging, so one row is still there
        self.FinDB.execute_action("INSERT INTO staging (posted_date, amount, description) VALUES (%s,%s,%s);", (date(year=2025, month=9, day=9), Decimal('55.00'), 'Pet insurance'))
        filepath = "trans_from_staging_test2.csv"
        filehash = "dc7816bf8f01cfea414140de5dae2224b00361a396177a9cb410ff61f20015cd"
        num_dup_trans = self.FinDB.add_transactions_from_staging(path_to_source_file = filepath, source_info=accnt, source_hash=filehash)
        self.assertEqual(num_dup_trans, 1, "Only one additional row should have been added to transactions table")
        
        # Make sure I can't load this same filename again - 
        # first add new staging elements so load isn't skipped entirely from all transactions already in db
        # and make this a new hash
        filehash = "zt7816bf8f01cfea414180de5dae2224b00361a396177a9cb410ff61f20015zt"
        self.FinDB.execute_action("INSERT INTO staging (posted_date, amount, description) VALUES (%s,%s,%s);", (date(year=2025, month=9, day=1), Decimal('550.00'), 'Car insurance'))
        with self.assertRaises(psql_errors.UniqueViolation):
            self.FinDB.add_transactions_from_staging(path_to_source_file = filepath, source_info=accnt, source_hash=filehash)
        
        # Make sure I can't load same transactions under a different filename
        filepath = "new_trans.csv"
        filehash = "fe7816bf8f01cfea414140de5dae2225b00361a396177a9cb410ff61f20015ef"
        # there are three transactions in staging right now; two have been added, one hasn't. Load that one first:
        _ = self.FinDB.add_transactions_from_staging(path_to_source_file = filepath, source_info=accnt, source_hash=filehash)
        # Then show we can't load again under a new filename (but same file hash)
        filepath = "new_trans2.csv"
        num_dup_trans = self.FinDB.add_transactions_from_staging(path_to_source_file = filepath, source_info=accnt, source_hash=filehash)
        self.assertEqual(num_dup_trans, 0, "Duplicates should not have been added to transactions table")
        self.assertIsNone(self.FinDB.execute_scalar("SELECT id FROM data_load_metadata WHERE source=%s;",(filepath,)))

    def test_get_balances_in_date_range(self):
        # Add some data to test against (specific to this test)
        accnt_name = "test_accnt"
        accnt_id = self.FinDB.add_data_source(source_name=accnt_name)
        self.FinDB.execute_action(
            "INSERT INTO balances (accnt_id, balance_date, amount) VALUES (%s,%s,%s);", 
            (accnt_id, date(year=1988, month=8, day=8), Decimal('8888.88'))
        )
        self.FinDB.execute_action(
            "INSERT INTO balances (accnt_id, balance_date, amount) VALUES (%s,%s,%s);", 
            (accnt_id, date(year=1990, month=9, day=9), Decimal('9999.99'))
        )
        self.FinDB.execute_action(
            "INSERT INTO balances (accnt_id, balance_date, amount) VALUES (%s,%s,%s);", 
            (accnt_id, date(year=1991, month=1, day=1), Decimal('11111.11'))
        )
        
        # Try all 3 entries,  inclusive
        balances = self.FinDB.get_balances_in_date_range(
            accnt_name = accnt_name, 
            date_range = [date(year=1988,month=7,day=1),date(year=1992,month=1,day=1)]
        )
        self.assertEqual(len(balances), 3)
        # So far they've returned in chronological order but in case that's not the case:
        balances.sort(key=lambda b: b.balance_date)
        self.assertEqual(balances[0].amount, Decimal('8888.88'), "get_balances_in_date_range did not return correct balance amount")
        
        # Test for inclusivity on one end
        balances2 = self.FinDB.get_balances_in_date_range(
            accnt_name = accnt_name, 
            date_range = [date(year=1990,month=9,day=9),date(year=1992,month=1,day=1)]
        )
        balances2.sort(key=lambda b: b.balance_date)
        self.assertEqual(len(balances2), 2)
        self.assertEqual(balances2[0].amount, Decimal('9999.99'), "get_balances_in_date_range did not return correct balance amount for inclusive bounds")

        # Try a range that gets none
        balances3 = self.FinDB.get_balances_in_date_range(
            accnt_name = accnt_name, 
            date_range = [date(year=2025,month=9,day=9),date(year=2026,month=1,day=1)]
        )
        self.assertEqual(len(balances3), 0)
        
        # Test dates get properly sorted
        balances4 = self.FinDB.get_balances_in_date_range(
            accnt_name = accnt_name, 
            date_range = [date(year=1990,month=10,day=1),date(year=1988,month=1,day=1)]
        )
        balances4.sort(key=lambda b: b.balance_date)
        self.assertEqual(len(balances4), 2)
        self.assertEqual(balances4[0].amount, Decimal('8888.88'), "get_balances_in_date_range did not return correct balance amount for unsorted date range")

        # Test non-date type fails
        with self.assertRaises(TypeError):
            _ = self.FinDB.get_balances_in_date_range(
                accnt_name = accnt_name,
                date_range = ["9/9/1997", "1/1/1993"]
            )

    def test_get_transactions_in_date_range(self):
        # Add some data to test against (specific to this test)
        # Transactions are a little more complicated than balances
        accnt_name = "test_accnt2"
        accnt_id = self.FinDB.add_data_source(source_name=accnt_name)

        metadatum_id = self.FinDB.execute_scalar(
            "INSERT INTO data_load_metadata (date_added, username, source, source_hash, data_source_id) VALUES (%s,%s,%s,%s,%s) RETURNING id;",
            (
                date(year=2026, month=1, day=1),
                self.params["user"],
                "transactions_file.csv",
                "ac7816bf7f01cfea414140de5dae2225b00361a396178a9cb410ff61f20015ca",
                accnt_id
             )
        )

        self.FinDB.execute_action(
            "INSERT INTO transactions (posted_date, amount, description, metadatum_id) VALUES (%s,%s,%s,%s);", 
            (date(year=1978, month=8, day=8), Decimal('-50.00'), 'Safeway', metadatum_id))
        self.FinDB.execute_action(
            "INSERT INTO transactions (posted_date, amount, description, metadatum_id) VALUES (%s,%s,%s,%s);", 
            (date(year=1979, month=9, day=9), Decimal('-55.00'), 'Safeway', metadatum_id))
        self.FinDB.execute_action(
            "INSERT INTO transactions (posted_date, amount, description, metadatum_id) VALUES (%s,%s,%s,%s);", 
            (date(year=1978, month=8, day=8), Decimal('-400.00'), 'Rent', metadatum_id))
        
        # Try all 3 entries,  inclusive
        trans = self.FinDB.get_transactions_in_date_range(
            accnt_name = accnt_name, 
            date_range = [date(year=1977,month=7,day=1),date(year=1980,month=1,day=1)]
        )
        self.assertEqual(len(trans), 3)
        trans.sort(key=lambda t: t.posted_date)
        self.assertEqual(trans[-1].amount, Decimal('-55.00'), "get_transactions_in_date_range did not return correct transaction amount")
        self.assertEqual(trans[-1].description, 'Safeway', "get_transactions_in_date_range did not return correct description")
        
        # Test for inclusivity on one end
        trans2 = self.FinDB.get_transactions_in_date_range(
            accnt_name = accnt_name, 
            date_range = [date(year=1978,month=8,day=8),date(year=1980,month=1,day=1)]
        )
        self.assertEqual(len(trans2), 3)
        trans2.sort(key=lambda t: t.posted_date)
        self.assertEqual(trans2[-1].amount, Decimal('-55.00'), "get_transactions_in_date_range did not return correct amount for inclusive bounds")

        # Try a range that gets none
        trans3 = self.FinDB.get_transactions_in_date_range(
            accnt_name = accnt_name, 
            date_range = [date(year=2025,month=9,day=9),date(year=2026,month=1,day=1)]
        )
        self.assertEqual(len(trans3), 0)
        
        # Test dates get properly sorted
        trans4 = self.FinDB.get_transactions_in_date_range(
            accnt_name = accnt_name, 
            date_range = [date(year=1980,month=10,day=1),date(year=1977,month=1,day=1)]
        )
        self.assertEqual(len(trans4), 3)
        trans4.sort(key=lambda t: t.posted_date)
        self.assertEqual(trans4[-1].amount, Decimal('-55.00'), "get_transactions_in_date_range did not return correct amount for unsorted date range")

        # Test non-date type fails
        with self.assertRaises(TypeError):
            _ = self.FinDB.get_transactions_in_date_range(
                accnt_name = accnt_name,
                date_range = ["9/9/1997", "1/1/1993"]
            )
    
    def test_add_category(self):
        # add_category is mostly just SQL, not much logic to test, but this test
        # records expected behavior that other methods depend on, and checks the schema hasn't drifted
        cat_scheme_name = "test_add_cat_scheme"
        label = "rent"
        frequency = "monthly"
        other = "essential"

        with self.assertRaises(ValueError):
            _ = self.FinDB.add_category(categorization_scheme=cat_scheme_name, label=label, frequency=frequency, other=other)

        _ = self.FinDB.add_categorization_scheme(cat_scheme_name)

        # does-it-run test, with all parameters passed explicitly
        _ = self.FinDB.add_category(categorization_scheme=cat_scheme_name, label=label, frequency=frequency, other=other)
        self.assertEqual(self.FinDB.execute_scalar("SELECT frequency FROM categories WHERE label=%s;",(label,)),frequency)
        self.assertEqual(self.FinDB.execute_scalar("SELECT other FROM categories WHERE label=%s;",(label,)),other)

        # Check case insensitivity of label uniqueness
        with self.assertRaises(psql_errors.UniqueViolation):
            _ = self.FinDB.add_category(categorization_scheme=cat_scheme_name, label="Rent")

        # Check we get the frequency default (frequency not passed)
        cat_id = self.FinDB.add_category(categorization_scheme=cat_scheme_name, label="food", other=other)
        self.assertEqual(self.FinDB.execute_scalar("SELECT frequency FROM categories WHERE id=%s;", (cat_id,)),'irregular')

        # Check other is optional:
        new_label = 'gas'
        _ = self.FinDB.add_category(categorization_scheme=cat_scheme_name, label=new_label, frequency='annual')
        self.assertIsNone(self.FinDB.execute_scalar("SELECT other FROM categories WHERE label=%s;",(new_label,)))

        # Check both frequency and other are optional:
        new_label2 = 'car maintenance'
        _ = self.FinDB.add_category(categorization_scheme=cat_scheme_name,label=new_label2)
        self.assertIsNone(self.FinDB.execute_scalar("SELECT other FROM categories WHERE label=%s;",(new_label2,)))
        self.assertEqual(self.FinDB.execute_scalar("SELECT frequency FROM categories WHERE label=%s;", (new_label2,)),'irregular')
    
    def test_get_uncategorized(self):
        # get_uncategorized is mostly just SQL, no logic to test, but this test
        # records expected behavior that other methods depend on

        # Add some data (new data, to keep this test independent of the others)
        accnt_name = "test_get_uncat_accnt"
        accnt_id1 = self.FinDB.add_data_source(source_name=accnt_name)
        accnt_name2 = "test_get_uncat_accnt2" # we return all uncategorized for all accounts
        accnt_id2 = self.FinDB.add_data_source(source_name=accnt_name2)
        cat_scheme_name = "test_get_uncat"
        cat_id = self.FinDB.add_categorization_scheme(cat_scheme_name)

        # Add some transactions
        metadatum_id1 = self.FinDB.execute_scalar(
            "INSERT INTO data_load_metadata (date_added, username, source, source_hash, data_source_id) VALUES (%s,%s,%s,%s,%s) RETURNING id;",
            (
                date(year=2026, month=12, day=1),
                self.params["user"],
                "transactions_file_cats.csv",
                "zz7816bf7f01cfea414140de5dae2225b00361a396178a9cb410ff61f20015aa",
                accnt_id1
                )
        )
        metadatum_id2 = self.FinDB.execute_scalar(
                "INSERT INTO data_load_metadata (date_added, username, source, source_hash, data_source_id) VALUES (%s,%s,%s,%s,%s) RETURNING id;",
                (
                    date(year=2026, month=12, day=1),
                    self.params["user"],
                    "transactions_file_cats2.csv",
                    "zz7816bf7f01cfea414140de5dae2225b11361a396178a9cb410ff61f20015aa",
                    accnt_id2
                    )
            )

        # TODO add some descriptions with more funny characters to make sure they all come back as entered
        self.FinDB.execute_action(
            "INSERT INTO transactions (posted_date, amount, description, metadatum_id) VALUES (%s,%s,%s,%s);", 
            (date(year=2021, month=4, day=1), Decimal('-250.00'), 'GroceriesRUs', metadatum_id1))
        self.FinDB.execute_action(
            "INSERT INTO transactions (posted_date, amount, description, metadatum_id) VALUES (%s,%s,%s,%s);", 
            (date(year=2021, month=4, day=1), Decimal('-55.00'), 'Shell', metadatum_id1))
        self.FinDB.execute_action(
            "INSERT INTO transactions (posted_date, amount, description, metadatum_id) VALUES (%s,%s,%s,%s);", 
            (date(year=2021, month=4, day=3), Decimal('-1000.00'), 'Plumbers R Us!', metadatum_id2))

        # Transactions from other tests will show up as uncategorized here, so a simple check of uncat_dict_list
        # is less likely to be deterministic
        uncat_dict_list = self.FinDB.get_uncategorized(categorization=cat_scheme_name)
        uncat_dict_list_pruned = [u for u in uncat_dict_list if u['account_name']==accnt_name or u['account_name']==accnt_name2]
        self.assertEqual(len(uncat_dict_list_pruned), 3)
        test_desc = [u['description'] for u in uncat_dict_list_pruned if u['posted_date']==date(2021, 4, 3)][0]
        self.assertEqual(test_desc, 'Plumbers R Us!', "get_uncategorized did not return correct description")

        # Now categorize one of these transactions and make sure we don't return it again
        trans_id = self.FinDB.execute_scalar(
            "SELECT id FROM transactions WHERE description=%s;",
            ('GroceriesRUs',)
        )
        this_cat_id = self.FinDB.execute_scalar(
            "INSERT INTO categories (label, categorization_id) VALUES (%s,%s) RETURNING id;",
            ("groceries",cat_id)
        )
        _ = self.FinDB.execute_action(
            "INSERT INTO transactions_categories_xref (transaction_id, category_id, categorization_id) VALUES (%s,%s,%s);",
            (trans_id, this_cat_id, cat_id)
        )
        new_uncat_dict_list = self.FinDB.get_uncategorized(categorization=cat_scheme_name)
        new_uncat_dict_list_pruned = [u for u in new_uncat_dict_list if u['account_name']==accnt_name or u['account_name']==accnt_name2]
        self.assertEqual(len(new_uncat_dict_list_pruned), 2)
        test_desc2 = [u['description'] for u in new_uncat_dict_list_pruned if u['posted_date']==date(2021, 4, 1)]
        self.assertEqual(len(test_desc2), 1)
        self.assertEqual(test_desc2[0], 'Shell', "get_uncategorized did not return correct description with some transactions categorized")

        # Check specificity to this categorization scheme
        new_cat_scheme_name = "test_get_uncat_2"
        cat_id = self.FinDB.add_categorization_scheme(new_cat_scheme_name)
        new_uncat_dict_list2 = self.FinDB.get_uncategorized(categorization=new_cat_scheme_name)
        new_uncat_dict_list2_pruned = [u for u in new_uncat_dict_list2 if u['account_name']==accnt_name or u['account_name']==accnt_name2]
        self.assertEqual(len(new_uncat_dict_list2_pruned), 3)
                

    def test_categorize_transactions(self):
        # This test must stand alone - so some necessary setup:
        accnt_name = "test_cat_trans"
        accnt_id = self.FinDB.add_data_source(source_name=accnt_name)
        metadatum_id = self.FinDB.execute_scalar(
            "INSERT INTO data_load_metadata (date_added, username, source, source_hash, data_source_id) VALUES (%s,%s,%s,%s,%s) RETURNING id;",
            (
                date(year=2026, month=12, day=2),
                self.params["user"],
                "transactions_file_load_cats.csv",
                "zz7817bf7f01cfea414140de5dae2225b00361a396178a9cb410ff61f20015aa",
                accnt_id
                )
        )
        trans_ids = []
        trans_ids.append(self.FinDB.execute_scalar(
            "INSERT INTO transactions (posted_date, amount, description, metadatum_id) VALUES (%s,%s,%s,%s) RETURNING id;", 
            (date(year=2020, month=8, day=1), Decimal('-2500.20'), 'Rent', metadatum_id)))
        trans_ids.append(self.FinDB.execute_scalar(
            "INSERT INTO transactions (posted_date, amount, description, metadatum_id) VALUES (%s,%s,%s,%s) RETURNING id;", 
            (date(year=2020, month=9, day=1), Decimal('-2.02'), 'bus 86', metadatum_id)))
        trans_ids.append(self.FinDB.execute_scalar(
            "INSERT INTO transactions (posted_date, amount, description, metadatum_id) VALUES (%s,%s,%s,%s) RETURNING id;", 
            (date(year=2020, month=9, day=1), Decimal('-2.02'), 'bus 86', metadatum_id)))
        trans_ids.append(self.FinDB.execute_scalar(
            "INSERT INTO transactions (posted_date, amount, description, metadatum_id) VALUES (%s,%s,%s,%s) RETURNING id;", 
            (date(year=2020, month=9, day=1), Decimal('-231.89'), 'McDonalds', metadatum_id)))
        categorization_scheme = "test_cat_trans"
        self.FinDB.add_categorization_scheme(scheme_name=categorization_scheme)
        self.FinDB.add_category(categorization_scheme=categorization_scheme, label='house')
        self.FinDB.add_category(categorization_scheme=categorization_scheme, label='transportation')
        self.FinDB.add_category(categorization_scheme=categorization_scheme, label='eating out')
        categorized_trans = {trans_ids[0]: 'house', 
                             trans_ids[1]: 'transportation', 
                             trans_ids[2]: 'transportation',
                             trans_ids[3]: 'eating out'}

        rows_added = self.FinDB.categorize_transactions(categorized_trans=categorized_trans, categorization=categorization_scheme)
        self.assertEqual(rows_added,4)
        check_cat_query = """
                SELECT label FROM categories AS c 
                JOIN transactions_categories_xref AS x
                    ON x.category_id = c.id
                JOIN categorizations AS z
                    ON z.id = c.categorization_id
                JOIN transactions AS t
                    ON t.id = x.transaction_id
                WHERE t.id=%s
                AND z.categorization_name=%s;
            """
        check_label = self.FinDB.execute_query(check_cat_query, (trans_ids[2],categorization_scheme))
        self.assertEqual(check_label[0]['label'],'transportation')

        # We can't add the same rows to the xref table again
        with self.assertRaises(psql_errors.UniqueViolation):
            _ = self.FinDB.categorize_transactions(categorized_trans=categorized_trans, categorization=categorization_scheme)

        # If a category label isn't found, reject the insert
        trans_ids.append(self.FinDB.execute_scalar(
            "INSERT INTO transactions (posted_date, amount, description, metadatum_id) VALUES (%s,%s,%s,%s) RETURNING id;", 
            (date(year=2020, month=9, day=1), Decimal('-330.89'), 'Vons', metadatum_id)))
        bad_categorization = {trans_ids[-1]: 'not a label'}
        with self.assertRaises(ValueError):
            _ = self.FinDB.categorize_transactions(categorized_trans=bad_categorization, categorization=categorization_scheme)

        # We can add categories under a different categorization
        categorization_scheme_new = "test_cat_trans_new"
        self.FinDB.add_categorization_scheme(scheme_name=categorization_scheme_new)
        self.FinDB.add_category(categorization_scheme=categorization_scheme_new, label='house')
        self.FinDB.add_category(categorization_scheme=categorization_scheme_new, label='transportation')
        self.FinDB.add_category(categorization_scheme=categorization_scheme_new, label='eating out')
        
        rows_added = self.FinDB.categorize_transactions(categorized_trans=categorized_trans, categorization=categorization_scheme_new)
        self.assertEqual(rows_added,4)

        # Enforce one category per transaction, per categorization scheme
        recatgorize = {trans_ids[0]: 'eating out'}
        with self.assertRaises(psql_errors.UniqueViolation):
            _ = self.FinDB.categorize_transactions(categorized_trans=recatgorize, categorization=categorization_scheme)

    def test_get_categorized(self):
        # Set up data in the db for this test
        accnt_name = "test_get_cat"
        accnt_name2 = "test_get_cat2"
        accnt_id = self.FinDB.add_data_source(source_name=accnt_name)
        accnt_id2 = self.FinDB.add_data_source(source_name=accnt_name2)
        metadatum_id = self.FinDB.execute_scalar(
            "INSERT INTO data_load_metadata (date_added, username, source, source_hash, data_source_id) VALUES (%s,%s,%s,%s,%s) RETURNING id;",
            (
                date(year=2026, month=6, day=12),
                self.params["user"],
                "trans_file1.csv",
                "zz7817bf7f01cfea404040de5dae2225b00361a396178a9cb410ff61f20015aa",
                accnt_id
                )
        )
        metadatum_id2 = self.FinDB.execute_scalar(
            "INSERT INTO data_load_metadata (date_added, username, source, source_hash, data_source_id) VALUES (%s,%s,%s,%s,%s) RETURNING id;",
            (
                date(year=2026, month=6, day=13),
                self.params["user"],
                "trans_file2.csv",
                "zz7817bf7f01cfea404040de5dad2225b00361a396178a9cb410ff61f20015aa",
                accnt_id2
                )
        )
        trans_ids = []
        trans_ids.append(self.FinDB.execute_scalar(
            "INSERT INTO transactions (posted_date, amount, description, metadatum_id) VALUES (%s,%s,%s,%s) RETURNING id;", 
            (date(year=2026, month=5, day=1), Decimal('-2501.21'), 'DavidNShultz', metadatum_id)))
        trans_ids.append(self.FinDB.execute_scalar(
            "INSERT INTO transactions (posted_date, amount, description, metadatum_id) VALUES (%s,%s,%s,%s) RETURNING id;", 
            (date(year=2026, month=5, day=2), Decimal('-100.22'), 'Vons', metadatum_id)))
        trans_ids.append(self.FinDB.execute_scalar(
            "INSERT INTO transactions (posted_date, amount, description, metadatum_id) VALUES (%s,%s,%s,%s) RETURNING id;", 
            (date(year=2026, month=6, day=1), Decimal('5000.00'), 'salary', metadatum_id2)))
        trans_ids.append(self.FinDB.execute_scalar(
            "INSERT INTO transactions (posted_date, amount, description, metadatum_id) VALUES (%s,%s,%s,%s) RETURNING id;", 
            (date(year=2020, month=5, day=20), Decimal('-21.91'), 'Venmo', metadatum_id2)))
        categorization_scheme = "test_get_cat"
        categorization_scheme2 = "test_get_cat_other"
        self.FinDB.add_categorization_scheme(scheme_name=categorization_scheme)
        self.FinDB.add_categorization_scheme(scheme_name=categorization_scheme2)
        cat_labels = ['rent','food','income','eating out']
        self.FinDB.add_category(categorization_scheme=categorization_scheme, label=cat_labels[0])
        self.FinDB.add_category(categorization_scheme=categorization_scheme, label=cat_labels[1])
        self.FinDB.add_category(categorization_scheme=categorization_scheme, label=cat_labels[2])
        self.FinDB.add_category(categorization_scheme=categorization_scheme2, label=cat_labels[3])
        categorized_trans = {trans_ids[0]: cat_labels[0], 
                                trans_ids[1]: cat_labels[1], 
                                trans_ids[2]: cat_labels[2]}
        categorized_trans2 = {trans_ids[3]: cat_labels[3]}
        rows_added = self.FinDB.categorize_transactions(categorized_trans=categorized_trans, categorization=categorization_scheme)
        self.assertEqual(rows_added,3)
        # Categorize one transaction under a different scheme to make sure we don't get it
        _ = self.FinDB.categorize_transactions(categorized_trans=categorized_trans2, categorization=categorization_scheme2)

        # basic does-it-run test
        all_categorized = self.FinDB.get_categorized(categorization=categorization_scheme, 
                                                     date_range=[date(year=2026,month=1,day=1),date(year=2027,month=1,day=1)])
        self.assertEqual(len(all_categorized), 3) # should not get the one from the other scheme!
        all_categorized = sorted(all_categorized, key=lambda d: d['posted_date'])
        self.assertEqual(all_categorized[0]['amount'], Decimal('-2501.21'))
        self.assertEqual(all_categorized[0]['label'], cat_labels[0])

        # get only some transactions by date
        all_categorized = self.FinDB.get_categorized(categorization=categorization_scheme, 
                                                             date_range=[date(year=2026,month=5,day=15),date(year=2027,month=1,day=1)])
        self.assertEqual(len(all_categorized), 1)

        