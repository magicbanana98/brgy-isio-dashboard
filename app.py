import streamlit as st
import pandas as pd
import gspread
from gspread_dataframe import set_with_dataframe, get_as_dataframe
import math

# --- Google Sheets Connection ---
# We use the JSON key you downloaded to authenticate
import json

try:
    # First, try to run locally using the file
    gc = gspread.service_account(filename='google_keys.json')
except FileNotFoundError:
    # If the file isn't there, we are in the cloud! Use Streamlit Secrets.
    creds_dict = json.loads(st.secrets["google_sheets_credentials"])
    gc = gspread.service_account_from_dict(creds_dict)

try:
    SHEET = gc.open('Brgy Isio Project Data') 
except Exception as e:
    st.error(f"Failed to open Google Sheet. Error: {e}")
    st.stop()

def init_db():
    """Create worksheets inside the Google Sheet if they don't exist."""
    tables = {
        'budget': pd.DataFrame({
            "Category": ["Demolition", "Disposal", "Scaffolding", "Metal Framing", "Ceiling Boards", "Fasteners", "Labor", "Supervision", "Transportation", "Miscellaneous"],
            "Estimated Budget": [50000.0, 20000.0, 40000.0, 300000.0, 400000.0, 50000.0, 350000.0, 80000.0, 30000.0, 50000.0],
            "Actual Cost": [0.0] * 10
        }),
        'payroll': pd.DataFrame(columns=["Date", "Worker Name", "Role", "Days Worked", "Daily Rate", "Total Pay", "Notes"]),
        'materials': pd.DataFrame(columns=["Date", "Supplier", "Material Name", "Quantity", "Unit Cost", "Total Cost", "Status", "Notes"]),
        'site_log': pd.DataFrame(columns=["Date", "Work Completed", "Crew Size", "Materials Used", "Issues", "Notes"]),
        'billing': pd.DataFrame(columns=["Billing No", "Date", "Progress %", "Amount Billed", "Retention Deducted", "Amount Received"]),
        'cash_flow': pd.DataFrame(columns=["Date", "Type (Income/Expense)", "Description", "Amount"])
    }

    existing_worksheets = [ws.title for ws in SHEET.worksheets()]
    
    for table_name, df_default in tables.items():
        if table_name not in existing_worksheets:
            # Create a new tab in the Google Sheet and push the default dataframe
            ws = SHEET.add_worksheet(title=table_name, rows="100", cols="20")
            set_with_dataframe(ws, df_default)

def load_table(table_name):
    """Pull data from a specific Google Sheet tab."""
    ws = SHEET.worksheet(table_name)
    # Read the data, drop completely empty rows/columns
    df = get_as_dataframe(ws, evaluate_formulas=True).dropna(how='all').dropna(axis=1, how='all')
    
    # SAFETY CATCH: If Google Sheets returns an empty grid, force the headers to exist 
    # so our Dashboard math doesn't crash looking for missing columns.
    defaults = {
        'budget': ["Category", "Estimated Budget", "Actual Cost"],
        'payroll': ["Date", "Worker Name", "Role", "Days Worked", "Daily Rate", "Total Pay", "Notes"],
        'materials': ["Date", "Supplier", "Material Name", "Quantity", "Unit Cost", "Total Cost", "Status", "Notes"],
        'site_log': ["Date", "Work Completed", "Crew Size", "Materials Used", "Issues", "Notes"],
        'billing': ["Billing No", "Date", "Progress %", "Amount Billed", "Retention Deducted", "Amount Received"],
        'cash_flow': ["Date", "Type (Income/Expense)", "Description", "Amount"]
    }
    
    for col in defaults.get(table_name, []):
        if col not in df.columns:
            df[col] = None  # Add the missing column as empty
            
    return df

def save_table(table_name, df):
    """Overwrite the Google Sheet tab with edited data."""
    ws = SHEET.worksheet(table_name)
    ws.clear() # Wipe the old data
    set_with_dataframe(ws, df) # Write the new data

# --- App Initialization ---
st.set_page_config(page_title="Project Manager | Brgy Isio", layout="wide")
init_db()

# Load all data into session state from Google Sheets
table_names = ['budget', 'payroll', 'materials', 'site_log', 'billing', 'cash_flow']
for tbl in table_names:
    if tbl not in st.session_state:
        st.session_state[tbl] = load_table(tbl)

# --- Sidebar Configuration ---
st.sidebar.header("Project Parameters")
contract_amount = st.sidebar.number_input("Contract Amount (₱)", value=1499617.88, step=1000.0)
project_area = st.sidebar.number_input("Total Work Area (sqm)", value=800.0, step=10.0)
retention_rate = st.sidebar.number_input("Retention (%)", value=10.0, step=1.0) / 100

st.sidebar.markdown("### Profit Distribution (%)")
share_financier = st.sidebar.number_input("Financier", value=20.0, step=1.0) / 100
share_gc = st.sidebar.number_input("General Contractor", value=35.0, step=1.0) / 100
share_architect = st.sidebar.number_input("Architect", value=45.0, step=1.0) / 100

st.title("🚧 Brgy Isio Public Market Rehabilitation")
st.write("Municipality of Cauayan, Negros Occidental")

# --- Setup Tabs ---
tab1, tab2, tab3, tab4, tab5, tab6, tab7, tab8, tab9 = st.tabs([
    "Dashboard", "Budget", "Payroll", "Materials", "Site Log", 
    "Billing", "Cash Flow", "Profit", "Ceiling Calc"
])

# --- Helper logic for Data Editors ---
def render_editable_table(tab_obj, table_key, title, help_text=""):
    """Renders a data editor and handles saving automatically."""
    with tab_obj:
        st.subheader(title)
        if help_text:
            st.write(help_text)
            
        edited_df = st.data_editor(
            st.session_state[table_key], 
            use_container_width=True,
            num_rows="dynamic",
            key=f"editor_{table_key}"
        )
        
        # If the user changed a cell, save it to Google Sheets
        if not edited_df.equals(st.session_state[table_key]):
            save_table(table_key, edited_df)
            st.session_state[table_key] = edited_df
            st.rerun()

# --- Tab 1: Dashboard ---
with tab1:
    st.subheader("📊 Executive Summary")
    
    total_budget_spent = pd.to_numeric(st.session_state['budget']["Actual Cost"], errors='coerce').fillna(0).sum()
    total_payroll = pd.to_numeric(st.session_state['payroll']["Total Pay"], errors='coerce').fillna(0).sum()
    total_materials = pd.to_numeric(st.session_state['materials']["Total Cost"], errors='coerce').fillna(0).sum()
    
    total_expenses = total_budget_spent
    remaining_budget = contract_amount - total_expenses
    retention_amount = contract_amount * retention_rate
    
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Contract Amount", f"₱{contract_amount:,.2f}")
    c2.metric("Total Expenses", f"₱{total_expenses:,.2f}")
    c3.metric("Remaining Budget", f"₱{remaining_budget:,.2f}")
    c4.metric("Retention (10%)", f"₱{retention_amount:,.2f}")
    
    st.divider()
    c5, c6, c7, c8 = st.columns(4)
    c5.metric("Total Labor Paid", f"₱{total_payroll:,.2f}")
    c6.metric("Total Materials Bought", f"₱{total_materials:,.2f}")
    
    cf_df = st.session_state['cash_flow']
    income = pd.to_numeric(cf_df[cf_df["Type (Income/Expense)"] == "Income"]["Amount"], errors='coerce').fillna(0).sum()
    expenses = pd.to_numeric(cf_df[cf_df["Type (Income/Expense)"] == "Expense"]["Amount"], errors='coerce').fillna(0).sum()
    c7.metric("Cash Balance", f"₱{(income - expenses):,.2f}")
    c8.metric("Est. Net Profit", f"₱{(contract_amount - total_expenses):,.2f}")

# --- Tabs 2 to 7: Editable Trackers ---
render_editable_table(tab2, 'budget', "Budget vs Actual Tracker", "Edits here sync directly to Google Sheets.")
render_editable_table(tab3, 'payroll', "Labor Payroll Tracker")
render_editable_table(tab4, 'materials', "Materials Purchase Log")
render_editable_table(tab5, 'site_log', "Daily Site Log")
render_editable_table(tab6, 'billing', "Billing & Retention Tracker")
render_editable_table(tab7, 'cash_flow', "Cash Flow Tracker")

# --- Tab 8: Profit Distribution ---
with tab8:
    st.subheader("💰 Profit Distribution Calculator")
    net_profit = contract_amount - total_expenses
    st.write(f"**Current Net Profit:** ₱{net_profit:,.2f}")
    
    pc1, pc2, pc3 = st.columns(3)
    pc1.metric("Financier Share", f"₱{net_profit * share_financier:,.2f}", f"{share_financier*100:.0f}%")
    pc2.metric("Gen. Contractor Share", f"₱{net_profit * share_gc:,.2f}", f"{share_gc*100:.0f}%")
    pc3.metric("Architect Share", f"₱{net_profit * share_architect:,.2f}", f"{share_architect*100:.0f}%")

# --- Tab 9: Material Quantity Calculator ---
with tab9:
    st.subheader("📐 Ceiling Material Estimator")
    wastage = 1.10
    materials_est = pd.DataFrame({
        "Material": ["Hardiflex Boards (4.5mm)", "Carrying Channel (5m)", "Metal Furring (5m)", "Wall Angle (3m)", "W-Clips", "Suspension Wires", "Blind Rivets (Boxes)", "Gypsum Putty (Gallons)"],
        "Multiplier per SQM": [ (1/2.88), 0.35, 1.0, 0.15, 3.0, 2.5, 0.02, 0.05 ],
        "Unit": ["pcs", "pcs", "pcs", "pcs", "pcs", "pcs", "boxes", "gal"]
    })
    materials_est["Estimated Quantity"] = (materials_est["Multiplier per SQM"] * project_area * wastage).apply(math.ceil)
    st.dataframe(materials_est[["Material", "Estimated Quantity", "Unit"]], use_container_width=True, hide_index=True)