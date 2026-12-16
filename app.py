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
