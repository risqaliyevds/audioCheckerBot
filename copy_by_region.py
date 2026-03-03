"""
Organize audio files from 'Audio collect' into region-based subfolders
using Google Drive shortcuts. Original files are NOT moved or modified.
Each shortcut points to the original file.
"""

import re
import sys
import time
from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

# === Config ===
SOURCE_FOLDER_ID = '1v1R2EVS1jrk8qRGvg6LOgrTdOeGBMzys'
DEST_FOLDER_ID = '1_ltJVQMtE-fJur09Jz0vDzFms2eaW8cJ'

SCOPES = ["https://www.googleapis.com/auth/drive"]
creds = service_account.Credentials.from_service_account_file(
    'credentials/service_account.json', scopes=SCOPES
)
service = build('drive', 'v3', credentials=creds)

# === Existing destination folders ===
EXISTING_FOLDERS = {
    "Andijon": "1vbdrF4wn0wryJfuiy8PcMLTDsAu-ylWN",
    "Buxoro": "1W6vVTvUWOm-yqaCNfVg0wWjmlnYM8pd7",
    "Farg'ona": "1tffxCI3L-vIsalQG-yjtBRhh1mB6UGkf",
    "Jizzax": "17FAzkJYrPdAUNyW3z_nrX-4AzW29q9ow",
    "Namangan": "1bzg6tmNHO71iQ4ZrKqd10tS5P3Zs44ec",
    "Navoiy": "1kLggHg1GDrq8smg5cH9bLMxy7VEkOm_l",
    "Other": "1Dkpy1W5A_P3AByB0m9lBLLHvayERAikb",
    "Ovoz yozilmagan": "1BChMkU7dUSxfimMeTPTp0mb-z2AcE_dJ",
    "Qashqadaryo": "1cnSlWayTzyAQxR-Mtd5qyVkTBfdFJ3K9",
    "Qoraqalpog'iston": "11FPheDlYohxOcjaBaoZAw7oH8D0wXmiA",
    "Samarqand": "1PCLNlh_-ar_zNvxFIhgmRAjZ_xGIvON4",
    "Sirdaryo": "18HfQS_FolE5YppN9sm39SGw3qHSEyNiZ",
    "Surxondaryo": "1uzR4L0gjaD7xlRfC4Ogv2rKPXCkwGj7U",
    "Toshkent (shahar)": "1bVLaFqYn31Fzcj0YFeAwcQXcrwnoOHU-",
    "Toshkent viloyati": "1aYRf31lpqqIcRJFbwh7f_fCCoqJabsUs",
    "UUID": "1G6plNhjH59Rtv1rEWO1VSFw_4DAO2IQs",
    "Xorazm": "10R9Lrniosc1xkx7CyQ86HhAJsKHQcbK1",
}


# === Region classification ===

def normalize_apostrophes(s):
    return (s.replace('\u02bb', "'").replace('\u02bc', "'")
             .replace('\u2018', "'").replace('\u2019', "'")
             .replace('`', "'"))


def extract_region_key(filename):
    name = re.sub(r'\.(mp3|m4a|wav|ogg|flac|aac|wma)\s*$', '', filename,
                  flags=re.IGNORECASE).strip()
    name = re.sub(r'^audio\s*', '', name, flags=re.IGNORECASE).strip()
    name = re.sub(r'^\d+[\s.]*', '', name).strip()
    name = re.sub(r'[\s._]*\(\d+\)\s*$', '', name).strip()
    name = re.sub(r'[\s._]*\d+\s*$', '', name).strip()
    name = name.strip(' ._')
    name = normalize_apostrophes(name)
    name = re.sub(r'\.mp\d*$', '', name, flags=re.IGNORECASE).strip()
    name = re.sub(r'\bmp\d*$', '', name).strip()
    return name


REGION_VARIANTS = {
    "farg'ona": "Farg'ona", "fargona": "Farg'ona",
    "far\u011fona": "Farg'ona", "far\u011dona": "Farg'ona",
    "toshkent": "Toshkent (shahar)", "toshken": "Toshkent (shahar)",
    "toshkent sh": "Toshkent (shahar)", "toshkentsh": "Toshkent (shahar)",
    "toshkent viloyati": "Toshkent viloyati",
    "toshkent viloyat": "Toshkent viloyati",
    "toshkent vil": "Toshkent viloyati", "toshkentvil": "Toshkent viloyati",
    "tash vil": "Toshkent viloyati",
    "namangan": "Namangan",
    "andijon": "Andijon", "andijan": "Andijon",
    "samarqand": "Samarqand", "sam": "Samarqand",
    "buxoro": "Buxoro", "buxora": "Buxoro",
    "surxondaryo": "Surxondaryo", "surxandaryo": "Surxondaryo",
    "surxan": "Surxondaryo",
    "xorazm": "Xorazm", "xorazim": "Xorazm",
    "qashqadaryo": "Qashqadaryo", "qashqadary": "Qashqadaryo",
    "jizzax": "Jizzax",
    "navoiy": "Navoiy", "navoi": "Navoiy", "navoiy viloyati": "Navoiy",
    "qoraqalpog'iston": "Qoraqalpog'iston", "qoraqalpoq": "Qoraqalpog'iston",
    "sirdaryo": "Sirdaryo",
}

TOJIK_MAP = {
    "farg'ona (tojik)": "Farg'ona",
    "farg'ona ( tojik)": "Farg'ona",
    "namangan (tojik)": "Namangan",
}

NO_VOICE = {"ovoz yozilmagan", "ovozi yo'q", "ovoz yo'q", "ovozi yoq", "ovoz"}
UUID_RE = re.compile(r'[0-9a-f]{8}-[0-9a-f]{4}')

EXTRA_MAP = {
    "farg'ona yandex": "Farg'ona",
    "qash surx": "Qashqadaryo",
    "bo'sh": "Other",
    "tbc bank": "Other",
    "tajikistan \U0001f1f9\U0001f1ef": "Other",
}


def classify_file(filename):
    raw = extract_region_key(filename)
    key = raw.lower().strip()

    if key in TOJIK_MAP:
        return TOJIK_MAP[key]
    if key in REGION_VARIANTS:
        return REGION_VARIANTS[key]
    if key in NO_VOICE:
        return "Ovoz yozilmagan"
    if key in EXTRA_MAP:
        return EXTRA_MAP[key]
    if key == "" or key == "audio":
        return "Other"
    if UUID_RE.search(raw):
        return "UUID"

    multi = re.split(r'[,/]', key)
    if len(multi) > 1:
        for part in multi:
            part = part.strip()
            if part in REGION_VARIANTS:
                return REGION_VARIANTS[part]

    for pattern, canonical in sorted(REGION_VARIANTS.items(),
                                     key=lambda x: -len(x[0])):
        if len(pattern) >= 4 and pattern in key:
            return canonical

    if UUID_RE.search(raw):
        return "UUID"

    return "Other"


# === Drive operations ===

def list_all_files_recursive(folder_id, path_prefix=""):
    items = []
    query = f"'{folder_id}' in parents and trashed = false"
    page_token = None

    while True:
        response = service.files().list(
            q=query, spaces='drive',
            fields='nextPageToken, files(id, name, mimeType, size)',
            pageToken=page_token, pageSize=1000
        ).execute()

        for f in response.get('files', []):
            if f['mimeType'] == 'application/vnd.google-apps.folder':
                if f['id'] == DEST_FOLDER_ID:
                    continue
                subfolder_path = (f"{path_prefix}/{f['name']}"
                                  if path_prefix else f['name'])
                items.extend(list_all_files_recursive(f['id'], subfolder_path))
            else:
                items.append({
                    'id': f['id'],
                    'name': f['name'].strip(),
                    'mimeType': f['mimeType'],
                    'size': int(f.get('size', 0)),
                })

        page_token = response.get('nextPageToken')
        if not page_token:
            break

    return items


def create_shortcut_with_retry(file_id, file_name, dest_folder_id, max_retries=5):
    """Create a shortcut in dest_folder pointing to the original file."""
    for attempt in range(max_retries):
        try:
            shortcut_metadata = {
                'name': file_name,
                'mimeType': 'application/vnd.google-apps.shortcut',
                'shortcutDetails': {
                    'targetId': file_id
                },
                'parents': [dest_folder_id]
            }
            service.files().create(
                body=shortcut_metadata, fields='id'
            ).execute()
            return True
        except HttpError as e:
            if e.resp.status == 403 and 'rate' in str(e).lower():
                wait = 30 * (attempt + 1)
                print(f"\n  Rate limited, waiting {wait}s... (attempt {attempt+1})",
                      flush=True)
                time.sleep(wait)
            elif e.resp.status in (500, 502, 503):
                wait = 10 * (attempt + 1)
                print(f"\n  Server error {e.resp.status}, retrying in {wait}s...",
                      flush=True)
                time.sleep(wait)
            else:
                raise
    raise Exception(f"Failed after {max_retries} retries")


# === Main ===

def main():
    print("=" * 60)
    print("STEP 1: Scanning source folder...")
    print("=" * 60, flush=True)

    all_files = list_all_files_recursive(SOURCE_FOLDER_ID)
    print(f"Found {len(all_files):,} files total", flush=True)

    print()
    print("=" * 60)
    print("STEP 2: Classifying files by region...")
    print("=" * 60)

    categorized = {}
    for f in all_files:
        cat = classify_file(f['name'])
        categorized.setdefault(cat, []).append(f)

    for cat in sorted(categorized.keys()):
        print(f"  {cat:30s} {len(categorized[cat]):>5} files")
    total = sum(len(v) for v in categorized.values())
    print(f"  {'TOTAL':30s} {total:>5} files", flush=True)

    print()
    print("=" * 60)
    print("STEP 3: Using existing destination folders...")
    print("=" * 60)

    folder_ids = {}
    for cat in sorted(categorized.keys()):
        if cat in EXISTING_FOLDERS:
            folder_ids[cat] = EXISTING_FOLDERS[cat]
            print(f"  Reusing: {cat}")
        else:
            metadata = {
                'name': cat,
                'mimeType': 'application/vnd.google-apps.folder',
                'parents': [DEST_FOLDER_ID]
            }
            folder = service.files().create(
                body=metadata, fields='id, name'
            ).execute()
            folder_ids[cat] = folder['id']
            print(f"  Created: {cat} ({folder['id']})")
    print(flush=True)

    print()
    print("=" * 60)
    print("STEP 4: Creating shortcuts in region folders...")
    print("  Originals are NOT touched. Shortcuts point to originals.")
    print("=" * 60, flush=True)

    done = 0
    errors = 0
    error_files = []
    start_time = time.time()

    for cat in sorted(categorized.keys()):
        dest_fid = folder_ids[cat]
        files = categorized[cat]
        cat_done = 0
        cat_errors = 0

        for f in files:
            try:
                create_shortcut_with_retry(f['id'], f['name'], dest_fid)
                cat_done += 1
            except Exception as e:
                print(f"\n  ERROR: '{f['name']}': {e}", file=sys.stderr,
                      flush=True)
                cat_errors += 1
                error_files.append(f['name'])

            done += 1

            if done % 100 == 0:
                elapsed = time.time() - start_time
                rate = done / elapsed if elapsed > 0 else 0
                eta = (total - done) / rate if rate > 0 else 0
                print(f"  Progress: {done:,}/{total:,} ({done*100//total}%) "
                      f"| {rate:.1f} files/s | ETA: {eta/60:.1f} min",
                      flush=True)

        errors += cat_errors
        print(f"  [{cat}] {cat_done}/{len(files)} shortcuts created"
              + (f" ({cat_errors} errors)" if cat_errors else ""),
              flush=True)

    elapsed = time.time() - start_time
    print()
    print("=" * 60)
    print(f"DONE! Created {done - errors:,}/{total:,} shortcuts "
          f"in {elapsed/60:.1f} minutes")
    if errors:
        print(f"  Errors: {errors}")
        for ef in error_files[:20]:
            print(f"    - {ef}")
        if len(error_files) > 20:
            print(f"    ... and {len(error_files)-20} more")
    print("=" * 60)


if __name__ == '__main__':
    main()
