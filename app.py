import streamlit as st
import anthropic
import pandas as pd
import plotly.express as px
import os
import sempy.fabric as fabric

# Page config
st.set_page_config(
    page_title="Fabric AI Dashboard",
    page_icon="📊",
    layout="wide"
)

st.title("📊 Fabric AI Dashboard")
st.caption("Ask questions about your sales data in plain English")

# Sample Gold data — replace with live Fabric connection later


#df = load_data()
# Initialise conversation history
if "messages" not in st.session_state:
    st.session_state.messages = []


# Show data table
# Table selector
selected_table = st.selectbox(
    "Select a table to query:",
    ["agg_sales_by_country", "dim_customers", "dim_orders", "Customers", "orders"]
)

# Reload data based on selection
@st.cache_data
def load_table(table_name):
    import pyodbc
    import subprocess
    import json
    import struct

    server = "q7cuil2emrae7p7z4omsir3kqi-aoicpbzeh4sehcfzphqcfraapi.datawarehouse.fabric.microsoft.com"
    database = "Project_Lakehouse"

    result = subprocess.run(
        [r"C:\Program Files\Microsoft SDKs\Azure\CLI2\wbin\az.cmd", "account", "get-access-token", "--resource", "https://database.windows.net/"],
        capture_output=True, text=True
    )
    token = json.loads(result.stdout)["accessToken"]
    token_bytes = token.encode("utf-16-le")
    token_struct = struct.pack(f"<I{len(token_bytes)}s", len(token_bytes), token_bytes)

    conn = pyodbc.connect(
        f"Driver={{ODBC Driver 18 for SQL Server}};"
        f"Server={server},1433;"
        f"Database={database};"
        f"Encrypt=yes;"
        f"TrustServerCertificate=no;",
        attrs_before={1256: token_struct}
    )
    df = pd.read_sql(f"SELECT * FROM [{table_name}]", conn)
    conn.close()
    return df

try:
    df = load_table(selected_table)
except Exception as e:
    st.error(f"Failed to load table: {e}")
    st.stop()

st.subheader(f"📋 {selected_table}")
st.dataframe(df, use_container_width=True)


st.divider()

# Question input
st.subheader("🤖 Ask Claude a question about your data")
question = st.text_input("Type your question here:", placeholder="e.g. Which country has the highest revenue?")

if question:
    with st.spinner("Claude is analysing your data..."):

        # Build context from dataframe
        data_context = df.to_string(index=False)

        # Add user question to history
        st.session_state.messages.append({
            "role": "user",
            "content": f"Data:\n{data_context}\n\nQuestion: {question}\n\nProvide your response in exactly this format:\nANSWER: [your plain English answer here]\nCHART_TYPE|[chart type: bar, line, pie, or scatter]|[x_column]|[y_column]"
        })

        # Call Claude API with full conversation history
        client = anthropic.Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))

        message = client.messages.create(
            model="claude-sonnet-4-5",
            max_tokens=1024,
            system="You are a data analyst. Answer questions based only on the data provided. Always respond in the exact format requested.",
            messages=st.session_state.messages
        )

        response = message.content[0].text

        # Add Claude response to history
        st.session_state.messages.append({
            "role": "assistant",
            "content": response
        })

        # Parse response
        if "CHART_TYPE|" in response:
            answer_part = response.split("CHART_TYPE|")[0]
            answer = answer_part.replace("ANSWER:", "").strip()
            chart_info = response.split("CHART_TYPE|")[1].strip().split("|")
        else:
            answer = response
            chart_info = None

        # Display conversation history
        st.markdown("### 💬 Conversation")
        for msg in st.session_state.messages:
            if msg["role"] == "user":
                st.chat_message("user").write(msg["content"].split("Question:")[1].split("\n")[0].strip() if "Question:" in msg["content"] else msg["content"])
            else:
                display_answer = msg["content"].split("CHART_TYPE|")[0].replace("ANSWER:", "").strip() if "CHART_TYPE|" in msg["content"] else msg["content"]
                st.chat_message("assistant").write(display_answer)

        # Generate chart
        if chart_info and len(chart_info) == 3:
            chart_type = chart_info[0].lower()
            x_col = chart_info[1].strip()
            y_col = chart_info[2].strip()
            # Only generate chart if columns exist in dataframe
    if x_col not in df.columns or y_col not in df.columns:
        st.info("💡 Chart not available for this question — the answer requires calculated values not in the raw data.")
        chart_info = None

            
        try:
                st.markdown("### 📈 Auto-Generated Chart")
                if chart_type == "bar":
                    fig = px.bar(df, x=x_col, y=y_col, title=f"{y_col} by {x_col}")
                elif chart_type == "pie":
                    fig = px.pie(df, names=x_col, values=y_col, title=f"{y_col} by {x_col}")
                elif chart_type == "line":
                    fig = px.line(df, x=x_col, y=y_col, title=f"{y_col} by {x_col}")
                elif chart_type == "scatter":
                    fig = px.scatter(df, x=x_col, y=y_col, title=f"{y_col} by {x_col}")
                else:
                    fig = px.bar(df, x=x_col, y=y_col, title=f"{y_col} by {x_col}")
                st.plotly_chart(fig, use_container_width=True)
        except Exception as e:
                st.warning(f"Could not generate chart: {e}")

# Clear conversation button
if st.session_state.messages:
    if st.button("🗑️ Clear conversation"):
        st.session_state.messages = []
        st.rerun()