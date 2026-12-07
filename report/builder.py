"""
Report Builder module for converting session reportStructure JSON into an IEEE LaTeX object.
Follows IEEE conference style requirements and calls only public methods on ieee().
"""
import os
import re
import importlib.util
from pathlib import Path
from django.core.exceptions import ValidationError, PermissionDenied
from ieee import ieee
from .models import UploadedImage, get_image_for_session

# Load top-level report.py (class report) avoiding collision with Django app package report/
_report_file = Path(__file__).resolve().parent.parent / "report.py"
_spec = importlib.util.spec_from_file_location("report_module", _report_file)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
report = _mod.report

# Characters to escape in LaTeX prose and metadata
LATEX_ESCAPE_MAP = {
    '\\': r'\textbackslash{}',
    '{': r'\{',
    '}': r'\}',
    '&': r'\&',
    '%': r'\%',
    '$': r'\$',
    '#': r'\#',
    '_': r'\_',
    '~': r'\textasciitilde{}',
    '^': r'\textasciicircum{}',
}
LATEX_ESCAPE_PATTERN = re.compile(r'[\\{}&%$#_~^]')

FORBIDDEN_LATEX_COMMANDS = (
    "input", "include", "write", "immediate", "openin", "openout",
    "read", "catcode", "def", "csname", "usepackage", "documentclass"
)
FORBIDDEN_LATEX_PATTERN = re.compile(
    r'\\(' + '|'.join(FORBIDDEN_LATEX_COMMANDS) + r')(?![a-zA-Z])'
)


def escape_latex(text: str) -> str:
    """
    Escape LaTeX special characters (& % $ # _ { } ~ ^ \\).
    Must not be applied to equations, URLs, or bibitem keys.
    """
    if text is None:
        return ""
    return LATEX_ESCAPE_PATTERN.sub(lambda m: LATEX_ESCAPE_MAP[m.group(0)], str(text))


def escape_hf_text(text: str) -> str:
    """
    Escape LaTeX special characters in header/footer text while preserving user-entered \\thepage.
    """
    if text is None:
        return ""
    parts = str(text).split(r"\thepage")
    return r"\thepage".join(escape_latex(part) for part in parts)


def _extract_hf_entries(group: dict) -> list:
    """Return ordered list of (side, stripped_text) for L, C, R slots."""
    if not isinstance(group, dict):
        return []
    entries = []
    for side in ("L", "C", "R"):
        val = group.get(side) if side in group else group.get(side.lower())
        if val and str(val).strip():
            entries.append((side, str(val).strip()))
    return entries


def has_only_thepage(header_footer: dict) -> bool:
    """
    Return True when header_footer is enabled, has at least one filled entry,
    and every non-empty entry is the user-entered \\thepage token.
    """
    if not isinstance(header_footer, dict) or not header_footer.get("enabled"):
        return False
    filled = _extract_hf_entries(header_footer.get("headers", {})) + _extract_hf_entries(
        header_footer.get("footers", {})
    )
    return bool(filled) and all(val == r"\thepage" for _, val in filled)


def _apply_headers_and_footers(doc, header_footer: dict) -> None:
    """Validate L/C/R header/footer limits and forward entries to doc.add_head/doc.add_foot."""
    filled_headers = _extract_hf_entries(header_footer.get("headers", {}))
    if len(filled_headers) > 2:
        raise ValidationError("At most 2 header fields can be filled (Left, Center, Right).")
    for side, text in filled_headers:
        doc.add_head(side, escape_hf_text(text))

    filled_footers = _extract_hf_entries(header_footer.get("footers", {}))
    if len(filled_footers) > 2:
        raise ValidationError("At most 2 footer fields can be filled (Left, Center, Right).")
    for side, text in filled_footers:
        doc.add_foot(side, escape_hf_text(text))


def strip_numbering(text: str) -> str:
    """
    Strip leading default numbering from titles and captions before use:
    e.g. '1.', '1.1', 'Section 2:', 'Figure 1:', 'Table 1:', 'Equation 1:'.
    Preserves bare years such as '2026 Outlook'.
    """
    if not text:
        return ""
    s = str(text).strip()
    # 1. Section/Figure/Table/Equation prefix
    s = re.sub(
        r'^(?:Section|Figure|Table|Equation|Fig\.|Tab\.|Eq\.)\s*\d+(?:\.\d+)*\s*[:.-]?\s*',
        '',
        s,
        flags=re.IGNORECASE
    )
    # 2. Multi-level numbering like 1.1, 1.2.3
    s = re.sub(r'^\d+(?:\.\d+)+\s*[:.-]?\s*', '', s)
    # 3. Single-level numbering with dot or colon, e.g. '1. ', '2: '
    # (Restricted to 1-2 digits followed by dot/colon so bare 4-digit years like '2026 Outlook' are preserved)
    s = re.sub(r'^\d{1,2}\s*[:.]\s*', '', s)
    return s.strip()


def convert_citations(text: str, num_refs: int) -> str:
    """
    After escaping prose, convert [N] to \\cite{refN}.
    Adjacent runs like [2][3] become one \\cite{ref2,ref3}.
    Numbers outside 1..num_refs and non-numeric brackets like [citation needed]
    are left unchanged.
    Applied ONLY to prose (section context, subsection content).
    """
    if not text or num_refs <= 0:
        return text

    pattern = re.compile(r'(?:\[\d+\])+')

    def replace_run(match):
        run = match.group(0)
        items = re.findall(r'\[(\d+)\]', run)
        result_parts = []
        current_valid_run = []

        def flush_valid():
            if current_valid_run:
                refs = [f"ref{n}" for n in current_valid_run]
                result_parts.append(r"\cite{" + ",".join(refs) + "}")
                current_valid_run.clear()

        for item in items:
            n = int(item)
            if 1 <= n <= num_refs:
                current_valid_run.append(n)
            else:
                flush_valid()
                result_parts.append(f"[{n}]")
        flush_valid()

        return "".join(result_parts)

    return pattern.sub(replace_run, text)


def validate_equation(eq_str: str) -> None:
    """
    Validate untrusted raw LaTeX equations:
    - Balanced curly braces (ignoring escaped \\{ and \\}).
    - Rejects dangerous commands (\\input, \\include, \\write, etc.).
    Raises ValidationError on failure.
    """
    if not eq_str or not isinstance(eq_str, str):
        raise ValidationError("Equation content cannot be empty.")

    match = FORBIDDEN_LATEX_PATTERN.search(eq_str)
    if match:
        raise ValidationError(f"Equation contains forbidden LaTeX command: \\{match.group(1)}")

    # Check balanced braces
    cleaned = eq_str.replace(r'\{', '').replace(r'\}', '')
    depth = 0
    for ch in cleaned:
        if ch == '{':
            depth += 1
        elif ch == '}':
            depth -= 1
            if depth < 0:
                raise ValidationError("Equation has unbalanced curly braces (closing brace without opening brace).")
    if depth != 0:
        raise ValidationError("Equation has unbalanced curly braces (unclosed opening brace).")


def build_report(
    data: dict,
    images=None,
    session_key: str = None,
    generate_code: bool = False,
    template: str = "ieee"
) -> object:
    """
    Build a fresh LaTeX document object (IEEE or Report) from plain session JSON data.
    
    Parameters:
      data: Dictionary containing reportStructure:
            - title (str)
            - authors (list of {name, affiliation})
            - abstract (str)
            - keywords (str)
            - border (str: 'none', 'single', 'double')
            - header_footer (dict: {enabled: bool, headers: dict, footers: dict})
            - references (list of {title, link})
            - sections (list of {title, context, elements})
      images: Optional dict of {image_id: UploadedImage or bytes} or queryset.
      session_key: Optional session key for verifying image ownership.
      generate_code: If True, uses add_gen_image for code generation output.
                    If False (default), uses add_uploaded_image for PDF compilation.
      template: 'ieee' (default) or 'report'.

    Returns:
      A freshly instantiated `ieee` or `report` document object.
    """
    if not isinstance(data, dict):
        raise ValidationError("Report data must be a dictionary.")

    template_type = str(template or data.get("template") or "ieee").strip().lower()
    if template_type not in ("ieee", "report"):
        template_type = "ieee"

    if template_type == "report":
        doc = report()
    else:
        doc = ieee()

    table_count = 0
    image_count = 0

    # References metadata (used for citation bounds checking)
    references = data.get("references", [])
    num_refs = len(references)

    if template_type == "report":
        # 3. Report selected:
        # Title, authors and keywords are not called and are not required.
        # 4. Border option (Abstract tab):
        # Single -> add_abstract(..., border=True). Double -> add_abstract(..., border_two=True). None -> neither.
        raw_abstract = data.get("abstract", "")
        clean_abstract = escape_latex(raw_abstract)
        border_opt = str(data.get("border", "none") or "none").strip().lower()
        border = (border_opt == "single")
        border_two = (border_opt == "double")
        doc.add_abstract(clean_abstract, border=border, border_two=border_two)

        # Context tab: Header & Footer / Page Border (Report template only)
        page_border = data.get("page_border", {})
        header_footer = data.get("header_footer", {})
        pb_enabled = bool(isinstance(page_border, dict) and page_border.get("enabled"))
        hf_enabled = bool(isinstance(header_footer, dict) and header_footer.get("enabled"))

        if pb_enabled and hf_enabled and not has_only_thepage(header_footer):
            raise ValidationError("Header/footer and page border options are mutually exclusive. Please enable only one.")

        if pb_enabled:
            raw_bnum = page_border.get("border_num", 1)
            try:
                border_num = int(raw_bnum)
                if border_num not in (1, 2):
                    border_num = 1
            except (ValueError, TypeError):
                border_num = 1
            raw_color = str(page_border.get("color", "black") or "black").strip()
            raw_width = str(page_border.get("width", "1.5") or "1.5").strip()
            color = escape_latex(raw_color) or "black"
            width = escape_latex(raw_width) or "1.5"

            doc.add_page_border(
                border_num=border_num,
                color=color,
                width=width
            )
            doc.add_renew_head_foot_width("head", "0")
            # Clear fancyhdr defaults and restore fancy pagestyle for body pages without
            # injecting any automatic page number.
            doc.template = doc.template.replace(
                "%<<head>>",
                r"\pagestyle{fancy}" + "\n    " + r"\fancyhf{}" + "\n    %<<head>>",
                1,
            )
            doc.template = doc.template.replace(
                r"\setcounter{page}{1}",
                r"\pagestyle{fancy}" + "\n    " + r"\setcounter{page}{1}",
                1,
            )
            if hf_enabled:
                _apply_headers_and_footers(doc, header_footer)
        else:
            # Clear fancyhdr's built-in defaults (which center \thepage) without adding
            # automatic page numbering; page numbers appear only if the user types \thepage.
            doc.template = doc.template.replace(
                r"\pagestyle{fancy}",
                r"\pagestyle{fancy}" + "\n    " + r"\fancyhf{}",
                1,
            )
            if hf_enabled:
                _apply_headers_and_footers(doc, header_footer)

    else:
        # IEEE template: Everything works exactly as it does now.
        # 1. Title
        raw_title = data.get("title", "")
        clean_title = strip_numbering(raw_title)
        doc.add_title(escape_latex(clean_title))

        # 2. Authors
        raw_authors = data.get("authors", [])
        author_names = []
        author_affiliations = []
        for author in raw_authors:
            if isinstance(author, dict):
                name = author.get("name", "")
                aff = author.get("affiliation", "")
            else:
                name = str(author)
                aff = ""
            author_names.append(escape_latex(name))
            author_affiliations.append(escape_latex(aff))

        num_authors = len(author_names)
        if num_authors > 0:
            doc.add_author(num_authors, author_names, author_affiliations)

        # 4. Abstract and Keywords
        raw_abstract = data.get("abstract", "")
        raw_keywords = data.get("keywords", "")

        clean_abstract = escape_latex(raw_abstract)
        clean_keywords = escape_latex(raw_keywords) if raw_keywords else None

        if clean_keywords:
            doc.add_abstract(contain=clean_abstract, keyword=clean_keywords)
        else:
            doc.add_abstract(contain=clean_abstract, keyword="")

    # 5. Sections and elements
    sections = data.get("sections", [])
    images_dict = images if isinstance(images, dict) else {}

    for sec in sections:
        raw_sec_title = sec.get("title", "")
        sec_title = escape_latex(strip_numbering(raw_sec_title))

        raw_sec_context = sec.get("context", "")
        sec_context = convert_citations(escape_latex(raw_sec_context), num_refs=num_refs)

        doc.add_section(sec_title, sec_context)

        # Process ordered elements
        elements = sec.get("elements", [])
        for elem in elements:
            elem_type = elem.get("type")

            if elem_type == "subsection":
                sub_title = escape_latex(strip_numbering(elem.get("title", "")))
                sub_content = convert_citations(
                    escape_latex(elem.get("content", "")),
                    num_refs=num_refs
                )
                doc.add_subsection([sub_content], [sub_title])

            elif elem_type == "content":
                content_text = convert_citations(
                    escape_latex(elem.get("content", "")),
                    num_refs=num_refs
                )
                doc.add_content(content_text)

            elif elem_type == "image":
                image_count += 1
                image_id = elem.get("image_id") or elem.get("id")
                if not image_id:
                    raise ValidationError("Image element is missing required 'image_id'.")

                # Retrieve image bytes and fmt
                img_bytes = None
                uploaded_img = None
                img_fmt = elem.get("imageType") or elem.get("fmt", "png")
                img_fmt = str(img_fmt).lower().lstrip(".").replace("jpeg", "jpg")

                if image_id in images_dict:
                    item = images_dict[image_id]
                    if isinstance(item, bytes):
                        img_bytes = item
                    elif isinstance(item, UploadedImage):
                        if item.is_expired:
                            raise ValidationError(f"Image ID '{image_id}' has expired.")
                        if session_key and item.session_key != session_key:
                            raise PermissionDenied(f"Image ID '{image_id}' belongs to another session.")
                        uploaded_img = item
                        img_fmt = item.fmt
                        item.file.open('rb')
                        img_bytes = item.file.read()
                        item.file.close()
                else:
                    # Query DB with session ownership validation
                    if session_key:
                        uploaded_img = get_image_for_session(image_id, session_key)
                    else:
                        try:
                            uploaded_img = UploadedImage.objects.get(pk=image_id)
                        except (UploadedImage.DoesNotExist, ValueError):
                            raise ValidationError(f"Image ID '{image_id}' does not exist.")
                        if uploaded_img.is_expired:
                            raise ValidationError(f"Image ID '{image_id}' has expired.")

                    img_fmt = uploaded_img.fmt
                    uploaded_img.file.open('rb')
                    img_bytes = uploaded_img.file.read()
                    uploaded_img.file.close()

                if not img_bytes:
                    raise ValidationError(f"Unable to read image data for image ID '{image_id}'.")

                caption = escape_latex(strip_numbering(elem.get("caption", "")))
                raw_width = str(elem.get("width", "8cm") or "8cm").strip()
                width = re.sub(r'[\r\n{}]', '', raw_width).strip() or "8cm"

                if generate_code:
                    file_name = str(elem.get("fileName") or elem.get("name") or elem.get("file_name") or "").strip()
                    if not file_name and uploaded_img and uploaded_img.file:
                        file_name = os.path.basename(uploaded_img.file.name)
                    if not file_name:
                        file_name = f"image_{image_count}.{img_fmt}"

                    doc.add_gen_image(
                        name=file_name,
                        caption=caption,
                        fig=f"fig{image_count}",
                        width=width
                    )
                    # Safety check: ensure %<<insert>> marker is retained for subsequent elements
                    if "%<<insert>>" not in doc.template:
                        idx = doc.template.rfind(r"\end{figure}")
                        if idx != -1:
                            end_tag = r"\end{figure}"
                            doc.template = (
                                doc.template[:idx + len(end_tag)]
                                + "\n    %<<insert>>"
                                + doc.template[idx + len(end_tag):]
                            )
                else:
                    doc.add_uploaded_image(data=img_bytes, caption=caption, fmt=img_fmt, width=width)

            elif elem_type == "table":
                table_count += 1
                caption = escape_latex(strip_numbering(elem.get("caption", "")))
                label = f"table{table_count}"

                raw_grid = elem.get("gridData", [])
                cols_count = int(elem.get("columnsCount") or (len(raw_grid[0]) if raw_grid else 1))
                rows_count = int(elem.get("rowsCount") or len(raw_grid))

                # Header is row 0
                raw_head = raw_grid[0] if raw_grid else []
                # Slice and pad header
                head = [escape_latex(str(cell)) for cell in raw_head[:cols_count]]
                head += [""] * max(0, cols_count - len(head))

                # Data rows are rows 1 to rows_count - 1
                data_rows = []
                for row_idx in range(1, rows_count):
                    raw_row = raw_grid[row_idx] if row_idx < len(raw_grid) else []
                    escaped_row = [escape_latex(str(cell)) for cell in raw_row[:cols_count]]
                    escaped_row += [""] * max(0, cols_count - len(escaped_row))
                    data_rows.append(escaped_row)

                table_type = str(
                    elem.get("table_type")
                    or elem.get("tableType")
                    or elem.get("table_mode")
                    or elem.get("tableMode")
                    or "none"
                ).strip().lower()

                if table_type == "full":
                    doc.add_table_full(
                        columns=cols_count,
                        head=head,
                        data=data_rows,
                        caption=caption,
                        label=label
                    )
                else:
                    doc.add_table(
                        columns=cols_count,
                        head=head,
                        data=data_rows,
                        caption=caption,
                        label=label
                    )

            elif elem_type == "equation":
                eq_raw = elem.get("equation", "")
                validate_equation(eq_raw)
                doc.add_equation([eq_raw])

            else:
                raise ValidationError(f"Unsupported element type: '{elem_type}'.")

    # 6. References
    if num_refs > 0:
        ref_names = [f"ref{i + 1}" for i in range(num_refs)]
        ref_data = [
            escape_latex(ref.get("title", ""))
            for ref in references
        ]
        ref_links = [
            ref.get("link") if ref.get("link") else None
            for ref in references
        ]
        doc.add_reference(
            num=num_refs,
            name=ref_names,
            data=ref_data,
            link=ref_links
        )

    return doc
