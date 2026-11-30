from django.db import models
from django.db.models.functions import Lower

from tenants.models import TenantOwned

ACTIVE = ["active", "inactive"]


def tenant_id_constraint(name):
    return models.UniqueConstraint(fields=["tenant", "id"], name=name)


class Customer(TenantOwned):
    name = models.CharField(max_length=255)
    industry_type = models.CharField(max_length=100, blank=True)
    contact_email = models.EmailField()
    phone = models.CharField(max_length=30, blank=True)
    csat_score = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    region = models.CharField(max_length=100, blank=True)
    address = models.TextField(blank=True)
    country = models.CharField(max_length=100, blank=True)
    status = models.CharField(max_length=32, default="active")

    class Meta:
        db_table = "customer"
        constraints = [
            tenant_id_constraint("customer_tenant_id_uniq"),
            models.UniqueConstraint(
                Lower("name"),
                "tenant",
                condition=models.Q(status="active"),
                name="customer_active_name_uniq",
            ),
            models.CheckConstraint(condition=models.Q(status__in=ACTIVE), name="customer_status_valid"),
        ]
        indexes = [models.Index(fields=["tenant", "status"], name="customer_status_idx")]

    def __str__(self):
        return self.name


class Service(TenantOwned):
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    status = models.CharField(max_length=32, default="active")

    class Meta:
        db_table = "service"
        constraints = [
            tenant_id_constraint("service_tenant_id_uniq"),
            models.UniqueConstraint(
                Lower("name"),
                "tenant",
                condition=models.Q(status="active"),
                name="service_active_name_uniq",
            ),
            models.CheckConstraint(condition=models.Q(status__in=ACTIVE), name="service_status_valid"),
        ]

    def __str__(self):
        return self.name


class CustomerService(TenantOwned):
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name="customer_services")
    service = models.ForeignKey(Service, on_delete=models.PROTECT, related_name="customer_services")
    status = models.CharField(max_length=32, default="active")

    class Meta:
        db_table = "customer_service"
        constraints = [
            models.UniqueConstraint(
                fields=["tenant", "customer", "service"],
                name="customer_service_pk_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(status__in=ACTIVE),
                name="customer_service_status_valid",
            ),
        ]


class CustomerContract(TenantOwned):
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name="contracts")
    contract_path = models.CharField(max_length=1024)
    status = models.CharField(max_length=32, default="active")

    class Meta:
        db_table = "customer_contract"
        constraints = [
            tenant_id_constraint("customer_contract_tenant_id_uniq"),
            models.CheckConstraint(
                condition=models.Q(status__in=ACTIVE),
                name="customer_contract_status_valid",
            ),
        ]
        indexes = [
            models.Index(fields=["tenant", "customer", "-created_at"], name="contract_customer_idx"),
        ]


class Asset(TenantOwned):
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name="assets")
    service = models.ForeignKey(
        Service,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="assets",
    )
    name = models.CharField(max_length=255)
    asset_class = models.CharField(max_length=100, blank=True)
    unique_id = models.CharField(max_length=100, null=True, blank=True)
    hostname = models.CharField(max_length=255, null=True, blank=True)
    criticality = models.CharField(max_length=50, blank=True)
    location = models.CharField(max_length=150, blank=True)
    status = models.CharField(max_length=32, default="active")

    class Meta:
        db_table = "asset"
        constraints = [
            tenant_id_constraint("asset_tenant_id_uniq"),
            models.UniqueConstraint(
                fields=["tenant", "unique_id"],
                condition=models.Q(unique_id__isnull=False),
                name="asset_unique_id_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(status__in=["active", "inactive", "retired"]),
                name="asset_status_valid",
            ),
        ]
        indexes = [
            models.Index(fields=["tenant", "name"], name="asset_name_idx"),
            models.Index(fields=["tenant", "status"], name="asset_status_idx"),
        ]

    def __str__(self):
        return self.name
