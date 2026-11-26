"""Enkripsi kolom AES-256-GCM dan blind index HMAC-SHA256.
Format kolom terenkripsi: nonce (12 byte) | ciphertext | tag (16 byte).
AAD = nama tabel, nama kolom, dan NIP, sehingga ciphertext yang dipindah ke kolom/baris lain gagal dibuka."""
import hashlib, hmac, os, time
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.exceptions import InvalidTag

KOLOM_SENSITIF = ("nik", "no_telepon", "gaji_pokok")

def aad(kolom, nip):
    return f"pegawai|{kolom}|{nip}".encode()

def norm_nik(nik):
    return "".join(c for c in str(nik) if c.isdigit())

class Kripto:
    def __init__(self, k_aes, k_idx):
        self.aes = AESGCM(k_aes); self.k_idx = k_idx
        self.ns = 0                       # akumulasi waktu kripto (nanodetik), untuk memisahkan waktu kripto dari waktu query

    def enkripsi(self, teks, kolom, nip):
        t = time.perf_counter_ns()
        nonce = os.urandom(12)            # nonce 96 bit, baru setiap kali
        out = nonce + self.aes.encrypt(nonce, str(teks).encode(), aad(kolom, nip))
        self.ns += time.perf_counter_ns() - t
        return out

    def dekripsi(self, data, kolom, nip):
        t = time.perf_counter_ns()
        try:
            return self.aes.decrypt(data[:12], data[12:], aad(kolom, nip)).decode()   # InvalidTag jika data/AAD diubah
        finally:
            self.ns += time.perf_counter_ns() - t

    def blind_index(self, nik):
        t = time.perf_counter_ns()
        out = hmac.new(self.k_idx, norm_nik(nik).encode(), hashlib.sha256).digest()  # 32 byte
        self.ns += time.perf_counter_ns() - t
        return out

__all__ = ["Kripto", "InvalidTag", "KOLOM_SENSITIF", "aad", "norm_nik"]
