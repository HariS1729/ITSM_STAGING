from django.db import models
from django.db.models.functions import Lower

from tenants.models import TenantEvent, TenantOwned


RESOURCE_TYPES = ("hardware", "software")


class Resource(TenantOwned):
    """Tenant-level hardware or software resource that can be linked to tickets."""

    name = models.CharField(max_length=255)
    resource_type = models.CharField(max_length=100, blank=True)
    identifier = models.CharField(max_length=150, blank=True)
    description = models.TextField(blank=True)
    status = models.CharField(max_length=32, default="active")

    class Meta:
        db_table = "resource"
        constraints = [
            models.UniqueConstraint(fields=["tenant", "id"], name="resource_tenant_id_uniq"),
            models.UniqueConstraint(
                "tenant",
                Lower("name"),
                condition=models.Q(status="active"),
                name="resource_active_name_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(status__in=["active", "inactive", "retired"]),
                name="resource_status_valid",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(resource_type="")
                    | models.Q(resource_type__in=list(RESOURCE_TYPES))
                ),
                name="resource_type_hw_sw_valid",
            ),
        ]
        indexes = [
            models.Index(fields=["tenant", "status"], name="resource_status_idx"),
            models.Index(fields=["tenant", "resource_type"], name="resource_type_idx"),
        ]

    def __str__(self):
        return self.name


class EntityResourceLink(TenantEvent):
    """Attach a catalog resource or an external hyperlink (Others) to a ticket."""

    entity_type = models.CharField(max_length=32)
    entity_id = models.BigIntegerField()
    link_kind = models.CharField(max_length=16, default="resource")
    resource = models.ForeignKey(
        Resource,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="entity_links",
    )
    other_url = models.URLField(max_length=1024, blank=True)
    other_label = models.CharField(max_length=255, blank=True)

    class Meta:
        db_table = "entity_resource_link"
        constraints = [
            models.UniqueConstraint(
                fields=["tenant", "id"],
                name="ent_res_link_tenant_id_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    entity_type__in=["incident", "problem", "service_request"]
                ),
                name="ent_res_link_entity_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(link_kind__in=["resource", "other"]),
                name="ent_res_link_kind_valid",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(link_kind="resource", resource_id__isnull=False)
                    | (
                        models.Q(link_kind="other", resource_id__isnull=True)
                        & ~models.Q(other_url="")
                    )
                ),
                name="ent_res_link_shape_valid",
            ),
        ]
        indexes = [
            models.Index(
                fields=["tenant", "entity_type", "entity_id"],
                name="ent_res_link_entity_idx",
            ),
        ]
