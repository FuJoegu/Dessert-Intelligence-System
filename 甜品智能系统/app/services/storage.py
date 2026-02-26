import os
import time
from werkzeug.utils import secure_filename


def ensure_upload_folder(path):
    os.makedirs(path, exist_ok=True)


def save_image(file_storage, upload_folder):
    if not file_storage or file_storage.filename == "":
        return None

    ensure_upload_folder(upload_folder)
    timestamp = int(time.time() * 1000)
    filename = secure_filename(file_storage.filename)
    name, ext = os.path.splitext(filename)
    safe_name = f"{name}_{timestamp}{ext}" if ext else f"{name}_{timestamp}"
    file_path = os.path.join(upload_folder, safe_name)
    file_storage.save(file_path)
    return safe_name


def remove_image(filename, upload_folder):
    if not filename:
        return
    try:
        file_path = os.path.join(upload_folder, filename)
        if os.path.exists(file_path):
            os.remove(file_path)
    except OSError:
        pass
