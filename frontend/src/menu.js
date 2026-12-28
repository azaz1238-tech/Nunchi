// 직급별 메뉴. 메뉴를 더하거나 이름을 바꾸려면 이 파일만 고친다.
// 메뉴를 숨기는 것만으로는 막을 수 없으므로 서버에서도 직급을 확인한다 (backend/app/deps.py).

// 관리자 직급 (DB의 role 값). 바꾸면 deps.py의 ADMIN_ROLES도 함께 바꾼다
const ADMIN_ROLES = ['System_Admin', 'Security_Admin']

// roles가 없는 메뉴는 모두에게 보인다. 맨 위 메뉴가 로그인 뒤 처음 선택된다
const MENUS = [
  { key: 'chat', label: '채팅' },
  { key: 'calendar', label: '달력' },
  { key: 'ai', label: 'AI 질문' },
  { key: 'ai-log', label: 'AI 호출과 차단 기록', roles: ADMIN_ROLES },
]

// 로그인한 사람의 직급에 맞는 메뉴만 고른다
export function menusFor(role) {
  return MENUS.filter((menu) => !menu.roles || menu.roles.includes(role))
}
