
import streamlit as st

# =====================================
# 🌱 SMART FARM AI
# =====================================

st.set_page_config(
    page_title="Smart Farm AI",
    page_icon="🌱",
    layout="wide"
)

# 디자인 설정
st.markdown("""
<style>
.stApp {
    background-color: #f3f8f2;
}
h1 {
    color: #247447;
}
h2, h3 {
    color: #356b4b;
}
</style>
""", unsafe_allow_html=True)

# 메인 화면
st.title("🌱 SMART FARM AI")
st.subheader("AI 기반 스마트팜 작물 재배 관리 시스템")

st.write(
    "작물별 최적의 재배 환경과 관리 방법을 추천하는 스마트팜 플랫폼입니다."
)

st.divider()

# 작물 선택
st.header("🌿 재배 작물 선택")

st.write("현재 재배하고 있거나 재배할 예정인 작물을 선택하세요.")

crops = {
    "🍓 딸기": "딸기",
    "🫑 파프리카": "파프리카",
    "🍅 토마토": "토마토",
    "🥬 상추": "상추",
    "🫐 블루베리": "블루베리"
}

selected_crop = st.selectbox(
    "어떤 작물을 재배하시나요?",
    list(crops.keys())
)

# 생육 단계
st.subheader("🌱 현재 생육 단계")

stage = st.radio(
    "생육 단계를 선택하세요.",
    ["초기 생육", "성장기", "개화기", "수확기"],
    horizontal=True
)

# 선택 완료
if st.button("작물 선택 완료", use_container_width=True):

    st.session_state["selected_crop"] = crops[selected_crop]
    st.session_state["selected_stage"] = stage

    st.success(
        f"{selected_crop} / {stage} 선택이 완료되었습니다!"
    )

    st.balloons()

st.divider()

# 관리 기능 안내
st.header("📊 스마트팜 관리 서비스")

col1, col2 = st.columns(2)

with col1:
    st.info("🌡️ 적정 온도 및 습도 추천")
    st.info("💧 작물별 물주기 주기 추천")

with col2:
    st.info("🦠 병충해 정보 제공")
    st.info("🧪 작물별 등록 농약 및 방제 정보")

st.divider()

st.caption(
    "SMART FARM AI | 똑똑한 농업을 위한 AI 재배 관리 플랫폼"
)
