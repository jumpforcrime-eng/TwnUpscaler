import os
import subprocess
import tempfile
import uuid
from flask import Flask, request, send_file, jsonify
from flask_cors import CORS

app = Flask(__name__)
CORS(app)

# Sesuaikan path ini dengan lokasi folder hasil clone https://github.com/nagadomi/nunif
NUNIF_DIR = os.environ.get("NUNIF_DIR", os.path.join(os.path.dirname(__file__), "nunif"))


@app.route("/api/upscale", methods=["POST"])
def upscale_image():
    if "image" not in request.files:
        return jsonify({"error": "File gambar tidak ditemukan"}), 400

    file = request.files["image"]
    if file.filename == "":
        return jsonify({"error": "Nama file kosong"}), 400

    scale = request.form.get("scale", "2")
    noise = request.form.get("noise", "1")
    style = request.form.get("style", "art")

    method = "scale" if scale == "2" else "scale4x"
    if noise != "-1":
        method = "noise_scale" if scale == "2" else "noise_scale4x"

    with tempfile.TemporaryDirectory() as tmpdir:
        uid = str(uuid.uuid4())
        ext = os.path.splitext(file.filename)[1] or ".png"
        input_path = os.path.join(tmpdir, f"{uid}{ext}")
        output_path = os.path.join(tmpdir, f"{uid}_out.png")

        file.save(input_path)

        cmd = [
            "python3", "-m", "waifu2x.cli",
            "--method", method,
            "--noise-level", str(noise),
            "--style", style,
            "--input", input_path,
            "--output", output_path,
        ]

        try:
            result = subprocess.run(
                cmd,
                cwd=NUNIF_DIR,
                capture_output=True,
                text=True,
                check=True,
            )
        except subprocess.CalledProcessError as e:
            return jsonify({
                "error": "Proses nunif gagal",
                "details": e.stderr or e.stdout
            }), 500

        if not os.path.exists(output_path):
            return jsonify({"error": "File output tidak ditemukan"}), 500

        return send_file(output_path, mimetype="image/png")


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
