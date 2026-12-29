/* Naming conventions:

tables: plural, lower case, words separated by underscores
primary key: always "id"
foreign keys: x_id, using singular for x

Copyright (c) 2025, 2026 Stephanie Johnson

*/

CREATE TYPE recurrance AS ENUM(
    'irregular', 'monthly', 'annual'
);

CREATE TABLE data_sources(
    id SERIAL PRIMARY KEY,
    account_name text NOT NULL /* e.g., "credit card", "primary checking" */
);

/* account names must be unique, ignoring case (no "bank" and "Bank") */
CREATE UNIQUE INDEX data_sources_name_lower_key ON data_sources (LOWER(account_name));

CREATE TABLE balances(
    id SERIAL PRIMARY KEY,
    accnt_id integer NOT NULL REFERENCES data_sources(id),
    balance_date date NOT NULL,
    amount numeric(12,2) NOT NULL,
    UNIQUE (accnt_id, balance_date)
);

CREATE TABLE data_load_metadata(
    id SERIAL PRIMARY KEY,
    date_added date NOT NULL,
    username text NOT NULL,
    source text UNIQUE NOT NULL, /* filepath */
    source_hash text UNIQUE NOT NULL,
    data_source_id integer NOT NULL REFERENCES data_sources(id)
);

/* this table preserves the original data */
CREATE TABLE transactions(
    id SERIAL PRIMARY KEY,
    posted_date date NOT NULL,
    amount numeric(12,2) NOT NULL,
    description text NOT NULL, /* e.g merchant name on cc transaction */
    metadatum_id integer NOT NULL REFERENCES data_load_metadata(id)
);

CREATE TABLE categorizations(
    id SERIAL PRIMARY KEY,
    username text NOT NULL,
    categorization_name text NOT NULL, /* if a user wants more than one categorization scheme */
    UNIQUE (username, categorization_name) /* but user must have a unique name per scheme */
);

/* categorization names must be unique ignoring case */
CREATE UNIQUE INDEX username_categorization_name_lower_key ON categorizations (username, LOWER(categorization_name));

CREATE TABLE categories(
    id SERIAL PRIMARY KEY,
    label text NOT NULL, /* e.g. "groceries" */
    frequency recurrance DEFAULT 'irregular',
    categorization_id integer NOT NULL REFERENCES categorizations(id),
    other text /* optional additional super-category (e.g. "discretionary") */
);

/* category names (label) must be unique, ignoring case (no "Gas" and "gas"), per categorization scheme */
CREATE UNIQUE INDEX categories_label_lower_key ON categories (categorization_id,LOWER(label));

CREATE TABLE transactions_categories_xref(
    id SERIAL PRIMARY KEY,
    transaction_id integer NOT NULL REFERENCES transactions(id),
    category_id integer NOT NULL REFERENCES categories(id),
    categorization_id integer NOT NULL REFERENCES categorizations(id),
    UNIQUE (transaction_id, categorization_id) /* each transaction can have one category, per categorization scheme */
);