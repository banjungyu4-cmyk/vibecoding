import http.server
import json
import os
import urllib.request

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
RECORDS_DIR = os.path.join(BASE_DIR, "student_records")


def save_json(filename, data):
    with open(os.path.join(BASE_DIR, filename), "w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)


def load_json(filename, default):
    path = os.path.join(BASE_DIR, filename)
    try:
        with open(path, encoding="utf-8") as file:
            return json.load(file)
    except FileNotFoundError:
        save_json(filename, default)
        return default


def validate_student_id(value):
    if not isinstance(value, str):
        raise ValueError("학번을 입력해 주세요.")
    student_id = value.strip()
    if not 1 <= len(student_id) <= 20 or not student_id.isascii() or not student_id.isdigit():
        raise ValueError("학번은 1~20자리 숫자로 입력해 주세요.")
    return student_id


def validate_student_name(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("이름을 입력해 주세요.")
    name = value.strip()
    if len(name) > 80:
        raise ValueError("이름은 80자 이내로 입력해 주세요.")
    return name


def load_student_record(student_id):
    try:
        with open(os.path.join(RECORDS_DIR, student_id + ".json"), encoding="utf-8") as file:
            return json.load(file)
    except FileNotFoundError:
        return None


def save_student_record(record):
    os.makedirs(RECORDS_DIR, exist_ok=True)
    path = os.path.join(RECORDS_DIR, record["student_id"] + ".json")
    with open(path, "w", encoding="utf-8") as file:
        json.dump(record, file, ensure_ascii=False, indent=2)


def validate_student_record(record, student_id):
    if (
        not isinstance(record, dict)
        or record.get("student_id") != student_id
        or not isinstance(record.get("name"), str)
        or not isinstance(record.get("profile"), dict)
        or not isinstance(record.get("history"), list)
    ):
        raise ValueError("학생 기록 파일의 형식이 올바르지 않습니다.")


def ask_ollama(messages, json_format=False):
    payload = {
        "model": "qwen3.5:4b",
        "stream": False,
        "messages": messages,
    }
    if json_format:
        payload["format"] = "json"
    request = urllib.request.Request(
        "http://localhost:11434/api/chat",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=180) as response:
        result = json.loads(response.read().decode("utf-8"))
    message = result.get("message") if isinstance(result, dict) else None
    content = message.get("content") if isinstance(message, dict) else None
    if not isinstance(content, str):
        raise ValueError("Invalid Ollama response")
    return content


class CounselHandler(http.server.BaseHTTPRequestHandler):
    def respond(self, data, status=200, content_type="application/json; charset=utf-8"):
        body = data if isinstance(data, bytes) else json.dumps(
            data, ensure_ascii=False
        ).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/":
            try:
                with open(os.path.join(BASE_DIR, "counsel_bot.html"), "rb") as file:
                    self.respond(file.read(), content_type="text/html; charset=utf-8")
            except FileNotFoundError:
                self.respond({"error": "counsel_bot.html not found"}, 404)
            return

        filename = {
            "/api/profile": "student_profile.json",
            "/api/history": "counsel_history.json",
        }.get(self.path)
        if filename is None:
            self.respond({"error": "Not found"}, 404)
            return
        try:
            self.respond(load_json(filename, {} if filename == "student_profile.json" else []))
        except (OSError, json.JSONDecodeError) as error:
            self.respond({"error": str(error)}, 500)

    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 1_000_000:
                raise ValueError("Invalid request body size")
            data = json.loads(self.rfile.read(length).decode("utf-8"))
        except (ValueError, UnicodeDecodeError) as error:
            self.respond({"error": str(error)}, 400)
            return

        if self.path == "/api/student/lookup":
            self.lookup_student(data)
            return

        if self.path == "/api/history/clear":
            self.clear_history(data)
            return

        if self.path == "/api/analysis":
            self.analyze_career(data)
            return

        if self.path == "/api/profile":
            self.save_profile(data)
            return

        if self.path != "/api/counsel":
            self.respond({"error": "Not found"}, 404)
            return
        question = data.get("question") if isinstance(data, dict) else None
        if not isinstance(question, str) or not question.strip():
            self.respond({"error": "A non-empty question is required"}, 400)
            return

        student_id = data.get("student_id") if isinstance(data, dict) else None
        record = None
        try:
            if student_id is None:
                profile = load_json("student_profile.json", {})
                history = load_json("counsel_history.json", [])
            else:
                student_id = validate_student_id(student_id)
        except ValueError as error:
            self.respond({"error": str(error)}, 400 if student_id is not None else 500)
            return
        except (OSError, json.JSONDecodeError) as error:
            self.respond({"error": str(error)}, 500)
            return
        if student_id is not None:
            try:
                record = load_student_record(student_id)
                if record is None:
                    self.respond({"error": "학번을 먼저 조회해 주세요."}, 404)
                    return
                validate_student_record(record, student_id)
                profile = record["profile"]
                history = record["history"]
            except (OSError, ValueError, json.JSONDecodeError) as error:
                self.respond({"error": str(error)}, 500)
                return
        if not isinstance(history, list):
            self.respond({"error": "상담 기록의 형식이 올바르지 않습니다."}, 500)
            return

        try:
            answer = ask_ollama([
                {
                    "role": "system",
                    "content": "학생 프로필을 참고해 친절하게 상담하세요.\n학생 프로필:\n"
                    + json.dumps(profile, ensure_ascii=False),
                },
                {"role": "user", "content": question.strip()},
            ])
        except (OSError, ValueError, json.JSONDecodeError) as error:
            self.respond({"error": str(error)}, 502)
            return

        timestamp = self.date_time_string()
        history.append({
            "timestamp": timestamp,
            "question": question.strip(),
            "answer": answer,
        })
        try:
            if record is None:
                save_json("counsel_history.json", history)
            else:
                save_student_record(record)
            self.respond({"answer": answer, "timestamp": timestamp})
        except OSError as error:
            self.respond({"error": str(error)}, 500)

    def lookup_student(self, data):
        if not isinstance(data, dict):
            self.respond({"error": "Invalid request"}, 400)
            return
        try:
            student_id = validate_student_id(data.get("student_id"))
            name = validate_student_name(data.get("name"))
            profile = data.get("profile", {})
            if not isinstance(profile, dict):
                raise ValueError("프로필 형식이 올바르지 않습니다.")
        except ValueError as error:
            self.respond({"error": str(error)}, 400)
            return

        try:
            record = load_student_record(student_id)
            exists = record is not None
            if exists:
                validate_student_record(record, student_id)
                if record.get("name") != name:
                    self.respond({"error": "학번과 이름이 저장된 정보와 일치하지 않습니다."}, 409)
                    return
            else:
                record = {
                    "student_id": student_id,
                    "name": name,
                    "profile": profile,
                    "history": [],
                }
            save_student_record(record)
            self.respond({"exists": exists, "record": record})
        except (OSError, ValueError, json.JSONDecodeError) as error:
            self.respond({"error": str(error)}, 500)

    def save_profile(self, data):
        if not isinstance(data, dict) or "student_id" not in data:
            try:
                save_json("student_profile.json", data)
                self.respond({"ok": True})
            except OSError as error:
                self.respond({"error": str(error)}, 500)
            return
        try:
            student_id = validate_student_id(data.get("student_id"))
            name = validate_student_name(data.get("name"))
            profile = data.get("profile")
            if not isinstance(profile, dict):
                raise ValueError("프로필 형식이 올바르지 않습니다.")
        except ValueError as error:
            self.respond({"error": str(error)}, 400)
            return

        try:
            record = load_student_record(student_id)
            if record is None:
                self.respond({"error": "학번을 먼저 조회해 주세요."}, 404)
                return
            validate_student_record(record, student_id)
            record["name"] = name
            record["profile"] = profile
            save_student_record(record)
            self.respond({"ok": True})
        except (OSError, ValueError, json.JSONDecodeError) as error:
            self.respond({"error": str(error)}, 500)

    def clear_history(self, data):
        if not isinstance(data, dict):
            self.respond({"error": "Invalid request"}, 400)
            return
        try:
            student_id = validate_student_id(data.get("student_id"))
        except ValueError as error:
            self.respond({"error": str(error)}, 400)
            return
        try:
            record = load_student_record(student_id)
            if record is None:
                self.respond({"error": "학번을 먼저 조회해 주세요."}, 404)
                return
            validate_student_record(record, student_id)
            record["history"] = []
            save_student_record(record)
            self.respond({"ok": True})
        except (OSError, ValueError, json.JSONDecodeError) as error:
            self.respond({"error": str(error)}, 500)

    def analyze_career(self, data):
        if not isinstance(data, dict):
            self.respond({"error": "Invalid request"}, 400)
            return
        try:
            student_id = validate_student_id(data.get("student_id"))
        except ValueError as error:
            self.respond({"error": str(error)}, 400)
            return
        try:
            record = load_student_record(student_id)
            if record is None:
                self.respond({"error": "학번을 먼저 조회해 주세요."}, 404)
                return
            validate_student_record(record, student_id)
            profile = record["profile"]
        except (OSError, ValueError, json.JSONDecodeError) as error:
            self.respond({"error": str(error)}, 500)
            return

        if not any(isinstance(value, str) and value.strip() for value in profile.values()):
            self.respond({"error": "진로 분석을 위해 프로필 정보를 먼저 입력해 주세요."}, 400)
            return
        prompt = (
            "학생 프로필에 근거해 진로 탐색을 돕는 분석을 작성하세요. "
            "직업 적합성을 단정하지 말고, 정보가 부족한 항목은 부족하다고 표시하세요. "
            "한국어 JSON 객체만 반환하고 키는 interests, career_fields, departments, "
            "skills_subjects, activities로 하세요. 각 값은 읽기 쉬운 짧은 문자열 또는 문자열 배열입니다.\n"
            "학생 프로필:\n" + json.dumps(profile, ensure_ascii=False)
        )
        try:
            answer = ask_ollama([
                {"role": "system", "content": "주어진 학생 정보로 신중하고 구체적인 진로 분석을 작성하세요."},
                {"role": "user", "content": prompt},
            ], json_format=True)
            result = json.loads(answer)
            if not isinstance(result, dict):
                raise ValueError("AI 분석 결과 형식이 올바르지 않습니다.")
            analysis = {}
            for key in ("interests", "career_fields", "departments", "skills_subjects", "activities"):
                value = result.get(key)
                if isinstance(value, list) and all(isinstance(item, str) for item in value):
                    value = "\n".join("- " + item for item in value)
                if not isinstance(value, str) or not value.strip():
                    raise ValueError("AI 분석 결과에 필요한 항목이 없습니다.")
                analysis[key] = value.strip()
            self.respond({"analysis": analysis})
        except (OSError, ValueError, json.JSONDecodeError) as error:
            self.respond({"error": str(error)}, 502)


if __name__ == "__main__":
    print("Serving on http://127.0.0.1:8000")
    http.server.HTTPServer(("127.0.0.1", 8000), CounselHandler).serve_forever()