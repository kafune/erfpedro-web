from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Sequence

from PIL import Image

import pandas as pd
from fpdf import FPDF


ALLOWED_EXTS = {".jpg", ".jpeg", ".png", ".jfif"}


class ReportGenerationError(Exception):
    pass


@dataclass
class PhotoLookup:
    by_name: Dict[str, Path]
    by_stem: Dict[str, Path]

    def resolve(self, name: str) -> Path:
        """Resolve a name (with or without extension) to a saved photo path."""
        if not name:
            raise ReportGenerationError("Nome da imagem vazio na planilha.")

        raw = str(name).strip()
        lowered = raw.lower()
        stem = Path(raw).stem.lower()

        candidates: List[str] = []
        if Path(raw).suffix:
            candidates.append(lowered)
        for ext in ALLOWED_EXTS:
            candidates.append(f"{stem}{ext}")

        for candidate in candidates:
            if candidate in self.by_name:
                return self.by_name[candidate]
        if stem in self.by_stem:
            return self.by_stem[stem]
        raise ReportGenerationError(f"Imagem '{raw}' não encontrada nos arquivos enviados.")


def normalize_image(source: Path, temp_dir: Path) -> Path:
    """Ensure image is 8-bit RGB; convert 16-bit and keep dimensions."""
    with Image.open(source) as img:
        mode = img.mode
        # Pillow modes starting with I;16 or containing 16 are 16-bit
        needs_convert = "16" in mode or mode.startswith("I;") or mode not in ("RGB", "L", "P", "CMYK")
        if needs_convert:
            rgb = img.convert("RGB")
            dest = temp_dir / f"{source.stem}.jpg"
            rgb.save(dest, format="JPEG", quality=95)
            return dest
    return source


def build_photo_lookup(photo_paths: Iterable[Path], temp_dir: Path) -> PhotoLookup:
    by_name: Dict[str, Path] = {}
    by_stem: Dict[str, Path] = {}
    for path in photo_paths:
        processed = normalize_image(path, temp_dir)
        lowered_name = processed.name.lower()
        by_name[lowered_name] = processed
        by_stem[processed.stem.lower()] = processed
    return PhotoLookup(by_name=by_name, by_stem=by_stem)


def split_address(address: str) -> List[str]:
    lines = [line.strip() for line in address.splitlines() if line.strip()]
    return lines[:3]


class PdfCanvas:
    """Small helper around FPDF to centralize the repetitive drawing pieces."""

    def __init__(self, pdf: FPDF, nome_emp: str, endereco: Sequence[str]):
        self.pdf = pdf
        self.nome_emp = nome_emp
        self.endereco = list(endereco)

    def add_page_with_header(self, bar_title: str | None, page_number: int, bar_color=(47, 11, 97)):
        self.pdf.add_page()
        self._title()
        self._logo()
        if bar_title:
            self._bar(bar_title, color=bar_color)
        self._page_number(page_number)

    def _title(self):
        self.pdf.set_xy(0.0, 5.0)
        self.pdf.set_font("Helvetica", "B", 12)
        self.pdf.set_text_color(0, 0, 0)
        if not self.nome_emp:
            raise ReportGenerationError("Informe o nome do empreendimento.")
        self.pdf.cell(w=210.0, h=8.0, align="C", txt=self.nome_emp, border=0)

        self.pdf.set_font("Helvetica", "", 11)
        base_y = 15.0
        line_height = 6.5
        for index, line in enumerate(self.endereco):
            self.pdf.set_xy(0.0, base_y + (index * line_height))
            self.pdf.cell(w=210.0, h=line_height, align="C", txt=line, border=0)

    def _logo(self):
        self.pdf.set_xy(6.0, 0.0)
        logo = Path("assets/CDE.png")
        if logo.exists():
            self.pdf.image(str(logo), link="", type="", w=250 / 6, h=250 / 6)

    def _bar(self, ambiente: str, color=(47, 11, 97)):
        self.pdf.set_fill_color(*color)
        self.pdf.rect(8.0, 35.0, 193.0, 7.00, "F")
        self.pdf.set_xy(9.0, 35.4)
        self.pdf.set_font("Helvetica", "B", 14)
        self.pdf.set_text_color(255, 255, 255)
        self.pdf.cell(txt=str(ambiente), border=0, align="C", w=193.0, h=7.0)

    def _page_number(self, number: int):
        self.pdf.set_xy(196.0, 292.0)
        self.pdf.set_font("Helvetica", "", 10)
        self.pdf.set_text_color(0, 0, 0)
        self.pdf.cell(txt=str(number), border=0, w=10)

    def text(self, text: str, x: float, y: float, fontsize: int, bold: str = "", r: int = 0, g: int = 0, b: int = 0):
        self.pdf.set_xy(x, y)
        self.pdf.set_font("Helvetica", bold, fontsize)
        self.pdf.set_text_color(r, g, b)
        self.pdf.cell(txt=str(text), border=0, w=10)

    def multiline(self, text: str, x: float, y: float, fontsize: int, w: float, h: float = 3.4, bold: str = "", r: int = 0, g: int = 0, b: int = 0, align: str = "J"):
        self.pdf.set_xy(x, y)
        self.pdf.set_font("Helvetica", bold, fontsize)
        self.pdf.set_text_color(r, g, b)
        self.pdf.multi_cell(txt=str(text), border=0, h=h, w=w, align=align)

    def logo_gtp(self):
        self.pdf.set_xy(14.0, 5.0)
        logo = Path("assets/logoGTP.png")
        if logo.exists():
            self.pdf.image(str(logo), link="", type="", w=38.0, h=10.0)


def generate_report(
    *,
    planilha_path: Path,
    photos: Iterable[Path],
    output_path: Path,
    doc_type: str,
    nome_emp: str,
    endereco: str,
    start_page: int = 1,
    temp_dir: Path | None = None,
):
    df = pd.read_excel(planilha_path)
    pdf = FPDF()
    pdf.set_auto_page_break(auto=False)

    address_lines = split_address(endereco)
    canvas = PdfCanvas(pdf, nome_emp, address_lines)
    lookup = build_photo_lookup(photos, temp_dir or planilha_path.parent)

    normalized_type = doc_type.lower()
    if normalized_type == "laudo_quadrado":
        _render_laudo_quadrado(df, canvas, lookup, start_page)
    elif normalized_type == "laudo_retangular":
        _render_laudo_retangular(df, canvas, lookup, start_page)
    elif normalized_type == "laudo_gut":
        _render_laudo_gut(df, canvas, lookup, start_page)
    elif normalized_type == "relatorio_manutencao":
        _render_relatorio_manutencao(df, canvas, lookup, start_page)
    else:
        raise ReportGenerationError(f"Tipo de documento não suportado: {doc_type}")

    pdf.output(str(output_path))


def _render_laudo_quadrado(df: pd.DataFrame, canvas: PdfCanvas, lookup: PhotoLookup, start_page: int):
    photos_series = df["IMAGEM"].to_list()
    descriptions = df["DESCRIÇÃO"].to_list()
    grupos = df["GRUPO"].to_list()

    page_number = start_page
    slot = 0
    current_group = grupos[0] if grupos else ""
    canvas.add_page_with_header(current_group, page_number)

    positions = [
        (8.0, 50.0),
        (108.0, 50.0),
        (8.0, 170.0),
        (108.0, 170.0),
    ]

    for idx, image_name in enumerate(photos_series):
        group = grupos[idx]
        description = descriptions[idx]

        if len(str(description)) > 210:
            raise ReportGenerationError(f"A descrição da linha {idx + 1} passa de 210 caracteres.")

        if slot == 0 and idx != 0:
            # start new page either because we wrapped the grid or changed the group
            if group != current_group:
                current_group = group
            page_number += 1
            canvas.add_page_with_header(current_group, page_number)

        elif group != current_group:
            page_number += 1
            current_group = group
            canvas.add_page_with_header(current_group, page_number)
            slot = 0

        x, y = positions[slot]
        num_foto = f"Foto {idx + 1:02d}"
        photo_path = lookup.resolve(str(image_name))
        canvas.pdf.image(str(photo_path), link="", type="", w=93, h=93, x=x, y=y)
        canvas.pdf.set_draw_color(0, 0, 0)
        canvas.pdf.rect(x, y, w=93, h=93)
        canvas.text(num_foto, x + 40, y + 97, 10, "")
        canvas.multiline(str(description), x, y + 100, 10, w=93)

        slot = (slot + 1) % 4


def _render_laudo_retangular(df: pd.DataFrame, canvas: PdfCanvas, lookup: PhotoLookup, start_page: int):
    photos_series = df["IMAGEM"].to_list()
    descriptions = df["DESCRIÇÃO"].to_list()
    grupos = df["GRUPO"].to_list()

    page_number = start_page
    slot = 0
    current_group = grupos[0] if grupos else ""
    canvas.add_page_with_header(current_group, page_number)

    positions = [
        (14.0, 50.0),
        (14.0, 170.0),
    ]

    for idx, image_name in enumerate(photos_series):
        group = grupos[idx]
        description = descriptions[idx]

        if len(str(description)) > 400:
            raise ReportGenerationError(f"A descrição da linha {idx + 1} passa de 400 caracteres.")

        if slot == 0 and idx != 0:
            if group != current_group:
                current_group = group
            page_number += 1
            canvas.add_page_with_header(current_group, page_number)
        elif group != current_group:
            page_number += 1
            current_group = group
            canvas.add_page_with_header(current_group, page_number)
            slot = 0

        x, y = positions[slot]
        num_foto = f"Foto {idx + 1:02d}"
        photo_path = lookup.resolve(str(image_name))
        canvas.pdf.image(str(photo_path), link="", type="", w=181, h=87, x=x, y=y)
        canvas.pdf.set_draw_color(0, 0, 0)
        canvas.pdf.rect(x, y, w=181, h=87)
        canvas.text(num_foto, (canvas.pdf.w / 2) - 9, y + 90.2, 10, "B")
        canvas.multiline(str(description), x, y + 93.2, 10, w=181)

        slot = (slot + 1) % 2


def _render_laudo_gut(df: pd.DataFrame, canvas: PdfCanvas, lookup: PhotoLookup, start_page: int):
    photos_series = df["IMAGEM"].to_list()
    ambientes = df["AMBIENTE"].to_list()
    descricoes = df["DESCRIÇÃO"].to_list()
    sistemas = df["SISTEMA CONSTRUTIVO"].to_list()
    origens = df["ORIGEM"].to_list()
    criterios = df["CRITÉRIO DE ACEITAÇÃO"].to_list()
    gravidades = df["GRAVIDADE"].to_list()
    urgencias = df["URGÊNCIA"].to_list()
    tendencias = df["TENDÊNCIA"].to_list()
    criticidades = df["CRITICIDADE"].to_list()
    sistema_principal = df.iloc[0]["SISTEMA PRINCIPAL"] if not df.empty else ""

    page_number = start_page
    canvas.add_page_with_header(sistema_principal, page_number)
    slot = 0
    primeiro_y = 50.0
    segundo_y = primeiro_y + 93 + 14

    for idx, image_name in enumerate(photos_series):
        descricao = descricoes[idx]
        if len(str(descricao)) > 230:
            raise ReportGenerationError("Alguma descrição está muito longa (limite 230 caracteres).")

        if slot == 0 and idx != 0:
            page_number += 1
            canvas.add_page_with_header(sistema_principal, page_number)

        x = 8.0
        y = primeiro_y if slot == 0 else segundo_y
        num_foto = f"Foto {idx + 1:02d}"
        photo_path = lookup.resolve(str(image_name))
        canvas.pdf.image(str(photo_path), link="", type="", w=93, h=93, x=x, y=y)
        canvas.pdf.set_draw_color(0, 0, 0)
        canvas.pdf.rect(x, y, w=93, h=93)
        canvas.text(num_foto, x, y + 97, 10, "B")

        sis_constr = sistemas[idx]
        ambiente = ambientes[idx]
        origem = origens[idx]
        criterio = criterios[idx]
        g, u, t, c = gravidades[idx], urgencias[idx], tendencias[idx], criticidades[idx]

        _write_gut_fields(canvas, sis_constr, ambiente, origem, criterio, g, u, t, c, slot)
        _write_gut_description(canvas, descricao, slot)

        slot = (slot + 1) % 2


def _write_gut_fields(canvas: PdfCanvas, sis_constr: str, ambiente: str, origem: str, criterio: str, g: int, u: int, t: int, c: str, slot: int):
    y_base = 50.0 if slot == 0 else 50.0 + 93 + 14
    canvas.multiline("Sistema Construtivo:", 103, y_base, 10, w=100, bold="B", r=47, g=11, b=97)
    canvas.multiline(str(sis_constr), 103, y_base + 3.9, 10, w=100)

    labels = [("GRAVIDADE:", g), ("URGÊNCIA:", u), ("TENDÊNCIA:", t), ("CRITICIDADE:", c)]
    for i, (label, value) in enumerate(labels):
        canvas.text(label, x=103, y=y_base + 76.9 + (4.7 * i), fontsize=10, bold="B", r=47, g=11, b=97)
        canvas.text(str(value), x=140, y=y_base + 76.9 + (4.7 * i), fontsize=11)

    canvas.multiline("Origem:", 103, y_base + 35.5, 10, w=100, bold="B", r=47, g=11, b=97)
    canvas.multiline(str(origem), 103, y_base + 39.4, 10, w=100)
    canvas.multiline("Critério de aceitação:", 103, y_base + 47.2, 10, w=100, bold="B", r=47, g=11, b=97)
    canvas.multiline(str(criterio), 103, y_base + 51.1, 10, w=100)
    canvas.multiline("Ambiente:", 8.0, y_base + 101, 10, w=100, bold="B", r=47, g=11, b=97)
    canvas.multiline(str(ambiente), 26.2, y_base + 101, 10, w=100)


def _write_gut_description(canvas: PdfCanvas, descricao: str, slot: int):
    if slot == 0:
        y = 62
    else:
        y = 169
    canvas.multiline("Descrição:", 103, y, 10, w=100, bold="B", r=47, g=11, b=97)
    canvas.multiline(str(descricao), 103, y + 4.7, 10, w=98.4)


def _render_relatorio_manutencao(df: pd.DataFrame, canvas: PdfCanvas, lookup: PhotoLookup, start_page: int):
    page_number = start_page - 1
    bloco = 1
    for idx in range(len(df)):
        if bloco == 1:
            page_number += 1
            canvas.pdf.add_page()
            canvas.logo_gtp()
            canvas.pdf.line(55.0, 5.0, 155.0, 5.0)
            canvas.pdf.line(55.0, 15.0, 155.0, 15.0)
            canvas.text("GESTÃO TÉCNICA DE MANUTENÇÃO ", 55.0, 10.5, 15.5, "B")
            canvas.pdf.line(175.0, 5.0, 196.0, 5.0)
            canvas.text("VIST", 174.7, 6, 5)
            canvas.text(str(df["VISTORIADOR"][0]).upper(), 174.7, 8.5, 8, "")
            canvas.pdf.line(175.0, 10.0, 196.0, 10.0)
            canvas.text("PAG", 174.7, 11.0, 5)
            canvas.text(str(page_number), 179, 13.5, 8, "")
            canvas.pdf.line(175.0, 15.0, 196.0, 15.0)
            canvas.pdf.line(14.0, 17.0, 196.0, 17.0)
            canvas.text("ASSUNTO", 14.0, 19.0, 7.0)
            canvas.text("RELATÓRIO DE MANUTENÇÃO DE ATIVOS", 60.8, 21.5, 12, "B")
            canvas.pdf.line(14.0, 25.0, 196.0, 25.0)
            canvas.pdf.line(14.0, 283.0, 202.0, 283.0)
            canvas.pdf.line(14.0, 291.0, 202.0, 291.0)
            canvas.pdf.line(46.0, 283.0, 46.0, 291.0)
            canvas.pdf.line(170.0, 283.0, 170.0, 291.0)
            canvas.text("REVISÃO:", 13.7, 285.0, 6)
            canvas.text(str(df["REVISÃO"][0]), 13.7, 289.1, 11, "")
            canvas.text("CLIENTE:", 46.3, 285.0, 6)
            canvas.text(canvas.nome_emp, 46.3, 289.1, 11, "")
            canvas.text("VISTORIADO EM:", 170.3, 285.0, 6)
            canvas.text(str(df["DATA VISTORIA"][0]), 170.3, 289.1, 11, "")
            canvas.pdf.set_fill_color(22, 147, 142)
            canvas.pdf.rect(0.0, 0.0, 6.0, 500.0, "F")

        y_texts = 35.0 if bloco == 1 else 160.0
        canvas.text("SISTEMA:", 14.0, y_texts, 10, "B")
        canvas.text(str(df["SISTEMA"][idx]), 33.0, y_texts, 10, "")
        y_texts += 5
        canvas.text("SUB-ATIVO:", 14.0, y_texts, 10, "B")
        canvas.text(str(df["SUB-ATIVO"][idx]), 36.0, y_texts, 10, "")
        y_texts += 5
        canvas.text("TIPO:", 14.0, y_texts, 10, "B")
        canvas.text(str(df["TIPO"][idx]), 25.0, y_texts, 10, "")
        y_texts += 5
        canvas.text("MODELO/DESCRIÇÃO:", 14.0, y_texts, 10, "B")
        canvas.text(str(df["MODELO/DESCRIÇÃO"][idx]), 54.0, y_texts, 10, "")
        y_texts += 5
        canvas.text("QUANTIDADE:", 14.0, y_texts, 10, "B")
        canvas.text(str(df["QUANTIDADE"][idx]), 39.0, y_texts, 10, "")
        y_texts += 5
        canvas.text("LOCAL:", 14.0, y_texts, 10, "B")
        canvas.text(str(df["LOCAL"][idx]), 29.0, y_texts, 10, "")
        y_texts += 5
        canvas.text("DATA:", 14.0, y_texts, 10, "B")
        canvas.text(str(df["DATA"][idx]), 28.0, y_texts, 10, "")
        y_texts += 5
        canvas.text("FALHA:", 14.0, y_texts, 10, "B")
        canvas.text(str(df["FALHA"][idx]), 29.0, y_texts, 10, "")
        y_texts += 5
        canvas.text("AÇÃO DE MANUTENÇÃO:", 14.0, y_texts, 10, "B")
        canvas.multiline(str(df["AÇÃO DE MAN."][idx]), 60.0, y_texts - 1.6, 10, w=140.5, h=3.8, align="J")

        y_images = 88.0 if bloco == 1 else 213.0
        img1 = lookup.resolve(str(df["IMAGEM1"][idx]))
        img2 = lookup.resolve(str(df["IMAGEM2"][idx]))
        img3 = lookup.resolve(str(df["IMAGEM3"][idx]))
        canvas.pdf.image(str(img1), link="", type="", w=60, h=60, x=14.0, y=y_images)
        canvas.pdf.image(str(img2), link="", type="", w=60, h=60, x=78.0, y=y_images)
        canvas.pdf.image(str(img3), link="", type="", w=60, h=60, x=142.0, y=y_images)
        canvas.pdf.set_draw_color(0, 0, 0)
        canvas.pdf.rect(14.0, y_images, w=60, h=60)
        canvas.pdf.rect(78.0, y_images, w=60, h=60)
        canvas.pdf.rect(142.0, y_images, w=60, h=60)
        canvas.text("Foto 01", 38.0, y_images + 63.0, 8, "")
        canvas.text("Foto 02", 102.0, y_images + 63.0, 8, "")
        canvas.text("Foto 03", 166.0, y_images + 63.0, 8, "")

        bloco = 2 if bloco == 1 else 1
