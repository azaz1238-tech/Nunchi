-- MariaDB 컨테이너를 처음 만들 때 한 번 실행된다. 테이블은 여기서 만들지 않는다(Alembic 사용).
CREATE DATABASE IF NOT EXISTS nunchi
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

CREATE DATABASE IF NOT EXISTS nunchi_test
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- SQL 파일은 .env를 읽지 못하므로 계정 이름을 고정한다. MARIADB_USER는 nunchi로 둔다.
GRANT ALL PRIVILEGES ON nunchi.* TO 'nunchi'@'%';
GRANT ALL PRIVILEGES ON nunchi_test.* TO 'nunchi'@'%';
FLUSH PRIVILEGES;
