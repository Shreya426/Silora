import itertools
from collections import Counter, defaultdict
from decimal import Decimal
from statistics import median, quantiles

from app.schemas.intelligence import Analysis, Movement

from .network import associations, emit


def detect(a: Analysis, events: list[Movement]) -> None:
    w = a.window
    anchors = associations(a)
    groups: dict[tuple[str, str, str], list[Movement]] = defaultdict(list)
    for event in events:
        for role, key in (("received", event.receiver), ("paid", event.sender)):
            if key:
                groups[role, anchors.get(key, key), event.currency].append(event)
    for (role, subject, currency), items in sorted(groups.items()):
        items.sort(key=lambda x: (x.day, x.record))
        now = [x for x in items if x.day >= w.start]
        if now:
            analyse_group(a, subject, role, currency, items, now, anchors)


def analyse_group(
    a: Analysis,
    subject: str,
    role: str,
    currency: str,
    items: list[Movement],
    now: list[Movement],
    anchors: dict[str, str],
) -> None:
    window = a.window
    past = [x for x in items if x.day < window.start]

    def flag(
        category: str,
        rule: str,
        observed: object,
        baseline: object,
        explanation: str,
        group: list[Movement] | None = None,
    ) -> None:
        emit(
            a,
            category,
            role + "_" + rule,
            subject,
            str(observed),
            str(baseline),
            explanation,
            [ref for item in (group or items) for ref in item.sources],
            currency,
        )

    amounts = Counter(x.amount for x in now)
    amount, repeats = amounts.most_common(1)[0]
    if repeats >= 3:
        flag(
            "sequence",
            "equal_amount",
            f"{repeats} x {amount}",
            "3 identical values",
            "Separate allocated payments share an exact value.",
            [x for x in now if x.amount == amount],
        )
    rounded = [x for x in now if x.amount % 1000 == 0]
    if len(rounded) >= 3:
        flag(
            "amount",
            "round",
            len(rounded),
            "3 multiples of 1,000",
            "Repeated whole multiples of 1,000 currency units.",
            rounded,
        )
    if window.threshold and currency == window.currency:
        near = [x for x in now if window.threshold * Decimal("0.9") <= x.amount < window.threshold]
        if len(near) >= 2:
            flag(
                "amount",
                "near_threshold",
                len(near),
                window.threshold,
                "Two or more values in the 90% to below 100% band.",
                near,
            )
        for day in sorted({x.day for x in now}):
            parts = [x for x in now if x.day == day and x.amount < window.threshold]
            total = sum(x.amount for x in parts)
            if len(parts) >= 2 and total >= window.threshold:
                flag(
                    "sequence",
                    "possible_split",
                    total,
                    window.threshold,
                    "Sub-threshold payments on one date reach the configured comparison amount. Purpose is unknown.",
                    parts,
                )
    crowded = max(
        ([x for x in now if 0 <= (x.day - first.day).days <= 1] for first in now), key=len
    )
    if len(crowded) >= 3:
        flag(
            "frequency",
            "burst",
            len(crowded),
            "3 in two calendar days",
            "Payments cluster on the same or adjacent dates.",
            crowded,
        )
    gaps = [(b.day - a.day).days for a, b in itertools.pairwise(now)]
    if gaps.count(1) >= 2:
        flag(
            "temporal",
            "daily_sequence",
            gaps.count(1),
            "2 one-day intervals",
            "Repeated one-day intervals in the observation window.",
            now,
        )
    if len(now) >= 4:
        # Non-overlapping ordered pairs, with day-scale timing only.
        seen: dict[tuple[Decimal, Decimal, int], int] = {}
        for i, (left, right) in enumerate(itertools.pairwise(now)):
            signature = (left.amount, right.amount, (right.day - left.day).days)
            first = seen.setdefault(signature, i)
            if i - first >= 2 and signature[0] != signature[1]:
                flag(
                    "sequence",
                    "repeated_pair",
                    f"{left.amount} then {right.amount}",
                    "two disjoint pairs",
                    f"The same ordered values recur with a {signature[2]} day interval.",
                    now[first : first + 2] + now[i : i + 2],
                )
                break
    buckets = Counter(((window.start - x.day).days - 1) // window.days for x in past)
    if past and (now[0].day - past[-1].day).days >= window.days * 2:
        flag(
            "temporal",
            "reactivation",
            (now[0].day - past[-1].day).days,
            window.days * 2,
            "Calendar days since last observed payment exceed two windows.",
        )
    if len(buckets) < 3:
        flag(
            "coverage",
            "insufficient_baseline",
            len(buckets),
            "3 populated historical windows",
            "Insufficient baseline. Missing windows may represent incomplete evidence.",
        )
        return
    rate = Decimal(str(median([Decimal(buckets[i]) for i in range(window.periods)])))
    if rate and len(now) >= rate * window.multiple:
        change = (Decimal(len(now)) / rate - 1) * 100
        flag(
            "frequency",
            "increase",
            len(now),
            rate,
            f"Count increased {change:.1f}% against median payments per {window.days} days over {window.periods} prior windows. Trigger at {window.multiple} times median. Check seasonal activity and gaps in the available documents.",
        )
    elif not rate:
        flag(
            "coverage",
            "zero_median",
            len(now),
            "positive median required",
            "Sparse history prevents a frequency ratio.",
        )
    if len(past) >= 6:
        values = [x.amount for x in past]
        centre = median(values)
        mad = median([abs(x - centre) for x in values])
        low, _, high = quantiles(values, n=4, method="inclusive")
        fence = max(centre + 3 * mad, high + Decimal("1.5") * (high - low), centre * Decimal("1.5"))
        if max(amounts) > fence:
            flag(
                "amount",
                "upper_tail",
                max(amounts),
                f"median {centre}, MAD {mad}, upper fence {fence}",
                "Largest payment exceeds all three historical guards.",
            )
        if len(now) >= 3 and median([x.amount for x in now]) > max(high, centre * 2):
            flag(
                "amount",
                "distribution_shift",
                median([x.amount for x in now]),
                centre,
                "Current median exceeds both twice historical median and historical Q3.",
            )
        intervals = [(y.day - x.day).days for x, y in itertools.pairwise(past)]
        if (
            len(now) >= 3
            and all(x.day.weekday() < 5 for x in past)
            and all(x.day.weekday() >= 5 for x in now)
        ):
            flag(
                "temporal",
                "weekday_shift",
                len(now),
                "only weekday dates previously observed",
                "All current payment dates fall on weekends. Check posting conventions.",
            )
        if len(gaps) >= 2 and median(intervals) > 0 and median(gaps) * 3 < median(intervals):
            flag(
                "temporal",
                "interval_change",
                median(gaps),
                median(intervals),
                "Median gap in calendar days fell below one third of its historical value.",
            )
    else:
        flag(
            "coverage",
            "amount_history",
            len(past),
            "6 historical payments",
            "Insufficient amount and interval baseline.",
        )
    if role == "paid":

        def exposure(group: list[Movement]) -> dict[str, Decimal]:
            totals: dict[str, Decimal] = defaultdict(Decimal)
            for x in group:
                if x.receiver:
                    totals[anchors.get(x.receiver, x.receiver)] += x.amount
            return totals

        old, new = exposure(past), exposure(now)
        if not old or not new:
            return
        for key in sorted(new.keys() - old.keys()):
            flag(
                "counterparty",
                "new_party",
                key,
                "absent in prior windows",
                "New recipient observation for this payer. Unresolved identity can explain novelty.",
                past
                + [x for x in now if x.receiver and anchors.get(x.receiver, x.receiver) == key],
            )
        peak = max(new, key=lambda k: new[k])
        share = new[peak] / sum(new.values())
        previous = old.get(peak, Decimal(0)) / sum(old.values())
        if len(now) >= 3 and share >= Decimal("0.75") and share - previous >= Decimal("0.30"):
            flag(
                "counterparty",
                "concentration",
                f"{share:.1%}",
                f"{previous:.1%}",
                "Leading recipient share of identified exposure reached 75% and rose at least 30 percentage points.",
            )
