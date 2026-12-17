# 진로 상담실

## 실행

```powershell
python counsel_server.py
```

브라우저에서 `http://127.0.0.1:8000`을 엽니다. 외부 패키지 설치는 필요하지 않습니다.

## AI 상담 및 진로 분석

Ollama가 `http://localhost:11434`에서 실행 중이어야 하며, `qwen3.5:4b` 모델을 사용합니다. AI 요청에 실패하면 오류를 표시하고 분석 결과를 임의로 만들지 않습니다.

## 저장 데이터

학생별 프로필과 상담 기록은 `student_records/<학번>.json`에 저장됩니다. 브라우저는 최근 프로필과 대화를 `localStorage`에 임시 보관합니다. 기존 `student_profile.json`, `counsel_history.json` 파일은 학번에 자동 연결하지 않고 유지합니다.
