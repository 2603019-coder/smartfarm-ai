import io
import zipfile
from pathlib import Path

import pandas as pd
import streamlit as st
import plotly.express as px

st.set_page_config(page_title="AI 스마트팜 데이터 분석", page_icon="🌱", layout="wide")

DATA_DIR = Path(__file__).parent / "data"
REGION_FILES = {
    "전라북도": "전라북도.zip",
    "전라남도": "전라남도.zip",
    "경기도": "경기도.zip",
    "경상남도": "경상남도.zip",
    "부산광역시": "부산광역시.zip",
}
TOMATO_COLUMNS = ["시도", "시군구", "품목명", "수집일", "내부온도", "내부습도",
                  "지습", "지온", "생장길이", "화방높이", "줄기직경", "엽수",
                  "개화군", "착과군", "열매수", "최종화방차수"]

def read_csv_from_zip(zip_path):
    """ZIP 안의 CSV를 인코딩을 바꿔가며 읽는다."""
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
                for enc in ("cp949", "utf-8-sig", "euc-kr", "utf-8"):
                    try:
                        df = pd.read_csv(io.BytesIO(raw), encoding=enc, low_memory=False)
                        break
                    except Exception:
                        continue
                if df is not None:
                    frames.append((name, df))
    except Exception as e:
        st.warning(f"{zip_path.name} 파일을 읽지 못했습니다: {e}")
    return frames

@st.cache_data(show_spinner=False)
def load_tomato_data():
    all_frames = []
    errors = []
    for region, filename in REGION_FILES.items():
        path = DATA_DIR / filename
        if not path.exists():
            continue
        for inner_name, df in read_csv_from_zip(path):
            df.columns = [str(c).strip() for c in df.columns]
            if "품목명" in df.columns:
                df = df[df["품목명"].astype(str).str.contains("토마토", na=False)].copy()
            if not df.empty:
                df["데이터지역"] = region
                df["원본파일"] = inner_name
                all_frames.append(df)
    if not all_frames:
        return pd.DataFrame()
    data = pd.concat(all_frames, ignore_index=True, sort=False)
    for col in TOMATO_COLUMNS:
        if col not in data.columns:
            data[col] = pd.NA
    for col in ["내부온도", "내부습도", "지습", "지온", "생장길이", "화방높이",
                "줄기직경", "엽수", "개화군", "착과군", "열매수", "최종화방차수"]:
        data[col] = pd.to_numeric(data[col].astype(str).str.replace(",", "", regex=False), errors="coerce")
    data["수집일"] = pd.to_datetime(data["수집일"], errors="coerce")
    return data

def metric_summary(df, col):
    values = df[col].dropna()
    if values.empty:
        return None
    return {"count": int(values.count()), "mean": float(values.mean()),
            "median": float(values.median()), "min": float(values.min()),
            "max": float(values.max())}

def fmt(value, digits=1):
    return "자료 없음" if value is None or pd.isna(value) else f"{value:.{digits}f}"

st.title("🌱 AI 스마트팜 데이터 분석 시스템")
st.caption("업로드한 농가 관측 데이터에서 환경·생육 상태를 분석합니다. 데이터에 없는 수확량이나 관수 간격은 만들어내지 않습니다.")

with st.sidebar:
    st.header("분석 조건")
    crop = st.selectbox("작물 선택", ["토마토", "딸기", "파프리카", "상추", "블루베리"])
    stage = st.selectbox("생육 단계 선택", ["초기 생육", "성장기", "개화기", "수확기"])
    st.caption("현재 토마토 지역별 농가 CSV를 연결했습니다. 생육 단계 구분 열은 원본에 없어 단계별로 분리 분석하지 않고 전체 관측자료를 분석합니다.")

if crop != "토마토":
    st.info(f"현재 연결된 파일에서 {crop}의 농가 관측자료를 확인하지 못했습니다. 토마토 데이터만 분석할 수 있습니다.")

else:
    st.divider()
    st.header("🍅 토마토 농가 데이터 분석")

    with st.spinner("지역별 토마토 데이터를 분석하고 있습니다..."):
        data = load_tomato_data()

    if data.empty:
        st.error("토마토 데이터를 불러오지 못했습니다.")
        st.write("GitHub 저장소에 다음 파일이 있는지 확인해 주세요.")
        for filename in REGION_FILES.values():
            st.write(f"- data/{filename}")

    else:
        st.success(f"총 {len(data):,}개의 토마토 관측 데이터를 불러왔습니다.")

        # 지역 선택
        regions = ["전체 지역"] + sorted(
            data["데이터지역"].dropna().unique().tolist()
        )
        selected_region = st.selectbox("분석할 지역 선택", regions)

        if selected_region != "전체 지역":
            view = data[data["데이터지역"] == selected_region].copy()
        else:
            view = data.copy()

        st.subheader("📊 데이터 요약")

        c1, c2, c3 = st.columns(3)
        c1.metric("관측 데이터 수", f"{len(view):,}건")
        c2.metric(
            "평균 내부온도",
            fmt(metric_summary(view, "내부온도")["mean"])
            if metric_summary(view, "내부온도") else "자료 없음"
        )
        c3.metric(
            "평균 내부습도",
            fmt(metric_summary(view, "내부습도")["mean"])
            if metric_summary(view, "내부습도") else "자료 없음"
        )

        st.divider()
        st.subheader("🌡️ 온도와 습도 분석")

        col1, col2 = st.columns(2)

        with col1:
            temp = view["내부온도"].dropna()
            if not temp.empty:
                st.metric("최저 내부온도", f"{temp.min():.1f}℃")
                st.metric("최고 내부온도", f"{temp.max():.1f}℃")
                st.metric("평균 내부온도", f"{temp.mean():.1f}℃")
                fig = px.histogram(
                    view.dropna(subset=["내부온도"]),
                    x="내부온도",
                    nbins=20,
                    title="내부온도 분포"
                )
                st.plotly_chart(fig, use_container_width=True)
            else:
                st.info("온도 데이터가 없습니다.")

        with col2:
            humidity = view["내부습도"].dropna()
            if not humidity.empty:
                st.metric("최저 내부습도", f"{humidity.min():.1f}%")
                st.metric("최고 내부습도", f"{humidity.max():.1f}%")
                st.metric("평균 내부습도", f"{humidity.mean():.1f}%")
                fig = px.histogram(
                    view.dropna(subset=["내부습도"]),
                    x="내부습도",
                    nbins=20,
                    title="내부습도 분포"
                )
                st.plotly_chart(fig, use_container_width=True)
            else:
                st.info("습도 데이터가 없습니다.")

        st.divider()
        st.subheader("🌱 생육 상태 분석")

        growth_columns = [
            ("생장길이", "평균 생장길이"),
            ("줄기직경", "평균 줄기직경"),
            ("엽수", "평균 엽수"),
            ("열매수", "평균 열매수"),
            ("착과군", "평균 착과군"),
        ]

        cols = st.columns(len(growth_columns))
        for i, (column, label) in enumerate(growth_columns):
            summary = metric_summary(view, column)
            if summary:
                cols[i].metric(label, fmt(summary["mean"]))

        if not view["열매수"].dropna().empty:
            fig = px.histogram(
                view.dropna(subset=["열매수"]),
                x="열매수",
                nbins=20,
                title="농가별 열매수 분포"
            )
            st.plotly_chart(fig, use_container_width=True)

        st.divider()
        st.subheader("🗺️ 지역별 데이터 비교")

        if selected_region == "전체 지역":
            regional = (
                data.groupby("데이터지역")
                .agg(
                    관측수=("데이터지역", "size"),
                    평균온도=("내부온도", "mean"),
                    평균습도=("내부습도", "mean"),
                    평균열매수=("열매수", "mean")
                )
                .reset_index()
            )

            st.dataframe(regional, use_container_width=True)

            if regional["평균온도"].notna().any():
                fig = px.bar(
                    regional,
                    x="데이터지역",
                    y="평균온도",
                    title="지역별 평균 내부온도",
                    labels={
                        "데이터지역": "지역",
                        "평균온도": "평균 내부온도(℃)"
                    }
                )
                st.plotly_chart(fig, use_container_width=True)

            if regional["평균열매수"].notna().any():
                fig = px.bar(
                    regional,
                    x="데이터지역",
                    y="평균열매수",
                    title="지역별 평균 열매수"
                )
                st.plotly_chart(fig, use_container_width=True)

        st.divider()
        st.subheader("💧 관수 및 재배환경 추천")

        if view["지습"].notna().any():
            st.write(
                "토양 수분(지습) 관측자료가 있습니다. "
                "아래 분포를 참고해 주세요."
            )
            fig = px.histogram(
                view.dropna(subset=["지습"]),
                x="지습",
                nbins=20,
                title="토양 수분 관측 분포"
            )
            st.plotly_chart(fig, use_container_width=True)

        else:
            st.warning(
                "토양 수분 데이터가 없어 관수 조건을 분석할 수 없습니다."
            )

        st.info(
            "현재 자료에는 실제 수확량과 관수 기록이 확인되지 않습니다. "
            "따라서 생산량 기준 최적 온도·습도나 물주기 간격을 "
            "임의로 추천하지 않습니다. 현재 결과는 관측 데이터의 "
            "통계적 요약입니다."
        )

        st.divider()
        st.header("🤖 AI 재배환경 추천")

        st.write(
            "실제 농가 관측 데이터에서 열매수가 많았던 환경을 분석해 "
            "참고할 수 있는 재배 조건을 제시합니다."
        )

        # 열매수와 온도, 습도가 모두 기록된 자료만 사용
        recommendation_data = view[
            ["열매수", "내부온도", "내부습도"]
        ].dropna()

        if len(recommendation_data) < 20:
            st.warning(
                "추천에 필요한 데이터가 부족합니다. "
                "열매수·온도·습도가 모두 기록된 관측 데이터가 "
                "최소 20건 이상 필요합니다."
            )
        else:
            # 열매수 상위 25% 관측자료 추출
            fruit_threshold = recommendation_data["열매수"].quantile(0.75)

            high_fruit = recommendation_data[
                recommendation_data["열매수"] >= fruit_threshold
            ]

            if len(high_fruit) < 10:
                st.warning("열매수가 많은 관측자료가 충분하지 않습니다.")
            else:
                # 상위 열매수 그룹의 환경 범위 계산
                temp_low = high_fruit["내부온도"].quantile(0.25)
                temp_high = high_fruit["내부온도"].quantile(0.75)

                humidity_low = high_fruit["내부습도"].quantile(0.25)
                humidity_high = high_fruit["내부습도"].quantile(0.75)

                st.subheader("🍅 토마토 재배환경 추천")

                st.success(
                    "아래 조건은 선택한 지역의 실제 관측자료 중 "
                    "열매수가 상대적으로 많았던 상위 25% 자료를 "
                    "기준으로 계산했습니다."
                )

                col1, col2 = st.columns(2)

                with col1:
                    st.metric(
                        "참고 온도 범위",
                        f"{temp_low:.1f} ~ {temp_high:.1f} ℃"
                    )

                with col2:
                    st.metric(
                        "참고 습도 범위",
                        f"{humidity_low:.1f} ~ {humidity_high:.1f} %"
                    )

                st.write(
                    f"- 분석에 사용한 전체 관측자료: "
                    f"{len(recommendation_data):,}건"
                )
                st.write(
                    f"- 열매수 상위 그룹 관측자료: {len(high_fruit):,}건"
                )
                st.write(
                    f"- 열매수 상위 그룹의 평균 열매수: "
                    f"{high_fruit['열매수'].mean():.1f}"
                )

                # 온도와 열매수 관계
                fig = px.scatter(
                    recommendation_data,
                    x="내부온도",
                    y="열매수",
                    title="내부온도와 열매수의 관계",
                    trendline="ols"
                )
                st.plotly_chart(fig, use_container_width=True)

                # 습도와 열매수 관계
                fig = px.scatter(
                    recommendation_data,
                    x="내부습도",
                    y="열매수",
                    title="내부습도와 열매수의 관계",
                    trendline="ols"
                )
                st.plotly_chart(fig, use_container_width=True)

                st.info(
                    "주의: 이 범위는 열매수가 많았던 관측자료의 "
                    "통계적 범위이며, 온도나 습도가 열매수를 "
                    "증가시킨다는 인과관계 또는 수확량 최적 조건을 "
                    "증명하는 것은 아닙니다."
                )

                st.subheader("💧 물주기 조건")

                if view["지습"].notna().sum() >= 20:
                    soil = view["지습"].dropna()
                    st.write(
                        f"관측된 토양 수분(지습)의 중앙값: "
                        f"{soil.median():.1f}"
                    )
                    st.info(
                        "토양 수분 관측값을 확인할 수 있습니다. "
                        "다만 관수 시각과 물 공급량 기록이 없어 "
                        "정확한 물주기 간격은 추천하지 않습니다."
                    )
                else:
                    st.warning(
                        "토양 수분 관측자료가 부족하여 "
                        "물주기 조건을 추천할 수 없습니다."
                    )

        st.divider()
        st.header("🌿 다른 작물의 재배환경")

        st.write(
            "현재 연결된 농가 관측 데이터는 토마토입니다. "
            "다른 작물은 실제 데이터가 연결된 후 분석 결과를 제공합니다."
        )

        other_crops = ["딸기", "파프리카", "상추", "블루베리"]

        for other_crop in other_crops:
            st.write(f"• {other_crop}: 분석 데이터 연결 필요")

        st.caption(
            f"선택한 생육 단계: {stage}. "
            "현재 토마토 원본 데이터에는 생육 단계별 구분 정보가 "
            "확인되지 않아 단계별 추천에는 반영되지 않았습니다."
        )

       

