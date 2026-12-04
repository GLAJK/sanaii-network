"""Tests for craftsman National-ID verification, encryption, retention cleanup, access control, and company verification."""
import logging
from datetime import timedelta
from unittest.mock import patch

import pytest
from django.core.management import call_command
from django.utils import timezone

from apps.common.storage import private_encrypted_storage
from apps.verification.models import ApplicationStatus, CraftsmanApplication


@pytest.mark.django_db
class TestVerificationAndSecurity:
    VALID_NID = "29001010100135"
    UNDERAGE_NID = "31501010100135"

    def test_craftsman_application_encrypts_id_image_never_auto_approves_and_never_leaks_nid(
        self,
        auth_client,
        craftsman2_user,
        customer_user,
        plumbing_sub_admin,
        mechanics_sub_admin,
        main_admin_user,
        make_image_file,
        caplog,
    ):
        c2 = auth_client(craftsman2_user)
        img_file = make_image_file("id_front.jpg")
        raw_img_bytes = img_file.read()
        img_file.seek(0)

        mocked_ai = {
            "parsed_id": {"valid": True, "birth_date": "1990-01-01", "age": 36, "governorate": "القاهرة", "gender": "male"},
            "ocr": {"ok": False, "error": "ocr_engine_unavailable"},
            "consistency": {"dob_match": True, "gender_match": True, "governorate_match": True},
            "duplicate": {"is_duplicate": False, "exact_id_match": [], "same_phone": [], "same_name_and_birthdate": []},
            "checks": [{"check": "national_id_format_valid", "passed": True, "errors": []}],
            "trust": {
                "trust_score": 92,
                "recommendation": "recommend_approve",
                "positive_factors_ar": ["الرقم القومي سليم الشكل"],
                "risk_factors_ar": [],
                "guard_rails_applied": False,
            },
        }

        with caplog.at_level(logging.DEBUG):
            with patch("apps.verification.services.verify_national_id", return_value=mocked_ai) as mock_verify:
                resp = c2.post(
                    "/api/v1/craftsman-applications",
                    {
                        "national_id": self.VALID_NID,
                        "full_name": "كريم السباك",
                        "birth_date": "1990-01-01",
                        "gender": "male",
                        "governorate": "القاهرة",
                        "phone": "01055566677",
                        "category_slug": "plumbing",
                        "subcategory_slug": "leaks",
                        "experience_years": 3,
                        "proof_docs_count": 2,
                        "id_image": img_file,
                    },
                    format="multipart",
                )

        assert resp.status_code == 201, resp.json()
        app_id = resp.json()["id"]
        assert resp.json()["ai_trust_score"] == 92
        assert resp.json()["status"] == ApplicationStatus.SUBMITTED
        # Never auto-approved by high AI score
        craftsman2_user.craftsman_profile.refresh_from_db()
        assert craftsman2_user.craftsman_profile.is_verified is False

        # Never leaks full national ID in API response or logs
        assert self.VALID_NID not in str(resp.json())
        assert self.VALID_NID not in caplog.text

        # AI commit=True was called after DB persistence
        mock_verify.assert_called_once()
        assert mock_verify.call_args.kwargs["commit"] is True
        assert mock_verify.call_args.kwargs["application_id"] == app_id

        # Stored image on disk is encrypted (ciphertext != plaintext bytes)
        app_obj = CraftsmanApplication.objects.get(id=app_id)
        assert app_obj.encrypted_id_image_key
        stored_cipher = private_encrypted_storage._local_path(app_obj.encrypted_id_image_key).read_bytes()
        assert stored_cipher != raw_img_bytes
        assert private_encrypted_storage.read_decrypted(app_obj.encrypted_id_image_key) == raw_img_bytes

        # Duplicate national ID submission blocked
        dup = c2.post(
            "/api/v1/craftsman-applications",
            {
                "national_id": self.VALID_NID,
                "full_name": "كريم السباك",
                "birth_date": "1990-01-01",
                "gender": "male",
                "governorate": "القاهرة",
                "phone": "01055566677",
                "category_slug": "plumbing",
            },
            format="json",
        )
        assert dup.status_code == 409

        # ID image access strictly restricted to Main Admin and plumbing Sub-Admin
        doc_url = f"/api/v1/admin/applications/{app_id}/id-document"
        assert auth_client(customer_user).get(doc_url).status_code == 403
        assert auth_client(craftsman2_user).get(doc_url).status_code == 403
        assert auth_client(mechanics_sub_admin).get(doc_url).status_code == 403
        assert auth_client(plumbing_sub_admin).get(doc_url).status_code == 200
        assert auth_client(main_admin_user).get(doc_url).status_code == 200

        # Human Sub-Admin approval grants verified badge
        approve_resp = auth_client(plumbing_sub_admin).post(
            f"/api/v1/admin/applications/{app_id}/approve",
            {"notes": "المستندات سليمة"},
            format="json",
        )
        assert approve_resp.status_code == 200
        craftsman2_user.craftsman_profile.refresh_from_db()
        assert craftsman2_user.craftsman_profile.is_verified is True

        # Retention cleanup command deletes expired encrypted blob
        app_obj.refresh_from_db()
        app_obj.id_image_expires_at = timezone.now() - timedelta(days=1)
        app_obj.save(update_fields=["id_image_expires_at"])
        call_command("cleanup_expired_id_documents")
        app_obj.refresh_from_db()
        assert app_obj.encrypted_id_image_key == ""
        assert app_obj.id_image_purged_at is not None

    def test_underage_and_invalid_national_ids_rejected(self, auth_client, craftsman2_user):
        c2 = auth_client(craftsman2_user)
        for bad_nid in (self.UNDERAGE_NID, "12345", "19001010100135"):
            resp = c2.post(
                "/api/v1/craftsman-applications",
                {
                    "national_id": bad_nid,
                    "full_name": "متقدم",
                    "birth_date": "2015-01-01",
                    "gender": "male",
                    "governorate": "القاهرة",
                    "phone": "01055566677",
                    "category_slug": "plumbing",
                },
                format="json",
            )
            assert resp.status_code == 400
            assert bad_nid not in str(resp.json())

    def test_company_verification_separate_workflow(
        self, auth_client, company2_user, main_admin_user, plumbing_sub_admin, make_pdf_file
    ):
        comp = auth_client(company2_user)
        # Missing required documents rejected
        bad = comp.post(
            "/api/v1/company-verifications",
            {"business_registration_number": "CR-12345"},
            format="json",
        )
        assert bad.status_code == 400

        ok = comp.post(
            "/api/v1/company-verifications",
            {
                "business_registration_number": "CR-98765",
                "tax_card_number": "TX-55555",
                "commercial_register": make_pdf_file("cr.pdf"),
                "tax_card": make_pdf_file("tax.pdf"),
            },
            format="multipart",
        )
        assert ok.status_code == 201
        ver_id = ok.json()["id"]
        company2_user.company_profile.refresh_from_db()
        assert company2_user.company_profile.is_verified is False

        # Sub-Admin cannot approve company verification
        assert auth_client(plumbing_sub_admin).post(f"/api/v1/admin/company-verifications/{ver_id}/approve").status_code == 403

        # Main Admin approves -> verified flag granted
        app_resp = auth_client(main_admin_user).post(
            f"/api/v1/admin/company-verifications/{ver_id}/approve",
            {"notes": "Verified business documents"},
            format="json",
        )
        assert app_resp.status_code == 200
        company2_user.company_profile.refresh_from_db()
        assert company2_user.company_profile.is_verified is True
