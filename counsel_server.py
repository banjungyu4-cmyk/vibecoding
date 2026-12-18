import json
import os
from typing import Dict, Iterator, List

import requests
import streamlit as st


MODEL = "openrouter/free"
API_URL = "https://openrouter.ai/api/v1/chat/completions"
PROFILE_FIELDS = (
    ("grade", "학년", False),
    ("interests", "관심 과목", False),
    ("hobbies", "취미 및 관심 분야", True),
    ("career", "희망 직업", False),
    ("department", "희망 학과", False),
    ("strengths", "강점 과목", False),
    ("activities", "진로 탐구·동아리 활동", True),
    ("concern", "진로 또는 학교생활 고민", True),
)
PROFILE_LABELS = {key: label for key, label, _ in PROFILE_FIELDS}
SYSTEM_PROMPT = """당신은 한국 학생의 진로 탐색과 학교생활 고민을 돕는 친절한 대화 도우미입니다.
학생의 말을 존중하고, 단정하거나 진단하지 말며, 선택지를 함께 살펴보고 작고 실천 가능한 다음 단계를 제안하세요.
정보가 부족하면 필요한 점을 질문하고, 진로·적성·입시 결과를 보장하지 마세요.
전문 상담이나 의료 진단을 대신하지 않습니다. 학생이 자신이나 타인의 안전이 급박하게 위험하다고 말하면 혼자 감당하지 않도록 안내하고, 즉시 믿을 수 있는 보호자·교사와 한국의 긴급 신고 112 또는 119에 연락하도록 권하세요.
실명, 학번, 연락처 등 개인 식별정보를 요청하지 마세요. 한국어로 답변하세요."""


def get_api_key() -> str:
    return os.getenv("OPENROUTER_API_KEY", "").strip()


def profile_message(profile: Dict[str, str]) -> str:
    details = [
        f"- {PROFILE_LABELS[key]}: {value}"
        for key, value in profile.items()
        if key in PROFILE_LABELS and isinstance(value, str) and value.strip()
    ]
    if not details:
        return "학생 프로필 정보가 아직 없습니다."
    return "학생이 제공한 참고 프로필입니다. 필요한 경우에만 참고하세요.\n" + "\n".join(details)


def stream_openrouter(messages: List[Dict[str, str]], api_key: str) -> Iterator[str]:
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "X-Title": "Student Career Counseling",
    }
    payload = {
        "model": MODEL,
        "messages": messages,
        "stream": True,
    }

    with requests.post(
        API_URL,
        headers=headers,
        json=payload,
        stream=True,
        timeout=(15, 120),
    ) as response:
        if not response.ok:
            try:
                body = response.json()
            except ValueError:
                body = {}
            error = body.get("error") if isinstance(body, dict) else None
            message = error.get("message") if isinstance(error, dict) else None
            if not isinstance(message, str) or not message:
                message = response.text[:500] or response.reason
            raise RuntimeError(f"OpenRouter 요청 실패 ({response.status_code}): {message}")

        received_done = False
        for line in response.iter_lines(decode_unicode=False):
            if isinstance(line, bytes):
                line = line.decode("utf-8")
            if not line or not line.startswith("data:"):
                continue
            data = line[5:].strip()
            if data == "[DONE]":
                received_done = True
                break

            event = json.loads(data)
            if not isinstance(event, dict):
                raise ValueError("OpenRouter 응답 형식이 올바르지 않습니다.")
            error = event.get("error")
            if isinstance(error, dict):
                message = error.get("message", "알 수 없는 API 오류")
                raise RuntimeError(f"OpenRouter 오류: {message}")

            choices = event.get("choices")
            if not choices:
                continue
            if not isinstance(choices, list) or not isinstance(choices[0], dict):
                raise ValueError("OpenRouter 응답 형식이 올바르지 않습니다.")
            delta = choices[0].get("delta", {})
            if not isinstance(delta, dict):
                raise ValueError("OpenRouter 응답 형식이 올바르지 않습니다.")
            content = delta.get("content")
            if content is None:
                continue
            if not isinstance(content, str):
                raise ValueError("OpenRouter가 텍스트가 아닌 응답을 반환했습니다.")
            if content:
                yield content

        if not received_done:
            raise RuntimeError("OpenRouter 스트리밍 응답이 완료되기 전에 연결이 종료되었습니다.")


def make_messages(
    profile: Dict[str, str],
    conversation: List[Dict[str, str]],
) -> List[Dict[str, str]]:
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": profile_message(profile)},
    ]
    messages.extend(conversation[-12:])
    return messages


st.set_page_config(page_title="학생 진로 상담실", page_icon="🌱", layout="wide")

if "profile" not in st.session_state:
    st.session_state.profile = {}
if "messages" not in st.session_state:
    st.session_state.messages = []
if "analysis" not in st.session_state:
    st.session_state.analysis = ""
for field, _, _ in PROFILE_FIELDS:
    state_key = f"profile_{field}"
    if state_key not in st.session_state:
        st.session_state[state_key] = st.session_state.profile.get(field, "")

api_key = get_api_key()

st.title("나를 알아가는 진로 상담실")
st.caption("관심과 고민을 정리하고, 다음 한 걸음을 함께 찾아봐요.")
st.warning(
    "이 앱은 전문 상담이나 의료 진단을 대신하지 않습니다. "
    "실명·학번·연락처 등 식별정보나 민감한 내용은 입력하지 마세요. "
    "질문과 프로필은 답변 생성을 위해 OpenRouter로 전송되며, 이 앱은 서버 파일에 저장하지 않습니다."
)

with st.sidebar:
    st.header("나의 프로필")
    st.caption("프로필은 현재 브라우저 세션에서만 사용됩니다.")
    with st.form("profile_form"):
        for field, label, multiline in PROFILE_FIELDS:
            if multiline:
                st.text_area(label, key=f"profile_{field}")
            else:
                st.text_input(label, key=f"profile_{field}")
        if st.form_submit_button("프로필 반영"):
            st.session_state.profile = {
                field: str(st.session_state[f"profile_{field}"]).strip()
                for field, _, _ in PROFILE_FIELDS
            }
            st.session_state.analysis = ""
            st.success("프로필을 현재 세션에 반영했습니다.")

    if st.button("대화 기록 삭제", use_container_width=True):
        st.session_state.messages = []
        st.session_state.analysis = ""
        st.rerun()

    if not api_key:
        st.error("OpenRouter API 키가 설정되지 않았습니다. 배포 설정 안내를 확인해 주세요.")

st.subheader("상담 대화")
if not api_key:
    st.info("API 키를 설정하면 AI 상담을 시작할 수 있습니다.")

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

if st.session_state.messages:
    history_text = "\n\n".join(
        f"{'학생' if message['role'] == 'user' else '상담 도우미'}: {message['content']}"
        for message in st.session_state.messages
    )
    st.download_button(
        "상담 기록 TXT 저장",
        data=history_text,
        file_name="상담_기록.txt",
        mime="text/plain",
    )

question = st.chat_input("진로 또는 학교생활에서 궁금한 점을 적어 주세요.")
if question:
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)

    if not api_key:
        st.error("API 키가 없어 답변을 요청하지 못했습니다.")
    else:
        with st.chat_message("assistant"):
            try:
                answer = st.write_stream(
                    stream_openrouter(
                        make_messages(
                            st.session_state.profile,
                            st.session_state.messages,
                        ),
                        api_key,
                    )
                )
                if not isinstance(answer, str) or not answer.strip():
                    st.error("AI가 빈 답변을 반환했습니다. 잠시 후 다시 시도해 주세요.")
                else:
                    st.session_state.messages.append(
                        {"role": "assistant", "content": answer}
                    )
            except (requests.RequestException, RuntimeError, ValueError) as error:
                st.error(f"답변을 가져오지 못했습니다: {error}")

with st.expander("프로필 기반 진로 탐색"):
    st.caption("프로필을 참고해 관심 분야와 실천 가능한 탐색 활동을 정리합니다.")
    if st.button("진로 탐색 제안 받기", type="primary"):
        if not api_key:
            st.error("OpenRouter API 키가 설정되지 않았습니다.")
        elif not any(
            isinstance(value, str) and value.strip()
            for value in st.session_state.profile.values()
        ):
            st.error("먼저 사이드바에서 프로필을 입력하고 반영해 주세요.")
        else:
            analysis_messages = [
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": (
                        profile_message(st.session_state.profile)
                        + "\n\n위 정보를 바탕으로 다음 항목을 한국어로 정리해 주세요: "
                        "주요 관심 분야, 탐색해 볼 직업·학과, 필요한 역량과 과목, "
                        "고등학생이 시도할 수 있는 구체적인 활동. "
                        "직업 적합성이나 입시 결과를 단정하지 말고, 정보가 부족한 부분은 밝혀 주세요."
                    ),
                },
            ]
            with st.spinner("프로필을 바탕으로 진로 방향을 정리하고 있습니다."):
                try:
                    analysis = st.write_stream(
                        stream_openrouter(analysis_messages, api_key)
                    )
                    if not isinstance(analysis, str) or not analysis.strip():
                        st.error("AI가 빈 분석 결과를 반환했습니다. 잠시 후 다시 시도해 주세요.")
                    else:
                        st.session_state.analysis = analysis
                except (requests.RequestException, RuntimeError, ValueError) as error:
                    st.error(f"진로 분석을 가져오지 못했습니다: {error}")

    if st.session_state.analysis:
        st.markdown(st.session_state.analysis)

st.caption(
    "무료 모델의 이용 가능 여부와 응답 속도는 OpenRouter의 모델 상황에 따라 달라질 수 있습니다."
)
