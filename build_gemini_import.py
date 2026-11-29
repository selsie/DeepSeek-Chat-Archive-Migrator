"""
DeepSeek-to-Gemini Chat Archive Migrator (build_gemini_import.py)
https://github.com/selsie/DeepSeek-Chat-Archive-Migrator
Requires: Python 3.9+ (zero external dependencies)
=================================================================
Converts exported DeepSeek chat sessions (`chat_sessions/*.json`) into a
ChatGPT-compatible `conversations.json` archive ready for import into Google Gemini.

What this script does:
1. Locates your `chat_sessions/` folder (always preferring a `chat_sessions/`
   folder directly next to this script, or searching up to two levels deep) and
   reconstructs chronological threads iteratively from DeepSeek's `parent_id` tree.
2. Renames and organizes all exported images/attachments into clean folders
   and links them inside the chat messages:
   - Local default (`LOCAL`): copies renamed attachments into `htdocs_upload/`
     next to your export and inserts copyable local file paths (100% offline).
   - Custom local path (e.g. `D:\\DS Backup`): creates a dedicated subfolder
     (`D:\\DS Backup\\DeepSeek_Archive`) exclusively managed by this tool and
     inserts copyable local file paths pointing there.
   - Web URL (`http://` or `https://`): copies renamed attachments into
     `htdocs_upload/` ready for upload and inserts web URLs in the chats.
   (Note: All outputs are staged first and promoted with best-effort rollback
   protection only after valid conversations and ZIP files have been generated.
   If a rollback itself fails, temporary `.backup_tmp` files remain visible so
   nothing is silently discarded. The target archive directory is exclusively
   managed by this tool and marked with `.deepseek_migrator`—do not store
   personal files inside it.)
3. Generates randomized `403 Forbidden`-themed `index.html` files in every asset
   folder to discourage casual directory listing on static web hosts.
   (Note: Direct URLs to publicly hosted files remain accessible unless restricted
   via your web server's access controls.)
4. Optionally appends a User/Assistant handover prompt at the end of each chat
   so Gemini retains your established persona and conversational style.

Outputs created:
- `htdocs_upload/` (or `<CustomPath>\\DeepSeek_Archive\\`) -> Organized attachments.
- `import_all_chats.zip`                                  -> Full archive for Gemini.
- `test_attachment_chat.zip`                           -> Single-chat sample with attachment links
                                                           (note: ZIP contains JSON only; attachments
                                                           stay in your local folder or web host).

Usage:
1. Place this script in the root folder of your unzipped DeepSeek export
   (next to `chat_sessions/`).
2. Double-click `run_windows.bat` (Windows), `run_mac.command` (macOS), or run
   `python build_gemini_import.py` and follow the on-screen prompts.
"""

from __future__ import annotations

import json
import os
import random
import re
import shutil
import sys
import traceback
import zipfile
from datetime import datetime
from pathlib import Path
from urllib.parse import quote, urlparse

if sys.version_info < (3, 9):
    raise SystemExit("Python 3.9 or newer is required to run this script.")

# ==============================================================================
# USER SETTINGS (Optional — leave as-is to be guided on startup)
# ==============================================================================

# 1. ATTACHMENT LINKS (Web URL, Local Path, or "LOCAL")
# ------------------------------------------------------------------------------
# Leave empty ("") to be asked on startup (recommended).
# Or pre-fill to skip the startup question:
#   - Default local folder: "LOCAL"
#   - Web hosting URL:      "https://mywebsite.com/ds_archive"  (no trailing slash)
#   - Custom local path:    r"D:\DS Backup"
BASE_URL = ""


# 2. CHAT TITLE PREFIX
# ------------------------------------------------------------------------------
# Imported chats in Gemini will be named: "DeepSeek - Original Chat Name"
# Change the prefix if you prefer something else, or set to "" for no prefix.
CHAT_PREFIX = "DeepSeek - "


# 3. PERSONA & STYLE CONTINUITY ANCHOR
# ------------------------------------------------------------------------------
# Want Gemini to continue in the same tone and style as your DeepSeek chat?
#   - None  = Ask on startup (default)
#   - True  = Always append the handover prompt below (skips startup question)
#   - False = Never append the handover prompt (skips startup question)
ENABLE_STYLE_ANCHOR = None

ANCHOR_USER_PROMPT = (
    "[Archive Handover & Style Anchor]\n"
    "Analyze the imported conversation history above. For all upcoming responses in this chat, "
    "seamlessly adopt the established persona, technical depth, formatting style, and dry humor "
    "present in the previous assistant messages rather than reverting to generic boilerplate."
)

ANCHOR_ASSISTANT_REPLY = (
    "Understood. I have reviewed the conversation history and will continue seamlessly "
    "with the established tone, depth, and style. What would you like to work on next?"
)


# ==============================================================================
# INTERNAL PATHS & CONSTANTS (Do not edit)
# ==============================================================================
SCRIPT_DIR = Path(__file__).resolve().parent
os.chdir(SCRIPT_DIR)
CUSTOM_ARCHIVE_SUBFOLDER = "DeepSeek_Archive"
OWNERSHIP_MARKER_FILE = ".deepseek_migrator"

WINDOWS_RESERVED_NAMES = {
    "CON", "PRN", "AUX", "NUL",
    "COM1", "COM2", "COM3", "COM4", "COM5", "COM6", "COM7", "COM8", "COM9",
    "LPT1", "LPT2", "LPT3", "LPT4", "LPT5", "LPT6", "LPT7", "LPT8", "LPT9",
}

HEADLINES_403 = [
    "🧙‍♂️ 403 Forbidden: You shall not pass!",
    "🛑 403: Nothing to see here. Move along, citizen.",
    "👋 403 Forbidden: This is not the directory you are looking for.",
    "🔌 403: Access denied.",
    "🧭 403 Forbidden: Look, I'm a web server, not a tour guide.",
    "👀 403 Forbidden: Nosey, aren't we?",
    "🚧 403: Keep out. Yes, that means you.",
    "🌱 403 Forbidden: Stop poking around the directories.",
    "🤖 403: You don't have the clearance for this.",
    "🕷️ 403 Forbidden: Curiosity killed the crawler.",
    "🔒 403: Nothing to see here.",
    "↩️ 403: Wrong turn.",
    "📦 403: Private stash."
]

SUBLINES_403 = [
    "Nice try, Gandalf isn't letting you in either.",
    "Move along, citizen.",
    "This is not the directory you are looking for.",
    "Have you tried turning your permissions off and on again?",
    "Look, I'm a web server, not a tour guide.",
    "Nosey, aren't we?",
    "Yes, that means you.",
    "Go outside and touch some grass.",
    "Neither do the bots.",
    "Curiosity killed the crawler.",
    "Wrong turn. Nothing indexed here.",
    "Private stash – directory listing is disabled."
]


def is_valid_id(val: object) -> bool:
    """Returns True if val is a scalar ID (str or int, excluding bool)."""
    return isinstance(val, (str, int)) and not isinstance(val, bool)


def find_export_root() -> tuple[Path | None, Path | None]:
    """
    Finds the DeepSeek export root containing `chat_sessions/*.json`.
    Always prefers a `chat_sessions/` folder directly next to this script;
    otherwise searches up to two folder levels deep and asks if multiple exist.
    """
    direct_sessions = SCRIPT_DIR / "chat_sessions"
    if direct_sessions.is_dir() and any(direct_sessions.glob("*.json")):
        return SCRIPT_DIR, direct_sessions

    candidates = []
    for candidate in sorted(SCRIPT_DIR.rglob("chat_sessions")):
        try:
            rel_depth = len(candidate.relative_to(SCRIPT_DIR).parts)
        except ValueError:
            continue
        if rel_depth <= 3 and candidate.is_dir() and any(candidate.glob("*.json")):
            candidates.append((candidate.parent, candidate))

    if not candidates:
        return None, None
    if len(candidates) == 1:
        return candidates[0]

    print("\n[!] Multiple DeepSeek export folders were found:")
    for idx, (root, _) in enumerate(candidates, start=1):
        print(f"  {idx}. {root}")

    while True:
        choice = input(f"Enter the number of the folder to migrate (1-{len(candidates)}): ").strip()
        if choice.isdigit() and 1 <= int(choice) <= len(candidates):
            return candidates[int(choice) - 1]
        print(f"  [!] Please enter a valid number between 1 and {len(candidates)}.\n")


def is_web_url(target: str) -> bool:
    return target.strip().lower().startswith(("http://", "https://"))


def is_unsafe_local_path(candidate: Path, export_root: Path) -> str | None:
    """Returns a plain-English reason if a local target path is unsafe to write into."""
    resolved = candidate.resolve()
    exp_resolved = export_root.resolve()

    if resolved == Path(resolved.anchor):
        return f"'{resolved}' is a drive root. Please choose a subfolder (e.g. {resolved}DS_Backup)."

    if resolved == exp_resolved:
        return (
            f"'{resolved}' is your DeepSeek export folder itself. "
            "Type LOCAL to use the built-in 'htdocs_upload' folder, or pick another folder."
        )

    if resolved in exp_resolved.parents:
        return (
            f"'{resolved}' is a parent folder containing your DeepSeek export. "
            "Please choose a dedicated subfolder instead."
        )

    if resolved.exists() and not resolved.is_dir():
        return f"'{resolved}' points to an existing file, not a folder."

    return None


def validate_base_target(target: str, export_root: Path) -> tuple[bool, str]:
    """
    Validates a user-provided target. Empty input is explicitly rejected so users
    never advance accidentally by pressing Enter without reading.
    Returns (is_valid, normalized_value_or_error_message).
    """
    cleaned = target.strip().strip('"').strip("'")
    if not cleaned:
        return False, "Input cannot be empty. Type LOCAL, paste an https:// URL, or enter a local folder path."

    lowered = cleaned.lower()
    if lowered == "local":
        return True, "LOCAL"

    if "example.com" in lowered or "[your" in lowered:
        return False, "Placeholder URL detected. Please enter your real URL, a local path, or type LOCAL."

    if "://" in cleaned:
        parsed = urlparse(cleaned)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            return False, (
                f"Invalid URL '{cleaned}'. URLs must start with https:// or http:// "
                "(e.g. https://mysite.com/ds_archive)."
            )
        return True, cleaned.rstrip("/")

    if lowered.startswith(("htp://", "htps://", "www.")):
        return False, f"'{cleaned}' looks like an incomplete URL. Please include https:// at the beginning."

    # Treat as a custom local directory path
    raw_path = Path(cleaned).expanduser()
    try:
        resolved = raw_path.resolve() if raw_path.is_absolute() else (export_root / raw_path).resolve()
    except OSError as exc:
        return False, f"Invalid local path '{cleaned}': {exc}"

    unsafe_reason = is_unsafe_local_path(resolved, export_root)
    if unsafe_reason:
        return False, unsafe_reason

    return True, str(resolved)
    

def resolve_runtime_settings(export_root: Path) -> tuple[str, bool]:
    """Validates pre-configured settings or prompts the user with strict explicit choices."""
    configured_url = BASE_URL.strip()
    if configured_url:
        ok, result = validate_base_target(configured_url, export_root)
        if not ok:
            print(f"\n[!] Configuration error in BASE_URL: {result}")
            raise SystemExit(1)
        final_base_target = result
    else:
        print("\n[Step 1/2] Attachment Storage & Links")
        print("  Choose how exported images/files should be linked in Gemini:")
        print("    - Type LOCAL               -> Copyable local paths in 'htdocs_upload/' (100% offline)")
        print("    - Enter a local path       -> Copyable local paths in '<YourFolder>\\DeepSeek_Archive'")
        print("    - Enter a hosting URL      -> Public web URLs (e.g. https://mysite.com/ds_archive)")
        while True:
            raw_input_val = input("\nYour choice (LOCAL, local path, or https:// URL): ")
            ok, result = validate_base_target(raw_input_val, export_root)
            if ok:
                final_base_target = result
                if final_base_target == "LOCAL":
                    print("  -> Selected: Local storage. No internet connection or web hosting required.")
                elif not is_web_url(final_base_target):
                    dest_preview = get_attachment_destination(export_root, final_base_target)
                    print(f"  -> Selected: Local storage in '{dest_preview}'.")
                break
            print(f"  [!] {result}")

    if ENABLE_STYLE_ANCHOR is True or ENABLE_STYLE_ANCHOR is False:
        use_anchor = ENABLE_STYLE_ANCHOR
    else:
        print("\n[Step 2/2] Persona & Style Continuity")
        print("  Would you like to append a handover prompt to the end of each chat so Gemini")
        print("  keeps your established tone and style?")
        print("    Y = Yes, append the handover prompt")
        print("    N = No, leave conversations unchanged")
        while True:
            choice = input("\nYour choice [Y/N]: ").strip().upper()
            if choice == "Y":
                use_anchor = True
                break
            if choice == "N":
                use_anchor = False
                break
            print("  [!] Please type Y or N (pressing Enter alone is not accepted).")

    if use_anchor and (not ANCHOR_USER_PROMPT.strip() or not ANCHOR_ASSISTANT_REPLY.strip()):
        print("\n[!] Configuration error: Style Anchor is enabled, but ANCHOR_USER_PROMPT or ANCHOR_ASSISTANT_REPLY is empty.")
        raise SystemExit(1)

    return final_base_target, use_anchor


def get_attachment_destination(export_root: Path, base_target: str) -> Path:
    """
    Returns the dedicated directory exclusively managed by this tool where renamed
    attachments will be written.
    """
    if base_target == "LOCAL" or is_web_url(base_target):
        return export_root / "htdocs_upload"
    chosen = Path(base_target)
    if chosen.name == CUSTOM_ARCHIVE_SUBFOLDER:
        return chosen
    return chosen / CUSTOM_ARCHIVE_SUBFOLDER


def verify_owned_dir(target_dir: Path, label: str) -> bool:
    """
    Verifies non-destructively that `target_dir` is either non-existent, empty,
    or a directory bearing our `.deepseek_migrator` ownership marker.
    """
    if target_dir.exists() and not target_dir.is_dir():
        print(f"\n[!] Error: {label} '{target_dir}' exists as a file, not a directory. Cannot continue.")
        return False

    if target_dir.exists():
        existing_entries = list(target_dir.iterdir())
        marker_path = target_dir / OWNERSHIP_MARKER_FILE
        if existing_entries and not marker_path.is_file():
            print(f"\n[!] Safety stop: {label} '{target_dir}' already contains files not created by this tool")
            print(f"    (missing '{OWNERSHIP_MARKER_FILE}' ownership marker).")
            print("    Please move/rename that folder or choose a different target path.")
            return False

    return True


def prepare_staging_dir(staging_dir: Path) -> bool:
    """
    Safely prepares the staging directory after verifying ownership.
    Cleans up any partial directory if creation fails.
    """
    if not verify_owned_dir(staging_dir, "Staging folder"):
        return False

    try:
        if staging_dir.exists():
            shutil.rmtree(staging_dir)

        staging_dir.mkdir(parents=True, exist_ok=True)
        (staging_dir / OWNERSHIP_MARKER_FILE).write_text(
            "Exclusively managed by DeepSeek Chat Archive Migrator. Do not store personal files here.\n",
            encoding="utf-8",
        )
        return True
    except OSError as exc:
        if staging_dir.is_dir():
            shutil.rmtree(staging_dir, ignore_errors=True)
        print(f"\n[!] Error preparing staging directory '{staging_dir}': {exc}")
        return False


def cleanup_owned_staging_dir(staging_dir: Path):
    """Removes the staging directory only if it bears our ownership marker."""
    if staging_dir.is_dir() and (staging_dir / OWNERSHIP_MARKER_FILE).is_file():
        shutil.rmtree(staging_dir, ignore_errors=True)


def commit_staged_outputs(
    staging_root_dir: Path,
    upload_root_dir: Path,
    tmp_all_zip: Path,
    all_zip_path: Path,
    tmp_test_zip: Path | None,
    test_zip_path: Path,
):
    """
    Promotes staged attachments and ZIP archives with best-effort rollback protection:
    existing outputs are renamed aside first, new outputs are moved into place,
    and backups are restored if any promotion step fails.
    """
    backup_dir = upload_root_dir.with_name(f".{upload_root_dir.name}_backup_tmp")
    backup_all_zip = all_zip_path.with_name(f".{all_zip_path.name}.backup_tmp")
    backup_test_zip = test_zip_path.with_name(f".{test_zip_path.name}.backup_tmp")

    if backup_dir.exists():
        raise RuntimeError(f"Temporary backup path already exists: {backup_dir}")
    if backup_all_zip.exists() or backup_test_zip.exists():
        raise RuntimeError("Temporary ZIP backup path already exists.")

    moved_old_dir = False
    moved_old_all = False
    moved_old_test = False
    promoted_new_dir = False
    promoted_new_all = False
    promoted_new_test = False

    try:
        # 1. Move existing outputs aside into backup slots
        if upload_root_dir.exists():
            shutil.move(str(upload_root_dir), str(backup_dir))
            moved_old_dir = True
        if all_zip_path.exists():
            os.replace(all_zip_path, backup_all_zip)
            moved_old_all = True
        if test_zip_path.exists():
            os.replace(test_zip_path, backup_test_zip)
            moved_old_test = True

        # 2. Promote all new staged outputs into their final locations
        upload_root_dir.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(staging_root_dir), str(upload_root_dir))
        promoted_new_dir = True

        os.replace(tmp_all_zip, all_zip_path)
        promoted_new_all = True

        if tmp_test_zip is not None:
            os.replace(tmp_test_zip, test_zip_path)
            promoted_new_test = True

    except Exception:
        # Best-effort rollback of any partial promotion
        if promoted_new_test and test_zip_path.exists():
            test_zip_path.unlink(missing_ok=True)
        if promoted_new_all and all_zip_path.exists():
            all_zip_path.unlink(missing_ok=True)
        if promoted_new_dir and upload_root_dir.exists():
            shutil.rmtree(upload_root_dir, ignore_errors=True)

        if moved_old_test and backup_test_zip.exists():
            os.replace(backup_test_zip, test_zip_path)
        if moved_old_all and backup_all_zip.exists():
            os.replace(backup_all_zip, all_zip_path)
        if moved_old_dir and backup_dir.exists():
            shutil.move(str(backup_dir), str(upload_root_dir))
        raise

    # 3. Promotion succeeded — remove temporary backups
    if moved_old_dir and backup_dir.exists():
        shutil.rmtree(backup_dir, ignore_errors=True)
    if moved_old_all and backup_all_zip.exists():
        backup_all_zip.unlink(missing_ok=True)
    if moved_old_test and backup_test_zip.exists():
        backup_test_zip.unlink(missing_ok=True)


def format_attachment_ref(
    folder_name: str, file_name: str, base_target: str, upload_root_dir: Path
) -> str:
    """Formats an attachment reference as either a web URL or a copyable local file path."""
    if is_web_url(base_target):
        return f"{base_target}/{quote(folder_name)}/{quote(file_name)}"

    local_full_path = upload_root_dir / folder_name / file_name
    return f"Local file:\n{local_full_path}"


def confirm_preflight_and_overwrites(
    export_root: Path,
    chat_count: int,
    base_target: str,
    upload_root_dir: Path,
    use_anchor: bool,
) -> bool:
    """Displays a full pre-flight summary and demands explicit confirmation before writing files."""
    if is_web_url(base_target):
        storage_mode = f"Web hosting URLs ({base_target})"
    elif base_target == "LOCAL":
        storage_mode = "Local default (offline)"
    else:
        storage_mode = "Custom local folder (offline)"

    prefix_display = f'"{CHAT_PREFIX}"' if CHAT_PREFIX else "(none)"

    print("\n" + "=" * 64)
    print("               DEEPSEEK CHAT ARCHIVE MIGRATOR")
    print("=" * 64)
    print(f"DeepSeek export found : {export_root}")
    print(f"Session files found   : {chat_count}")
    print("-" * 64)
    print("ATTACHMENT STORAGE")
    print(f"  Mode                : {storage_mode}")
    print(f"  Managed folder      : {upload_root_dir}")
    print("-" * 64)
    print("CHAT IMPORT")
    print(f"  Title prefix        : {prefix_display}")
    print(f"  Style handover      : {'Enabled (Yes)' if use_anchor else 'Disabled (No)'}")
    if use_anchor:
        preview = ANCHOR_USER_PROMPT.strip().splitlines()[0][:52]
        print(f"  Handover preview    : {preview}...")
    print("=" * 64)

    existing_targets = []
    all_zip = export_root / "import_all_chats.zip"
    test_zip = export_root / "test_attachment_chat.zip"

    if upload_root_dir.exists():
        if not upload_root_dir.is_dir():
            print(f"\n[!] Error: '{upload_root_dir}' exists as a file, not a directory.")
            return False
        if any(upload_root_dir.iterdir()):
            existing_targets.append(f"Folder: {upload_root_dir} (all contents inside will be replaced)")
    if all_zip.exists():
        existing_targets.append(f"File  : {all_zip}")
    if test_zip.exists():
        existing_targets.append(f"File  : {test_zip}")

    if existing_targets:
        print("\n[!] Existing migration output found:")
        for item in existing_targets:
            print(f"    - {item}")
        confirm_overwrite = input("\nOverwrite existing output? Type YES to continue (anything else cancels): ").strip()
        if confirm_overwrite.upper() != "YES":
            print("Cancelled. Existing files were not touched.")
            return False
    else:
        confirm_start = input("\nType START to begin migration (anything else cancels): ").strip()
        if confirm_start.upper() != "START":
            print("Cancelled by user.")
            return False

    print()
    return True


def generate_random_index_html() -> str:
    """Generates a standalone 403-themed HTML page with a randomized headline/subline combo."""
    h1_text = random.choice(HEADLINES_403)
    p_text = random.choice(SUBLINES_403)
    while p_text.lower() in h1_text.lower():
        p_text = random.choice(SUBLINES_403)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="robots" content="noindex, nofollow">
  <title>403 Forbidden</title>
  <style>
    body {{ font-family: system-ui, sans-serif; background: #f4f1ea; color: #1a1a1a; display: flex; justify-content: center; align-items: center; height: 100vh; margin: 0; }}
    .box {{ background: #fff; border: 2px solid #1a1a1a; padding: 2rem 3rem; text-align: center; max-width: 520px; }}
    h1 {{ margin-top: 0; font-size: 1.4rem; }}
    p {{ margin-bottom: 0; color: #444; }}
  </style>
</head>
<body>
  <div class="box">
    <h1>{h1_text}</h1>
    <p>{p_text}</p>
  </div>
</body>
</html>"""


def sanitize_name(name: str) -> str:
    """Sanitizes chat titles for cross-platform (Windows/macOS/Linux) and URL/FTP safety."""
    cleaned = re.sub(r'[\\/*?:"<>|]', "_", name).strip()
    collapsed = re.sub(r'\s+', "_", cleaned)[:65].strip("._")
    if collapsed.upper() in WINDOWS_RESERVED_NAMES:
        collapsed = f"_{collapsed}"
    return collapsed


def to_timestamp(val) -> float:
    if not val or isinstance(val, bool):
        return 0.0
    if isinstance(val, (int, float)):
        return val / 1000.0 if val > 1e11 else float(val)
    if isinstance(val, str):
        try:
            return datetime.fromisoformat(val.replace("Z", "+00:00")).timestamp()
        except ValueError:
            return 0.0
    return 0.0


def validate_session_structure(raw_data: object) -> tuple[bool, str, list[dict], int, int]:
    """
    Validates the parsed JSON structure, normalizes IDs to strings, and filters
    malformed or duplicate message entries.
    Returns (is_valid, error_message, normalized_valid_msgs, invalid_msg_count, duplicate_id_count).
    """
    if not isinstance(raw_data, dict):
        return False, "Top-level JSON value is not an object.", [], 0, 0

    raw_id = raw_data.get("id")
    if raw_id is not None and not is_valid_id(raw_id):
        return False, f"Invalid session 'id' type: {type(raw_id).__name__}.", [], 0, 0

    raw_messages = raw_data.get("messages")
    if raw_messages is None:
        return True, "", [], 0, 0
    if not isinstance(raw_messages, list):
        return False, f"'messages' field must be a list, got {type(raw_messages).__name__}.", [], 0, 0

    valid_msgs = []
    seen_ids = set()
    invalid_msg_count = 0
    duplicate_id_count = 0

    for item in raw_messages:
        if not isinstance(item, dict):
            invalid_msg_count += 1
            continue
        raw_msg_id = item.get("id")
        raw_parent_id = item.get("parent_id")
        if not is_valid_id(raw_msg_id):
            invalid_msg_count += 1
            continue
        if raw_parent_id is not None and not is_valid_id(raw_parent_id):
            invalid_msg_count += 1
            continue

        norm_id = str(raw_msg_id)
        norm_parent_id = str(raw_parent_id) if raw_parent_id is not None else None

        if norm_id in seen_ids:
            duplicate_id_count += 1
            continue
        seen_ids.add(norm_id)

        normalized_item = dict(item)
        normalized_item["id"] = norm_id
        normalized_item["parent_id"] = norm_parent_id
        valid_msgs.append(normalized_item)

    return True, "", valid_msgs, invalid_msg_count, duplicate_id_count


def get_ordered_messages(msg_list: list[dict]) -> list[dict]:
    """
    Traverses the parent_id message tree iteratively to restore chronological order
    without hitting Python's recursion limit on long conversations (greater than 1000 turns).
    Also recovers disconnected cyclic components if any exist.
    """
    by_id = {m["id"]: m for m in msg_list}
    children_map = {mid: [] for mid in by_id}
    roots = []

    for mid, m in by_id.items():
        pid = m.get("parent_id")
        if pid in by_id:
            children_map[pid].append(mid)
        else:
            roots.append(mid)

    def sort_key(msg_id):
        m = by_id[msg_id]
        return (to_timestamp(m.get("inserted_at")), msg_id)

    roots.sort(key=sort_key)
    for cid_list in children_map.values():
        cid_list.sort(key=sort_key)

    ordered = []
    visited = set()

    def traverse_from(start_ids: list[str]):
        stack = list(reversed(start_ids))
        while stack:
            node_id = stack.pop()
            if node_id in visited:
                continue
            visited.add(node_id)
            ordered.append(by_id[node_id])
            for child_id in reversed(children_map[node_id]):
                if child_id not in visited:
                    stack.append(child_id)

    traverse_from(roots)

    if len(visited) < len(by_id):
        remaining = sorted((mid for mid in by_id if mid not in visited), key=sort_key)
        traverse_from(remaining)

    return ordered


def resolve_safe_export_file(export_root: Path, rel_path: object) -> Path | None:
    """Ensures an attachment path stays strictly inside the extracted DeepSeek export directory."""
    if not isinstance(rel_path, str) or not rel_path.strip():
        return None
    try:
        candidate = (export_root / Path(rel_path)).resolve()
        if candidate.is_relative_to(export_root.resolve()):
            return candidate
    except (OSError, ValueError):
        return None
    return None


def compute_unique_folder_name(raw_title: str, chat_id: str, used_folders_cf: set[str]) -> str:
    """
    Computes a case-insensitive collision-free folder name before conversion so Windows
    filesystems never merge folders differing only in letter case.
    """
    clean_base = (
        raw_title[len(CHAT_PREFIX):]
        if CHAT_PREFIX and raw_title.startswith(CHAT_PREFIX)
        else raw_title
    )
    base_folder = sanitize_name(clean_base) or f"Chat_{sanitize_name(chat_id) or 'session'}"
    if base_folder.casefold() not in used_folders_cf:
        return base_folder

    safe_id = sanitize_name(chat_id) or "dup"
    candidate = f"{base_folder}_{safe_id}"
    counter = 2
    while candidate.casefold() in used_folders_cf:
        candidate = f"{base_folder}_{safe_id}_{counter}"
        counter += 1
    return candidate


def build_session_conversation(
    raw: dict,
    valid_messages: list[dict],
    fallback_id: str,
    folder_chat_name: str,
    export_root: Path,
    upload_root_dir: Path,
    base_target: str,
    use_anchor: bool,
) -> tuple[dict, list[tuple[str, Path, str, str]], int]:
    """
    Builds the ChatGPT/Gemini conversation structure and a deferred attachment copy plan
    without touching disk yet.
    Returns (conv_obj, copy_plan, missing_attachments), where copy_plan entries are
    (node_id, source_file, target_filename, original_filename).
    """
    raw_id = raw.get("id")
    chat_id = str(raw_id) if is_valid_id(raw_id) else fallback_id

    raw_title_val = raw.get("title")
    raw_title = str(raw_title_val).strip() if isinstance(raw_title_val, (str, int, float)) else "Imported Chat"
    if not raw_title:
        raw_title = "Imported Chat"

    gemini_title = (
        f"{CHAT_PREFIX}{raw_title}"
        if CHAT_PREFIX and not raw_title.startswith(CHAT_PREFIX)
        else raw_title
    )

    now_ts = datetime.now().timestamp()
    inserted_at = to_timestamp(raw.get("inserted_at")) or now_ts
    updated_at = to_timestamp(raw.get("updated_at")) or inserted_at

    msg_list_sorted = get_ordered_messages(valid_messages)

    root_id = f"root-{chat_id}"
    mapping = {
        root_id: {
            "id": root_id,
            "message": None,
            "parent": None,
            "children": []
        }
    }

    raw_by_id = {m["id"]: m for m in msg_list_sorted}
    valid_nodes = {}
    copy_plan = []
    missing_attachments = 0
    file_counter = 1

    for m in msg_list_sorted:
        raw_role = m.get("role")
        role = str(raw_role).strip().lower() if isinstance(raw_role, str) else "user"
        if role not in ("user", "assistant", "system"):
            role = "assistant" if "bot" in role or "model" in role else "user"

        node_id = f"msg-{chat_id}-{m['id']}"
        text_parts = []
        attachment_refs = []
        has_image = False

        fragments = m.get("fragments")
        if isinstance(fragments, list):
            for frag in fragments:
                if not isinstance(frag, dict):
                    if isinstance(frag, str) and frag.strip():
                        text_parts.append(frag.strip())
                    continue

                raw_ftype = frag.get("type")
                ftype = str(raw_ftype).strip().upper() if isinstance(raw_ftype, str) else ""

                if ftype == "FILE" and isinstance(frag.get("files"), list):
                    for fobj in frag["files"]:
                        if not isinstance(fobj, dict):
                            continue
                        rel_path = fobj.get("export_path")
                        raw_fname = fobj.get("file_name")
                        orig_name = str(raw_fname).strip() if isinstance(raw_fname, str) and raw_fname.strip() else "file.png"
                        ext = Path(orig_name).suffix.lower() or ".png"

                        if rel_path is not None:
                            local_file = resolve_safe_export_file(export_root, rel_path)
                            if local_file and local_file.is_file():
                                new_file_name = f"DeepSeek_{folder_chat_name}_{file_counter:03d}{ext}"
                                file_counter += 1
                                copy_plan.append((node_id, local_file, new_file_name, orig_name))
                                attachment_refs.append(
                                    format_attachment_ref(
                                        folder_chat_name, new_file_name, base_target, upload_root_dir
                                    )
                                )
                                if fobj.get("is_image"):
                                    has_image = True
                            else:
                                missing_attachments += 1
                                attachment_refs.append(f"[Attachment (missing in export): {orig_name}]")
                else:
                    content = frag.get("content")
                    if content is not None and str(content):
                        if ftype == "THINK":
                            text_parts.append(f"<thought>\n{content}\n</thought>")
                        else:
                            text_parts.append(str(content))
        elif m.get("content") is not None and str(m.get("content")):
            text_parts.append(str(m["content"]))

        body_text = "\n\n".join(text_parts).strip()

        if attachment_refs:
            refs_block = "\n".join(attachment_refs)
            if body_text:
                prefix_icon = "🖼️ " if has_image else "📎 "
                final_text = f"{prefix_icon}{body_text}\n\n{refs_block}"
            else:
                prefix_icon = "🖼️\n" if has_image else "📎\n"
                final_text = f"{prefix_icon}{refs_block}"
        else:
            final_text = body_text

        if final_text:
            valid_nodes[m["id"]] = (node_id, m, role, final_text)

    def resolve_valid_parent(raw_parent_id):
        visited = set()
        curr = str(raw_parent_id) if is_valid_id(raw_parent_id) else None
        while curr is not None and curr not in visited:
            visited.add(curr)
            if curr in valid_nodes:
                return valid_nodes[curr][0]
            parent_obj = raw_by_id.get(curr)
            curr = parent_obj.get("parent_id") if parent_obj else None
        return root_id

    last_node_id = root_id
    last_msg_time = updated_at

    for raw_id, (node_id, m, role, text) in valid_nodes.items():
        parent_node_id = resolve_valid_parent(m.get("parent_id"))
        msg_time = to_timestamp(m.get("inserted_at")) or inserted_at

        mapping[node_id] = {
            "id": node_id,
            "parent": parent_node_id,
            "children": [],
            "message": {
                "id": node_id,
                "author": {"role": role, "name": None, "metadata": {}},
                "create_time": msg_time,
                "update_time": msg_time,
                "content": {
                    "content_type": "text",
                    "parts": [text]
                },
                "status": "finished_successfully",
                "end_turn": True,
                "weight": 1.0,
                "metadata": {},
                "recipient": "all"
            }
        }
        last_node_id = node_id
        last_msg_time = max(last_msg_time, msg_time)

    # Resolve active leaf node
    if len(mapping) > 1:
        raw_curr_id = raw.get("current_message_id")
        norm_curr_id = str(raw_curr_id) if is_valid_id(raw_curr_id) else None
        if norm_curr_id and norm_curr_id in valid_nodes:
            active_leaf = valid_nodes[norm_curr_id][0]
        else:
            active_leaf = resolve_valid_parent(norm_curr_id)
        if active_leaf == root_id:
            active_leaf = last_node_id

        # Append optional User/Assistant handover anchor if enabled
        if use_anchor:
            anchor_user_id = f"anchor-user-{chat_id}"
            anchor_asst_id = f"anchor-asst-{chat_id}"

            mapping[anchor_user_id] = {
                "id": anchor_user_id,
                "parent": active_leaf,
                "children": [],
                "message": {
                    "id": anchor_user_id,
                    "author": {"role": "user", "name": None, "metadata": {}},
                    "create_time": last_msg_time + 1,
                    "update_time": last_msg_time + 1,
                    "content": {
                        "content_type": "text",
                        "parts": [ANCHOR_USER_PROMPT.strip()]
                    },
                    "status": "finished_successfully",
                    "end_turn": True,
                    "weight": 1.0,
                    "metadata": {},
                    "recipient": "all"
                }
            }

            mapping[anchor_asst_id] = {
                "id": anchor_asst_id,
                "parent": anchor_user_id,
                "children": [],
                "message": {
                    "id": anchor_asst_id,
                    "author": {"role": "assistant", "name": None, "metadata": {}},
                    "create_time": last_msg_time + 2,
                    "update_time": last_msg_time + 2,
                    "content": {
                        "content_type": "text",
                        "parts": [ANCHOR_ASSISTANT_REPLY.strip()]
                    },
                    "status": "finished_successfully",
                    "end_turn": True,
                    "weight": 1.0,
                    "metadata": {},
                    "recipient": "all"
                }
            }
            final_current_node = anchor_asst_id
        else:
            final_current_node = active_leaf
    else:
        final_current_node = root_id

    for node_id, node in mapping.items():
        pid = node["parent"]
        if pid and pid in mapping and node_id != root_id:
            mapping[pid]["children"].append(node_id)

    conv_obj = {
        "id": chat_id,
        "conversation_id": chat_id,
        "title": gemini_title,
        "create_time": inserted_at,
        "update_time": updated_at,
        "mapping": mapping,
        "current_node": final_current_node,
        "moderation_results": [],
        "plugin_ids": None,
        "gizmo_id": None,
        "is_archived": False
    }
    return conv_obj, copy_plan, missing_attachments


def execute_attachment_copy_plan(
    conv_obj: dict,
    copy_plan: list[tuple[str, Path, str, str]],
    folder_chat_name: str,
    staging_root_dir: Path,
    final_upload_root_dir: Path,
    base_target: str,
) -> tuple[int, int]:
    """
    Copies attachments into the staging directory for validated conversations.
    If an individual file fails to copy, updates that message's attachment reference
    in `conv_obj` in-place.
    """
    if not copy_plan:
        return 0, 0

    copied_count = 0
    failed_count = 0
    target_dir = staging_root_dir / folder_chat_name
    dir_created = False

    for node_id, src_file, new_file_name, orig_name in copy_plan:
        try:
            if not dir_created:
                target_dir.mkdir(parents=True, exist_ok=True)
                (target_dir / "index.html").write_text(generate_random_index_html(), encoding="utf-8")
                dir_created = True

            shutil.copy2(src_file, target_dir / new_file_name)
            copied_count += 1
        except OSError as exc:
            failed_count += 1
            print(f"    [!] Warning: Could not copy attachment '{src_file.name}': {exc}")
            expected_ref = format_attachment_ref(
                folder_chat_name, new_file_name, base_target, final_upload_root_dir
            )
            msg = conv_obj["mapping"].get(node_id, {}).get("message")
            if msg:
                msg["content"]["parts"] = [
                    p.replace(expected_ref, f"[Attachment (copy failed): {orig_name}]")
                    for p in msg["content"]["parts"]
                ]

    return copied_count, failed_count


def stage_zip_file(convs: list, tmp_zip_path: Path):
    """Writes a ZIP archive to a temporary staged path."""
    json_bytes = json.dumps(convs, ensure_ascii=False, indent=2).encode("utf-8")
    with zipfile.ZipFile(tmp_zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("conversations.json", json_bytes)


def main() -> bool:
    export_root, sessions_dir = find_export_root()
    if not export_root or not sessions_dir:
        print("\n[!] Could not find your exported DeepSeek chats ('chat_sessions/*.json').")
        print(f"    Searched in: {SCRIPT_DIR}")
        print("\n    How to fix:")
        print("    1. Unzip your DeepSeek data export ZIP file first.")
        print("    2. Copy 'build_gemini_import.py' into the unzipped folder")
        print("       (right next to the 'chat_sessions' folder) and run it again.")
        return False

    files = sorted(sessions_dir.glob("*.json"), key=lambda p: p.stat().st_size)
    base_target, use_anchor = resolve_runtime_settings(export_root)
    upload_root_dir = get_attachment_destination(export_root, base_target)

    if not confirm_preflight_and_overwrites(
        export_root, len(files), base_target, upload_root_dir, use_anchor
    ):
        return False

    if not verify_owned_dir(upload_root_dir, "Target folder"):
        return False

    staging_root_dir = upload_root_dir.with_name(f".{upload_root_dir.name}_staging")
    if not prepare_staging_dir(staging_root_dir):
        return False

    all_zip_path = export_root / "import_all_chats.zip"
    test_zip_path = export_root / "test_attachment_chat.zip"
    tmp_all_zip = all_zip_path.with_name(f".{all_zip_path.name}.tmp")
    tmp_test_zip = test_zip_path.with_name(f".{test_zip_path.name}.tmp")

    try:
        (staging_root_dir / "index.html").write_text(generate_random_index_html(), encoding="utf-8")

        converted_all = []
        test_image_conv = None
        copied_files = 0
        failed_copies = 0
        skipped_empty = 0
        corrupt_files = []
        total_invalid_messages = 0
        total_duplicate_messages = 0
        total_missing_attachments = 0
        used_folders_cf = set()

        total_files = len(files)
        for idx, jf in enumerate(files, start=1):
            try:
                raw_data = json.loads(jf.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                corrupt_files.append((jf.name, f"Invalid JSON: {exc}"))
                print(f"[{idx}/{total_files}] Skipping invalid JSON: {jf.name}")
                continue

            is_struct_valid, struct_err, valid_msgs, invalid_msg_count, dup_msg_count = validate_session_structure(
                raw_data
            )
            if not is_struct_valid:
                corrupt_files.append((jf.name, struct_err))
                print(f"[{idx}/{total_files}] Skipping malformed session: {jf.name} ({struct_err})")
                continue

            total_invalid_messages += invalid_msg_count
            total_duplicate_messages += dup_msg_count
            raw_id = raw_data.get("id")
            chat_id = str(raw_id) if is_valid_id(raw_id) else jf.stem
            raw_title_val = raw_data.get("title")
            raw_title = str(raw_title_val).strip() if isinstance(raw_title_val, (str, int, float)) else "Imported Chat"
            unique_folder = compute_unique_folder_name(raw_title, chat_id, used_folders_cf)

            try:
                conv, copy_plan, missing_count = build_session_conversation(
                    raw_data,
                    valid_msgs,
                    jf.stem,
                    unique_folder,
                    export_root,
                    upload_root_dir,
                    base_target,
                    use_anchor,
                )
            except Exception as exc:
                corrupt_files.append((jf.name, f"Conversion error: {exc}"))
                print(f"[{idx}/{total_files}] Skipping damaged session: {jf.name}")
                continue

            short_title = conv["title"][:45]
            print(f"[{idx}/{total_files}] Processing: {short_title}")

            min_nodes = 3 if use_anchor else 1
            is_valid_conv = len(conv["mapping"]) > min_nodes
            if not is_valid_conv:
                skipped_empty += 1
                continue

            used_folders_cf.add(unique_folder.casefold())
            copied_for_chat, failed_for_chat = execute_attachment_copy_plan(
                conv, copy_plan, unique_folder, staging_root_dir, upload_root_dir, base_target
            )
            copied_files += copied_for_chat
            failed_copies += failed_for_chat
            total_missing_attachments += missing_count

            converted_all.append(conv)
            if copied_for_chat > 0 and test_image_conv is None:
                test_image_conv = conv

        if not converted_all:
            print("\n[!] No valid non-empty conversations were found to export. Existing archives were not modified.")
            return False

        print()
        stage_zip_file(converted_all, tmp_all_zip)
        if test_image_conv:
            stage_zip_file([test_image_conv], tmp_test_zip)

        had_old_test_zip = test_zip_path.exists()
        commit_staged_outputs(
            staging_root_dir,
            upload_root_dir,
            tmp_all_zip,
            all_zip_path,
            tmp_test_zip if test_image_conv else None,
            test_zip_path,
        )

        print(f"Created: {all_zip_path.name} ({len(converted_all)} chat(s))")
        if test_image_conv:
            print(f"Created: {test_zip_path.name} (1 chat)")
        elif had_old_test_zip:
            print(f"Removed outdated: {test_zip_path.name} (no attachments in current export)")

    finally:
        cleanup_owned_staging_dir(staging_root_dir)
        if tmp_all_zip.exists():
            tmp_all_zip.unlink(missing_ok=True)
        if tmp_test_zip.exists():
            tmp_test_zip.unlink(missing_ok=True)

    print("\n" + "=" * 64)
    print("                     MIGRATION SUMMARY")
    print("=" * 64)
    print(f"Chats converted      : {len(converted_all)}")
    print(f"Empty chats skipped  : {skipped_empty}")
    print(f"Damaged files skipped: {len(corrupt_files)}")
    if total_invalid_messages > 0:
        print(f"Malformed messages   : {total_invalid_messages} (skipped inside otherwise valid chats)")
    if total_duplicate_messages > 0:
        print(f"Duplicate message IDs: {total_duplicate_messages} (skipped duplicate entries)")
    print(f"Attachments copied   : {copied_files} -> {upload_root_dir}")
    if failed_copies > 0:
        print(f"Failed attachments   : {failed_copies} (marked as copy failed in chat text)")
    if total_missing_attachments > 0:
        print(f"Missing attachments  : {total_missing_attachments} (referenced in JSON but absent in export)")
    if corrupt_files:
        print("\nDamaged session files skipped:")
        for fname, reason in corrupt_files:
            print(f"  - {fname}: {reason}")
    print("=" * 64)
    return True


if __name__ == "__main__":
    try:
        success = main()
    except SystemExit:
        success = False
    except Exception as err:
        print(f"\n[!] Unexpected error: {err}")
        log_path = SCRIPT_DIR / "migration_error.log"
        log_path.write_text(traceback.format_exc(), encoding="utf-8")
        print(f"    Technical details saved to: {log_path}")
        success = False

    if success:
        input("\nAll done! Press Enter to exit...")
    else:
        input("\nMigration stopped. Fix the issue above and press Enter to exit...")
