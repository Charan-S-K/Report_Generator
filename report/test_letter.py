"""
Tests for Request Letter Generator builder, views, routing, and letter.py integration.
"""
import json
from unittest.mock import patch
from django.test import TestCase, Client
from django.urls import reverse
from django.core.exceptions import ValidationError

from letter import letter
from report.letter_builder import build_letter, validate_letter_data


def sample_payload(**overrides):
    data = {
        "date": "08/07/2006",
        "from_text": "Charan Tej S K\nStudent Coordinator\nDepartment of Information Science and Engineering\nJSSATEB, Bengaluru",
        "to_text": "HOD\nDepartment of ISE\nJSSATEB\nBengaluru",
        "through_text": "Dr. Ramesh Kumar\nHead of the Department\nDepartment of Information Science and Engineering",
        "subject": "Request for permission to organize a technical workshop on Artificial Intelligence and Cybersecurity.",
        "reference": "Department Student Activity Proposal Ref. No. ISE/2026/045.",
        "salutation": "Sir",
        "body1": r"On behalf of the Department of Information Science and Engineering, I kindly request permission.\nThe proposed workshop aims to provide practical exposure.",
        "event_details": {
            "proposed_date": "20/12/2026",
            "time": "10:00 AM to 04:00 PM",
            "venue": "Seminar Hall, Main Academic Block",
            "duration": "One Day",
            "participants": "Approximately 100 Students",
            "organized_by": "Department of ISE",
        },
        "body2": r"The workshop will include expert sessions and hands-on activities.\n\nThank you for your consideration.",
        "signature": "Charan Tej S K\nStudent Coordinator\nDepartment of Information Science and Engineering",
        "annexures": [
            "Detailed Workshop Proposal",
            "Proposed Event Schedule",
            "List of Resource Persons",
        ],
        "copy_to": [
            "Head of the Department, ISE",
            "Dean Student Welfare",
            "Office Copy",
        ],
    }
    data.update(overrides)
    return data


class RequestLetterIntegrationTests(TestCase):
    def setUp(self):
        self.client = Client()

    def test_request_letter_route_renders_and_sidebar_order(self):
        response = self.client.get(reverse("request_letter"))
        self.assertEqual(response.status_code, 200)
        html = response.content.decode("utf-8")

        self.assertIn('data-nav="request-letter"', html)
        self.assertIn("Request Letter Generator", html)
        self.assertIn('id="letterSheet"', html)
        self.assertIn('id="btnGenerateLetterCode"', html)
        self.assertIn('id="btnGenerateLetterPdf"', html)

        # Verify sidebar order: Generate PDF -> Request Letter -> About Us
        pos_gen = html.index('data-nav="generate"')
        pos_req = html.index('data-nav="request-letter"')
        pos_about = html.index('data-nav="about"')
        self.assertTrue(pos_gen < pos_req < pos_about)

    def test_reuses_letter_py_methods(self):
        payload = sample_payload()
        with (
            patch.object(letter, "add_date", wraps=letter.add_date, autospec=True) as mock_date,
            patch.object(letter, "add_from", wraps=letter.add_from, autospec=True) as mock_from,
            patch.object(letter, "add_to", wraps=letter.add_to, autospec=True) as mock_to,
            patch.object(letter, "add_through", wraps=letter.add_through, autospec=True) as mock_through,
            patch.object(letter, "add_subject", wraps=letter.add_subject, autospec=True) as mock_subject,
            patch.object(letter, "add_ref", wraps=letter.add_ref, autospec=True) as mock_ref,
            patch.object(letter, "add_content", wraps=letter.add_content, autospec=True) as mock_content,
            patch.object(letter, "add_table", wraps=letter.add_table, autospec=True) as mock_table,
            patch.object(letter, "add_thankBody", wraps=letter.add_thankBody, autospec=True) as mock_thank_body,
            patch.object(letter, "add_thank", wraps=letter.add_thank, autospec=True) as mock_thank,
            patch.object(letter, "add_annux", wraps=letter.add_annux, autospec=True) as mock_annux,
            patch.object(letter, "add_copy", wraps=letter.add_copy, autospec=True) as mock_copy,
            patch.object(letter, "add_approve", wraps=letter.add_approve, autospec=True) as mock_approve,
        ):
            doc = build_letter(payload)
            tex = doc.get_template()

            mock_date.assert_called_once()
            mock_from.assert_called_once()
            mock_to.assert_called_once()
            mock_through.assert_called_once()
            mock_subject.assert_called_once()
            mock_ref.assert_called_once()
            mock_content.assert_called_once()
            mock_table.assert_called_once()
            mock_thank_body.assert_called_once()
            mock_thank.assert_called_once()
            mock_annux.assert_called_once()
            mock_copy.assert_called_once()
            mock_approve.assert_called_once()

            # Verify add_from & add_to received literal \n joined lines
            from_arg = mock_from.call_args[0][1]
            self.assertEqual(
                from_arg,
                r"Charan Tej S K\nStudent Coordinator\nDepartment of Information Science and Engineering\nJSSATEB, Bengaluru",
            )
            to_arg = mock_to.call_args[0][1]
            self.assertEqual(to_arg, r"HOD\nDepartment of ISE\nJSSATEB\nBengaluru")

        self.assertIn(r"\textbf{Date: 08/07/2006}", tex)
        self.assertIn(r"Charan Tej S K\\Student Coordinator\\", tex)
        self.assertIn(r"APPROVAL SECTION", tex)
        self.assertIn(r"1. Approving Authority: Principal", tex)
        self.assertIn(r"2. Approving Authority: Dean Student Welfare", tex)
        self.assertIn(r"Annexure I -- Detailed Workshop Proposal", tex)
        self.assertIn(r"\item Head of the Department, ISE", tex)
        self.assertNotIn(r"\\\\", tex.replace(r"\\&", ""))

    def test_optional_fields_omitted_when_empty(self):
        payload = sample_payload(
            through_text="",
            reference="",
            event_details={
                "proposed_date": "",
                "time": "",
                "venue": "",
                "duration": "",
                "participants": "",
                "organized_by": "",
            },
            body2="",
            annexures=[],
            copy_to=[],
        )
        doc = build_letter(payload)
        tex = doc.get_template()

        self.assertNotIn(r"\textbf{Through:}", tex)
        self.assertNotIn(r"\textbf{Reference:}", tex)
        self.assertNotIn(r"\begin{tabularx}", tex)
        self.assertNotIn(r"\textbf{Annexures:}", tex)
        self.assertNotIn(r"\textbf{Copy to:}", tex)
        # Approval section is still mandatory
        self.assertIn("APPROVAL SECTION", tex)

    def test_validation_max_four_lines_and_required_fields(self):
        too_many_from = sample_payload(from_text="L1\nL2\nL3\nL4\nL5")
        errors = validate_letter_data(too_many_from)
        self.assertTrue(any("4 lines" in e for e in errors))

        too_many_to = sample_payload(to_text="L1\nL2\nL3\nL4\nL5")
        errors_to = validate_letter_data(too_many_to)
        self.assertTrue(any("4 lines" in e for e in errors_to))

        with self.assertRaises(ValidationError):
            build_letter(sample_payload(date=""))

    def test_latex_escaping_and_newline_handling(self):
        payload = sample_payload(
            subject="R&D Workshop 100% Free & Open ($0)",
            body1=r"First line with 50% discount & snacks.\nSecond line here.",
        )
        doc = build_letter(payload)
        tex = doc.get_template()
        self.assertIn(r"R\&D Workshop 100\% Free \& Open (\$0)", tex)
        self.assertIn(r"First line with 50\% discount \& snacks.\\Second line here.", tex)

    def test_generate_code_endpoint(self):
        res = self.client.post(
            reverse("letter_generate_code"),
            data=json.dumps(sample_payload()),
            content_type="application/json",
        )
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(body["status"], "success")
        self.assertIn(r"\documentclass[12pt,a4paper]{article}", body["code"])
        self.assertIn("APPROVAL SECTION", body["code"])
        self.assertTrue(body["filename"].endswith(".tex"))

    def test_generate_code_validation_error(self):
        res = self.client.post(
            reverse("letter_generate_code"),
            data=json.dumps(sample_payload(subject="")),
            content_type="application/json",
        )
        self.assertEqual(res.status_code, 400)
        body = res.json()
        self.assertEqual(body["status"], "error")
        self.assertTrue(len(body["errors"]) >= 1)

    @patch("report.letter_views.compile_pdf")
    def test_generate_pdf_endpoint_success(self, mock_compile):
        mock_compile.return_value = b"%PDF-1.4\n%MockPDFContent"
        res = self.client.post(
            reverse("letter_generate"),
            data=json.dumps(sample_payload()),
            content_type="application/json",
        )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res["Content-Type"], "application/pdf")
        self.assertIn("attachment; filename=", res["Content-Disposition"])
        self.assertTrue(res.content.startswith(b"%PDF-1.4"))

        # Verify compile_pdf received dict with texFileContent from letter.py
        mock_compile.assert_called_once()
        arg = mock_compile.call_args[0][0]
        self.assertIn("texFileContent", arg)
        self.assertIn("APPROVAL SECTION", arg["texFileContent"])
