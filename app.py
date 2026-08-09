import os
import psycopg2
import psycopg2.extras
import streamlit as st

st.set_page_config(page_title="Support Tickets", layout="wide")

STATUSES = ["open", "in_progress", "resolved"]


def get_connection():
    """Connect to Lakebase Postgres using environment variables.
    
    The app has a Lakebase resource attached, so credentials are auto-injected.
    """
    # Use DATABASE_URL if available, otherwise build from components
    conn_string = os.environ.get("DATABASE_URL")
    if conn_string:
        return psycopg2.connect(conn_string)
    
    # Build connection from individual env vars
    return psycopg2.connect(
        host=os.environ.get("PGHOST", "localhost"),
        port=int(os.environ.get("PGPORT", 5432)),
        dbname=os.environ.get("PGDATABASE", "databricks_postgres"),
        user=os.environ.get("PGUSER", "postgres"),
        password=os.environ.get("PGPASSWORD", ""),
        sslmode="require",
    )


def fetch_tickets():
    with get_connection() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(
                """
                SELECT ticket_id, title, status, created_by, created_at
                FROM tickets
                ORDER BY created_at DESC
                """
            )
            return cur.fetchall()


def fetch_messages(ticket_id):
    with get_connection() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(
                """
                SELECT message_id, message_text, author, created_at
                FROM ticket_messages
                WHERE ticket_id = %s
                ORDER BY created_at ASC
                """,
                (ticket_id,),
            )
            return cur.fetchall()


def create_ticket(title, created_by, status="open"):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO tickets (title, status, created_by)
                VALUES (%s, %s, %s)
                RETURNING ticket_id
                """,
                (title, status, created_by),
            )
            conn.commit()
            return cur.fetchone()[0]


def add_message(ticket_id, message_text, author):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO ticket_messages (ticket_id, message_text, author)
                VALUES (%s, %s, %s)
                """,
                (ticket_id, message_text, author),
            )
            conn.commit()


def update_status(ticket_id, new_status):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE tickets SET status = %s WHERE ticket_id = %s",
                (new_status, ticket_id),
            )
            conn.commit()


# ---------------------------- UI ----------------------------

st.title(":ticket: Support Ticket System")

tab_view, tab_new = st.tabs(["View & manage tickets", "Create a ticket"])

with tab_view:
    tickets = fetch_tickets()

    if not tickets:
        st.info("No tickets yet. Create one in the 'Create a ticket' tab.")
    else:
        labels = {
            f"#{t['ticket_id']} - {t['title']} ({t['status']})": t["ticket_id"]
            for t in tickets
        }
        choice = st.selectbox("Select a ticket", list(labels.keys()))
        ticket_id = labels[choice]
        ticket = next(t for t in tickets if t["ticket_id"] == ticket_id)

        col1, col2 = st.columns([3, 1])
        with col1:
            st.subheader(ticket["title"])
            st.caption(f"Created by {ticket['created_by']} on {ticket['created_at']}")
        with col2:
            current_index = (
                STATUSES.index(ticket["status"]) if ticket["status"] in STATUSES else 0
            )
            new_status = st.selectbox(
                "Status", STATUSES, index=current_index, key=f"status_{ticket_id}"
            )
            if st.button("Update status"):
                update_status(ticket_id, new_status)
                st.success("Status updated.")
                st.rerun()

        st.divider()
        st.write("**Messages**")
        for m in fetch_messages(ticket_id):
            st.markdown(f"**{m['author']}** &nbsp;·&nbsp; {m['created_at']}")
            st.write(m["message_text"])

        st.divider()
        with st.form("add_message_form", clear_on_submit=True):
            author = st.text_input("Your name")
            text = st.text_area("Message")
            submitted = st.form_submit_button("Add message")
            if submitted and author and text:
                add_message(ticket_id, text, author)
                st.success("Message added.")
                st.rerun()

with tab_new:
    with st.form("new_ticket_form", clear_on_submit=True):
        title = st.text_input("Ticket title")
        created_by = st.text_input("Created by")
        submitted = st.form_submit_button("Create ticket")
        if submitted and title and created_by:
            new_id = create_ticket(title, created_by)
            st.success(f"Created ticket #{new_id}")
            st.rerun()
