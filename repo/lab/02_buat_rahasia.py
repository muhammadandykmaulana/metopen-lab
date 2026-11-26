"""Membuat rahasia lab di secrets/: kata sandi akun lab_app dan dua kunci acak 256 bit
(kunci AES dan kunci blind index). Berkas yang sudah ada TIDAK ditimpa. secrets/ tidak ikut dikirim."""
import json, os, secrets
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."); S = os.path.join(ROOT, "secrets")
os.makedirs(S, mode=0o700, exist_ok=True)
p = os.path.join(S, "dbpass.json")
if not os.path.exists(p):
    json.dump({"lab_app": secrets.token_urlsafe(24)}, open(p, "w")); os.chmod(p, 0o600); print("dbpass.json dibuat")
p = os.path.join(S, "kunci.env")
if not os.path.exists(p):
    with open(p, "w") as f:
        f.write(f"export LAB_KUNCI_AES={secrets.token_hex(32)}\nexport LAB_KUNCI_INDEKS={secrets.token_hex(32)}\n")
    os.chmod(p, 0o600); print("kunci.env dibuat (2 kunci acak 32 byte, berbeda)")
print("OK. secrets/ berisi:", ", ".join(sorted(os.listdir(S))))
print("Muat kunci ke environment sebelum langkah berikutnya:  source secrets/kunci.env")
