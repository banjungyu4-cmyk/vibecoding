# 학생 진로 상담실

Streamlit 기반 학생 상담 챗봇입니다. OpenRouter의 무료 모델 라우터(`openrouter/free`)를 사용해 상담과 프로필 기반 진로 탐색을 스트리밍으로 제공합니다.

## 로컬 실행

Python 3.10 이상을 설치한 다음 프로젝트 폴더에서 실행합니다.

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

`.streamlit\secrets.toml` 파일을 만들고 OpenRouter API 키를 추가합니다.

```toml
OPENROUTER_API_KEY = "여기에_OpenRouter_API_키"
```

그런 다음 실행합니다.

```powershell
streamlit run counsel_server.py
```

OpenRouter에서 API 키를 발급받아 사용하세요. 앱은 `openrouter/free` 라우터를 사용하며, 무료 모델의 이용 가능 여부와 제한은 OpenRouter 상황에 따라 달라질 수 있습니다.

## Streamlit Community Cloud 배포

1. 코드를 GitHub 저장소에 올립니다. `.streamlit/secrets.toml`과 학생 기록 파일은 저장소에 올리지 마세요.
2. Streamlit Community Cloud에서 **Create app**을 선택하고 저장소와 브랜치를 연결합니다.
3. **Main file path**에 `counsel_server.py`를 지정해 배포합니다.
4. 앱의 **Settings → Secrets**에 다음 TOML을 추가하고 저장합니다.

   ```toml
   OPENROUTER_API_KEY = "여기에_OpenRouter_API_키"
   ```

5. 앱을 재시작한 뒤 상담 질문으로 연결을 확인합니다.

## 개인정보 안내

프로필과 대화 기록은 현재 Streamlit 세션 안에서만 유지되며 앱이 별도 파일이나 데이터베이스에 저장하지 않습니다. 세션 종료나 앱 재시작 시 사라질 수 있습니다. 질문과 프로필 내용은 응답 생성을 위해 OpenRouter로 전송되므로 실명, 학번, 연락처, 민감한 상담 정보는 입력하지 마세요. 이 앱은 전문 상담이나 의료 진단을 대신하지 않습니다.
