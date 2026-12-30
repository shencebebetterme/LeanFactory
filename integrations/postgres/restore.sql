-- Reinclude the original blocks, preserving the preceding reversals and all balances.
UPDATE lf_credit.batches SET view_count = 3 WHERE batch_id = 'hook';
INSERT INTO lf_credit.cuts VALUES
('hook', 2, 31337, 13, '0x5ba431df0ca23da5eb8c71f3734a267c8f892ea59d0d8f109037693cf07de936', 2);
INSERT INTO lf_credit.entry_log
SELECT batch_id, 2, seq, chain_id, token, block_hash, tx_hash, log_index, invoice, signed_amount
FROM lf_credit.entry_log WHERE batch_id = 'hook' AND cut_no = 0;
INSERT INTO lf_credit.balances VALUES ('hook', 2, 4101, 1), ('hook', 2, 4102, 1);
