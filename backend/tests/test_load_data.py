"""데이터 넣기 시험."""

from app.models import Role, User
from scripts.load_data import block_partner_documents


def test_only_partner_level_becomes_zero():
    rows = {
        Role: [
            {"role": "Partner", "max_security_level": 2},
            {"role": "Employee", "max_security_level": 2},
        ],
        User: [
            {"role": "Partner", "max_security_level": 2},
            {"role": "Intern", "max_security_level": 1},
        ],
    }
    block_partner_documents(rows)
    assert [r["max_security_level"] for r in rows[Role]] == [0, 2]
    assert [r["max_security_level"] for r in rows[User]] == [0, 1]
