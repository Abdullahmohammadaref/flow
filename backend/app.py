import io
import os
import tempfile
import zipfile
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS

from flow import analyze

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_STATIC_DIR = BASE_DIR / "static_dist"
FALLBACK_STATIC_DIR = BASE_DIR.parent / "frontend" / "dist"
STATIC_DIR = DEFAULT_STATIC_DIR if DEFAULT_STATIC_DIR.exists() else FALLBACK_STATIC_DIR

MAX_UPLOAD_BYTES = 25 * 1024 * 1024  # 25 MB
MAX_UNCOMPRESSED_BYTES = 100 * 1024 * 1024  # 100 MB
MAX_FILE_COUNT = 500

app = Flask(__name__, static_folder=str(STATIC_DIR), static_url_path="")
app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_BYTES
CORS(app)


def _is_safe_member_path(base_dir: Path, member_name: str) -> bool:
    if not member_name or member_name.startswith(("/", "\\")):
        return False
    normalized = member_name.replace("\\", "/")
    parts = Path(normalized).parts
    if ".." in parts:
        return False
    target_path = (base_dir / normalized).resolve()
    try:
        target_path.relative_to(base_dir.resolve())
    except ValueError:
        return False
    return True


def _extract_safe_py_zip_bytes(upload_bytes: bytes) -> bytes:
    with zipfile.ZipFile(io.BytesIO(upload_bytes)) as src_zip:
        members = src_zip.infolist()
        if len(members) > MAX_FILE_COUNT:
            raise ValueError(f"Zip archive contains too many entries (max {MAX_FILE_COUNT}).")

        total_uncompressed = 0
        for info in members:
            if not _is_safe_member_path(Path("."), info.filename):
                raise ValueError(f"Unsafe path detected in zip archive: {info.filename}")
            total_uncompressed += info.file_size
            if total_uncompressed > MAX_UNCOMPRESSED_BYTES:
                raise ValueError("Uncompressed zip size exceeds the 100 MB limit.")

        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir).resolve()
            extracted_files = []

            for info in members:
                if info.is_dir():
                    continue
                if not _is_safe_member_path(tmp_path, info.filename):
                    raise ValueError(f"Unsafe path detected in zip archive: {info.filename}")

                normalized = info.filename.replace("\\", "/")
                if not normalized.endswith(".py"):
                    continue
                if any(skip in normalized for skip in ("venv", "__pycache__", "__version__.py", "__about__.py")):
                    continue

                dest_path = (tmp_path / normalized).resolve()
                dest_path.parent.mkdir(parents=True, exist_ok=True)
                with src_zip.open(info) as src_file, open(dest_path, "wb") as dst_file:
                    dst_file.write(src_file.read())
                extracted_files.append((normalized, dest_path))

            if not extracted_files:
                raise ValueError("No valid Python (.py) files were found in the uploaded zip.")

            out_buffer = io.BytesIO()
            with zipfile.ZipFile(out_buffer, mode="w", compression=zipfile.ZIP_DEFLATED) as out_zip:
                for rel_name, abs_path in extracted_files:
                    out_zip.write(abs_path, arcname=rel_name)
            return out_buffer.getvalue()


@app.errorhandler(413)
def handle_file_too_large(_err):
    return jsonify({"error": "Uploaded file exceeds the 25 MB limit."}), 413


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok"}), 200


@app.route("/analyze", methods=["POST"])
def analyze_upload():
    if "file" not in request.files:
        return jsonify({"error": "Missing file field in form data."}), 400

    uploaded = request.files["file"]
    if not uploaded or not uploaded.filename:
        return jsonify({"error": "No file selected."}), 400

    if not uploaded.filename.lower().endswith(".zip"):
        return jsonify({"error": "Only .zip files are supported."}), 400

    try:
        raw_bytes = uploaded.read()
        safe_zip_bytes = _extract_safe_py_zip_bytes(raw_bytes)
        result = analyze(safe_zip_bytes)
        return jsonify(result), 200
    except zipfile.BadZipFile:
        return jsonify({"error": "The uploaded file is not a valid .zip archive."}), 400
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception:
        return jsonify({"error": "Failed to analyze the uploaded project."}), 500


@app.route("/", defaults={"path": ""})
@app.route("/<path:path>")
def serve_frontend(path: str):
    if app.static_folder and path:
        candidate = Path(app.static_folder) / path
        if candidate.is_file():
            return send_from_directory(app.static_folder, path)
    if app.static_folder and (Path(app.static_folder) / "index.html").is_file():
        return send_from_directory(app.static_folder, "index.html")
    return jsonify({"error": "Frontend build not found."}), 404


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 7860)), debug=False)
