// 서버를 부르는 함수 모음. /api 요청은 vite.config.js 설정으로 백엔드에 전달된다.

const NETWORK_MESSAGE = '서버에 연결할 수 없어요. 잠시 뒤 다시 시도해 주세요.'

// 요청을 보내고 결과를 돌려준다. 실패하면 화면에 보여줄 문구를 담아 오류를 던진다.
async function request(path, options = {}) {
  let response
  try {
    response = await fetch(path, {
      headers: { 'Content-Type': 'application/json' },
      ...options,
    })
  } catch {
    throw new Error(NETWORK_MESSAGE)
  }

  // 204는 내용이 없는 성공 응답이다
  if (response.status === 204) {
    return null
  }

  // 서버가 꺼져 있으면 JSON이 아닌 응답이 올 수 있다
  const body = await response.json().catch(() => null)
  if (!response.ok || body === null) {
    // 형식 오류(422)는 detail이 목록이라 message가 없다
    const fallback =
      response.status === 422 ? '입력한 내용을 확인해 주세요.' : NETWORK_MESSAGE
    const error = new Error(body?.detail?.message ?? fallback)
    error.status = response.status
    throw error
  }
  return body
}

export function login(loginId, password) {
  return request('/api/auth/login', {
    method: 'POST',
    body: JSON.stringify({ login_id: loginId, password }),
  })
}

export function logout() {
  return request('/api/auth/logout', { method: 'POST' })
}

export function fetchMe() {
  return request('/api/auth/me')
}
