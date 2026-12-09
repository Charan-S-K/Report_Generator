"""
Request Letter Builder module for converting request-letter JSON payload into a
LaTeX document using the existing `letter` class in `letter.py`.
"""
import re
from django.core.exceptions import ValidationError
from letter import letter
from report.builder import escape_latex


EVENT_DETAIL_FIELDS = [
    ("proposed_date", "Proposed Date"),
    ("time", "Time"),
    ("venue", "Venue"),
    ("duration", "Duration"),
    ("participants", "Participants"),
    ("organized_by", "Organized By"),
]


def normalize_multiline_lines(text: str, max_lines: int = None) -> list:
    """
    Split user-entered text into lines, supporting both actual newlines and literal '\\n'.
    Strips trailing whitespace on each line and drops blank lines.
    """
    if text is None:
        return []
    raw = str(text).replace("\r\n", "\n").replace("\r", "\n")
    raw = raw.replace(r"\n", "\n")
    lines = [line.strip() for line in raw.split("\n")]
    lines = [line for line in lines if line]
    if max_lines is not None and len(lines) > max_lines:
        return lines[:max_lines]
    return lines


def count_nonempty_lines(text: str) -> int:
    """Count non-empty lines in multiline text (handling actual and literal newlines)."""
    if text is None:
        return 0
    raw = str(text).replace("\r\n", "\n").replace("\r", "\n").replace(r"\n", "\n")
    return len([line for line in raw.split("\n") if line.strip()])


def format_lines_for_letter(lines: list) -> str:
    """
    Escape each line for LaTeX and join using the literal '\\n' separator expected by
    letter.py's add_from(), add_to(), add_through(), and add_thank().
    """
    escaped = [escape_latex(line) for line in lines if str(line).strip()]
    return r"\n".join(escaped)


def format_body_for_letter(text: str) -> str:
    """
    Escape body prose for LaTeX while preserving explicit '\\n' (or newline) line breaks.
    Single line breaks become literal '\\n' (converted to '\\\\' by letter.py).
    Consecutive line breaks (e.g. '\\n\\n') become actual LaTeX paragraph breaks ('\\n\\n')
    to avoid invalid consecutive '\\\\\\\\' commands in LaTeX.
    """
    if text is None:
        return ""
    raw = str(text).replace("\r\n", "\n").replace("\r", "\n")
    raw = raw.replace(r"\n", "\n").strip()
    if not raw:
        return ""

    paragraphs = re.split(r"\n{2,}", raw)
    formatted_paragraphs = []
    for para in paragraphs:
        sublines = [line.strip() for line in para.split("\n") if line.strip()]
        if sublines:
            escaped_sublines = [escape_latex(line) for line in sublines]
            formatted_paragraphs.append(r"\n".join(escaped_sublines))

    return "\n\n".join(formatted_paragraphs)


def _normalize_list_entries(raw_items) -> list:
    """Normalize a list of strings (annexures or copy-to recipients), dropping blanks."""
    if not isinstance(raw_items, list):
        return []
    cleaned = []
    for item in raw_items:
        if isinstance(item, dict):
            val = str(item.get("text") or item.get("value") or item.get("name") or "").strip()
        else:
            val = str(item or "").strip()
        if val:
            cleaned.append(val)
    return cleaned


def validate_letter_data(data: dict) -> list:
    """
    Validate request-letter input dictionary and return a list of validation errors.
    """
    errors = []
    if not isinstance(data, dict):
        return ["Request letter payload must be a JSON object."]

    date_val = str(data.get("date", "") or "").strip()
    if not date_val:
        errors.append("Date is required.")

    from_raw = data.get("from_text", "")
    from_count = count_nonempty_lines(from_raw)
    if from_count == 0:
        errors.append("From section is required.")
    elif from_count > 4:
        errors.append("From section supports a maximum of 4 lines.")

    to_raw = data.get("to_text", "")
    to_count = count_nonempty_lines(to_raw)
    if to_count == 0:
        errors.append("To section is required.")
    elif to_count > 4:
        errors.append("To section supports a maximum of 4 lines.")

    subject_val = str(data.get("subject", "") or "").strip()
    if not subject_val:
        errors.append("Subject is required.")

    body1_val = str(data.get("body1", "") or "").strip()
    if not body1_val:
        errors.append("First body section is required.")

    signature_raw = data.get("signature", "")
    if count_nonempty_lines(signature_raw) == 0:
        errors.append("Signature / sender name is required.")

    return errors


def build_letter(data: dict) -> letter:
    """
    Build a `letter` instance from `letter.py` using its existing methods in order:
      - add_date()
      - add_from()
      - add_to()
      - add_through() (if provided)
      - add_subject()
      - add_ref() (if provided)
      - add_content()
      - add_table() (if any event detail is provided)
      - add_thankBody() (if provided)
      - add_thank()
      - add_annux() (if annexures provided)
      - add_copy() (if copy_to recipients provided)
      - add_approve() (always called at the end)
    """
    errors = validate_letter_data(data)
    if errors:
        raise ValidationError(errors[0])

    doc = letter()

    # 1. Date
    doc.add_date(escape_latex(str(data.get("date", "")).strip()))

    # 2. From (max 4 lines, joined with literal \n)
    from_lines = normalize_multiline_lines(data.get("from_text", ""), max_lines=4)
    doc.add_from(format_lines_for_letter(from_lines))

    # 3. To (max 4 lines, joined with literal \n)
    to_lines = normalize_multiline_lines(data.get("to_text", ""), max_lines=4)
    doc.add_to(format_lines_for_letter(to_lines))

    # 4. Through (optional)
    through_lines = normalize_multiline_lines(data.get("through_text", ""))
    if through_lines:
        doc.add_through(format_lines_for_letter(through_lines))

    # 5. Subject
    doc.add_subject(escape_latex(str(data.get("subject", "")).strip()))

    # 6. Reference (optional if left empty)
    ref_val = str(data.get("reference", "") or "").strip()
    if ref_val:
        doc.add_ref(escape_latex(ref_val))

    # 7. First Body Section (with salutation name defaulting to Sir/Madam)
    salutation = str(data.get("salutation", "") or "").strip() or "Sir/Madam"
    body1 = format_body_for_letter(data.get("body1", ""))
    doc.add_content(body1, name=escape_latex(salutation))

    # 8. Event / Programme Details Table
    event_details = data.get("event_details") if isinstance(data.get("event_details"), dict) else data
    filled_labels = []
    filled_values = []
    all_values = []
    for key, label in EVENT_DETAIL_FIELDS:
        val = str(event_details.get(key, "") or "").strip()
        all_values.append((label, val))
        if val:
            filled_labels.append(label)
            filled_values.append(escape_latex(val))

    if filled_values:
        if len(filled_values) == len(EVENT_DETAIL_FIELDS):
            doc.add_table(filled_values)
        else:
            doc.add_table(filled_values, bf=filled_labels)

    # 9. Second Body Section (optional if left empty)
    body2 = format_body_for_letter(data.get("body2", ""))
    if body2:
        doc.add_thankBody(body2)

    # 10. Yours sincerely + [Signature] + user signature text
    sig_lines = normalize_multiline_lines(data.get("signature", ""))
    doc.add_thank(format_lines_for_letter(sig_lines))

    # 11. Annexures (optional)
    annexures = _normalize_list_entries(data.get("annexures", []))
    if annexures:
        doc.add_annux([escape_latex(item) for item in annexures])

    # 12. Copy to (optional)
    copy_to = _normalize_list_entries(data.get("copy_to", []))
    if copy_to:
        doc.add_copy([escape_latex(item) for item in copy_to])

    # 13. Mandatory Approval Section via existing letter.add_approve()
    doc.add_approve()

    return doc
