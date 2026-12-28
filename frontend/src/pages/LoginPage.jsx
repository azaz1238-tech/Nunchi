import { useState } from 'react'

import { login } from '../api.js'
import './LoginPage.css'

// 눈치 로고: 말풍선 모양의 눈
function Logo() {
  return (
    <svg width="72" height="64" viewBox="248 265 529 494" aria-hidden="true">
      <path
        d="M356 265H669A108 108 0 0 1 777 373V575A108 108 0 0 1 669 683H461L366 755A14 14 0 0 1 343 742L355 683A108 108 0 0 1 248 575V373A108 108 0 0 1 356 265Z"
        fill="#FFD43B"
      />
      <circle cx="416" cy="460" r="69" fill="#FFFFFF" />
      <circle cx="607" cy="460" r="69" fill="#FFFFFF" />
      <circle cx="447" cy="460" r="31" fill="#1C2126" />
      <circle cx="638" cy="460" r="31" fill="#1C2126" />
    </svg>
  )
}

// 로그인 화면. notice는 "로그아웃했어요." 같은 안내, onLogin은 성공했을 때 부른다.
export default function LoginPage({ notice, onLogin }) {
  const [loginId, setLoginId] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [errorMessage, setErrorMessage] = useState('')
  const [isSending, setIsSending] = useState(false)

  async function handleSubmit(event) {
    // 화면이 새로고침되지 않게 한다
    event.preventDefault()
    if (loginId.trim() === '' || password === '') {
      setErrorMessage('아이디와 비밀번호를 입력해 주세요.')
      return
    }

    setIsSending(true)
    setErrorMessage('')
    try {
      const user = await login(loginId.trim(), password)
      onLogin(user)
    } catch (error) {
      setErrorMessage(error.message)
      setIsSending(false)
    }
  }

  return (
    <main className="login-screen">
      <div className="login-box">
        <header className="login-title">
          <Logo />
          <div>
            <h1>눈치</h1>
            <p>대화 속 일정을 먼저 알아채요.</p>
          </div>
        </header>

        <form className="login-form" onSubmit={handleSubmit}>
          {notice && !errorMessage && <p role="status">{notice}</p>}
          <label>
            아이디
            <input
              value={loginId}
              onChange={(event) => setLoginId(event.target.value)}
              maxLength={50}
              autoComplete="username"
              autoFocus
            />
          </label>
          <label>
            비밀번호
            <input
              type={showPassword ? 'text' : 'password'}
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              maxLength={200}
              autoComplete="current-password"
            />
          </label>
          <button
            type="button"
            className="login-link"
            onClick={() => setShowPassword(!showPassword)}
          >
            {showPassword ? '비밀번호 숨기기' : '비밀번호 보기'}
          </button>
          {errorMessage && (
            <p className="login-error" role="alert">
              {errorMessage}
            </p>
          )}
          <button type="submit" className="login-button" disabled={isSending}>
            {isSending ? '로그인하고 있어요' : '로그인'}
          </button>
        </form>
      </div>
    </main>
  )
}
