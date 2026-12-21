import os
import uuid
import time
import base64
import traceback
from pathlib import Path
from io import BytesIO
import shutil

from flask import Flask, render_template, request, url_for, send_from_directory, jsonify
from werkzeug.utils import secure_filename

# image libs
import cv2
import numpy as np
from PIL import Image

from recolor import Core

# ----- Config -----
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
UPLOAD_DIR = os.path.join(BASE_DIR, "static", "uploads")
RESULT_DIR = os.path.join(BASE_DIR, "static", "results")
ALLOWED_EXT = {"png", "jpg", "jpeg", "bmp", "webp"}
KEEP_SECONDS = 60 * 60 * 6  # cleanup older than 6 hours

os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(RESULT_DIR, exist_ok=True)

app = Flask(__name__)
app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 1  # dev friendly


# ---------------- utilities ----------------
def allowed_filename(fn: str):
    ext = fn.rsplit(".", 1)[-1].lower() if "." in fn else ""
    return ext in ALLOWED_EXT


def cleanup_old_files():
    now = time.time()
    for d in (UPLOAD_DIR, RESULT_DIR):
        for p in Path(d).iterdir():
            try:
                if p.is_file() and (now - p.stat().st_mtime) > KEEP_SECONDS:
                    p.unlink()
            except Exception:
                pass


# ---------------- Routes ----------------
@app.route("/")
def index():
    return render_template("index.html")




# ---------------- Ishihara-style color vision screening quiz ----------------
@app.route("/quiz")
def quiz():
    """Educational color-vision screening quiz; not a medical diagnosis."""
    return render_template("quiz.html")


@app.route("/after", methods=["POST"])
def after():
    """
    Handles upload form (file input name 'file1').
    Returns after.html with orig_url and corrected_url (or error message).
    """
    try:
        cleanup_old_files()

        # Validate upload
        if "file1" not in request.files:
            return render_template("after.html", orig_url="", corrected_url="", error="No file uploaded"), 400

        f = request.files["file1"]
        if not f or f.filename == "":
            return render_template("after.html", orig_url="", corrected_url="", error="No file selected"), 400

        orig_name = secure_filename(f.filename)
        if not allowed_filename(orig_name):
            return render_template("after.html", orig_url="", corrected_url="", error="File type not allowed"), 400

        # Save uploaded file
        uid = uuid.uuid4().hex
        in_name = f"{uid}_orig_{orig_name}"
        in_path = os.path.join(UPLOAD_DIR, in_name)
        f.save(in_path)

        # read optional form fields
        mode = (request.form.get("mode") or "auto").lower()
        try:
            intensity = float(request.form.get("intensity", 0.9))
        except:
            intensity = 0.9
        intensity = max(0.0, min(1.0, intensity))

        # prepare corrected filename
        out_name = f"{uid}_corrected.jpg"
        out_path = os.path.join(RESULT_DIR, out_name)

        # If explicit non-auto mode requested -> apply that mapping
        if mode in ("protanopia", "deuteranopia", "tritanopia"):
            prot = 0.0
            deut = 0.0
            trit = 0.0
            if mode == "protanopia":
                prot = intensity
            elif mode == "deuteranopia":
                deut = intensity
            elif mode == "tritanopia":
                trit = intensity

            try:
                Core.correct(input_path=in_path,
                             protanopia_degree=prot,
                             deutranopia_degree=deut,
                             return_type="save",
                             save_path=out_path)
            except Exception:
                traceback.print_exc()
                # fallback: copy original so UI still shows something
                try:
                    shutil.copyfile(in_path, out_path)
                except Exception:
                    traceback.print_exc()

            return render_template("after.html",
                                   orig_url=url_for("static", filename=f"uploads/{in_name}"),
                                   corrected_url=url_for("static", filename=f"results/{out_name}"),
                                   mode=mode, intensity=intensity)

        # AUTO mode: try a few candidate corrections and pick best by simple heuristic
        trials = [
            ("protanopia", 0.9, 0.0),
            ("deuteranopia", 0.0, 0.9),
            ("balanced", 0.5, 0.5),
        ]
        candidates = []
        for tag, prot_val, deut_val in trials:
            candidate_name = f"{uid}_auto_{tag}_{uuid.uuid4().hex[:8]}.jpg"
            candidate_path = os.path.join(RESULT_DIR, candidate_name)
            try:
                Core.correct(input_path=in_path,
                             protanopia_degree=prot_val,
                             deutranopia_degree=deut_val,
                             return_type="save",
                             save_path=candidate_path)
                # score: saturation STD as proxy of chroma variation (higher -> more contrast)
                img = cv2.imread(candidate_path)
                if img is None:
                    score = -1.0
                else:
                    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
                    s = hsv[:, :, 1].astype(float)
                    score = float(np.std(s))
                candidates.append((score, candidate_name))
            except Exception:
                traceback.print_exc()
                # remove candidate file if partially written
                try:
                    if os.path.exists(candidate_path):
                        os.remove(candidate_path)
                except Exception:
                    pass
                continue

        if not candidates:
            # fallback: copy original to results
            try:
                shutil.copyfile(in_path, out_path)
                return render_template("after.html",
                                       orig_url=url_for("static", filename=f"uploads/{in_name}"),
                                       corrected_url=url_for("static", filename=f"results/{out_name}"),
                                       mode="original")
            except Exception:
                traceback.print_exc()
                return render_template("after.html", orig_url="", corrected_url="", error="Processing failed"), 500

        # choose best candidate
        candidates.sort(key=lambda x: x[0], reverse=True)
        best_name = candidates[0][1]

        return render_template("after.html",
                               orig_url=url_for("static", filename=f"uploads/{in_name}"),
                               corrected_url=url_for("static", filename=f"results/{best_name}"),
                               mode="auto")

    except Exception as e:
        traceback.print_exc()
        return render_template("after.html", orig_url="", corrected_url="", error=str(e)), 500


@app.route("/webcam", methods=["POST"])
def webcam_api():
    """
    Accepts either:
      - multipart file under key 'frame' (FileStorage)
      - or form field 'data' containing data-uri (data:image/jpeg;base64,...)
    Returns JSON: {ok: True, image: "data:image/jpeg;base64, ..."} with corrected preview.
    """
    try:
        cleanup_old_files()
        in_path = None
        uid = uuid.uuid4().hex

        if "frame" in request.files:
            f = request.files["frame"]
            if f and f.filename:
                fname = secure_filename(f.filename)
                in_path = os.path.join(UPLOAD_DIR, f"{uid}_{fname}")
                f.save(in_path)
        else:
            data = request.form.get("data")
            if data and data.startswith("data:"):
                header, b64 = data.split(",", 1)
                raw = base64.b64decode(b64)
                in_path = os.path.join(UPLOAD_DIR, f"{uid}_frame.jpg")
                with open(in_path, "wb") as fh:
                    fh.write(raw)

        if not in_path or not os.path.exists(in_path):
            return jsonify(ok=False, error="no_frame"), 400

        out_name = f"{uid}_webcam_preview.jpg"
        out_path = os.path.join(RESULT_DIR, out_name)

        # quick correction for preview (adjust params if needed)
        try:
            Core.correct(input_path=in_path,
                         protanopia_degree=0.9,
                         deutranopia_degree=0.0,
                         return_type="save",
                         save_path=out_path)
        except Exception:
            traceback.print_exc()
            # fallback: copy frame to result
            try:
                shutil.copyfile(in_path, out_path)
            except Exception:
                traceback.print_exc()

        with open(out_path, "rb") as fh:
            b = fh.read()
        data_uri = "data:image/jpeg;base64," + base64.b64encode(b).decode("ascii")

        # remove input frame (keep output for download)
        try:
            os.remove(in_path)
        except Exception:
            pass

        return jsonify(ok=True, image=data_uri)

    except Exception as e:
        traceback.print_exc()
        return jsonify(ok=False, error=str(e)), 500


@app.route("/download/<path:filename>")
def download_file(filename):
    # serve from results dir
    if ".." in filename or filename.startswith("/"):
        return "Invalid filename", 400
    safe = secure_filename(filename)
    return send_from_directory(RESULT_DIR, safe, as_attachment=True)


if __name__ == "__main__":
    print("Starting ColorVision server...")
    app.run(debug=True)
