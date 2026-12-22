"""Synthetic dense graph for the optional Playwright rendering check only."""

from datetime import date, timedelta
from uuid import UUID

from test_reconciliation import command, data, source

from app.schemas.intelligence import Binding, Window
from app.schemas.reconciliation import IdentityLink
from app.services.intelligence.analysis import analyse
from app.services.reconciliation.settlement import reconcile


def graph_fixture():
    docs = []
    anchors = {}
    identities = []
    bindings = []
    decisions = {}
    for i in range(36):
        issuer = i % 6
        buyer = (issuer + 1 + (i // 6) % 4) % 6
        day = date(2026, 12, 1) + timedelta(days=i // 2)
        amount = str(1200 + i * 113)
        seller = "Supplier " + chr(65 + issuer)
        payer = "Supplier " + chr(65 + buyer)
        bill = source(
            2 * i + 1,
            "invoice",
            invoice_number=f"INV-{i}",
            currency="INR",
            total=amount,
            invoice_date=day.isoformat(),
            seller=seller,
            buyer=payer,
        )
        event = source(
            2 * i + 2,
            "payment_proof",
            reference=f"TX-{i}",
            invoice_reference=f"INV-{i}",
            amount=amount,
            currency="INR",
            payment_date=day.isoformat(),
            payer=payer,
            recipient=seller,
        )
        docs.extend((bill, event))
        for field in [*bill.fields[-2:], *event.fields[-2:]]:
            if field.value in anchors:
                identities.append(
                    IdentityLink(
                        first=anchors[field.value], second=field.id, decision="same", revision=1
                    )
                )
            else:
                anchors[field.value] = field.id
        bindings.append(
            Binding(
                extraction=bill.extraction,
                account=UUID(int=1000 + issuer // 2),
                facts=[UUID(int=9000 + i)],
            )
        )
        key = f"{bill.extraction}:doc|{event.extraction}:doc"
        decisions[key] = command(key, amount)
    case = data(*docs)
    case.identities = identities
    window = Window.model_validate({"start": "2026-12-01", "end": "2026-12-31"})
    return analyse(window, case, reconcile(case, decisions), bindings)
