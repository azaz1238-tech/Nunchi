import { useEffect, useState } from 'react'

import { fetchMembers } from '../api.js'
import './CheckCard.css'

// 메시지 한 건의 최대 길이. ChatPage의 입력칸 제한과 같다
const MAX_LENGTH = 1000
// 필수 항목이 빠졌을 때 보여 줄 문구
const MISSING_LABELS = {
  title: '제목이 빠졌어요.',
  date: '날짜가 빠졌어요.',
  time: '시간이 빠졌어요.',
  attendees: '참석자가 빠졌어요.',
}
// 날짜가 빠졌을 때 고를 수 있는 버튼. days는 오늘부터 며칠 뒤인지를 뜻한다
const DATE_CHOICES = [
  { label: '오늘', days: 0 },
  { label: '내일', days: 1 },
  { label: '모레', days: 2 },
]

// 오늘부터 days일 뒤의 날짜를 "1월 6일" 모양으로 만든다
function dayAfter(days) {
  const date = new Date()
  date.setDate(date.getDate() + days)
  return `${date.getMonth() + 1}월 ${date.getDate()}일`
}

// 서버의 "2027-01-06"을 "1월 6일"로 바꾼다
function formatDate(value) {
  return `${Number(value.slice(5, 7))}월 ${Number(value.slice(8, 10))}일`
}

// 점검 카드. 누른 사람에게만 보이고, 여기서 버튼을 누르기 전에는 메시지를 보내지 않는다
export default function CheckCard({
  card,
  content,
  roomId,
  userId,
  sending,
  onSend,
  onEdit,
  onClose,
}) {
  const { intent, entities, missing_fields: missingFields, notice } = card
  // 겹치는 내 일정. 날짜나 시간이 빠진 문장이면 서버는 확인하지 않고 빈 목록을 보낸다
  const { conflicts } = card
  const [members, setMembers] = useState([])
  const [chosenNames, setChosenNames] = useState([])
  const [chosenDate, setChosenDate] = useState('')

  const needsAttendees = missingFields.includes('attendees')
  const needsDate = missingFields.includes('date')

  // 참석자가 빠졌을 때만 방 참여자를 불러온다. 실패하면 선택 버튼을 보여 주지 않는다
  useEffect(() => {
    let stopped = false
    if (needsAttendees) {
      fetchMembers(roomId)
        .then((rows) => {
          if (!stopped) {
            setMembers(rows.filter((member) => member.user_id !== userId))
          }
        })
        .catch(() => {})
    }
    return () => {
      stopped = true
    }
  }, [needsAttendees, roomId, userId])

  // 고르면 추가하고, 다시 누르면 뺀다
  function toggleName(name) {
    setChosenNames((current) =>
      current.includes(name)
        ? current.filter((item) => item !== name)
        : [...current, name],
    )
  }

  // 버튼으로 고른 항목은 더 이상 빠진 것으로 보지 않는다
  const remaining = missingFields.filter(
    (field) =>
      !(field === 'attendees' && chosenNames.length > 0) &&
      !(field === 'date' && chosenDate),
  )
  const hasConflicts = conflicts.length > 0

  // 상황 제목. 겹침이 있으면 빠진 항목이 있어도 겹침을 먼저 알린다
  let heading = '보내기 좋은 문장이에요'
  if (hasConflicts) {
    heading = '앗, 겹치는 일정이 있어요'
  } else if (remaining.length > 0) {
    heading = '빠진 정보가 있어요'
  } else if (chosenDate) {
    // 버튼으로 고른 날짜는 겹침을 확인하지 않았으므로 좋다고 말하지 않는다
    heading = '빠진 정보가 없어요'
  }

  // 버튼으로 고른 값만 원래 문장 뒤에 덧붙인다
  const additions = []
  if (chosenDate) {
    additions.push(chosenDate)
  }
  if (chosenNames.length > 0) {
    additions.push(`참석: ${chosenNames.join(', ')}`)
  }
  const finalText =
    additions.length > 0 ? `${content} (${additions.join(' · ')})` : content
  const tooLong = finalText.length > MAX_LENGTH

  // 일정 등록이 아닌 요청은 안내 문구만 보여 준다
  const isSchedule = intent === 'schedule_create'

  // 값이 없으면 "-"로 보여 준다
  const attendees = entities.attendees?.join(', ') ?? chosenNames.join(', ')
  const date = entities.date ? formatDate(entities.date) : chosenDate
  const time = entities.time
    ? `${entities.time}${entities.end_time ? `~${entities.end_time}` : ''}`
    : ''

  return (
    <section className="check-card" aria-label="점검 카드">
      <div className="check-head">
        <span>점검 카드 · 나에게만 보여요</span>
        <button type="button" onClick={onClose}>
          닫기
        </button>
      </div>

      {isSchedule ? (
        <>
          <h3>{heading}</h3>

          <dl>
            <dt>제목</dt>
            <dd>{entities.title || '-'}</dd>
            <dt>참석자</dt>
            <dd>{attendees || '-'}</dd>
            <dt>날짜</dt>
            <dd>{date || '-'}</dd>
            <dt>시간</dt>
            <dd>{time || '-'}</dd>
          </dl>

          {conflicts.map((conflict) => (
            <p key={conflict.id} className="check-warning">
              같은 시간에 ‘{conflict.title}’ 일정이 있어요.
            </p>
          ))}
          {remaining.map((field) => (
            <p key={field} className="check-warning">
              {MISSING_LABELS[field]}
            </p>
          ))}

          {needsAttendees && members.length > 0 && (
            <div className="check-choices" role="group" aria-label="참석자">
              <span>참석자</span>
              {members.map((member) => (
                <button
                  key={member.user_id}
                  type="button"
                  aria-pressed={chosenNames.includes(member.name)}
                  onClick={() => toggleName(member.name)}
                >
                  {member.name}
                </button>
              ))}
            </div>
          )}

          {needsDate && (
            <div className="check-choices" role="group" aria-label="날짜">
              <span>날짜</span>
              {DATE_CHOICES.map((choice) => {
                const value = dayAfter(choice.days)
                return (
                  <button
                    key={choice.label}
                    type="button"
                    aria-pressed={chosenDate === value}
                    // 같은 버튼을 다시 누르면 선택을 푼다
                    onClick={() =>
                      setChosenDate(chosenDate === value ? '' : value)
                    }
                  >
                    {choice.label}
                  </button>
                )
              })}
            </div>
          )}
        </>
      ) : (
        <p className="check-notice">{notice}</p>
      )}

      <div className="check-footer">
        {tooLong && (
          <p className="check-warning">1,000자를 넘어 덧붙일 수 없어요.</p>
        )}
        <div className="check-actions">
          {isSchedule && (
            <>
              <button
                type="button"
                className="check-primary"
                disabled={
                  sending || remaining.length > 0 || hasConflicts || tooLong
                }
                onClick={() => onSend(finalText)}
              >
                이대로 보내기
              </button>
              <button type="button" disabled={sending} onClick={onEdit}>
                고치기
              </button>
            </>
          )}
          <button type="button" disabled={sending} onClick={() => onSend(content)}>
            원래대로 보내기
          </button>
        </div>
      </div>
    </section>
  )
}
