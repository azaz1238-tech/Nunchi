import { useState } from 'react'

import { approveRequest, changeRequest, closeRequest } from '../api.js'
import './CheckCard.css'
import './ConfirmCard.css'

const WEEKDAYS = ['일요일', '월요일', '화요일', '수요일', '목요일', '금요일', '토요일']
// 넣기에 꼭 필요한 항목. 참석자는 없어도 되므로 빠졌다고 알리지 않는다
const NEEDED_LABELS = {
  title: '제목이 빠졌어요.',
  date: '날짜가 빠졌어요.',
  time: '시간이 빠졌어요.',
}

// "14:30"을 { half: '오후', clock: '2시 30분' }으로 나눈다
function splitTime(value) {
  const hour = Number(value.slice(0, 2))
  const minute = Number(value.slice(3, 5))
  return {
    half: hour < 12 ? '오전' : '오후',
    clock: `${hour % 12 || 12}시${minute > 0 ? ` ${minute}분` : ''}`,
  }
}

// "오후 2시~3시"처럼 적는다. 오전과 오후가 다르면 양쪽에 모두 적는다
function formatPeriod(startTime, endTime) {
  const start = splitTime(startTime)
  const startText = `${start.half} ${start.clock}`
  if (!endTime) {
    return startText
  }
  const end = splitTime(endTime)
  // 끝이 시작보다 빠르면 다음 날 끝나는 일정이다
  if (endTime < startTime) {
    return `${startText}~다음 날 ${end.half} ${end.clock}`
  }
  return end.half === start.half
    ? `${startText}~${end.clock}`
    : `${startText}~${end.half} ${end.clock}`
}

// 카드 왼쪽의 날짜 표시: 12월 / 29 / 화요일
function DateBadge({ value }) {
  const [year, month, day] = value.split('-').map(Number)
  const weekday = WEEKDAYS[new Date(year, month - 1, day).getDay()]
  return (
    <p className="confirm-date">
      <span>{month}월</span>
      <strong>{day}</strong>
      <span>{weekday}</span>
    </p>
  )
}

// 고치는 칸. 저장하기 전에는 카드의 내용이 바뀌지 않는다
// errorNotice: 서버가 알려 준 오류 안내. 버튼 바로 위에 보여 준다
function EditForm({ entities, busy, errorNotice, onSave, onClose }) {
  const [title, setTitle] = useState(entities.title ?? '')
  const [date, setDate] = useState(entities.date ?? '')
  const [time, setTime] = useState(entities.time ?? '')
  const [endTime, setEndTime] = useState(entities.end_time ?? '')
  const [attendees, setAttendees] = useState(
    entities.attendees?.join(', ') ?? '',
  )

  function handleSubmit(event) {
    event.preventDefault()
    if (busy) {
      return
    }
    // 빈칸은 서버가 "없음"으로 바꾼다. 날짜와 시간은 빈 문자열 대신 null로 보낸다
    onSave({
      title,
      date: date || null,
      time: time || null,
      end_time: endTime || null,
      attendees: attendees.split(','),
    })
  }

  return (
    <form className="confirm-form" onSubmit={handleSubmit}>
      <label>
        제목
        <input
          value={title}
          maxLength={200}
          onChange={(event) => setTitle(event.target.value)}
        />
      </label>
      <label>
        날짜
        <input
          type="date"
          value={date}
          onChange={(event) => setDate(event.target.value)}
        />
      </label>
      <label>
        시작 시간
        <input
          type="time"
          value={time}
          onChange={(event) => setTime(event.target.value)}
        />
      </label>
      <label>
        끝나는 시간
        <input
          type="time"
          value={endTime}
          onChange={(event) => setEndTime(event.target.value)}
        />
      </label>
      <label>
        참석자
        <input
          value={attendees}
          placeholder="여러 명은 쉼표로 나눠 써 주세요."
          onChange={(event) => setAttendees(event.target.value)}
        />
      </label>
      <div className="check-footer">
        {/* 시작 시간만 늦추면 끝나는 시간이 앞설 수 있어 저장하기 전에 알린다 */}
        {time && endTime && endTime < time && (
          <p className="check-warning">다음 날 끝나는 일정이에요.</p>
        )}
        {errorNotice}
        <div className="check-actions">
          <button type="submit" className="check-primary" disabled={busy}>
            고치기 끝내기
          </button>
          <button
            type="button"
            className="confirm-close"
            disabled={busy}
            onClick={onClose}
          >
            닫기
          </button>
        </div>
      </div>
    </form>
  )
}

// 확인 카드. 카드 주인에게만 보이고, 넣기를 눌러야 일정이 달력에 들어간다
// onChange: 고친 카드를 돌려준다, onDone: 처리가 끝난 카드 번호와 안내 문구를 알린다
export default function ConfirmCard({
  card,
  userName,
  onChange,
  onDone,
  onExpired,
}) {
  const { entities } = card
  const [editing, setEditing] = useState(false)
  const [busy, setBusy] = useState(false)
  const [conflicts, setConflicts] = useState([])
  const [errorMessage, setErrorMessage] = useState('')

  // 서버를 부르는 동안 버튼을 막고, 실패하면 이유를 보여 준다
  async function run(action) {
    setBusy(true)
    setErrorMessage('')
    try {
      await action()
    } catch (error) {
      if (error.status === 401) {
        onExpired()
        return
      }
      if (error.code === 'ALREADY_HANDLED') {
        onDone(card.id, '이미 처리한 카드예요.')
        return
      }
      if (error.code === 'EVENT_CONFLICT') {
        setConflicts(error.conflicts)
      } else {
        setErrorMessage(error.message)
      }
    }
    setBusy(false)
  }

  function handleSave(values) {
    run(async () => {
      onChange(await changeRequest(card.id, values))
      setConflicts([]) // 시간이 바뀌었을 수 있어 앞의 겹침 안내는 지운다
      setEditing(false)
    })
  }

  // 겹침 안내를 본 뒤에 누른 '겹쳐도 넣기'만 겹침을 무시한다
  function handleApprove() {
    run(async () => {
      await approveRequest(card.id, conflicts.length > 0)
      onDone(card.id, '내 달력에 넣었어요.')
    })
  }

  function handleClose() {
    run(async () => {
      await closeRequest(card.id)
      onDone(card.id, '카드를 닫았어요.')
    })
  }

  const missing = Object.keys(NEEDED_LABELS).filter((field) => !entities[field])

  // 요약 한 줄: 시간 · 함께하는 사람 · 넣을 곳. 내 이름은 빼고 적는다
  const others = (entities.attendees ?? []).filter((name) => name !== userName)
  const summary = [
    entities.time && formatPeriod(entities.time, entities.end_time),
    others.length > 0 ? `${others.join(', ')} 님과 함께` : '나 혼자',
    '개인',
  ]
    .filter(Boolean)
    .join(' · ')

  // 오류 안내. 보통 화면과 고치기 화면이 함께 쓴다
  const errorNotice = errorMessage && (
    <p className="check-warning" role="alert">
      {errorMessage}
    </p>
  )

  return (
    <section className="check-card confirm-card" aria-label="확인 카드">
      <div className="check-head">확인 카드 · 나에게만 보여요</div>

      {editing ? (
        <EditForm
          entities={entities}
          busy={busy}
          errorNotice={errorNotice}
          onSave={handleSave}
          onClose={handleClose}
        />
      ) : (
        <>
          <div className="confirm-summary">
            {entities.date && <DateBadge value={entities.date} />}
            <div>
              <h3>{entities.title || '제목 없음'}</h3>
              <p>{summary}</p>
            </div>
          </div>

          <div className="confirm-source">
            <span>원래 메시지</span>
            <p>{card.source_message.content}</p>
          </div>

          <div className="check-footer">
            {missing.map((field) => (
              <p key={field} className="check-warning">
                {NEEDED_LABELS[field]}
              </p>
            ))}
            {conflicts.map((conflict) => (
              <p key={conflict.id} className="check-warning" role="alert">
                같은 시간에 ‘{conflict.title}’ 일정이 있어요.
              </p>
            ))}
            {errorNotice}
            <div className="check-actions">
              <button
                type="button"
                className="check-primary"
                disabled={busy || missing.length > 0}
                onClick={handleApprove}
              >
                {conflicts.length > 0 ? '겹쳐도 넣기' : '넣기'}
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={() => {
                  setErrorMessage('')
                  setEditing(true)
                }}
              >
                고치기
              </button>
              <button
                type="button"
                className="confirm-close"
                disabled={busy}
                onClick={handleClose}
              >
                닫기
              </button>
            </div>
          </div>
        </>
      )}
    </section>
  )
}
