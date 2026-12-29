import io
import os
import subprocess
import sys
import tempfile
import uuid
from flask import Flask, jsonify, request, send_file
from flask_cors import CORS

app = Flask(__name__)
CORS(app)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
NUNIF_DIR = os.environ.get("NUNIF_DIR", os.path.join(BASE_DIR, "nunif"))


@app.route("/api/health", methods=["GET"])
def health_check():
    cli_path = os.path.join(NUNIF_DIR, "waifu2x", "cli.py")
    return jsonify({
        "status": "ok",
        "python": sys.executable,
        "nunif_dir": NUNIF_DIR,
        "waifu2x_cli_exists": os.path.exists(cli_path),
    })


@app.route("/api/upscale", methods=["POST"])
def upscale_image():
    if "image" not in request.files:
        return jsonify({"error": "File gambar tidak ditemukan"}), 400

    file = request.files["image"]
    if not file.filename:
        return jsonify({"error": "Nama file kosong"}), 400

    scale = request.form.get("scale", "2")
    noise = request.form.get("noise", "1")
    style = request.form.get("style", "art")

    if scale == "4":
        method = "noise_scale4x" if noise != "-1" else "scale4x"
    else:
        method = "noise_scale" if noise != "-1" else "scale"

    if not os.path.isdir(NUNIF_DIR):
        return jsonify({
            "error": "Folder nunif tidak ditemukan",
            "nunif_dir": NUNIF_DIR,
        }), 500

    tmpdir = tempfile.mkdtemp(prefix="nunif_")
    input_path = None
    output_path = None

    try:
        uid = str(uuid.uuid4())
        ext = os.path.splitext(file.filename)[1] or ".png"
        input_path = os.path.join(tmpdir, f"{uid}{ext}")
        output_path = os.path.join(tmpdir, f"{uid}_out.png")

        file.save(input_path)

        env = os.environ.copy()
        existing_pp = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = NUNIF_DIR if not existing_pp else f"{NUNIF_DIR}{os.pathsep}{existing_pp}"

        cmd = [
            sys.executable, "-m", "waifu2x.cli",
            "--method", method,
            "--noise-level", str(noise),
            "--style", style,
            "--input", input_path,
            "--output", output_path,
        ]

        subprocess.run(
            cmd,
            cwd=NUNIF_DIR,
            env=env,
            capture_output=True,
            text=True,
            check=True,
        )

        if not os.path.exists(output_path):
            return jsonify({"error": "File output tidak ditemukan"}), 500

        with open(output_path, "rb") as f:
            img_bytes = io.BytesIO(f.read())
        img_bytes.seek(0)

        return send_file(
            img_bytes,
            mimetype="image/png",
            as_attachment=False,
            download_name="upscaled-nunif.png",
        )
    except subprocess.CalledProcessError as e:
        return jsonify({
            "error": "Proses nunif gagal",
            "details": (e.stderr or e.stdout or "").strip(),
        }), 500
    except Exception as e:
        return jsonify({
            "error": "Terjadi kesalahan internal pada server",
            "details": str(e),
        }), 500
    finally:
        for path in (input_path, output_path):
            if path and os.path.exists(path):
                try:
                    os.remove(path)
                except OSError:
                    pass
        try:
            os.rmdir(tmpdir)
        except OSError:
            pass


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)