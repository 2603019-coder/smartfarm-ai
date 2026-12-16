
import io
import zipfile
from pathlib import Path

import pandas as pd
import streamlit as st
import plotly.express as px

# ==========================================
# 1. 기본 설정
# ==========================================

st.set_page_config(
    page_title="AI 스마트팜 통합 분석 시스템",
    page_icon="🌱",
    layout="wide"
)

DATA_DIR = Path(__file__).parent / "data"

CROPS = ["토마토", "딸기", "파프리카", "상추", "블루베리"]

REGION_FILES = {
    "전라북도": "전라북도.zip",
    "전라남도": "전라남도.zip",
    "경기도": "경기도.zip",
    "경상남도": "경상남도.zip",
    "부산광역시": "부산광역시.zip",
}

# ==========================================
# 2. 공통 데이터 열 이름 정리
# ==========================================

ALIASES = {
    "내부온도": [
        "내부온도", "온실내부온도", "온도",
        "내부기온", "온실온도", "INNER_TPRT"
    ],
    "내부습도": [
        "내부습도", "습도", "상대습도",
        "온실습도", "INNER_HMDT"
    ],
    "열매수": [
        "열매수", "착과수", "과실수",
        "열매개수", "FRT_CNT"
    ],
    "수확량": [
        "수확량", "생산량", "수확중량",
        "총수확량", "수량", "생산량kg"
    ],
    "생장길이": [
        "생장길이", "초장", "식물높이",
        "생장높이", "plantheight"
    ],
    "엽수": [
        "엽수", "잎수", "leafnumber"
    ],
    "줄기직경": [
        "줄기직경", "줄기굵기", "경경"
    ],
    "지온": [
        "지온", "토양온도", "배지온도"
    ],
    "지습": [
        "지습", "토양수분", "배지수분",
        "수분함량"
    ],
    "관수량": [
        "관수량", "급액량", "총급액",
        "급액", "관수"
    ],
    "생육단계": [
        "생육단계", "생육단계명",
        "재배단계", "성장단계"
    ],
    "수집일": [
        "수집일", "측정일", "측정일자",
        "측정일시", "날짜", "일자",
        "MSRM_DT", "DATE"
    ],
}


def normalize_name(value):
    return (
        str(value)
        .strip()
        .lower()
        .replace(" ", "")
        .replace("_", "")
        .replace("-", "")
    )


def normalize_columns(df):
    df = df.copy()
    df.columns = [str(c).strip() for c in df.columns]

    rename = {}

    for standard, aliases in ALIASES.items():

        candidates = [
            normalize_name(standard)
        ] + [
            normalize_name(x) for x in aliases
        ]

        for col in df.columns:

            if normalize_name(col) in candidates:
                rename[col] = standard
                break

    df = df.rename(columns=rename)

    return df


# ==========================================
# 3. CSV 읽기
# ==========================================

def read_csv_bytes(raw):

    for encoding in [
        "cp949",
        "utf-8-sig",
        "euc-kr",
        "utf-8"
    ]:

        try:
            return pd.read_csv(
                io.BytesIO(raw),
                encoding=encoding,
                low_memory=False
            )

        except Exception:
            continue

    return None


def read_file_bytes(filename, raw):

    frames = []

    suffix = Path(filename).suffix.lower()

    if suffix == ".zip":

        try:
            with zipfile.ZipFile(io.BytesIO(raw)) as zf:

                for name in zf.namelist():

                    if name.lower().endswith(".csv"):

                        df = read_csv_bytes(zf.read(name))

                        if df is not None:
                            frames.append((name, df))

        except Exception:
            return []

    elif suffix == ".csv":

        df = read_csv_bytes(raw)

        if df is not None:
            frames.append((filename, df))

    elif suffix in [".xlsx", ".xls"]:

        try:
            df = pd.read_excel(io.BytesIO(raw))
            frames.append((filename, df))

        except Exception:
            return []

    return frames


# ==========================================
# 4. 스마트팜코리아 2024 딸기 데이터 변환
# ==========================================

def load_2024_strawberry(frames):

    environment = None
    growth = None

    for filename, df in frames:

        if "환경정보" in filename:

            environment = df.copy()

        elif "생육정보" in filename:

            growth = df.copy()

    if environment is None or growth is None:
        return pd.DataFrame()

    # 딸기 품목코드 80400
    environment["품목코드"] = pd.to_numeric(
        environment["품목코드"],
        errors="coerce"
    )

    growth["품목코드"] = pd.to_numeric(
        growth["품목코드"],
        errors="coerce"
    )

    environment = environment[
        environment["품목코드"] == 80400
    ].copy()

    growth = growth[
        growth["품목코드"] == 80400
    ].copy()

    if environment.empty or growth.empty:
        return pd.DataFrame()

    # 환경정보 피벗
    env = environment.pivot_table(
        index=["측정일시", "온실명"],
        columns="항목명",
        values="측정데이터",
        aggfunc="mean"
    ).reset_index()

    # 생육정보 피벗
    grow = growth.pivot_table(
        index=["측정일자", "온실명"],
        columns="조사항목명",
        values="조사항목값",
        aggfunc="mean"
    ).reset_index()

    env = env.rename(columns={
        "측정일시": "수집일",
        "내부온도": "내부온도",
        "내부습도": "내부습도",
    })

    grow = grow.rename(columns={
        "측정일자": "수집일",
        "착과수": "열매수",
        "초장": "생장길이",
        "엽수": "엽수",
    })

    env["수집일"] = pd.to_datetime(
        env["수집일"],
        errors="coerce"
    ).dt.date

    grow["수집일"] = pd.to_datetime(
        grow["수집일"],
        errors="coerce"
    ).dt.date

    # 날짜와 온실을 기준으로 결합
    env = env.groupby(
        ["수집일", "온실명"],
        as_index=False
    ).mean(numeric_only=True)

    grow = grow.groupby(
        ["수집일", "온실명"],
        as_index=False
    ).mean(numeric_only=True)

    result = pd.merge(
        env,
        grow,
        on=["수집일", "온실명"],
        how="inner"
    )

    result["데이터지역"] = "스마트팜코리아 2024"

    return result


# ==========================================
# 5. 일반 데이터 파일 불러오기
# ==========================================

def load_uploaded_files(uploaded_files):

    frames = []

    for uploaded in uploaded_files:

        raw = uploaded.getvalue()

        frames.extend(
            read_file_bytes(uploaded.name, raw)
        )

    return frames


def load_local_files():

    frames = []

    if not DATA_DIR.exists():
        return frames

    for path in DATA_DIR.iterdir():

        if path.suffix.lower() not in [
            ".zip", ".csv", ".xlsx", ".xls"
        ]:
            continue

        try:

            raw = path.read_bytes()

            frames.extend(
                read_file_bytes(path.name, raw)
            )

        except Exception:
            continue

    return frames


# ==========================================
# 6. 긴 형태의 데이터 자동 변환
# ==========================================

def convert_long_format(df):

    df = df.copy()

    if (
        "항목명" in df.columns
        and "측정데이터" in df.columns
    ):

        date_col = next(
            (
                c for c in [
                    "측정일시", "측정일자", "수집일"
                ] if c in df.columns
            ),
            None
        )

        group_cols = [
            c for c in [
                date_col, "온실명", "농장ID",
                "측정라인", "표본번호"
            ]
            if c and c in df.columns
        ]

        if group_cols:

            result = df.pivot_table(
                index=group_cols,
                columns="항목명",
                values="측정데이터",
                aggfunc="mean"
            ).reset_index()

            return result

    if (
        "조사항목명" in df.columns
        and "조사항목값" in df.columns
    ):

        date_col = next(
            (
                c for c in [
                    "측정일자", "측정일시", "수집일"
                ] if c in df.columns
            ),
            None
        )

        group_cols = [
            c for c in [
                date_col, "온실명",
                "측정라인", "표본번호"
            ]
            if c and c in df.columns
        ]

        if group_cols:

            result = df.pivot_table(
                index=group_cols,
                columns="조사항목명",
                values="조사항목값",
                aggfunc="mean"
            ).reset_index()

            return result

    return df


# ==========================================
# 7. 작물별 데이터 구분
# ==========================================

def crop_matches(df, crop, filename):

    text = (
        str(filename) + " " +
        " ".join(map(str, df.columns))
    ).lower()

    crop_names = {
        "토마토": ["토마토"],
        "딸기": ["딸기", "strawberry"],
        "파프리카": ["파프리카", "paprika"],
        "상추": ["상추", "lettuce"],
        "블루베리": ["블루베리", "blueberry"],
    }

    if crop == "딸기":

        if "품목코드" in df.columns:

            codes = pd.to_numeric(
                df["품목코드"],
                errors="coerce"
            )

            if (codes == 80400).any():
                return True

    if "품목명" in df.columns:

        names = df["품목명"].astype(str)

        return names.str.contains(
            crop,
            na=False
        ).any()

    return any(
        word.lower() in text
        for word in crop_names[crop]
    )


def prepare_crop_data(crop, frames):

    # 딸기: 스마트팜코리아 2024 파일
    if crop == "딸기":

        strawberry = load_2024_strawberry(frames)

        if not strawberry.empty:
            return normalize_columns(strawberry)

    collected = []

    for filename, original in frames:

        df = original.copy()

        # 2024 딸기 장형 자료는 별도 처리
        if (
            crop == "딸기"
            and "품목코드" in df.columns
            and (
                "항목명" in df.columns
                or "조사항목명" in df.columns
            )
        ):
            continue

        if not crop_matches(df, crop, filename):
            continue

        df = convert_long_format(df)
        df = normalize_columns(df)

        df["원본파일"] = filename

        if "데이터지역" not in df.columns:
            df["데이터지역"] = "지역 미구분"

        collected.append(df)

    if not collected:
        return pd.DataFrame()

    result = pd.concat(
        collected,
        ignore_index=True,
        sort=False
    )

    return normalize_columns(result)


# ==========================================
# 8. 숫자 및 날짜 정리
# ==========================================

def clean_data(df):

    df = df.copy()

    for col in [
        "내부온도", "내부습도", "열매수",
        "수확량", "생장길이", "엽수",
        "줄기직경", "지온", "지습",
        "관수량"
    ]:

        if col in df.columns:

            df[col] = pd.to_numeric(
                df[col].astype(str).str.replace(
                    ",", "", regex=False
                ),
                errors="coerce"
            )

    if "수집일" in df.columns:

        df["수집일"] = pd.to_datetime(
            df["수집일"],
            errors="coerce"
        )

    return df


# ==========================================
# 9. 앱 화면
# ==========================================

st.title("🌱 AI 스마트팜 통합 분석 시스템")

st.write(
    "5개 작물의 실제 농가 관측자료를 이용해 "
    "환경조건과 생육 상태를 분석합니다."
)

with st.sidebar:

    st.header("분석 조건")

    crop = st.selectbox(
        "작물 선택",
        CROPS
    )

    stage = st.selectbox(
        "생육 단계 선택",
        [
            "전체 생육 단계",
            "초기 생육",
            "성장기",
            "개화기",
            "수확기"
        ]
    )

    st.caption(
        "생육 단계 열이 실제 데이터에 존재할 때만 "
        "단계별 필터링이 적용됩니다."
    )


# ==========================================
# 10. 데이터 파일 업로드
# ==========================================

st.subheader(f"📁 {crop} 데이터 연결")

st.write(
    "CSV, ZIP, XLSX 파일을 업로드할 수 있습니다. "
    "기존 data 폴더에 있는 파일도 자동으로 불러옵니다."
)

uploaded_files = st.file_uploader(
    f"{crop} 데이터 파일 업로드",
    type=["csv", "zip", "xlsx", "xls"],
    accept_multiple_files=True,
    key=f"upload_{crop}"
)

frames = load_local_files()

if uploaded_files:

    frames.extend(
        load_uploaded_files(uploaded_files)
    )


# ==========================================
# 11. 딸기 데이터 자동 연결
# ==========================================

if crop == "딸기":

    # 기존 2024 ZIP 파일이 data 폴더에 있는 경우
    if not uploaded_files:

        for filename, df in frames:

            if (
                "품목코드" in df.columns
                and (
                    "항목명" in df.columns
                    or "조사항목명" in df.columns
                )
            ):
                break


# ==========================================
# 12. 작물 데이터 분석
# ==========================================

data = prepare_crop_data(
    crop,
    frames
)

if data.empty:

    st.warning(
        f"{crop}의 분석 가능한 데이터 파일을 찾지 못했습니다."
    )

    st.markdown("""
    ### 데이터 파일 연결 방법

    1. 해당 작물의 CSV 또는 ZIP 파일을 준비합니다.
    2. 위쪽의 파일 업로드 버튼을 누릅니다.
    3. 파일을 선택합니다.
    4. 업로드가 끝나면 자동으로 분석을 시작합니다.

    **데이터 연결 출처**

    - 토마토: 지역별 농가 데이터
    - 딸기: 스마트팜코리아 2024 데이터
    - 파프리카: 농림축산식품 공공데이터
    - 상추: KT 스마트팜 환경 데이터
    - 블루베리: 스마트팜 빅데이터 플랫폼
    """)

    st.stop()


data = clean_data(data)


# ==========================================
# 13. 생육단계 필터
# ==========================================

if (
    stage != "전체 생육 단계"
    and "생육단계" in data.columns
):

    data = data[
        data["생육단계"].astype(str).str.contains(
            stage,
            na=False
        )
    ].copy()

elif stage != "전체 생육 단계":

    st.info(
        "원본 데이터에 생육단계 구분 열이 없어 "
        "전체 관측자료를 분석합니다."
    )


if data.empty:

    st.warning("선택한 조건에 해당하는 데이터가 없습니다.")

    st.stop()


# ==========================================
# 14. 지역 선택
# ==========================================

if "데이터지역" in data.columns:

    regions = sorted(
        data["데이터지역"]
        .dropna()
        .astype(str)
        .unique()
        .tolist()
    )

    selected_regions = st.multiselect(
        "분석 지역 선택",
        regions,
        default=regions
    )

    data = data[
        data["데이터지역"].astype(str).isin(
            selected_regions
        )
    ].copy()


if data.empty:

    st.warning("분석할 지역을 선택해 주세요.")

    st.stop()


# ==========================================
# 15. 데이터 요약
# ==========================================

st.divider()

st.subheader("📊 데이터 요약")

c1, c2, c3 = st.columns(3)

c1.metric(
    "관측 데이터",
    f"{len(data):,}건"
)

c2.metric(
    "분석 작물",
    crop
)

if "데이터지역" in data.columns:

    c3.metric(
        "지역 수",
        f"{data['데이터지역'].nunique()}곳"
    )

else:

    c3.metric("지역 수", "자료 없음")


# ==========================================
# 16. 환경 분석
# ==========================================

st.divider()

st.subheader("1. 🌡️ 환경 데이터 분석")

if "내부온도" in data.columns:

    temp = data["내부온도"].dropna()

    if not temp.empty:

        st.metric(
            "평균 내부온도",
            f"{temp.mean():.1f} ℃"
        )

        st.write(
            f"관측 범위: {temp.min():.1f} ~ "
            f"{temp.max():.1f} ℃"
        )

        st.plotly_chart(
            px.histogram(
                data,
                x="내부온도",
                nbins=30,
                title="내부온도 분포"
            ),
            use_container_width=True
        )

else:

    st.info("내부온도 데이터가 없습니다.")


if "내부습도" in data.columns:

    humidity = data["내부습도"].dropna()

    if not humidity.empty:

        st.metric(
            "평균 내부습도",
            f"{humidity.mean():.1f} %"
        )

        st.write(
            f"관측 범위: {humidity.min():.1f} ~ "
            f"{humidity.max():.1f} %"
        )

        st.plotly_chart(
            px.histogram(
                data,
                x="내부습도",
                nbins=30,
                title="내부습도 분포"
            ),
            use_container_width=True
        )

else:

    st.info("내부습도 데이터가 없습니다.")


# ==========================================
# 17. 생육 분석
# ==========================================

st.divider()

st.subheader("2. 🌱 생육 데이터 분석")

growth_columns = [
    "열매수",
    "수확량",
    "생장길이",
    "엽수",
    "줄기직경"
]

growth_rows = []

for col in growth_columns:

    if col not in data.columns:
        continue

    values = data[col].dropna()

    if values.empty:
        continue

    growth_rows.append({
        "생육 지표": col,
        "측정 건수": len(values),
        "평균": round(values.mean(), 2),
        "최솟값": round(values.min(), 2),
        "최댓값": round(values.max(), 2)
    })


if growth_rows:

    st.dataframe(
        pd.DataFrame(growth_rows),
        use_container_width=True,
        hide_index=True
    )

else:

    st.warning(
        "현재 파일에서 분석할 수 있는 생육 지표를 찾지 못했습니다."
    )


# ==========================================
# 18. 환경조건 추천
# ==========================================

st.divider()

st.subheader("3. ⭐ 실제 관측자료 기반 환경조건 분석")

target = None

if "수확량" in data.columns:

    if data["수확량"].notna().sum() >= 20:
        target = "수확량"

if target is None and "열매수" in data.columns:

    if data["열매수"].notna().sum() >= 20:
        target = "열매수"


required = [
    col for col in ["내부온도", "내부습도"]
    if col in data.columns
]

if target and len(required) == 2:

    analysis = data.dropna(
        subset=[target, "내부온도", "내부습도"]
    ).copy()

    analysis = analysis[
        analysis["내부온도"].between(-5, 50)
        & analysis["내부습도"].between(0, 100)
    ]

    if len(analysis) >= 20:

        threshold = analysis[target].quantile(0.75)

        high = analysis[
            analysis[target] >= threshold
        ]

        if not high.empty:

            temp_low = high["내부온도"].quantile(0.25)
            temp_high = high["내부온도"].quantile(0.75)

            hum_low = high["내부습도"].quantile(0.25)
            hum_high = high["내부습도"].quantile(0.75)

            st.write(
                f"성과지표: **{target}**"
            )

            st.write(
                f"상위 25% 기준: **{threshold:.2f} 이상**"
            )

            a, b = st.columns(2)

            a.metric(
                "상위 그룹 온도 참고 범위",
                f"{temp_low:.1f} ~ {temp_high:.1f} ℃"
            )

            b.metric(
                "상위 그룹 습도 참고 범위",
                f"{hum_low:.1f} ~ {hum_high:.1f} %"
            )

            st.caption(
                "상위 25% 관측자료의 1사분위수~3사분위수 범위입니다. "
                "확정적인 최적조건이나 인과관계를 뜻하지 않습니다."
            )

            st.plotly_chart(
                px.scatter(
                    analysis,
                    x="내부온도",
                    y=target,
                    color="데이터지역"
                    if "데이터지역" in analysis.columns
                    else None,
                    title=f"내부온도와 {target}의 관계"
                ),
                use_container_width=True
            )

            st.plotly_chart(
                px.scatter(
                    analysis,
                    x="내부습도",
                    y=target,
                    color="데이터지역"
                    if "데이터지역" in analysis.columns
                    else None,
                    title=f"내부습도와 {target}의 관계"
                ),
                use_container_width=True
            )

        else:

            st.warning("상위 성과 그룹을 계산할 수 없습니다.")

    else:

        st.warning(
            "환경조건과 생육지표가 함께 기록된 데이터가 부족합니다."
        )

elif not target:

    st.warning(
        "수확량 또는 열매수 데이터가 충분하지 않아 "
        "성과 기반 환경조건을 추천할 수 없습니다."
    )

else:

    st.warning(
        "내부온도 또는 내부습도 데이터가 부족합니다."
    )


# ==========================================
# 19. 관수 분석
# ==========================================

st.divider()

st.subheader("4. 💧 관수 데이터 분석")

if "관수량" in data.columns:

    irrigation = data["관수량"].dropna()

    if not irrigation.empty:

        st.metric(
            "평균 관수량",
            f"{irrigation.mean():.2f}"
        )

        st.info(
            "관수량 기록은 확인되지만 관수 시각과 날짜별 연속 기록을 "
            "확인해야 정확한 관수 간격을 계산할 수 있습니다."
        )

    else:

        st.warning(
            "관수 기록이 없어 관수 간격을 추천하지 않습니다."
        )

elif "지습" in data.columns:

    soil = data["지습"].dropna()

    if not soil.empty:

        st.metric(
            "평균 토양수분 기록",
            f"{soil.mean():.2f}"
        )

        st.warning(
            "토양수분 자료만으로 관수 간격을 확정할 수 없습니다."
        )

    else:

        st.warning("관수 관련 데이터가 없습니다.")

else:

    st.warning(
        "관수 데이터가 없어 관수 간격을 추천할 수 없습니다."
    )


# ==========================================
# 20. 지역별 비교
# ==========================================

st.divider()

st.subheader("5. 🗺️ 지역별 생육 상태 비교")

if "데이터지역" in data.columns:

    available = [
        c for c in [
            "내부온도",
            "내부습도",
            "열매수",
            "수확량",
            "생장길이"
        ]
        if c in data.columns
    ]

    if available:

        region_summary = data.groupby(
            "데이터지역"
        )[available].mean().round(2).reset_index()

        st.dataframe(
            region_summary,
            use_container_width=True,
            hide_index=True
        )

    else:

        st.info("지역별 비교에 필요한 수치 데이터가 없습니다.")

else:

    st.info("지역 구분 열이 없어 지역별 비교를 수행하지 않습니다.")


# ==========================================
# 21. 분석 안내
# ==========================================

st.divider()

st.subheader("6. 📌 분석 결과 안내")

st.markdown("""
- 분석 결과는 업로드된 실제 관측자료에 기반합니다.
- 수확량이 없으면 열매수 등 실제 존재하는 생육지표를 사용합니다.
- 환경조건 추천은 성과지표 상위 25% 관측자료를 기준으로 계산합니다.
- 생육단계 데이터가 없으면 단계별 분석을 수행하지 않습니다.
- 관수 기록이 충분하지 않으면 관수 간격을 임의로 추천하지 않습니다.
- 데이터가 없는 작물에는 가상의 분석 결과를 표시하지 않습니다.
""")

st.success(
    f"{crop} 데이터 분석이 완료되었습니다."
)
