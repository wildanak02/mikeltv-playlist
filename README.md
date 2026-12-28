# mikeltv-playlist

Daftar channel, jadwal TV bola, dan APK terbaru aplikasi Mikel TV. Daftarnya hanya berisi alamat siaran di internet, tidak menyimpan video.
Hak siar milik pemiliknya masing-masing. Pemilik siaran yang keberatan bisa membuka Issue, dan link-nya akan dihapus.

| Berkas | Isi | Diubah oleh |
|---|---|---|
| `mikel-tv.m3u` | daftar yang dibaca aplikasi, hanya link yang hidup | `cek_link.py` |
| `mati.m3u` | link yang sedang mati; kembali ke daftar utama saat hidup lagi | `cek_link.py` |
| `sumber.m3u` | semua link, induk. Baris `#EXTMIKEL:slate` di atas URL = siarannya hanya papan "hak siar", masuk daftar mati sampai baris itu dihapus | pemilik, dengan tangan |
| `jadwal.json` | pertandingan bola yang pasti tayang di channel TV | pemantau, minimal dua sumber |
| `aplikasi/` | APK terbaru dan `versi.json`, dibaca tombol Cek update di aplikasi | pemilik, saat rilis |
| `status.json`, `LAPORAN.md` | hasil pemeriksaan terakhir | `cek_link.py` |

```bash
python cek_link.py              # periksa semua link; keluar 3 = hasil tidak dipercaya, tidak ada yang diubah
python cek_jadwal.py            # periksa jadwal.json sebelum commit
python cek_jadwal.py --channel  # daftar id channel yang boleh dipakai
python uji.py                   # tes skrip, tanpa internet
```

Butuh Python 3.9 ke atas, tanpa paket tambahan.
