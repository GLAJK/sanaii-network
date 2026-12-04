"""Shared pytest fixtures for Sanai'i Network backend tests."""
from io import BytesIO

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image
from rest_framework.test import APIClient

from apps.accounts.models import AdminProfile, SubAdminScope, User, UserRole
from apps.accounts.services import issue_tokens_for_user
from apps.categories.models import Category, Subcategory
from apps.categories.seed import seed_categories
from apps.companies.models import CompanyProfile
from apps.locations.seed import seed_cities
from apps.locations.services import create_or_update_location
from apps.profiles.models import CraftsmanProfile, CraftsmanServiceArea, CustomerProfile


@pytest.fixture(autouse=True)
def seed_taxonomy_and_cities(db):
    seed_categories()
    seed_cities()


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def auth_client():
    def _make(user: User) -> APIClient:
        client = APIClient()
        tokens = issue_tokens_for_user(user)
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
        client.user = user
        client.tokens = tokens
        return client

    return _make


@pytest.fixture
def make_image_file():
    def _make(name: str = "test.jpg", fmt: str = "JPEG", size=(64, 64)) -> SimpleUploadedFile:
        buf = BytesIO()
        img = Image.new("RGB", size, color=(40, 120, 200))
        img.save(buf, format=fmt)
        buf.seek(0)
        ctype = "image/jpeg" if fmt.upper() == "JPEG" else f"image/{fmt.lower()}"
        return SimpleUploadedFile(name, buf.read(), content_type=ctype)

    return _make


@pytest.fixture
def make_pdf_file():
    def _make(name: str = "doc.pdf") -> SimpleUploadedFile:
        return SimpleUploadedFile(name, b"%PDF-1.4\n%test-pdf\n%%EOF", content_type="application/pdf")

    return _make


@pytest.fixture
def customer_user(db):
    u = User.objects.create_user(email="customer1@example.com", password="StrongPass123!", role=UserRole.CUSTOMER)
    loc = create_or_update_location(city="القاهرة", district="مدينة نصر")
    CustomerProfile.objects.create(user=u, full_name="أحمد محمد", phone="01012345678", location=loc)
    return u


@pytest.fixture
def customer2_user(db):
    u = User.objects.create_user(email="customer2@example.com", password="StrongPass123!", role=UserRole.CUSTOMER)
    CustomerProfile.objects.create(user=u, full_name="سارة علي", phone="01022345678")
    return u


@pytest.fixture
def craftsman_user(db):
    u = User.objects.create_user(email="craftsman1@example.com", password="StrongPass123!", role=UserRole.CRAFTSMAN)
    cat = Category.objects.get(slug="plumbing")
    sub = Subcategory.objects.get(slug="heater")
    home = create_or_update_location(city="الجيزة", district="الدقي")
    profile = CraftsmanProfile.objects.create(
        user=u,
        full_name="محمود السباك",
        category=cat,
        subcategory=sub,
        experience_years=8,
        available_now=True,
        home_location=home,
        is_verified=True,
    )
    CraftsmanServiceArea.objects.create(
        craftsman=profile,
        city="القاهرة",
        district="المعادي",
        latitude=30.0444,
        longitude=31.2357,
        radius_km=20,
        is_primary=True,
    )
    return u


@pytest.fixture
def craftsman2_user(db):
    u = User.objects.create_user(email="craftsman2@example.com", password="StrongPass123!", role=UserRole.CRAFTSMAN)
    cat = Category.objects.get(slug="plumbing")
    sub = Subcategory.objects.get(slug="leaks")
    profile = CraftsmanProfile.objects.create(
        user=u,
        full_name="كريم السباك",
        category=cat,
        subcategory=sub,
        experience_years=3,
        available_now=True,
        is_verified=False,
    )
    CraftsmanServiceArea.objects.create(
        craftsman=profile,
        city="اسوان",
        latitude=24.0889,
        longitude=32.8998,
        radius_km=15,
        is_primary=True,
    )
    return u


@pytest.fixture
def company_user(db):
    u = User.objects.create_user(email="company1@example.com", password="StrongPass123!", role=UserRole.COMPANY)
    loc = create_or_update_location(city="القاهرة", district="العاشر")
    CompanyProfile.objects.create(
        user=u,
        company_name="مصنع النيل الهندسي",
        contact_email="company1@example.com",
        contact_phone="01112345678",
        business_location=loc,
        is_verified=True,
    )
    return u


@pytest.fixture
def company2_user(db):
    u = User.objects.create_user(email="company2@example.com", password="StrongPass123!", role=UserRole.COMPANY)
    CompanyProfile.objects.create(user=u, company_name="شركة الدلتا", contact_email="company2@example.com")
    return u


@pytest.fixture
def main_admin_user(db):
    u = User.objects.create_user(
        email="mainadmin@example.com",
        password="StrongPass123!",
        role=UserRole.MAIN_ADMIN,
        is_staff=True,
    )
    AdminProfile.objects.create(user=u, full_name="Main Platform Admin")
    return u


@pytest.fixture
def plumbing_sub_admin(db):
    u = User.objects.create_user(email="subadmin_plumbing@example.com", password="StrongPass123!", role=UserRole.SUB_ADMIN)
    AdminProfile.objects.create(user=u, full_name="Plumbing SubAdmin")
    cat = Category.objects.get(slug="plumbing")
    SubAdminScope.objects.create(user=u, category=cat)
    return u


@pytest.fixture
def mechanics_sub_admin(db):
    u = User.objects.create_user(email="subadmin_mechanics@example.com", password="StrongPass123!", role=UserRole.SUB_ADMIN)
    AdminProfile.objects.create(user=u, full_name="Mechanics SubAdmin")
    cat = Category.objects.get(slug="mechanics")
    SubAdminScope.objects.create(user=u, category=cat)
    return u
