import { useEffect, useLayoutEffect, useRef, useState } from 'react'

import {
  checkMessage,
  createRequest,
  fetchMembers,
  fetchMessages,
  fetchRooms,
  markRead,
  sendMessage,
} from '../api.js'
import CheckCard from '../components/CheckCard.jsx'
import ConfirmCard from '../components/ConfirmCard.jsx'
import './ChatPage.css'

// 새 메시지와 안 읽은 개수를 확인하는 간격(밀리초)
const POLL_MS = 3000
// 서버가 한 번에 돌려주는 메시지 수. 바꾸면 backend/app/services/rooms.py의 MESSAGE_LIMIT도 함께 바꾼다
const PAGE_SIZE = 50
const TYPE_LABELS = { team: '팀', project: '프로젝트', dm: '1:1' }

// 두 메시지 목록을 합친다. 같은 메시지는 한 번만 남기고 번호 순서로 놓는다
function mergeMessages(current, incoming) {
  const byId = new Map()
  for (const message of [...current, ...incoming]) {
    byId.set(message.id, message)
  }
  return [...byId.values()].sort((a, b) => a.id - b.id)
}

// 오늘 메시지는 "14:05", 지난 메시지는 "12/28 14:05"로 보여 준다
// 서버 시각("2027-01-04T10:00:00")은 한국 시간이라 변환하지 않고 잘라 쓴다
function formatTime(createdAt) {
  const time = createdAt.slice(11, 16)
  const now = new Date()
  const month = String(now.getMonth() + 1).padStart(2, '0')
  const day = String(now.getDate()).padStart(2, '0')
  if (createdAt.slice(0, 10) === `${now.getFullYear()}-${month}-${day}`) {
    return time
  }
  return `${Number(createdAt.slice(5, 7))}/${Number(createdAt.slice(8, 10))} ${time}`
}

// 방 종류(팀, 프로젝트, 1:1)를 색이 있는 표시로 보여 준다
function RoomType({ type }) {
  return <span className={`chat-type ${type}`}>{TYPE_LABELS[type]}</span>
}

// 선택한 방의 대화와 입력칸
function ChatRoom({ room, user, onBack, onExpired }) {
  // null: 처음 불러오는 중
  const [messages, setMessages] = useState(null)
  const [loadError, setLoadError] = useState('')
  const [hasOlder, setHasOlder] = useState(false)
  const [loadingOlder, setLoadingOlder] = useState(false)
  const [draft, setDraft] = useState('')
  const [sending, setSending] = useState(false)
  const [sendError, setSendError] = useState('')
  // 1:1 대화가 아닌 방의 인원수. null: 아직 모름
  const [memberCount, setMemberCount] = useState(null)
  // 점검 결과와 점검한 문장. null: 카드를 닫은 상태
  const [check, setCheck] = useState(null)
  const [checking, setChecking] = useState(false)
  const [checkError, setCheckError] = useState('')
  // 확인 카드. null: 카드를 닫은 상태
  const [confirm, setConfirm] = useState(null)
  const [making, setMaking] = useState(false)
  const [confirmError, setConfirmError] = useState('')
  const [confirmNotice, setConfirmNotice] = useState('')

  const listRef = useRef(null)
  const inputRef = useRef(null)
  // 점검을 새로 하거나 취소할 때마다 늘린다. 늦게 도착한 이전 결과를 버리는 데 쓴다
  const checkNumberRef = useRef(0)
  // 맨 아래를 보고 있으면 새 메시지가 왔을 때 따라 내려간다
  const atBottomRef = useRef(true)
  // 지난 메시지를 붙이기 전의 높이. 붙인 뒤에도 보던 위치를 유지하는 데 쓴다
  const heightBeforeRef = useRef(null)

  // 처음에는 최근 메시지를, 그다음부터는 3초마다 새 메시지를 불러온다
  useEffect(() => {
    let stopped = false
    let timer
    // 어디까지 받았는지는 조회 결과로만 정한다.
    // 내가 보낸 메시지 번호를 쓰면 그 앞에 온 다른 사람의 메시지를 건너뛸 수 있다
    let lastId

    async function poll() {
      let delay = POLL_MS
      try {
        const rows = await fetchMessages(room.id, { afterId: lastId })
        if (stopped) {
          return
        }
        setLoadError('')
        // 새 메시지가 없으면 목록을 그대로 두어 다시 그리지 않는다
        setMessages((current) =>
          current && rows.length === 0
            ? current
            : mergeMessages(current ?? [], rows),
        )
        if (lastId === undefined) {
          setHasOlder(rows.length === PAGE_SIZE)
        } else if (rows.length === PAGE_SIZE) {
          delay = 0 // 새 메시지가 더 남아 있을 수 있어 바로 이어서 불러온다
        }
        const newestId = rows.at(-1)?.id
        if (newestId !== undefined) {
          lastId = newestId
          // 읽음 저장이 실패해도 대화는 계속 보여 준다
          markRead(room.id, newestId).catch(() => {})
        } else {
          lastId = lastId ?? 0 // 빈 방은 처음부터 새 메시지를 기다린다
        }
      } catch (error) {
        if (stopped) {
          return
        }
        if (error.status === 401) {
          onExpired()
          return
        }
        setLoadError(error.message)
        if (error.status === 403) {
          return // 참여하지 않은 방은 다시 시도하지 않는다
        }
      }
      // 앞의 요청이 끝난 뒤에 다음 요청을 예약해 요청이 겹치지 않게 한다
      timer = setTimeout(poll, delay)
    }

    poll()
    return () => {
      stopped = true
      clearTimeout(timer)
    }
  }, [room.id, onExpired])

  // 인원수는 방을 열 때 한 번만 확인한다. 실패하면 표시하지 않는다
  useEffect(() => {
    let stopped = false
    if (room.type !== 'dm') {
      fetchMembers(room.id)
        .then((members) => !stopped && setMemberCount(members.length))
        .catch(() => {})
    }
    return () => {
      stopped = true
    }
  }, [room.id, room.type])

  // 메시지가 바뀌거나 카드가 열려 목록 높이가 달라지면 스크롤 위치를 맞춘다
  useLayoutEffect(() => {
    const list = listRef.current
    if (heightBeforeRef.current !== null) {
      list.scrollTop += list.scrollHeight - heightBeforeRef.current
      heightBeforeRef.current = null
    } else if (atBottomRef.current) {
      list.scrollTop = list.scrollHeight
    }
  }, [messages, check, confirm])

  async function loadOlder() {
    setLoadingOlder(true)
    try {
      const rows = await fetchMessages(room.id, { beforeId: messages[0].id })
      setHasOlder(rows.length === PAGE_SIZE)
      if (rows.length > 0) {
        heightBeforeRef.current = listRef.current.scrollHeight
        setMessages((current) => mergeMessages(current, rows))
      }
    } catch (error) {
      if (error.status === 401) {
        onExpired()
        return
      }
      setLoadError(error.message)
    }
    setLoadingOlder(false)
  }

  function handleScroll() {
    const list = listRef.current
    atBottomRef.current =
      list.scrollHeight - list.scrollTop - list.clientHeight < 40
    // 맨 위까지 올리면 지난 메시지를 더 불러온다
    if (list.scrollTop <= 0 && hasOlder && !loadingOlder) {
      loadOlder()
    }
  }

  const canSend = draft.trim() !== '' && !sending

  // 점검 카드를 닫고, 진행 중인 점검이 있으면 그 결과는 버린다
  function closeCheck() {
    checkNumberRef.current += 1
    setCheck(null)
    setChecking(false)
    setCheckError('')
  }

  // 확인 카드를 화면에서 치운다. 처리하지 않은 카드는 서버에 남는다
  function hideConfirm() {
    setConfirm(null)
    setConfirmError('')
    setConfirmNotice('')
  }

  // 일정으로 만들기: 카드만 만들고 달력에는 넣지 않는다
  async function handleMake(messageId) {
    closeCheck()
    hideConfirm()
    setMaking(true)
    try {
      setConfirm(await createRequest(messageId))
    } catch (error) {
      if (error.status === 401) {
        onExpired()
        return
      }
      setConfirmError(
        error.status === 503
          ? '지금은 AI를 쓸 수 없어요. 잠시 뒤 다시 시도해 주세요.'
          : error.message,
      )
    }
    setMaking(false)
  }

  // 그 사이 다른 카드를 열었으면 그 카드는 그대로 둔다
  function handleConfirmDone(requestId, notice) {
    setConfirm((current) => (current?.id === requestId ? null : current))
    setConfirmNotice(notice)
  }

  function handleConfirmChange(changed) {
    setConfirm((current) => (current?.id === changed.id ? changed : current))
  }

  async function handleCheck() {
    closeCheck()
    hideConfirm()
    if (draft.trim() === '') {
      setCheckError('점검할 문장을 써 주세요.')
      return
    }
    const number = checkNumberRef.current
    setChecking(true)
    try {
      const card = await checkMessage(room.id, draft)
      if (number === checkNumberRef.current) {
        setCheck({ card, content: draft })
        setChecking(false)
      }
    } catch (error) {
      if (error.status === 401) {
        onExpired()
        return
      }
      if (number === checkNumberRef.current) {
        // AI가 실패해도 문장은 남아 있어 '보내기'로 보낼 수 있다
        setCheckError(
          error.status === 503
            ? '지금은 AI를 쓸 수 없어요. 잠시 뒤 다시 시도해 주세요.'
            : error.message,
        )
        setChecking(false)
      }
    }
  }

  // 보내기 버튼과 점검 카드가 함께 쓴다
  async function send(content) {
    closeCheck()
    setSending(true)
    setSendError('')
    try {
      const sent = await sendMessage(room.id, content)
      atBottomRef.current = true
      setMessages((current) => mergeMessages(current ?? [], [sent]))
      setDraft('')
    } catch (error) {
      if (error.status === 401) {
        onExpired()
        return
      }
      // 입력한 글은 남겨 두고 다시 보낼 수 있게 한다
      setSendError('메시지를 보내지 못했어요. 다시 시도해 주세요.')
    }
    setSending(false)
  }

  function handleSubmit(event) {
    event.preventDefault()
    if (canSend) {
      send(draft)
    }
  }

  // 고치기: 문장은 입력칸에 그대로 두고 카드를 닫는다
  function handleEdit() {
    closeCheck()
    inputRef.current.focus()
  }

  function handleKeyDown(event) {
    // Enter는 보내기, Shift+Enter는 줄바꿈. 한글을 조합하는 중의 Enter는 넘긴다
    if (
      event.key === 'Enter' &&
      !event.shiftKey &&
      !event.nativeEvent.isComposing
    ) {
      handleSubmit(event)
    }
  }

  return (
    <section className="chat-room">
      <div className="chat-room-title">
        <button type="button" className="chat-back" onClick={onBack}>
          ‹ 목록
        </button>
        <RoomType type={room.type} />
        <h2>{room.name}</h2>
        {memberCount !== null && (
          <span className="chat-count">{memberCount}명</span>
        )}
      </div>

      {loadError && (
        <p className="chat-error" role="alert">
          {loadError}
        </p>
      )}

      {/* 대화 목록 안에 넣으면 높이가 달라져 보던 위치가 밀리므로 바깥에 둔다 */}
      {loadingOlder && <p className="chat-loading">지난 메시지를 불러오고 있어요.</p>}

      <div className="chat-messages" ref={listRef} onScroll={handleScroll}>
        {messages === null && !loadError && <p>불러오고 있어요.</p>}
        {messages?.length === 0 && <p>첫 메시지를 보내 보세요.</p>}
        {messages?.map((message) => (
          <article
            key={message.id}
            className={
              message.sender_id === user.user_id
                ? 'chat-message mine'
                : 'chat-message'
            }
          >
            <p className="chat-meta">
              {message.sender_name} · {formatTime(message.created_at)}
            </p>
            <p className="chat-bubble">{message.content}</p>
            <div>
              <button
                type="button"
                className="chat-make"
                disabled={making || checking}
                onClick={() => handleMake(message.id)}
              >
                일정으로 만들기
              </button>
            </div>
          </article>
        ))}
      </div>

      {sendError && (
        <p className="chat-error" role="alert">
          {sendError}
        </p>
      )}

      {checking && <p className="chat-loading">점검하는 중이에요.</p>}
      {checkError && (
        <p className="chat-error" role="alert">
          {checkError}
        </p>
      )}
      {check && (
        <CheckCard
          card={check.card}
          content={check.content}
          roomId={room.id}
          userId={user.user_id}
          sending={sending}
          onSend={send}
          onEdit={handleEdit}
          onClose={closeCheck}
        />
      )}

      {making && <p className="chat-loading">확인 카드를 만드는 중이에요.</p>}
      {confirmError && (
        <p className="chat-error" role="alert">
          {confirmError}
        </p>
      )}
      {confirmNotice && (
        <p className="chat-loading" role="status">
          {confirmNotice}
        </p>
      )}
      {confirm && (
        // key를 카드 번호로 두어, 다른 카드를 열면 고치던 내용이 섞이지 않는다
        <ConfirmCard
          key={confirm.id}
          card={confirm}
          userName={user.name}
          onChange={handleConfirmChange}
          onDone={handleConfirmDone}
          onExpired={onExpired}
        />
      )}

      <form className="chat-form" onSubmit={handleSubmit}>
        <label>
          메시지
          <textarea
            ref={inputRef}
            placeholder="메시지를 써 주세요."
            rows={2}
            maxLength={1000}
            value={draft}
            readOnly={sending}
            onChange={(event) => {
              setDraft(event.target.value)
              closeCheck() // 문장이 바뀌면 앞의 점검 결과는 맞지 않는다
            }}
            onKeyDown={handleKeyDown}
          />
        </label>
        <div className="chat-buttons">
          <button
            type="button"
            className="chat-check"
            disabled={checking || sending || making}
            onClick={handleCheck}
          >
            점검
          </button>
          <button type="submit" className="chat-send" disabled={!canSend}>
            보내기
          </button>
        </div>
      </form>
    </section>
  )
}

// 채팅 화면: 왼쪽에 방 목록, 오른쪽에 대화. 좁은 화면에서는 둘 중 하나만 보여 준다
export default function ChatPage({ user, onExpired }) {
  // null: 처음 불러오는 중
  const [rooms, setRooms] = useState(null)
  const [selectedId, setSelectedId] = useState(null)
  const [errorMessage, setErrorMessage] = useState('')

  // 방 목록과 안 읽은 개수를 3초마다 확인한다
  useEffect(() => {
    let stopped = false
    let timer
    let firstLoad = true

    async function poll() {
      try {
        const rows = await fetchRooms()
        if (stopped) {
          return
        }
        setRooms(rows)
        setErrorMessage('')
        // 넓은 화면에서는 처음에 첫 번째 방을 연다
        if (firstLoad && !window.matchMedia('(max-width: 719px)').matches) {
          setSelectedId(rows[0]?.id ?? null)
        }
        firstLoad = false
      } catch (error) {
        if (stopped) {
          return
        }
        if (error.status === 401) {
          onExpired()
          return
        }
        setErrorMessage(error.message)
      }
      timer = setTimeout(poll, POLL_MS)
    }

    poll()
    return () => {
      stopped = true
      clearTimeout(timer)
    }
  }, [onExpired])

  const selectedRoom = rooms?.find((room) => room.id === selectedId)

  return (
    <div className={selectedRoom ? 'chat open' : 'chat'}>
      <nav className="chat-rooms" aria-label="채팅방">
        <h2>채팅방</h2>
        {errorMessage && (
          <p className="chat-error" role="alert">
            {errorMessage}
          </p>
        )}
        {rooms === null && !errorMessage && <p>불러오고 있어요.</p>}
        {rooms?.length === 0 && <p>채팅방이 없어요.</p>}
        {rooms?.map((room) => (
          <button
            key={room.id}
            type="button"
            aria-current={room.id === selectedId ? 'true' : undefined}
            onClick={() => setSelectedId(room.id)}
          >
            <span className="chat-row">
              <RoomType type={room.type} />
              <span className="chat-room-name">{room.name}</span>
              {room.last_message && (
                <span className="chat-preview-time">
                  {formatTime(room.last_message.created_at)}
                </span>
              )}
            </span>
            <span className="chat-row">
              <span className="chat-preview">
                {room.last_message
                  ? `${room.last_message.sender_name}: ${room.last_message.content}`
                  : '아직 대화가 없어요.'}
              </span>
              {/* 지금 보고 있는 방은 읽는 중이라 개수를 보여 주지 않는다 */}
              {room.id !== selectedId && room.unread_count > 0 && (
                <span
                  className="chat-unread"
                  aria-label={`안 읽은 메시지 ${room.unread_count}개`}
                >
                  {room.unread_count}
                </span>
              )}
            </span>
          </button>
        ))}
      </nav>

      {selectedRoom && (
        // key를 방 번호로 두어, 방을 바꾸면 대화와 입력칸이 새로 시작된다
        <ChatRoom
          key={selectedRoom.id}
          room={selectedRoom}
          user={user}
          onBack={() => setSelectedId(null)}
          onExpired={onExpired}
        />
      )}
    </div>
  )
}
