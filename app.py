
import streamlit as st
import pandas as pd
import plotly.express as px
import jdatetime
import re
from datetime import datetime, date, time, timedelta

# ==================================================
# 1. تنظیمات اولیه
# ==================================================

st.set_page_config(
    page_title="داشبورد مدیریت کلاس‌های مجازی",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ==================================================
# 2. تنظیمات ظاهری
# ==================================================

st.markdown("""
<style>
.stApp {
    background-color: #F2F5F9;
    direction: rtl;
}

html, body, [class*="st-"] {
    font-family: Tahoma, sans-serif;
}

h1, h2, h3, h4, p, label,
[data-testid="stMarkdownContainer"] {
    direction: rtl;
    text-align: right;
}

h1 {
    color: #183B63;
    font-weight: bold;
}

[data-testid="stSidebar"] {
    background: #EAF0F6;
    border-left: 1px solid #D6E0EA;
}

[data-testid="stSidebar"] > div:first-child {
    padding: 1.5rem 1rem;
}

[data-testid="stSidebar"] h1,
[data-testid="stSidebar"] h2,
[data-testid="stSidebar"] h3 {
    color: #183B63;
    font-weight: 700;
}

.filter-heading {
    background: #183B63;
    color: white;
    padding: 14px 15px;
    border-radius: 9px;
    font-size: 15px;
    font-weight: bold;
    text-align: right;
    margin: 12px 0 18px 0;
}

[data-testid="stSidebar"] label {
    color: #263D56 !important;
    font-size: 13px !important;
    font-weight: 600 !important;
}

[data-testid="stSidebar"] [data-baseweb="select"] > div {
    background-color: #FFFFFF;
    border: 1px solid #CBD6E2;
    border-radius: 8px;
    min-height: 42px;
}

[data-testid="stSidebar"] [data-testid="stWidgetLabel"] {
    margin-bottom: 6px;
}

[data-testid="stSidebar"] [data-baseweb="slider"] {
    padding: 10px 5px;
}

[data-testid="stSidebar"] button {
    border-radius: 8px;
    font-weight: 600;
}

[data-testid="stSidebar"] hr {
    border-color: #D3DDE7;
    margin: 20px 0;
}

.kpi {
    background: #FFFFFF;
    padding: 22px;
    border-radius: 12px;
    border-right: 5px solid #2475B9;
    box-shadow: 0 2px 8px rgba(0,0,0,0.06);
    min-height: 95px;
}

.kpi-title {
    color: #53657A;
    font-size: 14px;
    margin-bottom: 10px;
}

.kpi-value {
    color: #183B63;
    font-size: 27px;
    font-weight: bold;
}

[data-testid="stDataFrame"] {
    direction: rtl;
}
</style>
""", unsafe_allow_html=True)


# ==================================================
# 3. تنظیمات عمومی
# ==================================================

STATUS_COLORS = {
    "برگزار شده": "#2475B9",
    "لغو شده": "#D9534F"
}

WEEKDAYS = [
    "شنبه",
    "یکشنبه",
    "دوشنبه",
    "سه‌شنبه",
    "چهارشنبه",
    "پنجشنبه",
    "جمعه"
]

HOURS = list(range(7, 24))


# ==================================================
# 4. توابع کمکی
# ==================================================

def gregorian_to_jalali(value):

    if pd.isna(value):
        return ""

    if isinstance(value, pd.Timestamp):
        value = value.date()

    return jdatetime.date.fromgregorian(
        date=value
    ).strftime("%Y/%m/%d")


def normalize_digits(value):

    if pd.isna(value):
        return ""

    value = str(value)

    persian_digits = "۰۱۲۳۴۵۶۷۸۹"
    arabic_digits = "٠١٢٣٤٥٦٧٨٩"

    for i in range(10):
        value = value.replace(persian_digits[i], str(i))
        value = value.replace(arabic_digits[i], str(i))

    return value.replace("٫", ".")


def extract_start_hour(value):

    if pd.isna(value):
        return None

    # زمان‌هایی که اکسل به شکل عددی ذخیره کرده است
    if isinstance(value, (int, float)):
        if 0 <= value < 1:
            return int(value * 24)

        if 0 <= value < 24:
            return int(value)

        return None

    # زمان‌هایی که به شکل datetime یا time هستند
    if isinstance(value, (datetime, time)):
        return value.hour

    value = normalize_digits(value).strip()

    match = re.search(
        r"(\d{1,2})\s*:\s*(\d{1,2})",
        value
    )

    if match:
        hour = int(match.group(1))

        if 0 <= hour <= 23:
            return hour

    return None


def duration_to_minutes(value):

    if pd.isna(value):
        return None

    # مقادیر عددی اکسل
    if isinstance(value, (int, float)):
        if 0 <= value <= 1:
            return value * 24 * 60

        return float(value)

    if isinstance(value, timedelta):
        return value.total_seconds() / 60

    value = normalize_digits(value).strip()
    value = value.replace("\u200c", " ")

    if not value:
        return None

    # قالب‌هایی مانند 90 دقیقه یا 1 ساعت و 30 دقیقه
    hour_match = re.search(
        r"(\d+(?:\.\d+)?)\s*ساعت",
        value
    )

    minute_match = re.search(
        r"(\d+(?:\.\d+)?)\s*دقیقه",
        value
    )

    second_match = re.search(
        r"(\d+(?:\.\d+)?)\s*ثانیه",
        value
    )

    if hour_match or minute_match or second_match:

        hours = float(hour_match.group(1)) if hour_match else 0
        minutes = float(minute_match.group(1)) if minute_match else 0
        seconds = float(second_match.group(1)) if second_match else 0

        return hours * 60 + minutes + seconds / 60

    # قالب HH:MM یا HH:MM:SS
    match = re.match(
        r"^(\d+):(\d{1,2})(?::(\d{1,2}))?$",
        value
    )

    if match:
        hours = int(match.group(1))
        minutes = int(match.group(2))
        seconds = int(match.group(3) or 0)

        return hours * 60 + minutes + seconds / 60

    # عدد ساده
    try:
        return float(value)
    except ValueError:
        return None
def format_minutes(value):

    if pd.isna(value):
        return "-"

    total_minutes = int(round(value))

    hours = total_minutes // 60
    minutes = total_minutes % 60

    return f"{hours:,} ساعت و {minutes:02d} دقیقه"
def make_kpi(title, value):

    st.markdown(
        f"""
        <div class="kpi">
            <div class="kpi-title">{title}</div>
            <div class="kpi-value">{value}</div>
        </div>
        """,
        unsafe_allow_html=True
    )


# ==================================================
# 5. بارگذاری داده‌ها
# ==================================================

@st.cache_data
def load_data():

    df = pd.read_excel("course_reports.xlsx")

    # حذف اطلاعات حساس
    df = df.drop(
        columns=["professor_national_code"],
        errors="ignore"
    )

    # آماده‌سازی تاریخ
    df["_date_gregorian"] = pd.to_datetime(
        df["jalali_date"],
        errors="coerce"
    ).dt.normalize()

    # استخراج ساعت شروع
    df["_start_hour"] = df["ساعت شروع"].apply(
        extract_start_hour
    )

    # تبدیل مدت برگزارشده به دقیقه
    if "مدت برگزارشده" in df.columns:
        df["_duration_minutes"] = df["مدت برگزارشده"].apply(
            duration_to_minutes
        )
    else:
        df["_duration_minutes"] = None

    # فقط دو وضعیت معتبر
    df = df[
        df["status"].isin(
            ["برگزار شده", "لغو شده"]
        )
    ].copy()

    # حذف کلاس‌های قبل از ساعت ۷ صبح
    # ساعات نامشخص در این مرحله حذف نمی‌شوند
    df = df[
        df["_start_hour"].isna() |
        (df["_start_hour"] >= 7)
    ].copy()

    return df


try:
    df = load_data()

except Exception as error:
    st.error(f"خطا در بارگذاری فایل اطلاعات: {error}")
    st.stop()


if df.empty:
    st.warning("اطلاعات معتبری برای نمایش وجود ندارد.")
    st.stop()


# ==================================================
# 6. عنوان داشبورد
# ==================================================

st.title("داشبورد مدیریت کلاس‌های مجازی")

st.caption(
    "سامانه تحلیل و پایش عملکرد کلاس‌های آموزشی"
)

st.divider()


# ==================================================
# 7. پنل مدیریت و صفحات
# ==================================================

st.sidebar.markdown(
    '<div class="filter-heading">پنل مدیریت</div>',
    unsafe_allow_html=True
)

page = st.sidebar.radio(
    "صفحات داشبورد",
    [
        "نمای کلی مدیریت",
        "تحلیل استادان",
        "تحلیل مدت زمان برگزاری",
        "تحلیل زمانی و Heatmap"
    ]
)

st.sidebar.divider()


# ==================================================
# 8. فیلترهای مدیریتی
# ==================================================

st.sidebar.subheader("فیلترهای گزارش")


def reset_filters():

    st.session_state["prof_filter"] = "همه استادان"
    st.session_state["status_filter"] = "همه وضعیت‌ها"

    st.session_state.pop("date_filter", None)


professors = sorted(
    df["professor_name"]
    .dropna()
    .unique()
    .tolist()
)

selected_professor = st.sidebar.selectbox(
    "نام استاد",
    options=["همه استادان"] + professors,
    key="prof_filter"
)


statuses = [
    "همه وضعیت‌ها",
    "برگزار شده",
    "لغو شده"
]

selected_status = st.sidebar.selectbox(
    "وضعیت کلاس",
    options=statuses,
    key="status_filter"
)


dates = sorted(
    df["_date_gregorian"]
    .dropna()
    .dt.date
    .unique()
    .tolist()
)

if dates:

    selected_dates = st.sidebar.select_slider(
        "بازه زمانی گزارش",
        options=dates,
        value=(dates[0], dates[-1]),
        format_func=gregorian_to_jalali,
        key="date_filter"
    )

    st.sidebar.caption(
        f"از {gregorian_to_jalali(selected_dates[0])} "
        f"تا {gregorian_to_jalali(selected_dates[1])}"
    )

else:
    selected_dates = None


st.sidebar.divider()

st.sidebar.button(
    "↺ بازنشانی فیلترها",
    on_click=reset_filters,
    use_container_width=True
)


# ==================================================
# 9. اعمال فیلترها
# ==================================================

filtered_df = df.copy()

if selected_professor != "همه استادان":

    filtered_df = filtered_df[
        filtered_df["professor_name"] == selected_professor
    ]

if selected_status != "همه وضعیت‌ها":

    filtered_df = filtered_df[
        filtered_df["status"] == selected_status
    ]

if selected_dates is not None:

    filtered_df = filtered_df[
        filtered_df["_date_gregorian"].dt.date.between(
            selected_dates[0],
            selected_dates[1]
        )
    ]


# ==================================================
# 10. محاسبه شاخص‌های کلیدی
# ==================================================

total_classes = len(filtered_df)

held_classes = (
    filtered_df["status"] == "برگزار شده"
).sum()

cancelled_classes = (
    filtered_df["status"] == "لغو شده"
).sum()

holding_percentage = (
    held_classes / total_classes * 100
    if total_classes > 0 else 0
)

cancellation_percentage = (
    cancelled_classes / total_classes * 100
    if total_classes > 0 else 0
)


# ==================================================
# 11. صفحه نمای کلی مدیریت
# ==================================================

if page == "نمای کلی مدیریت":

    st.subheader("نمای کلی عملکرد کلاس‌ها")

    col1, col2, col3, col4 = st.columns(4)

    with col1:
        make_kpi("کل کلاس‌ها", f"{total_classes:,}")

    with col2:
        make_kpi("کلاس‌های برگزارشده", f"{held_classes:,}")

    with col3:
        make_kpi("کلاس‌های لغوشده", f"{cancelled_classes:,}")

    with col4:
        make_kpi("درصد برگزاری", f"{holding_percentage:.2f}%")

    st.write("")

    if filtered_df.empty:

        st.warning("اطلاعاتی برای نمایش وجود ندارد.")

    else:

        st.subheader("توزیع وضعیت کلاس‌ها")

        status_data = (
            filtered_df["status"]
            .value_counts()
            .rename_axis("وضعیت")
            .reset_index(name="تعداد")
        )

        fig_status = px.pie(
            status_data,
            names="وضعیت",
            values="تعداد",
            hole=0.45,
            title="نسبت کلاس‌های برگزارشده و لغوشده",
            color="وضعیت",
            color_discrete_map=STATUS_COLORS
        )

        fig_status.update_traces(
            textinfo="label+percent",
            textposition="inside"
        )

        fig_status.update_layout(
            font=dict(family="Tahoma")
        )

        st.plotly_chart(
            fig_status,
            use_container_width=True
        )

        st.subheader("اطلاعات کلاس‌ها")

        display_df = filtered_df.drop(
            columns=[
                "_date_gregorian",
                "_start_hour",
                "_duration_minutes"
            ],
            errors="ignore"
        ).copy()

        display_df["jalali_date"] = pd.to_datetime(
            display_df["jalali_date"],
            errors="coerce"
        ).apply(gregorian_to_jalali)

        st.dataframe(
            display_df,
            use_container_width=True,
            hide_index=True
        )


# ==================================================
# 12. صفحه تحلیل استادان
# ==================================================

elif page == "تحلیل استادان":

    st.subheader("تحلیل عملکرد استادان")

    if filtered_df.empty:

        st.warning("اطلاعاتی برای نمایش وجود ندارد.")

    else:

        professor_data = (
            filtered_df
            .dropna(subset=["professor_name"])
            .groupby("professor_name")
            .agg(
                کل_کلاس=("status", "size"),
                برگزارشده=(
                    "status",
                    lambda x: (x == "برگزار شده").sum()
                ),
                لغوشده=(
                    "status",
                    lambda x: (x == "لغو شده").sum()
                )
            )
            .reset_index()
        )

        professor_data["درصد برگزاری"] = (
            professor_data["برگزارشده"] /
            professor_data["کل_کلاس"] * 100
        )

        professor_data["نرخ لغو"] = (
            professor_data["لغوشده"] /
            professor_data["کل_کلاس"] * 100
        )

        professor_data = professor_data.sort_values(
            "درصد برگزاری",
            ascending=False
        )

        st.subheader("۱۵ استاد با بیشترین تعداد کلاس")

        top_professors = (
            professor_data
            .nlargest(15, "کل_کلاس")
            .sort_values("کل_کلاس", ascending=True)
        )

        fig_professor = px.bar(
            top_professors,
            x="کل_کلاس",
            y="professor_name",
            orientation="h",
            title="تعداد کلاس‌های استادان",
            labels={
                "کل_کلاس": "تعداد کلاس",
                "professor_name": "نام استاد"
            },
            color="کل_کلاس",
            color_continuous_scale="Blues"
        )

        fig_professor.update_layout(
            font=dict(family="Tahoma"),
            yaxis_title="نام استاد",
            xaxis_title="تعداد کلاس"
        )

        st.plotly_chart(
            fig_professor,
            use_container_width=True
        )

        st.subheader("۱۵ استاد برتر از نظر درصد برگزاری")

        percentage_data = professor_data.head(15)

        fig_percentage = px.bar(
            percentage_data,
            x="professor_name",
            y="درصد برگزاری",
            title="درصد برگزاری کلاس‌ها به تفکیک استاد",
            labels={
                "professor_name": "نام استاد",
                "درصد برگزاری": "درصد برگزاری"
            },
            color="درصد برگزاری",
            color_continuous_scale="Teal"
        )

        fig_percentage.update_layout(
            font=dict(family="Tahoma"),
            xaxis_title="نام استاد",
            yaxis_title="درصد برگزاری",
            xaxis_tickangle=-45
        )

        st.plotly_chart(
            fig_percentage,
            use_container_width=True
        )

        st.subheader("جدول رتبه‌بندی استادان")

        professor_table = professor_data.rename(
            columns={
                "professor_name": "نام استاد",
                "کل_کلاس": "کل کلاس‌ها",
                "برگزارشده": "کلاس برگزارشده",
                "لغوشده": "کلاس لغوشده"
            }
        ).copy()

        professor_table["درصد برگزاری"] = (
            professor_table["درصد برگزاری"].round(2)
        )

        professor_table["نرخ لغو"] = (
            professor_table["نرخ لغو"].round(2)
        )

        st.dataframe(
            professor_table,
            use_container_width=True,
            hide_index=True
        )


# ==================================================
# 13. صفحه تحلیل مدت زمان برگزاری
# ==================================================

elif page == "تحلیل مدت زمان برگزاری":

    st.subheader("تحلیل مدت زمان برگزاری کلاس‌ها")

    duration_df = filtered_df[
        (filtered_df["status"] == "برگزار شده") &
        (filtered_df["_duration_minutes"].notna()) &
        (filtered_df["_duration_minutes"] > 0)
    ].copy()

    if duration_df.empty:

        st.warning(
            "اطلاعات معتبری برای تحلیل مدت زمان برگزاری وجود ندارد. "
            "ستون «مدت برگزارشده» را بررسی کنید."
        )

    else:

        average_duration = duration_df[
            "_duration_minutes"
        ].mean()

        total_duration = duration_df[
            "_duration_minutes"
        ].sum()

        max_duration = duration_df[
            "_duration_minutes"
        ].max()

        col1, col2, col3 = st.columns(3)

        with col1:
            make_kpi(
                "میانگین مدت هر کلاس",
                format_minutes(average_duration)
            )

        with col2:
            make_kpi(
                "مجموع ساعات برگزاری",
                format_minutes(total_duration)
            )

        with col3:
            make_kpi(
                "بیشترین مدت کلاس",
                format_minutes(max_duration)
            )

        st.write("")

        # میانگین مدت کلاس به تفکیک استاد

        st.subheader("میانگین مدت کلاس به تفکیک استاد")

        professor_duration = (
            duration_df
            .dropna(subset=["professor_name"])
            .groupby("professor_name")
            .agg(
                میانگین_مدت=("_duration_minutes", "mean"),
                تعداد_کلاس=("_duration_minutes", "count")
            )
            .reset_index()
            .sort_values("میانگین_مدت", ascending=False)
        )

        top_duration = professor_duration.head(15)

        fig_duration_prof = px.bar(
            top_duration.sort_values(
                "میانگین_مدت",
                ascending=True
            ),
            x="میانگین_مدت",
            y="professor_name",
            orientation="h",
            title="۱۵ استاد با بیشترین میانگین مدت کلاس",
            labels={
                "میانگین_مدت": "میانگین مدت (دقیقه)",
                "professor_name": "نام استاد"
            },
            color="میانگین_مدت",
            color_continuous_scale="Blues"
        )

        fig_duration_prof.update_layout(
            font=dict(family="Tahoma"),
            xaxis_title="میانگین مدت (دقیقه)",
            yaxis_title="نام استاد"
        )

        st.plotly_chart(
            fig_duration_prof,
            use_container_width=True
        )

        # توزیع مدت کلاس‌ها

        st.subheader("توزیع مدت زمان کلاس‌ها")

        fig_duration_hist = px.histogram(
            duration_df,
            x="_duration_minutes",
            nbins=20,
            title="توزیع مدت زمان کلاس‌های برگزارشده",
            labels={
                "_duration_minutes": "مدت کلاس (دقیقه)",
                "count": "تعداد کلاس"
            },
            color_discrete_sequence=["#2475B9"]
        )

        fig_duration_hist.update_layout(
            font=dict(family="Tahoma"),
            xaxis_title="مدت کلاس (دقیقه)",
            yaxis_title="تعداد کلاس"
        )

        st.plotly_chart(
            fig_duration_hist,
            use_container_width=True
        )

        # شناسایی کلاس‌های کوتاه و طولانی

        st.subheader("شناسایی کلاس‌های کوتاه و طولانی")

        col1, col2 = st.columns(2)

        with col1:
            short_limit = st.number_input(
                "حد آستانه کلاس کوتاه (دقیقه)",
                min_value=1,
                max_value=600,
                value=30,
                step=5
            )

        with col2:
            long_limit = st.number_input(
                "حد آستانه کلاس طولانی (دقیقه)",
                min_value=1,
                max_value=1000,
                value=120,
                step=5
            )

        if short_limit >= long_limit:

            st.warning(
                "حد آستانه کلاس کوتاه باید کمتر از حد آستانه کلاس طولانی باشد."
            )

        else:

            short_classes = duration_df[
                duration_df["_duration_minutes"] < short_limit
            ]

            long_classes = duration_df[
                duration_df["_duration_minutes"] > long_limit
            ]

            col1, col2 = st.columns(2)

            with col1:
                make_kpi(
                    "کلاس‌های کوتاه‌تر از حد تعیین‌شده",
                    f"{len(short_classes):,}"
                )

            with col2:
                make_kpi(
                    "کلاس‌های طولانی‌تر از حد تعیین‌شده",
                    f"{len(long_classes):,}"
                )

            st.write("")

            st.caption(
                "این آستانه‌ها برای شناسایی و بررسی مدیریتی هستند "
                "و به‌معنای غیرمجاز بودن مدت کلاس نیستند."
            )

            if not short_classes.empty:

                st.markdown("**فهرست کلاس‌های کوتاه**")

                short_display = short_classes[
                    [
                        "professor_name",
                        "درس",
                        "jalali_date",
                        "_duration_minutes"
                    ]
                ].copy()

                short_display["jalali_date"] = pd.to_datetime(
                    short_display["jalali_date"],
                    errors="coerce"
                ).apply(gregorian_to_jalali)

                short_display = short_display.rename(
                    columns={
                        "professor_name": "نام استاد",
                        "درس": "درس",
                        "jalali_date": "تاریخ",
                        "_duration_minutes": "مدت (دقیقه)"
                    }
                )

                st.dataframe(
                    short_display,
                    use_container_width=True,
                    hide_index=True
                )

            if not long_classes.empty:

                st.markdown("**فهرست کلاس‌های طولانی**")

                long_display = long_classes[
                    [
                        "professor_name",
                        "درس",
                        "jalali_date",
                        "_duration_minutes"
                    ]
                ].copy()

                long_display["jalali_date"] = pd.to_datetime(
                    long_display["jalali_date"],
                    errors="coerce"
                ).apply(gregorian_to_jalali)

                long_display = long_display.rename(
                    columns={
                        "professor_name": "نام استاد",
                        "درس": "درس",
                        "jalali_date": "تاریخ",
                        "_duration_minutes": "مدت (دقیقه)"
                    }
                )

                st.dataframe(
                    long_display,
                    use_container_width=True,
                    hide_index=True
                )

        # جدول میانگین مدت استادان

        st.subheader("جدول میانگین مدت برگزاری استادان")

        professor_duration["میانگین مدت (دقیقه)"] = (
            professor_duration["میانگین_مدت"].round(2)
        )

        professor_duration = professor_duration.rename(
            columns={
                "professor_name": "نام استاد",
                "تعداد_کلاس": "تعداد کلاس"
            }
        )

        st.dataframe(
            professor_duration[
                [
                    "نام استاد",
                    "تعداد کلاس",
                    "میانگین مدت (دقیقه)"
                ]
            ],
            use_container_width=True,
            hide_index=True
        )


# ==================================================
# 14. صفحه تحلیل زمانی و Heatmap
# ==================================================

elif page == "تحلیل زمانی و Heatmap":

    st.subheader("تحلیل زمانی برگزاری کلاس‌ها")

    if filtered_df.empty:

        st.warning("اطلاعاتی برای نمایش وجود ندارد.")

    else:

        # ------------------------------------------
        # روند روزانه کلاس‌ها
        # ------------------------------------------

        daily_data = (
            filtered_df
            .dropna(subset=["_date_gregorian"])
            .groupby("_date_gregorian")
            .size()
            .reset_index(name="تعداد کلاس")
            .sort_values("_date_gregorian")
        )

        daily_data["تاریخ شمسی"] = (
            daily_data["_date_gregorian"]
            .apply(gregorian_to_jalali)
        )

        st.subheader("روند برگزاری کلاس‌ها")

        if not daily_data.empty:

            fig_daily = px.line(
                daily_data,
                x="تاریخ شمسی",
                y="تعداد کلاس",
                markers=True,
                title="تعداد کلاس‌ها در روزهای مختلف",
                color_discrete_sequence=["#2475B9"],
                category_orders={
                    "تاریخ شمسی": daily_data["تاریخ شمسی"].tolist()
                }
            )

            fig_daily.update_layout(
                font=dict(family="Tahoma"),
                xaxis_title="تاریخ شمسی",
                yaxis_title="تعداد کلاس"
            )

            st.plotly_chart(
                fig_daily,
                use_container_width=True
            )

        # ------------------------------------------
        # توزیع روزهای هفته
        # ------------------------------------------

        st.subheader("توزیع کلاس‌ها در روزهای هفته")

        weekday_data = (
            filtered_df["day_name"]
            .dropna()
            .value_counts()
            .rename_axis("روز هفته")
            .reset_index(name="تعداد کلاس")
        )

        if not weekday_data.empty:

            fig_weekday = px.bar(
                weekday_data,
                x="روز هفته",
                y="تعداد کلاس",
                title="تعداد کلاس‌ها در روزهای هفته",
                color_discrete_sequence=["#2475B9"]
            )

            fig_weekday.update_layout(
                font=dict(family="Tahoma"),
                xaxis_title="روز هفته",
                yaxis_title="تعداد کلاس"
            )

            st.plotly_chart(
                fig_weekday,
                use_container_width=True
            )

        # ------------------------------------------
        # Heatmap
        # ------------------------------------------

        st.divider()

        st.subheader("نقشه حرارتی توزیع کلاس‌ها")

        heatmap_metric = st.selectbox(
            "شاخص مورد بررسی در Heatmap",
            [
                "تعداد کل کلاس‌ها",
                "تعداد کلاس‌های برگزارشده",
                "تعداد کلاس‌های لغوشده"
            ],
            key="heatmap_metric"
        )

        heatmap_df = filtered_df.dropna(
            subset=["_start_hour", "day_name"]
        ).copy()

        # فقط ساعات ۷ تا ۲۳
        heatmap_df = heatmap_df[
            heatmap_df["_start_hour"].between(7, 23)
        ].copy()

        if heatmap_metric == "تعداد کلاس‌های برگزارشده":

            heatmap_df = heatmap_df[
                heatmap_df["status"] == "برگزار شده"
            ]

        elif heatmap_metric == "تعداد کلاس‌های لغوشده":

            heatmap_df = heatmap_df[
                heatmap_df["status"] == "لغو شده"
            ]

        if heatmap_df.empty:

            st.info(
                "اطلاعات ساعت شروع یا روز هفته برای رسم Heatmap کافی نیست."
            )

        else:

            heatmap_data = (
                heatmap_df
                .groupby(["day_name", "_start_hour"])
                .size()
                .unstack(fill_value=0)
            )

            # فقط ساعات ۷ تا ۲۳؛ ساعات ۰ تا ۶ اصلاً ساخته نمی‌شوند
            heatmap_data = heatmap_data.reindex(
                index=WEEKDAYS,
                columns=HOURS,
                fill_value=0
            )

            fig_heatmap = px.imshow(
                heatmap_data,
                labels={
                    "x": "ساعت شروع",
                    "y": "روز هفته",
                    "color": "تعداد کلاس"
                },
                x=[f"{hour:02d}:00" for hour in HOURS],
                y=WEEKDAYS,
                text_auto=True,
                aspect="auto",
                color_continuous_scale="Blues"
            )

            fig_heatmap.update_layout(
                font=dict(family="Tahoma"),
                xaxis_title="ساعت شروع کلاس",
                yaxis_title="روز هفته",
                coloraxis_colorbar_title="تعداد",
                xaxis=dict(
                    tickmode="array",
                    tickvals=list(range(len(HOURS))),
                    ticktext=[f"{hour:02d}:00" for hour in HOURS]
                )
            )

            st.plotly_chart(
                fig_heatmap,
                use_container_width=True
            )

            st.caption(
                "در این نقشه حرارتی فقط ساعات ۰۷:۰۰ تا ۲۳:۰۰ نمایش داده می‌شوند."
            )


# ==================================================
# 15. پانوشت
# ==================================================

st.divider()

st.caption(
    "داشبورد مدیریت کلاس‌های مجازی | سامانه تحلیل اطلاعات آموزشی"
)
