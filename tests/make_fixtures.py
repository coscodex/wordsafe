from pathlib import Path
import zipfile
from xml.etree import ElementTree as ET

import pymupdf as fitz
from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn


W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def make_docx(path: Path, faulty: bool = False) -> Path:
    document = Document()
    document.add_heading("Contents", level=1)
    document.add_paragraph("1 Introduction .......... 1")
    document.add_heading("1 Introduction", level=1)
    document.add_paragraph("See Figure 2. TODO [Your Name].")
    document.add_paragraph("References")
    document.add_paragraph("[1] Example reference")
    if faulty:
        document.add_paragraph("Figure 3: Example")
        document.add_paragraph("[2] Uncited reference")
    else:
        document.add_paragraph("Figure 1: Example")
    document.add_table(rows=1, cols=1).cell(0, 0).text = "Example table cell"
    document.save(path)
    return path


def _append_field(paragraph, instruction: str, result: str) -> None:
    run = paragraph.add_run()
    field_char = OxmlElement("w:fldChar")
    field_char.set(qn("w:fldCharType"), "begin")
    run._r.append(field_char)
    run = paragraph.add_run()
    instruction_text = OxmlElement("w:instrText")
    instruction_text.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    instruction_text.text = f" {instruction} "
    run._r.append(instruction_text)
    run = paragraph.add_run()
    separator = OxmlElement("w:fldChar")
    separator.set(qn("w:fldCharType"), "separate")
    run._r.append(separator)
    paragraph.add_run(result)
    run = paragraph.add_run()
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.append(end)


def make_structural_docx(
    path: Path,
    *,
    update_fields: bool | None = False,
    malformed_field: bool = False,
    broken_references: bool = False,
) -> Path:
    make_docx(path)
    document = Document(path)
    header_paragraph = document.sections[0].header.paragraphs[0]
    _append_field(header_paragraph, "PAGE", "i")
    document.save(path)

    ET.register_namespace("w", W_NS)
    w = f"{{{W_NS}}}"
    with zipfile.ZipFile(path) as archive:
        package = {name: archive.read(name) for name in archive.namelist()}

    document_root = ET.fromstring(package["word/document.xml"])
    body = document_root.find(f"{w}body")
    toc_paragraph = ET.SubElement(body, f"{w}p")
    toc_field = ET.SubElement(toc_paragraph, f"{w}fldSimple")
    toc_field.set(f"{w}instr", ' TOC \\o "1-3" \\h \\z \\u ')
    result_run = ET.SubElement(toc_field, f"{w}r")
    ET.SubElement(result_run, f"{w}t").text = "1 Introduction\t i"

    complex_toc_start = ET.SubElement(body, f"{w}p")
    for field_type, instruction in (("begin", None), (None, ' TOC \\o "1-3" \\h '), ("separate", None)):
        run = ET.SubElement(complex_toc_start, f"{w}r")
        if field_type:
            field_char = ET.SubElement(run, f"{w}fldChar")
            field_char.set(f"{w}fldCharType", field_type)
        else:
            ET.SubElement(run, f"{w}instrText").text = instruction
    complex_toc_result = ET.SubElement(body, f"{w}p")
    ET.SubElement(ET.SubElement(complex_toc_result, f"{w}r"), f"{w}t").text = "1 Introduction"
    complex_toc_end = ET.SubElement(body, f"{w}p")
    end_run = ET.SubElement(complex_toc_end, f"{w}r")
    end_field = ET.SubElement(end_run, f"{w}fldChar")
    end_field.set(f"{w}fldCharType", "end")

    section = body.find(f"{w}sectPr")
    page_number = section.find(f"{w}pgNumType")
    if page_number is None:
        page_number = ET.SubElement(section, f"{w}pgNumType")
    page_number.set(f"{w}fmt", "lowerRoman")
    page_number.set(f"{w}start", "1")

    field_paragraph = ET.SubElement(body, f"{w}p")
    for field_type, instruction, text in (
        ("begin", None, None),
        (None, "SEQ Figure", None),
        ("separate", None, None),
        (None, None, "1"),
        ("end", None, None),
    ):
        run = ET.SubElement(field_paragraph, f"{w}r")
        if field_type:
            field_char = ET.SubElement(run, f"{w}fldChar")
            field_char.set(f"{w}fldCharType", field_type)
        elif instruction:
            instruction_text = ET.SubElement(run, f"{w}instrText")
            instruction_text.text = f" {instruction} "
        else:
            ET.SubElement(run, f"{w}t").text = text

    if malformed_field:
        malformed_paragraph = ET.SubElement(body, f"{w}p")
        run = ET.SubElement(malformed_paragraph, f"{w}r")
        field_char = ET.SubElement(run, f"{w}fldChar")
        field_char.set(f"{w}fldCharType", "begin")
    if broken_references:
        first_paragraph = body.find(f"{w}p")
        paragraph_properties = first_paragraph.find(f"{w}pPr")
        style = paragraph_properties.find(f"{w}pStyle")
        style.set(f"{w}val", "MissingStyle")
        number_properties = ET.SubElement(paragraph_properties, f"{w}numPr")
        number_id = ET.SubElement(number_properties, f"{w}numId")
        number_id.set(f"{w}val", "999")
    final_section = body.find(f"{w}sectPr")
    if final_section is not None:
        body.remove(final_section)
        body.append(final_section)

    package["word/document.xml"] = ET.tostring(
        document_root, encoding="utf-8", xml_declaration=True
    )
    settings_root = ET.fromstring(package["word/settings.xml"])
    update_element = settings_root.find(f"{w}updateFields")
    if update_fields is not None:
        if update_element is None:
            update_element = ET.SubElement(settings_root, f"{w}updateFields")
        update_element.set(f"{w}val", "true" if update_fields else "false")
    elif update_element is not None:
        settings_root.remove(update_element)
    package["word/settings.xml"] = ET.tostring(
        settings_root, encoding="utf-8", xml_declaration=True
    )

    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, content in package.items():
            archive.writestr(name, content)
    return path


def make_pdf(path: Path, faulty: bool = False) -> Path:
    pdf = fitz.open()
    page_texts = [
        "Contents\n1 Introduction .......... 1\n1",
        "1 Introduction\nFigure 1: Example\n2",
    ]
    if faulty:
        page_texts[1] = "1 Introduction\nFigure 1: Example\n4"
    for text in page_texts:
        page = pdf.new_page()
        page.insert_text((72, 72), text)
    pdf.save(path)
    pdf.close()
    return path
