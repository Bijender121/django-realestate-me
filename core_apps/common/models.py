import uuid
from typing import cast

from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class TimeStampedModel(models.Model):
    pkid = models.BigAutoField(primary_key=True, editable=False)
    id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True
        ordering = ["-created_at", "-updated_at"]


class ContentView(TimeStampedModel):
    content_type = models.ForeignKey(
        ContentType, on_delete=models.CASCADE, verbose_name=_("Content Type")
    )
    object_id = models.PositiveIntegerField(verbose_name=_("Object ID"))
    content_object = GenericForeignKey("content_type", "object_id")

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="content_views",
        verbose_name=_("User"),
    )

    viewer_ip = models.GenericIPAddressField(
        verbose_name=_("Viewer IP Address"), null=True, blank=True
    )
    last_viewed = models.DateTimeField()

    objects = models.Manager()

    class Meta(TimeStampedModel.Meta):
        verbose_name = _("Content View")
        verbose_name_plural = _("Content Views")
        unique_together = [
            "content_type",
            "object_id",
            "user",
            "viewer_ip",
        ]

    def __str__(self) -> str:
        user = cast(AbstractUser | None, self.user)
        viewer = user.get_full_name() if user else "Anonymous"
        return f"{self.content_object} viewed by {viewer} from IP {self.viewer_ip}"

    @classmethod
    def record_view(
        cls,
        content_object: models.Model,
        user: AbstractUser | None,
        viewer_ip: str | None,
    ) -> None:
        cls.objects.update_or_create(
            content_type=ContentType.objects.get_for_model(content_object),
            object_id=content_object.pk,
            user=user,
            viewer_ip=viewer_ip,
            defaults={"last_viewed": timezone.now},
        )
