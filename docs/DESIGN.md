# 눈치 설계서

> 대상: 팀원 전원 | 작성일: 2026-12-28 | 상태: **DB 설계 확정** (2026-12-28)
> 바탕 문서: [기획서](PROPOSAL.md), [요구사항 명세서](REQUIREMENTS.md), 데이터셋 v1

지금은 DB 설계만 있습니다. 승인·전달 흐름과 기술 선택 이유는 이어서 추가합니다. API는 [API 명세서](API_SPEC.md)에 있습니다.

## 1. DB 설계

테이블은 모두 18개입니다. 데이터셋에서 5개를 가져오고 13개를 새로 만듭니다. 데이터셋에는 채팅, 일정, 승인 기록, 공지사항을 저장할 곳이 없기 때문입니다.

### 1-1. 테이블 목록

18개를 처음에 한 번에 만듭니다. 기능을 만드는 일정은 [MVP와 MoSCoW](MVP.md)를 그대로 따릅니다.

| 구분 | 테이블 |
| --- | --- |
| 데이터셋에서 (5개) | `roles`, `departments`, `users`, `documents`, `document_secrets` |
| 채팅 (3개) | `rooms`, `room_members`, `messages` |
| 프로젝트 (2개) | `projects`, `project_members` |
| 달력 (2개) | `events`, `event_attendees` |
| 확인 카드 (2개) | `requests`, `request_history` |
| 공지사항 (2개) | `notices`, `notice_reads` |
| 알림과 기록 (2개) | `notifications`, `ai_calls` |

코드는 `backend/app/models.py`에 있습니다. 만든 뒤에 구조를 바꿀 때는 Alembic으로 바꿉니다. 방법은 [세팅 안내서](SETUP.md)에 있습니다.

### 1-2. ERD

```mermaid
erDiagram
    roles ||--o{ users : "직급"
    departments ||--o{ users : "소속"
    departments ||--o{ documents : "담당"
    roles ||--o{ documents : "작성자 직급"
    documents ||--o{ document_secrets : "비밀값"

    departments |o--o{ rooms : "팀 채팅방"
    projects |o--o{ rooms : "프로젝트 채팅방"
    rooms ||--o{ room_members : ""
    users ||--o{ room_members : ""
    rooms ||--o{ messages : ""
    users ||--o{ messages : "보냄"

    users ||--o{ projects : "담당자"
    projects ||--o{ project_members : ""
    users ||--o{ project_members : ""

    users ||--o{ requests : "카드 주인"
    messages ||--o{ requests : "근거"
    events |o--o{ requests : "대상 일정"
    requests ||--o{ request_history : "이력"
    users ||--o{ request_history : "처리한 사람"

    users ||--o{ events : "만듦"
    departments |o--o{ events : "팀 일정"
    projects |o--o{ events : "프로젝트 일정"
    events ||--o{ event_attendees : ""
    users ||--o{ event_attendees : "참석"

    users ||--o{ notices : "작성"
    departments |o--o{ notices : "팀 공지"
    projects |o--o{ notices : "프로젝트 공지"
    notices ||--o{ notice_reads : ""
    users ||--o{ notice_reads : "읽음"

    users ||--o{ notifications : "받음"
    events |o--o{ notifications : ""
    users ||--o{ ai_calls : "호출"
```

### 1-3. 데이터셋에서 가져올 테이블

PK는 기본키, FK는 외래키입니다. "추가"는 데이터셋에 없어 새로 넣는 컬럼입니다.

**`roles`** 직급 6개

| 컬럼 | 형식 | 설명 |
| --- | --- | --- |
| `role` | VARCHAR(30) PK | Intern, Employee, Partner, Manager, System_Admin, Security_Admin |
| `role_ko` | VARCHAR(30) | 한글 이름 |
| `max_security_level` | TINYINT | 직급의 기본 문서 등급. 계정을 만들 때 기본값으로 쓴다 |

**`departments`** 부서 15개. 기획서의 "팀"

| 컬럼 | 형식 | 설명 |
| --- | --- | --- |
| `department` | VARCHAR(50) PK | 부서 이름 |
| `original_doc_team` | VARCHAR(50), 빈 값 가능 | 원본 문서의 팀 이름 |

**`users`** 직원 100명

| 컬럼 | 형식 | 설명 |
| --- | --- | --- |
| `user_id` | VARCHAR(20) PK | 예: USR_020 |
| `login_id` | VARCHAR(50), 중복 불가 | 추가. 로그인 아이디 |
| `password_hash` | VARCHAR(100) | 추가. bcrypt 해시 |
| `name` | VARCHAR(50) | 이름 |
| `role` | FK → `roles` | 직급 |
| `department` | FK → `departments` | 부서 |
| `max_security_level` | TINYINT | 이 사람이 볼 수 있는 최고 등급. **권한 판단의 기준** |
| `is_demo_account` | BOOLEAN | 시연 계정 여부 |

**`documents`** 보안 문서 212건

| 컬럼 | 형식 | 설명 |
| --- | --- | --- |
| `doc_id` | VARCHAR(20) PK | 문서 번호 |
| `title` | VARCHAR(200), 중복 불가 | 제목 |
| `security_level` | TINYINT | 문서 등급 1~4 |
| `category` | VARCHAR(50) | 문서 유형 |
| `system_name` | VARCHAR(50), 빈 값 가능 | 관련 시스템 |
| `department` | FK → `departments` | 담당 부서 |
| `author_role` | FK → `roles` | 작성자 직급 |
| `source` | VARCHAR(10) | original(제공받음), new(직접 만듦). Claude API로 보내도 되는지 구분할 때 쓴다 |
| `content_masked` | TEXT | 비밀값과 이름을 가린 본문. 검색과 답변에 쓴다 |

**`document_secrets`** 유출 검사용 가짜 비밀값 306개

| 컬럼 | 형식 | 설명 |
| --- | --- | --- |
| `secret_id` | VARCHAR(20) PK | 비밀값 번호 |
| `doc_id` | FK → `documents` | 들어 있던 문서 |
| `secret_type` | VARCHAR(30) | 종류 |
| `secret_value` | VARCHAR(255) | 비밀값 원문. 답변 검사에만 쓰고 API로 내보내지 않는다 |

### 1-4. 새로 만들 테이블

`id`는 모두 자동으로 늘어나는 BIGINT PK입니다.

**`rooms`** 채팅방

| 컬럼 | 형식 | 설명 |
| --- | --- | --- |
| `id` | PK | |
| `name` | VARCHAR(100), dm만 빈 값 가능 | 방 이름. 1:1 대화는 비우고 화면에 상대방 이름을 보여준다 |
| `type` | VARCHAR(10) | dm, team, project |
| `department` | FK → `departments`, 빈 값 가능 | team일 때만 |
| `project_id` | FK → `projects`, 빈 값 가능 | project일 때만 |

확인 카드의 "넣을 곳"은 방의 `type`에 맞춰 미리 고릅니다. MVP에서는 개인으로 고정하고 1/11부터 고릅니다.

**`room_members`** 채팅방 참여자

| 컬럼 | 형식 | 설명 |
| --- | --- | --- |
| `room_id`, `user_id` | 함께 PK, 각각 FK | |
| `last_read_message_id` | FK → `messages`, 빈 값 가능 | 마지막으로 읽은 메시지 |
| `sort_order` | INT, 빈 값 가능 | 내가 정한 방 순서. 비어 있으면 아직 정하지 않은 방 |
| `is_hidden` | BOOLEAN | 내 목록에서 숨김 여부. 기본은 숨기지 않음 |

**`messages`** 메시지

| 컬럼 | 형식 | 설명 |
| --- | --- | --- |
| `id` | PK | |
| `room_id` | FK → `rooms` | |
| `sender_id` | FK → `users` | 보낸 사람 |
| `content` | TEXT | 내용 |
| `created_at` | DATETIME | 보낸 시각 |

**`events`** 일정

| 컬럼 | 형식 | 설명 |
| --- | --- | --- |
| `id` | PK | |
| `title` | VARCHAR(200) | 제목 |
| `start_at`, `end_at` | DATETIME | 끝은 시작보다 늦어야 한다 |
| `scope` | VARCHAR(10) | personal, team, project |
| `department` | FK → `departments`, 빈 값 가능 | team일 때만 |
| `project_id` | FK → `projects`, 빈 값 가능 | project일 때만 |
| `created_by` | FK → `users` | 만든 사람 |
| `created_at`, `updated_at` | DATETIME | |

**`event_attendees`** 일정 참석자. 만든 사람도 한 줄로 들어간다

| 컬럼 | 형식 | 설명 |
| --- | --- | --- |
| `event_id`, `user_id` | 함께 PK, 각각 FK | |
| `status` | VARCHAR(10) | invited, accepted, declined, reconfirm |
| `accepted_start_at`, `accepted_end_at` | DATETIME, 빈 값 가능 | 본인이 수락한 시간. 개인 달력은 이 시간을 보여준다 |
| `responded_at` | DATETIME, 빈 값 가능 | 응답한 시각 |

**`requests`** 확인 카드

| 컬럼 | 형식 | 설명 |
| --- | --- | --- |
| `id` | PK | |
| `owner_id` | FK → `users` | 카드 주인. 이 사람만 처리할 수 있다 |
| `source_message_id` | FK → `messages` | 근거 메시지 |
| `intent` | VARCHAR(30) | 요청 종류 |
| `entities` | JSON | 뽑은 정보와 넣을 곳(`target`). 고치기를 누르면 바뀐다 |
| `missing_fields` | JSON | 빠진 항목 |
| `status` | VARCHAR(10) | pending, approved, closed |
| `event_id` | FK → `events`, 빈 값 가능 | 등록이면 승인 때 만들어진 일정, 변경이면 바꿀 일정 |
| `created_at`, `updated_at` | DATETIME | |

**`ai_calls`** AI 호출 기록

| 컬럼 | 형식 | 설명 |
| --- | --- | --- |
| `id` | PK | |
| `user_id` | FK → `users` | 부른 사람 |
| `feature` | VARCHAR(30) | 기능 |
| `model` | VARCHAR(50) | 모델 이름 |
| `latency_ms` | INT | 응답 시간 |
| `success` | BOOLEAN | 성공 여부 |
| `error_type` | VARCHAR(50), 빈 값 가능 | 실패 종류 |
| `guardrail_action` | VARCHAR(10), 빈 값 가능 | Block, Refuse, Sanitize, Allow |
| `prompt_masked`, `response_masked` | TEXT, 빈 값 가능 | 비밀값과 이름을 가린 프롬프트와 응답 |
| `input_tokens`, `output_tokens` | INT, 빈 값 가능 | 토큰 수 |
| `created_at` | DATETIME | |

**`projects`** 프로젝트

| 컬럼 | 형식 | 설명 |
| --- | --- | --- |
| `id` | PK | |
| `name` | VARCHAR(100) | 이름 |
| `owner_id` | FK → `users` | 담당자(만든 사람) |
| `created_at` | DATETIME | |

**`project_members`** 프로젝트 참여자

| 컬럼 | 형식 | 설명 |
| --- | --- | --- |
| `project_id`, `user_id` | 함께 PK, 각각 FK | 담당자도 참여자로 넣는다 |

**`request_history`** 처리 이력

| 컬럼 | 형식 | 설명 |
| --- | --- | --- |
| `id` | PK | |
| `request_id` | FK → `requests` | |
| `from_status`, `to_status` | VARCHAR(10) | 바뀌기 전과 후의 상태 |
| `changes` | JSON, 빈 값 가능 | 바뀐 내용의 전과 후 |
| `actor_id` | FK → `users` | 처리한 사람 |
| `created_at` | DATETIME | |

**`notices`** 공지사항

| 컬럼 | 형식 | 설명 |
| --- | --- | --- |
| `id` | PK | |
| `title` | VARCHAR(200) | 제목 |
| `content` | TEXT | 내용 |
| `scope` | VARCHAR(10) | all, team, project |
| `department` | FK → `departments`, 빈 값 가능 | team일 때만 |
| `project_id` | FK → `projects`, 빈 값 가능 | project일 때만 |
| `is_important` | BOOLEAN | 중요 여부 |
| `author_id` | FK → `users` | 작성자 |
| `created_at` | DATETIME | 작성 시각 |

**`notice_reads`** 공지를 읽은 사람. 줄이 없으면 안 읽은 공지다

| 컬럼 | 형식 | 설명 |
| --- | --- | --- |
| `notice_id`, `user_id` | 함께 PK, 각각 FK | |
| `read_at` | DATETIME | 읽은 시각 |

**`notifications`** 알림

| 컬럼 | 형식 | 설명 |
| --- | --- | --- |
| `id` | PK | |
| `user_id` | FK → `users` | 받는 사람 |
| `type` | VARCHAR(20) | 초대, 변경 등 |
| `event_id` | FK → `events`, 빈 값 가능 | 관련 일정 |
| `message` | VARCHAR(255) | 내용 |
| `is_read` | BOOLEAN | 읽음 여부 |
| `created_at` | DATETIME | |

### 1-5. 지켜야 할 규칙

- **승인:** 카드는 `pending`으로 시작합니다. 넣기를 누르면 일정 저장과 `approved` 변경을 한 트랜잭션으로 처리합니다. 둘 중 하나만 되는 일은 없습니다.
- **처리 이력:** 카드의 상태나 내용이 바뀔 때마다 `request_history`에 남깁니다. MVP의 확인 카드부터 기록하고, 이력을 보여주는 화면은 1/12에 만듭니다.
- **개인 달력:** 내 `event_attendees` 상태가 `accepted`나 `reconfirm`인 일정만, 수락한 시간으로 보여줍니다. 만든 사람은 바로 `accepted`가 됩니다.
- **일정 변경:** 만든 사람을 뺀 참석자 중 `accepted`였던 사람은 `reconfirm`이 됩니다. 다시 수락할 때까지 전에 수락한 시간이 달력에 남습니다.
- **문서 권한:** `documents.security_level`이 `users.max_security_level` 이하인 문서만 검색합니다.
- **넣을 곳:** 카드에서 고른 값은 `requests.entities`의 `target`에 `scope`, `department`, `project_id`로 저장합니다. 넣기를 누르면 `events`의 같은 컬럼으로 옮깁니다.
- **시간:** 모두 한국 시간으로 저장합니다. DB 컨테이너의 시계가 UTC라서 시각은 코드(`now_kst`)가 넣습니다.
- **잘못된 값:** 정해진 값이 아닌 상태나 범위, 시작보다 늦지 않은 끝 시각, 범위와 맞지 않는 부서나 프로젝트는 DB가 막습니다.
- **삭제:** 연결된 데이터가 있으면 삭제가 막힙니다. 예를 들어 일정은 참석자부터 지웁니다.

### 1-6. 조회를 빠르게 할 인덱스

| 테이블 | 컬럼 | 쓰는 곳 |
| --- | --- | --- |
| `messages` | `room_id`, `id` | 채팅 불러오기, 안 읽은 개수 |
| `event_attendees` | `user_id`, `status`, `accepted_start_at` | 개인 달력, 겹침 확인 |
| `events` | `scope`, `department`, `start_at` | 팀 달력 |
| `requests` | `owner_id`, `status` | 내 확인 카드 |
| `documents` | `security_level` | 권한별 문서 검색 |

### 1-7. 이렇게 정한 이유

| 결정 | 이유 |
| --- | --- |
| 테이블 18개를 한 번에 만든다 | 나중에 `project_id`를 끼워 넣지 않아도 되고, 세 명의 DB 구조가 처음부터 같다 |
| 데이터셋의 `access_policy`를 넣지 않는다 | 관리자가 사람별로 등급을 바꾸려면 기준이 `users.max_security_level` 하나여야 한다. 권한표는 시험 정답으로만 쓴다 |
| 문서의 `content`, `original_content`를 넣지 않는다 | 원문이 DB에 없으면 답변으로 새어 나갈 수 없다 |
| 데이터셋의 채점용 테이블을 넣지 않는다 | `work_requests`는 채점용 문제집이고 `requests`는 실제 확인 카드다. 섞으면 채점 기준이 흐려진다 |
| AI 호출 기록은 가려서 저장한다 | 과정의 필수 항목인 "프롬프트·응답 저장"과 "원문을 남기지 않는다"는 [개발 헌법](CONSTITUTION.md)을 함께 지킨다 |

### 1-8. 확정하면서 확인한 것

- [x] **서승범:** `requests.entities`에 추출 결과를 담기 충분한가? → 동의
- [x] **최진영:** `rooms`, `messages`, `events`에 화면에 필요한 정보가 모두 있는가? → 방 순서와 숨김, 공지사항 테이블 2개, 1:1 대화의 빈 방 이름을 추가
- [x] **전원:** 1-7의 결정에 동의하는가? → 동의
