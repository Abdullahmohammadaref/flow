import io
import os
import re
import stat
import tempfile
import zipfile
from pathlib import Path
from urllib.parse import quote, urlparse

import requests
from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS

from flow import analyze

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_STATIC_DIR = BASE_DIR / "static_dist"
FALLBACK_STATIC_DIR = BASE_DIR.parent / "frontend" / "dist"
STATIC_DIR = DEFAULT_STATIC_DIR if DEFAULT_STATIC_DIR.exists() else FALLBACK_STATIC_DIR
SAMPLE_PROJECT_DIR = BASE_DIR / "sample_project"

MAX_UPLOAD_BYTES = 25 * 1024 * 1024  # 25 MB
MAX_UNCOMPRESSED_BYTES = 100 * 1024 * 1024  # 100 MB
MAX_FILE_COUNT = 500
CHUNK_SIZE = 64 * 1024  # 64 KB

GITHUB_SEGMENT_RE = re.compile(r"^[A-Za-z0-9_.-]+$")
GITHUB_REF_RE = re.compile(r"^[A-Za-z0-9_./-]+$")

_sample_graph_cache = None

app = Flask(__name__, static_folder=str(STATIC_DIR), static_url_path="")
app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_BYTES
CORS(app)


class ZipSizeLimitError(Exception):
    pass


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


def _is_symlink(info: zipfile.ZipInfo) -> bool:
    mode = info.external_attr >> 16
    return stat.S_ISLNK(mode)


def _strip_leading_dir(normalized_path: str) -> str:
    if "/" in normalized_path:
        return normalized_path.split("/", 1)[1]
    return normalized_path


def _analyze_zip_stream(zip_bytes: bytes, strip_top_dir: bool = False):
    if len(zip_bytes) > MAX_UPLOAD_BYTES:
        raise ZipSizeLimitError("Archive exceeds the 25 MB limit.")

    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as src_zip:
        members = src_zip.infolist()
        if len(members) > MAX_FILE_COUNT:
            raise ZipSizeLimitError(f"Zip archive contains too many entries (max {MAX_FILE_COUNT}).")

        total_uncompressed = 0
        for info in members:
            if _is_symlink(info):
                raise ValueError(f"Symlinks are not allowed in zip archive: {info.filename}")
            if not _is_safe_member_path(Path("."), info.filename):
                raise ValueError(f"Unsafe path detected in zip archive: {info.filename}")
            total_uncompressed += info.file_size
            if total_uncompressed > MAX_UNCOMPRESSED_BYTES:
                raise ZipSizeLimitError("Uncompressed zip size exceeds the 100 MB limit.")

        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir).resolve()
            extracted_files = []

            for info in members:
                if info.is_dir():
                    continue
                if not _is_safe_member_path(tmp_path, info.filename):
                    raise ValueError(f"Unsafe path detected in zip archive: {info.filename}")

                normalized = info.filename.replace("\\", "/")
                if strip_top_dir:
                    normalized = _strip_leading_dir(normalized)
                if not normalized or not normalized.endswith(".py"):
                    continue
                if any(skip in normalized for skip in ("venv", "__pycache__", "__version__.py", "__about__.py")):
                    continue

                dest_path = (tmp_path / normalized).resolve()
                try:
                    dest_path.relative_to(tmp_path)
                except ValueError:
                    raise ValueError(f"Unsafe path detected in zip archive: {info.filename}")

                dest_path.parent.mkdir(parents=True, exist_ok=True)
                with src_zip.open(info) as src_file, open(dest_path, "wb") as dst_file:
                    dst_file.write(src_file.read())
                extracted_files.append((normalized, dest_path))

            if not extracted_files:
                raise ValueError("No Python (.py) files found in the project.")

            out_buffer = io.BytesIO()
            with zipfile.ZipFile(out_buffer, mode="w", compression=zipfile.ZIP_DEFLATED) as out_zip:
                for rel_name, abs_path in extracted_files:
                    out_zip.write(abs_path, arcname=rel_name)
            return analyze(out_buffer.getvalue())


def _parse_github_url(raw_url: str):
    if not raw_url or not isinstance(raw_url, str):
        raise ValueError("Please provide a valid GitHub repository URL.")

    parsed = urlparse(raw_url.strip())
    if parsed.scheme != "https":
        raise ValueError("Only https://github.com repository URLs are allowed.")
    if parsed.hostname not in ("github.com", "www.github.com"):
        raise ValueError("Only github.com repository URLs are allowed.")
    if parsed.username or parsed.password:
        raise ValueError("URL credentials are not allowed.")
    if parsed.port not in (None, 443):
        raise ValueError("Non-default ports are not allowed.")
    if parsed.query:
        raise ValueError("Query strings are not allowed in the repository URL.")

    parts = [p for p in parsed.path.split("/") if p]
    if len(parts) < 2:
        raise ValueError("URL must be in the format https://github.com/owner/repo")

    owner = parts[0]
    repo = parts[1][:-4] if parts[1].endswith(".git") else parts[1]

    if not GITHUB_SEGMENT_RE.match(owner) or not GITHUB_SEGMENT_RE.match(repo):
        raise ValueError("Invalid GitHub owner or repository name.")

    ref = None
    if len(parts) >= 4 and parts[2] == "tree":
        ref_candidate = "/".join(parts[3:])
        if ".." in ref_candidate or not GITHUB_REF_RE.match(ref_candidate):
            raise ValueError("Invalid Git branch or ref name.")
        ref = ref_candidate
    elif len(parts) > 2:
        raise ValueError("URL must be https://github.com/owner/repo or include /tree/<branch>.")

    return owner, repo, ref


def _is_allowed_redirect_host(hostname: str | None) -> bool:
    if not hostname:
        return False
    host = hostname.lower()
    return host == "github.com" or host.endswith(".github.com")


def _build_sample_zip_bytes() -> bytes:
    if not SAMPLE_PROJECT_DIR.is_dir():
        raise FileNotFoundError("Bundled sample project directory not found.")

    out_buffer = io.BytesIO()
    with zipfile.ZipFile(out_buffer, mode="w", compression=zipfile.ZIP_DEFLATED) as out_zip:
        for py_file in sorted(SAMPLE_PROJECT_DIR.rglob("*.py")):
            rel_name = py_file.relative_to(SAMPLE_PROJECT_DIR).as_posix()
            out_zip.write(py_file, arcname=rel_name)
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
        result = _analyze_zip_stream(raw_bytes, strip_top_dir=False)
        return jsonify(result), 200
    except zipfile.BadZipFile:
        return jsonify({"error": "The uploaded file is not a valid .zip archive."}), 400
    except ZipSizeLimitError as exc:
        return jsonify({"error": str(exc)}), 413
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception:
        app.logger.exception("Failed to analyze uploaded zip project")
        return jsonify({"error": "Failed to analyze the uploaded project."}), 500


@app.route("/analyze-github", methods=["POST"])
def analyze_github():
    payload = request.get_json(silent=True) or {}
    raw_url = payload.get("url", "")

    try:
        owner, repo, ref = _parse_github_url(raw_url)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    zipball_url = f"https://api.github.com/repos/{owner}/{repo}/zipball"
    if ref:
        zipball_url = f"{zipball_url}/{quote(ref, safe='/')}"

    headers = {
        "User-Agent": "flow-analyzer",
        "Accept": "application/vnd.github+json",
    }
    github_token = os.getenv("GITHUB_TOKEN")
    if github_token:
        headers["Authorization"] = f"Bearer {github_token}"

    try:
        with requests.get(
            zipball_url,
            headers=headers,
            stream=True,
            timeout=(10, 30),
            allow_redirects=True,
        ) as resp:
            if resp.status_code == 404:
                return jsonify({"error": "Repository or branch not found (or it is private)."}), 404
            if resp.status_code == 429 or (
                resp.status_code == 403 and resp.headers.get("X-RateLimit-Remaining") == "0"
            ):
                return jsonify({"error": "GitHub API rate limit exceeded. Please try again later."}), 429
            if resp.status_code == 403:
                return jsonify({"error": "Access to this GitHub repository was denied."}), 403
            if resp.status_code != 200:
                return jsonify({"error": f"GitHub download failed (HTTP {resp.status_code})."}), 502

            final_parsed = urlparse(resp.url)
            if final_parsed.scheme != "https" or not _is_allowed_redirect_host(final_parsed.hostname):
                return jsonify({"error": "Unexpected redirect host from GitHub."}), 502

            buffer = io.BytesIO()
            total = 0
            for chunk in resp.iter_content(chunk_size=CHUNK_SIZE):
                if not chunk:
                    continue
                total += len(chunk)
                if total > MAX_UPLOAD_BYTES:
                    return jsonify({"error": "Repository archive exceeds the 25 MB limit."}), 413
                buffer.write(chunk)

        result = _analyze_zip_stream(buffer.getvalue(), strip_top_dir=True)
        return jsonify(result), 200
    except requests.Timeout:
        return jsonify({"error": "Timed out while downloading from GitHub."}), 504
    except requests.RequestException:
        return jsonify({"error": "Failed to download repository from GitHub."}), 502
    except zipfile.BadZipFile:
        return jsonify({"error": "Downloaded GitHub archive is not a valid .zip file."}), 502
    except ZipSizeLimitError as exc:
        return jsonify({"error": str(exc)}), 413
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception:
        app.logger.exception("Failed to analyze GitHub repository: %s", raw_url)
        return jsonify({"error": "Failed to analyze the GitHub repository."}), 500


@app.route("/analyze/sample", methods=["POST"])
def analyze_sample():
    global _sample_graph_cache
    try:
        if _sample_graph_cache is None:
            sample_zip_bytes = _build_sample_zip_bytes()
            _sample_graph_cache = analyze(sample_zip_bytes)
        return jsonify(_sample_graph_cache), 200
    except Exception:
        app.logger.exception("Failed to analyze bundled sample project")
        return jsonify({"error": "Failed to analyze the sample project."}), 500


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
