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
    // 같은 409라도 이유가 다르므로 코드로 구분한다. conflicts는 일정이 겹칠 때만 온다
    error.code = body?.detail?.code
    error.conflicts = body?.detail?.conflicts ?? []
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

// 내가 참여한 채팅방과 안 읽은 개수
export function fetchRooms() {
  return request('/api/rooms')
}

// 방의 참여자 목록
export function fetchMembers(roomId) {
  return request(`/api/rooms/${roomId}/members`)
}

// 메시지 목록. 값이 없으면 최근 50개, afterId는 그 뒤의 새 메시지, beforeId는 그 앞의 지난 메시지
export function fetchMessages(roomId, { afterId, beforeId } = {}) {
  const query = new URLSearchParams()
  if (afterId !== undefined) {
    query.set('after_id', afterId)
  }
  if (beforeId !== undefined) {
    query.set('before_id', beforeId)
  }
  return request(`/api/rooms/${roomId}/messages?${query}`)
}

export function sendMessage(roomId, content) {
  return request(`/api/rooms/${roomId}/messages`, {
    method: 'POST',
    body: JSON.stringify({ content }),
  })
}

// 보내기 전의 문장을 점검한다. 메시지를 보내거나 저장하지 않는다
export function checkMessage(roomId, content) {
  return request(`/api/rooms/${roomId}/check`, {
    method: 'POST',
    body: JSON.stringify({ content }),
  })
}

// 아직 처리하지 않은 내 확인 카드. 최근에 만든 것부터 온다
export function fetchPendingRequests() {
  return request('/api/requests?status=pending')
}

// 메시지로 확인 카드를 만든다. 달력에는 넣지 않는다
export function createRequest(messageId) {
  return request('/api/requests', {
    method: 'POST',
    body: JSON.stringify({ message_id: messageId }),
  })
}

// 확인 카드의 내용을 고친다. entities는 바뀌지 않은 값까지 모두 보낸다
export function changeRequest(requestId, entities) {
  return request(`/api/requests/${requestId}`, {
    method: 'PATCH',
    body: JSON.stringify({ entities }),
  })
}

// 확인 카드의 일정을 내 달력에 넣는다. ignoreConflict가 참이면 겹쳐도 넣는다
export function approveRequest(requestId, ignoreConflict) {
  return request(`/api/requests/${requestId}/approve`, {
    method: 'POST',
    body: JSON.stringify({ ignore_conflict: ignoreConflict }),
  })
}

// 달력에 넣지 않고 확인 카드를 닫는다
export function closeRequest(requestId) {
  return request(`/api/requests/${requestId}/close`, { method: 'POST' })
}

// 두 날짜를 포함해 그 사이에 시작하는 내 일정. 날짜는 "2027-01-06"처럼 보낸다
export function fetchEvents(firstDay, lastDay) {
  const query = new URLSearchParams({ from: firstDay, to: lastDay })
  return request(`/api/events?${query}`)
}

// 일정을 내 달력에 직접 넣는다. 시각은 "2027-01-06T14:00:00"처럼 한국 시간 그대로 보낸다
export function createEvent({ title, startAt, endAt, ignoreConflict }) {
  return request('/api/events', {
    method: 'POST',
    body: JSON.stringify({
      title,
      start_at: startAt,
      end_at: endAt,
      ignore_conflict: ignoreConflict,
    }),
  })
}

// 마지막으로 읽은 메시지를 저장한다
export function markRead(roomId, messageId) {
  return request(`/api/rooms/${roomId}/read`, {
    method: 'PUT',
    body: JSON.stringify({ last_read_message_id: messageId }),
  })
}

// 사내 문서에 대해 묻는다. 차단과 거절도 오류가 아니라 result로 온다
export function askQuestion(question) {
  return request('/api/ai/questions', {
    method: 'POST',
    body: JSON.stringify({ question }),
  })
}
