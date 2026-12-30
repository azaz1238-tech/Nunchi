import { useEffect, useRef, useState } from 'react'

import { createEvent } from '../api.js'
import { addDays, oneHourLater } from '../time.js'

// 일정 등록 창. AI 없이 내 달력에 바로 넣는다
// initialDate: 처음 채워 둘 날짜, onCreated: 넣은 일정의 날짜를 알린다
export default function EventForm({
  initialDate,
  onCreated,
  onClose,
  onExpired,
}) {
  const dialogRef = useRef(null)
  const titleRef = useRef(null)
  const [title, setTitle] = useState('')
  const [date, setDate] = useState(initialDate)
  const [time, setTime] = useState('')
  const [endTime, setEndTime] = useState('')
  const [busy, setBusy] = useState(false)
  const [conflicts, setConflicts] = useState([])
  const [errorMessage, setErrorMessage] = useState('')

  // showModal로 열어야 뒤의 화면을 누를 수 없고 Esc 키로 닫을 수 있다
  useEffect(() => {
    const dialog = dialogRef.current
    dialog.showModal()
    titleRef.current.focus()
    return () => dialog.close()
  }, [])

  // 끝나는 시간이 없거나 시작 시간과 같으면 1시간 뒤로 한다
  const realEndTime =
    time && (!endTime || endTime === time) ? oneHourLater(time) : endTime
  // 끝이 시작보다 빠르면 다음 날 끝나는 일정이다
  const endsNextDay = Boolean(time) && realEndTime < time

  // 날짜나 시간을 바꾸면 앞의 겹침 안내는 맞지 않으므로 지운다
  function changePeriod(setValue, value) {
    setValue(value)
    setConflicts([])
    setErrorMessage('')
  }

  async function handleSubmit(event) {
    event.preventDefault()
    if (busy) {
      return
    }
    // 빠진 것이 있으면 서버에 보내지 않는다
    if (title.trim() === '') {
      setErrorMessage('제목을 써 주세요.')
      return
    }
    if (!date) {
      setErrorMessage('날짜가 빠졌어요.')
      return
    }
    if (!time) {
      setErrorMessage('시간이 빠졌어요.')
      return
    }

    setBusy(true)
    setErrorMessage('')
    try {
      await createEvent({
        title: title.trim(),
        startAt: `${date}T${time}:00`,
        endAt: `${endsNextDay ? addDays(date, 1) : date}T${realEndTime}:00`,
        // 겹침 안내를 본 뒤에 누른 '겹쳐도 넣기'만 겹침을 무시한다
        ignoreConflict: conflicts.length > 0,
      })
      onCreated(date)
    } catch (error) {
      if (error.status === 401) {
        onExpired()
        return
      }
      // 실패해도 입력한 내용은 그대로 둔다
      if (error.code === 'EVENT_CONFLICT') {
        setConflicts(error.conflicts)
      } else {
        setErrorMessage(error.message)
      }
      setBusy(false)
    }
  }

  return (
    <dialog
      ref={dialogRef}
      className="event-dialog"
      aria-labelledby="event-dialog-title"
      onCancel={(event) => {
        // Esc 키. 저장하는 동안에는 닫지 않는다
        event.preventDefault()
        if (!busy) {
          onClose()
        }
      }}
    >
      <form onSubmit={handleSubmit}>
        <div className="event-dialog-head">
          <h2 id="event-dialog-title">새 일정</h2>
          <button type="button" disabled={busy} onClick={onClose}>
            닫기
          </button>
        </div>
        <label>
          제목
          <input
            ref={titleRef}
            value={title}
            maxLength={200}
            placeholder="예: 발표 연습"
            readOnly={busy}
            onChange={(event) => {
              setTitle(event.target.value)
              setErrorMessage('')
            }}
          />
        </label>
        <label>
          날짜
          <input
            type="date"
            value={date}
            min="2000-01-01"
            max="2099-12-31"
            readOnly={busy}
            onChange={(event) => changePeriod(setDate, event.target.value)}
          />
        </label>
        <label>
          시작 시간
          <input
            type="time"
            value={time}
            readOnly={busy}
            onChange={(event) => changePeriod(setTime, event.target.value)}
          />
        </label>
        <label>
          끝나는 시간
          <input
            type="time"
            value={endTime}
            readOnly={busy}
            onChange={(event) => changePeriod(setEndTime, event.target.value)}
          />
        </label>

        {endsNextDay && <p>다음 날 끝나는 일정이에요.</p>}
        {conflicts.map((conflict) => (
          <p key={conflict.id} className="calendar-error" role="alert">
            같은 시간에 ‘{conflict.title}’ 일정이 있어요.
          </p>
        ))}
        {errorMessage && (
          <p className="calendar-error" role="alert">
            {errorMessage}
          </p>
        )}
        <button type="submit" className="calendar-primary" disabled={busy}>
          {conflicts.length > 0 ? '겹쳐도 넣기' : '등록하기'}
        </button>
      </form>
    </dialog>
  )
}
