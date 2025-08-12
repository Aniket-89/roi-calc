# app.py
# Drone Franchise ROI Simulator — Streamlit (Python)
# Run: pip install streamlit plotly
# Then: streamlit run app.py

import math
import plotly.express as px
import streamlit as st

st.set_page_config(page_title="Drone Franchise ROI Simulator", layout="wide")

# ---------- Helpers ----------
def inr(n: float) -> str:
    return f"₹ {int(round(n, 0)):,}".replace(",", ",")

def lakhs_to_rs(l: float) -> float:
    return l * 100_000.0

def clamp(x, lo, hi):
    try:
        x = float(x)
    except:
        return lo
    return max(lo, min(hi, x))

# ---------- Presets (from your Excel) ----------
PRESETS = {
    "₹25L • 3 drones": {"capexL": 25, "drones": 3, "monthlyRentL": 0.15},
    "₹50L • 7 drones": {"capexL": 50, "drones": 7, "monthlyRentL": 0.30},
    "₹2Cr • 30 drones": {"capexL": 200, "drones": 30, "monthlyRentL": 0.90},
}

# ---------- Default inputs (mirroring the sheet) ----------
DEFAULTS = {
    # Pricing & volume
    "feePerAcre": 450.0,
    "monthsFull": 5.0,
    "acresPerDroneFull": 500.0,
    "monthsMonsoon": 2.0,
    "acresPerDroneMonsoon": 300.0,

    # Drone & capex
    "droneUnitCostL": 4.5,
    "drones": PRESETS["₹25L • 3 drones"]["drones"],
    "capexL": PRESETS["₹25L • 3 drones"]["capexL"],
    "monthlyRentL": PRESETS["₹25L • 3 drones"]["monthlyRentL"],

    # Monthly opex unit costs (base qty at 3 drones)
    "opex": {
        "pilotTravel": 5000.0,
        "miscMaintenance": 5000.0,
        "batteryReplacement": 17500.0,
        "pilotAndCoPilot": 50000.0,
    },
    "opexBaseQtyFor3": {
        "pilotTravel": 3.0,
        "miscMaintenance": 3.0,
        "batteryReplacement": 3.0,
        "rentElectricity": 1.0,  # site-level
        "pilotAndCoPilot": 3.0,
    },

    # Growth & inflation
    "revenueGrowthY2toY3": 0.10,
    "opexInflationY2toY3": 0.05,

    # Financing
    "debtPct": 0.50,
    "interestRate": 0.18,
    "tenorYears": 5.0,
    "taxRate": 0.30,
}

# ---------- Model ----------
def simulate(state: dict):
    fee = state["feePerAcre"]
    m_full = state["monthsFull"]
    apd_full = state["acresPerDroneFull"]
    m_monsoon = state["monthsMonsoon"]
    apd_monsoon = state["acresPerDroneMonsoon"]

    drone_unit_cost_L = state["droneUnitCostL"]
    drones = state["drones"]
    capex_L = state["capexL"]
    monthly_rent_L = state["monthlyRentL"]

    opex = state["opex"]
    base_qty = state["opexBaseQtyFor3"]

    rev_g = state["revenueGrowthY2toY3"]
    opx_g = state["opexInflationY2toY3"]

    debt_pct = state["debtPct"]
    r = state["interestRate"]
    tenor_years = state["tenorYears"]
    tax_rate = state["taxRate"]

    # Annual acreage
    acres_full = drones * m_full * apd_full
    acres_monsoon = drones * m_monsoon * apd_monsoon
    annual_acres = acres_full + acres_monsoon

    # Revenue (Y1)
    revenue_y1 = annual_acres * fee

    # Opex scaling (relative to base=3 drones); rent is site-level fixed
    scale = drones / 3.0
    monthly_rent_rs = lakhs_to_rs(monthly_rent_L)

    monthly_opex = (
        opex["pilotTravel"] * (base_qty["pilotTravel"] * scale)
        + opex["miscMaintenance"] * (base_qty["miscMaintenance"] * scale)
        + opex["batteryReplacement"] * (base_qty["batteryReplacement"] * scale)
        + monthly_rent_rs * base_qty["rentElectricity"]
        + opex["pilotAndCoPilot"] * (base_qty["pilotAndCoPilot"] * scale)
    )
    annual_opex_y1 = monthly_opex * 12.0

    # Capex: use max(manual capex, drones * unit cost)
    capex_from_drones_L = drones * drone_unit_cost_L
    capex_used_L = max(capex_L, capex_from_drones_L)
    capex_rs = lakhs_to_rs(capex_used_L)

    # Financing (interest-only simplification; bullet principal at end)
    debt = capex_rs * debt_pct
    equity = capex_rs - debt
    annual_interest = debt * r

    # Profitability Y1
    ebitda_y1 = revenue_y1 - annual_opex_y1
    depreciation = 0.0  # set if you want accounting view
    ebit_y1 = ebitda_y1 - depreciation
    taxable_y1 = max(0.0, ebit_y1 - annual_interest)
    tax_y1 = taxable_y1 * tax_rate
    pat_y1 = ebit_y1 - annual_interest - tax_y1
    fcf_y1 = pat_y1 + depreciation

    # Y2 and Y3
    revenue_y2 = revenue_y1 * (1 + rev_g)
    revenue_y3 = revenue_y2 * (1 + rev_g)

    annual_opex_y2 = annual_opex_y1 * (1 + opx_g)
    annual_opex_y3 = annual_opex_y2 * (1 + opx_g)

    ebitda_y2 = revenue_y2 - annual_opex_y2
    ebitda_y3 = revenue_y3 - annual_opex_y3

    ebit_y2 = ebitda_y2 - depreciation
    ebit_y3 = ebitda_y3 - depreciation

    taxable_y2 = max(0.0, ebit_y2 - annual_interest)
    taxable_y3 = max(0.0, ebit_y3 - annual_interest)

    tax_y2 = taxable_y2 * tax_rate
    tax_y3 = taxable_y3 * tax_rate

    pat_y2 = ebit_y2 - annual_interest - tax_y2
    pat_y3 = ebit_y3 - annual_interest - tax_y3

    fcf_y2 = pat_y2 + depreciation
    fcf_y3 = pat_y3 + depreciation

    # Payback vs equity (naive: 3-year horizon)
    stream = [-equity, fcf_y1, fcf_y2, fcf_y3]
    cum, payback_year = 0.0, None
    for i, cf in enumerate(stream):
        cum += cf
        if cum >= 0 and payback_year is None:
            payback_year = i  # 1=>Y1, 2=>Y2, 3=>Y3

    # Break-even acres per month per drone
    price = fee
    variable_per_acre = 0.0  # add consumables later if needed
    be_all_drones = monthly_opex / max(1.0, (price - variable_per_acre))
    be_per_drone = be_all_drones / max(1.0, drones)

    kpis = {
        "annual_acres": annual_acres,
        "revenue_y1": revenue_y1,
        "annual_opex_y1": annual_opex_y1,
        "ebitda_y1": ebitda_y1,
        "pat_y1": pat_y1,
        "capex_rs": capex_rs,
        "debt": debt,
        "equity": equity,
        "annual_interest": annual_interest,
        "ebitda_margin_y1": (ebitda_y1 / revenue_y1) if revenue_y1 else 0.0,
        "net_margin_y1": (pat_y1 / revenue_y1) if revenue_y1 else 0.0,
        "roe_y1": (pat_y1 / equity) if equity > 0 else 0.0,
        "payback_year": payback_year,  # None, 1, 2, 3
        "be_acres_pm_per_drone": be_per_drone,
        "revenue_y2": revenue_y2,
        "revenue_y3": revenue_y3,
        "ebitda_y2": ebitda_y2,
        "ebitda_y3": ebitda_y3,
        "pat_y2": pat_y2,
        "pat_y3": pat_y3,
    }

    chart = [
        {"Year": "Y1", "Revenue": revenue_y1, "EBITDA": ebitda_y1, "PAT": pat_y1},
        {"Year": "Y2", "Revenue": revenue_y2, "EBITDA": ebitda_y2, "PAT": pat_y2},
        {"Year": "Y3", "Revenue": revenue_y3, "EBITDA": ebitda_y3, "PAT": pat_y3},
    ]

    return kpis, chart

# ---------- UI ----------
st.title("Drone Franchise ROI Simulator")

colL, colR = st.columns([1,1])
with colL:
    st.caption("Switch scenarios. Tweak inputs. See ROI instantly.")
with colR:
    if st.button("Reset", use_container_width=True):
        st.session_state.clear()
        st.rerun()

# Scenario presets
preset = st.radio("Scenario presets", list(PRESETS.keys()), horizontal=True)

# Build state from defaults + preset
state = DEFAULTS.copy()
state["drones"] = PRESETS[preset]["drones"]
state["capexL"] = PRESETS[preset]["capexL"]
state["monthlyRentL"] = PRESETS[preset]["monthlyRentL"]

# Inputs
st.subheader("Inputs")

c1, c2, c3 = st.columns(3)

with c1:
    st.markdown("**Revenue drivers**")
    state["feePerAcre"] = st.number_input("Fee per acre (₹)", value=float(state["feePerAcre"]), min_value=0.0, step=50.0)
    state["monthsFull"] = st.number_input("Full-capacity months", value=float(state["monthsFull"]), min_value=0.0, step=1.0)
    state["monthsMonsoon"] = st.number_input("Monsoon months", value=float(state["monthsMonsoon"]), min_value=0.0, step=1.0)
    state["acresPerDroneFull"] = st.number_input("Acres/mo per drone (full)", value=float(state["acresPerDroneFull"]), min_value=0.0, step=50.0)
    state["acresPerDroneMonsoon"] = st.number_input("Acres/mo per drone (monsoon)", value=float(state["acresPerDroneMonsoon"]), min_value=0.0, step=50.0)

with c2:
    st.markdown("**Assets & capex**")
    state["drones"] = st.number_input("# of drones", value=int(state["drones"]), min_value=1, step=1)
    state["droneUnitCostL"] = st.number_input("Drone unit cost (₹ lakhs)", value=float(state["droneUnitCostL"]), min_value=0.0, step=0.1)
    state["capexL"] = st.number_input("Capex (₹ lakhs)", value=float(state["capexL"]), min_value=0.0, step=1.0)
    state["monthlyRentL"] = st.number_input("Monthly rent (₹ lakhs)", value=float(state["monthlyRentL"]), min_value=0.0, step=0.05)

with c3:
    st.markdown("**Opex & financing**")
    opex = state["opex"]
    opex["pilotTravel"] = st.number_input("Pilot travel (₹/mo per 3 drones qty)", value=float(opex["pilotTravel"]), min_value=0.0, step=1000.0)
    opex["miscMaintenance"] = st.number_input("Maintenance (₹/mo per 3 drones qty)", value=float(opex["miscMaintenance"]), min_value=0.0, step=1000.0)
    opex["batteryReplacement"] = st.number_input("Battery repl. (₹/mo per 3 drones qty)", value=float(opex["batteryReplacement"]), min_value=0.0, step=1000.0)
    opex["pilotAndCoPilot"] = st.number_input("Pilot + Copilot (₹/mo per 3 drones qty)", value=float(opex["pilotAndCoPilot"]), min_value=0.0, step=5000.0)

    state["debtPct"] = st.slider("Debt share of capex (%)", min_value=0, max_value=100, value=int(state["debtPct"]*100)) / 100.0
    state["interestRate"] = st.slider("Interest rate (% p.a.)", min_value=0, max_value=36, value=int(state["interestRate"]*100)) / 100.0
    state["tenorYears"] = st.number_input("Tenor (years)", value=float(state["tenorYears"]), min_value=1.0, step=1.0)
    state["taxRate"] = st.slider("Tax rate (%)", min_value=0, max_value=50, value=int(state["taxRate"]*100)) / 100.0
    state["revenueGrowthY2toY3"] = st.slider("Revenue growth Y2–Y3 (%)", min_value=0, max_value=50, value=int(DEFAULTS["revenueGrowthY2toY3"]*100)) / 100.0
    state["opexInflationY2toY3"] = st.slider("Opex inflation Y2–Y3 (%)", min_value=0, max_value=25, value=int(DEFAULTS["opexInflationY2toY3"]*100)) / 100.0

# Run model
kpis, chart = simulate(state)

# KPI display
st.subheader("Key metrics")
k1, k2, k3, k4, k5, k6 = st.columns(6)
k1.metric("Annual revenue (Y1)", inr(kpis["revenue_y1"]))
k2.metric("Annual opex (Y1)", inr(kpis["annual_opex_y1"]))
k3.metric("EBITDA (Y1)", inr(kpis["ebitda_y1"]))
k4.metric("PAT (Y1)", inr(kpis["pat_y1"]))
k5.metric("Capex used", inr(kpis["capex_rs"]))
k6.metric("Debt / Equity", f'{inr(kpis["debt"])} / {inr(kpis["equity"])}')

k7, k8, k9, k10, k11, k12 = st.columns(6)
k7.metric("Annual acres (Y1)", f'{int(round(kpis["annual_acres"])):,}')
k8.metric("EBITDA margin (Y1)", f'{kpis["ebitda_margin_y1"]*100:.1f}%')
k9.metric("Net margin (Y1)", f'{kpis["net_margin_y1"]*100:.1f}%')
k10.metric("Year‑1 ROE", f'{kpis["roe_y1"]*100:.1f}%')
k11.metric("Payback (naive)", f'{kpis["payback_year"]} yrs' if kpis["payback_year"] else ">3 yrs")
k12.metric("BE acres/mo per drone", f'{kpis["be_acres_pm_per_drone"]:.1f}')

# Chart
st.subheader("3‑year trajectory")
fig = px.line(
    chart,
    x="Year",
    y=["Revenue", "EBITDA", "PAT"],
    markers=True,
)
fig.update_layout(margin=dict(l=10, r=10, t=10, b=10), yaxis_title="₹", legend_title="")
st.plotly_chart(fig, use_container_width=True)

# Notes
with st.expander("Notes"):
    st.write(
        "- Defaults mirror the Excel: ₹450/acre; 5 full months @500 acres/mo/drone; 2 monsoon months @300.\n"
        "- Monthly opex quantities scale with drone count relative to base of 3 drones. Rent is site‑level fixed.\n"
        "- Financing simplified to interest‑only with principal at tenor end. Add EMI amortization if you want.\n"
        "- Add per‑acre consumables later if you need contribution margins. Break‑even uses monthly opex as fixed."
    )
