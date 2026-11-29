# Quick Start Guide

Follow these three steps to convert your DeepSeek export, organize your attachments (offline or self-hosted), and import your chats into Google Gemini.

## Prerequisites
- **Python 3.9+** installed (uses standard library modules only — no `pip install` required).
- Your unzipped **DeepSeek export folder** containing `chat_sessions/` and any exported asset folders.
- *(Optional)* A **web host / static server** (e.g., InfinityFree, GitHub Pages, S3, or any FTP webspace) if you prefer clickable web URLs instead of 100% offline local file paths.

---

## Step 1: Place the Script in Your Export Folder

Unzip your DeepSeek data export and place `build_gemini_import.py` directly inside the root folder next to `chat_sessions/`:

```text
deepseek-export/
├── chat_sessions/
├── <exported_asset_folders>/
├── build_gemini_import.py
├── run_windows.bat          # Optional (Windows)
└── run_mac.command          # Optional (macOS)
```

*(Optional)* If you want to skip the interactive startup prompts, open `build_gemini_import.py` and pre-fill `BASE_URL` (`"LOCAL"`, `r"D:\DS Backup"`, or `"https://your-domain.example.com/ds_archive"`) and `ENABLE_STYLE_ANCHOR` (`True` or `False`).

---

## Step 2: Run the Migration Builder

Double-click `build_gemini_import.py` (or run `python build_gemini_import.py` / `python3 build_gemini_import.py` in your terminal) and answer the two on-screen prompts:

1. **Attachment Storage & Links:**
   - **`LOCAL`** → Offline storage in `htdocs_upload/` with standalone, copyable local file paths.
   - **Custom local path** (e.g., `D:\DS Backup`) → Offline storage in `<YourFolder>\DeepSeek_Archive`.
   - **Web URL** (e.g., `https://your-domain.example.com/ds_archive`) → Generates `htdocs_upload/` for FTP upload and embeds `https://` links in your chats.
2. **Persona & Style Continuity (`Y` / `N`):**
   - Appends a User/Assistant handover prompt at the end of each chat so Gemini adopts your established tone and depth.

Confirm the summary by typing **`START`** (or **`YES`** if overwriting a previous run). The script generates:
- `htdocs_upload/` *(or `<YourFolder>/DeepSeek_Archive/`)* — Cleanly renamed attachments (`DeepSeek_<Chat_Title>_001.png`) and randomized `403 Forbidden` `index.html` files in every directory.
- `import_all_chats.zip` — Full archive (`conversations.json`) ready for Gemini.
- `test_attachment_chat.zip` — Single-chat test archive containing attachment references.

---

## Step 3: Import into Gemini

1. *(Web hosting mode only)* Connect to your web server via an FTP client (such as FileZilla) and upload the contents of `htdocs_upload/` to the directory matching your URL. *(Use FTP rather than browser-based file managers to avoid timeouts on large folders.)*
2. **Verify with a single test chat:** Open [gemini.google.com](https://gemini.google.com), go to **Settings & help → Data & privacy → Import memory to Gemini**, and upload `test_attachment_chat.zip`. Open the imported chat and verify that titles, formatting, and attachment paths/links look right.
3. **Import the full archive:** Once verified, upload `import_all_chats.zip`.
   > **Note:** Gemini enforces a daily limit on the number of separate import actions. Batching all sessions into `import_all_chats.zip` counts as a single import.
