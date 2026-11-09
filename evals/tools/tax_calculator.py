import re

def calculate_tax(income: float, regime: str = "old", deductions: dict = None) -> dict:
    deductions = deductions or {}
    if regime not in ("old", "new"):
        raise ValueError("regime must be 'old' or 'new'")
    
    taxable = income
    if regime == "old":
        taxable = income - sum(deductions.values())
    
    if taxable <= 0:
        return {"taxable_income": taxable, "tax": 0.0, "regime": regime, "effective_rate": 0.0}
    
    if regime == "old":
        if taxable <= 250000:
            tax = 0.0
        elif taxable <= 500000:
            tax = (taxable - 250000) * 0.05
        elif taxable <= 1000000:
            tax = 12500 + (taxable - 500000) * 0.20
        else:
            tax = 112500 + (taxable - 1000000) * 0.30
    else:
        if taxable <= 300000:
            tax = 0.0
        elif taxable <= 600000:
            tax = (taxable - 300000) * 0.05
        elif taxable <= 900000:
            tax = 15000 + (taxable - 600000) * 0.10
        elif taxable <= 1200000:
            tax = 45000 + (taxable - 900000) * 0.15
        elif taxable <= 1500000:
            tax = 90000 + (taxable - 1200000) * 0.20
        else:
            tax = 150000 + (taxable - 1500000) * 0.30
    
    surcharge = tax * 0.04
    total_tax = tax + surcharge
    effective_rate = (total_tax / income) * 100 if income > 0 else 0.0
    
    return {
        "taxable_income": round(taxable, 2),
        "tax_before_surcharges": round(tax, 2),
        "surcharge": round(surcharge, 2),
        "total_tax": round(total_tax, 2),
        "effective_rate": round(effective_rate, 2),
        "regime": regime,
    }
