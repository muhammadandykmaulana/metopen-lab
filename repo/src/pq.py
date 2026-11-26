"""Pembungkus tipis libpq (ctypes). Dipakai agar program uji tidak bergantung pada driver
tambahan: cukup libpq bawaan paket postgresql-client. Semua query memakai PQexecParams,
artinya nilai dikirim terpisah dari teks SQL (query berparameter)."""
import ctypes, ctypes.util, threading
_lib = ctypes.CDLL(ctypes.util.find_library("pq") or "libpq.so.5")
c_p = ctypes.c_void_p; c_s = ctypes.c_char_p
_lib.PQconnectdb.restype = c_p; _lib.PQconnectdb.argtypes = [c_s]
_lib.PQstatus.argtypes = [c_p]; _lib.PQerrorMessage.restype = c_s; _lib.PQerrorMessage.argtypes = [c_p]
_lib.PQfinish.argtypes = [c_p]
_lib.PQexecParams.restype = c_p
_lib.PQexecParams.argtypes = [c_p, c_s, ctypes.c_int, c_p, ctypes.POINTER(c_s), c_p, c_p, ctypes.c_int]
_lib.PQexec.restype = c_p; _lib.PQexec.argtypes = [c_p, c_s]
_lib.PQresultStatus.argtypes = [c_p]; _lib.PQresultErrorMessage.restype = c_s; _lib.PQresultErrorMessage.argtypes = [c_p]
_lib.PQresultErrorField.restype = c_s; _lib.PQresultErrorField.argtypes = [c_p, ctypes.c_int]
_lib.PQntuples.argtypes = [c_p]; _lib.PQnfields.argtypes = [c_p]
_lib.PQgetvalue.restype = ctypes.POINTER(ctypes.c_char); _lib.PQgetvalue.argtypes = [c_p, ctypes.c_int, ctypes.c_int]
_lib.PQgetlength.argtypes = [c_p, ctypes.c_int, ctypes.c_int]; _lib.PQgetisnull.argtypes = [c_p, ctypes.c_int, ctypes.c_int]
_lib.PQfname.restype = c_s; _lib.PQfname.argtypes = [c_p, ctypes.c_int]
_lib.PQcmdTuples.restype = c_s; _lib.PQcmdTuples.argtypes = [c_p]
_lib.PQclear.argtypes = [c_p]; _lib.PQsslInUse.argtypes = [c_p]
_lib.PQsslAttribute.restype = c_s; _lib.PQsslAttribute.argtypes = [c_p, c_s]
_lib.PQsetClientEncoding.argtypes = [c_p, c_s]
OK, TUPLES, CMD = 0, 2, 1   # PGRES_COMMAND_OK=1, TUPLES_OK=2
class PgError(Exception):
    def __init__(self, msg, sqlstate=None): super().__init__(msg); self.sqlstate = sqlstate
class Conn:
    def __init__(self, dsn):
        self.h = _lib.PQconnectdb(dsn.encode())
        if _lib.PQstatus(self.h) != 0:
            m = _lib.PQerrorMessage(self.h).decode(); _lib.PQfinish(self.h); raise PgError(m.strip())
    @property
    def tls(self):
        return bool(_lib.PQsslInUse(self.h)), (_lib.PQsslAttribute(self.h, b"protocol") or b"").decode()
    def execute(self, sql, params=()):
        n = len(params); arr = (c_s * n)()
        for i, p in enumerate(params):
            if p is None: arr[i] = None
            elif isinstance(p, (bytes, bytearray, memoryview)): arr[i] = b"\\x" + bytes(p).hex().encode()
            else: arr[i] = str(p).encode()
        r = _lib.PQexecParams(self.h, sql.encode(), n, None, arr if n else None, None, None, 0)
        try:
            st = _lib.PQresultStatus(r)
            if st not in (CMD, TUPLES):
                raise PgError(_lib.PQresultErrorMessage(r).decode().strip(), (_lib.PQresultErrorField(r, ord('C')) or b"").decode())
            if st == CMD: return int(_lib.PQcmdTuples(r) or 0)
            nt, nf = _lib.PQntuples(r), _lib.PQnfields(r)
            cols = [_lib.PQfname(r, j).decode() for j in range(nf)]
            rows = []
            for i in range(nt):
                row = []
                for j in range(nf):
                    if _lib.PQgetisnull(r, i, j): row.append(None)
                    else: row.append(ctypes.string_at(_lib.PQgetvalue(r, i, j), _lib.PQgetlength(r, i, j)))
                rows.append(row)
            return cols, rows      # nilai mentah bytes (format teks PG); bytea = b"\\x.."
        finally: _lib.PQclear(r)
    def close(self):
        if self.h: _lib.PQfinish(self.h); self.h = None
def dec(v, kind="text"):
    if v is None: return None
    if kind == "bytea": return bytes.fromhex(v[2:].decode())
    return v.decode()
