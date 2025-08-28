import streamlit as st
import json
import os
import pandas as pd
from datetime import date, datetime
from dateutil.relativedelta import relativedelta
from twilio.rest import Client

# ==============================
# Config
# ==============================
FILENAME = "library_users.json"

# Login credentials (store in Streamlit secrets in real app)
USERS = {
    "admin": {"password": "admin123", "role": "Admin"},
    "librarian": {"password": "lib123", "role": "Librarian"}
}

# Twilio credentials (keep in st.secrets for deployment)
ACCOUNT_SID = st.secrets.get("TWILIO_ACCOUNT_SID", "")
AUTH_TOKEN = st.secrets.get("TWILIO_AUTH_TOKEN", "")
TWILIO_NUMBER = st.secrets.get("TWILIO_PHONE_NUMBER", "")


# ==============================
# Data Handling
# ==============================
def load_data():
    if os.path.exists(FILENAME):
        with open(FILENAME, "r") as f:
            return json.load(f)
    return {}


def save_data(data):
    with open(FILENAME, "w") as f:
        json.dump(data, f, indent=4)


def generate_library_code(data):
    return f"LIB{len(data) + 1:04d}"


# ==============================
# Messaging System
# ==============================
def send_message(contact, text, via="sms"):
    try:
        client = Client(ACCOUNT_SID, AUTH_TOKEN)
        from_num = TWILIO_NUMBER
        to_num = contact

        if via == "whatsapp":
            from_num = "whatsapp:" + TWILIO_NUMBER
            to_num = "whatsapp:" + contact

        client.messages.create(
            body=text,
            from_=from_num,
            to=to_num
        )
        st.success(f"📩 {via.upper()} Message sent to {contact}")
    except Exception as e:
        st.error(f"⚠ Failed to send {via} message: {e}")


# ==============================
# Fee Calculation
# ==============================
def calculate_due(admission_date, monthly_fee, paid_amount):
    months = relativedelta(date.today(), datetime.strptime(admission_date, "%Y-%m-%d").date()).months \
             + relativedelta(date.today(), datetime.strptime(admission_date, "%Y-%m-%d").date()).years * 12
    total_due = months * monthly_fee
    return total_due - paid_amount


# ==============================
# Login System
# ==============================
def login():
    st.sidebar.subheader("🔐 Login")
    username = st.sidebar.text_input("Username")
    password = st.sidebar.text_input("Password", type="password")

    if st.sidebar.button("Login"):
        if username in USERS and USERS[username]["password"] == password:
            st.session_state["logged_in"] = True
            st.session_state["role"] = USERS[username]["role"]
            st.sidebar.success(f"✅ Logged in as {st.session_state['role']}")
        else:
            st.sidebar.error("❌ Invalid username or password")


# ==============================
# Main App
# ==============================
st.title("📚 Readerspace Library Management System")

# Login first
if "logged_in" not in st.session_state or not st.session_state["logged_in"]:
    login()
else:
    role = st.session_state["role"]
    data = load_data()

    menu = ["New User", "Old User"]
    if role == "Admin":
        menu.append("Export Data")

    choice = st.sidebar.selectbox("Menu", menu)

    # ------------------------------
    # New User
    # ------------------------------
    if choice == "New User":
        st.subheader("🆕 Register New User")

        name = st.text_input("Full Name")
        father = st.text_input("Father's Name")
        address = st.text_area("Address")
        contact = st.text_input("Contact Number (with country code)")
        admission_date = st.date_input("Admission Date", date.today())
        monthly_fee = st.number_input("Monthly Fee", min_value=100, value=200)
        paid_amount = st.number_input("Initial Paid Amount", min_value=0, value=0)

        if st.button("Register"):
            library_code = generate_library_code(data)
            data[library_code] = {
                "name": name,
                "fatherName": father,
                "address": address,
                "contact": contact,
                "admissionDate": str(admission_date),
                "monthlyFee": monthly_fee,
                "paidAmount": paid_amount
            }
            save_data(data)
            st.success(f"✅ User registered! Library Code: {library_code}")

            # Welcome WhatsApp message
            send_message(contact, f"Welcome {name}! Your Library Code is {library_code}.", via="whatsapp")

    # ------------------------------
    # Old User
    # ------------------------------
    elif choice == "Old User":
        st.subheader("👤 Existing User Login")

        library_code = st.text_input("Enter Library Code")

        if library_code in data:
            user = data[library_code]

            st.write("### User Details")
            st.json(user)

            due = calculate_due(user["admissionDate"], user["monthlyFee"], user["paidAmount"])
            st.info(f"💰 Due Amount: ₹{due}")

            if st.button("Send Due Reminder"):
                send_message(user["contact"], f"Dear {user['name']}, your due is ₹{due}.", via="sms")

            pay = st.number_input("Enter Payment Amount", min_value=0)
            if st.button("Pay"):
                user["paidAmount"] += pay
                save_data(data)
                st.success(f"✅ Payment of ₹{pay} recorded. Total Paid: ₹{user['paidAmount']}")

                send_message(user["contact"], f"Payment of ₹{pay} received. Total Paid: ₹{user['paidAmount']}", via="sms")
        elif library_code:
            st.error("❌ Library Code not found.")

    # ------------------------------
    # Export Data (Admin only)
    # ------------------------------
    elif choice == "Export Data" and role == "Admin":
        st.subheader("📂 Export Data")

        if data:
            df = pd.DataFrame(data).T
            st.dataframe(df)

            csv = df.to_csv(index=True).encode("utf-8")
            st.download_button("⬇ Download CSV", csv, "library_report.csv", "text/csv")
        else:
            st.warning("⚠ No data available to export.")
