import posixpath
import re
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from xml.etree import ElementTree as ET

from app.models import DocxField, DocxSection, DocxStructure, DocxStructureWarning

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
W = f"{{{W_NS}}}"
R = f"{{{R_NS}}}"
REL = f"{{{REL_NS}}}"

FIELD_KIND = re.compile(r"^\s*([A-Za-z]+)")
WORD_PART = re.compile(r"^word/(?:document|header\d+|footer\d+|footnotes|endnotes)\.xml$")
MAX_DOCX_PARTS = 10_000
MAX_DOCX_UNCOMPRESSED_BYTES = 256 * 1024 * 1024
MAX_DOCX_XML_PART_BYTES = 64 * 1024 * 1024


@dataclass
class _FieldCapture:
    instruction: list[str] = field(default_factory=list)
    result: list[str] = field(default_factory=list)
    separated: bool = False
    paragraph_index: int = 0


def _parse_xml(package: zipfile.ZipFile, part: str) -> ET.Element | None:
    try:
        content = package.read(part)
    except KeyError:
        return None
    try:
        return ET.fromstring(content)
    except ET.ParseError as exc:
        raise ValueError(f"DOCX contains invalid XML in {part}.") from exc


def _field_kind(instruction: str) -> str:
    match = FIELD_KIND.match(instruction)
    return match.group(1).upper() if match else "UNKNOWN"


def _relationships(package: zipfile.ZipFile) -> dict[str, tuple[str, bool]]:
    root = _parse_xml(package, "word/_rels/document.xml.rels")
    if root is None:
        return {}
    relationships = {}
    for relationship in root.findall(f"{REL}Relationship"):
        relationship_id = relationship.get("Id")
        target = relationship.get("Target")
        if relationship_id and target:
            relationships[relationship_id] = (
                target,
                relationship.get("TargetMode") == "External",
            )
    return relationships


def _resolve_part(target: str) -> str:
    if target.startswith("/"):
        return target.lstrip("/")
    return posixpath.normpath(posixpath.join("word", target))


def _read_sections(
    document_root: ET.Element,
    relationships: dict[str, tuple[str, bool]],
    package_parts: set[str],
    structure: DocxStructure,
) -> None:
    body = document_root.find(f"{W}body")
    if body is None:
        structure.warnings.append(
            DocxStructureWarning("The main document body is missing.", "word/document.xml")
        )
        return

    section_properties = []
    for child in body:
        section = None
        if child.tag == f"{W}p":
            section = child.find(f"./{W}pPr/{W}sectPr")
        elif child.tag == f"{W}sectPr":
            section = child
        if section is not None:
            section_properties.append(section)

    if not section_properties:
        section_properties = [None]

    for index, properties in enumerate(section_properties, start=1):
        page_number = properties.find(f"{W}pgNumType") if properties is not None else None
        start_value = page_number.get(f"{W}start") if page_number is not None else None
        try:
            start = int(start_value) if start_value is not None else None
        except ValueError:
            start = None
            structure.warnings.append(
                DocxStructureWarning(
                    "A section has an invalid page-number start value.",
                    f"Section {index}: {start_value}",
                )
            )
        section = DocxSection(
            index=index,
            page_number_format=page_number.get(f"{W}fmt") if page_number is not None else None,
            page_number_start=start,
        )
        if properties is not None:
            for tag, destination in (
                (f"{W}headerReference", section.header_parts),
                (f"{W}footerReference", section.footer_parts),
            ):
                for reference in properties.findall(tag):
                    relationship_id = reference.get(f"{R}id")
                    relationship = relationships.get(relationship_id or "")
                    if relationship is None:
                        structure.warnings.append(
                            DocxStructureWarning(
                                "A section references a missing header/footer relationship.",
                                f"Section {index}: {relationship_id or 'no relationship id'}",
                            )
                        )
                        continue
                    target, external = relationship
                    if external:
                        structure.warnings.append(
                            DocxStructureWarning(
                                "A section header/footer points to an external relationship.",
                                f"Section {index}: {target}",
                            )
                        )
                        continue
                    part = _resolve_part(target)
                    destination.append(part)
                    if part not in package_parts:
                        structure.warnings.append(
                            DocxStructureWarning(
                                "A referenced section header/footer part is missing.",
                                f"Section {index}: {part}",
                            )
                        )
        structure.sections.append(section)


def _scan_fields(part: str, root: ET.Element, structure: DocxStructure) -> None:
    stack: list[_FieldCapture] = []
    paragraph_index = 0

    def record(instruction: str, result: str, field_paragraph: int) -> None:
        normalized = " ".join(instruction.split())
        if not normalized:
            structure.warnings.append(
                DocxStructureWarning(
                    "A Word field has no instruction.",
                    f"{part}, paragraph {field_paragraph}",
                )
            )
            return
        structure.fields.append(
            DocxField(
                kind=_field_kind(normalized),
                instruction=normalized,
                result=" ".join(result.split()),
                part=part,
                paragraph_index=field_paragraph,
            )
        )

    def visit(element: ET.Element) -> None:
        nonlocal paragraph_index
        if element.tag == f"{W}p":
            paragraph_index += 1
        if element.tag == f"{W}fldSimple":
            instruction = element.get(f"{W}instr", "")
            result = "".join(node.text or "" for node in element.iter(f"{W}t"))
            record(instruction, result, paragraph_index)
            return
        if element.tag == f"{W}fldChar":
            field_type = element.get(f"{W}fldCharType")
            if field_type == "begin":
                stack.append(_FieldCapture(paragraph_index=paragraph_index))
            elif field_type == "separate":
                if not stack:
                    structure.warnings.append(
                        DocxStructureWarning(
                            "A Word field has a separator without a matching start.",
                            f"{part}, paragraph {paragraph_index}",
                        )
                    )
                else:
                    stack[-1].separated = True
            elif field_type == "end":
                if not stack:
                    structure.warnings.append(
                        DocxStructureWarning(
                            "A Word field ends without a matching start.",
                            f"{part}, paragraph {paragraph_index}",
                        )
                    )
                else:
                    field = stack.pop()
                    record(
                        "".join(field.instruction),
                        "".join(field.result),
                        field.paragraph_index,
                    )
            return
        if element.tag == f"{W}instrText" and stack and not stack[-1].separated:
            stack[-1].instruction.append(element.text or "")
        elif element.tag == f"{W}t" and stack and stack[-1].separated:
            stack[-1].result.append(element.text or "")
        for child in element:
            visit(child)

    visit(root)
    for field in stack:
        structure.warnings.append(
            DocxStructureWarning(
                "A Word field starts but is not closed.",
                f"{part}, paragraph {field.paragraph_index}",
            )
        )


def inspect_docx_structure(path: Path) -> DocxStructure:
    structure = DocxStructure()
    try:
        with zipfile.ZipFile(path) as package:
            package_entries = package.infolist()
            if len(package_entries) > MAX_DOCX_PARTS:
                raise ValueError("DOCX package contains too many parts to inspect safely.")
            if sum(entry.file_size for entry in package_entries) > MAX_DOCX_UNCOMPRESSED_BYTES:
                raise ValueError("DOCX package expands beyond the inspection size limit.")
            if any(
                entry.filename.casefold().endswith(".xml")
                and entry.file_size > MAX_DOCX_XML_PART_BYTES
                for entry in package_entries
            ):
                raise ValueError("DOCX contains an XML part that exceeds the inspection size limit.")
            package_names = [entry.filename for entry in package_entries]
            if len(package_names) != len(set(package_names)):
                raise ValueError("DOCX package contains duplicate part names.")
            package_parts = set(package_names)
            document_root = _parse_xml(package, "word/document.xml")
            if document_root is None:
                raise ValueError("DOCX is missing word/document.xml.")
            relationships = _relationships(package)
            _read_sections(document_root, relationships, package_parts, structure)

            styles_root = _parse_xml(package, "word/styles.xml")
            paragraph_style_ids = {
                value
                for element in document_root.findall(f".//{W}pPr/{W}pStyle")
                if (value := element.get(f"{W}val"))
            }
            if styles_root is not None:
                styles = styles_root.findall(f"{W}style")
                structure.style_count = len(styles)
                style_ids = {style.get(f"{W}styleId") for style in styles}
            else:
                style_ids = set()
            missing_styles = sorted(paragraph_style_ids - style_ids)
            if missing_styles:
                structure.warnings.append(
                    DocxStructureWarning(
                        "Paragraphs reference styles not defined in the styles part.",
                        ", ".join(missing_styles),
                    )
                )

            numbering_root = _parse_xml(package, "word/numbering.xml")
            number_ids = set()
            if numbering_root is not None:
                structure.numbering_definition_count = len(
                    numbering_root.findall(f"{W}abstractNum")
                )
                number_ids = {
                    number.get(f"{W}numId")
                    for number in numbering_root.findall(f"{W}num")
                }
            referenced_numbers = {
                value
                for root in (document_root, styles_root)
                if root is not None
                for element in root.findall(f".//{W}numPr/{W}numId")
                if (value := element.get(f"{W}val")) not in (None, "0")
            }
            missing_numbers = sorted(referenced_numbers - number_ids)
            if missing_numbers:
                structure.warnings.append(
                    DocxStructureWarning(
                        "Paragraph numbering references definitions that are missing.",
                        ", ".join(missing_numbers),
                    )
                )

            settings_root = _parse_xml(package, "word/settings.xml")
            update_fields = (
                settings_root.find(f"{W}updateFields")
                if settings_root is not None else None
            )
            if update_fields is not None:
                value = update_fields.get(f"{W}val", "true").casefold()
                structure.update_fields_on_open = value in {"true", "1", "on"}

            for part in sorted(package_parts):
                if WORD_PART.match(part):
                    root = _parse_xml(package, part)
                    if root is not None:
                        _scan_fields(part, root, structure)
    except zipfile.BadZipFile as exc:
        raise ValueError("This file is not a valid DOCX package.") from exc
    return structure
