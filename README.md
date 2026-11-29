<div align="center">
<img src="logo.png" alt="DeepSeek-Chat Archive Migrator Logo" width="260">
<h1>
    DeepSeek Chat Archive Migrator<br>
    <sub>(Offline & Web Attachment Support + Persona Continuity)</sub>
  </h1>
  <p>
    <img src="https://img.shields.io/badge/version-2.0.0-blue" alt="Version 2.0.0">
    <img src="https://img.shields.io/badge/python-3.9%2B-green" alt="Python 3.9+">
    <img src="https://img.shields.io/badge/dependencies-none-brightgreen" alt="Zero Dependencies">
  </p>
</div>

A lightweight, zero-dependency Python toolkit to migrate exported **DeepSeek** chat histories (`chat_sessions/*.json`) into **Google Gemini** (via the ChatGPT-compatible `conversations.json` import format) or organize them as clean, human-readable individual JSON files.

> [!IMPORTANT]
> **New to Python or GitHub?** Follow the visual **[Step-by-Step Guide](STEP-BY-STEP-GUIDE.md)** with screenshots, or jump straight to the **[Quick Start Guide](Quickstart.md)**.

---

## Why This Exists

When exporting data from DeepSeek, chats are stored as cryptic UUID-named JSON files with local relative paths to uploaded images and attachments. Gemini's native importer accepts ChatGPT-formatted `conversations.json` archives—and naive converters drop local attachments, conversation branching, reasoning blocks, and the conversational tone.

This toolkit solves five problems in one go:

1. **Iterative, tree-accurate message reconstruction:** Traverses DeepSeek's `parent_id` message graph iteratively in exact chronological order (supporting conversations well beyond 1,000 turns without recursion errors) and preserves `<thought>` reasoning blocks.
2. **Clear title prefixing:** Automatically prefixes every imported conversation title with `DeepSeek - <Chat Title>` (configurable via `CHAT_PREFIX`) so imported archives stay visually distinct from native Gemini chats.
3. **Flexible attachment mapping (Offline or Self-Hosted):**
   - **`LOCAL` (100% Offline):** Copies and renames attachments into `htdocs_upload/` next to your export and inserts standalone, easy-to-copy local file paths.
   - **Custom Local Folder (100% Offline):** Copies renamed attachments into `<YourFolder>/DeepSeek_Archive` (ideal for external drives) with copyable local paths.
   - **Web Hosting URL (`https://...`):** Rewrites links to point to your own static host (e.g., InfinityFree, GitHub Pages, S3, or any FTP webspace) and generates randomized `403 Forbidden` `index.html` files in every folder to block directory indexing.
4. **Persona & style continuity anchor:** Optionally appends a customizable User/Assistant handover pair at the end of each imported chat so Gemini immediately picks up the established tone, depth, and style without manual re-prompting.
5. **Individual readable exports (Bonus Script):** Includes `export_individual_chats.py` to split/rename the raw UUID files into clean titles (`DeepSeek_<Chat_Title>.json`) with updated URLs for local archiving or RAG/knowledge-base workflows.

---

## Folder Structure

Place the scripts in the root directory of your unzipped DeepSeek export:

```text
deepseek-export/
├── chat_sessions/               # Original exported UUID .json files from DeepSeek
├── <exported_asset_folders>/    # Original image/file folders referenced by export_path
├── build_gemini_import.py       # Script 1: Builds Gemini import ZIP + attachment folder (v2.0.0)
├── export_individual_chats.py   # Script 2 (Bonus): Exports clean, individual named JSON files
├── run_windows.bat              # Optional 1-click launcher for Windows
└── run_mac.command              # Optional 1-click launcher for macOS
```

---

## Quick Start

### 1. Run the Migration Builder
Double-click `build_gemini_import.py` (or `run_windows.bat` / `run_mac.command`, or run `python build_gemini_import.py` in your terminal). No code editing is required—the script guides you through two quick choices:

1. **Attachment Storage & Links:**
   - Type **`LOCAL`** for 100% offline storage in `htdocs_upload/` with copyable local file paths.
   - Enter a **local folder path** (e.g., `D:\DS_Backup`) for offline storage in `<YourFolder>\DeepSeek_Archive`.
   - Enter a **web hosting URL** (e.g., `https://yourdomain.com/ds_archive`) to embed public web URLs.
2. **Persona & Style Continuity:**
   - Type **`Y`** to append the handover prompt at the end of each chat, or **`N`** to keep conversations unchanged.

Review the pre-flight summary and type **`START`** (or **`YES`** when updating an existing migration).

*(Optional)* You can also pre-fill `BASE_URL`, `CHAT_PREFIX`, `ENABLE_STYLE_ANCHOR`, `ANCHOR_USER_PROMPT`, and `ANCHOR_ASSISTANT_REPLY` directly at the top of `build_gemini_import.py` to skip the interactive prompts.

### 2. Generated Outputs
- `htdocs_upload/` *(or `<YourFolder>/DeepSeek_Archive/`)* – Cleanly renamed attachments (`DeepSeek_<Chat_Title>_001.png`) plus randomized `403 Forbidden` `index.html` pages in every folder.
- `import_all_chats.zip` – Contains `conversations.json` with all chats prefixed as `DeepSeek - <Chat Title>`, ready for import into Gemini.
- `test_attachment_chat.zip` – A single-chat sample containing at least one attachment reference so you can verify your setup before importing the full archive.

### 3. Import into Google Gemini
1. *(Web hosting mode only)* Upload the contents of `htdocs_upload/` to your web server using an FTP client (such as FileZilla).
2. Open [gemini.google.com](https://gemini.google.com) → **Settings & help** → **Data & privacy** → **Import memory to Gemini** and upload `test_attachment_chat.zip` first to verify formatting and attachment paths/links.
3. Import `import_all_chats.zip` *(batching all chats into one archive counts as a single import against Gemini's daily import limit)*.

---

## Bonus: Individual Named JSON Files
If you prefer individual files rather than a single merged archive (for local backups or custom knowledge bases), configure `BASE_URL` in `export_individual_chats.py` and run it. It outputs human-readable files into `single_chats_named/` (`DeepSeek_<Chat_Title>.json`) with all attachment URLs updated to match your hosted structure.

## Requirements
- **Python 3.9+** (uses standard library modules only—zero `pip install` required).

## Note
- The scripts and README were co-authored with Gemini and inspired by the feeling of loss caused by the recent restrictions on DeepSeek.
