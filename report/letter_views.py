"""
Views for the Request Letter Generator feature.
Kept separate from report/views.py to preserve existing Report Generator logic untouched.
"""
import json
import logging
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_http_methods
from django.core.exceptions import ValidationError

from report.letter_builder import build_letter, validate_letter_data
from report.views import check_rate_limit, record_rate_limit_request, sanitize_filename
from report.dynamicdocs import (
    compile_pdf,
    DynamicDocsCompileError,
    DynamicDocsTimeoutError,
    DynamicDocsConfigError,
    DynamicDocsError,
)

logger = logging.getLogger(__name__)

SESSION_KEY_LETTER = "request_letter"


def _extract_letter_payload(request) -> dict:
    """
    Extract request-letter payload from JSON request body if present,
    persisting it in session; otherwise load from session.
    """
    if request.body:
        try:
            parsed = json.loads(request.body.decode("utf-8"))
        except (ValueError, TypeError, UnicodeDecodeError):
            raise ValidationError("Invalid JSON payload.")
        if not isinstance(parsed, dict):
            raise ValidationError("Request letter payload must be a JSON object.")
        if parsed:
            request.session[SESSION_KEY_LETTER] = parsed
            request.session.modified = True
            return parsed

    return request.session.get(SESSION_KEY_LETTER, {})


@ensure_csrf_cookie
def request_letter_page(request):
    """
    Render the SPA index template initialized on the Request Letter view.
    """
    context = {
        "initial_view": "request-letter",
        "report_data_json": "null",
    }
    return render(request, "index.html", context)


@ensure_csrf_cookie
@require_http_methods(["GET", "POST"])
def letter_data_view(request):
    """
    Save and load Request Letter form data in request.session['request_letter'].
    """
    if request.method == "GET":
        data = request.session.get(SESSION_KEY_LETTER, {})
        return JsonResponse({"status": "success", "data": data})

    try:
        payload = json.loads(request.body.decode("utf-8")) if request.body else {}
    except (ValueError, TypeError, UnicodeDecodeError):
        return JsonResponse({"error": "Invalid JSON payload."}, status=400)

    if not isinstance(payload, dict):
        return JsonResponse({"error": "Payload must be a JSON object."}, status=400)

    request.session[SESSION_KEY_LETTER] = payload
    request.session.modified = True
    return JsonResponse({"status": "success", "data": payload})


@ensure_csrf_cookie
@require_http_methods(["GET", "POST"])
def letter_generate_code_view(request):
    """
    Generate LaTeX code for the Request Letter using `letter.py` and return it as JSON.
    """
    if not request.session.session_key:
        request.session.save()

    try:
        data = _extract_letter_payload(request)
    except ValidationError as e:
        return JsonResponse({"status": "error", "errors": [e.message]}, status=400)

    errors = validate_letter_data(data)
    if errors:
        return JsonResponse({"status": "error", "errors": errors}, status=400)

    try:
        doc = build_letter(data)
        code = doc.get_template()
    except ValidationError as e:
        return JsonResponse({"status": "error", "errors": [str(e)]}, status=400)
    except Exception as e:
        logger.exception("Unexpected error generating request letter LaTeX code:")
        return JsonResponse({"status": "error", "errors": [f"Letter build error: {e}"]}, status=500)

    safe_name = sanitize_filename(data.get("subject", ""), fallback="request_letter")
    return JsonResponse({
        "status": "success",
        "code": code,
        "filename": f"{safe_name}.tex",
        "lines": len(code.splitlines()),
        "characters": len(code),
    })


@ensure_csrf_cookie
@require_http_methods(["POST"])
def letter_generate_pdf_view(request):
    """
    Build the Request Letter LaTeX document using `letter.py`, compile it to PDF
    via DynamicDocs, and return application/pdf.
    """
    rate_error = check_rate_limit(request.session)
    if rate_error:
        msg, status_code = rate_error
        return JsonResponse({"status": "error", "error": msg, "rate_limited": True}, status=status_code)

    if not request.session.session_key:
        request.session.save()

    try:
        data = _extract_letter_payload(request)
    except ValidationError as e:
        return JsonResponse({"status": "error", "errors": [e.message]}, status=400)

    errors = validate_letter_data(data)
    if errors:
        return JsonResponse({"status": "error", "errors": errors}, status=400)

    record_rate_limit_request(request.session)

    try:
        doc = build_letter(data)
        latex_source = doc.get_template()
    except ValidationError as e:
        return JsonResponse({"status": "error", "errors": [str(e)]}, status=400)
    except Exception as e:
        logger.exception("Unexpected error building request letter LaTeX document:")
        return JsonResponse({"status": "error", "errors": [f"Letter build error: {e}"]}, status=500)

    try:
        pdf_bytes = compile_pdf({"texFileContent": latex_source})
    except DynamicDocsCompileError as e:
        logger.error(f"DynamicDocs compilation error for request letter: {e}")
        return JsonResponse({
            "status": "compile_error",
            "error": str(e),
            "log_tail": e.log_tail,
        }, status=502)
    except DynamicDocsTimeoutError as e:
        logger.error(f"DynamicDocs timeout error for request letter: {e}")
        return JsonResponse({
            "status": "timeout",
            "error": str(e),
        }, status=504)
    except DynamicDocsConfigError as e:
        logger.error(f"DynamicDocs configuration error for request letter: {e}")
        return JsonResponse({
            "status": "config_error",
            "error": str(e),
        }, status=500)
    except DynamicDocsError as e:
        logger.error(f"DynamicDocs error for request letter: {e}")
        return JsonResponse({
            "status": "error",
            "error": str(e),
        }, status=502)
    except Exception as e:
        logger.exception("Unexpected error during request letter PDF compilation:")
        return JsonResponse({"status": "error", "error": f"Internal compilation error: {e}"}, status=500)

    safe_name = sanitize_filename(data.get("subject", ""), fallback="request_letter")
    response = HttpResponse(pdf_bytes, content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="{safe_name}.pdf"'
    return response
