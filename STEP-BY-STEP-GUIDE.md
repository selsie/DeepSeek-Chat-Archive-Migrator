## Step-by-Step Guide (No Coding Experience Required)

### 1. Install Python (One-Time Setup)
- **Windows:** Open the **Microsoft Store**, search for **Python**, and click **Install** (or download Python 3.9+ from [python.org/downloads](https://www.python.org/downloads/) and check **"Add Python to PATH"** during setup).
- **Mac:** Download the latest installer from [python.org/downloads](https://www.python.org/downloads/) and run it.

### 2. Export Your DeepSeek Chats
1. Open DeepSeek and click your **username** in the bottom-left corner.
2. Go to **Settings → Data** and click **Export** next to *Export data*.
3. Wait for the email from DeepSeek and download the `.zip` file (note: the download link is valid for 7 days).

![DeepSeek Settings Data Export](assets/deepseek-export.png)

### 3. Unpack Both ZIP Files into One Folder
1. Create a new folder on your computer (for example, `DeepSeek-Migration`).
2. Extract your **DeepSeek export `.zip`** into that folder (you should see a `chat_sessions` folder inside it).
3. Download this repository (**Code → Download ZIP**) and extract `build_gemini_import.py` (and optionally `run_windows.bat` or `run_mac.command`) into that **exact same folder** right next to `chat_sessions`.

### 4. Run the Converter
- **Windows:** Double-click `build_gemini_import.py` (or `run_windows.bat`).
- **Mac / Linux:** Double-click `run_mac.command` *(first time: right-click → Open)*, or open Terminal in that folder and run `python3 build_gemini_import.py`.

The script will ask you two simple questions:
1. **How to handle images & attachments:**
   - Type **`LOCAL`** for **100% offline** storage. The script copies all images/files into an `htdocs_upload` folder and puts a clean, copyable local file path on its own line in each message (just triple-click the path, copy it, and paste it into your browser or file explorer).
   - Or enter a **custom folder path** (like `D:\DS_Backup`) to store your attachments on another drive.
   - Or paste a **web hosting URL** (like `https://yourdomain.com/ds_archive`) if you plan to upload the `htdocs_upload` folder to your own web space so images open via web links.
2. **Persona & Style Continuity:**
   - Type **`Y`** if you want Gemini to continue in the same tone and style as your original DeepSeek chats, or **`N`** to leave the chats untouched.

Review the summary shown on screen, type **`START`**, and press Enter.

### 5. (Optional) Upload Your Images — Only If You Chose a Web URL
- If you typed `LOCAL` or a local folder path in Step 4, **skip this step**—everything works offline on your computer.
- If you entered a web hosting URL, upload the contents of the generated `htdocs_upload` folder to that directory on your web server (using an FTP client like FileZilla is recommended for large folders).

### 6. Import into Gemini
1. Open [gemini.google.com](https://gemini.google.com) and click **Settings & help** in the bottom-left corner.
2. Under **Data & privacy**, click **Import memory to Gemini**.
3. **Test first:** Upload `test_attachment_chat.zip` to verify that a single sample chat looks good.
4. **Full import:** Upload `import_all_chats.zip` (up to 5 GB) to import all of your conversations in one batch.

![Gemini Import memory to Gemini](assets/gemini-import.png)
