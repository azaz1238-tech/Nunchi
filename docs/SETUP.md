# 눈치 개발 환경 세팅 (SETUP.md)

> 대상: 팀원 전원, Windows PC, VS Code 터미널(PowerShell) 기준
> 작성일: 2026-12-28 | 걸리는 시간: 약 20분 | 막히면 맨 아래 "막히면" 표를 먼저 봅니다.

**기술 스택:** FastAPI(백엔드), React(프론트엔드), MariaDB(Docker), Claude API

| 순서 | 할 일 | 누가 |
| --- | --- | --- |
| 0 | 프로그램 설치 확인 | 전원 |
| 1 | `.env` 만들기 | 전원 |
| 2 | DB 띄우기 | 전원 |
| 3 | 파이썬 패키지 설치 | 전원 |
| 4 | DB와 Claude API 연결 확인 | 전원 |
| 5 | 프론트엔드 뼈대 만들기 | **처음 한 명만** |
| 6 | 서버와 화면 실행 | 전원 |

모든 명령은 따로 적지 않으면 **저장소 맨 위 폴더**에서 실행합니다.

## 0. 준비 확인

| 프로그램 | 버전 |
| --- | --- |
| Git | 아무 버전 |
| Docker Desktop | 최신 |
| Python | **3.12** |
| Node | **22 LTS** |

```powershell
git --version
docker --version
py -3.12 --version
node --version
```

버전이 안 나오는 프로그램은 먼저 설치합니다. 그다음 최신 코드를 받습니다.

```powershell
git pull
```

## 1. `.env` 만들기

```powershell
Copy-Item .env.example .env
```

`.env`를 열어 아래 값을 채웁니다.

| 변수 | 넣을 값 |
| --- | --- |
| `MARIADB_ROOT_PASSWORD` | 아무 값 |
| `MARIADB_PASSWORD` | 아무 값. `DATABASE_URL`과 `TEST_DATABASE_URL`의 `change-me` 자리에도 **똑같이** 넣습니다(모두 3곳) |
| `JWT_SECRET_KEY` | 아래 명령의 결과 |
| `SEED_PASSWORD` | 시험용 직원 계정의 처음 비밀번호. 8자 이상 64자 이하 |
| `ANTHROPIC_API_KEY` | 제공받은 Claude API 키 |

```powershell
py -3.12 -c "import secrets; print(secrets.token_urlsafe(48))"
```

- DB 비밀번호는 **영문과 숫자만** 씁니다. `@ : / # ?`가 들어가면 DB 주소가 깨집니다.
- DB 비밀번호와 JWT 키는 각자 달라도 됩니다.
- `MARIADB_USER`, DB 이름, 포트 `3308`은 다른 설정 파일과 맞물려 있으니 바꾸지 않습니다.
- **API 키는 비밀번호처럼 다룹니다.** Git, 단체 채팅, 발표 화면, 프론트엔드 코드에 넣지 않습니다. Claude API는 백엔드에서만 부릅니다.

## 2. DB 띄우기

Docker Desktop을 먼저 켭니다.

```powershell
docker compose up -d --wait
docker compose ps
```

STATUS에 `healthy`가 보이면 성공입니다. 처음에는 이미지를 받느라 몇 분 걸릴 수 있습니다.

- 끄기: `docker compose stop` (데이터 유지)
- 다시 켜기: `docker compose start`

## 3. 가상환경과 패키지 설치

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

- 첫 줄은 처음 한 번만 실행합니다.
- 프롬프트 앞에 `(.venv)`가 보이면 켜진 것입니다. 터미널을 새로 열 때마다 `.venv\Scripts\Activate.ps1`을 다시 실행합니다.
- VS Code에서는 `Ctrl+Shift+P` → "Python: Select Interpreter" → `.venv`를 고릅니다.
- 패키지를 추가할 때는 팀에 먼저 알리고 `requirements.txt`에 버전까지 적습니다.

## 4. 연결 확인

**DB**

```powershell
python -c "from dotenv import dotenv_values; from sqlalchemy import create_engine, text; v=dotenv_values('.env'); [print(k, create_engine(v[k]).connect().execute(text('SELECT DATABASE()')).scalar()) for k in ('DATABASE_URL','TEST_DATABASE_URL')]"
```

아래 두 줄이 나오면 성공입니다.

```
DATABASE_URL nunchi
TEST_DATABASE_URL nunchi_test
```

**Claude API**

모델 목록만 불러옵니다. 답변을 만들지 않으므로 토큰을 쓰지 않습니다.

```powershell
python -c "from dotenv import load_dotenv; load_dotenv('.env', override=True); import anthropic; print('Claude OK', anthropic.Anthropic().models.list(limit=1).data[0].id)"
```

`Claude OK`와 모델 이름이 나오면 성공입니다.

> 키와 함께 별도 접속 주소를 받았다면 `.env`에 `ANTHROPIC_BASE_URL=받은 주소`도 넣습니다. 이 경우 모델 목록을 지원하지 않아 위 확인이 실패할 수 있으니, 제공처의 안내를 따릅니다.

## 5. 테이블 만들고 데이터 넣기

**테이블 만들기**

`main`을 새로 받았을 때 `backend/migrations/versions/`에 새 파일이 있으면 다시 실행합니다. 이미 만든 테이블은 건너뜁니다.

```powershell
cd backend
python -m alembic upgrade head

# 시험용 DB(nunchi_test)에도 만들기
$env:DATABASE_URL = python -c "from dotenv import dotenv_values; print(dotenv_values('../.env')['TEST_DATABASE_URL'])"
python -m alembic upgrade head
Remove-Item Env:DATABASE_URL
cd ..
```

구조를 바꿀 때는 먼저 팀에 알리고, `backend/app/models.py`를 고친 뒤 `python -m alembic revision --autogenerate -m "바꾼 내용"`으로 파일을 만듭니다. 만들어진 파일은 읽어 보고, `nunchi_test`에서 시험한 뒤 커밋합니다.

> `alembic downgrade`는 테이블과 **안에 든 데이터를 함께 지웁니다.** `nunchi_test`에서만 씁니다.

**데이터 넣기**

보안서약서를 낸 뒤 [데이터 파일](#데이터-파일)을 넣고 실행합니다.

```powershell
cd backend
python -m scripts.load_data
cd ..
```

테이블 5개의 건수가 나오면 성공입니다. 직원 100건, 문서 212건이 들어가고, 부서마다 팀 방 1개(모두 15개)와 시연 계정의 1:1 대화 3개도 만들어집니다. 화면에는 건수만 나오고 문서 내용은 나오지 않습니다.

- 로그인 아이디는 직원 번호(예: `USR_020`)이고, 비밀번호는 `SEED_PASSWORD`입니다.
- 이미 있는 줄은 건너뜁니다. 적재한 뒤 `SEED_PASSWORD`를 바꿔도 이미 만든 계정의 비밀번호는 바뀌지 않습니다.
## 6. 프론트엔드 뼈대 만들기 (처음 한 명만)

`frontend` 폴더가 **이미 있으면 건너뜁니다.**

```powershell
npm create vite@latest frontend -- --template react --no-interactive
cd frontend
npm install
cd ..
```

`frontend/vite.config.js`를 아래 내용으로 바꿉니다. 화면에서 `/api`로 보낸 요청을 백엔드로 넘기는 설정입니다.

```js
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/api': 'http://localhost:8000',
    },
  },
})
```

`package-lock.json`까지 함께 커밋해서 올립니다. `node_modules`는 올라가지 않습니다.

## 7. 실행

터미널을 두 개 엽니다.

**터미널 1: 백엔드**

```powershell
.venv\Scripts\Activate.ps1
cd backend
python -m uvicorn app.main:app --reload --port 8000
```

**터미널 2: 프론트엔드**

```powershell
cd frontend
npm ci
npm run dev
```

`npm ci`는 처음 한 번과 `package-lock.json`이 바뀌었을 때만 실행합니다.

| 확인할 주소 | 나와야 하는 것 |
| --- | --- |
| <http://localhost:8000/docs> | API 문서 |
| <http://localhost:5173> | React 화면 |
| <http://localhost:5173/api/health> | `{"status":"ok"}` (화면과 백엔드가 연결됨) |

끌 때는 각 터미널에서 `Ctrl+C`를 누릅니다.

**테스트:** `backend` 폴더에서 `python -m pytest`를 실행합니다. `nunchi_test` DB만 쓰고, 넣은 데이터는 끝나면 되돌립니다.

## 데이터 파일

기업 제공 데이터는 저장소의 `data/` 폴더에 각자 넣습니다. 적재 스크립트는 `data/dataset_v1/data/processed/company_ai.db`를 읽습니다. **원본과 가공본 모두 GitHub에 올리지 않습니다.** `.gitignore`에 `data/`가 들어 있습니다.

## 막히면

| 증상 | 해결 |
| --- | --- |
| "이 시스템에서 스크립트를 실행할 수 없으므로…" | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`를 한 번 실행하고 다시 켭니다 |
| `.env에 MARIADB_…를 넣어 주세요` | `.env`가 없거나 값이 비어 있습니다. 1번을 다시 합니다 |
| Docker 연결 오류 | Docker Desktop을 켜고 1분 뒤 다시 합니다 |
| `port is already allocated` | 다른 프로그램이 3308을 쓰고 있습니다. 팀에 알립니다 |
| `Access denied for user 'nunchi'` | `.env`의 비밀번호 3곳이 같은지 봅니다. DB를 띄운 뒤 비밀번호를 바꿨다면 `docker compose down -v` 후 2번부터 다시 합니다 (**DB 데이터가 모두 지워집니다**) |
| `pip install` 실패 | `python --version`이 3.12인지 봅니다. 아니면 `.venv` 폴더를 지우고 3번부터 다시 합니다 |
| `ModuleNotFoundError` | 가상환경이 꺼져 있습니다. `.venv\Scripts\Activate.ps1`을 실행합니다 |
| Claude API `401` 오류 | `ANTHROPIC_API_KEY`가 틀렸습니다. 앞뒤 공백과 빠진 글자를 봅니다 |
| `/api/health`가 안 열림 | 백엔드 터미널이 켜져 있는지, `vite.config.js`를 6번처럼 바꿨는지 봅니다 |

다 되면 팀 채팅에 "세팅 완료" 또는 "N번에서 막힘 + 오류 문구"를 남깁니다. 오류 문구에 API 키나 비밀번호가 있으면 지우고 올립니다.
