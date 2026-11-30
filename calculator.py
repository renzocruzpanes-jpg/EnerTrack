"""
calculator.py - EnerTrack calculation engine.

The bill is computed the way a real Philippine electricity bill is computed:
the bill is a list of line items, every line is rounded to the centavo
(ROUND_HALF_UP), the lines of a group are added into a subtotal, and the
subtotals are added into the total amount payable.

Three kinds of line item are used:
    kwh   -> amount = rate (PHP per kWh) x kWh
    fixed -> a fixed amount per bill (e.g. the fixed metering charge)
    pct   -> a percentage of another group's subtotal
             (e.g. VAT on distribution = 12% of the distribution subtotal)

BATELEC I, BATELEC II, and Meralco are stored as itemized bills (the rates are
the ones printed on real billing statements). The "custom rate" option has no
itemized data, so it uses a simplified bill (base rate + other charges + fixed
fee, VAT on those, then charges not subject to VAT) built with the same engine.

Electricity rates change every month. Update the rate strings below from the
latest billing statement of the utility.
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


def _billed_kwh(total_kwh):
    """kWh that the bill is computed on (whole kWh, half up, like a meter)."""
    exact = _d(round(total_kwh, 6))
    if BILL_WHOLE_KWH:
        return exact.quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return _d(round(total_kwh, 4))


def _kwh(label, rate, base=False):
    return {"label": label, "type": "kwh", "rate": rate, "base": base}


def _fixed(label, amount):
    return {"label": label, "type": "fixed", "amount": amount}


def _pct(label, pct, of):
    return {"label": label, "type": "pct", "pct": pct, "of": of}


# --------------------------------------------------------------------------
# Utility billing structures
# --------------------------------------------------------------------------
UTILITY_RATES = {
    # BATELEC I - itemized exactly as printed on the billing statement
    # (125 kWh used, current bill PHP 1,469.01). Same rates as BATELEC_1.py.
    "BATELEC_I": {
        "name": "BATELEC I (Batangas I)",
        "model": "itemized",
        "base_rate": 6.9991,  # generation charge, shown in the utility list
        "groups": [
            {
                "key": "gen_trans",
                "label": "Generation and transmission (MPPCL, GNPD, IEMOP, NGCP)",
                "lines": [
                    _kwh("Generation Charge", "6.9991", base=True),
                    _kwh("Transmission Charge - System", "0.3773"),
                    _kwh("Ancillary Service Charge - System", "0.4030"),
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
                    _kwh("VAT on Generation", "0.8189"),
                    _kwh("VAT on Transmission", "0.0717"),
                    _kwh("VAT on Ancillary Service", "0.0580"),
                    _kwh("VAT on System Loss", "0.0000"),
                    _pct("VAT on Distribution (12% of distribution subtotal)", "0.12", "distribution"),
                    _fixed("VAT on Others", "0.00"),
                ],
            },
            {
                "key": "non_vat",
                "label": "Government charges not subject to VAT",
                "lines": [
                    _kwh("System Loss", "0.5455"),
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

    # BATELEC II - itemized exactly as printed on the billing statement
    # (232 kWh used, current bill PHP 2,735.57). Same rates as BATELEC_2.py.
    "BATELEC_II": {
        "name": "BATELEC II (Batangas II - Mainland)",
        "model": "itemized",
        "base_rate": 7.1035,  # generation system charge
        "groups": [
            {
                "key": "gen_trans",
                "label": "Generation, transmission, and system loss charges",
                "lines": [
                    _kwh("Generation System Charge", "7.1035", base=True),
                    _kwh("Transmission System Charge", "0.3422"),
                    _kwh("Ancillary Service Charge", "0.5518"),
                    _kwh("System Loss Charge", "0.8571"),
                ],
            },
            {
                "key": "distribution",
                "label": "Distribution charges",
                "lines": [
                    _kwh("Distribution System Charge", "0.2748"),
                    _kwh("Supply Retail Charge", "0.0000"),
                    _kwh("Supply System Charge", "0.4140"),
                    _fixed("Metering Retail Charge", "5.00"),
                    _kwh("Metering System Charge", "0.3460"),
                ],
            },
            {
                "key": "other",
                "label": "Other charges and adjustments",
                "lines": [
                    _kwh("Lifeline (Disc/Subs)", "0.0100"),
                    _kwh("Lifeline Rate Adjustment", "0.0000"),
                    _kwh("Loan Condonation", "0.0000"),
                    _kwh("Senior (Disc/Subs)", "0.0001"),
                    _kwh("Senior Rate Adjustment", "0.0000"),
                ],
            },
            {
                "key": "universal",
                "label": "Universal charges",
                "lines": [
                    _kwh("Missionary Electrification Charge", "0.2763"),
                    _kwh("Environmental Charge", "0.0025"),
                    _kwh("NPC Stranded Contract Cost", "0.0000"),
                    _kwh("NPC Stranded Debts", "0.0428"),
                    _kwh("Feed-In Tariff Allowance", "0.2011"),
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
                "key": "government",
                "label": "Government revenue",
                "lines": [
                    _kwh("Franchise Tax", "0.0000"),
                    _kwh("Business Tax", "0.0000"),
                    _kwh("Real Property Tax", "0.0000"),
                ],
            },
            {
                "key": "vat",
                "label": "Value-added tax (VAT)",
                "lines": [
                    _kwh("Generation VAT Charge", "0.7198"),
                    _kwh("Transmission VAT Charge", "0.0411"),
                    _kwh("Ancillary VAT Charge", "0.0511"),
                    _kwh("Systems Loss VAT Charge", "0.0871"),
                    _pct("Distribution VAT Charge (12% of distribution subtotal)", "0.12", "distribution"),
                    _fixed("Other VAT Charge", "0.00"),
                    _kwh("DA Adjustment VAT Charge", "0.0000"),
                ],
            },
        ],
    },

    # Meralco - follows MERALCO.py (281 kWh, total amount due PHP 4,465.95).
    # The Meralco "Bill Computation Summary" shows only totals per category, so
    # distribution and government taxes use blended per-kWh rates
    # (e.g. 287.23 / 281 kWh = 1.0222). Meralco has no separate fixed charge
    # line in this model.
    "MERALCO": {
        "name": "Meralco",
        "model": "itemized",
        "base_rate": 10.6349,  # generation
        "groups": [
            {
                "key": "gen_trans",
                "label": "Generation, transmission, and system loss",
                "lines": [
                    _kwh("Generation", "10.6349", base=True),
                    _kwh("Transmission", "1.1522"),
                    _kwh("System Loss", "0.9705"),
                ],
            },
            {
                "key": "distribution",
                "label": "Distribution (Meralco)",
                "lines": [
                    _kwh("Distribution (Meralco)", "1.0222"),
                ],
            },
            {
                "key": "subsidies",
                "label": "Subsidies and credits",
                "lines": [
                    _kwh("Senior Citizen", "0.0001"),
                    _kwh("Lifeline", "0.0100"),
                    _kwh("Applied Credits", "-0.0067"),
                ],
            },
            {
                "key": "government_taxes",
                "label": "Government taxes",
                "lines": [
                    _kwh("Government Taxes", "1.3889"),
                ],
            },
            {
                "key": "universal",
                "label": "Universal and renewable charges",
                "lines": [
                    _kwh("Universal Charges", "0.3850"),
                    _kwh("FiT-All (Renewable)", "0.3359"),
                    _kwh("GEA-All (Renewable)", "0.0000"),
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
    base = max(0.0, float(rate_info.get("base_rate", 0)))
    other = max(0.0, float(rate_info.get("other_charges", 0)))
    non_vat = max(0.0, float(rate_info.get("non_vat_charges", 0)))
    vat = max(0.0, float(rate_info.get("vat_rate", 0.12)))
    fixed = max(0.0, float(rate_info.get("fixed_monthly_fee", 5.00)))
    return {
        "base_rate": base,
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
                "lines": [_pct("VAT", str(vat), "vatable")],
            },
            {
                "key": "non_vat",
                "label": "Charges not subject to VAT",
                "lines": [_kwh("Charges not subject to VAT", str(non_vat))],
            },
        ],
    }


def _resolve_model(utility_code, custom_rate):
    """Return (display_name, model) for the preset or the custom rate."""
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
def _compute_bill(model, kwh, bill_zero_kwh=False):
    """
    Compute the itemized bill for `kwh` (Decimal).

    Returns a dict with the total, the generation (base) charge, the part of
    the bill that does not depend on kWh (fixed charges plus the VAT on them),
    and a breakdown of every group and line.

    A bill for zero kWh is empty, unless `bill_zero_kwh` is True (the household
    has appliances but they use less than half a kWh): then only the fixed
    charges, and the VAT on them, are billed, as a real bill would.
    """
    if kwh <= ZERO and not bill_zero_kwh:
        return {
            "total": ZERO,
            "base_rate": _d(model.get("base_rate", 0)),
            "base_amount": ZERO,
            "fixed_with_vat": ZERO,
            "groups": [],
        }

    subtotals = {}
    fixed_parts = {}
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
                unit = "per_kwh"
                shown = float(rate)
                if line.get("base"):
                    base_rate = rate
                    base_amount = amount
            elif kind == "fixed":
                amount = r2(_d(line["amount"]))
                unit = "fixed"
                shown = None
                fixed_sum += amount
                fixed_with_vat += amount
            elif kind == "pct":
                pct = _d(line["pct"])
                amount = r2(pct * subtotals[line["of"]])
                unit = "percent_of_group"
                shown = float(pct)
                fixed_with_vat += pct * fixed_parts[line["of"]]
            else:
                raise ValueError(f"Unknown bill line type: {kind}")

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
    """
    Compute the bill for a known amount of energy (for example the kWh printed
    on a billing statement). Used to check the billing structure against a
    real bill and to compare estimates with billed amounts.
    """
    name, model, billing_model = _resolve_model(utility_code, custom_rate)
    bill = _compute_bill(model, _d(kwh))
    return {
        "utility_name": name,
        "billing_model": billing_model,
        "kwh": float(_d(kwh)),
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

    # Energy of every appliance: kWh = (W x hours x days) / 1000
    rows = []
    total_kwh = 0.0
    for item in appliances:
        watts = max(0.0, float(item.get("watts", 0)))
        hours = min(24.0, max(0.0, float(item.get("hours", 0))))
        active_days = min(30, max(1, int(item.get("days", default_days))))
        owner = str(item.get("owner", "Shared")).strip() or "Shared"

        kwh = (watts * hours * active_days) / 1000.0
        total_kwh += kwh
        rows.append({
            "name": str(item.get("name", "Appliance")).strip() or "Appliance",
            "watts": watts,
            "hours": hours,
            "days": active_days,
            "owner": owner,
            "kwh": kwh,
        })

    # Bill of the whole household, computed line by line on whole kWh
    billed_kwh = _billed_kwh(total_kwh)
    bill = _compute_bill(model, billed_kwh, bill_zero_kwh=total_kwh > 0)
    total = bill["total"]
    fixed_with_vat = r2(bill["fixed_with_vat"])
    variable_total = total - fixed_with_vat
    base_rate = bill["base_rate"]

    # The part of the bill that depends on energy is shared among appliances
    # in proportion to their kWh, so the appliance costs add up to the bill
    # (less the fixed charges, which belong to no single appliance).
    shared_cost = ZERO
    personal_totals = {}
    itemized = []
    for row in rows:
        if total_kwh > 0:
            item_total = variable_total * _d(row["kwh"]) / _d(total_kwh)
        else:
            item_total = ZERO
        item_base = _d(row["kwh"]) * base_rate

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
            "kwh": round(row["kwh"], 2),
            "base_cost": float(r2(item_base)),
            "total_cost": float(r2(item_total)),
        })

    cost_without_fees = bill["base_amount"]
    fees_and_taxes = total - cost_without_fees

    # Dormmate fair share: shared appliances + fixed charges split equally
    shared_pool_total = shared_cost + fixed_with_vat
    equal_shared_per_person = shared_pool_total / dormmates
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
        "total_kwh": round(total_kwh, 2),
        "billed_kwh": float(billed_kwh),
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

    kwh_saved = round(normal["total_kwh"] - saving["total_kwh"], 2)
    money_saved = round(normal["total_cost_with_fees"] - saving["total_cost_with_fees"], 2)
    percent_saved = (
        round((money_saved / normal["total_cost_with_fees"]) * 100, 1)
        if normal["total_cost_with_fees"] > 0 else 0.0
    )

    return {
        "normal": normal,
        "energy_saving": saving,
        "kwh_saved": kwh_saved,
        "money_saved": money_saved,
        "percent_saved": percent_saved,
    }