def calculate_emi_vs_sip(
    principal: float,
    annual_interest_rate: float,
    tenure_months: int,
    monthly_sip: float,
    sip_return_rate: float
) -> dict:
    monthly_rate = annual_interest_rate / (12 * 100)
    emi = principal * monthly_rate * ((1 + monthly_rate) ** tenure_months) / (((1 + monthly_rate) ** tenure_months) - 1)
    total_loan_paid = emi * tenure_months
    total_interest = total_loan_paid - principal

    monthly_sip_rate = sip_return_rate / (12 * 100)
    sip_future_value = 0.0
    for _ in range(tenure_months):
        sip_future_value = (sip_future_value + monthly_sip) * (1 + monthly_sip_rate)
    
    sip_invested = monthly_sip * tenure_months
    sip_gain = sip_future_value - sip_invested
    
    net_cost_with_loan_and_sip = total_loan_paid - sip_future_value

    return {
        "monthly_emi": round(emi, 2),
        "total_loan_paid": round(total_loan_paid, 2),
        "total_interest_paid": round(total_interest, 2),
        "total_sip_invested": round(sip_invested, 2),
        "sip_future_value": round(sip_future_value, 2),
        "sip_gain": round(sip_gain, 2),
        "net_outflow": round(net_cost_with_loan_and_sip, 2),
    }
