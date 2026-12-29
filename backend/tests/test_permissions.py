"""직급 권한 시험. 관리자 전용 API가 아직 없어서 시험용 주소를 만들어 확인한다."""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.db import get_db
from app.deps import AdminUser, get_current_user
from app.models import User


@pytest.fixture
def admin_app():
    """관리자만 부를 수 있는 시험용 주소를 가진 작은 앱."""
    app = FastAPI()

    @app.get("/admin-only")
    def admin_only(current_user: AdminUser):
        return {"role": current_user.role}

    # 이 시험은 DB를 읽지 않는다
    app.dependency_overrides[get_db] = lambda: None
    return app


def call_as(app, role):
    """role 직급으로 로그인한 것처럼 만들어 관리자 주소를 부른다."""
    app.dependency_overrides[get_current_user] = lambda: User(role=role)
    return TestClient(app).get("/admin-only")


@pytest.mark.parametrize("role", ["System_Admin", "Security_Admin"])
def test_admin_is_allowed(admin_app, role):
    """관리자 두 직급은 통과한다."""
    assert call_as(admin_app, role).status_code == 200


@pytest.mark.parametrize("role", ["Intern", "Partner", "Employee", "Manager"])
def test_other_roles_are_rejected(admin_app, role):
    """나머지 직급은 화면을 거치지 않고 직접 불러도 거절한다."""
    response = call_as(admin_app, role)

    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "NOT_ADMIN"


def test_admin_api_requires_login(admin_app):
    """로그인하지 않으면 401로 거절한다."""
    response = TestClient(admin_app).get("/admin-only")

    assert response.status_code == 401
