import os
import re
import sqlite3

import pandas as pd
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go

# ============================================================
# 페이지 기본 설정
# ============================================================
st.set_page_config(
    page_title="Chinook Analytics",
    page_icon="🎵",
    layout="wide",
    initial_sidebar_state="expanded",
)

PLOTLY_FONT = dict(
    family="Noto Sans KR, Malgun Gothic, AppleGothic, sans-serif",
    size=12,
)

COLOR_PALETTE = [
    "#2563eb", "#7c3aed", "#f59e0b", "#10b981", "#ef4444",
    "#06b6d4", "#ec4899", "#84cc16", "#f97316", "#6366f1"
]

DB_CANDIDATES = ["chinook.db", "chinook(1).db", "chinook(2).db"]


# ============================================================
# DB 유틸
# ============================================================
def get_db_path():
    for path in DB_CANDIDATES:
        if os.path.exists(path):
            return path
    return None


DB_PATH = get_db_path()


def get_connection():
    if DB_PATH is None:
        return None
    return sqlite3.connect(DB_PATH, check_same_thread=False)


def format_currency(value):
    return f"${value:,.2f}"


def style_plotly(fig, height=400):
    fig.update_layout(
        font=PLOTLY_FONT,
        height=height,
        margin=dict(l=20, r=20, t=50, b=20),
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
    )
    return fig


def safe_divide(a, b):
    return a / b if b else 0


def is_valid_email(email):
    if not email:
        return False
    pattern = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
    return re.match(pattern, email) is not None


# ============================================================
# 데이터 로딩
# ============================================================
@st.cache_data(show_spinner=False)
def load_data():
    if DB_PATH is None:
        return None

    conn = get_connection()
    try:
        invoices_query = """
            SELECT
                i.InvoiceId,
                i.CustomerId,
                i.InvoiceDate,
                i.BillingCountry AS Country,
                i.BillingCity AS City,
                i.Total,
                c.FirstName || ' ' || c.LastName AS CustomerName,
                c.SupportRepId,
                e.FirstName || ' ' || e.LastName AS SalesRep
            FROM invoices i
            LEFT JOIN customers c ON i.CustomerId = c.CustomerId
            LEFT JOIN employees e ON c.SupportRepId = e.EmployeeId
        """
        df_invoices = pd.read_sql(invoices_query, conn)
        df_invoices["InvoiceDate"] = pd.to_datetime(df_invoices["InvoiceDate"])
        df_invoices["Year"] = df_invoices["InvoiceDate"].dt.year
        df_invoices["Month"] = df_invoices["InvoiceDate"].dt.month
        df_invoices["YearMonth"] = df_invoices["InvoiceDate"].dt.to_period("M").astype(str)

        items_query = """
            SELECT
                ii.InvoiceLineId,
                ii.InvoiceId,
                ii.TrackId,
                ii.UnitPrice,
                ii.Quantity,
                (ii.UnitPrice * ii.Quantity) AS LineTotal,
                t.Name AS TrackName,
                g.Name AS Genre,
                al.Title AS Album,
                ar.Name AS Artist,
                i.InvoiceDate,
                i.BillingCountry AS Country
            FROM invoice_items ii
            LEFT JOIN tracks t ON ii.TrackId = t.TrackId
            LEFT JOIN genres g ON t.GenreId = g.GenreId
            LEFT JOIN albums al ON t.AlbumId = al.AlbumId
            LEFT JOIN artists ar ON al.ArtistId = ar.ArtistId
            LEFT JOIN invoices i ON ii.InvoiceId = i.InvoiceId
        """
        df_items = pd.read_sql(items_query, conn)
        df_items["InvoiceDate"] = pd.to_datetime(df_items["InvoiceDate"])
        df_items["Year"] = df_items["InvoiceDate"].dt.year

        customers_query = """
            SELECT
                CustomerId, FirstName, LastName, Company, Address, City, State,
                Country, PostalCode, Phone, Fax, Email, SupportRepId
            FROM customers
            ORDER BY CustomerId
        """
        df_customers = pd.read_sql(customers_query, conn)

        employees_query = """
            SELECT
                EmployeeId,
                FirstName || ' ' || LastName AS EmployeeName
            FROM employees
            ORDER BY EmployeeId
        """
        df_employees = pd.read_sql(employees_query, conn)

        return {
            "invoices": df_invoices,
            "items": df_items,
            "customers": df_customers,
            "employees": df_employees,
        }
    finally:
        conn.close()


def apply_filters(df, year_range, countries):
    mask = (df["Year"] >= year_range[0]) & (df["Year"] <= year_range[1])
    if countries:
        mask &= df["Country"].isin(countries)
    return df[mask].copy()


# ============================================================
# 페이지 1: 매출 Overview
# ============================================================
def page_overview(df_inv, df_inv_full):
    st.title("📊 매출 Overview")
    st.caption("전체 매출 추이와 핵심 지표를 확인합니다.")

    if df_inv.empty:
        st.warning("선택한 조건에 해당하는 데이터가 없습니다.")
        return

    total_revenue = df_inv["Total"].sum()
    total_orders = len(df_inv)
    total_customers = df_inv["CustomerId"].nunique()
    avg_order = safe_divide(total_revenue, total_orders)

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("총 매출", format_currency(total_revenue))
    col2.metric("총 주문수", f"{total_orders:,}")
    col3.metric("고객수", f"{total_customers:,}")
    col4.metric("평균 주문액", format_currency(avg_order))

    st.markdown("---")

    st.subheader("📈 연도별 매출 추이")
    yearly = df_inv.groupby("Year", as_index=False).agg(
        Revenue=("Total", "sum"),
        Orders=("InvoiceId", "count")
    )
    fig_line = px.line(
        yearly,
        x="Year",
        y="Revenue",
        markers=True,
        text=yearly["Revenue"].apply(lambda x: f"${x:,.0f}"),
    )
    fig_line.update_traces(textposition="top center")
    fig_line.update_layout(xaxis_title="연도", yaxis_title="매출 ($)")
    st.plotly_chart(style_plotly(fig_line, 380), use_container_width=True)

    st.subheader("🔥 월별 매출 히트맵")
    monthly = df_inv.groupby(["Year", "Month"], as_index=False)["Total"].sum()
    pivot = monthly.pivot(index="Year", columns="Month", values="Total").fillna(0)
    for m in range(1, 13):
        if m not in pivot.columns:
            pivot[m] = 0
    pivot = pivot[sorted(pivot.columns)]

    fig_heat = go.Figure(data=go.Heatmap(
        z=pivot.values,
        x=[f"{m}월" for m in pivot.columns],
        y=pivot.index,
        colorscale="Blues",
        hovertemplate="<b>%{y}년 %{x}</b><br>매출: $%{z:,.2f}<extra></extra>",
    ))
    fig_heat.update_layout(xaxis_title="월", yaxis_title="연도")
    st.plotly_chart(style_plotly(fig_heat, 340), use_container_width=True)


# ============================================================
# 페이지 2: 고객 & 지역 분석
# ============================================================
def page_customers(df_inv):
    st.title("🌍 고객 & 지역 분석")
    st.caption("국가별 매출과 고객별 구매 패턴을 분석합니다.")

    if df_inv.empty:
        st.warning("선택한 조건에 해당하는 데이터가 없습니다.")
        return

    st.subheader("🏆 국가별 매출 Top 10")
    country_rev = df_inv.groupby("Country").agg(
        Revenue=("Total", "sum"),
        Orders=("InvoiceId", "count"),
        Customers=("CustomerId", "nunique"),
    ).reset_index().sort_values("Revenue", ascending=False).head(10)

    fig_country = px.bar(
        country_rev.sort_values("Revenue"),
        x="Revenue", y="Country", orientation="h",
        text=country_rev.sort_values("Revenue")["Revenue"].apply(lambda v: f"${v:,.0f}"),
        color="Revenue", color_continuous_scale="Blues",
    )
    fig_country.update_traces(textposition="outside")
    fig_country.update_layout(
        xaxis_title="매출 ($)",
        yaxis_title="",
        coloraxis_showscale=False
    )
    st.plotly_chart(style_plotly(fig_country, 420), use_container_width=True)

    st.subheader("💎 국가별 고객 수 vs 평균 주문액")
    scatter = df_inv.groupby("Country").agg(
        Customers=("CustomerId", "nunique"),
        AvgOrder=("Total", "mean"),
        TotalRevenue=("Total", "sum"),
    ).reset_index()

    fig_scatter = px.scatter(
        scatter,
        x="Customers",
        y="AvgOrder",
        size="TotalRevenue",
        color="TotalRevenue",
        hover_name="Country",
        text="Country",
        color_continuous_scale="Viridis",
        size_max=50,
        labels={
            "Customers": "고객 수",
            "AvgOrder": "평균 주문액 ($)",
            "TotalRevenue": "총 매출 ($)",
        },
    )
    fig_scatter.update_traces(textposition="top center", textfont_size=10)
    st.plotly_chart(style_plotly(fig_scatter, 450), use_container_width=True)

    st.subheader("👤 고객별 구매 순위")
    customer_rank = df_inv.groupby(["CustomerId", "CustomerName", "Country"]).agg(
        총주문수=("InvoiceId", "count"),
        총구매액=("Total", "sum"),
        평균주문액=("Total", "mean"),
    ).reset_index().sort_values("총구매액", ascending=False)

    customer_rank["총구매액"] = customer_rank["총구매액"].round(2)
    customer_rank["평균주문액"] = customer_rank["평균주문액"].round(2)
    customer_rank = customer_rank.rename(columns={"CustomerName": "고객명", "Country": "국가"})
    customer_rank = customer_rank[["고객명", "국가", "총주문수", "총구매액", "평균주문액"]]

    search = st.text_input("🔍 고객명 또는 국가로 검색", placeholder="예: Smith, Germany...")
    if search:
        mask = (
            customer_rank["고객명"].str.contains(search, case=False, na=False) |
            customer_rank["국가"].str.contains(search, case=False, na=False)
        )
        customer_rank = customer_rank[mask]

    st.dataframe(
        customer_rank,
        use_container_width=True,
        height=400,
        column_config={
            "총구매액": st.column_config.NumberColumn(format="$%.2f"),
            "평균주문액": st.column_config.NumberColumn(format="$%.2f"),
        },
        hide_index=True,
    )
    st.caption(f"총 {len(customer_rank)}명의 고객")


# ============================================================
# 페이지 3: 장르 & 상품 분석
# ============================================================
def page_genres(df_items):
    st.title("🎵 장르 & 상품 분석")
    st.caption("음악 장르별 판매 트렌드와 인기 아티스트를 분석합니다.")

    if df_items.empty:
        st.warning("선택한 조건에 해당하는 데이터가 없습니다.")
        return

    col_a, col_b = st.columns([1, 1])

    with col_a:
        st.subheader("🍩 장르별 판매량 비중")
        genre_qty = df_items.groupby("Genre").agg(
            Quantity=("Quantity", "sum"),
            Revenue=("LineTotal", "sum"),
        ).reset_index().sort_values("Quantity", ascending=False)

        if len(genre_qty) > 8:
            top = genre_qty.head(8).copy()
            others_qty = genre_qty.iloc[8:]["Quantity"].sum()
            others_rev = genre_qty.iloc[8:]["Revenue"].sum()
            top = pd.concat([
                top,
                pd.DataFrame([{"Genre": "기타", "Quantity": others_qty, "Revenue": others_rev}])
            ], ignore_index=True)
        else:
            top = genre_qty.copy()

        fig_donut = go.Figure(data=[go.Pie(
            labels=top["Genre"],
            values=top["Quantity"],
            hole=0.5,
            marker=dict(colors=COLOR_PALETTE),
            textinfo="label+percent",
        )])
        st.plotly_chart(style_plotly(fig_donut, 400), use_container_width=True)

    with col_b:
        st.subheader("📊 장르별 매출 요약")
        genre_summary = df_items.groupby("Genre").agg(
            판매량=("Quantity", "sum"),
            매출=("LineTotal", "sum"),
        ).reset_index().sort_values("매출", ascending=False).head(10)
        st.dataframe(
            genre_summary,
            use_container_width=True,
            height=400,
            column_config={"매출": st.column_config.NumberColumn(format="$%.2f")},
            hide_index=True,
        )

    st.subheader("📈 장르별 매출 트렌드 (Top 6)")
    top_genres = df_items.groupby("Genre")["LineTotal"].sum().nlargest(6).index.tolist()
    trend = df_items[df_items["Genre"].isin(top_genres)].groupby(
        ["Year", "Genre"], as_index=False
    )["LineTotal"].sum()

    fig_area = px.area(
        trend,
        x="Year",
        y="LineTotal",
        color="Genre",
        labels={"LineTotal": "매출 ($)", "Year": "연도"},
    )
    st.plotly_chart(style_plotly(fig_area, 400), use_container_width=True)

    st.subheader("🎤 인기 아티스트 Top 15 (매출 기준)")
    artist_rev = df_items.groupby("Artist").agg(
        매출=("LineTotal", "sum"),
        판매량=("Quantity", "sum"),
    ).reset_index().sort_values("매출", ascending=False).head(15)

    fig_artist = px.bar(
        artist_rev.sort_values("매출"),
        x="매출",
        y="Artist",
        orientation="h",
        text=artist_rev.sort_values("매출")["매출"].apply(lambda v: f"${v:.2f}"),
        color="매출",
        color_continuous_scale="Purples",
    )
    fig_artist.update_traces(textposition="outside")
    fig_artist.update_layout(
        xaxis_title="매출 ($)",
        yaxis_title="",
        coloraxis_showscale=False,
    )
    st.plotly_chart(style_plotly(fig_artist, 500), use_container_width=True)


# ============================================================
# 페이지 4: 영업사원 성과
# ============================================================
def page_sales_rep(df_inv):
    st.title("👤 영업사원 성과")
    st.caption("Sales Support Agent별 성과를 비교 분석합니다.")

    if df_inv.empty:
        st.warning("선택한 조건에 해당하는 데이터가 없습니다.")
        return

    df_rep = df_inv[df_inv["SalesRep"].notna()].copy()
    if df_rep.empty:
        st.warning("영업사원 정보가 있는 데이터가 없습니다.")
        return

    rep_summary = df_rep.groupby("SalesRep").agg(
        매출=("Total", "sum"),
        주문수=("InvoiceId", "count"),
        고객수=("CustomerId", "nunique"),
    ).reset_index().sort_values("매출", ascending=False)

    cols = st.columns(len(rep_summary))
    for col, row in zip(cols, rep_summary.itertuples()):
        with col:
            st.metric(
                row.SalesRep,
                format_currency(row.매출),
                delta=f"{row.주문수}건 / {row.고객수}명",
                delta_color="off",
            )

    st.markdown("---")

    st.subheader("📊 담당자별 성과 비교")
    fig_compare = go.Figure()
    fig_compare.add_trace(go.Bar(
        name="매출 ($)",
        x=rep_summary["SalesRep"],
        y=rep_summary["매출"],
        text=[f"${v:.0f}" for v in rep_summary["매출"]],
    ))
    fig_compare.add_trace(go.Bar(
        name="주문수",
        x=rep_summary["SalesRep"],
        y=rep_summary["주문수"],
        yaxis="y2",
    ))
    fig_compare.add_trace(go.Bar(
        name="고객수",
        x=rep_summary["SalesRep"],
        y=rep_summary["고객수"],
        yaxis="y2",
    ))
    fig_compare.update_layout(
        barmode="group",
        yaxis=dict(title="매출 ($)", side="left"),
        yaxis2=dict(title="건수 / 명", side="right", overlaying="y"),
        legend=dict(orientation="h", y=1.12, x=0.5, xanchor="center"),
    )
    st.plotly_chart(style_plotly(fig_compare, 420), use_container_width=True)

    st.subheader("📈 담당자별 월별 매출 추이")
    monthly = df_rep.groupby(["YearMonth", "SalesRep"], as_index=False)["Total"].sum()
    fig_monthly = px.line(
        monthly,
        x="YearMonth",
        y="Total",
        color="SalesRep",
        markers=True,
        labels={"Total": "매출 ($)", "YearMonth": "연-월", "SalesRep": "담당자"},
    )
    fig_monthly.update_layout(hovermode="x unified", xaxis=dict(tickangle=-45))
    st.plotly_chart(style_plotly(fig_monthly, 400), use_container_width=True)


# ============================================================
# 페이지 5: 비즈니스 인사이트
# ============================================================
def page_business_insights(df_inv, df_items):
    st.title("💡 비즈니스 인사이트")
    st.caption("시각화를 기반으로 경영자 관점의 핵심 인사이트를 도출합니다.")

    if df_inv.empty or df_items.empty:
        st.warning("선택한 조건에 해당하는 데이터가 없습니다.")
        return

    # 1. 국가별 매출 집중도
    st.subheader("1️⃣ 국가 포트폴리오: 국가별 매출 집중도")
    country_rev = df_inv.groupby("Country").agg(
        Revenue=("Total", "sum"),
        Customers=("CustomerId", "nunique"),
        Orders=("InvoiceId", "count"),
    ).reset_index().sort_values("Revenue", ascending=False)

    total_country_revenue = country_rev["Revenue"].sum()
    top5_share = safe_divide(country_rev.head(5)["Revenue"].sum(), total_country_revenue) * 100

    fig_country = px.bar(
        country_rev.head(10).sort_values("Revenue"),
        x="Revenue",
        y="Country",
        orientation="h",
        text=country_rev.head(10).sort_values("Revenue")["Revenue"].apply(lambda v: f"${v:,.0f}"),
        color="Revenue",
        color_continuous_scale="Blues",
    )
    fig_country.update_traces(textposition="outside")
    fig_country.update_layout(xaxis_title="매출 ($)", yaxis_title="", coloraxis_showscale=False)
    st.plotly_chart(style_plotly(fig_country, 420), use_container_width=True)

    st.info(
        f"상위 5개 국가가 전체 매출의 **{top5_share:.1f}%**를 차지합니다. "
        f"핵심 시장 의존도가 높아 상위 국가 유지 전략과 신규 국가 확장 전략을 병행할 필요가 있습니다."
    )

    # 2. 고객 세그먼트별 매출 기여
    st.subheader("2️⃣ 고객 전략: VIP / Core / Growth 세그먼트")
    customer_rev = df_inv.groupby(["CustomerId", "CustomerName"]).agg(
        Revenue=("Total", "sum"),
        Orders=("InvoiceId", "count"),
    ).reset_index().sort_values("Revenue", ascending=False)

    q80 = customer_rev["Revenue"].quantile(0.8)
    q50 = customer_rev["Revenue"].quantile(0.5)

    def classify_segment(x):
        if x >= q80:
            return "VIP"
        if x >= q50:
            return "Core"
        return "Growth"

    customer_rev["Segment"] = customer_rev["Revenue"].apply(classify_segment)

    seg_summary = customer_rev.groupby("Segment").agg(
        Customers=("CustomerId", "count"),
        Revenue=("Revenue", "sum"),
        AvgRevenue=("Revenue", "mean"),
    ).reset_index()

    seg_order = ["VIP", "Core", "Growth"]
    seg_summary["Segment"] = pd.Categorical(seg_summary["Segment"], categories=seg_order, ordered=True)
    seg_summary = seg_summary.sort_values("Segment")

    fig_segment = px.bar(
        seg_summary,
        x="Segment",
        y="Revenue",
        text=seg_summary["Revenue"].apply(lambda v: f"${v:,.0f}"),
        color="Segment",
        color_discrete_sequence=COLOR_PALETTE[:3],
    )
    fig_segment.update_traces(textposition="outside")
    fig_segment.update_layout(xaxis_title="고객 세그먼트", yaxis_title="매출 ($)")
    st.plotly_chart(style_plotly(fig_segment, 380), use_container_width=True)

    vip_share = safe_divide(
        seg_summary.loc[seg_summary["Segment"] == "VIP", "Revenue"].sum(),
        seg_summary["Revenue"].sum()
    ) * 100

    st.info(
        f"VIP 고객군이 전체 매출의 **{vip_share:.1f}%**를 차지합니다. "
        f"고가치 고객 유지 프로그램과 일반 고객의 VIP 전환 전략이 중요합니다."
    )

    # 3. 장르별 판매량 대비 수익성
    st.subheader("3️⃣ 상품 포트폴리오: 장르별 판매량 대비 평균 수익성")
    genre_perf = df_items.groupby("Genre").agg(
        Quantity=("Quantity", "sum"),
        Revenue=("LineTotal", "sum"),
        AvgLineRevenue=("LineTotal", "mean"),
    ).reset_index()

    fig_genre = px.scatter(
        genre_perf,
        x="Quantity",
        y="AvgLineRevenue",
        size="Revenue",
        color="Revenue",
        text="Genre",
        color_continuous_scale="Viridis",
        size_max=50,
        labels={
            "Quantity": "판매량",
            "AvgLineRevenue": "평균 라인매출 ($)",
            "Revenue": "총 매출 ($)",
        },
    )
    fig_genre.update_traces(textposition="top center")
    st.plotly_chart(style_plotly(fig_genre, 450), use_container_width=True)

    top_profit_genre = genre_perf.sort_values("AvgLineRevenue", ascending=False).iloc[0]["Genre"]
    st.info(
        f"장르별로 판매량과 수익성이 다르게 나타납니다. "
        f"특히 **{top_profit_genre}** 장르는 평균 수익성이 높아 프리미엄 상품 전략에 적합합니다."
    )

    # 4. 국가별 고객가치
    st.subheader("4️⃣ 해외시장 전략: 국가별 고객당 매출")
    country_value = df_inv.groupby("Country").agg(
        Revenue=("Total", "sum"),
        Customers=("CustomerId", "nunique"),
    ).reset_index()
    country_value["RevenuePerCustomer"] = country_value["Revenue"] / country_value["Customers"]
    country_value = country_value.sort_values("RevenuePerCustomer", ascending=False).head(10)

    fig_rpc = px.bar(
        country_value.sort_values("RevenuePerCustomer"),
        x="RevenuePerCustomer",
        y="Country",
        orientation="h",
        text=country_value.sort_values("RevenuePerCustomer")["RevenuePerCustomer"].apply(lambda v: f"${v:,.2f}"),
        color="RevenuePerCustomer",
        color_continuous_scale="Tealgrn",
    )
    fig_rpc.update_traces(textposition="outside")
    fig_rpc.update_layout(
        xaxis_title="고객당 매출 ($)",
        yaxis_title="국가",
        coloraxis_showscale=False,
    )
    st.plotly_chart(style_plotly(fig_rpc, 420), use_container_width=True)

    best_country = country_value.iloc[0]["Country"]
    best_rpc = country_value.iloc[0]["RevenuePerCustomer"]
    st.info(
        f"**{best_country}**는 고객 1인당 매출이 **${best_rpc:,.2f}**로 높게 나타납니다. "
        f"고객 수 확대보다 고가치 고객 확보 전략이 효과적인 시장일 수 있습니다."
    )

    # 5. 영업사원 생산성
    st.subheader("5️⃣ 영업 운영: 영업사원별 고객당 매출 생산성")
    rep_perf = df_inv[df_inv["SalesRep"].notna()].groupby("SalesRep").agg(
        Revenue=("Total", "sum"),
        Customers=("CustomerId", "nunique"),
        Orders=("InvoiceId", "count"),
    ).reset_index()

    rep_perf["RevenuePerCustomer"] = rep_perf["Revenue"] / rep_perf["Customers"]

    fig_rep = px.bar(
        rep_perf.sort_values("RevenuePerCustomer"),
        x="RevenuePerCustomer",
        y="SalesRep",
        orientation="h",
        text=rep_perf.sort_values("RevenuePerCustomer")["RevenuePerCustomer"].apply(lambda v: f"${v:,.2f}"),
        color="RevenuePerCustomer",
        color_continuous_scale="Sunset",
    )
    fig_rep.update_traces(textposition="outside")
    fig_rep.update_layout(
        xaxis_title="고객당 매출 ($)",
        yaxis_title="영업사원",
        coloraxis_showscale=False,
    )
    st.plotly_chart(style_plotly(fig_rep, 400), use_container_width=True)

    best_rep = rep_perf.sort_values("RevenuePerCustomer", ascending=False).iloc[0]["SalesRep"]
    st.info(
        f"영업사원별 고객당 매출 생산성 차이가 존재합니다. "
        f"특히 **{best_rep}**의 운영 방식을 우수 사례로 표준화할 필요가 있습니다."
    )

    st.markdown("---")
    st.subheader("📌 종합 요약")
    summary_df = pd.DataFrame({
        "인사이트": [
            "국가별 매출 집중도",
            "고객 세그먼트별 매출 기여",
            "장르별 판매량 대비 수익성",
            "국가별 고객당 매출",
            "영업사원별 생산성",
        ],
        "시사점": [
            "핵심 국가 유지와 신규 시장 발굴 병행",
            "VIP 고객 유지 및 전환 전략 강화",
            "고수익 장르 중심 상품 포트폴리오 최적화",
            "고객 수보다 고객 가치 중심의 국가 전략 필요",
            "우수 영업사원 운영방식 내재화 필요",
        ]
    })
    st.dataframe(summary_df, use_container_width=True, hide_index=True)


# ============================================================
# 페이지 6: 고객 조회
# ============================================================
def page_customer_lookup(df_customers, df_inv):
    st.title("🔎 고객 정보 조회")
    st.caption("customers 테이블의 주요 컬럼을 조회하고 특정 고객의 상세정보를 확인합니다.")

    if df_customers.empty:
        st.warning("고객 데이터가 없습니다.")
        return

    lookup_df = df_customers.copy()
    lookup_df["CustomerName"] = lookup_df["FirstName"].fillna("") + " " + lookup_df["LastName"].fillna("")

    search_keyword = st.text_input(
        "🔍 고객 조회",
        placeholder="고객명, 이메일, 국가, 도시로 검색하세요"
    )

    if search_keyword:
        mask = (
            lookup_df["CustomerName"].str.contains(search_keyword, case=False, na=False) |
            lookup_df["Email"].fillna("").str.contains(search_keyword, case=False, na=False) |
            lookup_df["Country"].fillna("").str.contains(search_keyword, case=False, na=False) |
            lookup_df["City"].fillna("").str.contains(search_keyword, case=False, na=False)
        )
        lookup_df = lookup_df[mask]

    st.write(f"조회 결과: {len(lookup_df)}건")
    st.dataframe(
        lookup_df[
            ["CustomerId", "FirstName", "LastName", "Email", "Country", "City", "Phone", "SupportRepId"]
        ],
        use_container_width=True,
        height=320,
        hide_index=True,
    )

    if lookup_df.empty:
        return

    option_map = {
        f"{row.CustomerId} | {row.CustomerName} | {row.Email if pd.notna(row.Email) else ''}": row.CustomerId
        for row in lookup_df.itertuples()
    }

    selected_label = st.selectbox("상세 조회할 고객 선택", list(option_map.keys()))
    selected_customer_id = option_map[selected_label]
    selected_customer = df_customers[df_customers["CustomerId"] == selected_customer_id].iloc[0]

    st.markdown("---")
    col1, col2 = st.columns(2)

    with col1:
        st.subheader("기본 정보")
        st.write(f"**CustomerId**: {selected_customer['CustomerId']}")
        st.write(f"**이름**: {selected_customer['FirstName']} {selected_customer['LastName']}")
        st.write(f"**이메일**: {selected_customer['Email']}")
        st.write(f"**회사**: {selected_customer['Company']}")
        st.write(f"**담당 직원 ID**: {selected_customer['SupportRepId']}")

    with col2:
        st.subheader("연락처 / 주소")
        st.write(f"**전화번호**: {selected_customer['Phone']}")
        st.write(f"**팩스**: {selected_customer['Fax']}")
        st.write(f"**국가**: {selected_customer['Country']}")
        st.write(f"**도시**: {selected_customer['City']}")
        st.write(f"**주소**: {selected_customer['Address']}")

    customer_orders = df_inv[df_inv["CustomerId"] == selected_customer_id].copy()

    st.subheader("구매 이력 요약")
    if customer_orders.empty:
        st.info("이 고객의 주문 이력이 없습니다.")
    else:
        col_a, col_b, col_c = st.columns(3)
        col_a.metric("총 주문수", f"{len(customer_orders):,}")
        col_b.metric("총 구매액", format_currency(customer_orders['Total'].sum()))
        col_c.metric("평균 주문액", format_currency(customer_orders['Total'].mean()))

        hist = customer_orders[["InvoiceDate", "Total", "Country", "City"]].sort_values("InvoiceDate", ascending=False)
        st.dataframe(hist, use_container_width=True, height=260, hide_index=True)


# ============================================================
# 페이지 7: 고객 수정 / 추가
# ============================================================
def page_customer_manage(df_customers, df_employees):
    st.title("🛠 고객 정보 수정 / 추가")
    st.caption("기존 고객 정보 업데이트와 신규 고객 추가를 수행합니다.")

    tabs = st.tabs(["기존 고객 수정", "신규 고객 추가"])

    # 기존 고객 수정
    with tabs[0]:
        customers_df = df_customers.copy()
        customers_df["CustomerName"] = customers_df["FirstName"].fillna("") + " " + customers_df["LastName"].fillna("")

        search_keyword = st.text_input(
            "🔍 고객 조회",
            placeholder="고객명, 이메일, 국가로 검색하세요",
            key="update_search"
        )

        filtered_df = customers_df.copy()
        if search_keyword:
            mask = (
                filtered_df["CustomerName"].str.contains(search_keyword, case=False, na=False) |
                filtered_df["Email"].fillna("").str.contains(search_keyword, case=False, na=False) |
                filtered_df["Country"].fillna("").str.contains(search_keyword, case=False, na=False)
            )
            filtered_df = filtered_df[mask]

        st.write(f"조회 결과: {len(filtered_df)}건")
        st.dataframe(
            filtered_df[["CustomerId", "CustomerName", "Email", "Country", "City"]],
            use_container_width=True,
            hide_index=True,
            height=250
        )

        if filtered_df.empty:
            st.warning("검색 결과가 없습니다.")
        else:
            option_map = {
                f"{row.CustomerId} | {row.CustomerName} | {row.Email if pd.notna(row.Email) else ''}": row.CustomerId
                for row in filtered_df.itertuples()
            }

            selected_label = st.selectbox(
                "수정할 고객 선택",
                options=list(option_map.keys()),
                key="customer_update_select"
            )

            selected_customer_id = option_map[selected_label]
            selected_customer = filtered_df[filtered_df["CustomerId"] == selected_customer_id].iloc[0]

            rep_options = {
                f"{row.EmployeeId} | {row.EmployeeName}": row.EmployeeId
                for row in df_employees.itertuples()
            }

            current_rep_label = None
            for label, rep_id in rep_options.items():
                if rep_id == selected_customer["SupportRepId"]:
                    current_rep_label = label
                    break

            st.markdown("---")

            with st.form("update_customer_form"):
                col1, col2 = st.columns(2)

                with col1:
                    first_name = st.text_input("First Name", value=selected_customer["FirstName"] if pd.notna(selected_customer["FirstName"]) else "")
                    company = st.text_input("Company", value=selected_customer["Company"] if pd.notna(selected_customer["Company"]) else "")
                    address = st.text_input("Address", value=selected_customer["Address"] if pd.notna(selected_customer["Address"]) else "")
                    state = st.text_input("State", value=selected_customer["State"] if pd.notna(selected_customer["State"]) else "")
                    postal_code = st.text_input("Postal Code", value=selected_customer["PostalCode"] if pd.notna(selected_customer["PostalCode"]) else "")
                    fax = st.text_input("Fax", value=selected_customer["Fax"] if pd.notna(selected_customer["Fax"]) else "")

                with col2:
                    last_name = st.text_input("Last Name", value=selected_customer["LastName"] if pd.notna(selected_customer["LastName"]) else "")
                    email = st.text_input("Email", value=selected_customer["Email"] if pd.notna(selected_customer["Email"]) else "")
                    city = st.text_input("City", value=selected_customer["City"] if pd.notna(selected_customer["City"]) else "")
                    country = st.text_input("Country", value=selected_customer["Country"] if pd.notna(selected_customer["Country"]) else "")
                    phone = st.text_input("Phone", value=selected_customer["Phone"] if pd.notna(selected_customer["Phone"]) else "")
                    support_rep_label = st.selectbox(
                        "SupportRep",
                        options=list(rep_options.keys()),
                        index=list(rep_options.keys()).index(current_rep_label) if current_rep_label in rep_options else 0
                    )

                submitted = st.form_submit_button("💾 고객 정보 수정")

                if submitted:
                    if not first_name.strip() or not last_name.strip() or not email.strip():
                        st.error("First Name, Last Name, Email은 필수입니다.")
                    elif not is_valid_email(email.strip()):
                        st.error("이메일 형식이 올바르지 않습니다.")
                    else:
                        conn = get_connection()
                        try:
                            conn.execute(
                                """
                                UPDATE customers
                                SET FirstName = ?, LastName = ?, Company = ?, Address = ?, City = ?,
                                    State = ?, Country = ?, PostalCode = ?, Phone = ?, Fax = ?,
                                    Email = ?, SupportRepId = ?
                                WHERE CustomerId = ?
                                """,
                                (
                                    first_name.strip(),
                                    last_name.strip(),
                                    company.strip() if company else None,
                                    address.strip() if address else None,
                                    city.strip() if city else None,
                                    state.strip() if state else None,
                                    country.strip() if country else None,
                                    postal_code.strip() if postal_code else None,
                                    phone.strip() if phone else None,
                                    fax.strip() if fax else None,
                                    email.strip(),
                                    rep_options[support_rep_label],
                                    selected_customer_id,
                                ),
                            )
                            conn.commit()
                            st.success("고객 정보가 성공적으로 수정되었습니다.")
                            st.cache_data.clear()
                            st.rerun()
                        finally:
                            conn.close()

    # 신규 고객 추가
    with tabs[1]:
        rep_options = {
            f"{row.EmployeeId} | {row.EmployeeName}": row.EmployeeId
            for row in df_employees.itertuples()
        }

        with st.form("add_customer_form"):
            col1, col2 = st.columns(2)

            with col1:
                new_first_name = st.text_input("First Name*", key="new_first_name")
                new_company = st.text_input("Company", key="new_company")
                new_address = st.text_input("Address", key="new_address")
                new_state = st.text_input("State", key="new_state")
                new_postal_code = st.text_input("Postal Code", key="new_postal_code")
                new_fax = st.text_input("Fax", key="new_fax")

            with col2:
                new_last_name = st.text_input("Last Name*", key="new_last_name")
                new_email = st.text_input("Email*", key="new_email")
                new_city = st.text_input("City", key="new_city")
                new_country = st.text_input("Country", value="South Korea", key="new_country")
                new_phone = st.text_input("Phone", key="new_phone")
                new_support_rep_label = st.selectbox("SupportRep", list(rep_options.keys()), key="new_rep")

            add_submitted = st.form_submit_button("➕ 신규 고객 등록")

            if add_submitted:
                if not new_first_name.strip() or not new_last_name.strip() or not new_email.strip():
                    st.error("First Name, Last Name, Email은 필수입니다.")
                elif not is_valid_email(new_email.strip()):
                    st.error("이메일 형식이 올바르지 않습니다.")
                else:
                    existing_email = df_customers["Email"].fillna("").str.lower().eq(new_email.strip().lower()).any()
                    if existing_email:
                        st.error("이미 존재하는 이메일입니다.")
                    else:
                        conn = get_connection()
                        try:
                            cur = conn.cursor()
                            next_id = cur.execute("SELECT COALESCE(MAX(CustomerId), 0) + 1 FROM customers").fetchone()[0]

                            cur.execute(
                                """
                                INSERT INTO customers (
                                    CustomerId, FirstName, LastName, Company, Address, City, State,
                                    Country, PostalCode, Phone, Fax, Email, SupportRepId
                                )
                                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                                """,
                                (
                                    next_id,
                                    new_first_name.strip(),
                                    new_last_name.strip(),
                                    new_company.strip() if new_company else None,
                                    new_address.strip() if new_address else None,
                                    new_city.strip() if new_city else None,
                                    new_state.strip() if new_state else None,
                                    new_country.strip() if new_country else None,
                                    new_postal_code.strip() if new_postal_code else None,
                                    new_phone.strip() if new_phone else None,
                                    new_fax.strip() if new_fax else None,
                                    new_email.strip(),
                                    rep_options[new_support_rep_label],
                                ),
                            )
                            conn.commit()
                            st.success(f"신규 고객이 등록되었습니다. CustomerId = {next_id}")
                            st.cache_data.clear()
                            st.rerun()
                        finally:
                            conn.close()


# ============================================================
# 메인
# ============================================================
def main():
    st.sidebar.title("🎵 Chinook Analytics")
    st.sidebar.caption("음악 스토어 경영분석 대시보드")
    st.sidebar.markdown("---")

    data = load_data()
    if data is None:
        st.error("DB 파일을 찾을 수 없습니다. app.py와 같은 폴더에 chinook.db를 두세요.")
        st.stop()

    df_inv_full = data["invoices"]
    df_items_full = data["items"]
    df_customers = data["customers"]
    df_employees = data["employees"]

    page = st.sidebar.radio(
        "📑 페이지 선택",
        [
            "📊 매출 Overview",
            "🌍 고객 & 지역",
            "🎵 장르 & 상품",
            "👤 영업사원 성과",
            "💡 비즈니스 인사이트",
            "🔎 고객 정보 조회",
            "🛠 고객 수정 / 추가",
        ],
    )

    st.sidebar.markdown("---")
    st.sidebar.subheader("🔍 공통 필터")

    min_year = int(df_inv_full["Year"].min())
    max_year = int(df_inv_full["Year"].max())
    year_range = st.sidebar.slider(
        "연도 범위",
        min_value=min_year,
        max_value=max_year,
        value=(min_year, max_year),
        step=1,
    )

    all_countries = sorted(df_inv_full["Country"].dropna().unique().tolist())
    countries = st.sidebar.multiselect(
        "국가 선택 (전체 = 비워두기)",
        options=all_countries,
        default=[],
    )

    df_inv_filtered = apply_filters(df_inv_full, year_range, countries)
    df_items_filtered = apply_filters(df_items_full, year_range, countries)

    st.sidebar.markdown("---")
    st.sidebar.markdown(
        f"""
**현재 선택**
- 기간: {year_range[0]} ~ {year_range[1]}
- 국가: {"전체" if not countries else ", ".join(countries[:3]) + (" ..." if len(countries) > 3 else "")}
- 주문수: {len(df_inv_filtered):,}건
- 매출: {format_currency(df_inv_filtered["Total"].sum())}
"""
    )

    if page == "📊 매출 Overview":
        page_overview(df_inv_filtered, df_inv_full)
    elif page == "🌍 고객 & 지역":
        page_customers(df_inv_filtered)
    elif page == "🎵 장르 & 상품":
        page_genres(df_items_filtered)
    elif page == "👤 영업사원 성과":
        page_sales_rep(df_inv_filtered)
    elif page == "💡 비즈니스 인사이트":
        page_business_insights(df_inv_filtered, df_items_filtered)
    elif page == "🔎 고객 정보 조회":
        page_customer_lookup(df_customers, df_inv_full)
    elif page == "🛠 고객 수정 / 추가":
        page_customer_manage(df_customers, df_employees)

    st.markdown("---")
    st.caption("📚 Chinook Sample Database | Built with Streamlit + Plotly")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        st.error(f"⚠️ 오류가 발생했습니다: {e}")