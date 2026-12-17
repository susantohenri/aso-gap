# Custom Store Listing (CSL) Playbook — Google Play ASO

Playbook ini adalah SOP otomatis untuk AI Agent dalam memproses hasil scraping CSV dari `aso-gap` menjadi daftar **Custom Store Listing (CSL)** Google Play Store yang terfilter, terklaster, dan terurut berdasarkan kualitas serta peluang gap.

---

## Cara Pakai (Untuk User)

Mention file playbook ini ke AI Agent lalu suruh eksekusi, contoh:
> "Eksekusi @CUSTOM_LISTING_STORE_PLAYBOOK.md untuk hasil CSV `hasil_sample_keywords.csv`"

---

## Instruksi Eksekusi untuk AI Agent

Ikuti langkah-langkah berikut secara berurutan. Jangan melompat ke pembuatan output sebelum konteks aplikasi jelas.

### Langkah 1: Validasi Input & Minta Konteks Aplikasi
1. Periksa apakah user sudah menyertakan **file CSV hasil `aso-gap`** (kolom: `seed`, `keyword`, `total_hasil`, `hasil_relevan`, `daftar_app_relevan`). Jika belum, minta path file CSV-nya.
2. **Wajib minta konteks aplikasi** sebelum mulai memfilter. Tanyakan secara singkat:
   - Kirimkan salah satu dari: **URL Google Play Store**, **URL repo GitHub**, atau **copas README / deskripsi fitur utama app**.
   - Target negara/bahasa utama (opsional; jika tidak disebut, deteksi dari bahasa keyword di CSV).
3. Berhenti sejenak dan tunggu jawaban user sebelum lanjut ke Langkah 2.

---

### Langkah 2: Analisis Produk & Batasan Relevansi
Setelah mendapatkan info aplikasi:
1. Rangkum **Core Value & Fitur Utama** aplikasi (maksimal 5 poin).
2. Tentukan **Disqualifier / Negative Keywords** — istilah yang *tidak* relevan dengan fitur app (misalnya fitur yang tidak ada, nama brand kompetitor yang dilarang untuk di-mention langsung, atau niche yang melenceng).

---

### Langkah 3: Filter & Skoring Kualitas Keyword
Proses seluruh baris CSV dari `aso-gap` dengan aturan berikut:

1. **Deduplikasi:** Hapus keyword duplikat (case-insensitive). Jika ada duplikat dengan nilai berbeda, pertahankan yang memiliki `hasil_relevan` terkecil.
2. **Filter Relevansi Ketat:** Buang semua keyword yang tidak bisa dipenuhi oleh fitur asli aplikasi (hindari clickbait/misleading keyword karena berisiko tinggi terkena bounce rate atau kebijakan Google Play).
3. **Urutan Prioritas Kualitas (dari terbaik ke terendah):**
   - **Tier S (Golden Gap):** Sangat relevan + `hasil_relevan = 0` atau `<= 3`. Kompetitor asli hampir tidak ada, meski `total_hasil` tertulis 30 (filler Play Store).
   - **Tier A (Low Competition):** Sangat relevan + `hasil_relevan` 4–10.
   - **Tier B (Moderate / Supporting):** Relevan + `hasil_relevan` 11–20 (bagus untuk variasi long-tail dan pengayaan konteks di Full Description).
   - **Tier C (High Competition):** Relevan + `hasil_relevan > 20` (taruh paling bawah sebagai keyword pendukung).

*Catatan: Di dalam tier yang sama, urutkan berdasarkan `hasil_relevan` terkecil, lalu `total_hasil` terkecil.*

---

### Langkah 4: Pengelompokan ke Custom Store Listing (CSL)
Patuhi batasan Google Play Store:
- **Maksimal 50 Custom Store Listing** per aplikasi.
- **Maksimal 500 keywords** per 1 Custom Store Listing.

Aturan klastering:
1. Kelompokkan keyword yang lolos filter berdasarkan **search intent / sub-niche / fitur spesifik** (bukan sekadar berdasarkan `seed` mentah dari CSV).
   - Contoh: *"Resep Jajanan Modal Kecil"*, *"Kalkulator HPP Otomatis"*, *"Ide Jualan Makanan Viral"*.
2. Gabungkan klaster yang terlalu kecil (< 5 keyword) ke klaster terdekat yang masih satu intent agar kuota 50 CSL tetap hemat dan kuat secara tematik.
3. Jika sebuah klaster melebihi **500 keyword**, pecah menjadi 2 CSL (Part 1 & Part 2) berdasarkan sub-intent atau pisahkan Tier S/A dengan Tier B/C.
4. Untuk setiap CSL, tentukan:
   - **Nama CSL** (deskriptif, mudah dikenali di Play Console).
   - **Intent / Sudut Pandang Copywriting** (1 kalimat fokus utama untuk Title, Short Description, & Screenshots).
   - **Target Jumlah Keyword** (≤ 500).

---

### Langkah 5: Generate File Markdown Output
Buat file Markdown baru di direktori yang sama dengan format nama:
`CSL_KEYWORDS_<nama_app>.md`

Gunakan template output berikut:

```markdown
# Custom Store Listing Plan — <Nama App>

- **Sumber Data:** `<nama_file.csv>`
- **Total Keyword CSV:** <jumlah>
- **Total Keyword Lolos Filter:** <jumlah>
- **Total Keyword Dibuang:** <jumlah>
- **Total CSL Dibuat:** <jumlah> / 50

## Ringkasan Daftar CSL
| No | Nama CSL | Jumlah Keyword | Tier S (0-3) | Tier A (4-10) | Fokus Intent |
|---|---|---|---|---|---|
| 1 | ... | ... | ... | ... | ... |

---

## CSL 1: <Nama CSL>
- **Fokus Intent:** <1 kalimat sudut pandang listing>
- **Total Keyword:** <jumlah> / 500
- **Rekomendasi Keyword Utama (Title/Short Desc):** `<top 3 keyword Tier S/A>`

### Tabel Analisis Kualitas (Urut Terbaik)
| Keyword | Tier | Hasil Relevan | Total Hasil | Seed Asal |
|---|---|---|---|---|
| ... | S | 0 | 30 | ... |

### Siap Copas (Dipisahkan Koma)
```text
keyword 1, keyword 2, keyword 3, ...
