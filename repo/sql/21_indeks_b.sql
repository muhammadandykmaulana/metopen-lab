CREATE UNIQUE INDEX pegawai_nip_uq  ON pegawai (nip);
CREATE UNIQUE INDEX pegawai_bidx_uq ON pegawai (nik_bidx);    -- B-tree untuk pencarian lewat blind index
SELECT setval(pg_get_serial_sequence('pegawai','id'), (SELECT max(id) FROM pegawai));
