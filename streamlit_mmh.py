import random
import streamlit as st

st.set_page_config(page_title="중앙고 점심 룰렛", layout="centered")
st.title("중앙고 오늘의 점심 & 행운 룰렛")
st.caption("기분과 매운맛을 고르고 오늘의 행운을 뽑아 보세요.")
st.caption("메뉴는 예시입니다. 실제 급식과 알레르기 정보는 학교 급식표를 확인하세요.")

mood = st.radio("오늘 컨디션은 어떤가요?", ["피곤함", "보통", "최고"], horizontal=True)
spice = st.radio("매운맛 선호도", ["상관없음", "순한 맛", "매운 맛"], horizontal=True)
menus = [
    ("김치볶음밥 & 계란후라이 (맵지 않게)", "순한 맛"),
    ("돈까스 정식", "순한 맛"),
    ("마라탕", "매운 맛"),
    ("떡볶이 & 순대", "매운 맛"),
    ("제육덮밥", "매운 맛"),
]
cheers = ["오늘도 1% 성장 중!", "조금 느려도 끝까지 가면 승리!", "코딩은 복붙이 아니라 실험이다!"]
colors = ["인디고 블루", "민트 그린", "선셋 오렌지", "라벤더 퍼플"]

if st.button("오늘의 추천 뽑기!", type="primary"):
    candidates = [name for name, level in menus if spice == "상관없음" or level == spice]
    st.session_state.result = (mood, random.choice(candidates), random.choice(cheers), random.choice(colors))
    st.balloons()

if "result" in st.session_state:
    chosen_mood, menu, cheer, color = st.session_state.result
    st.subheader("오늘의 추천 결과")
    st.success(f"추천 메뉴: **{menu}**")
    st.info(f"{chosen_mood}인 나에게: **{cheer}**")
    st.warning(f"오늘의 행운 색상: **{color}**")
