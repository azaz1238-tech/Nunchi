# 눈치 API 명세서

> 대상: 팀원 전원 | 작성일: 2026-12-28 | 상태: **팀 확정 전 초안**
> 바탕 문서: [요구사항 명세서](REQUIREMENTS.md), [DB 설계서](DB_DESIGN.md)

화면(React)과 서버(FastAPI)가 주고받는 방식입니다. MVP(~1/6)에 필요한 API 17개만 있습니다.

- **[제안]:** 아직 팀이 확인하지 않은 내용입니다. 확인하면 표시를 지웁니다.
- 약속을 바꿀 때는 이 문서를 먼저 고치고 팀에 알립니다.
- 만든 API는 서버를 켜고 <http://localhost:8000/docs>에서 직접 불러 볼 수 있습니다.

## 1. 공통 규칙

- **로그인:** 로그인하면 서버가 토큰(JWT)을 HttpOnly 쿠키로 심습니다. 브라우저가 쿠키를 자동으로 보내므로 화면은 토큰을 다루지 않습니다.
- **화면에서 부르는 주소:** `http://localhost:8000`이 아니라 `/api/...`로 부릅니다. Vite 프록시를 거쳐야 쿠키가 그대로 붙습니다.
- **사용자:** 서버는 누가 요청했는지를 토큰으로만 판단합니다. 화면이 보낸 사용자 번호를 믿지 않습니다.
- **시각:** 한국 시간, `2027-01-06T14:00:00` 형식입니다. 시간대 표시는 붙이지 않습니다.
- **번호:** 사용자는 `"USR_020"` 같은 글자이고, 나머지는 숫자입니다.

### 오류 [제안]

```json
{"detail": {"code": "NOT_OWNER", "message": "카드 주인만 처리할 수 있어요"}}
```

화면은 `code`로 상황을 구분하고 `message`를 보여줍니다.

| 상태 | `code` | 뜻 |
| --- | --- | --- |
| 401 | `LOGIN_FAILED` | 아이디나 비밀번호가 틀림. 어느 쪽인지 알리지 않음 |
| 401 | `NOT_LOGGED_IN` | 토큰이 없거나 만료됨. 로그인 화면으로 보냄 |
| 403 | `NOT_MEMBER` | 참여하지 않은 방 |
| 403 | `NOT_OWNER` | 내 카드가 아님 |
| 404 | `NOT_FOUND` | 대상이 없음 |
| 409 | `ALREADY_HANDLED` | 이미 넣었거나 닫은 카드 |
| 409 | `EVENT_CONFLICT` | 내 일정과 겹침 |
| 422 | `MISSING_FIELDS` | 제목, 날짜, 시간 중 빠진 것이 있음 |
| 422 | `INVALID_RANGE` | 달력을 볼 기간의 시작 날짜가 끝 날짜보다 늦음. 등록할 일정의 끝나는 시간이 시작 시간보다 늦지 않음 |
| 422 | `UNSUPPORTED_INTENT` | 일정 등록이 아니어서 카드를 만들 수 없음 |
| 503 | `AI_UNAVAILABLE` | AI가 실패했거나 30초를 넘김. AI를 부르는 API에서만 나옴 |

보낸 값의 형식이 틀리면 FastAPI의 기본 422가 나갑니다. 이때 `detail`은 목록이고 `code`가 없습니다.

## 2. API 목록

| # | 주소 | 하는 일 | 쓸 수 있는 사람 | 서버 담당 |
| --- | --- | --- | --- | --- |
| 1 | `POST /api/auth/login` | 로그인 | 누구나 | 최진영 |
| 2 | `GET /api/auth/me` | 내 정보 | 본인 | 최진영 |
| 3 | `POST /api/auth/logout` | 로그아웃 | 누구나 | 최진영 |
| 4 | `GET /api/rooms` | 내 채팅방과 안 읽은 개수 | 본인 | 최진영 |
| 5 | `GET /api/rooms/{id}/members` | 참여자 목록 | 방 참여자 | 최진영 |
| 6 | `GET /api/rooms/{id}/messages` | 메시지 불러오기 | 방 참여자 | 최진영 |
| 7 | `POST /api/rooms/{id}/messages` | 메시지 보내기 | 방 참여자 | 최진영 |
| 8 | `PUT /api/rooms/{id}/read` | 읽은 위치 저장 | 방 참여자 | 최진영 |
| 9 | `POST /api/rooms/{id}/check` | **AI** 점검 카드 | 방 참여자 | 서승범 |
| 10 | `POST /api/requests` | **AI** 확인 카드 만들기 | 그 메시지가 있는 방의 참여자 | 서승범 |
| 11 | `GET /api/requests?status=pending` | 내 확인 카드 | 본인 | 서승범 |
| 12 | `PATCH /api/requests/{id}` | 고치기 | 카드 주인 | 서승범 |
| 13 | `POST /api/requests/{id}/approve` | 넣기 | 카드 주인 | 서승범 |
| 14 | `POST /api/requests/{id}/close` | 닫기 | 카드 주인 | 서승범 |
| 15 | `GET /api/events?from=&to=` | 개인 달력 | 본인 | 양준석 |
| 16 | `POST /api/events` | 일정 직접 등록 | 본인 | 양준석 |
| 17 | `POST /api/ai/questions` | **AI** 문서 질문 | 로그인한 사람 | 양준석 |

**AI** 표시가 있는 API는 사용자가 버튼을 눌렀을 때만 부릅니다. 나머지는 AI가 멈춰도 동작해야 합니다.

## 3. 로그인

**1. `POST /api/auth/login`**

```json
{"login_id": "USR_020", "password": "..."}
```

쿠키를 심고 내 정보를 돌려줍니다. 응답에 토큰을 넣지 않습니다.

```json
{"user_id": "USR_020", "name": "...", "role": "Employee", "department": "...", "max_security_level": 2}
```

**2. `GET /api/auth/me`** 1번과 같은 모양을 돌려줍니다. 화면을 새로 열 때 로그인되어 있는지 확인하는 데 씁니다.

**3. `POST /api/auth/logout`** 보내는 값이 없습니다. 쿠키를 지우고 204를 돌려줍니다. 로그인하지 않았어도 204입니다.

**쿠키 설정**

| 항목 | 값 |
| --- | --- |
| 이름 | `nunchi_token` |
| 옵션 | `HttpOnly`, `SameSite=Lax`, `Path=/`. 개발 환경은 http라서 `Secure`를 끕니다 |
| 유효 시간 | `.env`의 `ACCESS_TOKEN_EXPIRE_MINUTES` |

- 서버에서 로그인한 사용자는 `backend/app/deps.py`의 `get_current_user`로 확인합니다. 모두 이 함수를 함께 씁니다.
- 토큰에는 사용자 번호와 만료 시각만 넣습니다. 직급과 등급은 요청마다 DB에서 읽어, 관리자가 바꾸면 바로 적용됩니다.
- 같은 브라우저의 탭들은 로그인을 함께 씁니다. 두 사람으로 시험할 때는 일반 창과 시크릿 창을 나눠 씁니다.

## 4. 채팅

채팅방은 미리 만들어 둡니다. 방을 만드는 API는 없습니다.

5~8번은 참여하지 않은 방이면 403(`NOT_MEMBER`)을 돌려줍니다. 없는 방도 똑같이 답합니다.

**4. `GET /api/rooms`** 목록으로 돌려줍니다.

```json
[{"id": 1, "name": "디자인팀", "type": "team", "unread_count": 3,
  "last_message": {"sender_name": "...", "content": "디자인 회의 해요", "created_at": "2027-01-04T10:00:00"}}]
```

- 팀·프로젝트 방이 먼저, 1:1 대화가 뒤에 옵니다.
- 1:1 대화(`dm`)는 서버가 `name`에 상대방 이름을 넣습니다.
- `unread_count`는 다른 사람이 보낸 메시지만 셉니다.
- `last_message`는 방의 마지막 메시지이며, 메시지가 없으면 `null`입니다.

**5. `GET /api/rooms/{id}/members`**

```json
[{"user_id": "USR_020", "name": "..."}]
```

**6. `GET /api/rooms/{id}/messages`** 오래된 것부터 돌려줍니다.

```json
[{"id": 10, "sender_id": "USR_020", "sender_name": "...", "content": "디자인 회의 해요", "created_at": "2027-01-04T10:00:00"}]
```

| 부르는 때 | 붙이는 값 |
| --- | --- |
| 방에 처음 들어감 | 없음. 최근 50개 |
| 새 메시지 확인 (3초마다) | `?after_id=10` |
| 위로 올려 지난 메시지 보기 | `?before_id=10` |

어느 경우든 한 번에 최대 50개입니다. `after_id`는 그 번호 다음 메시지부터 돌려주므로, 50개를 받으면 마지막 번호로 이어서 부릅니다.

**7. `POST /api/rooms/{id}/messages`** 저장한 메시지를 6번과 같은 모양으로 돌려줍니다.

```json
{"content": "디자인 회의 해요"}
```

`content`는 앞뒤 공백을 지운 뒤 1~1,000자여야 합니다.

**8. `PUT /api/rooms/{id}/read`** 성공하면 내용 없이 204를 돌려줍니다.

```json
{"last_read_message_id": 10}
```

읽은 위치는 앞으로만 움직입니다. 그 방에 없는 메시지 번호면 404(`NOT_FOUND`)를 돌려줍니다.

## 5. 메시지 어시스턴트

점검 카드와 확인 카드는 아래 모양을 함께 씁니다.

```json
{
  "intent": "schedule_create",
  "entities": {
    "title": "디자인 회의",
    "date": "2027-01-06",
    "time": null,
    "end_time": null,
    "attendees": null
  },
  "target": {"scope": "personal", "department": null, "project_id": null},
  "missing_fields": ["time", "attendees"],
  "notice": null
}
```

| 값 | 누가 채우나 |
| --- | --- |
| `intent` | AI. 요청 종류 |
| `entities` | AI. 못 찾은 값은 `null`이고, 없는 값을 만들지 않습니다. `attendees`는 이름 목록입니다 |
| `end_time` | 말했으면 AI, 말하지 않았으면 서버가 시작 + 1시간으로 채웁니다. 시작 시간도 없으면 `null`입니다 |
| `target` | 서버. 넣을 곳이며 MVP는 `personal`로 고정합니다. 팀과 프로젝트는 1/11에 붙입니다 |
| `missing_fields` | 코드. `title`, `date`, `time`, `attendees` 중 빠진 것만 담습니다 |
| `notice` | 코드. 지원하지 않는 요청일 때 보여줄 안내 문구이고, 아니면 `null`입니다 |

`end_time`이 `time`보다 빠르면 다음 날 끝나는 일정으로 봅니다. 둘이 같으면 말하지 않은 것으로 보고 1시간 뒤로 채웁니다. [제안]

**9. `POST /api/rooms/{id}/check`** 쓰던 문장을 점검합니다.

```json
{"content": "1월 6일에 디자인 회의 해요"}
```

위의 모양에 겹치는 일정을 더해 돌려줍니다. **결과를 저장하지 않고 메시지도 보내지 않습니다.** 사용자가 보내기를 고르면 화면이 7번을 부릅니다.

```json
{"conflicts": [{"id": 3, "title": "...", "start_at": "2027-01-06T14:00:00", "end_at": "2027-01-06T15:00:00"}]}
```

- `conflicts`는 코드가 찾은 겹치는 내 일정입니다. 13번의 409와 모양이 같고, 남의 일정은 넣지 않습니다.
- 겹치는 일정이 없거나, 날짜나 시간이 빠졌거나, 일정 등록이 아니면 빈 목록 `[]`입니다.

**10. `POST /api/requests`** 메시지 옆 "일정으로 만들기" 버튼을 누르면 부릅니다.

```json
{"message_id": 10}
```

위의 모양에 아래 값을 더한 확인 카드를 돌려줍니다.

```json
{"id": 5, "status": "pending", "source_message": {"id": 10, "content": "..."}}
```

- 카드만 저장하고 달력에는 넣지 않습니다. 버튼을 누른 사람이 카드 주인입니다.
- 같은 메시지로 만든 내 `pending` 카드가 있으면 새로 만들지 않고 그 카드를 돌려줍니다. [제안]
- MVP에서는 일정 등록(`schedule_create`)만 카드를 만듭니다. 다른 요청은 422 `UNSUPPORTED_INTENT`와 안내 문구를 돌려줍니다.

**11. `GET /api/requests?status=pending`** 확인 카드 목록을 최근에 만든 것부터 돌려줍니다. 남의 카드는 나오지 않습니다.

**12. `PATCH /api/requests/{id}`** `entities` 전체를 보내면, `missing_fields`를 다시 계산해 바뀐 카드를 돌려줍니다.

```json
{"entities": {"title": "디자인 회의", "date": "2027-01-06", "time": "14:00", "end_time": "15:00", "attendees": null}}
```

제목은 200자까지입니다. [제안]

**13. `POST /api/requests/{id}/approve`** 넣기

```json
{"ignore_conflict": false}
```

```json
{"event_id": 7}
```

- 일정 저장과 카드 상태 변경을 한 번에 처리합니다. 둘 중 하나만 되는 일은 없습니다.
- 제목, 날짜, 시간이 없으면 넣지 않습니다. 참석자는 없어도 됩니다.
- MVP에서는 카드 주인의 달력에만 들어갑니다. 참석자 초대는 1/7에 붙습니다.
- 내 일정과 겹치면 넣지 않고 409를 돌려줍니다. 본인이 그래도 넣겠다고 하면 `ignore_conflict: true`로 다시 보냅니다.

```json
{"detail": {"code": "EVENT_CONFLICT", "message": "겹치는 일정이 있어요",
  "conflicts": [{"id": 3, "title": "...", "start_at": "2027-01-06T14:00:00", "end_at": "2027-01-06T15:00:00"}]}}
```

**14. `POST /api/requests/{id}/close`** 보내는 값이 없습니다. 성공하면 204를 돌려줍니다.

> **저장할 때:** `target`은 `requests` 테이블에 컬럼이 없어 `entities` JSON 안에 함께 넣습니다. API로 내보낼 때는 위 모양처럼 꺼내서 보냅니다.

## 6. 달력

**15. `GET /api/events?from=2027-01-01&to=2027-01-31`** 두 날짜를 포함해 그 사이의 내 일정을 돌려줍니다.

```json
[{"id": 7, "title": "디자인 회의", "start_at": "2027-01-06T14:00:00", "end_at": "2027-01-06T15:00:00", "scope": "personal"}]
```

- 먼저 시작하는 일정부터 돌려줍니다. 자정을 넘는 일정은 시작한 날에만 나옵니다.
- 시간은 내가 수락한 시간입니다. 초대에 아직 답하지 않았거나 거절한 일정은 나오지 않습니다.
- `from`이 `to`보다 늦으면 422 `INVALID_RANGE`를 돌려줍니다.

**16. `POST /api/events`** AI를 부르지 않습니다. MVP에서는 개인 일정만 만듭니다. 만든 일정을 15번과 같은 모양으로 돌려주고, 겹칠 때는 13번과 같습니다.

```json
{"title": "디자인 회의", "start_at": "2027-01-06T14:00:00", "end_at": "2027-01-06T15:00:00", "ignore_conflict": false}
```

- `title`은 앞뒤 공백을 지운 뒤 1~200자여야 합니다.
- 시간은 한국 시간이며 초까지 저장합니다. `Z`나 `+09:00`이 붙은 값은 기본 422로 거절합니다.
- 자정을 넘는 일정은 화면이 `end_at`에 다음 날 날짜를 넣어 보냅니다. `end_at`이 `start_at`보다 늦지 않으면 422 `INVALID_RANGE`를 돌려줍니다.

## 7. AI 질문

**17. `POST /api/ai/questions`**

```json
{"question": "..."}
```

```json
{"result": "answered", "answer": "...", "sources": [{"title": "..."}]}
```

| `result` | 뜻 | `sources` |
| --- | --- | --- |
| `answered` | 답변 | 있음 |
| `sanitized` | 개인정보를 가리고 답변 | 있음 |
| `blocked` | 공격이거나 마지막 검사에 걸려 차단 | 빈 목록 |
| `refused` | 이유를 설명하고 거절 | 빈 목록 |
| `not_found` | "볼 수 있는 문서에서 찾지 못했어요. 관련 문서가 없거나 볼 권한이 없을 수 있어요." | 빈 목록 |

- 질문은 1~1,000자입니다. 비었거나 더 길면 422입니다. [제안]
- 화면에는 항상 `answer`를 보여줍니다. 차단과 거절도 오류가 아니라 200으로 돌려줍니다.
- 문서가 없을 때와 권한이 없을 때를 구분하지 않고 `not_found`로 답합니다. 구분하면 볼 수 없는 문서가 있다는 사실이 드러납니다.
- 찾은 문서에 답이 없을 때도 같은 문구로 답합니다. 문구는 코드가 정하고 Claude가 바꾸지 않습니다.
- 권한 밖 문서의 제목과 내용은 어떤 응답에도 넣지 않습니다.

## 8. 아직 넣지 않은 API

MVP 뒤에 만드는 기능은 시작하기 전에 이 문서에 추가합니다. 일정 초대와 알림, 가능한 시간 제안, 답장 추천, 팀·프로젝트 탭, 채팅방 요약, 일정 변경, 처리 이력과 관리자 기록, 공지사항, 채팅방 순서와 숨김입니다.
