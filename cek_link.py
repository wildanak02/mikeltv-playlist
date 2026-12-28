#!/usr/bin/env python3
"""Periksa semua link di sumber.m3u, lalu susun mikel-tv.m3u (dibaca aplikasi), mati.m3u, status.json, dan LAPORAN.md.

Pakai: python cek_link.py            (hanya butuh Python 3.9+, tanpa paket tambahan)
Keluar: 0 = berhasil, 3 = hasil tidak dipercaya dan tidak ada berkas yang diubah.

sumber.m3u memuat SEMUA link dan tidak pernah diubah skrip ini. Link yang mati hanya tidak ikut ditulis ke
mikel-tv.m3u dan dipindah ke daftar mati (mati.m3u), lalu otomatis kembali begitu hidup.
"""
import gzip, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

SINI = os.path.dirname(os.path.abspath(__file__))
UA = "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36"
HIDUP, GAGAL, RAGU = "hidup", "gagal", "ragu"
BATAS_MASSAL = 0.30   # lebih dari ini gagal mendadak = jaringan pemeriksa yang bermasalah
MIN_CHANNEL = 50      # aplikasi menolak daftar yang lebih pendek


def baca(teks):
    """-> [(id, baris EXTINF, [baris opsi], url atau None)] menurut urutan berkas."""
    out, cur = [], None
    for b in (x.strip() for x in teks.lstrip("\ufeff").splitlines()):
        if b.startswith("#EXTINF"):
            if cur: out.append(cur)
            m = re.search(r'tvg-id="([a-z0-9]+)"', b)
            if not m: raise SystemExit(f"tvg-id kosong atau tidak sah: {b[:100]}")
            cur = (m[1], b, [], None)
        elif cur and b.startswith("#EXT"): cur[2].append(b)
        elif cur and b.startswith(("http://", "https://")):
            out.append((cur[0], cur[1], cur[2], b)); cur = None
    if cur: out.append(cur)
    return out


def header(opsi):
    h = {"User-Agent": UA}
    for o in opsi:
        k, _, v = o.partition(":")[2].partition("=")
        nama = {"http-user-agent": "User-Agent", "http-referrer": "Referer", "http-origin": "Origin"}.get(k.strip().lower())
        if nama and v.strip(): h[nama] = v.strip()
    return h


def ambil(url, h, potong=False):
    url = urllib.parse.quote(url, safe=":/?&=#%+,;@~!$'()*[]")
    r = urllib.request.Request(url, headers={**h, **({"Range": "bytes=0-2047"} if potong else {})})
    with urllib.request.urlopen(r, timeout=15) as x:
        jenis = (x.headers.get("Content-Type") or "").lower()
        hls = "mpegurl" in jenis or x.geturl().split("?")[0].lower().endswith(".m3u8")
        if not hls or potong: x.read(512); return x.geturl(), None
        b = x.read(262144)
        if b[:2] == b"\x1f\x8b": b = gzip.decompress(b)  # sebagian server memampatkan walau tidak diminta
        return x.geturl(), b.decode("utf-8", "replace")


def isi(teks): return [b.strip() for b in teks.splitlines() if b.strip() and not b.startswith("#")]


def urutan(teks):
    m = re.search(r"#EXT-X-MEDIA-SEQUENCE:(\d+)", teks)
    return int(m[1]) if m else None


def periksa(url, h):
    """Hidup = playlist terbuka, segmen ada, dan siaran bergerak. -> (hasil, sebab)"""
    try:
        u, t = ambil(url, h)
        if t is None: return HIDUP, "stream langsung"
        if not t.lstrip("\ufeff \r\n").startswith("#EXTM3U"): return RAGU, "isi bukan playlist"
        if "#EXT-X-STREAM-INF" in t:
            if not isi(t): return RAGU, "master tanpa varian"
            u, t = ambil(urllib.parse.urljoin(u, isi(t)[0]), h)
            if t is None: return RAGU, "varian bukan playlist"
        if "#EXT-X-ENDLIST" in t: return GAGAL, "beku (rekaman)"
        if not isi(t): return RAGU, "playlist kosong"
        ambil(urllib.parse.urljoin(u, isi(t)[-1]), h, potong=True)
        m = re.search(r"#EXT-X-TARGETDURATION:(\d+)", t); jeda = min(max(int(m[1]) if m else 6, 4), 12) + 2
        for _ in range(2):
            time.sleep(jeda); _, t2 = ambil(u, h); t2 = t2 or ""
            if "#EXT-X-ENDLIST" in t2: return GAGAL, "beku (rekaman)"
            a, b = urutan(t), urutan(t2)
            if (b > a) if a is not None and b is not None else (isi(t2)[-1:] != isi(t)[-1:]): return HIDUP, "bergerak"
        return GAGAL, "beku (tidak maju)"
    except urllib.error.HTTPError as e:
        return (GAGAL if e.code in (404, 410) else RAGU), f"HTTP {e.code}"
    except Exception as e:
        s = str(getattr(e, "reason", e))
        return (GAGAL if "getaddrinfo" in s or "Name or service" in s else RAGU), ("DNS tidak ditemukan" if "getaddrinfo" in s or "Name or service" in s else s[:60])


def negara():
    for u in ("https://ipinfo.io/country", "https://ifconfig.co/country-iso"):
        try:
            x = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "curl/8"}), timeout=10).read(20).decode().strip()
            if re.fullmatch("[A-Z]{2}", x): return x
        except Exception: pass
    return "??"


def dihitung(hasil, di_indonesia):
    """Di luar Indonesia, 403/timeout sering berarti pemblokiran wilayah, jadi tidak dihitung sebagai mati."""
    return hasil == GAGAL or (hasil == RAGU and di_indonesia)


def perbarui(lama, hasil, sebab, di_indonesia, hari):
    """Catatan satu link sesudah satu pemeriksaan. Mati setelah 2x gagal beruntun (3x bila diperiksa dari luar Indonesia)."""
    c = {"gagal": 0, "mati": False, **(lama or {}), "hasil": hasil, "sebab": sebab}
    if hasil == HIDUP: c.update(gagal=0, mati=False, terakhir_hidup=hari)
    elif dihitung(hasil, di_indonesia):
        c["gagal"] += 1
        if c["gagal"] >= (2 if di_indonesia else 3): c["mati"] = True
    return c


def susun(entri, status, hari):
    """Teks mikel-tv.m3u: link mati dilewati; channel tanpa link tersisa ditulis PROBLEM tanpa URL."""
    ganti = lambda b, s: re.sub(r'x-mikel-status="[^"]*"', f'x-mikel-status="{s}"', b)
    sisa = {i for i, _, _, u in entri if u and not status.get(u, {}).get("mati")}
    out, ditulis = [f'#EXTM3U x-mikel-updated="{hari}"', "# Dibuat otomatis oleh cek_link.py. Jangan disunting; ubah sumber.m3u."], set()
    for i, inf, opsi, u in entri:
        if i in sisa:
            if u and not status.get(u, {}).get("mati"): out += [ganti(inf, "OK"), *opsi, u]
        elif i not in ditulis: out.append(ganti(inf, "PROBLEM"))
        ditulis.add(i)
    return "\n".join(out) + "\n", len(ditulis), len(sisa)


def slate(entri):
    """Link yang ditandai pemilik dengan baris #EXTMIKEL:slate: siarannya bergerak, tapi isinya hanya papan pengumuman."""
    return {u for _, _, opsi, u in entri if u and "#EXTMIKEL:slate" in opsi}


def daftar_mati(entri, status, hari):
    """Teks mati.m3u: link yang sedang mati, disimpan untuk dipantau dan bisa hidup lagi. Tidak dibaca aplikasi."""
    out = [f'#EXTM3U x-mikel-updated="{hari}"', "# Dibuat otomatis oleh cek_link.py. Daftar link mati; jangan disunting."]
    for _, inf, opsi, u in entri:
        c = status.get(u, {})
        if u and c.get("mati"):
            out += [f"# {c.get('sebab', '')}, terakhir hidup: {c.get('terakhir_hidup', 'belum pernah')}",
                    re.sub(r'x-mikel-status="[^"]*"', 'x-mikel-status="PROBLEM"', inf), *opsi, u]
    return "\n".join(out) + "\n"


def main():
    p = lambda n: os.path.join(SINI, n)
    entri = baca(open(p("sumber.m3u"), encoding="utf-8").read())
    lama = json.load(open(p("status.json"), encoding="utf-8"))["link"] if os.path.exists(p("status.json")) else {}
    now = datetime.now(timezone(timedelta(hours=7))); hari = now.strftime("%Y-%m-%d")
    ngr = negara(); di_id = ngr == "ID"
    link = {u: header(o) for _, _, o, u in entri if u}; nama = {u: inf.rsplit(",", 1)[-1] for _, inf, _, u in entri if u}
    print(f"{len(link)} link diperiksa dari {ngr} ...", flush=True)
    with ThreadPoolExecutor(12) as ex: hasil = dict(zip(link, ex.map(lambda u: periksa(u, link[u]), link)))
    ulang = [u for u in link if hasil[u][0] != HIDUP]
    if ulang:  # gangguan sesaat: beri kesempatan kedua, lebih pelan
        time.sleep(20)
        with ThreadPoolExecutor(4) as ex: hasil.update(zip(ulang, ex.map(lambda u: periksa(u, link[u]), ulang)))

    papan = slate(entri)
    for u in papan: hasil[u] = GAGAL, "papan hak siar (ditandai pemilik)"
    baru_gagal = [u for u in link if dihitung(hasil[u][0], di_id) and not lama.get(u, {}).get("gagal")]
    hidup = sum(h == HIDUP for h, _ in hasil.values())
    if hidup == 0 or len(baru_gagal) > BATAS_MASSAL * len(link):
        print(f"DIBATALKAN: {len(baru_gagal)} dari {len(link)} link gagal mendadak, {hidup} hidup. Kemungkinan jaringan pemeriksa. Tidak ada berkas diubah.")
        return 3
    st = {u: perbarui(lama.get(u), *hasil[u], di_id, hari) for u in link}
    for u in papan: st[u]["mati"] = True
    teks, jml, bisa = susun(entri, st, hari)
    if jml < MIN_CHANNEL or bisa < MIN_CHANNEL:
        print(f"DIBATALKAN: tersisa {bisa} channel, minimal {MIN_CHANNEL}. Tidak ada berkas diubah."); return 3

    mati = [u for u in link if st[u]["mati"] and not lama.get(u, {}).get("mati")]
    pulih = [u for u in link if not st[u]["mati"] and lama.get(u, {}).get("mati")]
    waspada = [u for u in link if st[u]["hasil"] != HIDUP and not st[u]["mati"]]
    kosong = sorted({inf.rsplit(",", 1)[-1] for i, inf, _, _ in entri} - {inf.rsplit(",", 1)[-1] for _, inf, _, u in entri if u and not st[u]["mati"]})
    def tabel(judul, L):
        r = [f"## {judul} ({len(L)})", ""]
        if not L: return r + ["Tidak ada.", ""]
        return r + ["| Channel | Host | Sebab | Gagal beruntun |", "|---|---|---|---|"] + [f"| {nama[u]} | {urllib.parse.urlsplit(u).hostname} | {st[u]['sebab'].replace('|', '/')} | {st[u]['gagal']} |" for u in L] + [""]
    lap = [f"# Laporan link, {now:%Y-%m-%d %H.%M} WIB", "", f"Diperiksa dari: **{ngr}**" + ("" if di_id else " (di luar Indonesia: 403 dan timeout tidak dihitung mati)"), "",
           f"- Link hidup: **{hidup}** dari {len(link)}", f"- Channel yang punya link: **{bisa}** dari {jml}", "",
           *tabel("Baru dinyatakan mati", mati), *tabel("Hidup lagi", pulih), *tabel("Dalam pengawasan, masih ditampilkan", waspada),
           f"## Channel tanpa link ({len(kosong)})", "", ", ".join(kosong) or "Tidak ada.", ""]
    for n, t in (("mikel-tv.m3u", teks), ("mati.m3u", daftar_mati(entri, st, hari)), ("status.json", json.dumps({"diperiksa": now.isoformat(timespec="minutes"), "negara": ngr, "link": st}, ensure_ascii=False, indent=1) + "\n"), ("LAPORAN.md", "\n".join(lap))):
        with open(p(n), "w", encoding="utf-8", newline="\n") as f: f.write(t)
    print(f"SELESAI: {hidup}/{len(link)} link hidup, {len(mati)} baru mati, {len(pulih)} hidup lagi, {len(waspada)} diawasi.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
