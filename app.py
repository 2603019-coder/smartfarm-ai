
import io
import zipfile
from pathlib import Path

import pandas as pd
import streamlit as st
import plotly.express as px

# -----------------------------------------
# 기본 설정
# -----------------------------------------
st.set_page_config(
    page_title="AI 스마트팜 데이터 분석",
    page_icon="🌱",
    layout="wide"
)

DATA_DIR = Path(__file__).parent / "data"

REGION_FILES = {
    "전라북도": "전라북도.zip",
    "전라남도": "전라남도.zip",
    "경기도": "경기도.zip",
    "경상남도": "경상남도.zip",
    "부산광역시": "부산광역시.zip",
}

TOMATO_COLUMNS = [
    "시도", "시군구", "품목명", "수집일",
    "내부온도", "내부습도", "지습", "지온",
    "생장길이", "화방높이", "줄기직경",
    "엽수", "개화군", "착과군",
    "열매수", "최종화방차수"
]

NUMERIC_COLUMNS = [
    "내부온도", "내부습도", "지습", "지온",
    "생장길이", "화방높이", "줄기직경",
    "엽수", "개화군", "착과군",
    "열매수", "최종화방차수"
]


# -----------------------------------------
# ZIP 파일 안의 CSV 읽기
# -----------------------------------------
def read_csv_from_zip(zip_path):
    if not zip_path.exists():
        return []

    frames = []

    try:
        with zipfile.ZipFile(zip_path) as zf:
            for name in zf.namelist():

                if not name.lower().endswith(".csv"):
                    continue

                raw = zf.read(name)
                df = None

                for enc in (
                    "cp949",
                    "utf-8-sig",
                    "euc-kr",
                    "utf-8"
                ):
                    try:
                        df = pd.read_csv(
                            io.BytesIO(raw),
                            encoding=enc,
                            low_memory=False
                        )
                        break
                    except Exception:
                        continue

                if df is not None:
                    frames.append((name, df))

    except Exception as e:
        st.warning(
            f"{zip_path.name} 파일을 읽지 못했습니다: {e}"
        )

    return frames


# -----------------------------------------
# 토마토 데이터 불러오기
# -----------------------------------------
@st.cache_data(show_spinner=False)
def load_tomato_data():

    all_frames = []

    for region, filename in REGION_FILES.items():

        path = DATA_DIR / filename

        if not path.exists():
            continue

        for inner_name, df in read_csv_from_zip(path):

            df.columns = [
                str(c).strip()
                for c in df.columns
            ]

            if "품목명" in df.columns:
                df = df[
                    df["품목명"]
                    .astype(str)
                    .str.contains("토마토", na=False)
                ].copy()

            if not df.empty:
                df["데이터지역"] = region
                df["원본파일"] = inner_name
                all_frames.append(df)

    if not all_frames:
        return pd.DataFrame()

    data = pd.concat(
        all_frames,
        ignore_index=True,
        sort=False
    )

    for col in TOMATO_COLUMNS:
        if col not in data.columns:
            data[col] = pd.NA

    for col in NUMERIC_COLUMNS:
        data[col] = pd.to_numeric(
            data[col]
            .astype(str)
            .str.replace(",", "", regex=False),
            errors="coerce"
        )

    data["수집일"] = pd.to_datetime(
        data["수집일"],
        errors="coerce"
    )

    return data


# -----------------------------------------
# 화면 제목 및 작물 선택
# -----------------------------------------
st.title("🌱 AI 스마트팜 데이터 분석 시스템")

st.caption(
    "실제 농가 관측자료를 이용해 작물의 환경과 생육 상태를 분석합니다."
)

with st.sidebar:

    st.header("분석 조건")

    crop = st.selectbox(
        "작물 선택",
        ["토마토", "딸기", "파프리카", "상추", "블루베리"]
    )

    stage = st.selectbox(
        "생육 단계 선택",
        ["초기 생육", "성장기", "개화기", "수확기"]
    )

    st.caption(
        "현재 토마토 지역별 농가 데이터가 연결되어 있습니다. "
        "생육 단계별 구분 데이터가 확인되지 않아 전체 관측자료를 분석합니다."
    )


# -----------------------------------------
# 아직 연결되지 않은 작물 안내
# -----------------------------------------
if crop != "토마토":

    st.info(
        f"{crop}의 실제 농가 관측자료가 아직 연결되지 않았습니다."
    )

    st.write("현재 데이터 연결 상태")

    st.write("✅ 토마토: 지역별 농가 데이터 연결")

    st.write(
        "⏳ 딸기·파프리카·상추·블루베리: 분석용 데이터 연결 필요"
    )

    st.stop()


# -----------------------------------------
# 데이터 불러오기
# -----------------------------------------
data = load_tomato_data()

if data.empty:

    st.error("토마토 데이터 파일을 찾을 수 없습니다.")

    st.write(
        "GitHub 저장소에 data 폴더와 지역별 ZIP 파일이 있는지 확인해 주세요."
    )

    for filename in REGION_FILES.values():
        st.code(f"data/{filename}")

    st.stop()


# -----------------------------------------
# 지역 선택
# -----------------------------------------
available_regions = sorted(
    data["데이터지역"].dropna().unique().tolist()
)

selected_regions = st.multiselect(
    "분석할 지역",
    available_regions,
    default=available_regions
)

filtered = data[
    data["데이터지역"].isin(selected_regions)
].copy()

if filtered.empty:

    st.warning("지역을 하나 이상 선택해 주세요.")

    st.stop()


# -----------------------------------------
# 상단 요약 정보
# -----------------------------------------
st.divider()

st.subheader("📊 데이터 요약")

c1, c2, c3, c4 = st.columns(4)

c1.metric(
    "관측 행 수",
    f"{len(filtered):,}건"
)

c2.metric(
    "지역 수",
    f"{filtered['데이터지역'].nunique()}곳"
)

if "시설ID" in filtered.columns:

    c3.metric(
        "시설 수",
        f"{filtered['시설ID'].nunique():,}곳"
    )

else:

    c3.metric("시설 수", "자료 없음")

if filtered["수집일"].notna().any():

    min_date = filtered["수집일"].min()
    max_date = filtered["수집일"].max()

    c4.metric(
        "관측 기간",
        f"{min_date:%Y-%m} ~ {max_date:%Y-%m}"
    )

else:

    c4.metric("관측 기간", "자료 없음")


# -----------------------------------------
# 1. 환경 데이터 분석
# -----------------------------------------
st.divider()

st.subheader("1. 🌡️ 토마토 환경 데이터 분석")

env = filtered.dropna(
    subset=["내부온도", "내부습도"]
).copy()

if not env.empty:

    left, right = st.columns(2)

    with left:

        st.metric(
            "내부온도 평균",
            f"{env['내부온도'].mean():.1f} ℃"
        )

        st.metric(
            "내부온도 관측 범위",
            f"{env['내부온도'].min():.1f} ~ "
            f"{env['내부온도'].max():.1f} ℃"
        )

    with right:

        st.metric(
            "내부습도 평균",
            f"{env['내부습도'].mean():.1f} %"
        )

        st.metric(
            "내부습도 관측 범위",
            f"{env['내부습도'].min():.1f} ~ "
            f"{env['내부습도'].max():.1f} %"
        )

    chart_data = env.groupby(
        "데이터지역",
        as_index=False
    ).agg(
        내부온도=("내부온도", "mean"),
        내부습도=("내부습도", "mean")
    )

    fig = px.bar(
        chart_data,
        x="데이터지역",
        y=["내부온도", "내부습도"],
        barmode="group",
        title="지역별 평균 내부온도와 내부습도"
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

else:

    st.warning(
        "선택한 지역에 내부온도와 내부습도 기록이 없습니다."
    )


# -----------------------------------------
# 2. 생육 데이터 분석
# -----------------------------------------
st.divider()

st.subheader("2. 🌱 토마토 생육 데이터 분석")

growth_cols = [
    "생장길이",
    "화방높이",
    "줄기직경",
    "엽수",
    "열매수"
]

growth_rows = []

for col in growth_cols:

    vals = filtered[col].dropna()

    if not vals.empty:

        growth_rows.append({
            "생육 지표": col,
            "측정 건수": len(vals),
            "평균": round(vals.mean(), 2),
            "최솟값": round(vals.min(), 2),
            "최댓값": round(vals.max(), 2)
        })

if growth_rows:

    growth_df = pd.DataFrame(growth_rows)

    st.dataframe(
        growth_df,
        use_container_width=True,
        hide_index=True
    )

else:

    st.warning("생육 측정값이 없습니다.")


# -----------------------------------------
# 3. 환경 조건과 열매수의 관계
# -----------------------------------------
st.divider()

st.subheader("3. 📈 환경 조건과 열매수의 관계")

st.caption(
    "현재 자료에는 실제 수확량(kg)이 확인되지 않아 "
    "열매수를 생육 참고지표로 사용합니다."
)

recommendation_data = filtered.dropna(
    subset=["열매수", "내부온도", "내부습도"]
).copy()

# 비정상적인 센서값 제외
recommendation_data = recommendation_data[
    recommendation_data["내부온도"].between(-5, 50)
    & recommendation_data["내부습도"].between(0, 100)
]

if (
    len(recommendation_data) >= 20
    and recommendation_data["열매수"].nunique() > 1
):

    # 열매수 상위 25% 데이터
    threshold = recommendation_data["열매수"].quantile(0.75)

    high = recommendation_data[
        recommendation_data["열매수"] >= threshold
    ].copy()

    low = recommendation_data[
        recommendation_data["열매수"] < threshold
    ].copy()

    st.write(
        f"**열매수 상위 25% 기준:** "
        f"{threshold:.1f}개 이상"
    )

    # 상위 그룹의 환경조건 범위 계산
    temp_q1 = high["내부온도"].quantile(0.25)
    temp_q3 = high["내부온도"].quantile(0.75)

    humidity_q1 = high["내부습도"].quantile(0.25)
    humidity_q3 = high["내부습도"].quantile(0.75)

    st.markdown("### ⭐ 열매수가 높았던 관측자료의 환경조건")

    r1, r2 = st.columns(2)

    with r1:

        st.metric(
            "내부온도 참고 범위",
            f"{temp_q1:.1f} ~ {temp_q3:.1f} ℃"
        )

    with r2:

        st.metric(
            "내부습도 참고 범위",
            f"{humidity_q1:.1f} ~ {humidity_q3:.1f} %"
        )

    st.caption(
        "위 범위는 열매수 상위 25% 관측자료의 1사분위수~3사분위수입니다. "
        "확정적인 최적 재배조건이 아니라 실제 관측자료에서 나타난 참고 범위입니다."
    )

    comparison = pd.DataFrame([
        {
            "그룹": "열매수 상위 25%",
            "평균 내부온도": high["내부온도"].mean(),
            "평균 내부습도": high["내부습도"].mean(),
            "평균 열매수": high["열매수"].mean(),
            "관측 수": len(high)
        },
        {
            "그룹": "그 외 관측",
            "평균 내부온도": low["내부온도"].mean(),
            "평균 내부습도": low["내부습도"].mean(),
            "평균 열매수": low["열매수"].mean(),
            "관측 수": len(low)
        }
    ])

    st.dataframe(
        comparison.round(2),
        use_container_width=True,
        hide_index=True
    )

    # 내부온도와 열매수 그래프
    st.markdown("### 🌡️ 내부온도와 열매수의 관계")

    fig_temp = px.scatter(
        recommendation_data,
        x="내부온도",
        y="열매수",
        color="데이터지역",
        title="내부온도와 열매수의 관계",
        hover_data=["수집일"]
    )

    st.plotly_chart(
        fig_temp,
        use_container_width=True
    )

    # 내부습도와 열매수 그래프
    st.markdown("### 💧 내부습도와 열매수의 관계")

    fig_humidity = px.scatter(
        recommendation_data,
        x="내부습도",
        y="열매수",
        color="데이터지역",
        title="내부습도와 열매수의 관계",
        hover_data=["수집일"]
    )

    st.plotly_chart(
        fig_humidity,
        use_container_width=True
    )

    st.info(
        "그래프와 환경조건은 실제 관측자료를 바탕으로 한 참고 분석입니다. "
        "품종, 계절, 시설 및 생육단계가 통제되지 않았으므로 "
        "환경조건이 열매수를 증가시켰다고 단정할 수 없습니다."
    )

else:

    st.warning(
        "열매수·내부온도·내부습도가 함께 기록된 데이터가 "
        "충분하지 않아 환경조건 추천을 계산할 수 없습니다."
    )


# -----------------------------------------
# 4. 지역별 비교
# -----------------------------------------
st.divider()

st.subheader("4. 🗺️ 지역별 생육 상태 비교")

region_summary = filtered.groupby(
    "데이터지역"
).agg(
    관측건수=("데이터지역", "size"),
    평균온도=("내부온도", "mean"),
    평균습도=("내부습도", "mean"),
    평균열매수=("열매수", "mean"),
    평균생장길이=("생장길이", "mean")
).reset_index().round(2)

st.dataframe(
    region_summary,
    use_container_width=True,
    hide_index=True
)


# -----------------------------------------
# 5. 관수 간격 분석
# -----------------------------------------
st.divider()

st.subheader("5. 💧 관수 간격 분석")

irrigation_cols = [
    col for col in [
        "지습",
        "(양액)총급액",
        "(양액)총배액"
    ]
    if col in filtered.columns
]

irrigation_valid = {
    col: int(filtered[col].notna().sum())
    for col in irrigation_cols
}

if any(value > 0 for value in irrigation_valid.values()):

    st.warning(
        "일부 토양수분 또는 양액 기록이 확인되었습니다. "
        "하지만 날짜별 관수 횟수, 관수 시각, 관수량의 연속 기록이 "
        "확인되지 않아 정확한 관수 간격은 추천할 수 없습니다."
    )

    irrigation_df = pd.DataFrame([
        {
            "항목": key,
            "기록 건수": value
        }
        for key, value in irrigation_valid.items()
    ])

    st.dataframe(
        irrigation_df,
        use_container_width=True,
        hide_index=True
    )

else:

    st.warning(
        "관수 간격을 계산할 수 있는 기록이 없습니다. "
        "임의의 물주기 간격은 추천하지 않습니다."
    )


# -----------------------------------------
# 6. 데이터 한계
# -----------------------------------------
st.divider()

st.subheader("6. 📌 데이터 분석 안내")

st.markdown("""
- **수확량 기반 분석:** 현재 연결된 토마토 자료에서 실제 수확량(kg)을 확인하지 못해 열매수를 참고지표로 사용합니다.
- **생육 단계별 분석:** 원본에 생육 단계 구분 열이 확인되지 않아 전체 관측자료를 분석합니다.
- **관수 간격:** 날짜별 관수 횟수와 시각의 연속 기록이 없어 정확한 간격을 추천하지 않습니다.
- **다른 작물:** 딸기, 파프리카, 상추, 블루베리는 실제 분석용 데이터가 연결되어야 분석할 수 있습니다.
""")
