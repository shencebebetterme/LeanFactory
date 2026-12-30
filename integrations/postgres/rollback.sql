-- A later observation removes the mint blocks. Reverse both original event keys.
UPDATE lf_credit.batches SET view_count = 2 WHERE batch_id = 'hook';
INSERT INTO lf_credit.cuts VALUES
('hook', 1, 31337, 14, '0x2249b551e93081da73448be31d5b457469d72338521d8cbd4ce02387f5838032', 2);
INSERT INTO lf_credit.entry_log
SELECT batch_id, 1, seq, chain_id, token, block_hash, tx_hash, log_index, invoice, -signed_amount
FROM lf_credit.entry_log WHERE batch_id = 'hook' AND cut_no = 0;
INSERT INTO lf_credit.balances VALUES ('hook', 1, 4101, 0), ('hook', 1, 4102, 0);
