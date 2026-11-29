# Changelog

All notable changes to the **DeepSeek Chat Archive Migrator** are documented in this file.

## [2.0.0] - 2026-11-29

### Added
- **Interactive Guided Setup (`build_gemini_import.py`):** Two-step CLI walkthrough for choosing attachment storage (`LOCAL`, custom local folder path, or `https://` web URL) and toggling the Persona & Style Continuity handover prompt (`Y`/`N`).
- **100% Offline Local Attachment Mode:** Added `LOCAL` (`htdocs_upload/`) and custom local directory modes (`<CustomPath>/DeepSeek_Archive/`) inserting standalone, copyable local file paths without requiring web hosting.
- **Pre-Flight Summary & Explicit Confirmation:** Displays detected export paths, session counts, and target settings before writing; requires `START` on fresh runs or `YES` before overwriting existing output.
- **Staged Execution & Best-Effort Rollback:** Builds all attachments and ZIP archives in isolated staging paths first and promotes them only after full validation, preserving existing archives if an error or cancellation occurs.
- **Directory Ownership Protection:** Marks tool-managed archive directories with `.deepseek_migrator` and refuses to overwrite unrelated non-empty folders or unsafe paths (drive roots, export root, or parent directories).
- **1-Click Launchers:** Added `run_windows.bat` (Windows) and `run_mac.command` (macOS) alongside direct double-click support on `build_gemini_import.py`.
- **Error Logging:** Writes detailed tracebacks to `migration_error.log` on unexpected failures.

### Changed
- **Iterative Thread Reconstruction:** Replaced recursive message traversal with an iterative depth-first search (DFS) plus disconnected-cycle recovery so long conversations (>1,000 turns) migrate without hitting Python's recursion limit.
- **Case-Insensitive Folder Collision Handling:** Pre-computes unique per-chat folder names before conversion using `str.casefold()`, preventing folder merges on case-insensitive filesystems (Windows/macOS).
- **Renamed Sample Archive:** Renamed `test_web_chat.zip` to `test_attachment_chat.zip` to reflect support for both offline local paths and web URLs.
- **Strict Input & JSON Validation:** Validates session JSON structure, normalizes scalar message IDs, skips malformed or duplicate message entries gracefully, and enforces path traversal checks on exported attachment paths.
- **Working Directory Normalization:** Automatically sets the working directory to the script's location on startup (`os.chdir(SCRIPT_DIR)`) so direct double-clicks under Windows never resolve relative paths inside `C:\Windows\System32`.

### Unchanged
- **`export_individual_chats.py`:** Retained unchanged in the repository as an optional bonus script for exporting individual named JSON files (`single_chats_named/`).

## [1.0.0] - 2026-11-15

### Added
- Initial release of `build_gemini_import.py` and `export_individual_chats.py`.
- Conversion of DeepSeek `chat_sessions/*.json` exports into ChatGPT/Gemini-compatible `conversations.json` ZIP archives (`import_all_chats.zip` and `test_web_chat.zip`).
- Support for web-hosted attachment URLs (`BASE_URL`), `<thought>` block preservation, randomized `403 Forbidden` `index.html` directory pages, and optional persona handover prompts.
