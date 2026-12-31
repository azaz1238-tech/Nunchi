import { useState } from 'react'

import { menusFor } from '../menu.js'
import AskPage from '../pages/AskPage.jsx'
import CalendarPage from '../pages/CalendarPage.jsx'
import ChatPage from '../pages/ChatPage.jsx'
import './AppLayout.css'

// 로그인한 뒤의 화면 틀: 위에는 이름과 로그아웃, 왼쪽에는 메뉴, 오른쪽에는 선택한 화면
export default function AppLayout({ user, errorMessage, onLogout, onExpired }) {
  const menus = menusFor(user.role)
  // 지금 선택한 메뉴
  const [selectedKey, setSelectedKey] = useState(menus[0].key)
  // AI와 주고받은 대화. 로그아웃하거나 새로고침하면 사라진다
  const [turns, setTurns] = useState([])
  const selectedMenu = menus.find((menu) => menu.key === selectedKey)

  return (
    <div className="app-screen">
      <header className="app-header">
        <h1>눈치</h1>
        <p>
          {user.name} 님 ·{' '}
          {user.max_security_level > 0
            ? `문서 ${user.max_security_level}등급`
            : '문서 열람 불가'}
        </p>
        <button type="button" onClick={onLogout}>
          로그아웃
        </button>
      </header>

      {errorMessage && (
        <p className="app-error" role="alert">
          {errorMessage}
        </p>
      )}

      {/* 왼쪽에는 메뉴, 오른쪽에는 선택한 화면. 좁은 화면에서는 메뉴가 아래로 간다 */}
      <div className="app-body">
        <nav className="app-menu" aria-label="메뉴">
          {menus.map((menu) => (
            <button
              key={menu.key}
              type="button"
              aria-current={menu.key === selectedKey ? 'page' : undefined}
              onClick={() => setSelectedKey(menu.key)}
            >
              {menu.label}
            </button>
          ))}
        </nav>

        {/* 각 화면을 만들면 이 자리에 넣는다 */}
        {selectedKey === 'chat' ? (
          <main className="app-content app-content-chat">
            <ChatPage user={user} onExpired={onExpired} />
          </main>
        ) : selectedKey === 'ai' ? (
          <main className="app-content app-content-chat">
            <AskPage
              user={user}
              turns={turns}
              setTurns={setTurns}
              onExpired={onExpired}
            />
          </main>
        ) : selectedKey === 'calendar' ? (
          <main className="app-content">
            <CalendarPage user={user} onExpired={onExpired} />
          </main>
        ) : (
          <main className="app-content">
            <h2>{selectedMenu.label}</h2>
            <p>준비 중이에요.</p>
          </main>
        )}
      </div>
    </div>
  )
}
