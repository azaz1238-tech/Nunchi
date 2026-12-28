import { useEffect, useState } from 'react'

import { fetchMe, logout } from './api.js'
import LoginPage from './pages/LoginPage.jsx'

function App() {
  // undefined: 확인하는 중, null: 로그인 안 함, 객체: 로그인한 사용자
  const [user, setUser] = useState(undefined)
  const [notice, setNotice] = useState('')
  const [errorMessage, setErrorMessage] = useState('')

  // 처음 열 때, 이미 로그인한 상태인지 서버에 확인한다
  useEffect(() => {
    fetchMe()
      .then(setUser)
      .catch((error) => {
        setUser(null)
        // 401은 로그인하지 않은 정상 상태라서 안내하지 않는다
        if (error.status !== 401) {
          setNotice(error.message)
        }
      })
  }, [])

  function handleLogin(loggedInUser) {
    setNotice('')
    setErrorMessage('')
    setUser(loggedInUser)
  }

  async function handleLogout() {
    try {
      await logout()
      setNotice('로그아웃했어요.')
      setUser(null)
    } catch (error) {
      // 쿠키가 남아 있을 수 있으므로 로그아웃한 것처럼 보이지 않게 한다
      setErrorMessage(error.message)
    }
  }

  if (user === undefined) {
    return <p>불러오고 있어요.</p>
  }
  if (user === null) {
    return <LoginPage notice={notice} onLogin={handleLogin} />
  }

  // 채팅과 달력을 만들기 전까지 보여주는 임시 화면
  return (
    <main>
      <h1>{user.name} 님, 반가워요.</h1>
      <p>문서 {user.max_security_level}등급</p>
      {errorMessage && <p role="alert">{errorMessage}</p>}
      <button type="button" onClick={handleLogout}>
        로그아웃
      </button>
    </main>
  )
}

export default App
