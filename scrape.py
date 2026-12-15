import argparse
import csv
import hashlib
import io
import json
import os
import random
import re
import string
import sys
import tempfile
import time
from typing import Dict, List, Set, Tuple

# Pastikan output terminal di Windows mendukung UTF-8
if sys.platform.startswith("win"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

import google_play_scraper as gps
from google_play_scraper.exceptions import NotFoundError
from playwright.sync_api import sync_playwright

MIN_DELAY = 1.5  # Jeda minimal antar query Playwright (detik)
MAX_DELAY = 3.5  # Jeda maksimal antar query Playwright (detik)
MAX_RETRIES = 2  # Batas percobaan ulang jika dropdown gagal muncul

CSV_HEADER = ["seed", "keyword", "total_hasil", "hasil_relevan", "daftar_app_relevan"]

CACHE_VERSION = 1  # Versi format file cache suggestion
CACHE_DIR = ".aso_cache"  # Folder cache suggestion (relatif ke direktori kerja)

STOP_WORDS = {
    # English
    "a", "an", "the", "and", "or", "for", "of", "in", "on", "at", "to", "with",
    "by", "from", "is", "it", "as", "be", "this", "that", "app", "apps", "free",
    "new", "best", "pro", "online", "game", "games",
    # Indonesian
    "dan", "di", "ke", "dari", "untuk", "yang", "pada", "dengan", "atau", "ini",
    "itu", "aplikasi", "gratis", "terbaru", "terbaik", "cara"
}


def get_clean_tokens(text: str) -> List[str]:
    """Mengambil token/kata bersih tanpa tanda baca dan stop words umum."""
    words = re.findall(r"[a-zA-Z0-9]+", text.lower())
    meaningful = [w for w in words if w not in STOP_WORDS and len(w) > 1]
    return meaningful if meaningful else words


def is_app_relevant(query: str, app: dict) -> bool:
    """
    Menilai apakah aplikasi relevan dengan query pencarian (bukan filler rekomendasi algoritma).
    Menggunakan kombinasi exact match, token overlap di Judul/AppId, dan snippet deskripsi.
    """
    query_clean = query.lower().strip()
    q_tokens = get_clean_tokens(query)
    if not q_tokens:
        return True

    title = (app.get("title") or "").lower()
    app_id = (app.get("appId") or "").lower()
    desc = (app.get("description") or "").lower()

    # 1. Exact phrase match di title, appId, atau deskripsi
    if query_clean in title or query_clean in app_id or query_clean in desc:
        return True

    # 2. Token matching di Title / App ID (sinyal ASO terkuat)
    title_matches = [t for t in q_tokens if t in title or t in app_id]

    # Jika query hanya 1 kata utama: wajib ada di title atau app_id
    if len(q_tokens) == 1:
        return len(title_matches) >= 1

    # Jika query multi-kata:
    # Setidaknya 50% kata query muncul di title/app_id
    ratio_title = len(title_matches) / len(q_tokens)
    if ratio_title >= 0.5:
        return True

    # Atau minimal 1 kata di title/app_id DAN kata lainnya tersebar di deskripsi (>= 60% token cover)
    if len(title_matches) >= 1:
        desc_matches = [t for t in q_tokens if t in desc]
        all_matched = set(title_matches + desc_matches)
        if (len(all_matched) / len(q_tokens)) >= 0.6:
            return True

    return False


def get_queries(seed: str, extra: str = "") -> List[str]:
    """Menghasilkan query alphabet expansion (seed + seed a..z)."""
    base = f"{seed} {extra}".strip() if extra else seed.strip()
    queries = [base]
    for ch in string.ascii_lowercase:
        queries.append(f"{base} {ch}")
    return queries


def extract_suggestions_from_page(page) -> List[str]:
    """Mengekstrak teks suggestion dari dropdown Play Store."""
    options = page.query_selector_all('[role="listbox"] [role="option"]')
    if not options:
        options = page.query_selector_all('[role="option"]')

    suggestions = []
    for opt in options:
        try:
            if not opt.is_visible():
                continue
            raw_text = opt.inner_text().strip()
            lines = [line.strip() for line in raw_text.split("\n") if line.strip()]
            # Buang teks icon ligature font (biasanya 'search')
            clean_lines = [line for line in lines if line.lower() != "search"]
            text = " ".join(clean_lines).strip()
            if text and text not in suggestions:
                suggestions.append(text)
        except Exception:
            continue
    return suggestions


def fetch_query_suggestions(page, input_locator, query: str, max_retries: int = MAX_RETRIES) -> List[str]:
    """Mengambil suggestion untuk satu query dengan retry dan timeout."""
    for attempt in range(max_retries + 1):
        try:
            input_locator.click(timeout=5000)
            input_locator.fill("")
            page.wait_for_timeout(200)
            input_locator.type(query, delay=40)

            # Tunggu opsi dropdown muncul
            try:
                page.wait_for_selector('[role="listbox"] [role="option"]', state="visible", timeout=3000)
            except Exception:
                pass

            suggs = extract_suggestions_from_page(page)
            if suggs:
                return suggs

            if attempt < max_retries:
                time.sleep(1.0)
        except Exception as e:
            if attempt < max_retries:
                time.sleep(1.0)
            else:
                print(f"  [Warning] Gagal mengambil suggestion '{query}': {e}")

    return []


def collect_playstore_suggestions(queries: List[str], hl: str = "en", gl: str = "us", headless: bool = True) -> List[str]:
    """Mengumpulkan suggestion dari Play Store memakai satu instance browser Playwright."""
    print(f"\n[1/2] Membuka Playwright browser (headless={headless})...")
    all_suggestions: List[str] = []
    seen: Set[str] = set()

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=headless)
        locale_str = f"{hl}-{gl.upper()}" if gl else hl
        context = browser.new_context(
            viewport={"width": 1280, "height": 800},
            locale=locale_str,
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
        )
        page = context.new_page()

        try:
            target_url = f"https://play.google.com/store/apps?hl={hl}" + (f"&gl={gl}" if gl else "")
            print(f"      Navigasi ke {target_url} (target: {locale_str})...")
            page.goto(target_url, wait_until="networkidle", timeout=30000)

            # Temukan tombol pencarian dan input
            search_btn = page.query_selector('button:has-text("search"), button[aria-label*="Search" i], button[aria-label*="Telusuri" i], button[aria-label*="Cari" i], [aria-label*="search" i]')
            if search_btn and search_btn.is_visible():
                search_btn.click()
                page.wait_for_timeout(500)

            input_locator = page.locator('input[type="text"]').first
            input_locator.wait_for(state="visible", timeout=10000)

            total_queries = len(queries)
            print(f"      Menjalankan {total_queries} query ekspansi alfabet...")

            for idx, q in enumerate(queries, 1):
                suggs = fetch_query_suggestions(page, input_locator, q)
                new_count = 0
                for s in suggs:
                    if s not in seen:
                        seen.add(s)
                        all_suggestions.append(s)
                        new_count += 1

                print(f"  [{idx}/{total_queries}] Query: '{q}' -> {len(suggs)} saran (+{new_count} baru)")

                # Jeda acak antar query
                if idx < total_queries:
                    delay = random.uniform(MIN_DELAY, MAX_DELAY)
                    time.sleep(delay)
        finally:
            try:
                browser.close()
            except Exception:
                pass

    print(f"[1/2] Pengumpulan suggestion selesai. Total keyword unik: {len(all_suggestions)}\n")
    return all_suggestions


def check_keyword_competition(keyword: str, hl: str = "en", gl: str = "us", max_retries: int = MAX_RETRIES) -> Tuple[int, int, List[str]]:
    """
    Mengecek jumlah total aplikasi dan jumlah aplikasi yang relevan di Play Store.
    Mengembalikan: (total_hasil, hasil_relevan, daftar_app_relevan)
    """
    for attempt in range(max_retries + 1):
        try:
            kwargs = {"lang": hl}
            if gl:
                kwargs["country"] = gl
            results = gps.search(keyword, **kwargs)
            if not results:
                return 0, 0, []

            relevant_apps = []
            for app in results:
                if is_app_relevant(keyword, app):
                    title = (app.get("title") or "").strip()
                    app_id = (app.get("appId") or "").strip()
                    relevant_apps.append(f"{title} ({app_id})" if app_id else title)

            return len(results), len(relevant_apps), relevant_apps

        except (NotFoundError, TypeError, IndexError):
            # Dataset kosong (0 hasil) pada google-play-scraper
            return 0, 0, []
        except Exception as e:
            if attempt < max_retries:
                time.sleep(1.0)
            else:
                print(f"  [Error] Gagal cek hasil untuk '{keyword}': {e}")
                return -1, -1, []
    return -1, -1, []


def get_csv_filename(seeds: List[Tuple[str, str]], prefix: str = "", source_file: str = "") -> str:
    """Menghasilkan satu nama file CSV untuk satu eksekusi."""
    if prefix:
        base = prefix
    elif source_file:
        stem = os.path.splitext(os.path.basename(source_file))[0]
        slug = re.sub(r"[^a-zA-Z0-9]+", "_", stem.lower()).strip("_")
        base = f"hasil_{slug}" if slug else "hasil_batch"
    else:
        seed, extra = seeds[0]
        full_seed = f"{seed}_{extra}".strip("_") if extra else seed.strip()
        slug = re.sub(r"[^a-zA-Z0-9]+", "_", full_seed.lower()).strip("_")
        base = f"hasil_{slug}" if slug else "hasil"

    if not base.lower().endswith(".csv"):
        base += ".csv"
    return base


def read_seeds_from_file(path: str) -> List[str]:
    """Membaca daftar seed dari file teks (satu keyword per baris, '#' untuk komentar)."""
    seeds: List[str] = []
    with open(path, mode="r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if line not in seeds:
                seeds.append(line)
    return seeds


def to_int(value, default: int = -1) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def sort_results(rows: List[List]) -> List[List]:
    """Urutkan baris dari hasil yang paling sedikit (relevan, lalu total hasil)."""
    def key(row: List):
        rel = to_int(row[3])
        tot = to_int(row[2])
        rel = rel if rel >= 0 else 10 ** 9
        tot = tot if tot >= 0 else 10 ** 9
        return (rel, tot, str(row[1]).lower())

    return sorted(rows, key=key)


def atomic_write_text(path: str, text: str):
    """Tulis teks ke file sementara di folder yang sama, lalu ganti target secara atomik."""
    directory = os.path.dirname(os.path.abspath(path)) or "."
    os.makedirs(directory, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(prefix=".tmp_", dir=directory)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, path)
    except BaseException:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise


def load_existing_results(filename: str) -> Dict[Tuple[str, str], List]:
    """Membaca file CSV untuk mendukung resume jika sebelumnya terhenti."""
    results: Dict[Tuple[str, str], List] = {}
    if not os.path.exists(filename):
        return results
    try:
        with open(filename, mode="r", encoding="utf-8", newline="") as f:
            reader = csv.reader(f)
            next(reader, None)
            skipped = 0
            for row in reader:
                if row and len(row) >= 5 and row[0].strip() and row[1].strip():
                    results[(row[0].strip(), row[1].strip())] = row[:5]
                elif row and len(row) == 4 and row[0].strip():
                    # Format lama (tanpa kolom seed): anggap seed = keyword
                    results[(row[0].strip(), row[0].strip())] = [row[0].strip()] + row[:4]
                elif any(cell.strip() for cell in row):
                    skipped += 1
            if skipped:
                print(f"[Warning] {skipped} baris CSV tidak valid di {filename} dilewati.")
    except Exception as e:
        print(f"[Warning] Gagal membaca existing CSV: {e}")
    return results


def write_csv(filename: str, rows: List[List], header: List[str] = CSV_HEADER):
    """Menulis ulang satu file CSV berisi seluruh hasil (sudah terurut), secara atomik."""
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer)
    writer.writerow(header)
    writer.writerows(rows)
    atomic_write_text(filename, buffer.getvalue())


def get_cache_config(hl: str, gl: str, extra: str, source_file: str = "") -> dict:
    """Konfigurasi yang memengaruhi hasil suggestion; dipakai sebagai pembeda cache."""
    if source_file:
        source = {"type": "file", "path": os.path.abspath(source_file)}
    else:
        source = {"type": "seed"}
    return {"hl": hl, "gl": gl, "extra": extra, "source": source}


def get_suggestion_cache_path(hl: str, gl: str, extra: str, source_file: str = "") -> str:
    """Nama file cache suggestion yang unik untuk satu konfigurasi."""
    config = get_cache_config(hl, gl, extra, source_file)
    payload = json.dumps(config, sort_keys=True, ensure_ascii=False)
    digest = hashlib.sha1(payload.encode("utf-8")).hexdigest()[:16]
    source_slug = "file" if source_file else "seed"
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", f"{hl}_{gl}_{extra}".lower()).strip("_")
    parts = ["suggestions", slug, source_slug, digest]
    return os.path.join(CACHE_DIR, "_".join(p for p in parts if p) + ".json")


def load_suggestion_cache(path: str, config: dict) -> Dict[str, List[str]]:
    """Memuat cache suggestion per seed. File hilang/kosong/rusak/tidak cocok diabaikan aman."""
    if not os.path.exists(path):
        return {}
    try:
        with open(path, mode="r", encoding="utf-8") as f:
            raw = f.read().strip()
    except OSError as e:
        print(f"[Warning] Cache suggestion tidak bisa dibaca ({path}): {e}. Cache diabaikan.")
        return {}

    if not raw:
        print(f"[Warning] Cache suggestion kosong ({path}). Cache diabaikan.")
        return {}
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as e:
        print(f"[Warning] Cache suggestion rusak ({path}): {e}. Cache diabaikan.")
        return {}
    if not isinstance(data, dict) or not isinstance(data.get("seeds"), dict):
        print(f"[Warning] Struktur cache suggestion tidak dikenal ({path}). Cache diabaikan.")
        return {}
    if data.get("version") != CACHE_VERSION:
        print(
            f"[Warning] Versi cache suggestion tidak cocok (versi file: {data.get('version')}, "
            f"dibutuhkan: {CACHE_VERSION}). Cache diabaikan."
        )
        return {}
    if data.get("config") != config:
        print("[Warning] Cache suggestion dibuat dengan konfigurasi berbeda. Cache diabaikan.")
        return {}

    cached: Dict[str, List[str]] = {}
    for seed, suggestions in data["seeds"].items():
        if not isinstance(seed, str) or not isinstance(suggestions, list):
            continue
        clean: List[str] = []
        for s in suggestions:
            if isinstance(s, str) and s and s not in clean:
                clean.append(s)
        cached[seed] = clean
    return cached


def save_suggestion_cache(path: str, config: dict, seeds_map: Dict[str, List[str]]) -> bool:
    """Simpan cache suggestion secara atomik (dipanggil setelah satu seed selesai)."""
    data = {
        "version": CACHE_VERSION,
        "config": config,
        "seeds": {seed: list(suggs) for seed, suggs in seeds_map.items()},
    }
    try:
        atomic_write_text(path, json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True))
        return True
    except OSError as e:
        print(f"[Warning] Gagal menyimpan cache suggestion ke {path}: {e}")
        return False


def run_test_mode(seed: str, hl: str, gl: str, headless: bool):
    """Mode tes cepat: hanya uji 1 query untuk memverifikasi alur Playwright, Scraper, & Relevansi."""
    print("=" * 60)
    print("ASO-GAP: Mode Tes Cepat (--test)")
    print(f"Seed: '{seed}' | Target: {hl}-{gl} | Headless: {headless}")
    print("=" * 60)

    suggs = collect_playstore_suggestions([seed], hl=hl, gl=gl, headless=headless)
    if not suggs:
        print("[Status: GAGAL] Tidak ada suggestion yang ditemukan.")
        sys.exit(1)

    print(f"[Status: OK] Ditemukan {len(suggs)} saran Play Store:")
    for idx, s in enumerate(suggs, 1):
        print(f"  {idx}. {s}")

    first_kw = suggs[0]
    print(f"\nMemeriksa relevansi & jumlah aplikasi untuk: '{first_kw}'...")
    total_count, rel_count, rel_apps = check_keyword_competition(first_kw, hl=hl, gl=gl)
    print(f"Hasil: {rel_count} aplikasi relevan dari total {total_count} aplikasi terdeteksi.")
    if rel_apps:
        print(f"Aplikasi relevan ({len(rel_apps)}):")
        for app_str in rel_apps[:5]:
            print(f"  * {app_str}")
        if len(rel_apps) > 5:
            print(f"  ... dan {len(rel_apps) - 5} lainnya (semua dicatat di CSV).")
    else:
        print("Catatan: Tidak ada aplikasi yang relevan (celah kompetisi murni).")

    print("\nTes berhasil! Alur Playwright dan analisis relevansi bekerja normal.")


def parse_arguments():
    parser = argparse.ArgumentParser(
        description="ASO-GAP: Mencari keyword gap & relevansi kompetitor di Google Play Store.",
        formatter_class=argparse.RawTextHelpFormatter,
        epilog="""Contoh penggunaan:
  python scrape.py "photo editor"
  python scrape.py "editor foto" --hl id --gl id
  python scrape.py "fitness tracker" --extra "app"
  python scrape.py --file sample_keywords.txt
  python scrape.py "photo editor" --resume
  python scrape.py "photo editor" --test
"""
    )
    parser.add_argument(
        "seed",
        nargs="?",
        default="",
        help="Keyword utama / niche yang dicari (contoh: 'photo editor')."
    )
    parser.add_argument(
        "--file",
        default="",
        help="File teks berisi banyak keyword (satu per baris). Tidak bisa dipakai bersama seed langsung."
    )
    parser.add_argument(
        "--extra",
        default="",
        help="Kata tambahan untuk query (contoh: 'app' atau 'aplikasi'). Default: kosong."
    )
    parser.add_argument(
        "--hl",
        default="en",
        help="Bahasa antarmuka Play Store (Host Language). Default: 'en'."
    )
    parser.add_argument(
        "--gl",
        default="us",
        help="Wilayah/Negara katalog Play Store (Geolocation). Default: 'us'."
    )
    parser.add_argument(
        "--prefix",
        default="",
        help="Nama file CSV kustom (Default: hasil_<seed>.csv atau hasil_<namafile>.csv)."
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Lanjutkan proses scraping dari CSV dan cache suggestion yang sudah ada tanpa menimpanya."
    )
    parser.add_argument(
        "--headful",
        action="store_true",
        help="Tampilkan jendela browser Playwright (non-headless). Default: headless."
    )
    parser.add_argument(
        "--test",
        action="store_true",
        help="Jalankan tes cepat 1 query tanpa scraping penuh 27 query."
    )
    return parser.parse_args()


def main():
    args = parse_arguments()

    seed = args.seed.strip() if args.seed else ""

    # Tentukan daftar seed: dari argumen langsung ATAU dari file teks
    if args.file:
        if seed:
            print("\n[Error] Pilih salah satu: keyword langsung ATAU --file, jangan keduanya.\n")
            sys.exit(1)
        if not os.path.exists(args.file):
            print(f"\n[Error] File keyword tidak ditemukan: {args.file}\n")
            sys.exit(1)
        seed_list = read_seeds_from_file(args.file)
        if not seed_list:
            print(f"\n[Error] Tidak ada keyword valid di file: {args.file}\n")
            sys.exit(1)
        work_items = [(s, args.extra) for s in seed_list]
    else:
        if not seed:
            print("\n[Error] Seed keyword tidak boleh kosong!\n")
            print("Penggunaan:")
            print('  python scrape.py "NAMA_KEYWORD" [opsi]')
            print('  python scrape.py --file sample_keywords.txt [opsi]\n')
            print("Contoh:")
            print('  python scrape.py "photo editor"')
            print('  python scrape.py "editor foto" --hl id --gl id')
            print('  python scrape.py --file sample_keywords.txt')
            print('  python scrape.py "photo editor" --test')
            print('\nKetik "python scrape.py --help" untuk melihat seluruh opsi.')
            sys.exit(1)
        work_items = [(seed, args.extra)]

    headless = not args.headful

    # Jika mode --test dipilih (hanya keyword pertama)
    if args.test:
        run_test_mode(work_items[0][0], hl=args.hl, gl=args.gl, headless=headless)
        return

    csv_file = get_csv_filename(work_items, args.prefix, args.file)

    print("=" * 60)
    print("ASO-GAP: Play Store Keyword Gap & Relevance Hunter")
    if args.file:
        print(f"Mode: file '{args.file}' ({len(work_items)} keyword)")
    else:
        print(f"Seed: '{seed}' | Extra: '{args.extra}'")
    print(f"Target: {args.hl}-{args.gl} | Headless: {headless}")
    print(f"Output: {csv_file} (1 file, diurutkan dari hasil paling sedikit)")
    print(f"Cache suggestion: {get_suggestion_cache_path(args.hl, args.gl, args.extra, args.file)}")
    print("=" * 60)

    # Konfigurasi cache suggestion (mempengaruhi hasil: hl, gl, extra, sumber seed)
    cache_config = get_cache_config(args.hl, args.gl, args.extra, args.file)
    cache_file = get_suggestion_cache_path(args.hl, args.gl, args.extra, args.file)

    # 1. Siapkan state resume / fresh start sebelum tahap Playwright
    existing: Dict[Tuple[str, str], List] = {}
    cached_seeds: Dict[str, List[str]] = {}
    if args.resume:
        if os.path.exists(csv_file):
            existing = load_existing_results(csv_file)
            if existing:
                print(f"[Resume] Ditemukan {len(existing)} keyword yang sudah diperiksa di {csv_file}.")
            else:
                print(f"[Resume] File {csv_file} ada tetapi tidak berisi hasil valid. Mulai dari kosong.")
        else:
            print(f"[Resume] File {csv_file} belum ada. Mulai dari kosong.")

        cached_seeds = load_suggestion_cache(cache_file, cache_config)
        if cached_seeds:
            print(
                f"[Resume] Cache suggestion dipakai: {len(cached_seeds)} seed "
                f"({cache_file})."
            )
        else:
            print(f"[Resume] Tidak ada cache suggestion yang cocok ({cache_file}).")
    else:
        if os.path.exists(csv_file):
            print(f"[Fresh Start] Memulai pencarian baru (output bersih di {csv_file}).")
        if os.path.exists(cache_file):
            print(
                f"[Fresh Start] Cache suggestion lama tidak dipakai dan akan diganti "
                f"setelah seed pertama selesai ({cache_file}).\n"
                f"              Gunakan --resume untuk melanjutkan progres run sebelumnya."
            )

    # 2. Kumpulkan suggestion via Playwright untuk setiap seed (pakai cache bila ada)
    all_suggestions: List[Tuple[str, str]] = []  # (seed, keyword)
    seen: Set[Tuple[str, str]] = set()
    seeds_for_cache: Dict[str, List[str]] = dict(cached_seeds)
    total_checked = 0

    try:
        print(f"[1/2] Mengumpulkan saran Play Store untuk {len(work_items)} seed...")
        for idx, (s, extra) in enumerate(work_items, 1):
            if args.resume and s in cached_seeds:
                suggestions = cached_seeds[s]
                print(f"\n  Seed [{idx}/{len(work_items)}]: '{s}' -> {len(suggestions)} keyword dari cache")
            else:
                print(f"\n  Seed [{idx}/{len(work_items)}]: '{s}'")
                suggestions = collect_playstore_suggestions(
                    get_queries(s, extra), hl=args.hl, gl=args.gl, headless=headless
                )
                if suggestions:
                    # 4. Simpan cache bertahap setelah satu seed selesai
                    seeds_for_cache[s] = list(suggestions)
                    save_suggestion_cache(cache_file, cache_config, seeds_for_cache)
                else:
                    print(f"  [Warning] Seed '{s}' tidak menghasilkan suggestion. Seed ini tidak dicache.")
                    seeds_for_cache.pop(s, None)

            for kw in suggestions:
                key = (s, kw)
                if key not in seen:
                    seen.add(key)
                    all_suggestions.append(key)

        print(f"[1/2] Pengumpulan suggestion selesai. Total keyword unik: {len(all_suggestions)}\n")

        print(f"[2/2] Memeriksa hasil di Play Store untuk {len(all_suggestions)} keyword...")

        # 3. Periksa keyword yang belum ada, lalu tulis CSV segera setelah tiap keyword
        for idx, (s, kw) in enumerate(all_suggestions, 1):
            key = (s, kw)
            if key in existing:
                row = existing[key]
                print(f"  [{idx}/{len(all_suggestions)}] [{s}] '{kw}' -> {row[3]} relevan / {row[2]} total (dari resume)")
                continue

            tot, rel, rel_apps = check_keyword_competition(kw, hl=args.hl, gl=args.gl)
            apps_str = " | ".join(rel_apps)
            existing[key] = [s, kw, tot, rel, apps_str]
            total_checked += 1

            # Simpan segera supaya progres tidak hilang jika proses berhenti
            write_csv(csv_file, sort_results(list(existing.values())), CSV_HEADER)

            preview_apps = f" | Contoh: {rel_apps[0]}" if rel_apps else " | Tidak ada kompetitor relevan"
            print(f"  [{idx}/{len(all_suggestions)}] [{s}] '{kw}' -> {rel} relevan / {tot} total{preview_apps}")

            # Jeda kecil antar pengecekan API
            time.sleep(random.uniform(0.8, 1.6))
    except KeyboardInterrupt:
        # Hentikan proses dengan rapi: simpan hasil yang sudah ada, lalu beri petunjuk resume.
        if existing:
            try:
                write_csv(csv_file, sort_results(list(existing.values())), CSV_HEADER)
            except OSError as e:
                print(f"\n[Warning] Gagal menyimpan CSV saat berhenti: {e}")
        print_interrupt_summary(csv_file, cache_file, len(existing), len(seeds_for_cache), total_checked)
        sys.exit(130)

    rows = sort_results(list(existing.values()))
    write_csv(csv_file, rows, CSV_HEADER)

    total_zero = sum(1 for r in rows if to_int(r[3]) == 0)

    print("\n" + "=" * 60)
    print("Selesai!")
    print(f"- Total keyword: {len(rows)}")
    print(f"- Keyword diperiksa di run ini: {total_checked}")
    print(f"- Keyword dengan 0 kompetitor relevan: {total_zero}")
    print(f"- File tersimpan di: {csv_file} (terurut dari hasil paling sedikit)")
    print(f"- Cache suggestion: {cache_file}")
    print("=" * 60)


def print_interrupt_summary(
    csv_file: str, cache_file: str, saved_keywords: int, cached_seeds: int, total_checked: int
):
    """Ringkasan singkat dan petunjuk resume saat proses dihentikan (Ctrl+C)."""
    command = " ".join(sys.argv)
    if "--resume" not in sys.argv:
        command += " --resume"
    print("\n" + "=" * 60)
    print("Proses dihentikan (Ctrl+C). Progres yang sudah selesai tetap tersimpan:")
    print(f"- Keyword di CSV: {saved_keywords} ({csv_file})")
    print(f"- Seed di cache suggestion: {cached_seeds} ({cache_file})")
    print(f"- Keyword diperiksa di run ini: {total_checked}")
    print("Lanjutkan tanpa mengulang dengan:")
    print(f"  {command}")
    print("=" * 60)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        # Pengaman terakhir (mis. Ctrl+C saat inisialisasi awal).
        print("\nProses dihentikan (Ctrl+C). Jalankan ulang dengan --resume untuk melanjutkan.")
        sys.exit(130)
