"""Craftsman skills, certificates, and work portfolio models."""
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.common.models import TimeStampedUUIDModel
from apps.common.validators import validate_document_file, validate_image_file


class CraftsmanSkill(TimeStampedUUIDModel):
    craftsman = models.ForeignKey(
        "profiles.CraftsmanProfile",
        on_delete=models.CASCADE,
        related_name="skills",
    )
    name = models.CharField(max_length=100)
    category = models.ForeignKey(
        "categories.Category",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="craftsman_skills",
    )
    subcategory = models.ForeignKey(
        "categories.Subcategory",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="craftsman_skills",
    )

    class Meta:
        db_table = "portfolios_craftsman_skill"
        constraints = [
            models.UniqueConstraint(fields=["craftsman", "name"], name="uniq_craftsman_skill_name"),
        ]

    def __str__(self) -> str:
        return f"{self.craftsman} - {self.name}"


class Certificate(TimeStampedUUIDModel):
    craftsman = models.ForeignKey(
        "profiles.CraftsmanProfile",
        on_delete=models.CASCADE,
        related_name="certificates",
    )
    title = models.CharField(max_length=160)
    issuer = models.CharField(max_length=160, blank=True)
    issued_year = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(1960), MaxValueValidator(2035)],
    )
    document = models.FileField(
        upload_to="portfolios/certificates/",
        validators=[validate_document_file],
        null=True,
        blank=True,
    )

    class Meta:
        db_table = "portfolios_certificate"

    def __str__(self) -> str:
        return f"{self.title} ({self.craftsman})"


class PortfolioItem(TimeStampedUUIDModel):
    craftsman = models.ForeignKey(
        "profiles.CraftsmanProfile",
        on_delete=models.CASCADE,
        related_name="portfolio_items",
    )
    title = models.CharField(max_length=180)
    description = models.TextField(blank=True)
    category = models.ForeignKey(
        "categories.Category",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="portfolio_items",
    )
    subcategory = models.ForeignKey(
        "categories.Subcategory",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="portfolio_items",
    )
    skills = models.ManyToManyField(CraftsmanSkill, blank=True, related_name="portfolio_items")
    completed_year = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(1980), MaxValueValidator(2035)],
    )

    class Meta:
        db_table = "portfolios_portfolio_item"
        ordering = ("-created_at",)

    def __str__(self) -> str:
        return f"{self.title} ({self.craftsman})"


class PortfolioImage(TimeStampedUUIDModel):
    portfolio_item = models.ForeignKey(
        PortfolioItem,
        on_delete=models.CASCADE,
        related_name="images",
    )
    image = models.ImageField(
        upload_to="portfolios/images/",
        validators=[validate_image_file],
    )
    caption = models.CharField(max_length=200, blank=True)
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        db_table = "portfolios_portfolio_image"
        ordering = ("sort_order", "created_at")
