"""Sample data for the tests, the demo and the measurement script."""

import datetime
from decimal import Decimal

from .models import Client, Delivery, Sales, SalesItem, Tag


def seed(clients=300, sales=250, items=10, deliveries=30):
    """Create clients, tags, sales spread over 2024 and 2025, items on the first sale, and deliveries."""
    client_rows = Client.objects.bulk_create(Client(name=f"Client {i:03d}") for i in range(1, clients + 1))
    tags = Tag.objects.bulk_create(Tag(name=name) for name in ("retail", "export", "priority"))
    start = datetime.date(2024, 1, 1)
    sales_rows = Sales.objects.bulk_create(
        Sales(
            slug=f"S-{i:03d}",
            date=start + datetime.timedelta(days=i * 3),
            client=client_rows[i % clients],
            status="posted" if i % 3 == 0 else "draft",
            value=Decimal(i * 17 % 2000),
        )
        for i in range(1, sales + 1)
    )
    Sales.tags.through.objects.bulk_create(
        Sales.tags.through(sales=row, tag=tag) for i, row in enumerate(sales_rows) for tag in tags[: i % 4]
    )
    SalesItem.objects.bulk_create(
        SalesItem(sales=sales_rows[0], product=f"Product {i}", quantity=i, price=Decimal("2.50")) for i in range(items)
    )
    Delivery.objects.bulk_create(
        Delivery(sales=sales_rows[i % sales], due=start + datetime.timedelta(days=i)) for i in range(deliveries)
    )
    return sales_rows
