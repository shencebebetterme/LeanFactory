-- Reference contract for the isolated demo. The exporter never executes this file.
-- A production adapter can expose these six relations as views over existing data.
CREATE SCHEMA lf_credit;

CREATE TABLE lf_credit.batches (
    batch_id text PRIMARY KEY,
    source_chain_id bigint NOT NULL,
    source_domain bigint NOT NULL,
    destination_domain bigint NOT NULL,
    chain_id bigint NOT NULL,
    token text NOT NULL,
    decimals integer NOT NULL,
    confirmations integer NOT NULL,
    anchor_height bigint NOT NULL,
    anchor_hash text NOT NULL,
    order_count integer NOT NULL,
    view_count integer NOT NULL
);

CREATE TABLE lf_credit.orders (
    batch_id text NOT NULL REFERENCES lf_credit.batches,
    order_id bigint NOT NULL,
    payer text NOT NULL,
    deposit text NOT NULL,
    due numeric NOT NULL,
    refund_cap numeric NOT NULL,
    PRIMARY KEY (batch_id, order_id)
);

-- Independent bridge postings. key_chain_id is the originating event's EVM chain.
CREATE TABLE lf_credit.bridge_journal (
    batch_id text NOT NULL REFERENCES lf_credit.batches,
    order_id bigint NOT NULL,
    nonce text NOT NULL,
    beneficiary text NOT NULL,
    net numeric NOT NULL,
    chain_id bigint NOT NULL,
    token text NOT NULL,
    key_chain_id bigint NOT NULL,
    block_number bigint NOT NULL,
    block_hash text NOT NULL,
    tx_hash text NOT NULL,
    tx_index integer NOT NULL,
    log_index integer NOT NULL,
    PRIMARY KEY (batch_id, order_id)
);

-- One row per completed accounting commit, including commits with no changes.
CREATE TABLE lf_credit.cuts (
    batch_id text NOT NULL REFERENCES lf_credit.batches,
    view_no integer NOT NULL,
    chain_id bigint NOT NULL,
    head_height bigint NOT NULL,
    head_hash text NOT NULL,
    posting_count integer NOT NULL,
    PRIMARY KEY (batch_id, view_no)
);

-- An example mapping over a merchant table. Only the view needs to be readable.
CREATE TABLE lf_credit.entry_log (
    batch_id text NOT NULL REFERENCES lf_credit.batches,
    cut_no integer NOT NULL,
    seq bigint NOT NULL,
    chain_id bigint NOT NULL,
    token text NOT NULL,
    block_hash text NOT NULL,
    tx_hash text NOT NULL,
    log_index integer NOT NULL,
    invoice bigint NOT NULL,
    signed_amount numeric,
    PRIMARY KEY (batch_id, cut_no, seq)
);
CREATE VIEW lf_credit.postings AS
SELECT batch_id, cut_no AS view_no, seq AS entry_no, chain_id, token, block_hash,
       tx_hash, log_index, invoice AS order_id, signed_amount AS delta
FROM lf_credit.entry_log;

CREATE TABLE lf_credit.balances (
    batch_id text NOT NULL REFERENCES lf_credit.batches,
    view_no integer NOT NULL,
    order_id bigint NOT NULL,
    balance numeric NOT NULL,
    PRIMARY KEY (batch_id, view_no, order_id)
);
