"""Authentication, token lifecycle, suspension, and RBAC tests."""
import pytest


@pytest.mark.django_db
class TestAuthAndRBAC:
    def test_public_registration_for_allowed_roles(self, api_client):
        for role, email in [
            ("customer", "newcust@example.com"),
            ("craftsman", "newcraft@example.com"),
            ("company", "newcomp@example.com"),
        ]:
            resp = api_client.post(
                "/api/v1/auth/register",
                {
                    "email": email,
                    "password": "VeryStrongPassword!99",
                    "role": role,
                    "full_name": "Test User",
                    "phone": "01099887766" if role == "customer" else None,
                },
                format="json",
            )
            assert resp.status_code == 201, resp.json()
            assert "tokens" in resp.json()
            assert "access" in resp.json()["tokens"]
            assert "password" not in resp.json()["user"]

    def test_public_registration_rejects_admin_roles(self, api_client):
        for role in ("main_admin", "sub_admin"):
            resp = api_client.post(
                "/api/v1/auth/register",
                {"email": f"{role}@example.com", "password": "VeryStrongPassword!99", "role": role},
                format="json",
            )
            assert resp.status_code in (400, 403)
            assert "error" in resp.json()

    def test_login_invalid_credentials_and_token_refresh_logout(self, api_client, customer_user):
        bad = api_client.post(
            "/api/v1/auth/login",
            {"email": customer_user.email, "password": "WrongPassword!"},
            format="json",
        )
        assert bad.status_code == 401
        assert "error" in bad.json()

        good = api_client.post(
            "/api/v1/auth/login",
            {"email": customer_user.email, "password": "StrongPass123!"},
            format="json",
        )
        assert good.status_code == 200
        tokens = good.json()["tokens"]

        refreshed = api_client.post(
            "/api/v1/auth/token/refresh",
            {"refresh": tokens["refresh"]},
            format="json",
        )
        assert refreshed.status_code == 200
        new_refresh = refreshed.json()["refresh"]
        new_access = refreshed.json()["access"]

        # Logout blacklists the current refresh token
        api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {new_access}")
        out = api_client.post("/api/v1/auth/logout", {"refresh": new_refresh}, format="json")
        assert out.status_code == 200

        reuse = api_client.post("/api/v1/auth/token/refresh", {"refresh": new_refresh}, format="json")
        assert reuse.status_code == 401

    def test_suspended_account_blocked_on_all_endpoints(self, auth_client, customer_user, api_client):
        client = auth_client(customer_user)
        assert client.get("/api/v1/auth/me").status_code == 200

        customer_user.is_suspended = True
        customer_user.save(update_fields=["is_suspended"])

        # Existing access token is immediately rejected
        blocked = client.get("/api/v1/auth/me")
        assert blocked.status_code == 401

        # Login is rejected
        login = api_client.post(
            "/api/v1/auth/login",
            {"email": customer_user.email, "password": "StrongPass123!"},
            format="json",
        )
        assert login.status_code == 401

    def test_unauthorized_role_access(self, auth_client, customer_user, craftsman_user):
        cust_client = auth_client(customer_user)
        assert cust_client.post("/api/v1/craftsmen/me/portfolio", {"title": "Test"}, format="json").status_code == 403
        assert cust_client.get("/api/v1/admin/dashboard").status_code == 403

        craft_client = auth_client(craftsman_user)
        assert (
            craft_client.post(
                "/api/v1/jobs",
                {"title": "Test", "description": "Need plumber", "city": "القاهرة"},
                format="json",
            ).status_code
            == 403
        )

    def test_password_change(self, auth_client, customer_user, api_client):
        client = auth_client(customer_user)
        resp = client.post(
            "/api/v1/auth/change-password",
            {"old_password": "StrongPass123!", "new_password": "EvenStrongerPass!456"},
            format="json",
        )
        assert resp.status_code == 200
        login = api_client.post(
            "/api/v1/auth/login",
            {"email": customer_user.email, "password": "EvenStrongerPass!456"},
            format="json",
        )
        assert login.status_code == 200
