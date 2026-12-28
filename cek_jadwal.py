#!/usr/bin/env python3
"""Periksa jadwal.json sebelum di-commit. Keluar 0 = sah, 1 = ada kesalahan (jangan commit).

Channel yang boleh dipakai: jalankan `python cek_jadwal.py --channel`.
"""
import json, os, re, sys
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit

SINI = os.path.dirname(os.path.abspath(__file__))
# Channel bawaan APK yang tidak ada di sumber.m3u karena belum punya link.
TAMBAHAN = {"sctv": "SCTV", "antv": "ANTV", "mnctv": "MNCTV", "gtv": "GTV", "inews": "iNews"}


def channel():
    t = open(os.path.join(SINI, "sumber.m3u"), encoding="utf-8").read()
    return {**TAMBAHAN, **{m[1]: m[2].strip() for m in re.finditer(r'tvg-id="([a-z0-9]+)".*,(.+)', t)}}


def periksa(j, now, ch):
    if not isinstance(j, dict) or j.get("format") != 1 or not isinstance(j.get("matches"), list): return ["harus berisi format: 1 dan daftar matches"]
    salah, ada = [], set()
    try:
        if abs(datetime.fromisoformat(j["updated"]) - now) > timedelta(days=1): salah.append("updated harus waktu sekarang")
    except (KeyError, TypeError, ValueError): salah.append("updated harus seperti 2026-12-28T11:30+07:00")
    if len(j["matches"]) > 200: salah.append("lebih dari 200 pertandingan")
    for n, m in enumerate(j["matches"], 1):
        s = lambda k: m.get(k).strip() if isinstance(m.get(k), str) else ""
        p = f"#{n} {s('home')} vs {s('away')}: "
        for k in ("home", "away", "league"):
            if not 2 <= len(s(k)) <= 40: salah.append(p + f"{k} kosong atau lebih dari 40 huruf")
        if s("home").lower() == s("away").lower(): salah.append(p + "home sama dengan away")
        try:
            t = datetime.fromisoformat(s("start"))
            if t.utcoffset() is None: raise ValueError
            if not now - timedelta(hours=12) <= t <= now + timedelta(days=10): salah.append(p + "di luar rentang 12 jam lalu sampai 10 hari lagi")
        except ValueError: salah.append(p + "start harus berzona, seperti 2026-12-28T19:00+07:00")
        if s("channel") not in ch: salah.append(p + f"channel '{s('channel')}' tidak dikenal")
        L = m.get("sources"); L = L if isinstance(L, list) else []
        situs = {(urlsplit(u).hostname or "").removeprefix("www.") for u in L if isinstance(u, str) and u.startswith("https://")}
        if len(situs - {""}) < 2: salah.append(p + "butuh sources dari 2 situs berbeda")
        kunci = (s("start")[:10], s("home").lower(), s("away").lower())
        if kunci in ada: salah.append(p + "ganda")
        ada.add(kunci)
    return salah


if __name__ == "__main__":
    if "--channel" in sys.argv:
        print("\n".join(f"{i}\t{n}" for i, n in channel().items())); sys.exit()
    try: j = json.load(open(os.path.join(SINI, "jadwal.json"), encoding="utf-8"))
    except (OSError, ValueError) as e: print("SALAH: jadwal.json tidak bisa dibaca:", e); sys.exit(1)
    salah = periksa(j, datetime.now(timezone.utc), channel())
    print("\n".join("SALAH: " + x for x in salah) or f"SAH: {len(j['matches'])} pertandingan")
    sys.exit(bool(salah))
