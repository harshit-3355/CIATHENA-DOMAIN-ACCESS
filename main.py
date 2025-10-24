import streamlit as st
import pandas as pd
import json
from azure.storage.blob import BlobServiceClient, ContentSettings

# ==============================
# Azure Blob Storage credentials
# ==============================
STORAGE_CONNECTION_STRING = "DefaultEndpointsProtocol=https;AccountName=ciathena;AccountKey=3i3BVp2WjUwld7IgOLP6+BypCZIy8D2ACjrdDcLnVddRcvOAppU5YxKDTq/QpUcEHkcA0A+CMPjI+AStdtGqgg==;EndpointSuffix=core.windows.net"
CONTAINER_NAME = "api"
BLOB_NAME = "domain_access_validation.json"

# ==============================
# Helper functions
# ==============================

def load_json_from_blob():
    """Load JSON data from Azure Blob Storage and return as DataFrame."""
    try:
        blob_service_client = BlobServiceClient.from_connection_string(STORAGE_CONNECTION_STRING)
        container_client = blob_service_client.get_container_client(CONTAINER_NAME)
        blob_client = container_client.get_blob_client(BLOB_NAME)
        json_str = blob_client.download_blob().content_as_text()
        data = json.loads(json_str)
        df = pd.DataFrame(data)
        df["access"] = df["access"].astype(bool)
        return df
    except Exception as e:
        st.error(f"Error loading data from blob: {e}")
        return pd.DataFrame()

def save_json_to_blob(df):
    """Save a DataFrame as JSON to Azure Blob."""
    try:
        blob_service_client = BlobServiceClient.from_connection_string(STORAGE_CONNECTION_STRING)
        container_client = blob_service_client.get_container_client(CONTAINER_NAME)
        blob_client = container_client.get_blob_client(BLOB_NAME)
        json_str = df.to_json(orient="records", indent=2)

        content_settings = ContentSettings(content_type="application/json")
        # 🎯 THE FIX IS HERE: Specify content_settings with content_type="application/json"
        blob_client.upload_blob(
            json_str, 
            overwrite=True,
            content_settings=content_settings
        )
        
        st.success("✅ Blob updated successfully!")
    except Exception as e:
        st.error(f"Error saving data to blob: {e}")


#OLD VERSION
# def save_json_to_blob(df):
#     """Save a DataFrame as JSON to Azure Blob."""
#     try:
#         blob_service_client = BlobServiceClient.from_connection_string(STORAGE_CONNECTION_STRING)
#         container_client = blob_service_client.get_container_client(CONTAINER_NAME)
#         blob_client = container_client.get_blob_client(BLOB_NAME)
#         json_str = df.to_json(orient="records", indent=2)
#         blob_client.upload_blob(json_str, overwrite=True)
#         st.success("✅ Blob updated successfully!")
#     except Exception as e:
#         st.error(f"Error saving data to blob: {e}")

# ==============================
# Streamlit App
# ==============================
st.title("Company Access Management")

# Load data into session once
if "df" not in st.session_state:
    st.session_state.df = load_json_from_blob()

df = st.session_state.df.copy()

# ==============================
# 🔍 Search Filter
# ==============================
search_query = st.text_input("Search company by name or domain", placeholder="Type and press Enter to filter...")

if search_query:
    filtered_df = df[df.apply(lambda row: row.astype(str).str.contains(search_query, case=False).any(), axis=1)]
else:
    filtered_df = df.copy()

# ==============================
# 🧾 Editable Table
# ==============================
st.subheader("Company Access Table")

edited_df = st.data_editor(
    filtered_df,
    width="stretch",
    key="data_editor"
)

# ==============================
# 💾 Submit Changes
# ==============================
if st.button("Submit Changes"):
    # If a search was active, merge changes back to main df
    if search_query:
        for i in edited_df.index:
            original_index = df[df["id"] == edited_df.at[i, "id"]].index
            if not original_index.empty:
                df.loc[original_index, "access"] = edited_df.at[i, "access"]
                df.loc[original_index, "domain"] = edited_df.at[i, "domain"]
    else:
        df = edited_df.copy()

    # Save to blob
    save_json_to_blob(df)

    # Refresh app state
    st.session_state.df = load_json_from_blob()
    st.rerun()


#Add New Company

with st.expander("➕ Add New Company", expanded=False):
    with st.form("add_company_form"):
        new_company = st.text_input("Company Name", max_chars=100)
        new_domain = st.text_input("Domain", max_chars=100)
        new_access = st.checkbox("Access", value=False)
        add_submit = st.form_submit_button("Add Company")

        if add_submit:
            if not new_company.strip() or not new_domain.strip():
                st.error("Please fill in both Company Name and Domain.")
            else:
                existing_companies = df["company"].str.lower().tolist()
                if new_company.strip().lower() in existing_companies:
                    st.warning(f"⚠️ Company '{new_company.strip()}' already exists.")
                else:
                    next_id = int(df["id"].max()) + 1 if not df.empty else 1
                    new_row = pd.DataFrame([{
                        "id": next_id,
                        "company": new_company.strip(),
                        "domain": new_domain.strip(),
                        "access": new_access
                    }])
                    updated_df = pd.concat([df, new_row], ignore_index=True)

                    try:
                        save_json_to_blob(updated_df)
                        st.success(f"✅ Added new company '{new_company.strip()}' successfully!")
                        st.session_state.df = load_json_from_blob()
                        st.rerun()
                    except Exception as e:
                        st.error(f"Failed to add new company: {e}")
