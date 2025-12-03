import tempfile
from io import BytesIO
from pathlib import Path

from flask import Flask, render_template, request, send_file
from werkzeug.utils import secure_filename

from report_generator import ReportGenerationError, generate_report


DOC_TYPES = [
    ("laudo_quadrado", "Laudo de Inspeção (quadrado)"),
    ("laudo_retangular", "Laudo de Inspeção (retangular)"),
    ("laudo_gut", "Laudo de Inspeção com GUT"),
    ("relatorio_manutencao", "Relatório de manutenção"),
]

app = Flask(__name__)


@app.get("/")
def index():
    return render_template("index.html", doc_types=DOC_TYPES, error=None, success=None)


@app.post("/generate")
def generate():
    nome_emp = request.form.get("nome_emp", "").strip()
    endereco = request.form.get("endereco", "").strip()
    doc_type = request.form.get("doc_type", "").strip()
    start_page = int(request.form.get("start_page", "1"))

    planilha = request.files.get("planilha")
    photos = request.files.getlist("photos")

    if not planilha or planilha.filename == "":
        return render_template("index.html", doc_types=DOC_TYPES, error="Envie a planilha Excel.", success=None), 400
    if not photos or all(photo.filename == "" for photo in photos):
        return render_template("index.html", doc_types=DOC_TYPES, error="Envie ao menos uma foto.", success=None), 400
    if not doc_type:
        return render_template("index.html", doc_types=DOC_TYPES, error="Selecione o tipo de documento.", success=None), 400

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        planilha_path = tmp_path / secure_filename(planilha.filename)
        planilha.save(planilha_path)

        photo_paths = []
        for photo in photos:
            if not photo.filename:
                continue
            safe_name = secure_filename(photo.filename)
            dest = tmp_path / safe_name
            photo.save(dest)
            photo_paths.append(dest)

        output_path = tmp_path / "ERF.pdf"

        try:
            generate_report(
                planilha_path=planilha_path,
                photos=photo_paths,
                output_path=output_path,
                doc_type=doc_type,
                nome_emp=nome_emp,
                endereco=endereco,
                start_page=start_page,
                temp_dir=tmp_path,
            )
        except ReportGenerationError as exc:
            return render_template("index.html", doc_types=DOC_TYPES, error=str(exc), success=None), 400
        except Exception as exc:  # noqa: BLE001
            return render_template("index.html", doc_types=DOC_TYPES, error=f"Erro inesperado: {exc}", success=None), 500

        payload = BytesIO(output_path.read_bytes())
        payload.seek(0)
        return send_file(payload, as_attachment=True, download_name=f"ERF-{doc_type}.pdf", mimetype="application/pdf")


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)
