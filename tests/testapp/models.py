import datetime

from django.db import models


class Client(models.Model):
    """A customer; sales point to it and protect it from deletion."""

    name = models.CharField(max_length=100)
    notes = models.TextField(blank=True)

    def __str__(self):
        """The client's name."""
        return self.name


class Tag(models.Model):
    """A label on sales (many-to-many)."""

    name = models.CharField(max_length=30)

    def __str__(self):
        """The tag's name."""
        return self.name


class Sales(models.Model):
    """A sales document with items, the main model of the test admin."""

    STATUS = [("draft", "Draft"), ("posted", "Posted")]

    slug = models.CharField(max_length=20)
    date = models.DateField(default=datetime.date(2025, 1, 1))
    client = models.ForeignKey(Client, on_delete=models.PROTECT)
    status = models.CharField(max_length=10, choices=STATUS, default="draft")
    value = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    tags = models.ManyToManyField(Tag, blank=True)
    attachment = models.FileField(upload_to="attachments/", blank=True)

    class Meta:
        verbose_name_plural = "sales"

    def __str__(self):
        """The sales slug."""
        return self.slug


class SalesItem(models.Model):
    """One line of a sales document, edited in a tabular inline."""

    sales = models.ForeignKey(Sales, on_delete=models.CASCADE, related_name="items")
    product = models.CharField(max_length=50)
    quantity = models.PositiveIntegerField(default=1)
    price = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    def __str__(self):
        """Quantity and product."""
        return f"{self.quantity} x {self.product}"


class Delivery(models.Model):
    """A delivery of a sales document, edited in the changelist (list_editable)."""

    sales = models.ForeignKey(Sales, on_delete=models.CASCADE)
    due = models.DateField()
    delivered = models.BooleanField(default=False)

    class Meta:
        verbose_name_plural = "deliveries"

    def __str__(self):
        """The sales slug and the due date."""
        return f"{self.sales} on {self.due}"
