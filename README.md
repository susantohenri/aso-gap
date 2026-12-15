# aso-gap

Tool untuk mencari **celah kata kunci (keyword gap)** dan membedah **relevansi kompetitor asli** di Google Play Store.

Cara kerjanya:

1. Mengambil *search suggestions* organik langsung dari kolom pencarian Play Store web via Playwright menggunakan teknik ekspansi alfabet (`seed`, `seed a`, `seed b`, ... `seed z`).
2. Menangkap variasi kata kunci alami pengguna (termasuk permutasi kata / inversi kata seperti *"zombie fortnite 4"* dari query *"fortnite"*).
3. Memeriksa hasil pencarian Play Store via `google-play-scraper` dan melakukan **analisis relevansi pintar**: memisahkan kompetitor nyata dari aplikasi *filler* algoritma Play Store (seperti Uber/Teams/Paramount+ yang sering disodorkan Google saat hasil asli sedikit).
4. Menyimpan semua hasil ke **satu file CSV per eksekusi**, diurutkan dari keyword dengan jumlah hasil paling sedikit (diurutkan total saat run selesai).

## Fitur Utama

- **Relevance & True Competition Filter**: Membedakan antara aplikasi yang benar-benar relevan (berdasarkan Title, App ID, dan Snippet) dengan aplikasi *filler* algoritma Play Store.
- **Daftar Seluruh Kompetitor Relevan**: Semua aplikasi relevan dicatat lengkap (Judul & Package ID) di kolom CSV.
- **Satu File CSV per Eksekusi**: Semua hasil ada di satu file, diurutkan dari jumlah hasil relevan paling sedikit (lalu total hasil paling sedikit) saat run selesai. Nama file otomatis mengikuti *seed* (`hasil_<seed>.csv`) atau nama file keyword (`hasil_<namafile>.csv`).
- **Mode Banyak Keyword (`--file`)**: Jalankan banyak keyword sekaligus dari file teks (satu keyword per baris). Semua hasilnya masuk ke satu CSV yang sama.
- **Otomatis Fresh Start & Fitur `--resume`**: Setiap kali menjalankan kata kunci baru, script otomatis mulai bersih (*fresh*). Jika proses terhenti di tengah jalan, cukup tambahkan argumen `--resume` untuk melanjutkan tanpa mengulang pengumpulan suggestion (memakai cache) dan tanpa mengulang pemeriksaan keyword yang sudah tersimpan.
- **Penyimpanan Bertahap**: Hasil pemeriksaan ditulis ke CSV segera setelah setiap keyword selesai (dalam urutan proses), dan checkpoint posisi disimpan di `.aso_cache/` setelah setiap keyword. CSV diurutkan total saat run selesai; selama berjalan baris terakhir = keyword terakhir yang selesai. Penulisan memakai file sementara lalu diganti secara atomik, jadi file tidak setengah tertulis saat proses berhenti mendadak.
- **Real Play Store Suggestions**: Saran diambil langsung dari antarmuka Play Store web via Playwright secara dinamis.
- **Target Global & Regional**: Default ke pasar global Play Store (`en-us`), dan mudah diarahkan ke negara/bahasa lain via argumen `--hl` dan `--gl`.
- **Mode Tes Cepat (`--test`)**: Memverifikasi alur Playwright, scraper, dan filter relevansi dalam hitungan detik untuk 1 query.

## Kebutuhan

- Python 3.9+
- Koneksi internet
- Browser Chromium untuk Playwright

## Setup (Windows 11)

Buka terminal di folder repo ini (klik kanan di folder, **Open in Terminal**), lalu:

```powershell
# 1. Buat virtual environment
python -m venv venv

# 2. Aktifkan
venv\Scripts\activate

# 3. Install dependency
pip install -r requirements.txt

# 4. Install Chromium browser untuk Playwright
playwright install chromium
```

Kalau muncul error *execution policy* saat aktivasi di PowerShell, jalankan sekali:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

lalu ulangi langkah 2.

### Setup di macOS / Linux

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
playwright install chromium
```

## Cara Pakai

Jalankan langsung melalui command line dengan menyertakan kata kunci utama (*seed*):

```powershell
# Contoh pencarian pasar Global (default: en-us)
python scrape.py "photo editor"

# Contoh pencarian pasar Indonesia
python scrape.py "editor foto" --hl id --gl id

# Contoh dengan kata tambahan
python scrape.py "fitness tracker" --extra "app"

# Banyak keyword sekaligus dari file teks
python scrape.py --file sample_keywords.txt

# Banyak keyword untuk pasar Indonesia
python scrape.py --file sample_keywords.txt --hl id --gl id

# Melanjutkan scraping sebelumnya yang sempat terhenti
python scrape.py "photo editor" --resume

# Melanjutkan batch dari file teks
python scrape.py --file sample_keywords.txt --resume
```

### Mode Banyak Keyword dari File Teks (`--file`)

Isi file teks dengan satu keyword per baris. Baris kosong dan baris berawalan `#` diabaikan. Contoh sudah tersedia di [`sample_keywords.txt`](sample_keywords.txt):

```text
# Contoh file keyword untuk ASO-GAP
photo editor
fitness tracker
budget planner
```

Jalankan dengan:

```powershell
python scrape.py --file sample_keywords.txt
```

- Setiap keyword di file diperlakukan seperti *seed*, jadi tetap memakai ekspansi alfabet (27 query per keyword).
- Semua hasil dari semua keyword masuk ke **satu CSV** bernama `hasil_<namafile>.csv` (contoh: `hasil_sample_keywords.csv`).
- Kolom `seed` menandai keyword mana yang menghasilkan baris tersebut.
- Opsi `--file` tidak bisa dipakai bersamaan dengan keyword langsung. Jika perlu nama file lain, pakai `--prefix`.

### Opsi CLI

| Argumen / Opsi | Keterangan | Default | Contoh |
|---|---|---|---|
| `seed` *(wajib jika tanpa `--file`)* | Kata kunci utama / niche yang dicari | - | `"photo editor"` |
| `--file` | File teks berisi banyak keyword (satu per baris) | - | `--file sample_keywords.txt` |
| `--extra` | Kata tambahan pada query (berlaku untuk semua seed) | `""` | `--extra "app"` |
| `--hl` | Bahasa Play Store (*Host Language*, ISO 639-1) | `"en"` | `--hl id` |
| `--gl` | Negara katalog Play Store (*Geolocation*, ISO 3166-1) | `"us"` | `--gl id` |
| `--resume` | Lanjutkan dari CSV **dan** cache suggestion yang sudah ada | `False` | `--resume` |
| `--prefix` | Nama file CSV kustom | `hasil_<seed>` / `hasil_<namafile>` | `--prefix "riset_game.csv"` |
| `--headful` | Tampilkan jendela browser saat scraping | `False` (headless) | `--headful` |
| `--test` | Tes cepat 1 query tanpa scraping 27 query | `False` | `--test` |

### Referensi Kode Bahasa (`--hl`) & Negara (`--gl`) Berdasarkan eCPM AdMob

Urutan tier target pasar monetisasi AdMob dari eCPM tertinggi hingga terendah.

> [!WARNING]
> **Penting:**
> - `--hl` (*Host Language*): Kode bahasa 2 huruf (ISO 639-1).
> - `--gl` (*Geolocation*): Kode negara 2 huruf (ISO 3166-1 alpha-2).
> - Jangan tertukar! Contoh kasus Malaysia: gunakan `--hl ms --gl my`. Jika menggunakan `--hl my`, Google Play akan dibuka dalam bahasa Burma/Myanmar.

#### Tier 1 (eCPM Tertinggi / High-Yield)
Negara dengan lelang iklan tertinggi (estimasi US\$15 – US\$40+ pada interstitial & rewarded ads).

| Negara | Kode Negara (`--gl`) | Bahasa Utama | Kode Bahasa (`--hl`) | Contoh Perintah |
|---|---|---|---|---|
| Amerika Serikat | `us` | English | `en` | `python scrape.py "keyword" --hl en --gl us` |
| Australia | `au` | English | `en` | `python scrape.py "keyword" --hl en --gl au` |
| Kanada | `ca` | English / French | `en` / `fr` | `python scrape.py "keyword" --hl en --gl ca` |
| Inggris Raya (UK) | `gb` | English | `en` | `python scrape.py "keyword" --hl en --gl gb` |
| Swiss | `ch` | German / French | `de` / `fr` | `python scrape.py "keyword" --hl de --gl ch` |
| Jerman | `de` | German | `de` | `python scrape.py "keyword" --hl de --gl de` |
| Norwegia | `no` | Norwegian | `no` | `python scrape.py "keyword" --hl no --gl no` |
| Swedia | `se` | Swedish | `sv` | `python scrape.py "keyword" --hl sv --gl se` |
| Denmark | `dk` | Danish | `da` | `python scrape.py "keyword" --hl da --gl dk` |
| Belanda | `nl` | Dutch | `nl` | `python scrape.py "keyword" --hl nl --gl nl` |
| Selandia Baru | `nz` | English | `en` | `python scrape.py "keyword" --hl en --gl nz` |
| Jepang | `jp` | Japanese | `ja` | `python scrape.py "keyword" --hl ja --gl jp` |
| Korea Selatan | `kr` | Korean | `ko` | `python scrape.py "keyword" --hl ko --gl kr` |
| Singapura | `sg` | English / Chinese | `en` / `zh` | `python scrape.py "keyword" --hl en --gl sg` |
| Prancis | `fr` | French | `fr` | `python scrape.py "keyword" --hl fr --gl fr` |
| Austria | `at` | German | `de` | `python scrape.py "keyword" --hl de --gl at` |
| Belgia | `be` | Dutch / French | `nl` / `fr` | `python scrape.py "keyword" --hl nl --gl be` |
| Finlandia | `fi` | Finnish | `fi` | `python scrape.py "keyword" --hl fi --gl fi` |
| Irlandia | `ie` | English | `en` | `python scrape.py "keyword" --hl en --gl ie` |
| Uni Emirat Arab | `ae` | Arabic / English | `ar` / `en` | `python scrape.py "keyword" --hl ar --gl ae` |
| Arab Saudi | `sa` | Arabic | `ar` | `python scrape.py "keyword" --hl ar --gl sa` |

#### Tier 2 (eCPM Menengah / Medium-Yield)
Pasar dengan eCPM stabil (estimasi US\$5 – US\$15) dan volume pengguna menengah-keatas.

| Negara | Kode Negara (`--gl`) | Bahasa Utama | Kode Bahasa (`--hl`) | Contoh Perintah |
|---|---|---|---|---|
| Italia | `it` | Italian | `it` | `python scrape.py "keyword" --hl it --gl it` |
| Spanyol | `es` | Spanish | `es` | `python scrape.py "keyword" --hl es --gl es` |
| Taiwan | `tw` | Chinese (Tradisional) | `zh` | `python scrape.py "keyword" --hl zh --gl tw` |
| Hong Kong | `hk` | Chinese / English | `zh` / `en` | `python scrape.py "keyword" --hl zh --gl hk` |
| Israel | `il` | Hebrew | `iw` / `he` | `python scrape.py "keyword" --hl iw --gl il` |
| Polandia | `pl` | Polish | `pl` | `python scrape.py "keyword" --hl pl --gl pl` |
| Portugal | `pt` | Portuguese | `pt` | `python scrape.py "keyword" --hl pt --gl pt` |
| Ceko | `cz` | Czech | `cs` | `python scrape.py "keyword" --hl cs --gl cz` |
| Yunani | `gr` | Greek | `el` | `python scrape.py "keyword" --hl el --gl gr` |
| Afrika Selatan | `za` | English | `en` | `python scrape.py "keyword" --hl en --gl za` |
| Malaysia | `my` | Melayu / English | `ms` / `en` | `python scrape.py "keyword" --hl ms --gl my` |
| Thailand | `th` | Thai | `th` | `python scrape.py "keyword" --hl th --gl th` |
| Meksiko | `mx` | Spanish | `es` | `python scrape.py "keyword" --hl es --gl mx` |
| Chili | `cl` | Spanish | `es` | `python scrape.py "keyword" --hl es --gl cl` |
| Brasil | `br` | Portuguese | `pt` | `python scrape.py "keyword" --hl pt --gl br` |

#### Tier 3 (Volume Tinggi / eCPM Rendah)
Pasar dengan unduhan & impresi sangat masif, tetapi eCPM relatif rendah (estimasi US\$0.50 – US\$4).

| Negara | Kode Negara (`--gl`) | Bahasa Utama | Kode Bahasa (`--hl`) | Contoh Perintah |
|---|---|---|---|---|
| Indonesia | `id` | Indonesian | `id` | `python scrape.py "keyword" --hl id --gl id` |
| Filipina | `ph` | English / Tagalog | `en` / `tl` | `python scrape.py "keyword" --hl en --gl ph` |
| Vietnam | `vn` | Vietnamese | `vi` | `python scrape.py "keyword" --hl vi --gl vn` |
| Turki | `tr` | Turkish | `tr` | `python scrape.py "keyword" --hl tr --gl tr` |
| Kolombia | `co` | Spanish | `es` | `python scrape.py "keyword" --hl es --gl co` |
| Argentina | `ar` | Spanish | `es` | `python scrape.py "keyword" --hl es --gl ar` |
| Mesir | `eg` | Arabic | `ar` | `python scrape.py "keyword" --hl ar --gl eg` |
| India | `in` | Hindi / English | `hi` / `en` | `python scrape.py "keyword" --hl en --gl in` |
| Pakistan | `pk` | Urdu / English | `ur` / `en` | `python scrape.py "keyword" --hl en --gl pk` |
| Nigeria | `ng` | English | `en` | `python scrape.py "keyword" --hl en --gl ng` |
| Bangladesh | `bd` | Bengali | `bn` | `python scrape.py "keyword" --hl bn --gl bd` |

### Melanjutkan Proses yang Terhenti (`--resume`)

Proses bisa berhenti karena koneksi, Ctrl+C, atau komputer dimatikan. Tambahkan `--resume` untuk melanjutkan:

```powershell
python scrape.py "photo editor" --resume
python scrape.py --file sample_keywords.txt --resume
```

Titik lanjut disimpan di checkpoint `.aso_cache/checkpoint_<hash>.json` yang mengikat konfigurasi, nama CSV, dan daftar keyword. Setelah setiap keyword: CSV ditulis (urutan proses), lalu checkpoint diperbarui ke posisi berikutnya. Saat `--resume`, script membaca checkpoint dan mulai dari seed/keyword setelah keyword terakhir yang tersimpan; kunci yang sudah ada di CSV tetap dilewati. Jadi kalau proses berhenti saat "bawang" belum selesai, `--resume` mulai dari "bawang", bukan mengulang seednya dari awal.

Yang dilewati saat `--resume`:

- **Pengumpulan suggestion** untuk seed yang sudah ada di cache dan sudah melewati titik lanjut. Hasilnya dibaca dari cache, jadi browser Playwright tidak dibuka untuk seed itu.
- **Pemeriksaan keyword** yang pasangan `(seed, keyword)`-nya sudah ada di CSV.

Yang tetap dikerjakan:

- Seed yang pengumpulan suggestion-nya belum selesai (atau tidak ada di cache) dikumpulkan ulang; kalau hasilnya 0 suggestion, seed itu dikesampingkan dan lanjut ke seed berikutnya.
- Keyword yang belum ada di CSV tetap diperiksa, lalu CSV langsung ditulis ulang (urutan proses) dan checkpoint diperbarui setelah keyword itu selesai.
- Hasil CSV lama, hasil baru, dan suggestion dari cache digabung tanpa menggandakan pasangan `(seed, keyword)`.
- Kalau run sudah terlanjur selesai tapi cache dapat keyword baru, keyword tambahan itu tetap diproses.

Kalau checkpoint hilang/rusak, daftar keyword berubah, atau CSV lebih pendek dari checkpoint, script tidak menyimpang: fallback mulai dari awal, tetapi kunci yang sudah ada di CSV tetap dilewati (tidak ada duplikat). Jadi resume tetap aman, hanya bisa melakukan ulang pengambilan suggestion untuk seed awal.

Cache hanya dipakai jika konfigurasinya sama. Konfigurasi yang membedakan cache: `--hl`, `--gl`, `--extra`, jenis sumber seed (seed langsung atau `--file` beserta path file-nya), dan nama seed itu sendiri. Cache dengan konfigurasi berbeda diabaikan dengan pesan peringatan, tidak dipakai diam-diam.

Tanpa `--resume`, script selalu mulai bersih: CSV lama ditimpa dan cache lama tidak dipakai. Hanya file CSV serta cache milik konfigurasi itu yang disentuh. Script memberi tahu saat cache lama akan diganti.

Menekan Ctrl+C tidak menampilkan traceback. Script menyimpan hasil yang sudah ada, lalu menampilkan ringkasan progres dan perintah lanjutan yang sudah memuat `--resume`.

> [!TIP]
> Jika proses terhenti di tengah pengumpulan suggestion, jangan jalankan ulang tanpa `--resume`. Run baru akan mengganti cache setelah seed pertama selesai. Pakai `--resume` agar seed yang sudah selesai tidak diambil ulang.

## Tes Cepat (`--test`)

Untuk mengecek apakah koneksi Playwright, scraper, dan analisis relevansi berfungsi normal:

```powershell
python scrape.py "fortnite zero hour" --test
```

Contoh output:
```text
Memeriksa relevansi & jumlah aplikasi untuk: 'fortnite zero hour'...
Hasil: 1 aplikasi relevan dari total 30 aplikasi terdeteksi.
Aplikasi relevan (1):
  * Fortnite (com.epicgames.fortnite)

Tes berhasil! Alur Playwright dan analisis relevansi bekerja normal.
```

## Output CSV

Setiap eksekusi menghasilkan **satu file CSV saja**, berisi semua hasil yang diperiksa.

- Mode keyword tunggal: `hasil_<seed>.csv` (contoh: `hasil_photo_editor.csv`).
- Mode `--file`: `hasil_<namafile>.csv` (contoh: `hasil_sample_keywords.csv`).
- Nama lain bisa dipakai dengan `--prefix`.

**Selama run berjalan**, CSV disimpan dalam **urutan proses**: baris terakhir adalah keyword terakhir yang selesai, sehingga `--resume` bisa mulai tepat setelahnya. **Saat run selesai**, seluruh isi diurutkan dari yang paling sedikit: `hasil_relevan` paling kecil lebih dulu, lalu `total_hasil` paling kecil, lalu nama keyword (A-Z). Keyword yang gagal diperiksa diletakkan di akhir. Jadi file yang dibaca saat run masih berjalan mungkin belum terurut; hasil final selalu terurut.

File CSV ditulis ulang secara atomik setiap kali satu keyword selesai diperiksa. Selama berjalan, isinya seluruh hasil yang sudah ada dalam urutan proses (lama + baru); saat selesai, diurutkan. Jika proses berhenti, hasil yang sudah selesai tetap ada di file dan posisi lanjutnya ada di checkpoint.

Setiap file CSV memiliki 5 kolom:
1. `seed`: Keyword sumber (berguna saat memakai `--file`).
2. `keyword`: Kata kunci saran Play Store.
3. `total_hasil`: Jumlah total aplikasi yang dimuat Play Store (termasuk rekomendasi filler).
4. `hasil_relevan`: Jumlah aplikasi yang benar-benar relevan dengan query.
5. `daftar_app_relevan`: Daftar lengkap semua judul dan Package ID aplikasi relevan (dipisahkan tanda `|`).

Baris dengan `hasil_relevan = 0` adalah potensi gap tanpa kompetitor relevan sama sekali.

CSV format lama yang hanya punya 4 kolom (tanpa kolom `seed`) masih bisa dibaca saat `--resume`. Baris seperti itu dianggap memiliki `seed = keyword`, lalu ikut ditulis ulang dengan 5 kolom.

### Cache Suggestion

Cache suggestion disimpan di folder `.aso_cache/` pada direktori kerja (folder yang sama dengan file CSV). Nama filenya memuat konfigurasi dan sidik jari konfigurasi, contoh:

```text
.aso_cache/suggestions_en_us_seed_1a2b3c4d5e6f7a8b.json
```

Isi file adalah JSON dengan `version`, `config` (`hl`, `gl`, `extra`, sumber seed), dan `seeds` (daftar suggestion per seed). Cache disimpan setelah setiap seed selesai dikumpulkan, jadi seed yang sudah selesai tidak hilang saat proses berhenti.

File cache yang hilang, kosong, rusak, atau dibuat dengan konfigurasi/versi lain diabaikan dengan pesan peringatan. Hasilnya: tahap suggestion dijalankan ulang, dan proses tetap berjalan. Folder `.aso_cache/` sudah masuk `.gitignore`.

Checkpoint resume disimpan di `.aso_cache/checkpoint_<hash>.json` (berikut dengan nama file CSV dan konfigurasi). Isinya posisi next seed/keyword, jumlah baris CSV, dan sidik jari daftar keyword. Menghapus checkpoint membuat `--resume` fallback ke awal dengan tetap melewati kunci yang sudah ada di CSV.

## Tips Riset ASO

- **Waspada Angka 30**: Google Play sering menampilkan 30 hasil meskipun query sangat sepi, karena mengisi slot dengan aplikasi populer (Uber, Paramount+, Teams, dsb). Selalu jadikan kolom `hasil_relevan` sebagai acuan kompetisi sebenarnya.
- **Perhatikan Variasi Natural**: Autocomplete Play Store sering memunculkan variasi query inversi (seperti `"zombie fortnite 4"` dari input `"fortnite z"`). Ini menandakan query tersebut memiliki riwayat pencarian nyata dari user.
- **Jeda Otomatis**: Script sudah dilengkapi jeda acak alami (1.5–3.5 detik) antar query untuk menjaga kestabilan dan meminimalisir pembatasan dari Play Store.

## Tes

Tes alur resume memakai `unittest` bawaan Python (tanpa dependency baru). Jalankan:

```powershell
python -m unittest discover -s tests -v
```

## Lisensi & Disclaimer

Proyek ini memakai halaman web publik Google Play Store yang tidak memiliki API publik resmi. Gunakan dengan wajar, patuhi ketentuan layanan Google, dan jangan dipakai untuk scraping dalam skala berlebihan.
