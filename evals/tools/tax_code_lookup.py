TAX_CODES = {
    "80C": "Deduction for investments in PPF, EPF, ELSS, Life Insurance, LIC premium up to INR 1.5 Lakhs per fiscal year.",
    "80D": "Deduction for medical insurance premium paid for self, family, and senior citizen parents up to INR 25,000 / INR 50,000.",
    "80EEB": "Deduction for interest paid on loan taken to purchase an Electric Vehicle (EV) up to INR 1.5 Lakhs. EV must be registered under business or personal name.",
    "44ADA": "Presumptive taxation scheme for specified professionals (freelance developers, CA, medical, legal) with gross receipts up to INR 50 Lakhs (INR 75 Lakhs if digital payments >= 95%). Declares 50% as net taxable profit.",
    "44AD": "Presumptive taxation scheme for small businesses with turnover up to INR 2 Crores (INR 3 Crores if digital payments >= 95%). Declares 6% or 8% as net profit.",
    "HUF": "Hindu Undivided Family (HUF) acts as a separate tax entity with its own PAN card, basic exemption limit of INR 2.5/3.0 Lakhs, and 80C deduction cap of INR 1.5 Lakhs.",
    "Section 32": "Depreciation rules for business assets. Computers/software depreciation at 40%, motor vehicles for business use at 15% (30% for EV/commercial).",
}

def lookup_tax_code(query: str) -> str:
    key = query.strip().upper()
    for code, description in TAX_CODES.items():
        if code in key or key in code:
            return f"[{code}] {description}"
    return f"No exact match found for '{query}'. Available topics: {', '.join(TAX_CODES.keys())}"
