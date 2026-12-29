import { useCallback, useEffect, useState } from 'react'

import { fetchMe, logout } from './api.js'
import AppLayout from './components/AppLayout.jsx'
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

  // 쓰는 중에 로그인이 만료되면 로그인 화면으로 보낸다
  const handleExpired = useCallback(() => {
    setErrorMessage('')
    setNotice('로그인 시간이 지났어요. 다시 로그인해 주세요.')
    setUser(null)
  }, [])

  if (user === undefined) {
    return <p>불러오고 있어요.</p>
  }
  if (user === null) {
    return <LoginPage notice={notice} onLogin={handleLogin} />
  }

  return (
    <AppLayout
      user={user}
      errorMessage={errorMessage}
      onLogout={handleLogout}
      onExpired={handleExpired}
    />
  )
}

export default App
