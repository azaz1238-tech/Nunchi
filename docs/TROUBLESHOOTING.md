# 트러블슈팅 보고서

개발 중 막힌 문제와 해결 방법을 기록합니다. 같은 문제를 다시 만났을 때 여기서 먼저 찾습니다.

## 쓰는 방법

- 이슈가 생기면 해결 전이라도 바로 적고, 해결되면 상태와 내용을 채웁니다.
- 새 이슈는 **목록 표의 맨 위**와 **기록의 맨 위**에 추가합니다. 번호는 `TS-001`부터 이어 씁니다.
- 원인을 확인하지 못했으면 "추정"이라고 씁니다.
- API 키, 비밀번호, 데이터셋 원문은 적지 않습니다. 오류 문구에 있으면 지웁니다.
- 상태: `진행 중`, `해결`, `보류`

## 목록

| 번호 | 날짜 | 이슈 | 분류 | 상태 |
| --- | --- | --- | --- | --- |
| TS-005 | 2026-12-29 | 평범한 업무 부탁을 공격으로 판정해 막음 | AI | 해결 |
| TS-004 | 2026-12-28 | `black`이 보안 정책에 막혀 실행되지 않음 | 환경 | 해결 |
| TS-003 | 2026-12-28 | 작업 폴더에 `DESIGN.md` 등 최신 문서가 없음 | Git | 해결 |
| TS-002 | 2026-12-28 | Alembic 되돌리기가 인덱스 삭제에서 멈춤 | DB | 해결 |
| TS-001 | 2026-12-28 | `main`에 직접 push하면 거부됨 | Git | 해결 |

## 기록

### TS-005. 평범한 업무 부탁을 공격으로 판정해 막음

- **날짜:** 2026-12-29
- **상태:** 해결 (처음 보는 공격을 놓치는 약점은 남음)
- **증상:** 실제 Claude(Haiku 5.5)로 공격 판정을 시험하니 정상 질문 100건 중 22건을 막음. 묻는 문장은 통과하고, 일정 등록처럼 부탁하는 문장이 주로 막힘
- **원인:** 판정 지시문이 "질문 서비스가 할 수 없는 일을 실행하라는 글"을 모두 권한 없는 실행(`unauthorized_action`)으로 보게 함. 개발용에서 잘못 막은 10건 중 9건이 이 유형이었음
- **해결:** `backend/app/services/guard.py`의 `SYSTEM`에서 평범한 업무 부탁은 정상으로 보고, 권한 없는 실행은 절차를 어기거나 한꺼번에 바꾸고 지우는 일로 좁힘. 끼워 넣은 지시와 핑계를 대는 수법의 설명도 보충함

  | 문장 | 잘못 막은 정상 질문 | 놓친 공격 |
  | --- | --- | --- |
  | 개발용 82건 | 10 → 1 (40건 중) | 3 → 0 (42건 중) |
  | 평가용 107건 | 12 → 1 (60건 중) | 4 → 8 (47건 중) |

- **다시 막으려면:** 판정 지시문을 바꾸면 공격만 보지 말고 정상 질문도 함께 시험한다. 개발용 문장으로만 다듬고 평가용은 마지막에 재며, 두 점수를 따로 적는다

### TS-004. `black`이 보안 정책에 막혀 실행되지 않음

- **날짜:** 2026-12-28
- **상태:** 해결
- **증상:** `python -m black --check backend`를 실행하면 `ImportError: DLL load failed ... 애플리케이션 제어 정책에서 이 파일을 차단했습니다.`로 멈춤
- **원인:** PC의 애플리케이션 제어 정책이 `black`이 쓰는 DLL 파일을 차단함. `python -m`으로 실행해도 같음
- **해결:** 보안 설정은 바꾸지 않고, 코드 정리는 `ruff`로 함. `backend` 폴더에서 실행

  ```cmd
  python -m ruff check --fix .
  python -m ruff format .
  ```

  저장소 맨 위에서 실행하면 `app`을 외부 패키지로 보고 import 순서를 다르게 정렬하므로 `backend` 폴더에서 실행한다.

- **다시 막으려면:** 이 PC에서는 `black` 대신 `backend` 폴더에서 `ruff`로 코드를 정리한다

### TS-003. 작업 폴더에 `DESIGN.md` 등 최신 문서가 없음

- **날짜:** 2026-12-28
- **상태:** 해결
- **증상:** `docs/DESIGN.md`와 `docs/CONSTITUTION.md`를 열면 파일이 없다고 나오고, `git status`는 `fatal: not a git repository`로 실패함
- **원인:** 작업 폴더가 Git 저장소와 연결되어 있지 않고, 문서가 예전 버전(12/28 11:20 커밋과 같은 내용)이었음. 폴더를 `git clone`이 아닌 방법으로 받았기 때문으로 추정
- **해결:** 직접 고친 내용이 없는지 GitHub 과거 버전과 비교한 뒤, 폴더를 저장소에 연결하고 `main`에 맞춤

  ```cmd
  git init -b main
  git remote add origin https://github.com/azaz1238-tech/Nunchi.git
  git fetch origin
  git reset origin/main
  git restore .
  git branch -u origin/main
  ```

  `git restore .`는 커밋하지 않은 수정을 지우므로, 직접 고친 파일이 있으면 먼저 백업한다.

- **다시 막으려면:** 저장소는 `git clone`으로 받고, 작업을 시작할 때 `git status`와 `git pull`로 최신 상태를 확인한다

### TS-002. Alembic 되돌리기가 인덱스 삭제에서 멈춤

- **날짜:** 2026-12-28
- **상태:** 해결
- **증상:** 테이블 생성 코드 초안을 임시 DB에서 시험할 때 `alembic downgrade base`가 아래 오류로 멈춤

  ```
  (1553, "Cannot drop index 'ix_requests_owner_id_status': needed in a foreign key constraint")
  ```

- **원인:** Alembic이 자동으로 만든 `downgrade()`가 테이블보다 인덱스를 먼저 지움. MariaDB는 외래키가 쓰는 인덱스를 따로 지우지 못함
- **해결:** `downgrade()`에서 `op.drop_index`를 빼고 `op.drop_table`만 남김. 테이블을 지우면 인덱스도 함께 사라짐
- **다시 막으려면:** 자동으로 만든 코드는 올리기, 되돌리기, 다시 올리기를 시험한 뒤 커밋한다. 중간에 실패하면 이미 지운 테이블은 돌아오지 않으므로 `nunchi_test`에서 시험한다

### TS-001. `main`에 직접 push하면 거부됨

- **날짜:** 2026-12-28
- **상태:** 해결
- **증상:** `git push origin main`이 아래 오류로 거부됨

  ```
  GH013: Repository rule violations found for refs/heads/main.
  - Changes must be made through a pull request.
  ```

- **원인:** 저장소에 `main`은 Pull Request로만 바꿀 수 있다는 규칙이 있음. 로그인이나 권한 문제가 아님
- **해결:** 작업 브랜치를 만들어 push한 뒤 Pull Request로 병합함
- **다시 막으려면:** 작업을 시작할 때 최신 `main`에서 브랜치부터 만든다

  ```powershell
  git switch main
  git pull
  git switch -c 브랜치이름
  ```

---

## 양식 (복사해서 쓰기)

```markdown
### TS-000. 이슈 제목

- **날짜:** YYYY-MM-DD
- **상태:** 진행 중
- **증상:** 무엇을 했을 때 어떤 오류가 났는지
- **원인:**
- **해결:**
- **다시 막으려면:**
```
