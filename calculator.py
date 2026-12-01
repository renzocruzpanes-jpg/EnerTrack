"""
calculator.py - EnerTrack calculation engine.

The bill is computed the way a real Philippine electricity bill is computed:
the bill is a list of line items, every line is rounded to the centavo
(ROUND_HALF_UP), the lines of a group are added into a subtotal, and the
subtotals are added into the total amount payable.

Kinds of line item:
    kwh       -> amount = rate (PHP per kWh) x kWh
    kwh_tier  -> like kwh, but the rate depends on the bracket the total kWh
                 falls in (Meralco distribution); the rate applies to all kWh
    fixed     -> a fixed amount per bill (billed only when kWh > 0)
    pct       -> a percentage of group subtotals and/or of specific lines
                 (e.g. VAT on distribution = 12% of the distribution subtotal)
    tax_tiers -> marginal tiers (Meralco energy tax)

BATELEC I, BATELEC II, and Meralco are stored as itemized bills that follow
BATELEC_1.py, BATELEC_2.py, and MERALCO.py (Nov 2026 rate schedules). The
"custom rate" option has no itemized data, so it uses a simplified bill (base
rate + other charges + fixed fee, VAT on those, then charges not subject to
VAT) built with the same engine.

Electricity rates change every month. Update the rate strings below from the
latest rate schedule or billing statement of the utility.
"""

from decimal import Decimal, ROUND_HALF_UP

CENT = Decimal("0.01")
ZERO = Decimal("0")

# Utilities bill the whole kWh read from the meter (e.g. 6181 - 6056 = 125 kWh),
# never a fraction. When True, the estimated energy is rounded to the nearest
# whole kWh before the bill is computed, so an estimate is billed the same way
# as the real statement it is compared with.
BILL_WHOLE_KWH = True


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------
def r2(value):
    """Round a Decimal to the centavo, half up (the way bills are rounded)."""
    return Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)


def _d(value):
    """Convert any number to Decimal without binary floating-point noise."""
    return Decimal(str(value))


def _kwh(label, rate, base=False, key=None):
    return {"label": label, "type": "kwh", "rate": rate, "base": base, "key": key}


def _tier_kwh(label, tiers):
    """tiers: [(max_kwh, rate), ...]; max_kwh None = no upper limit."""
    return {"label": label, "type": "kwh_tier", "tiers": tiers}


def _fixed(label, amount):
    return {"label": label, "type": "fixed", "amount": amount}


def _pct(label, pct, of=(), of_lines=()):
    """pct of the subtotals of the groups in `of` plus the lines in `of_lines`."""
    return {"label": label, "type": "pct", "pct": pct, "of": of, "of_lines": of_lines}


def _tax_tiers(label, tiers):
    """tiers: [(from_kwh, to_kwh, rate_per_kwh), ...]; to_kwh None = no limit."""
    return {"label": label, "type": "tax_tiers", "tiers": tiers}


# --------------------------------------------------------------------------
# Utility billing structures (Nov 2026 rate schedules)
# --------------------------------------------------------------------------
UTILITY_RATES = {
    "BATELEC_I": {
        "name": "BATELEC I (Batangas I)",
        "model": "itemized",
        "base_rate": 7.5685,
        "groups": [
            {
                "key": "gen_trans",
                "label": "Generation and transmission (MPPCL, GNPD, IEMOP, NGCP)",
                "lines": [
                    _kwh("Generation Charge", "7.5685", base=True),
                    _kwh("OGA", "0.0000"),
                    _kwh("Transmission Charge - System", "0.4984"),
                    _kwh("Ancillary Service Charge - System", "0.2955"),
                ],
            },
            {
                "key": "distribution",
                "label": "Distribution revenue (BATELEC 1)",
                "lines": [
                    _kwh("Distribution Charge - System", "0.4613"),
                    _kwh("Supply Charge - System", "0.5376"),
                    _fixed("Metering Charge - Retail Customer", "5.00"),
                    _kwh("Metering Charge - System", "0.3205"),
                ],
            },
            {
                "key": "other_du",
                "label": "Other DU charges",
                "lines": [
                    _kwh("Reinvestment Fund/MCC", "0.2178"),
                ],
            },
            {
                "key": "vat",
                "label": "Government taxes (VAT)",
                "lines": [
                    _kwh("VAT on Generation", "0.8039"),
                    _kwh("VAT on Transmission", "0.0905"),
                    _kwh("VAT on Ancillary Service", "0.0419"),
                    _kwh("VAT on System Loss", "0.0000"),
                    _pct("VAT on Distribution (12% of distribution subtotal)", "0.12", of=["distribution"]),
                    _fixed("VAT on Others", "0.00"),
                ],
            },
            {
                "key": "non_vat",
                "label": "Government charges not subject to VAT",
                "lines": [
                    _kwh("System Loss", "0.6651"),
                    _kwh("Lifeline Subsidy", "0.0100"),
                    _kwh("SC Charge", "0.0001"),
                    _kwh("REC", "0.0073"),
                    _kwh("Missionary Electrification", "0.3397"),
                    _kwh("Environmental Charge", "0.0025"),
                    _kwh("NPC Stranded Debts", "0.0428"),
                    _kwh("FIT-ALL", "0.3359"),
                    _kwh("GEA-ALL", "0.0000"),
                ],
            },
        ],
    },
    "BATELEC_II": {
        "name": "BATELEC II (Batangas II - Mainland)",
        "model": "itemized",
        "base_rate": 6.9724,
        "groups": [
            {
                "key": "gen_trans",
                "label": "Generation, transmission, and system loss charges",
                "lines": [
                    _kwh("Generation System Charge", "6.9724", base=True),
                    _kwh("Transmission System Charge", "0.5023"),
                    _kwh("Ancillary Service Charge", "0.3040"),
                    _kwh("System Loss Charge", "0.8266"),
                ],
            },
            {
                "key": "distribution",
                "label": "Distribution charges",
                "lines": [
                    _kwh("Distribution System Charge", "0.2748"),
                    _kwh("Supply System Charge", "0.4140"),
                    _fixed("Metering Retail Charge", "5.00"),
                    _kwh("Metering System Charge", "0.3460"),
                ],
            },
            {
                "key": "other",
                "label": "Other charges",
                "lines": [
                    _kwh("Lifeline (Disc/Subs)", "0.0100"),
                    _kwh("Senior (Disc/Subs)", "0.0001"),
                ],
            },
            {
                "key": "universal",
                "label": "Universal charges",
                "lines": [
                    _kwh("Missionary Electrification Charge", "0.3397"),
                    _kwh("Environmental Charge", "0.0025"),
                    _kwh("NPC Stranded Debts", "0.0428"),
                    _kwh("Feed-In Tariff Allowance", "0.3359"),
                    _kwh("Green Energy Auction Allowance", "0.0000"),
                ],
            },
            {
                "key": "capex",
                "label": "Reinvestment fund for sustainable CAPEX",
                "lines": [
                    _kwh("Reinvestment Fund for Sustainable CAPEX", "0.3216"),
                ],
            },
            {
                "key": "vat",
                "label": "Value-added tax (VAT)",
                "lines": [
                    _kwh("Generation VAT Charge", "0.7836"),
                    _kwh("Transmission VAT Charge", "0.0603"),
                    _kwh("Ancillary VAT Charge", "0.0284"),
                    _kwh("Systems Loss VAT Charge", "0.0000"),
                    _pct("Distribution VAT Charge (12% of distribution subtotal)", "0.12", of=["distribution"]),
                    _fixed("Other VAT Charge", "0.00"),
                ],
            },
        ],
    },
    "MERALCO": {
        "name": "Meralco",
        "model": "itemized",
        "base_rate": 10.6349,
        "groups": [
            {
                "key": "gtsl",
                "label": "Generation, transmission, ancillary, and system loss",
                "lines": [
                    _kwh("Generation", "10.6349", base=True, key="gen"),
                    _kwh("Transmission", "0.7143", key="trans"),
                    _kwh("Ancillary Service", "0.4379", key="ancillary"),
                    _kwh("System Loss", "0.9705"),
                ],
            },
            {
                "key": "distribution",
                "label": "Distribution, supply, and metering",
                "lines": [
                    _tier_kwh("Distribution Charge", [
                        ("200", "1.0404"),
                        ("300", "1.3532"),
                        ("400", "1.6484"),
                        (None, "2.1627"),
                    ]),
                    _kwh("Supply Charge", "0.4617"),
                    _kwh("Metering Charge", "0.3126"),
                    _fixed("Supply Fixed Charge", "17.00"),
                    _fixed("Metering Fixed Charge", "6.00"),
                ],
            },
            {
                "key": "awat",
                "label": "AWAT and regulatory adjustments",
                "lines": [
                    _kwh("AWAT (Refund)/Collect 1", "-0.4278"),
                    _kwh("AWAT (Refund)/Collect 2", "-0.5861"),
                    _kwh("AWAT (Refund)/Collect 3", "-0.1733"),
                    _kwh("Reg Reset Fees Adj", "0.0000"),
                ],
            },
            {
                "key": "subsidies",
                "label": "Subsidies and RPT",
                "lines": [
                    _kwh("Senior Citizen Subsidy", "0.0001", key="senior"),
                    _kwh("Lifeline Rate Subsidy", "0.0100"),
                    _kwh("RPT Charge", "0.0090"),
                    _kwh("RPT Adj", "0.0015"),
                ],
            },
            {
                "key": "universal",
                "label": "Universal and renewable charges (not subject to VAT)",
                "lines": [
                    _kwh("Universal Charge", "0.3850"),
                    _kwh("FiT-All (Renewable)", "0.3359"),
                    _kwh("GEA-All (Renewable)", "0.0000"),
                ],
            },
            {
                "key": "vat",
                "label": "Value-added tax (VAT)",
                "lines": [
                    _pct("VAT on Generation", "0.0965", of_lines=["gen"]),
                    _pct("VAT on Transmission", "0.1199", of_lines=["trans"]),
                    _pct("VAT on Ancillary Service", "0.0936", of_lines=["ancillary"]),
                    _pct(
                        "VAT on Other Charges (12% of distribution + AWAT + senior citizen)",
                        "0.12",
                        of=["distribution", "awat"],
                        of_lines=["senior"],
                    ),
                ],
            },
            {
                "key": "energy_tax",
                "label": "Energy tax",
                "lines": [
                    _tax_tiers("Energy Tax", [
                        ("0", "650", "0.00"),
                        ("650", "1000", "0.10"),
                        ("1000", "1500", "0.20"),
                        ("1500", None, "0.35"),
                    ]),
                ],
            },
        ],
    },
}

DEFAULT_UTILITY = "BATELEC_II"


# --------------------------------------------------------------------------
# Bill model construction
# --------------------------------------------------------------------------
def _simple_model(rate_info):
    """Build an itemized structure from a simple rate dictionary."""
    base = max(ZERO, _d(rate_info.get("base_rate", 0)))
    other = max(ZERO, _d(rate_info.get("other_charges", 0)))
    non_vat = max(ZERO, _d(rate_info.get("non_vat_charges", 0)))
    vat = max(ZERO, _d(rate_info.get("vat_rate", "0.12")))
    fixed = max(ZERO, _d(rate_info.get("fixed_monthly_fee", "5.00")))
    return {
        "base_rate": float(base),
        "groups": [
            {
                "key": "vatable",
                "label": "Generation, delivery, and fixed charges",
                "lines": [
                    _kwh("Base rate", str(base), base=True),
                    _kwh("Other charges", str(other)),
                    _fixed("Fixed monthly fee", str(fixed)),
                ],
            },
            {
                "key": "vat",
                "label": "Value-added tax (VAT)",
                "lines": [_pct("VAT", str(vat), of=["vatable"])],
            },
            {
                "key": "non_vat",
                "label": "Charges not subject to VAT",
                "lines": [_kwh("Charges not subject to VAT", str(non_vat))],
            },
        ],
    }


def _resolve_model(utility_code, custom_rate):
    """Return (display_name, model, billing_model) for the preset or custom rate."""
    if isinstance(custom_rate, dict) and custom_rate:
        info = custom_rate
        name = info.get("name", utility_code)
    else:
        info = UTILITY_RATES.get(utility_code, UTILITY_RATES[DEFAULT_UTILITY])
        name = info.get("name", utility_code)

    if info.get("model") == "itemized" and info.get("groups"):
        return name, info, "itemized"
    return name, _simple_model(info), "simple"


# --------------------------------------------------------------------------
# Bill computation (line by line, centavo rounding)
# --------------------------------------------------------------------------
def _tier_rate(tiers, kwh):
    for max_kwh, rate in tiers:
        if max_kwh is None or kwh <= _d(max_kwh):
            return _d(rate)
    return _d(tiers[-1][1])


def _marginal_tax(tiers, kwh):
    total = ZERO
    for lower, upper, rate in tiers:
        high = kwh if upper is None else min(kwh, _d(upper))
        total += max(ZERO, high - _d(lower)) * _d(rate)
    return r2(total)


def _compute_bill(model, kwh):
    if kwh <= ZERO:
        return {
            "total": ZERO,
            "base_rate": _d(model.get("base_rate", 0)),
            "base_amount": ZERO,
            "fixed_with_vat": ZERO,
            "groups": [],
        }

    subtotals = {}
    fixed_parts = {}
    line_amounts = {}
    groups_out = []
    base_rate = _d(model.get("base_rate", 0))
    base_amount = ZERO
    fixed_with_vat = ZERO

    for group in model["groups"]:
        lines_out = []
        subtotal = ZERO
        fixed_sum = ZERO

        for line in group["lines"]:
            kind = line["type"]
            if kind == "kwh":
                rate = _d(line["rate"])
                amount = r2(rate * kwh)
                unit, shown = "per_kwh", float(rate)
                if line.get("base"):
                    base_rate = rate
                    base_amount = amount
            elif kind == "kwh_tier":
                rate = _tier_rate(line["tiers"], kwh)
                amount = r2(rate * kwh)
                unit, shown = "per_kwh", float(rate)
            elif kind == "fixed":
                amount = r2(_d(line["amount"]))
                unit, shown = "fixed", None
                fixed_sum += amount
                fixed_with_vat += amount
            elif kind == "pct":
                pct = _d(line["pct"])
                sources = line.get("of") or []
                if isinstance(sources, str):
                    sources = [sources]
                base_sum = sum((subtotals[g] for g in sources), ZERO)
                base_sum += sum((line_amounts[k] for k in line.get("of_lines", [])), ZERO)
                amount = r2(pct * base_sum)
                unit, shown = "percent_of_group", float(pct)
                fixed_with_vat += pct * sum((fixed_parts[g] for g in sources), ZERO)
            elif kind == "tax_tiers":
                amount = _marginal_tax(line["tiers"], kwh)
                unit, shown = "tiered", None
            else:
                raise ValueError(f"Unknown bill line type: {kind}")

            if line.get("key"):
                line_amounts[line["key"]] = amount
            subtotal += amount
            lines_out.append({
                "label": line["label"],
                "unit": unit,
                "rate": shown,
                "amount": float(amount),
            })

        subtotal = r2(subtotal)
        subtotals[group["key"]] = subtotal
        fixed_parts[group["key"]] = fixed_sum
        groups_out.append({
            "key": group["key"],
            "label": group["label"],
            "subtotal": float(subtotal),
            "lines": lines_out,
        })

    total = r2(sum(subtotals.values(), ZERO))
    return {
        "total": total,
        "base_rate": base_rate,
        "base_amount": base_amount,
        "fixed_with_vat": fixed_with_vat,
        "groups": groups_out,
    }


def calculate_bill_from_kwh(kwh, utility_code=DEFAULT_UTILITY, custom_rate=None):
    kwh_value = _d(kwh)
    if kwh_value < ZERO:
        raise ValueError("Monthly kWh consumption cannot be negative.")

    name, model, billing_model = _resolve_model(utility_code, custom_rate)
    bill = _compute_bill(model, kwh_value)
    return {
        "utility_name": name,
        "billing_model": billing_model,
        "kwh": float(kwh_value),
        "generation_charge": float(bill["base_amount"]),
        "total": float(bill["total"]),
        "fixed_charge_with_vat": float(r2(bill["fixed_with_vat"])),
        "breakdown": bill["groups"],
    }


# --------------------------------------------------------------------------
# Household bill (appliance list -> kWh -> bill)
# --------------------------------------------------------------------------
def calculate_household_bill(appliances, utility_code=DEFAULT_UTILITY, custom_rate=None, days=30, dormmates=2):
    default_days = max(1, int(days or 30))
    dormmates = max(1, int(dormmates or 2))

    utility_name, model, billing_model = _resolve_model(utility_code, custom_rate)

    # Energy of every appliance: kWh = (W x hours x days) / 1000 (Decimal precision)
    rows = []
    total_kwh = ZERO
    for item in appliances:
        watts = max(ZERO, _d(item.get("watts", 0)))
        hours = min(_d("24"), max(ZERO, _d(item.get("hours", 0))))
        active_days = min(30, max(1, int(item.get("days", default_days))))
        owner = str(item.get("owner", "Shared")).strip() or "Shared"

        kwh = (watts * hours * _d(active_days)) / _d("1000")
        total_kwh += kwh
        rows.append({
            "name": str(item.get("name", "Appliance")).strip() or "Appliance",
            "watts": float(watts),
            "hours": float(hours),
            "days": active_days,
            "owner": owner,
            "kwh": kwh,
        })

    bill = _compute_bill(model, total_kwh)
    total = bill["total"]
    fixed_with_vat = r2(bill["fixed_with_vat"])
    variable_total = total - fixed_with_vat
    base_rate = bill["base_rate"]

    shared_cost = ZERO
    personal_totals = {}
    itemized = []
    for row in rows:
        item_total = (variable_total * row["kwh"] / total_kwh) if total_kwh > ZERO else ZERO
        item_base = row["kwh"] * base_rate

        if row["owner"] == "Shared":
            shared_cost += item_total
        else:
            personal_totals[row["owner"]] = personal_totals.get(row["owner"], ZERO) + item_total

        itemized.append({
            "name": row["name"],
            "watts": row["watts"],
            "hours": row["hours"],
            "days": row["days"],
            "owner": row["owner"],
            "kwh": float(row["kwh"]),
            "base_cost": float(r2(item_base)),
            "total_cost": float(r2(item_total)),
        })

    cost_without_fees = bill["base_amount"]
    fees_and_taxes = total - cost_without_fees

    shared_pool_total = shared_cost + fixed_with_vat
    equal_shared_per_person = shared_pool_total / _d(dormmates)
    dormmate_shares = [
        {
            "owner": owner,
            "personal_cost": float(r2(p_cost)),
            "shared_portion": float(r2(equal_shared_per_person)),
            "total_due": float(r2(p_cost + equal_shared_per_person)),
        }
        for owner, p_cost in personal_totals.items()
    ]

    return {
        "utility_name": utility_name,
        "billing_model": billing_model,
        "days": default_days,
        "dormmates": dormmates,
        "total_kwh": float(total_kwh),
        "billed_kwh": float(total_kwh),
        "cost_without_fees": float(cost_without_fees),
        "fees_and_taxes": float(r2(fees_and_taxes)),
        "total_cost_with_fees": float(total),
        "fixed_charge_with_vat": float(fixed_with_vat),
        "shared_pool_total": float(r2(shared_pool_total)),
        "equal_shared_per_person": float(r2(equal_shared_per_person)),
        "dormmate_shares": dormmate_shares,
        "appliances": itemized,
        "breakdown": bill["groups"],
    }


def simulate_comparison(normal_appliances, saving_appliances, utility_code=DEFAULT_UTILITY, custom_rate=None, days=30, dormmates=2):
    normal = calculate_household_bill(
        normal_appliances, utility_code=utility_code, custom_rate=custom_rate, days=days, dormmates=dormmates
    )
    saving = calculate_household_bill(
        saving_appliances, utility_code=utility_code, custom_rate=custom_rate, days=days, dormmates=dormmates
    )

    kwh_saved = _d(normal["total_kwh"]) - _d(saving["total_kwh"])
    money_saved = r2(_d(normal["total_cost_with_fees"]) - _d(saving["total_cost_with_fees"]))
    percent_saved = (
        float(r2((money_saved / _d(normal["total_cost_with_fees"])) * _d("100")))
        if normal["total_cost_with_fees"] > 0 else 0.0
    )

    return {
        "normal": normal,
        "energy_saving": saving,
        "kwh_saved": float(kwh_saved),
        "money_saved": float(money_saved),
        "percent_saved": percent_saved,
    }