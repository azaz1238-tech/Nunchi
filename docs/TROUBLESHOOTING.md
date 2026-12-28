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
| TS-002 | 2026-12-28 | Alembic 되돌리기가 인덱스 삭제에서 멈춤 | DB | 해결 |
| TS-001 | 2026-12-28 | `main`에 직접 push하면 거부됨 | Git | 해결 |

## 기록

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
