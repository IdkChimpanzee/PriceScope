"""
PriceScope v0.8 — Hospital Price Transparency Engine for Greater Houston
Web application for comparing hospital procedure prices.
Now with fuzzy search powered by rapidfuzz.

Author: Soupayan
"""

import psycopg2
import psycopg2.extras
import streamlit as st
import pandas as pd
import altair as alt
import os
from rapidfuzz import process, fuzz

# Compatibility: old Streamlit uses experimental_singleton, new uses cache_resource
if not hasattr(st, "cache_resource"):
    st.cache_resource = st.experimental_singleton

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
VERSION = "v0.8"

# Database connection — uses environment variable or falls back to local SQLite
DATABASE_URL = os.environ.get("DATABASE_URL", "")

st.set_page_config(
    page_title="PriceScope",
    page_icon="🏥",
    layout="wide",
)

# ---------------------------------------------------------------------------
# Custom CSS
# ---------------------------------------------------------------------------
st.markdown("""
<style>
    .block-container {
        padding-top: 2rem;
    }
    [data-testid="stMetricValue"] {
        font-size: 2.2rem;
        font-weight: 700;
    }
    [data-testid="stMetricLabel"] {
        font-size: 0.85rem;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        color: #555;
    }
</style>
""", unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# Hospital display names + consistent colors
# ---------------------------------------------------------------------------
HOSPITAL_DISPLAY_NAMES = {
    "memorial_hermann": "Memorial Hermann",
    "houston_methodist_main": "Houston Methodist (Main)",
    "houston_methodist_cypress": "Houston Methodist (Cypress)",
    "houston_methodist_woodlands": "Houston Methodist Woodlands",
    "houston_methodist_sugarland": "Houston Methodist Sugarland",
    "houston_methodist_clearlake": "Houston Methodist Clearlake",
    "texas_childrens": "Texas Children's",
    "hca_houston": "HCA Houston Healthcare",
    "ben_taub": "Ben Taub (Harris Health)",
    "baylor_stlukes": "Baylor St. Luke's",
}

HOSPITAL_COLORS = {
    "Memorial Hermann": "#2563eb",
    "Houston Methodist (Main)": "#059669",
    "Houston Methodist (Cypress)": "#0d9488",
    "Houston Methodist Woodlands": "#14b8a6",
    "Houston Methodist Sugarland": "#10b981",
    "Houston Methodist Clearlake": "#06b6d4",
    "Texas Children's": "#d97706",
    "HCA Houston Healthcare": "#dc2626",
    "Ben Taub (Harris Health)": "#7c3aed",
    "Baylor St. Luke's": "#e11d48",
}

DEFAULT_COLOR = "#6b7280"


def clean_hospital_name(raw_name):
    """Convert hospital_source to a readable display name."""
    if raw_name in HOSPITAL_DISPLAY_NAMES:
        return HOSPITAL_DISPLAY_NAMES[raw_name]
    return raw_name.replace("_", " ").title()


def get_hospital_color_scale(hospital_names):
    """Build an Altair color scale with consistent colors per hospital."""
    domain = []
    range_colors = []
    for name in hospital_names:
        domain.append(name)
        range_colors.append(HOSPITAL_COLORS.get(name, DEFAULT_COLOR))
    return alt.Scale(domain=domain, range=range_colors)


# ---------------------------------------------------------------------------
# Database helpers
# ---------------------------------------------------------------------------

@st.cache_resource
def get_connection():
    """Create a shared database connection (PostgreSQL via Supabase)."""
    if DATABASE_URL:
        conn = psycopg2.connect(DATABASE_URL)
    else:
        # Fallback: connect using individual parameters (for local dev)
        conn = psycopg2.connect(
            host=os.environ.get("PG_HOST", "aws-0-ca-central-1.pooler.supabase.com"),
            port=int(os.environ.get("PG_PORT", "6543")),
            dbname=os.environ.get("PG_DB", "postgres"),
            user=os.environ.get("PG_USER", "postgres.bebuvtwjhccxusxmrbaa"),
            password=os.environ.get("PG_PASS", ""),
        )
    conn.autocommit = True
    return conn


@st.cache_resource
def get_payer_list():
    """Return a sorted list of distinct payer names with at least 1000 records."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT payer_name, COUNT(*) as cnt
        FROM prices
        WHERE payer_name IS NOT NULL AND payer_name != ''
        GROUP BY payer_name
        HAVING COUNT(*) >= 1000
        ORDER BY payer_name ASC
    """)
    return [row[0] for row in cursor.fetchall()]


@st.cache_resource
def load_descriptions():
    """Load all unique procedure descriptions for fuzzy matching.

    Cached at startup so fuzzy search is fast on every query.
    With ~101K descriptions, this uses about 20-30 MB of memory.
    """
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT DISTINCT description
        FROM prices
        WHERE description IS NOT NULL AND description != ''
    """)
    return [row[0] for row in cursor.fetchall()]


def fuzzy_match(query, limit=30, threshold=55):
    """Find closest matching procedure descriptions using fuzzy matching.

    Uses rapidfuzz's WRatio scorer which handles:
    - Different word orders: 'brain MRI' matches 'MRI BRAIN'
    - Partial matches: 'brain scan' matches 'MRI BRAIN WITHOUT CONTRAST'
    - Abbreviations: 'xray' partially matches 'X-RAY'

    Args:
        query: User's search string.
        limit: Max number of fuzzy matches to return.
        threshold: Minimum similarity score (0-100) to include.

    Returns:
        List of (description, score) tuples, sorted by score descending.
    """
    descriptions = load_descriptions()
    results = process.extract(
        query.upper(),
        descriptions,
        scorer=fuzz.WRatio,
        limit=limit,
        score_cutoff=threshold,
    )
    return [(match[0], match[1]) for match in results]


def build_search_clause(query, use_fuzzy=False):
    """Build a flexible WHERE clause from a search query.

    Supports:
    - Fuzzy mode: uses rapidfuzz to find similar descriptions
    - Multiple words: 'MRI brain' matches descriptions containing BOTH words
    - Quoted phrases: '"MRI brain"' matches the exact phrase
    - OR operator: 'MRI OR CT' matches descriptions containing EITHER word

    Args:
        query: Raw search string from the user.
        use_fuzzy: If True, use fuzzy matching instead of SQL LIKE.

    Returns:
        Tuple of (where_sql, params_list) for use in a SQL query.
    """
    query = query.strip()
    if not query:
        return "1=0", []

    # Fuzzy search mode
    if use_fuzzy:
        matches = fuzzy_match(query)
        if not matches:
            return "1=0", []
        descriptions = [m[0] for m in matches]
        placeholders = ",".join(["%s"] * len(descriptions))
        return f"description IN ({placeholders})", descriptions

    # --- Exact search modes below ---

    # Check for quoted exact phrase: "MRI brain"
    if query.startswith('"') and query.endswith('"') and len(query) > 2:
        phrase = query[1:-1]
        return "description ILIKE %s", [f"%{phrase}%"]

    # Check for OR operator: MRI OR CT
    if " OR " in query.upper():
        parts = [p.strip() for p in query.upper().split(" OR ") if p.strip()]
        if parts:
            or_clauses = ["description ILIKE %s" for _ in parts]
            params = [f"%{p}%" for p in parts]
            return "(" + " OR ".join(or_clauses) + ")", params

    # Default: AND matching — all words must appear
    words = query.split()
    and_clauses = ["description ILIKE %s" for _ in words]
    params = [f"%{w}%" for w in words]
    return " AND ".join(and_clauses), params


def search_procedures(query, payer=None, limit=200, use_fuzzy=False):
    """Search prices by procedure description."""
    conn = get_connection()
    where_sql, params = build_search_clause(query, use_fuzzy=use_fuzzy)

    payer_clause = ""
    if payer and payer != "All Insurance Plans":
        payer_clause = " AND payer_name = %s"
        params.append(payer)

    sql = f"""
        SELECT
            hospital_source,
            description,
            code_1,
            code_1_type,
            billing_class,
            setting,
            ROUND(gross_charge::numeric, 0) as gross_charge,
            ROUND(discounted_cash::numeric, 0) as discounted_cash,
            ROUND(negotiated_dollar::numeric, 0) as negotiated_dollar,
            payer_name,
            plan_name,
            ROUND(min_charge::numeric, 0) as min_charge,
            ROUND(max_charge::numeric, 0) as max_charge
        FROM prices
        WHERE {where_sql}{payer_clause}
        ORDER BY COALESCE(negotiated_dollar, gross_charge) DESC
        LIMIT %s
    """
    params.append(limit)
    df = pd.read_sql_query(sql, conn, params=params)
    df["hospital_source"] = df["hospital_source"].apply(clean_hospital_name)
    df = df.rename(columns={"hospital_source": "Hospital"})
    return df


def get_hospital_summary():
    """Return row counts and metadata per hospital."""
    conn = get_connection()
    sql = """
        SELECT
            hospital_source,
            COUNT(*) as total_rows,
            COUNT(DISTINCT description) as unique_procedures,
            ROUND(AVG(gross_charge)::numeric, 0) as avg_gross_charge,
            ROUND(MIN(gross_charge)::numeric, 0) as min_gross_charge,
            ROUND(MAX(gross_charge)::numeric, 0) as max_gross_charge
        FROM prices
        WHERE gross_charge > 0
        GROUP BY hospital_source
        ORDER BY total_rows DESC
    """
    df = pd.read_sql_query(sql, conn)
    df["hospital_source"] = df["hospital_source"].apply(clean_hospital_name)
    return df


def get_comparison(query, payer=None, use_fuzzy=False):
    """Get min price per hospital for a procedure search."""
    conn = get_connection()
    where_sql, params = build_search_clause(query, use_fuzzy=use_fuzzy)

    payer_clause = ""
    if payer and payer != "All Insurance Plans":
        payer_clause = " AND payer_name = %s"
        params.append(payer)
        price_col = "negotiated_dollar"
    else:
        price_col = "gross_charge"

    sql = f"""
        SELECT
            hospital_source,
            description,
            ROUND(MIN({price_col})::numeric, 0) as lowest_gross,
            ROUND(MAX({price_col})::numeric, 0) as highest_gross,
            ROUND(MIN(discounted_cash)::numeric, 0) as lowest_cash,
            ROUND(MIN(negotiated_dollar)::numeric, 0) as lowest_negotiated,
            ROUND(MAX(negotiated_dollar)::numeric, 0) as highest_negotiated,
            COUNT(*) as matching_rows
        FROM prices
        WHERE {where_sql} AND {price_col} > 0{payer_clause}
        GROUP BY hospital_source, description
        ORDER BY lowest_gross ASC
    """
    df = pd.read_sql_query(sql, conn, params=params)
    df["hospital_source"] = df["hospital_source"].apply(clean_hospital_name)
    return df


def get_total_rows():
    """Return total number of price rows in the database."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM prices")
    return cursor.fetchone()[0]


def get_hospital_count():
    """Return number of distinct hospitals in the database."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(DISTINCT hospital_source) FROM prices")
    return cursor.fetchone()[0]


# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------
st.sidebar.markdown("## PriceScope")
st.sidebar.caption("Hospital Price Transparency")
st.sidebar.markdown("---")

page = st.sidebar.radio(
    "Navigate",
    ["Search & Compare", "Hospital Overview", "About"],
)

st.sidebar.markdown("---")
st.sidebar.markdown(f"**{get_total_rows():,}** price records")
st.sidebar.markdown(f"**{get_hospital_count()}** hospitals")
st.sidebar.markdown("---")
st.sidebar.caption("Hospitals")
for _hname, _hcolor in HOSPITAL_COLORS.items():
    st.sidebar.markdown(
        f"<span style='color: {_hcolor};'>&#9679;</span> {_hname}",
        unsafe_allow_html=True,
    )
st.sidebar.markdown("---")
st.sidebar.caption(f"PriceScope {VERSION} · Built by Soupayan")

# ---------------------------------------------------------------------------
# Page: Search & Compare
# ---------------------------------------------------------------------------
if page == "Search & Compare":
    st.markdown("## Compare Hospital Prices")
    st.markdown(
        "Search any medical procedure to see how prices vary "
        "across Greater Houston hospitals."
    )

    # --- Search row: procedure + insurance side by side ---
    search_col, payer_col = st.columns([3, 1])

    with search_col:
        query = st.text_input(
            "Search for a procedure",
            value="",
        )

    with payer_col:
        payer_options = ["All Insurance Plans"] + get_payer_list()
        selected_payer = st.selectbox(
            "Insurance Plan",
            payer_options,
        )

    # Fuzzy search toggle
    use_fuzzy = st.checkbox(
        "Smart Search (fuzzy matching)",
        value=True,
        help="Finds results even with typos or different wording. "
             "Turn off for exact keyword matching.",
    )

    # --- Search tips ---
    if not query.strip():
        st.markdown("---")
        st.markdown("### How to Search")

        tip_col1, tip_col2, tip_col3 = st.columns(3)
        with tip_col1:
            st.markdown("**Smart search**")
            st.code("brain scan")
            st.caption("Finds MRI Brain, CT Brain, etc.")
        with tip_col2:
            st.markdown("**Either/or search**")
            st.code("MRI OR CT")
            st.caption("Finds descriptions with either word")
        with tip_col3:
            st.markdown("**Exact phrase**")
            st.code('"knee replacement"')
            st.caption("Finds the exact phrase")

        st.markdown("---")
        st.markdown("### Popular Searches")
        col1, col2, col3, col4, col5 = st.columns(5)
        col1.code("MRI brain")
        col2.code("CT chest")
        col3.code("X-ray")
        col4.code("colonoscopy")
        col5.code("C-section")

    elif query.strip():
        comparison = get_comparison(query, selected_payer, use_fuzzy=use_fuzzy)

        if comparison.empty:
            st.markdown("---")
            st.markdown("### No results found")
            st.markdown(
                f"We couldn't find any procedures matching **\"{query}\"**"
                + (f" with **{selected_payer}**" if selected_payer != "All Insurance Plans" else "")
                + ". This isn't an operating room — no need to panic."
            )
            st.markdown("**Try:**")
            st.markdown(
                "- Using fewer words (e.g. **MRI** instead of **MRI brain without contrast**)\n"
                "- Checking for typos\n"
                "- Using OR to broaden (e.g. **MRI OR CT**)\n"
                "- Switching the insurance filter to **All Insurance Plans**"
            )

            # Show fuzzy suggestions if exact search failed
            if not use_fuzzy:
                fuzzy_suggestions = fuzzy_match(query, limit=5, threshold=50)
                if fuzzy_suggestions:
                    st.markdown("---")
                    st.markdown("### Did you mean:")
                    for desc, score in fuzzy_suggestions:
                        st.markdown(f"- {desc} *({score:.0f}% match)*")
                    st.caption("Turn on **Smart Search** above to search with fuzzy matching.")
        else:
            # --- Headline metrics ---
            lowest = comparison["lowest_gross"].min()
            highest = comparison["highest_gross"].max()

            if lowest and lowest > 0:
                spread = highest / lowest
            else:
                spread = 0

            if selected_payer != "All Insurance Plans":
                price_label_low = "Lowest Negotiated"
                price_label_high = "Highest Negotiated"
                chart_title = f"Negotiated Rate by Hospital ({selected_payer})"
                chart_axis = "Negotiated Rate ($)"
            else:
                price_label_low = "Lowest Price"
                price_label_high = "Highest Price"
                chart_title = "Price Comparison by Hospital"
                chart_axis = "Gross Charge ($)"

            st.markdown("")
            col1, col2, col3 = st.columns(3)
            col1.metric(price_label_low, f"${lowest:,.0f}")
            col2.metric(price_label_high, f"${highest:,.0f}")
            col3.metric("Price Spread", f"{spread:.1f}x")

            if selected_payer != "All Insurance Plans":
                st.info(f"Showing **{selected_payer}** negotiated rates. These are what {selected_payer} has agreed to pay each hospital.")

            # Show fuzzy match info
            if use_fuzzy:
                matches = fuzzy_match(query, limit=5)
                if matches:
                    top_matches = [f"{m[0]} ({m[1]:.0f}%)" for m in matches[:3]]
                    st.caption(f"🔍 Smart Search matched: {', '.join(top_matches)}")

            st.markdown("---")

            # --- Hospital color scale ---
            hospitals_in_results = comparison["hospital_source"].tolist()
            color_scale = get_hospital_color_scale(hospitals_in_results)

            # --- Horizontal bar chart: main price ---
            st.markdown(f"### {chart_title}")

            chart_df = comparison[["hospital_source", "lowest_gross"]].copy()
            chart_df.columns = ["Hospital", "Price"]
            chart_df = chart_df.sort_values("Price", ascending=True)

            bar_chart = alt.Chart(chart_df).mark_bar(
                cornerRadiusTopRight=4,
                cornerRadiusBottomRight=4,
            ).encode(
                x=alt.X(
                    "Price:Q",
                    title=chart_axis,
                    axis=alt.Axis(format="$,.0f"),
                ),
                y=alt.Y(
                    "Hospital:N",
                    title="",
                    sort=alt.EncodingSortField(
                        field="Price",
                        order="ascending",
                    ),
                ),
                color=alt.Color(
                    "Hospital:N",
                    scale=color_scale,
                    legend=None,
                ),
                tooltip=[
                    alt.Tooltip("Hospital:N"),
                    alt.Tooltip("Price:Q", title="Price", format="$,.0f"),
                ],
            ).properties(
                height=max(200, len(chart_df) * 60),
            )

            st.altair_chart(bar_chart, use_container_width=True)

            # --- Cash price comparison (only show when no payer filter) ---
            if selected_payer == "All Insurance Plans":
                cash_data = comparison[
                    comparison["lowest_cash"].notna() & (comparison["lowest_cash"] > 0)
                ]
                if not cash_data.empty:
                    st.markdown("### Cash (Uninsured) Price by Hospital")
                    cash_df = cash_data[["hospital_source", "lowest_cash"]].copy()
                    cash_df.columns = ["Hospital", "Cash Price"]
                    cash_df = cash_df.sort_values("Cash Price", ascending=True)

                    cash_color_scale = get_hospital_color_scale(cash_df["Hospital"].tolist())

                    cash_chart = alt.Chart(cash_df).mark_bar(
                        cornerRadiusTopRight=4,
                        cornerRadiusBottomRight=4,
                    ).encode(
                        x=alt.X("Cash Price:Q", title="Cash Price ($)", axis=alt.Axis(format="$,.0f")),
                        y=alt.Y("Hospital:N", title="", sort=alt.EncodingSortField(field="Cash Price", order="ascending")),
                        color=alt.Color("Hospital:N", scale=cash_color_scale, legend=None),
                        tooltip=[
                            alt.Tooltip("Hospital:N"),
                            alt.Tooltip("Cash Price:Q", format="$,.0f"),
                        ],
                    ).properties(
                        height=max(200, len(cash_df) * 60),
                    )
                    st.altair_chart(cash_chart, use_container_width=True)

            st.markdown("---")

            # --- Detailed comparison table ---
            st.markdown("### Detailed Comparison")
            display_df = comparison.rename(columns={
                "hospital_source": "Hospital",
                "description": "Sample Description",
                "lowest_gross": "Lowest ($)",
                "highest_gross": "Highest ($)",
                "lowest_cash": "Cash Price ($)",
                "lowest_negotiated": "Negotiated Min ($)",
                "highest_negotiated": "Negotiated Max ($)",
                "matching_rows": "Matching Rows",
            })
            st.dataframe(display_df)

            # --- Full results expander ---
            with st.expander("View all matching rows"):
                full_results = search_procedures(query, selected_payer, use_fuzzy=use_fuzzy)
                st.dataframe(full_results)
                st.caption("Showing up to 200 rows.")


# ---------------------------------------------------------------------------
# Page: Hospital Overview
# ---------------------------------------------------------------------------
elif page == "Hospital Overview":
    st.markdown("## Hospital Overview")
    st.markdown("Summary statistics for each hospital in the database.")

    summary = get_hospital_summary()

    if summary.empty:
        st.error("No hospital data found. Run load_database.py first.")
    else:
        total_records = summary["total_rows"].sum()
        total_procedures = summary["unique_procedures"].sum()
        num_hospitals = len(summary)

        col1, col2, col3 = st.columns(3)
        col1.metric("Total Records", f"{total_records:,}")
        col2.metric("Unique Procedures", f"{total_procedures:,}")
        col3.metric("Hospitals", num_hospitals)

        st.markdown("---")

        all_hospitals = summary["hospital_source"].tolist()
        color_scale = get_hospital_color_scale(all_hospitals)

        st.markdown("### Records per Hospital")

        row_chart_df = summary[["hospital_source", "total_rows"]].copy()
        row_chart_df.columns = ["Hospital", "Total Records"]
        row_chart_df = row_chart_df.sort_values("Total Records", ascending=True)

        row_chart = alt.Chart(row_chart_df).mark_bar(
            cornerRadiusTopRight=4,
            cornerRadiusBottomRight=4,
        ).encode(
            x=alt.X("Total Records:Q", title="Number of Price Records", axis=alt.Axis(format=",d")),
            y=alt.Y("Hospital:N", title="", sort=alt.EncodingSortField(field="Total Records", order="ascending")),
            color=alt.Color("Hospital:N", scale=color_scale, legend=None),
            tooltip=[
                alt.Tooltip("Hospital:N"),
                alt.Tooltip("Total Records:Q", format=",d"),
            ],
        ).properties(
            height=max(200, len(row_chart_df) * 60),
        )
        st.altair_chart(row_chart, use_container_width=True)

        st.markdown("---")

        st.markdown("### Average Gross Charge by Hospital")

        avg_chart_df = summary[["hospital_source", "avg_gross_charge"]].copy()
        avg_chart_df.columns = ["Hospital", "Avg Gross Charge"]
        avg_chart_df = avg_chart_df.sort_values("Avg Gross Charge", ascending=True)

        avg_chart = alt.Chart(avg_chart_df).mark_bar(
            cornerRadiusTopRight=4,
            cornerRadiusBottomRight=4,
        ).encode(
            x=alt.X("Avg Gross Charge:Q", title="Average Gross Charge ($)", axis=alt.Axis(format="$,.0f")),
            y=alt.Y("Hospital:N", title="", sort=alt.EncodingSortField(field="Avg Gross Charge", order="ascending")),
            color=alt.Color("Hospital:N", scale=color_scale, legend=None),
            tooltip=[
                alt.Tooltip("Hospital:N"),
                alt.Tooltip("Avg Gross Charge:Q", format="$,.0f"),
            ],
        ).properties(
            height=max(200, len(avg_chart_df) * 60),
        )
        st.altair_chart(avg_chart, use_container_width=True)

        st.markdown("---")

        st.markdown("### All Hospital Data")
        display_summary = summary.rename(columns={
            "hospital_source": "Hospital",
            "total_rows": "Total Rows",
            "unique_procedures": "Unique Procedures",
            "avg_gross_charge": "Avg Gross ($)",
            "min_gross_charge": "Min Gross ($)",
            "max_gross_charge": "Max Gross ($)",
        })
        st.dataframe(display_summary)


# ---------------------------------------------------------------------------
# Page: About
# ---------------------------------------------------------------------------
elif page == "About":
    st.markdown("## About PriceScope")

    st.markdown(
        "**PriceScope** is a hospital price transparency system for Houston and its surrounding areas. "
        "Since 2021, CMS requires every US hospital to publish their prices publicly. "
        "But the data is made messy on purpose with different formats, layouts, and naming conventions "
        "PriceScope collects these files and turns them "
        "into a readable, clean format and lets patients compare procedure costs across hospitals."
    )

    st.info("Think Google Flights, but for hospital procedures.")

    st.markdown("---")

    st.markdown("### The Problem")
    col1, col2 = st.columns(2)
    with col1:
        st.markdown(
            "<p><b>For patients</b>, hospital pricing is really hard and confusing to navigate. "
            "The same MRI can cost anywhere from &#36;709 to &#36;34,391 depending on "
            "which hospital in Houston you go to. It's a steep 48.5x price difference "
            "for the exact same procedure.</p>",
            unsafe_allow_html=True,
        )
    with col2:
        st.markdown(
            "<p><b>For hospitals</b>, CMS-mandated pricing files are published in "
            "extremely different formats. CSV, JSON, some with nested structures, inconsistent "
            "naming, etc which makes every hospital very different. No standard tool exists "
            "to compare them.</p>",
            unsafe_allow_html=True,
        )

    st.markdown("---")

    st.markdown("### Key Features")
    feat_col1, feat_col2, feat_col3 = st.columns(3)
    with feat_col1:
        st.markdown(
            "**Price Comparison**\n\n"
            "Compare procedure prices across 10 Houston hospitals with "
            "color-coded charts and detailed breakdowns."
        )
    with feat_col2:
        st.markdown(
            "**Insurance Filter**\n\n"
            "You can filter by your insurance provider to see negotiated rates "
            "specific to your plan including Cigna, Aetna, Blue Cross, and many more."
        )
    with feat_col3:
        st.markdown(
            "**Advanced Search**\n\n"
            "Search with multiple words, OR logic, or exact phrases "
            "to find exactly the procedure you need."
        )

    st.markdown("---")

    st.markdown("### Hospitals Currently Loaded")
    summary = get_hospital_summary()
    if not summary.empty:
        for _, row in summary.iterrows():
            color = HOSPITAL_COLORS.get(row["hospital_source"], DEFAULT_COLOR)
            st.markdown(
                f"<span style='color: {color}; font-size: 1.2rem;'>&#9679;</span> "
                f"**{row['hospital_source']}** — "
                f"{int(row['total_rows']):,} price records, "
                f"{int(row['unique_procedures']):,} unique procedures",
                unsafe_allow_html=True,
            )

    st.markdown("---")

    st.markdown("### Tech Stack")
    col1, col2 = st.columns(2)
    with col1:
        st.markdown(
            "- **Python** — data processing & backend\n"
            "- **pandas** — data manipulation\n"
            "- **PostgreSQL** — cloud database (Supabase)"
        )
    with col2:
        st.markdown(
            "- **Streamlit** — web interface\n"
            "- **Altair** — data visualization\n"
            "- **rapidfuzz** — fuzzy text matching"
        )

    st.markdown("---")

    st.markdown("### Data Sources")
    st.markdown(
        "All pricing data comes from publicly available CMS mandated "
        "machine-readable files published by each hospital. "
        "**No patient data is collected or stored.** "
        "This is not HIPAA-regulated data."
    )

    st.markdown("---")
    st.markdown(
        f"*Built by Soupayan — Junior at Cypress Ranch High School, "
        f"CFISD Houston TX*"
    )
    st.markdown(f"*Congressional App Challenge 2027 · PriceScope {VERSION}*")