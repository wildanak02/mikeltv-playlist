"""Uji aturan cek_link.py dan cek_jadwal.py tanpa internet: python uji.py"""
from cek_link import *

M = '#EXTM3U\n#EXTINF:-1 tvg-id="a" x-mikel-number="1" x-mikel-status="OK",A\n#EXTVLCOPT:http-user-agent=X=1\nhttps://a/1\n#EXTINF:-1 tvg-id="a" x-mikel-number="1" x-mikel-status="OK",A\nhttps://a/2\n#EXTINF:-1 tvg-id="b" x-mikel-number="2" x-mikel-status="PROBLEM",B\n'
e = baca(M)
assert [x[3] for x in e] == ["https://a/1", "https://a/2", None]
assert header(e[0][2])["User-Agent"] == "X=1"

def jalan(hasil, di_id):
    c = None
    for h in hasil: c = perbarui(c, h, "", di_id, "2026-12-28")
    return c["mati"]
assert not jalan([GAGAL], True) and jalan([GAGAL, RAGU], True)          # Indonesia: 2x beruntun
assert not jalan([GAGAL, HIDUP, GAGAL], True)                            # harus beruntun
assert not jalan([RAGU] * 9, False)                                      # luar negeri: 403/timeout tidak pernah mematikan
assert not jalan([GAGAL] * 2, False) and jalan([GAGAL] * 3, False)
assert not jalan([GAGAL, GAGAL, HIDUP], True)                            # hidup lagi langsung kembali

t, n, s = susun(e, {"https://a/1": {"mati": True}}, "2026-12-28")
assert "https://a/1" not in t and "https://a/2" in t and "X=1" not in t and (n, s) == (2, 1)
t, n, s = susun(e, {u: {"mati": True} for u in ("https://a/1", "https://a/2")}, "2026-12-28")
assert "https://" not in t and t.count('tvg-id="a"') == 1 and t.count("PROBLEM") == 2 and 'x-mikel-number="1"' in t and s == 0
t = daftar_mati(e, {"https://a/1": {"mati": True, "sebab": "HTTP 404"}}, "2026-12-28")
assert "https://a/1" in t and "https://a/2" not in t and "X=1" in t and "HTTP 404, terakhir hidup: belum pernah" in t
assert "https://" not in daftar_mati(e, {}, "2026-12-28")
m = baca('#EXTM3U\n#EXTINF:-1 tvg-id="n" x-mikel-number="20" x-mikel-status="OK",N\n#EXTMIKEL:slate\nhttps://a/s\n' + M[8:])
assert slate(m) == {"https://a/s"} and slate(e) == set()                 # ditandai tangan: siaran bergerak tapi hanya papan pengumuman
print("semua uji lulus")

import cek_jadwal as cj
now = datetime(2026, 12, 28, 5, tzinfo=timezone.utc)
ok = {"start": "2026-12-28T19:00+07:00", "home": "Borneo FC", "away": "Madura United", "league": "Super League", "channel": "indosiar", "sources": ["https://a.com/x", "https://b.com/y"]}
cek = lambda **k: cj.periksa({"format": 1, "updated": "2026-12-28T12:00+07:00", "matches": [{**ok, **k}]}, now, {"indosiar": "Indosiar"})
assert cek() == []
for k in ({"start": "2026-12-28T19:00"}, {"start": "2027-02-01T19:00+07:00"}, {"channel": "vidio"}, {"home": ""}, {"away": "Borneo FC"},
          {"sources": ["https://a.com/x", "https://www.a.com/y"]}, {"sources": None}, {"league": None}): assert cek(**k), k
print("uji jadwal lulus")
