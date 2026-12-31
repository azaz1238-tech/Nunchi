import { useEffect, useState } from 'react'

import { fetchEvents, fetchPendingRequests } from '../api.js'
import ConfirmCard from '../components/ConfirmCard.jsx'
import EventForm from '../components/EventForm.jsx'
import {
  WEEKDAYS,
  addDays,
  addMonths,
  formatDay,
  formatPeriod,
  parseDay,
  splitTime,
  startOfWeek,
  toDayText,
} from '../time.js'
import './CalendarPage.css'

// 한 칸에 보여 줄 일정 수. 나머지는 "+2건"으로 적는다
const CELL_LIMITS = { week: 9, month: 3 }
const VIEW_LABELS = { week: '주간', month: '월간' }

// 일정의 날짜와 시간. "2027-01-06T14:00:00"에서 필요한 부분만 자른다
const dayOf = (value) => value.slice(0, 10)
const timeOf = (value) => value.slice(11, 16)

// 고른 날이 들어 있는 주 또는 달의 날짜들. 월요일에 시작해 일요일에 끝난다
function visibleDays(view, selectedDay) {
  let firstDay = startOfWeek(selectedDay)
  let lastDay = addDays(firstDay, 6)
  if (view === 'month') {
    // 달의 첫날이 있는 주부터 마지막 날이 있는 주까지
    const date = parseDay(selectedDay)
    const monthEnd = new Date(date.getFullYear(), date.getMonth() + 1, 0)
    firstDay = startOfWeek(`${selectedDay.slice(0, 7)}-01`)
    lastDay = addDays(startOfWeek(toDayText(monthEnd)), 6)
  }
  const days = []
  for (let day = firstDay; day <= lastDay; day = addDays(day, 1)) {
    days.push(day)
  }
  return days
}

// 토요일은 파란색, 일요일은 빨간색으로 적기 위한 이름
function weekendClass(day) {
  const weekday = parseDay(day).getDay()
  if (weekday === 6) {
    return ' is-saturday'
  }
  return weekday === 0 ? ' is-sunday' : ''
}

// 불러오지 못했을 때의 안내. 빈 달력을 일정이 없는 것으로 오해하지 않게 한다
function LoadError({ message, onRetry }) {
  return (
    <p className="calendar-error" role="alert">
      {message}{' '}
      <button type="button" onClick={onRetry}>
        다시 불러오기
      </button>
    </p>
  )
}

// 달력의 한 칸. 누르면 그날을 고른다
function DayCell({ day, view, events, today, selected, outside, onSelect }) {
  const limit = CELL_LIMITS[view]
  const className =
    'calendar-day' +
    (day === today ? ' is-today' : '') +
    (outside ? ' is-outside' : '') +
    weekendClass(day)

  return (
    <button
      type="button"
      className={className}
      aria-pressed={selected}
      aria-current={day === today ? 'date' : undefined}
      onClick={() => onSelect(day)}
    >
      <span className="calendar-day-head">
        <span className="calendar-number">{parseDay(day).getDate()}</span>
        {/* 좁은 화면의 주간은 요일 줄이 없어 칸 안에 요일을 적는다 */}
        <span className="calendar-day-weekday">
          {WEEKDAYS[parseDay(day).getDay()]}
        </span>
      </span>
      {events.slice(0, limit).map((event) => {
        const start = splitTime(timeOf(event.start_at))
        return (
          <span key={event.id} className="calendar-event">
            {view === 'week' && `${start.half} ${start.clock} `}
            {event.title}
          </span>
        )
      })}
      {events.length > limit && (
        <span className="calendar-more">+{events.length - limit}건</span>
      )}
    </button>
  )
}

// 처리하지 않은 확인 카드 모아 보기. 넣기를 누르면 내 달력에 들어간다
function PendingCards({ userName, onDone, onExpired }) {
  const [cards, setCards] = useState(null) // null이면 아직 불러오지 못한 것이다
  const [loadError, setLoadError] = useState('')
  const [reloadCount, setReloadCount] = useState(0)

  useEffect(() => {
    let stopped = false
    fetchPendingRequests()
      .then((rows) => !stopped && setCards(rows))
      .catch((error) => {
        if (stopped) {
          return
        }
        if (error.status === 401) {
          onExpired()
          return
        }
        setLoadError(error.message)
      })
    return () => {
      stopped = true
    }
  }, [reloadCount, onExpired])

  function handleChange(changed) {
    setCards((current) =>
      current.map((card) => (card.id === changed.id ? changed : card)),
    )
  }

  function handleDone(cardId, notice, day) {
    setCards((current) => current.filter((card) => card.id !== cardId))
    onDone(notice, day)
  }

  return (
    <section className="calendar-cards" aria-label="내가 넣을 일정">
      <h3>내가 넣을 일정</h3>
      {loadError ? (
        <LoadError
          message={loadError}
          onRetry={() => {
            setLoadError('')
            setReloadCount((count) => count + 1)
          }}
        />
      ) : cards === null ? (
        <p>불러오고 있어요.</p>
      ) : cards.length === 0 ? (
        <p>확인할 일정이 없어요.</p>
      ) : (
        <>
          <p>‘넣기’를 누르면 내 달력에 들어가요.</p>
          {/* 카드가 많아도 달력이 밀려나지 않게 이 안에서만 스크롤한다 */}
          <div className="calendar-card-list">
            {cards.map((card) => (
              <ConfirmCard
                key={card.id}
                card={card}
                userName={userName}
                onChange={handleChange}
                onDone={handleDone}
                onExpired={onExpired}
              />
            ))}
          </div>
        </>
      )}
    </section>
  )
}

// 달력 화면: 위에는 넣을 일정, 가운데에는 주간이나 월간 달력, 아래에는 고른 날의 일정
export default function CalendarPage({ user, onExpired }) {
  const [today, setToday] = useState(() => toDayText(new Date()))
  const [view, setView] = useState('week')
  const [selectedDay, setSelectedDay] = useState(today)
  // 불러온 결과. period로 지금 보는 기간의 것인지 구분한다
  const [loaded, setLoaded] = useState(null)
  const [reloadCount, setReloadCount] = useState(0)
  const [formOpen, setFormOpen] = useState(false)
  const [notice, setNotice] = useState('')

  const days = visibleDays(view, selectedDay)
  const firstDay = days[0]
  const lastDay = days[days.length - 1]
  const period = `${firstDay}~${lastDay}`

  useEffect(() => {
    let stopped = false // 기간을 빨리 옮기면 늦게 온 앞의 응답은 버린다
    fetchEvents(firstDay, lastDay)
      .then((events) => {
        if (!stopped) {
          setLoaded({ period: `${firstDay}~${lastDay}`, events, error: '' })
        }
      })
      .catch((error) => {
        if (stopped) {
          return
        }
        if (error.status === 401) {
          onExpired()
          return
        }
        setLoaded({
          period: `${firstDay}~${lastDay}`,
          events: [],
          error: error.message,
        })
      })
    return () => {
      stopped = true
    }
  }, [firstDay, lastDay, reloadCount, onExpired])

  const current = loaded?.period === period ? loaded : null
  // 날짜별로 나눈다. 자정을 넘는 일정은 시작한 날에만 넣는다
  const eventsByDay = {}
  for (const event of current?.events ?? []) {
    const day = dayOf(event.start_at)
    eventsByDay[day] = [...(eventsByDay[day] ?? []), event]
  }
  const selectedEvents = eventsByDay[selectedDay] ?? []

  const selectedDate = parseDay(selectedDay)
  const heading =
    view === 'week'
      ? `${formatDay(firstDay)} ~ ${formatDay(lastDay)}`
      : `${selectedDate.getFullYear()}년 ${selectedDate.getMonth() + 1}월`

  function reload() {
    setReloadCount((count) => count + 1)
  }

  function selectDay(day) {
    setNotice('')
    setSelectedDay(day)
  }

  // 주간은 한 주씩, 월간은 한 달씩 옮긴다. 고른 날도 함께 옮긴다
  function move(step) {
    selectDay(
      view === 'week'
        ? addDays(selectedDay, step * 7)
        : addMonths(selectedDay, step),
    )
  }

  // 화면을 켜 둔 채 자정을 넘겼을 수 있어 오늘 날짜를 다시 확인한다
  function goToday() {
    const now = toDayText(new Date())
    setToday(now)
    selectDay(now)
  }

  // 일정을 넣은 뒤에는 그날로 옮겨 바로 보이게 한다. day가 없으면 넣지 않은 것이다
  function finish(message, day) {
    if (day) {
      setSelectedDay(day)
    }
    setNotice(message)
    reload()
  }

  return (
    <div className="calendar">
      <PendingCards
        userName={user.name}
        onDone={finish}
        onExpired={onExpired}
      />

      <div className="calendar-toolbar">
        <button
          type="button"
          aria-label={view === 'week' ? '이전 주' : '이전 달'}
          onClick={() => move(-1)}
        >
          ‹
        </button>
        <h2>{heading}</h2>
        <button
          type="button"
          aria-label={view === 'week' ? '다음 주' : '다음 달'}
          onClick={() => move(1)}
        >
          ›
        </button>
        <button type="button" onClick={goToday}>
          오늘
        </button>
        <div className="calendar-views">
          {Object.entries(VIEW_LABELS).map(([key, label]) => (
            <button
              key={key}
              type="button"
              aria-pressed={view === key}
              onClick={() => setView(key)}
            >
              {label}
            </button>
          ))}
        </div>
        <button
          type="button"
          className="calendar-primary"
          onClick={() => {
            setNotice('')
            setFormOpen(true)
          }}
        >
          일정 등록
        </button>
      </div>

      {notice && <p role="status">{notice}</p>}
      {current === null && <p>불러오고 있어요.</p>}
      {current?.error && (
        <LoadError
          message={current.error}
          onRetry={() => {
            setLoaded(null)
            reload()
          }}
        />
      )}

      <div className={`calendar-grid is-${view}`}>
        {days.slice(0, 7).map((day) => (
          <div key={day} className={`calendar-weekday${weekendClass(day)}`}>
            {WEEKDAYS[parseDay(day).getDay()].slice(0, 1)}
          </div>
        ))}
        {days.map((day) => (
          <DayCell
            key={day}
            day={day}
            view={view}
            events={eventsByDay[day] ?? []}
            today={today}
            selected={day === selectedDay}
            // 월간에서 앞뒤 달의 날짜는 흐리게 보여 준다
            outside={
              view === 'month' && day.slice(0, 7) !== selectedDay.slice(0, 7)
            }
            onSelect={selectDay}
          />
        ))}
      </div>

      <section className="calendar-selected" aria-label="고른 날의 일정">
        <h3>
          {formatDay(selectedDay)} {WEEKDAYS[selectedDate.getDay()]}
        </h3>
        {/* 불러오는 중이거나 실패했을 때는 일정이 없다고 적지 않는다 */}
        {current && !current.error && selectedEvents.length === 0 && (
          <p>이날은 일정이 없어요.</p>
        )}
        <ul>
          {selectedEvents.map((event) => (
            <li key={event.id}>
              <span>
                {formatPeriod(timeOf(event.start_at), timeOf(event.end_at))}
              </span>
              <strong>{event.title}</strong>
            </li>
          ))}
        </ul>
      </section>

      {formOpen && (
        <EventForm
          initialDate={selectedDay}
          onCreated={(day) => {
            setFormOpen(false)
            finish('내 달력에 넣었어요.', day)
          }}
          onClose={() => setFormOpen(false)}
          onExpired={onExpired}
        />
      )}
    </div>
  )
}
